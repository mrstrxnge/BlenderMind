import AppKit
import Combine
import Foundation
import Darwin

@MainActor
final class FoundationController: ObservableObject {
    static let shared = FoundationController()
    private let env = ProcessInfo.processInfo.environment

    let testModel = ProcessInfo.processInfo.environment["BM_FOUNDATION_TEST_MODEL"] == "1"

    @Published var rootPath: String
    @Published var blenderPath: String
    @Published var worldPath: String
    @Published var serverURL: String
    @Published private(set) var state: FoundationState?
    @Published private(set) var image: NSImage?
    @Published private(set) var running = false
    @Published private(set) var stopping = false
    @Published private(set) var status = "Verbindungen konfigurieren und starten."
    @Published private(set) var pendingCount = 0
    @Published private(set) var runDirectory: URL?

    private var process: Process?
    private var timer: Timer?
    private var logFile: FileHandle?
    private var session = ""
    private var sequence = 0
    private var pending: Set<Int> = []
    private var lastFrame: String?
    private var stopRequestedAt: Date?
    private var terminateSent = false
    private var startedAt: Date?
    private var lastHeartbeat: Date?

    init() {
        let e = ProcessInfo.processInfo.environment
        let root = e["BM_FOUNDATION_ROOT"] ?? FileManager.default.currentDirectoryPath
        rootPath = root
        blenderPath = e["BM_FOUNDATION_BLENDER"] ?? "/Applications/Blender.app/Contents/MacOS/Blender"
        worldPath = e["BM_FOUNDATION_WORLD"] ?? URL(fileURLWithPath: root).appendingPathComponent("world").path
        serverURL = e["BM_FOUNDATION_SERVER"] ?? "http://127.0.0.1:8080"
    }

    @Published var startXY = ""

    func chooseBlend() {
        let panel = NSOpenPanel()
        panel.canChooseDirectories = false
        panel.allowsMultipleSelection = false
        if panel.runModal() == .OK, let url = panel.url, url.pathExtension.lowercased() == "blend" {
            worldPath = url.path
        }
    }

    func start() {
        guard process == nil else { return }
        let fm = FileManager.default
        let root = URL(fileURLWithPath: rootPath, isDirectory: true)
        let source = URL(fileURLWithPath: worldPath)
        let direct = source.pathExtension.lowercased() == "blend"
        let world = direct ? source.deletingLastPathComponent() : source
        let script = root.appendingPathComponent("agent/foundation.py")
        let scene = world.appendingPathComponent("world.blend")
        guard fm.isExecutableFile(atPath: blenderPath),
              fm.fileExists(atPath: script.path),
              direct ? fm.fileExists(atPath: source.path) :
                (fm.fileExists(atPath: scene.path) && fm.fileExists(atPath: world.appendingPathComponent("city.json").path)) else {
            status = "Blender, Projektordner oder Kartenpaket fehlt."
            return
        }
        guard let url = URLComponents(string: serverURL), url.scheme == "http",
              let host = url.host, ["127.0.0.1", "localhost", "::1", "[::1]"].contains(host),
              url.user == nil, url.password == nil, url.query == nil, url.fragment == nil,
              url.path.isEmpty || url.path == "/" else {
            status = "Bitte eine lokale HTTP-Modelladresse angeben."
            return
        }
        session = UUID().uuidString.lowercased()
        let dir = fm.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("BlenderMind/Foundation/runs", isDirectory: true)
            .appendingPathComponent(session, isDirectory: true)
        do {
            try fm.createDirectory(at: dir, withIntermediateDirectories: true)
            try FoundationIPC.heartbeat(session: session, directory: dir)
            lastHeartbeat = Date()
            let log = dir.appendingPathComponent("blender.log")
            try Data().write(to: log)
            logFile = try FileHandle(forWritingTo: log)
            let p = Process()
            p.executableURL = URL(fileURLWithPath: blenderPath)
            p.currentDirectoryURL = root
            let initial = direct ? ["-b", "-Y", "--factory-startup"] : ["-b", scene.path]
            p.arguments = initial + ["--python-exit-code", "1",
                           "-P", script.path, "--", "--session", session,
                           "--run-dir", dir.path, "--world-dir", world.path,
                           "--server", serverURL, "--require-host", "--resident", "--profile-dir",
                           dir.deletingLastPathComponent().deletingLastPathComponent().appendingPathComponent("profiles").path]
            var childEnv = env
            if direct {
                p.arguments = (p.arguments ?? []) + ["--source", source.path]
                childEnv["BM_SPAWN"] = startXY.isEmpty ? nil : startXY
            }
            p.environment = childEnv
            p.standardOutput = logFile
            p.standardError = logFile
            p.terminationHandler = { [weak self] ended in
                Task { @MainActor in self?.finished(ended) }
            }
            try p.run()
            process = p
            runDirectory = dir
            state = nil
            image = nil
            lastFrame = nil
            sequence = 0
            pending.removeAll()
            pendingCount = 0
            stopRequestedAt = nil
            terminateSent = false
            startedAt = Date()
            running = true
            stopping = false
            status = "Blender startet …"
            timer?.invalidate()
            let t = Timer(timeInterval: 0.2, repeats: true) { [weak self] _ in
                Task { @MainActor in self?.poll() }
            }
            RunLoop.main.add(t, forMode: .common)
            timer = t
        } catch {
            try? logFile?.close()
            logFile = nil
            status = "Start fehlgeschlagen: \(error.localizedDescription)"
        }
    }

    @discardableResult
    func send(_ kind: String, text: String = "") -> Bool {
        guard running, (!stopping || kind == "stop"), let dir = runDirectory else { return false }
        let n = sequence + 1
        do {
            try FoundationIPC.command(.init(session: session, sequence: n, kind: kind, text: text), directory: dir)
            sequence = n
            pending.insert(n)
            pendingCount = pending.count
            return true
        } catch {
            status = "Befehl nicht geschrieben: \(error.localizedDescription)"
            return false
        }
    }

    func stop() {
        guard running, !stopping else { return }
        _ = send("stop")
        stopping = true
        stopRequestedAt = Date()
        status = "Stop angefordert …"
    }

    func poll() {
        guard let dir = runDirectory else { return }
        if running, lastHeartbeat.map({ Date().timeIntervalSince($0) >= 2 }) ?? true {
            do {
                try FoundationIPC.heartbeat(session: session, directory: dir)
                lastHeartbeat = Date()
            } catch {
                status = "Verbindung zur Sitzung nicht schreibbar."
            }
        }
        if let latest = try? FoundationIPC.decode(FoundationState.self, from: dir.appendingPathComponent("state.json")),
           latest.version == 1, latest.session == session, latest.pose.count == 3,
           latest.pose.allSatisfy({ $0.isFinite }),
           latest.revision > (state?.revision ?? 0) {
            let changedPhase = latest.phase != state?.phase || latest.model != state?.model
            state = latest
            if changedPhase && !stopping && latest.error.isEmpty {
                status = switchLabel(latest.phase)
            }
            var frameURL = FoundationIPC.frameURL(latest, directory: dir)
            if let view = latest.viewFrame, view.range(of: "^frames/view_[0-9]+[.]png$", options: .regularExpression) != nil {
                frameURL = dir.appendingPathComponent(view)
            }
            if frameURL?.path != lastFrame, let url = frameURL,
               let next = NSImage(contentsOf: url) {
                image = next
                lastFrame = url.path
            }
        }
        for n in pending.sorted() {
            if let ack = try? FoundationIPC.ack(n, directory: dir), ack.version == 1,
               ack.session == session, ack.sequence == n {
                pending.remove(n)
                if !ack.accepted { status = "Befehl abgelehnt: \(ack.reason)" }
            }
        }
        pendingCount = pending.count
        if let p = process, p.isRunning, let requested = stopRequestedAt {
            let elapsed = Date().timeIntervalSince(requested)
            // Blender can be inside a synchronous render. Give it a graceful window.
            if elapsed > 10, !terminateSent {
                p.terminate()
                terminateSent = true
                status = "Blender reagiert nicht — beende Prozess."
            } else if elapsed > 13 {
                kill(p.processIdentifier, SIGKILL)
            }
        } else if running, let s = state {
            if !s.error.isEmpty { status = s.error }
            else if Date().timeIntervalSince1970 - s.heartbeat > 10 {
                status = "Keine aktuelle Statusmeldung — Blender rendert oder wartet."
            }
        } else if running, let start = startedAt, Date().timeIntervalSince(start) > 10 {
            status = "Blender wartet auf Initialisierung. Log im Sitzungsordner."
        }
    }

    private func switchLabel(_ phase: String) -> String {
        switch phase {
        case "starting": return "Blender initialisiert …"
        case "rendering": return "Kamerabild wird gerendert …"
        case "checking_model": return "Modellverbindung wird geprüft …"
        case "thinking": return "Modell verarbeitet das Kamerabild …"
        case "ready": return "Controller bereit."
        case "paused": return "Bereit für Einzelschritt, Chat oder Automatik."
        case "stopped": return "Sauber beendet. Sitzung gespeichert."
        default: return phase
        }
    }

    private func finished(_ ended: Process) {
        guard process === ended else { return }
        poll()
        timer?.invalidate()
        timer = nil
        try? logFile?.close()
        logFile = nil
        process = nil
        running = false
        stopping = false
        pending.removeAll()
        pendingCount = 0
        if ended.terminationStatus == 0, state?.phase == "stopped" {
            status = "Sauber beendet. Sitzung gespeichert."
        } else {
            status = "Blender beendet (Code \(ended.terminationStatus)). \(state?.error ?? "")"
        }
    }

    func revealSession() {
        if let dir = runDirectory { NSWorkspace.shared.activateFileViewerSelecting([dir]) }
    }
}
