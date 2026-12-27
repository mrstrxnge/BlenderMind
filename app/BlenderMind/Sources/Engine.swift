import UniformTypeIdentifiers
import AppKit
import Combine
import Foundation

struct ModelDef: Codable, Identifiable, Hashable {
    let id: String
    let label: String
    let model: String
    let mmproj: String
}

struct MapInfo: Identifiable, Hashable {
    let id: String
    let name: String
    let isBuiltin: Bool
}

struct LogRow: Codable {
    struct ActionDef: Codable {
        let denken: String?
        let sagen: String?
        let aktion: String?
        let richtung_grad: Int?
        let dauer_s: Double?
        let ziel: String?
        let merk: String?
    }

    struct ResultDef: Codable {
        let moved_m: Double?
        let collided: Bool?
        let message: String?
    }

    let tick: Int
    let action: ActionDef
    let result: ResultDef
    let boredom: Double?
    let latency_s: Double?
    let chat_antwort: Bool?
    let error: String?
}

struct ChatRow: Codable, Identifiable {
    let t: String?
    let von: String
    let text: String
    var id: String { (t ?? "") + "|" + von + "|" + text }
}

struct SelfData: Codable, Equatable {
    let eigenschaften: [String]
    let mag: [String]
    let mag_nicht: [String]
    let interessen: [String]
    let vorhaben: [String]
    let selbstbild: String
}

struct MetaDef: Codable {
    let ticks: Int?
    let ticks_dieser_lauf: Int?
    let error: String?
    let gestoppt: Bool?
    let duration_s: Double?
}

private struct WorldFile: Codable {
    let tick: Int?
    let boredom: Double?
}

/// Steuert die zwei Kindprozesse (llama-server, Blender headless), den Mind-Ordner und den
/// Zustrom in die Szene. Alles läuft über Dateien: live.json, log.jsonl, chat.jsonl, chat_in.jsonl,
/// self.json, CONTROL.
final class Engine: ObservableObject {
    static let shared = Engine()

    @Published private(set) var nativeMode = CommandLine.arguments.contains("--native")
    @Published var running = false
    @Published var paused = false
    @Published var status = "Bereit."
    @Published var povImage: NSImage?
    @Published var rows: [LogRow] = []
    @Published var chat: [ChatRow] = []
    @Published var pendingChat: [String] = []
    @Published var selfData: SelfData?
    @Published var reading: MindReading?
    @Published var decisionScores: [String: Double] = [:]
    @Published var boredom: Double = 20
    @Published var tick: Int = 0
    @Published var lastLatency: Double = 0
    @Published var fps: Double = 0
    @Published var models: [ModelDef] = []
    @Published var modelId = ""
    /// Aufgelöste Dateipfade je Modell-ID (bundled oder Benutzerordner)
    private var modelPaths: [String: (model: URL, mmproj: URL)] = [:]
    private var switchingModel = false
    private var serverGeneration = UUID()
    @Published var finishText = ""
    @Published var maps: [MapInfo] = []
    @Published var activeMapId = "builtin"
    @Published var showMapMenu = false

    let game = SceneController()

    private var mapsRoot: URL { supportDir.appendingPathComponent("maps", isDirectory: true) }
    private var activeMapURL: URL { supportDir.appendingPathComponent("active_map.txt") }
    // Hot-Reload der bearbeiteten Map (source.blend) + Live-Ansicht für Blender
    private var mapWatchTimer: Timer?
    private var lastSourceMtime: TimeInterval = 0
    private var reloadingMap = false
    private var expectedBlenderRestart = false
    private var liveBody: [String: Double] = [:]
    private var liveBeing = (x: 0.0, y: 0.0, yaw: 0.0)
    /// Aktive Welt-Dateien (city.json, city.usdz, world.blend, char_robot.usdz):
    /// mitgelieferte Map aus Resources/world oder eigene aus Application Support/maps/<Name>/
    var worldDir: URL {
        if activeMapId == "builtin" { return resourceURL("world") }
        return mapsRoot.appendingPathComponent(activeMapId, isDirectory: true)
    }

    private var server: Process?
    private var blender: Process?
    private var liveTimer: Timer?
    private var uiTimer: Timer?
    private var runDir: URL?
    private var serverLogURL: URL?
    private var blenderLogURL: URL?
    private var logOffset: UInt64 = 0
    private var chatOffset: UInt64 = 0
    private var lastPOVMod: Date?
    private var lastObsWritten = SIMD2<Double>(-999, -999)
    private var lastObsYaw = -999.0
    private var lastObsWriteTime = 0.0
    private var shuttingDown = false
    private var serverRestarts = 0
    private var serverPort = 0
    private let fm = FileManager.default

    // Only the explicitly packaged synthetic test app uses a disposable profile.
    static let isTestBundle = Bundle.main.bundleIdentifier == "com.mrstrxnge.blendermind.yardtest"
    let supportDir: URL = {
        if Engine.isTestBundle {
            let root = URL(fileURLWithPath: "/private/tmp", isDirectory: true)
                .appendingPathComponent("bm-yard-" + UUID().uuidString, isDirectory: true)
            do {
                try FileManager.default.createDirectory(at: root, withIntermediateDirectories: false,
                                                        attributes: [.posixPermissions: 0o700])
            } catch { fatalError("Cannot isolate test profile") }
            return root
        }
        return FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
        .appendingPathComponent("BlenderMind", isDirectory: true)
    }()
    var mindDir: URL { supportDir.appendingPathComponent("mind", isDirectory: true) }
    private var pidsURL: URL { supportDir.appendingPathComponent("pids.json") }

    init() {
        loadConfig()
        if nativeMode { return }
        rebuildStaleMaps()
        loadMaps()
        loadActiveMap()
        startMapWatcher()
        writeLiveView()
        if !Self.isTestBundle { cleanupOrphans() }
    }

    // MARK: - Karten (Startmenü)

    private func modTime(_ u: URL) -> TimeInterval {
        ((try? fm.attributesOfItem(atPath: u.path))?[.modificationDate] as? Date)?.timeIntervalSince1970 ?? 0
    }

    /// Eigene Karten: Ist source.blend neuer als die gebauten Dateien, alles automatisch neu bauen
    /// (world.blend, city.json, city.usdz, char_robot.usdz). So reicht Bearbeiten in Blender + App-Start.
    private func rebuildStaleMaps() {
        guard let dirs = try? fm.contentsOfDirectory(at: mapsRoot, includingPropertiesForKeys: nil) else { return }
        for d in dirs {
            let src = d.appendingPathComponent("source.blend")
            let world = d.appendingPathComponent("world.blend")
            guard fm.fileExists(atPath: src.path), fm.fileExists(atPath: world.path) else { continue }
            let built = max(modTime(world), max(modTime(d.appendingPathComponent("city.json")), modTime(d.appendingPathComponent("city.usdz"))))
            guard modTime(src) > built else { continue }
            let b = Process()
            b.executableURL = blenderURL()
            b.arguments = ["-b", "-Y", src.path, "--python-exit-code", "1", "-P", resourceURL("world/build_flatmap.py").path]
            var env = ProcessInfo.processInfo.environment
            env["BM_PACK_DIR"] = d.path
            b.environment = env
            b.standardOutput = FileHandle.nullDevice
            b.standardError = FileHandle.nullDevice
            do { try b.run() } catch {
                status = "Kartenbau konnte nicht starten: " + error.localizedDescription
                continue
            }
            b.waitUntilExit()
            if b.terminationStatus != 0 { status = "Kartenbau fehlgeschlagen: " + d.lastPathComponent }
        }
    }

    func hasSource(_ id: String) -> Bool {
        id != "builtin" && fm.fileExists(atPath: mapsRoot.appendingPathComponent(id).appendingPathComponent("source.blend").path)
    }

    /// Bearbeitbare Map-Datei (source.blend) im Standard-Blender öffnen.
    func editMap(_ id: String) {
        guard hasSource(id) else { return }
        NSWorkspace.shared.open(mapsRoot.appendingPathComponent(id).appendingPathComponent("source.blend"))
    }

    // MARK: - Hot-Reload: source.blend speichern → App baut neu und lädt die Szene sofort neu

    private var activeSourceURL: URL? {
        guard hasSource(activeMapId) else { return nil }
        return mapsRoot.appendingPathComponent(activeMapId).appendingPathComponent("source.blend")
    }

    private func startMapWatcher() {
        mapWatchTimer?.invalidate()
        lastSourceMtime = activeSourceURL.map { modTime($0) } ?? 0
        let t = Timer(timeInterval: 1.0, repeats: true) { [weak self] _ in self?.checkMapSource() }
        RunLoop.main.add(t, forMode: .common)
        mapWatchTimer = t
    }

    private func checkMapSource() {
        guard !reloadingMap, let src = activeSourceURL else { return }
        let m = modTime(src)
        if m <= lastSourceMtime { return }
        if Date().timeIntervalSince1970 - m < 0.8 { return }   // Blender ist noch am Schreiben
        reloadingMap = true
        lastSourceMtime = m
        rebuildAndReloadMap()
    }

    private func rebuildAndReloadMap() {
        guard let src = activeSourceURL else { reloadingMap = false; return }
        let pack = mapsRoot.appendingPathComponent(activeMapId)
        let script = resourceURL("world/build_flatmap.py")
        let bl = blenderURL()
        DispatchQueue.global(qos: .userInitiated).async { [weak self] in
            let b = Process()
            b.executableURL = bl
            b.arguments = ["-b", "-Y", src.path, "--python-exit-code", "1", "-P", script.path]
            var env = ProcessInfo.processInfo.environment
            env["BM_PACK_DIR"] = pack.path
            b.environment = env
            b.standardOutput = FileHandle.nullDevice
            b.standardError = FileHandle.nullDevice
            do {
                try b.run()
                b.waitUntilExit()
            } catch {
                DispatchQueue.main.async { self?.mapReloadFailed() }
                return
            }
            let ok = b.terminationStatus == 0
            DispatchQueue.main.async {
                if ok { self?.finishMapReload() } else { self?.mapReloadFailed() }
            }
        }
    }

    private func mapReloadFailed() {
        reloadingMap = false
        status = "Kartenbau fehlgeschlagen. Aktuelle Szene bleibt geladen."
    }

    private func finishMapReload() {
        reloadingMap = false
        let dir = worldDir
        game.reload(layoutURL: dir.appendingPathComponent("city.json"),
                    cityUSDZ: dir.appendingPathComponent("city.usdz"),
                    robotUSDZ: dir.appendingPathComponent("char_robot.usdz"))
        // KI-Welt: laufenden Blender-Prozess mit neuer world.blend neu starten (läuft aus mind/ weiter)
        if running, serverPort > 0, let bl = blender, bl.isRunning {
            expectedBlenderRestart = true
            bl.terminate()
        }
        status = "Karte neu geladen — Änderungen aktiv."
        if let p = ProcessInfo.processInfo.environment["BM_RELOAD_LOG"], !p.isEmpty {
            let line = "reload \(Int(Date().timeIntervalSince1970))\n"
            let u = URL(fileURLWithPath: p)
            if let fh = try? FileHandle(forWritingTo: u) {
                _ = try? fh.seekToEnd()
                try? fh.write(contentsOf: Data(line.utf8))
                try? fh.close()
            } else {
                try? line.write(to: u, atomically: true, encoding: .utf8)
            }
        }
    }

    // MARK: - Live-Ansicht für Blender (KI + Beobachter in Originalgröße)

    func hasLiveBlend(_ id: String) -> Bool {
        id != "builtin" && fm.fileExists(atPath: mapsRoot.appendingPathComponent(id).appendingPathComponent("live.blend").path)
    }

    /// Öffnet live.blend in der Blender-GUI mit dem Live-Script: Figuren bewegen sich wie im Simulator.
    func openLiveView(_ id: String) {
        guard hasLiveBlend(id) else { return }
        let pack = mapsRoot.appendingPathComponent(id)
        let script = resourceURL("world/blender_live_view.py")
        let blend = pack.appendingPathComponent("live.blend")
        let sys = URL(fileURLWithPath: "/Applications/Blender.app/Contents/MacOS/Blender")
        let b = Process()
        b.executableURL = fm.fileExists(atPath: sys.path) ? sys : blenderURL()
        b.arguments = [blend.path, "-P", script.path]
        b.standardOutput = FileHandle.nullDevice
        b.standardError = FileHandle.nullDevice
        try? b.run()
    }

    /// live_view.json: Positionen für die Blender-Live-Ansicht (KI, Beobachter, Bodenhöhe).
    private func writeLiveView() {
        let p = game.playerPos
        let d: [String: Any] = [
            "ts": Date().timeIntervalSince1970,
            "body": liveBody,
            "being": ["x": liveBeing.x, "y": liveBeing.y, "yaw": liveBeing.yaw, "z": game.terrainHeight(liveBeing.x, liveBeing.y)],
            "observer": ["x": p.x, "y": p.y, "yaw": game.playerYaw, "z": game.terrainHeight(p.x, p.y)],
        ]
        if let data = try? JSONSerialization.data(withJSONObject: d) {
            try? data.write(to: supportDir.appendingPathComponent("live_view.json"))
        }
    }

    private func mapName(at dir: URL) -> String {
        if let data = try? Data(contentsOf: dir.appendingPathComponent("city.json")),
           let blob = try? JSONDecoder().decode(CityBlob.self, from: data), !blob.name.isEmpty {
            return blob.name
        }
        return dir.lastPathComponent
    }

    func loadMaps() {
        var out: [MapInfo] = [MapInfo(id: "builtin", name: mapName(at: resourceURL("world")), isBuiltin: true)]
        if let dirs = try? fm.contentsOfDirectory(at: mapsRoot, includingPropertiesForKeys: nil) {
            for d in dirs.sorted(by: { $0.lastPathComponent < $1.lastPathComponent }) {
                let needed = ["city.json", "city.usdz", "world.blend"]
                guard needed.allSatisfy({ fm.fileExists(atPath: d.appendingPathComponent($0).path) }) else { continue }
                out.append(MapInfo(id: d.lastPathComponent, name: mapName(at: d), isBuiltin: false))
            }
        }
        maps = out
    }

    private func loadActiveMap() {
        if let s = try? String(contentsOf: activeMapURL, encoding: .utf8)
            .trimmingCharacters(in: .whitespacesAndNewlines), maps.contains(where: { $0.id == s }) {
            activeMapId = s
        }
        if !maps.contains(where: { $0.id == activeMapId }) { activeMapId = "builtin" }
        let dir = worldDir
        game.load(layoutURL: dir.appendingPathComponent("city.json"),
                  cityUSDZ: dir.appendingPathComponent("city.usdz"),
                  robotUSDZ: dir.appendingPathComponent("char_robot.usdz"))
    }

    /// Karte aus dem Startmenü wählen: gleiche Karte → Menü zu und starten; andere Karte → App startet neu.
    func chooseMap(_ id: String) {
        guard maps.contains(where: { $0.id == id }) else { return }
        do {
            try fm.createDirectory(at: supportDir, withIntermediateDirectories: true)
            try id.write(to: activeMapURL, atomically: true, encoding: .utf8)
        } catch {
            status = "Kartenwahl nicht gespeichert: " + error.localizedDescription
            return
        }
        if id == activeMapId {
            showMapMenu = false
            if ProcessInfo.processInfo.environment["BM_NO_AUTOSTART"] != "1" { start() }
            return
        }
        stop()
        let p = Process()
        p.executableURL = URL(fileURLWithPath: "/usr/bin/open")
        p.arguments = ["-n", "-a", Bundle.main.bundlePath, "--env", "BM_SKIP_MENU=1"]
        do { try p.run() } catch {
            status = "Neustart fehlgeschlagen: " + error.localizedDescription
            return
        }
        p.waitUntilExit()
        guard p.terminationStatus == 0 else { status = "Neustart fehlgeschlagen."; return }
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.2) { NSApp.terminate(nil) }
    }

    // MARK: - Ressourcen

    func resourceURL(_ rel: String) -> URL {
        if let dev = ProcessInfo.processInfo.environment["BM_RESOURCES"], !dev.isEmpty {
            return URL(fileURLWithPath: dev).appendingPathComponent(rel)
        }
        let base = Bundle.main.resourceURL ?? Bundle.main.bundleURL
        return base.appendingPathComponent(rel)
    }

    private func llamaURL() -> URL {
        if let v = ProcessInfo.processInfo.environment["BM_LLAMA_SERVER"], !v.isEmpty {
            return URL(fileURLWithPath: v)
        }
        for candidate in [resourceURL("llama/bin/llama-server"), resourceURL("bin/llama-server")] {
            var directory: ObjCBool = false
            if fm.fileExists(atPath: candidate.path, isDirectory: &directory),
               !directory.boolValue, fm.isExecutableFile(atPath: candidate.path) { return candidate }
        }
        return URL(fileURLWithPath: "/opt/homebrew/bin/llama-server")
    }

    private func blenderURL() -> URL {
        let bundled = resourceURL("Blender.app/Contents/MacOS/Blender")
        return fm.fileExists(atPath: bundled.path) ? bundled : URL(fileURLWithPath: "/Applications/Blender.app/Contents/MacOS/Blender")
    }

    // MARK: - Konfiguration

    func loadConfig() {
        var found: [ModelDef] = []
        modelPaths = [:]
        // 1) Mitgelieferte Modelle (Resources/models/manifest.json)
        if let data = try? Data(contentsOf: resourceURL("models/manifest.json")),
           let m = try? JSONDecoder().decode([ModelDef].self, from: data) {
            for d in m {
                let mu = resourceURL("models/\(d.model)")
                let mm = resourceURL("models/\(d.mmproj)")
                if fm.fileExists(atPath: mu.path), fm.fileExists(atPath: mm.path) {
                    found.append(d)
                    modelPaths[d.id] = (mu, mm)
                }
            }
        }
        // 2) Eigener Modellordner: Application Support/BlenderMind/models (alle *.gguf-Paare mit *-mmproj.gguf)
        let userDir = supportDir.appendingPathComponent("models", isDirectory: true)
        if let names = try? fm.contentsOfDirectory(atPath: userDir.path) {
            let ggufs = names.filter { $0.lowercased().hasSuffix(".gguf") }.sorted()
            for mm in ggufs where mm.lowercased().hasSuffix("-mmproj.gguf") {
                let prefix = String(mm.dropLast("-mmproj.gguf".count))
                let cands = ggufs.filter {
                    $0 != mm && $0.hasPrefix(prefix + "-") && !$0.lowercased().contains("mmproj")
                        && !$0.lowercased().contains("mtp")
                }
                let pick = cands.first(where: {
                    let l = $0.lowercased()
                    return l.contains("-q4") || l.contains("-q5") || l.contains("-q6") || l.contains("-q8") || l.contains("f16")
                }) ?? cands.first
                guard let pick = pick, !found.contains(where: { $0.model == pick }) else { continue }
                let id = "user:" + pick
                let nd = ModelDef(id: id, label: prettyModelLabel(pick), model: pick, mmproj: mm)
                found.append(nd)
                modelPaths[id] = (userDir.appendingPathComponent(pick), userDir.appendingPathComponent(mm))
            }
        }
        models = found
        // Zuletzt gewähltes Modell wiederherstellen
        let savedURL = supportDir.appendingPathComponent("active_model.txt")
        let saved = (try? String(contentsOf: savedURL, encoding: .utf8))?.trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
        if let m = models.first(where: { $0.id == saved }) {
            modelId = m.id
        } else if let f = models.first {
            modelId = f.id
        }
        if models.isEmpty {
            status = "Keine Modelldateien gefunden — models/manifest.json oder Application Support/BlenderMind/models prüfen."
        }
    }

    /// Lesbarer Name für Modelldateien wie qwen35-4b-q4.gguf → "Qwen3.5 4B"
    private func prettyModelLabel(_ file: String) -> String {
        let l = file.lowercased()
        let known: [(String, String)] = [
            ("qwen35-08b", "Qwen3.5 0.8B"), ("qwen35-2b", "Qwen3.5 2B"), ("qwen35-4b", "Qwen3.5 4B"),
            ("qwen35-9b", "Qwen3.5 9B"),
            ("qwen3vl-2b", "Qwen3-VL 2B"), ("qwen3vl-4b", "Qwen3-VL 4B"), ("qwen3vl-8b", "Qwen3-VL 8B"),
            ("gemma4-e2b", "Gemma 4 E2B"), ("gemma4-e4b", "Gemma 4 E4B"),
            ("lfm3vl-2b", "LFM3-VL 2B"), ("minicpm-v46", "MiniCPM-V 4.6"),
            ("gemma3-12b", "Gemma 3 12B"), ("pixtral12b", "Pixtral 12B"),
            ("internvl3-14b", "InternVL3 14B"),
            ("qwen35-4b-mtp", "Qwen3.5 4B (MTP)"),
        ]
        for (k, v) in known where l.contains(k) { return v + " · " + file.replacingOccurrences(of: ".gguf", with: "") }
        return file.replacingOccurrences(of: ".gguf", with: "")
    }

    /// Modell wählen: speichert die Wahl; läuft die App, wird llama-server im Hintergrund neu gestartet
    /// (gleicher Port, Blender und Mind laufen weiter — der Dialog geht nach dem Laden nahtlos weiter).
    func selectModel(_ id: String) {
        guard id != modelId, let m = models.first(where: { $0.id == id }) else { return }
        try? fm.createDirectory(at: supportDir, withIntermediateDirectories: true)
        try? id.write(to: supportDir.appendingPathComponent("active_model.txt"), atomically: true, encoding: .utf8)
        guard running, let dir = runDir else {
            modelId = id
            return
        }
        modelId = id
        serverGeneration = UUID()
        let generation = serverGeneration
        switchingModel = true
        serverRestarts = 0
        status = "Wechsle Modell auf \(m.label) …"
        let old = server
        server = nil
        old?.terminationHandler = nil
        old?.terminate()
        let port = serverPort
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.8) { [weak self] in
            guard let self, self.running, !self.shuttingDown, self.serverGeneration == generation else { return }
            self.startServer(model: m, port: port, dir: dir) { ok in
                self.switchingModel = false
                if ok && self.blender == nil { self.startBlender(port: port, dir: dir) }
                self.status = ok ? "Modell gewechselt: \(m.label)." : "Modellwechsel fehlgeschlagen."
            }
        }
    }

    // MARK: - Start / Stopp

    // Opt-in launcher. No legacy world, profile, timers, PID registry or converter.
    func enterNative() {
        guard !running, !reloadingMap else { return }
        mapWatchTimer?.invalidate()
        game.exitLookMode()
        nativeMode = true
    }

    func chooseNative() {
        guard nativeMode, !running, let model = models.first(where: { $0.id == modelId }) else { return }
        let panel = NSOpenPanel()
        guard let blendType = UTType(filenameExtension: "blend") else { return }
        panel.allowedContentTypes = [blendType]
        panel.allowsMultipleSelection = false
        panel.canChooseDirectories = false
        panel.message = "Vertrauenswürdige .blend wählen. Separates Profil je Dateipfad."
        guard panel.runModal() == .OK, let source = panel.url, !running else { return }
        let root = supportDir.appendingPathComponent("native-v1", isDirectory: true)
        let dir = root.appendingPathComponent("launch-" + UUID().uuidString, isDirectory: true)
        do {
            try fm.createDirectory(at: dir, withIntermediateDirectories: true,
                                   attributes: [.posixPermissions: 0o700])
        } catch { status = error.localizedDescription; return }
        shuttingDown = false
        let port = freePort()
        startServer(model: model, port: port, dir: dir) { [weak self] ready in
            guard let self else { return }
            guard ready else {
                self.closeNative("Server nicht verfügbar.")
                return
            }
            let child = Process()
            child.executableURL = self.blenderURL()
            child.arguments = ["--factory-startup", "-Y", "--python-exit-code", "1",
                               "-P", self.resourceURL("agent/native.py").path, "--",
                               "--map", source.path, "--root", root.path,
                               "--model-label", model.id, "--server", "http://127.0.0.1:\(port)"]
            var env = ProcessInfo.processInfo.environment
            env["BLENDER_USER_RESOURCES"] = dir.appendingPathComponent("blender").path
            child.environment = env
            let output = dir.appendingPathComponent("native.log")
            self.fm.createFile(atPath: output.path, contents: nil)
            let log = try? FileHandle(forWritingTo: output)
            child.standardOutput = log
            child.standardError = log
            child.terminationHandler = { [weak self] proc in
                DispatchQueue.main.async {
                    guard let self, self.blender === proc else { return }
                    self.blender = nil
                    self.closeNative(proc.terminationStatus == 0 ? "Blender beendet." : "Startfehler: " + output.path)
                }
            }
            do {
                try child.run()
                self.blender = child
                self.status = "Blender geöffnet · B zum Bauen · zum Wechseln Blender schließen"
            } catch { self.closeNative(error.localizedDescription) }
        }
    }

    private func closeNative(_ message: String) {
        shuttingDown = true
        terminateSync(server)
        server = nil
        running = false
        status = message
    }

    func start() {
        guard !running, !nativeMode else { return }
        guard let model = models.first(where: { $0.id == modelId }) else {
            status = "Kein Modell gefunden. Modelldateien in Resources/models/ fehlen."
            return
        }
        serverGeneration = UUID()
        switchingModel = false
        shuttingDown = false
        serverRestarts = 0
        rows = []
        pendingChat = []
        finishText = ""
        povImage = nil
        logOffset = 0
        lastPOVMod = nil
        chat = loadChatHistory()
        loadSelfIfChanged()
        loadWorldSnapshot()
        let stamp = Int(Date().timeIntervalSince1970)
        let dir = supportDir.appendingPathComponent("runs/\(stamp)-leben", isDirectory: true)
        do {
            try fm.createDirectory(at: mindDir, withIntermediateDirectories: true)
            try fm.createDirectory(at: dir, withIntermediateDirectories: true)
        } catch {
            status = "Ordner nicht anlegbar: \(error.localizedDescription)"
            return
        }
        runDir = dir
        writeObserver(force: true)
        let port = freePort()
        serverPort = port
        startServer(model: model, port: port, dir: dir) { [weak self] ok in
            guard let self else { return }
            if !ok {
                self.status = "Modell-Server antwortet nicht." + self.tail(self.serverLogURL)
                self.stop()
                return
            }
            self.status = "Modell bereit — Welt startet …"
            self.startBlender(port: port, dir: dir)
        }
    }

    private func startServer(model: ModelDef, port: Int, dir: URL, done: @escaping (Bool) -> Void) {
        let logURL = dir.appendingPathComponent("server.log")
        serverLogURL = logURL
        fm.createFile(atPath: logURL.path, contents: nil)
        let fh = try? FileHandle(forWritingTo: logURL)
        let p = Process()
        p.executableURL = llamaURL()
        let (mURL, mmURL) = modelPaths[model.id] ?? (resourceURL("models/\(model.model)"), resourceURL("models/\(model.mmproj)"))
        p.arguments = [
            "-m", mURL.path, "--alias", model.id,
            "--mmproj", mmURL.path,
            "--port", "\(port)", "-ngl", "99", "-c", "8192", "--no-warmup", "--host", "127.0.0.1",
            "-np", "2", "--cache-reuse", "256", "--reasoning", "off",
        ]
        p.standardOutput = fh
        p.standardError = fh
        p.terminationHandler = { [weak self] proc in
            DispatchQueue.main.async { self?.serverExited(proc) }
        }
        do {
            try p.run()
        } catch {
            status = "llama-server startet nicht: \(error.localizedDescription)"
            done(false)
            return
        }
        server = p
        running = true
        status = "Modell lädt …"
        if !nativeMode {
            startTimers()
            writePids()
        }
        waitForServer(process: p, port: port, attempts: 240, done: done)
    }

    /// Server-Watchdog: unerwarteter Abgang → gleicher Port, bis 3× in Folge.
    private func serverExited(_ proc: Process) {
        guard server === proc, running, !shuttingDown, !switchingModel else { return }
        if nativeMode {
            status = "Modell-Server beendet. Blender bleibt zum Sichern geöffnet."
            if blender == nil { closeNative("Modell-Server konnte nicht starten.") }
            return
        }
        if serverRestarts < 3, let model = models.first(where: { $0.id == modelId }), let dir = runDir {
            serverRestarts += 1
            status = "Modell-Server abgestürzt — Neustart \(serverRestarts)/3 …"
            let port = serverPort
            DispatchQueue.main.asyncAfter(deadline: .now() + 2.0) { [weak self] in
                guard let self, self.running, !self.shuttingDown, self.server === proc else { return }
                self.startServer(model: model, port: port, dir: dir) { ok in
                    if ok && self.blender == nil { self.startBlender(port: port, dir: dir) }
                    self.status = ok ? "Modell-Server läuft wieder." : "Modell-Server ließ sich nicht neu starten."
                }
            }
        } else if serverRestarts >= 3 {
            status = "Modell-Server mehrfach abgestürzt — stoppe."
            stop()
        }
    }

    private func waitForServer(process: Process, port: Int, attempts: Int, done: @escaping (Bool) -> Void) {
        guard server === process, running, !shuttingDown else { return }
        guard attempts > 0 else { done(false); return }
        if let s = server, !s.isRunning {
            done(false)
            return
        }
        guard let url = URL(string: "http://127.0.0.1:\(port)/health") else { done(false); return }
        var req = URLRequest(url: url)
        req.timeoutInterval = 1.5
        URLSession.shared.dataTask(with: req) { [weak self] _, resp, _ in
            let ok = (resp as? HTTPURLResponse)?.statusCode == 200
            DispatchQueue.main.async {
                guard let self, self.server === process, self.running, !self.shuttingDown else { return }
                if ok && process.isRunning {
                    self.serverRestarts = 0
                    done(true)
                } else {
                    DispatchQueue.main.asyncAfter(deadline: .now() + 0.5) {
                        self.waitForServer(process: process, port: port, attempts: attempts - 1, done: done)
                    }
                }
            }
        }.resume()
    }

    private func startBlender(port: Int, dir: URL) {
        let logURL = dir.appendingPathComponent("blender.log")
        blenderLogURL = logURL
        fm.createFile(atPath: logURL.path, contents: nil)
        let b = Process()
        b.executableURL = blenderURL()
        b.arguments = [
            "-b", "--python-exit-code", "1",
            worldDir.appendingPathComponent("world.blend").path,
            "-P", resourceURL("agent/live.py").path,
            "--",
            "--server", "http://127.0.0.1:\(port)",
            "--mind-dir", mindDir.path,
            "--run-dir", dir.path,
            "--model-label", modelId,
        ]
        var env = ProcessInfo.processInfo.environment
        env["BM_WORLD_DIR"] = worldDir.path
        if Self.isTestBundle {
            env["BLENDER_USER_RESOURCES"] = supportDir.appendingPathComponent("blender").path
            b.arguments?.insert("--factory-startup", at: 1)
        }
        b.environment = env
        let fh = try? FileHandle(forWritingTo: logURL)
        b.standardOutput = fh
        b.standardError = fh
        b.terminationHandler = { [weak self] proc in
            DispatchQueue.main.async { self?.blenderFinished(proc) }
        }
        do {
            try b.run()
        } catch {
            status = "Blender startet nicht: \(error.localizedDescription)"
            stop()
            return
        }
        blender = b
        writePids()
        status = "Läuft …"
    }

    private func blenderFinished(_ proc: Process) {
        guard blender === proc else { return }
        if expectedBlenderRestart {       // geplanter Neustart nach Karten-Reload
            expectedBlenderRestart = false
            if running, !shuttingDown, let dir = runDir {
                startBlender(port: serverPort, dir: dir)
            }
            return
        }
        let code = proc.terminationStatus
        pollUI()
        liveTimer?.invalidate()
        uiTimer?.invalidate()
        liveTimer = nil
        uiTimer = nil
        if code == 0 {
            status = finishText.isEmpty ? "Gestoppt." : finishText
        } else {
            status = "Blender endete mit Code \(code)." + tail(blenderLogURL)
        }
        if let s = server, s === self.server { terminateSync(s) }
        server = nil
        blender = nil
        running = false
        paused = false
        try? fm.removeItem(at: pidsURL)
    }

    func stop() {
        guard running else { return }
        if nativeMode {
            closeNative("Modell beendet.")
            return
        }
        expectedBlenderRestart = false
        shuttingDown = true
        writeControl("stop")
        let exited = waitBlenderExit(timeout: 32.0)
        if !exited {
            terminateSync(blender)
            status = "Blender musste beendet werden."
        }
        terminateSync(server)
        liveTimer?.invalidate()
        uiTimer?.invalidate()
        liveTimer = nil
        uiTimer = nil
        server = nil
        blender = nil
        running = false
        paused = false
        try? fm.removeItem(at: pidsURL)
        if status.hasPrefix("Läuft") || status.hasPrefix("Modell") { status = "Gestoppt." }
        pollUI()
    }

    private func waitBlenderExit(timeout: TimeInterval) -> Bool {
        guard let b = blender else { return true }
        let pid = b.processIdentifier
        let deadline = Date().addingTimeInterval(timeout)
        while b.isRunning && kill(pid, 0) == 0 && Date() < deadline {
            usleep(50_000)
        }
        return !b.isRunning
    }

    func togglePause() {
        guard running else { return }
        paused.toggle()
        writeControl(paused ? "pause" : "resume")
    }

    func sendChat(_ raw: String) {
        let text = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !text.isEmpty, fm.fileExists(atPath: mindDir.path) else { return }
        let payload: [String: String] = ["t": isoNow(), "text": text]
        guard let data = try? JSONSerialization.data(withJSONObject: payload) else { return }
        let url = mindDir.appendingPathComponent("chat_in.jsonl")
        if !fm.fileExists(atPath: url.path) { fm.createFile(atPath: url.path, contents: nil) }
        if let fh = try? FileHandle(forWritingTo: url) {
            defer { try? fh.close() }
            _ = try? fh.seekToEnd()
            try? fh.write(contentsOf: data + Data([0x0A]))
        }
        pendingChat.append(text)
    }

    /// Archiviert mind/ (mind_alt_<ts>) und startet ein frisches Leben.
    func newLife() {
        if running { stop() }
        let ts = timeStamp()
        if fm.fileExists(atPath: mindDir.path) {
            var alt = supportDir.appendingPathComponent("mind_alt_\(ts)", isDirectory: true)
            var n = 1
            while fm.fileExists(atPath: alt.path) {
                n += 1
                alt = supportDir.appendingPathComponent("mind_alt_\(ts)_\(n)", isDirectory: true)
            }
            do {
                try fm.moveItem(at: mindDir, to: alt)
            } catch {
                status = "Archivierung fehlgeschlagen: " + error.localizedDescription
                return
            }
        }
        do {
            try fm.createDirectory(at: mindDir, withIntermediateDirectories: true)
        } catch {
            status = "Neues Profil nicht anlegbar: " + error.localizedDescription
            return
        }
        chat = []
        rows = []
        chatOffset = 0
        selfData = nil
        boredom = 20
        reading = nil
        decisionScores = [:]
        tick = 0
        finishText = ""
        status = "Neu begonnen — frisches Selbst."
        start()
    }

    // MARK: - Dateien lesen/schreiben

    private func writeControl(_ cmd: String) {
        guard let dir = runDir else { return }
        let url = dir.appendingPathComponent("CONTROL")
        try? Data((cmd + "\n").utf8).write(to: url)
    }

    private func isoNow() -> String {
        let f = ISO8601DateFormatter()
        f.formatOptions = [.withInternetDateTime]
        return f.string(from: Date())
    }

    private func timeStamp() -> String {
        let f = DateFormatter()
        f.dateFormat = "yyyyMMdd-HHmmss"
        return f.string(from: Date())
    }

    private func loadChatHistory() -> [ChatRow] {
        let url = mindDir.appendingPathComponent("chat.jsonl")
        guard let data = try? Data(contentsOf: url) else {
            chatOffset = 0
            return []
        }
        guard let newline = data.lastIndex(of: 0x0A) else { chatOffset = 0; return [] }
        let complete = data[...newline]
        chatOffset = UInt64(complete.count)
        var out: [ChatRow] = []
        for line in String(decoding: complete, as: UTF8.self).split(separator: "\n") {
            if let d = line.data(using: .utf8), let row = try? JSONDecoder().decode(ChatRow.self, from: d) {
                out.append(row)
            }
        }
        return out
    }

    private func loadSelfIfChanged() {
        if let data = try? Data(contentsOf: mindDir.appendingPathComponent("self.json")),
           let s = try? JSONDecoder().decode(SelfData.self, from: data) {
            if selfData != s { selfData = s }
        }
    }

    private func loadWorldSnapshot() {
        if let data = try? Data(contentsOf: mindDir.appendingPathComponent("world.json")),
           let w = try? JSONDecoder().decode(WorldFile.self, from: data) {
            if let t = w.tick { tick = t }
            if let b = w.boredom { boredom = b }
        }
    }

    // MARK: - Polling

    private func startTimers() {
        liveTimer?.invalidate()
        uiTimer?.invalidate()
        let lt = Timer(timeInterval: 0.1, repeats: true) { [weak self] _ in self?.pollLive() }
        RunLoop.main.add(lt, forMode: .common)
        liveTimer = lt
        let ut = Timer(timeInterval: 0.5, repeats: true) { [weak self] _ in self?.pollUI() }
        RunLoop.main.add(ut, forMode: .common)
        uiTimer = ut
    }

    /// Beobachter-Position an die Simulation melden (observer.json im Run-Ordner).
    private func writeObserver(force: Bool = false) {
        guard let dir = runDir, running || force else { return }
        let p = game.playerPos
        let yaw = game.playerYaw
        let now = Date().timeIntervalSince1970
        let moved = hypot(p.x - lastObsWritten.x, p.y - lastObsWritten.y) >= 0.04 || abs(yaw - lastObsYaw) >= 1.0
        if !force && !moved && now - lastObsWriteTime < 2.0 { return }   // Herzschlag ≤ 2 s hält observer.json frisch
        lastObsWritten = p
        lastObsYaw = yaw
        lastObsWriteTime = now
        let payload: [String: Double] = ["x": p.x, "y": p.y, "yaw": yaw, "t": Date().timeIntervalSince1970]
        if let data = try? JSONSerialization.data(withJSONObject: payload) {
            try? data.write(to: dir.appendingPathComponent("observer.json"))
        }
        writeLiveView()
    }

    private func pollLive() {
        guard let dir = runDir else { return }
        writeObserver()
        let url = dir.appendingPathComponent("live.json")
        if let data = try? Data(contentsOf: url), let live = try? JSONDecoder().decode(LiveState.self, from: data) {
            if reading?.events != live.mind?.events {
                reading = live.mind
                decisionScores = live.scores ?? [:]
            }
            game.apply(live)
            liveBody = live.body ?? [:]
            liveBeing = (live.x, live.y, live.yaw)
            writeLiveView()
            if live.tick != tick { tick = live.tick }
            if abs(live.boredom - boredom) > 0.05 { boredom = live.boredom }
            if (live.pause ?? false) != paused { paused = live.pause ?? false }
        }
    }

    private func pollUI() {
        guard let dir = runDir else { return }
        let cur = dir.appendingPathComponent("current.png")
        if let attrs = try? fm.attributesOfItem(atPath: cur.path),
           let mod = attrs[.modificationDate] as? Date, mod != lastPOVMod {
            lastPOVMod = mod
            if let img = NSImage(contentsOf: cur) { povImage = img }
        }
        readNewLines(url: dir.appendingPathComponent("log.jsonl"), offset: &logOffset) { [weak self] line in
            guard let self else { return }
            if let d = line.data(using: .utf8), let row = try? JSONDecoder().decode(LogRow.self, from: d) {
                self.rows.append(row)
                if let l = row.latency_s, l > 0 { self.lastLatency = l }
                if let b = row.boredom { self.boredom = b }
            }
        }
        readNewLines(url: mindDir.appendingPathComponent("chat.jsonl"), offset: &chatOffset) { [weak self] line in
            guard let self else { return }
            if let d = line.data(using: .utf8), let row = try? JSONDecoder().decode(ChatRow.self, from: d) {
                self.chat.append(row)
                if row.von == "beobachter", let i = self.pendingChat.firstIndex(of: row.text) {
                    self.pendingChat.remove(at: i)
                }
            }
        }
        loadSelfIfChanged()
        if abs(game.fps - fps) > 0.5 { fps = game.fps }
        if let data = try? Data(contentsOf: dir.appendingPathComponent("meta.json")),
           let m = try? JSONDecoder().decode(MetaDef.self, from: data) {
            if let e = m.error, !e.isEmpty {
                finishText = "Fehler: " + String(e.suffix(300))
            } else if let t = m.ticks {
                finishText = "Beendet — Tick \(t), \(Int(m.duration_s ?? 0)) s"
            }
        }
    }

    private func readNewLines(url: URL, offset: inout UInt64, handler: (String) -> Void) {
        guard let fh = try? FileHandle(forReadingFrom: url) else { return }
        defer { try? fh.close() }
        guard (try? fh.seek(toOffset: offset)) != nil, let data = try? fh.readToEnd(), !data.isEmpty else { return }
        // Only advance past complete records, even across a split UTF-8 scalar.
        guard let newline = data.lastIndex(of: 0x0A) else { return }
        let complete = data[...newline]
        for line in complete.split(separator: 0x0A) {
            handler(String(decoding: line, as: UTF8.self))
        }
        offset += UInt64(complete.count)
    }

    // MARK: - Prozess-Hygiene

    private func freePort() -> Int {
        let fd = socket(AF_INET, SOCK_STREAM, 0)
        guard fd >= 0 else { return 8099 }
        defer { close(fd) }
        var addr = sockaddr_in()
        addr.sin_family = sa_family_t(AF_INET)
        addr.sin_addr.s_addr = inet_addr("127.0.0.1")
        addr.sin_port = 0
        var len = socklen_t(MemoryLayout<sockaddr_in>.size)
        let bound = withUnsafePointer(to: &addr) {
            $0.withMemoryRebound(to: sockaddr.self, capacity: 1) { bind(fd, $0, len) }
        }
        guard bound == 0 else { return 8099 }
        _ = withUnsafeMutablePointer(to: &addr) {
            $0.withMemoryRebound(to: sockaddr.self, capacity: 1) { getsockname(fd, $0, &len) }
        }
        let port = Int(UInt16(bigEndian: addr.sin_port))
        return port == 0 ? 8099 : port
    }

    // Keep numeric PID keys compatible with existing diagnostics. Never signal
    // a legacy entry without a matching launch identity and orphan parent.
    private func processIdentity(_ pid: pid_t, parent: pid_t) -> String? {
        guard pid > 1 else { return nil }
        let ps = Process()
        ps.executableURL = URL(fileURLWithPath: "/bin/ps")
        ps.arguments = ["-ww", "-p", String(pid), "-o", "ppid=,lstart=,comm="]
        let pipe = Pipe()
        ps.standardOutput = pipe
        do { try ps.run() } catch { return nil }
        let data = pipe.fileHandleForReading.readDataToEndOfFile()
        ps.waitUntilExit()
        let fields = String(decoding: data, as: UTF8.self).split(whereSeparator: { $0.isWhitespace })
        guard ps.terminationStatus == 0, fields.count >= 7, String(fields[0]) == String(parent) else { return nil }
        return String(pid) + " " + fields.dropFirst().joined(separator: " ")
    }

    private func writePids() {
        var d: [String: Int] = [:]
        var identities: [String: String] = [:]
        for (role, child) in [("server", server), ("blender", blender)] {
            guard let child, child.isRunning else { continue }
            let pid = child.processIdentifier
            d[role] = Int(pid)
            identities[role] = processIdentity(pid, parent: getpid())
        }
        let identityURL = supportDir.appendingPathComponent("process-identity.json")
        try? fm.createDirectory(at: supportDir, withIntermediateDirectories: true)
        try? JSONEncoder().encode(identities).write(to: identityURL, options: .atomic)
        try? JSONEncoder().encode(d).write(to: pidsURL, options: .atomic)
    }

    private func cleanupOrphans() {
        let identityURL = supportDir.appendingPathComponent("process-identity.json")
        guard let data = try? Data(contentsOf: pidsURL),
              let ids = try? JSONDecoder().decode([String: pid_t].self, from: data),
              let saved = try? Data(contentsOf: identityURL),
              let identities = try? JSONDecoder().decode([String: String].self, from: saved) else { return }
        for role in ["server", "blender"] {
            guard let pid = ids[role], pid > 1, let expected = identities[role],
                  processIdentity(pid, parent: 1) == expected else { continue }
            kill(pid, SIGTERM)
        }
        try? fm.removeItem(at: pidsURL)
    }

    private func terminateSync(_ p: Process?) {
        guard let p else { return }
        let pid = p.processIdentifier
        if p.isRunning { p.terminate() }
        for _ in 0..<30 {
            if !p.isRunning || kill(pid, 0) != 0 { return }
            usleep(50_000)
        }
        kill(pid, SIGKILL)
    }

    private func tail(_ url: URL?) -> String {
        guard let url, let data = try? Data(contentsOf: url) else { return "" }
        let s = String(decoding: data.suffix(600), as: UTF8.self)
        return "\n" + s.trimmingCharacters(in: .whitespacesAndNewlines)
    }
}
