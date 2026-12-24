import AppKit
import Combine
import Foundation

struct TaskDef: Codable, Identifiable, Hashable {
    let id: String
    let titel: String
    let text: String
    let max_ticks: Int
    let predicate: String
}

struct ModelDef: Codable, Identifiable, Hashable {
    let id: String
    let label: String
    let model: String
    let mmproj: String
}

struct LogRow: Codable {
    struct ActionDef: Codable {
        let denken: String?
        let sagen: String?
        let aktion: String?
        let richtung_grad: Int?
        let dauer_s: Double?
        let ziel: String?
    }

    struct ResultDef: Codable {
        let moved_m: Double?
        let collided: Bool?
        let message: String?
    }

    let tick: Int
    let x: Double?
    let y: Double?
    let yaw: Double?
    let action: ActionDef
    let result: ResultDef
    let latency_s: Double?
    let out_tokens: Int?
    let error: String?
}

struct MetaDef: Codable {
    let success: Bool?
    let ticks: Int?
    let error: String?
    let duration_s: Double?
    let latency_p50: Double?
}

final class Engine: ObservableObject {
    static let shared = Engine()

    @Published var running = false
    @Published var status = "Bereit."
    @Published var povImage: NSImage?
    @Published var rows: [LogRow] = []
    @Published var finishText = ""
    @Published var tasks: [TaskDef] = []
    @Published var models: [ModelDef] = []
    @Published var taskId = "" { didSet { if oldValue != taskId { applyTaskDefaults() } } }
    @Published var taskText = ""
    @Published var modelId = ""
    @Published var maxTicks = 40

    private var server: Process?
    private var blender: Process?
    private var pollTimer: Timer?
    private var runDir: URL?
    private var serverLogURL: URL?
    private var blenderLogURL: URL?
    private var logOffset: UInt64 = 0
    private var lastPOVMod: Date?
    private let fm = FileManager.default

    let supportDir: URL = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
        .appendingPathComponent("BlenderMind", isDirectory: true)
    private var pidsURL: URL { supportDir.appendingPathComponent("pids.json") }

    init() {
        loadConfig()
        cleanupOrphans()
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
        let bundled = resourceURL("bin/llama-server")
        return fm.fileExists(atPath: bundled.path) ? bundled : URL(fileURLWithPath: "/opt/homebrew/bin/llama-server")
    }

    private func blenderURL() -> URL {
        let bundled = resourceURL("Blender.app/Contents/MacOS/Blender")
        return fm.fileExists(atPath: bundled.path) ? bundled : URL(fileURLWithPath: "/Applications/Blender.app/Contents/MacOS/Blender")
    }

    // MARK: - Konfiguration

    func loadConfig() {
        if let data = try? Data(contentsOf: resourceURL("tasks.json")),
           let t = try? JSONDecoder().decode([TaskDef].self, from: data) {
            tasks = t
            if let f = t.first { taskId = f.id; taskText = f.text; maxTicks = f.max_ticks }
        }
        if let data = try? Data(contentsOf: resourceURL("models/manifest.json")),
           let m = try? JSONDecoder().decode([ModelDef].self, from: data) {
            models = m.filter { fm.fileExists(atPath: resourceURL("models/\($0.model)").path) }
            if let f = models.first { modelId = f.id }
        }
        if models.isEmpty {
            status = "Keine Modelldateien gefunden — models/manifest.json prüfen."
        }
    }

    private func applyTaskDefaults() {
        guard let t = tasks.first(where: { $0.id == taskId }) else { return }
        taskText = t.text
        if !running { maxTicks = t.max_ticks }
    }

    // MARK: - Start / Stopp

    func start() {
        guard !running else { return }
        guard let model = models.first(where: { $0.id == modelId }) else {
            status = "Kein Modell gefunden. Modelldateien in Resources/models/ fehlen."
            return
        }
        rows = []
        finishText = ""
        povImage = nil
        logOffset = 0
        lastPOVMod = nil
        let stamp = Int(Date().timeIntervalSince1970)
        let dir = supportDir.appendingPathComponent("runs/\(stamp)-\(taskId)", isDirectory: true)
        do {
            try fm.createDirectory(at: dir, withIntermediateDirectories: true)
        } catch {
            status = "Lauf-Ordner nicht anlegbar: \(error.localizedDescription)"
            return
        }
        runDir = dir
        let port = freePort()
        startServer(model: model, port: port, dir: dir) { [weak self] ok in
            guard let self else { return }
            if !ok {
                self.status = "Modell-Server antwortet nicht." + self.tail(self.serverLogURL)
                self.stop()
                return
            }
            self.status = "Modell bereit — Welt startet …"
            let text = self.taskText.trimmingCharacters(in: .whitespacesAndNewlines)
            self.startBlender(port: port, dir: dir, taskText: text.isEmpty ? (self.tasks.first(where: { $0.id == self.taskId })?.text ?? "") : text)
        }
    }

    private func startServer(model: ModelDef, port: Int, dir: URL, done: @escaping (Bool) -> Void) {
        let logURL = dir.appendingPathComponent("server.log")
        serverLogURL = logURL
        fm.createFile(atPath: logURL.path, contents: nil)
        let fh = try? FileHandle(forWritingTo: logURL)
        let p = Process()
        p.executableURL = llamaURL()
        p.arguments = [
            "-m", resourceURL("models/\(model.model)").path,
            "--mmproj", resourceURL("models/\(model.mmproj)").path,
            "--port", "\(port)", "-ngl", "99", "-c", "8192", "--no-warmup", "--host", "127.0.0.1",
        ]
        p.standardOutput = fh
        p.standardError = fh
        p.terminationHandler = { [weak self] proc in
            DispatchQueue.main.async {
                guard let self, self.server === proc, self.running, self.blender == nil else { return }
                self.status = "Modell-Server unerwartet beendet (Code \(proc.terminationStatus))."
            }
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
        startPolling()
        writePids()
        waitForServer(port: port, attempts: 240, done: done)
    }

    private func waitForServer(port: Int, attempts: Int, done: @escaping (Bool) -> Void) {
        guard attempts > 0, running else { done(false); return }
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
                if ok {
                    done(true)
                } else {
                    DispatchQueue.main.asyncAfter(deadline: .now() + 0.5) {
                        self?.waitForServer(port: port, attempts: attempts - 1, done: done)
                    }
                }
            }
        }.resume()
    }

    private func startBlender(port: Int, dir: URL, taskText: String) {
        let logURL = dir.appendingPathComponent("blender.log")
        blenderLogURL = logURL
        fm.createFile(atPath: logURL.path, contents: nil)
        let b = Process()
        b.executableURL = blenderURL()
        b.arguments = [
            "-b", "--python-exit-code", "1",
            resourceURL("world/world.blend").path,
            "-P", resourceURL("agent/loop.py").path,
            "--",
            "--task-id", taskId,
            "--task-text", taskText,
            "--max-ticks", "\(maxTicks)",
            "--server", "http://127.0.0.1:\(port)",
            "--model-label", modelId,
            "--run-dir", dir.path,
            "--godview",
        ]
        let fh = try? FileHandle(forWritingTo: logURL)
        b.standardOutput = fh
        b.standardError = fh
        b.terminationHandler = { [weak self] proc in
            DispatchQueue.main.async { self?.blenderFinished(code: proc.terminationStatus) }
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

    private func blenderFinished(code: Int32) {
        poll()
        if code == 0 {
            status = finishText.isEmpty ? "Fertig." : finishText
        } else {
            status = "Blender endete mit Code \(code)." + tail(blenderLogURL)
        }
        terminateSync(server)
        server = nil
        blender = nil
        pollTimer?.invalidate()
        pollTimer = nil
        running = false
        try? fm.removeItem(at: pidsURL)
    }

    func stop() {
        pollTimer?.invalidate()
        pollTimer = nil
        terminateSync(blender)
        terminateSync(server)
        blender = nil
        server = nil
        if running { status = "Gestoppt." }
        running = false
        try? fm.removeItem(at: pidsURL)
    }

    private func terminateSync(_ p: Process?) {
        guard let p else { return }
        let pid = p.processIdentifier
        if p.isRunning { p.terminate() }
        for _ in 0..<30 {
            if kill(pid, 0) != 0 { return }
            usleep(50_000)
        }
        kill(pid, SIGKILL)
    }

    func openWorldView() {
        let p = Process()
        p.executableURL = blenderURL()
        p.arguments = [resourceURL("world/world.blend").path]
        try? p.run()
    }

    // MARK: - Polling

    private func startPolling() {
        pollTimer?.invalidate()
        pollTimer = Timer.scheduledTimer(withTimeInterval: 0.5, repeats: true) { [weak self] _ in
            self?.poll()
        }
    }

    private func poll() {
        guard let dir = runDir else { return }
        // POV
        let cur = dir.appendingPathComponent("current.png")
        if let attrs = try? fm.attributesOfItem(atPath: cur.path),
           let mod = attrs[.modificationDate] as? Date, mod != lastPOVMod {
            lastPOVMod = mod
            if let img = NSImage(contentsOf: cur) { povImage = img }
        }
        // neue Logzeilen
        let logURL = dir.appendingPathComponent("log.jsonl")
        if let fh = try? FileHandle(forReadingFrom: logURL) {
            defer { try? fh.close() }
            if (try? fh.seek(toOffset: logOffset)) != nil, let data = try? fh.readToEnd(), !data.isEmpty {
                let text = String(decoding: data, as: UTF8.self)
                let parts = text.split(separator: "\n", omittingEmptySubsequences: false)
                var consumed = data.count
                if let last = parts.last, !last.isEmpty { consumed -= last.utf8.count }
                for line in parts.dropLast() where !line.isEmpty {
                    if let d = line.data(using: .utf8), let row = try? JSONDecoder().decode(LogRow.self, from: d) {
                        rows.append(row)
                    }
                }
                logOffset += UInt64(consumed)
            }
        }
        // meta.json
        let metaURL = dir.appendingPathComponent("meta.json")
        if let data = try? Data(contentsOf: metaURL), let meta = try? JSONDecoder().decode(MetaDef.self, from: data) {
            if let err = meta.error, !err.isEmpty {
                finishText = "Fehler: " + String(err.suffix(400))
            } else if let s = meta.success {
                finishText = s ? "Fertig: Aufgabe gelöst in \(meta.ticks ?? 0) Ticks" : "Fertig: nicht gelöst (\(meta.ticks ?? 0) Ticks)"
            }
        }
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

    private func writePids() {
        var d: [String: Int] = [:]
        if let s = server, s.isRunning { d["server"] = Int(s.processIdentifier) }
        if let b = blender, b.isRunning { d["blender"] = Int(b.processIdentifier) }
        if let data = try? JSONSerialization.data(withJSONObject: d) {
            try? fm.createDirectory(at: supportDir, withIntermediateDirectories: true)
            try? data.write(to: pidsURL)
        }
    }

    private func cleanupOrphans() {
        guard let data = try? Data(contentsOf: pidsURL),
              let d = try? JSONSerialization.jsonObject(with: data) as? [String: Int] else { return }
        for (_, pid) in d where kill(pid_t(pid), 0) == 0 {
            let ps = Process()
            ps.executableURL = URL(fileURLWithPath: "/bin/ps")
            ps.arguments = ["-p", "\(pid)", "-o", "command="]
            let pipe = Pipe()
            ps.standardOutput = pipe
            try? ps.run()
            ps.waitUntilExit()
            let out = String(decoding: pipe.fileHandleForReading.readDataToEndOfFile(), as: UTF8.self)
            if out.contains("llama-server") || out.contains("Blender") {
                kill(pid_t(pid), SIGTERM)
            }
        }
        try? fm.removeItem(at: pidsURL)
    }

    private func tail(_ url: URL?) -> String {
        guard let url, let data = try? Data(contentsOf: url) else { return "" }
        let s = String(decoding: data.suffix(600), as: UTF8.self)
        return "\n" + s.trimmingCharacters(in: .whitespacesAndNewlines)
    }
}
