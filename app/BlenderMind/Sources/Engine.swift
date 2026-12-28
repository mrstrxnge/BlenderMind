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

final class Engine: ObservableObject {
    static let shared = Engine()

    @Published private(set) var running = false
    @Published private(set) var status = "Bereit."
    @Published var models: [ModelDef] = []
    @Published var modelId = ""
    /// Aufgelöste Dateipfade je Modell-ID (bundled oder Benutzerordner)
    private var modelPaths: [String: (model: URL, mmproj: URL)] = [:]
    private var server: Process?
    private var blender: Process?
    private var shuttingDown = false
    private let fm = FileManager.default

    // Only the explicitly packaged synthetic test app uses a disposable profile.
    static let isTestBundle = Bundle.main.bundleIdentifier == "com.mrstrxnge.blendermind.yardtest"
    static let versionLabel: String = {
        let info = Bundle.main.infoDictionary ?? [:]
        let version = info["CFBundleShortVersionString"] as? String ?? "?"
        let build = info["CFBundleVersion"] as? String ?? "?"
        let stamp = info["BMGitRevision"] as? String ?? "unknown"
        let git = stamp == "unknown" ? "Git unbekannt" :
            String(stamp.prefix(12)) + (stamp.hasSuffix("-dirty") ? "-dirty" : "")
        let profile = Engine.isTestBundle ? "TEST" : "PRODUKTION"
        let env = ProcessInfo.processInfo.environment
        let external = ["BM_RESOURCES", "BM_LLAMA_SERVER"].contains { env[$0]?.isEmpty == false }
        return "v\(version) (Build \(build)) · \(git) · \(profile)" + (external ? " · Override" : "")
    }()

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

    private init() { loadConfig() }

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
        return resourceURL("llama/bin/llama-server")
    }

    private func blenderURL() -> URL {
        resourceURL("Blender.app/Contents/MacOS/Blender")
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
        status = "Bereit."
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

    func chooseNative() {
        guard !running, let model = models.first(where: { $0.id == modelId }) else { return }
        let panel = NSOpenPanel()
        guard let blendType = UTType(filenameExtension: "blend") else { return }
        panel.allowedContentTypes = [blendType]
        panel.allowsMultipleSelection = false
        panel.canChooseDirectories = false
        panel.message = "Vertrauenswürdige .blend wählen. Separates Profil je Dateipfad."
        guard panel.runModal() == .OK, let source = panel.url, !running else { return }
        guard source.pathExtension.lowercased() == "blend", fm.isReadableFile(atPath: source.path) else {
            status = "Lesbare .blend-Datei auswählen."
            return
        }
        for file in [blenderURL(), llamaURL()] where !fm.isExecutableFile(atPath: file.path) {
            status = "Fehlt oder ist nicht ausführbar: " + file.path
            return
        }
        guard fm.isReadableFile(atPath: resourceURL("agent/native.py").path) else {
            status = "agent/native.py fehlt im App-Paket."
            return
        }
        guard let port = freePort() else { status = "Kein lokaler Port verfügbar."; return }
        let root = supportDir.appendingPathComponent("native-v1", isDirectory: true)
        let dir = root.appendingPathComponent("launch-" + UUID().uuidString, isDirectory: true)
        do {
            try fm.createDirectory(at: dir, withIntermediateDirectories: true,
                                   attributes: [.posixPermissions: 0o700])
        } catch { status = error.localizedDescription; return }
        shuttingDown = false
        startServer(model: model, port: port, dir: dir) { [weak self] ready in
            guard let self else { return }
            guard ready else {
                self.closeNative("Modell-Server nicht bereit. Log: " + dir.appendingPathComponent("server.log").path)
                return
            }
            let child = Process()
            child.executableURL = self.blenderURL()
            child.arguments = ["--factory-startup", "-Y", "--python-exit-code", "1",
                               "-P", self.resourceURL("agent/native.py").path, "--",
                               "--map", source.path, "--root", root.path,
                               "--app-version", Engine.versionLabel,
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
                self.status = "Blender gestartet · F3 Diagnose · B zum Bauen · zum Wechseln Blender schließen"
            } catch { self.closeNative(error.localizedDescription) }
        }
    }

    private func closeNative(_ message: String) {
        shuttingDown = true
        if let process = server, process.isRunning { process.terminate() }
        server = nil
        running = false
        status = message
    }

    func stop() {
        // Blender may contain unsaved edits. Only terminate our own server.
        closeNative("Beendet.")
    }

    private func startServer(model: ModelDef, port: Int, dir: URL, done: @escaping (Bool) -> Void) {
        let logURL = dir.appendingPathComponent("server.log")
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
            closeNative("llama-server startet nicht: \(error.localizedDescription)")
            return
        }
        server = p
        running = true
        status = "Modell lädt …"
        waitForServer(process: p, port: port, attempts: 240, done: done)
    }

    private func serverExited(_ proc: Process) {
        guard server === proc, running, !shuttingDown else { return }
        let message = "Modell-Server beendet (Status \(proc.terminationStatus))."
        if blender == nil { closeNative(message) }
        else { status = message + " Blender bleibt zum Sichern geöffnet." }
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
                    done(true)
                } else {
                    DispatchQueue.main.asyncAfter(deadline: .now() + 0.5) {
                        self.waitForServer(process: process, port: port, attempts: attempts - 1, done: done)
                    }
                }
            }
        }.resume()
    }

    // MARK: - Prozess-Hygiene

    private func freePort() -> Int? {
        let fd = socket(AF_INET, SOCK_STREAM, 0)
        guard fd >= 0 else { return nil }
        defer { close(fd) }
        var addr = sockaddr_in()
        addr.sin_family = sa_family_t(AF_INET)
        addr.sin_addr.s_addr = inet_addr("127.0.0.1")
        addr.sin_port = 0
        var len = socklen_t(MemoryLayout<sockaddr_in>.size)
        let bound = withUnsafePointer(to: &addr) {
            $0.withMemoryRebound(to: sockaddr.self, capacity: 1) { bind(fd, $0, len) }
        }
        guard bound == 0 else { return nil }
        _ = withUnsafeMutablePointer(to: &addr) {
            $0.withMemoryRebound(to: sockaddr.self, capacity: 1) { getsockname(fd, $0, &len) }
        }
        let port = Int(UInt16(bigEndian: addr.sin_port))
        return port == 0 ? nil : port
    }
}
