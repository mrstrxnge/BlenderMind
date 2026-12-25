import AppKit
import SceneKit
import SwiftUI

/// SCNView mit eigener First-Person-Steuerung: Maus bewegen = umschauen (Cursor entkoppelt).
final class GameSCNView: SCNView {
    weak var sceneCtl: SceneController?
    private var resignObserver: NSObjectProtocol?

    override var acceptsFirstResponder: Bool { true }

    override func viewDidMoveToWindow() {
        super.viewDidMoveToWindow()
        guard let w = window else { return }
        w.acceptsMouseMovedEvents = true
        w.makeFirstResponder(self)
        if let old = resignObserver { NotificationCenter.default.removeObserver(old) }
        resignObserver = NotificationCenter.default.addObserver(
            forName: NSWindow.didResignKeyNotification, object: w, queue: .main) { [weak self] _ in
            self?.sceneCtl?.exitLookMode()
        }
    }

    override func mouseDown(with event: NSEvent) {
        window?.makeFirstResponder(self)
        sceneCtl?.enterLookMode()      // Klick ins 3D-Bild → Maus-Blick an
    }

    deinit {
        if let o = resignObserver { NotificationCenter.default.removeObserver(o) }
    }
}

/// Die 3D-Ansicht: SceneKit-SCNView in First Person (Kamera = Augen des Beobachters).
struct GameView: NSViewRepresentable {
    let controller: SceneController

    func makeNSView(context: Context) -> SCNView {
        let v = GameSCNView()
        v.sceneCtl = controller
        v.scene = controller.scene
        v.pointOfView = controller.cameraNode
        v.allowsCameraControl = false
        v.autoenablesDefaultLighting = false
        v.isPlaying = false          // render on demand; SceneController schaltet isPlaying bei Bewegung an
        // MSAA ist bei der großen Szene (7 Mio Tris) teuer: Standard aus, per BM_AA umschaltbar (Tests)
        switch ProcessInfo.processInfo.environment["BM_AA"] ?? "none" {
        case "4x": v.antialiasingMode = .multisampling4X
        case "2x": v.antialiasingMode = .multisampling2X
        default: v.antialiasingMode = .none
        }
        v.backgroundColor = NSColor(calibratedRed: 0.55, green: 0.72, blue: 0.95, alpha: 1)
        v.delegate = controller
        controller.view = v
        return v
    }

    func updateNSView(_ nsView: SCNView, context: Context) {}
}

struct ContentView: View {
    @EnvironmentObject private var engine: Engine
    @State private var showSelf = true
    @State private var showChat = true
    @State private var showLog = false
    @State private var chatText = ""
    @State private var confirmNew = false

    var body: some View {
        ZStack {
            GameView(controller: engine.game)
                .ignoresSafeArea()

            VStack(spacing: 0) {
                HStack(alignment: .top, spacing: 10) {
                    if showSelf { selfPanel }
                    Spacer()
                    if showChat { chatPanel }
                }
                .padding(10)

                Spacer()

                if showLog { logPanel }
                bottomBar
            }

            if engine.showMapMenu { mapMenu }
        }
        .frame(minWidth: 980, minHeight: 640)
        .alert("Neu beginnen?", isPresented: $confirmNew) {
            Button("Abbrechen", role: .cancel) {}
            Button("Neu beginnen", role: .destructive) { engine.newLife() }
        } message: {
            Text("Das bisherige Leben (Erinnerungen, Persönlichkeit, Weltzustand) wird als mind_alt_… archiviert und ein frisches Saat-Profil startet.")
        }
    }

    // MARK: - Karten-Startmenü

    private var mapMenu: some View {
        ZStack {
            Color.black.opacity(0.55).ignoresSafeArea()
            VStack(alignment: .leading, spacing: 12) {
                Text("Karte wählen").font(.title2.bold())
                ForEach(engine.maps) { m in
                    HStack(spacing: 8) {
                        Button { engine.chooseMap(m.id) } label: {
                            HStack(spacing: 10) {
                                Image(systemName: m.isBuiltin ? "shippingbox" : "map")
                                VStack(alignment: .leading, spacing: 2) {
                                    Text(m.name).font(.headline)
                                    Text(m.isBuiltin ? "Mitgeliefert" : m.id).font(.caption).foregroundStyle(.secondary)
                                }
                                Spacer()
                                if m.id == engine.activeMapId {
                                    Image(systemName: "checkmark.circle.fill").foregroundStyle(.green)
                                }
                            }
                            .padding(10)
                            .frame(width: 430)
                            .background(RoundedRectangle(cornerRadius: 10).fill(Color.primary.opacity(0.08)))
                            .overlay(RoundedRectangle(cornerRadius: 10).stroke(Color.primary.opacity(0.18)))
                        }
                        .buttonStyle(.plain)
                        if engine.hasLiveBlend(m.id) {
                            Button { engine.openLiveView(m.id) } label: {
                                Image(systemName: "play.circle.fill").font(.title2)
                            }
                            .buttonStyle(.plain)
                            .help("Live-Ansicht in Blender öffnen (KI + Beobachter live, Originalgröße)")
                        }
                        if engine.hasSource(m.id) {
                            Button { engine.editMap(m.id) } label: {
                                Image(systemName: "pencil.circle.fill").font(.title2)
                            }
                            .buttonStyle(.plain)
                            .help("source.blend in Blender bearbeiten")
                        }
                    }
                }
                Text("Eigene Karten: source.blend in Blender ändern + speichern → App baut automatisch neu und lädt die Szene sofort neu (Hot-Reload). Stift = bearbeiten, ▶ = Live-Ansicht in Blender (KI + Beobachter in Originalgröße bewegen sich live mit).")
                    .font(.caption).foregroundStyle(.secondary).frame(width: 430, alignment: .leading)
                Text("Klick auf die Karte startet das Leben (andere Karte = App startet neu).")
                    .font(.caption2).foregroundStyle(.secondary)
            }
            .padding(22)
            .background(RoundedRectangle(cornerRadius: 16).fill(Color(nsColor: .windowBackgroundColor).opacity(0.97)))
            .overlay(RoundedRectangle(cornerRadius: 16).stroke(Color.primary.opacity(0.15)))
        }
    }

    // MARK: - Selbst-Panel

    private var selfPanel: some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack {
                Text("Bewusstsein").font(.headline)
                Spacer()
                Button { showSelf = false } label: {
                    Image(systemName: "xmark.circle.fill")
                }
                .buttonStyle(.plain)
                .foregroundStyle(.secondary)
            }
            HStack(alignment: .top, spacing: 10) {
                Group {
                    if let img = engine.povImage {
                        Image(nsImage: img)
                            .resizable()
                            .aspectRatio(4.0 / 3.0, contentMode: .fit)
                    } else {
                        RoundedRectangle(cornerRadius: 6)
                            .fill(Color.black.opacity(0.55))
                            .aspectRatio(4.0 / 3.0, contentMode: .fit)
                            .overlay(Text("POV").font(.caption2).foregroundStyle(.white.opacity(0.5)))
                    }
                }
                .frame(width: 112)
                .clipShape(RoundedRectangle(cornerRadius: 6))

                VStack(alignment: .leading, spacing: 4) {
                    Text("Langeweile").font(.caption).foregroundStyle(.secondary)
                    ProgressView(value: min(100, max(0, engine.boredom)), total: 100)
                        .tint(engine.boredom >= 70 ? .orange : .green)
                    Text("\(Int(engine.boredom.rounded()))/100").font(.caption.monospacedDigit())
                    Text("Tick \(engine.tick)").font(.caption).foregroundStyle(.secondary)
                    if engine.paused {
                        Text("PAUSE").font(.caption.weight(.bold)).foregroundStyle(.orange)
                    }
                }
            }
            if let life = engine.reading {
                DisclosureGroup("Mind Inspector") {
                    VStack(alignment: .leading, spacing: 4) {
                        row("Zustand", life.sleep ? "Schlaf" : "Wach")
                        row("Fokus", life.focusName ?? "–")
                        row("Stimmung", String(format: "%+.2f", life.mood))
                        row("Aktivierung", String(format: "%.0f %%", life.arousal * 100))
                        row("Selbstvertrauen", String(format: "%.0f %%", life.confidence * 100))
                        row("Ereignisse", String(life.events))
                        ForEach(engine.decisionScores.keys.sorted(), id: \.self) { key in
                            row(key == "rest" ? "Ruhe" : (key == "revisit" ? "Wiederbesuch" : "Erkunden"),
                                String(format: "%.2f", engine.decisionScores[key] ?? 0))
                        }
                    }
                }
            }
            if let s = engine.selfData {
                Text(s.selbstbild).font(.callout).italic().fixedSize(horizontal: false, vertical: true)
                row("Eigenschaften", s.eigenschaften.isEmpty ? "—" : s.eigenschaften.joined(separator: ", "))
                row("Mag", s.mag.isEmpty ? "—" : s.mag.joined(separator: ", "))
                row("Mag nicht", s.mag_nicht.isEmpty ? "—" : s.mag_nicht.joined(separator: ", "))
                row("Interessen", s.interessen.isEmpty ? "—" : s.interessen.joined(separator: ", "))
                row("Vorhaben", s.vorhaben.isEmpty ? "—" : s.vorhaben.joined(separator: ", "))
            } else {
                Text("Noch kein Selbst — Start drücken.").font(.caption).foregroundStyle(.secondary)
            }
        }
        .padding(12)
        .frame(width: 290, alignment: .leading)
        .background(.ultraThinMaterial, in: RoundedRectangle(cornerRadius: 12))
    }

    private func row(_ key: String, _ value: String) -> some View {
        Text("\(Text(key + ": ").font(.caption.weight(.semibold)) + Text(value).font(.caption))")
            .foregroundStyle(.primary)
            .fixedSize(horizontal: false, vertical: true)
    }

    // MARK: - Chat-Panel

    private var chatPanel: some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack {
                Text("Chat mit dem Wesen").font(.headline)
                Spacer()
                Button { showChat = false } label: {
                    Image(systemName: "xmark.circle.fill")
                }
                .buttonStyle(.plain)
                .foregroundStyle(.secondary)
            }
            ScrollViewReader { proxy in
                ScrollView {
                    VStack(alignment: .leading, spacing: 6) {
                        ForEach(Array(engine.chat.enumerated()), id: \.offset) { idx, m in
                            bubble(m.von == "beobachter", m.text).id(idx)
                        }
                        ForEach(Array(engine.pendingChat.enumerated()), id: \.offset) { _, t in
                            bubble(true, t)
                        }
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                }
                .onChange(of: engine.chat.count) { _, n in
                    if n > 0 { proxy.scrollTo(n - 1, anchor: .bottom) }
                }
            }
            .frame(maxHeight: 280)

            HStack(spacing: 6) {
                TextField("Schreib ihm etwas …", text: $chatText)
                    .textFieldStyle(.roundedBorder)
                    .onSubmit(sendChat)
                Button("Senden", action: sendChat)
                    .disabled(chatText.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty || !engine.running)
            }
        }
        .padding(12)
        .frame(width: 340)
        .background(.ultraThinMaterial, in: RoundedRectangle(cornerRadius: 12))
    }

    private func bubble(_ mine: Bool, _ text: String) -> some View {
        HStack {
            if mine { Spacer(minLength: 30) }
            Text(text)
                .font(.callout)
                .padding(.horizontal, 9)
                .padding(.vertical, 5)
                .background(RoundedRectangle(cornerRadius: 10)
                    .fill(mine ? Color.accentColor.opacity(0.32) : Color(nsColor: .controlBackgroundColor).opacity(0.9)))
                .fixedSize(horizontal: false, vertical: true)
            if !mine { Spacer(minLength: 30) }
        }
        .frame(maxWidth: .infinity, alignment: mine ? .trailing : .leading)
    }

    private func sendChat() {
        let text = chatText
        chatText = ""
        engine.sendChat(text)
    }

    // MARK: - Denk-Log

    private var logPanel: some View {
        ScrollViewReader { proxy in
            ScrollView {
                LazyVStack(alignment: .leading, spacing: 8) {
                    ForEach(Array(engine.rows.suffix(60).enumerated()), id: \.offset) { idx, r in
                        logCard(r).id(idx)
                    }
                }
                .padding(8)
            }
            .frame(height: 170)
            .background(.ultraThinMaterial, in: RoundedRectangle(cornerRadius: 10))
            .padding(.horizontal, 10)
            .padding(.bottom, 6)
            .onChange(of: engine.rows.count) { _, n in
                if n > 0 { proxy.scrollTo(min(n, 60) - 1, anchor: .bottom) }
            }
        }
    }

    private func logCard(_ row: LogRow) -> some View {
        VStack(alignment: .leading, spacing: 2) {
            Text("Tick \(row.tick) · \(actionLine(row))")
                .font(.caption.weight(.semibold))
                .foregroundStyle(.secondary)
            if let d = row.action.denken, !d.isEmpty {
                Text("💭 " + d).font(.caption).fixedSize(horizontal: false, vertical: true)
            }
            if let s = row.action.sagen, !s.isEmpty {
                Text("🗣 " + s).font(.caption).italic().fixedSize(horizontal: false, vertical: true)
            }
            if let m = row.action.merk, !m.isEmpty {
                Text("🖊 " + m).font(.caption).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
            }
            if let m = row.result.message, !m.isEmpty {
                Text("→ " + m).font(.caption2).foregroundStyle(.secondary)
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }

    private func actionLine(_ row: LogRow) -> String {
        var s = row.action.aktion ?? "?"
        if s == "gehen" || s == "drehen" {
            if let r = row.action.richtung_grad { s += " \(r)°" }
            if let d = row.action.dauer_s { s += String(format: " · %.1f s", d) }
        }
        if let z = row.action.ziel, !z.isEmpty { s += " · " + z }
        return s
    }

    // MARK: - Untere Leiste

    private var bottomBar: some View {
        HStack(spacing: 10) {
            Text("💭 " + (engine.rows.last?.action.denken ?? "…"))
                .font(.callout)
                .lineLimit(1)
                .padding(.horizontal, 10)
                .padding(.vertical, 4)
                .background(Color.black.opacity(0.35), in: Capsule())
                .foregroundStyle(.white)

            Spacer()

            toggle("Gedanken", $showLog)
            toggle("Selbst", $showSelf)
            toggle("Chat", $showChat)

            Button(engine.running ? "Stopp" : "Start") {
                if engine.running { engine.stop() } else { engine.start() }
            }
            .keyboardShortcut(.return, modifiers: [])
            .buttonStyle(.borderedProminent)

            Button(engine.paused ? "Weiter" : "Pause") { engine.togglePause() }
                .disabled(!engine.running)

            Button("Neu beginnen") { confirmNew = true }

            if engine.models.count > 1 {
                Picker("Modell", selection: $engine.modelId) {
                    ForEach(engine.models) { m in Text(m.label).tag(m.id) }
                }
                .frame(width: 170)
                .disabled(engine.running)
            }

            VStack(alignment: .trailing, spacing: 0) {
                Text(engine.status)
                    .font(.caption)
                    .lineLimit(1)
                    .frame(maxWidth: 250, alignment: .trailing)
                Text(String(format: "%.0f fps · %.1f s/Entscheidung", engine.fps, engine.lastLatency))
                    .font(.caption2)
                    .foregroundStyle(.secondary)
                Text("WASD laufen · Maus umschauen · Esc Maus frei")
                    .font(.caption2)
                    .foregroundStyle(.secondary)
            }
        }
        .padding(.horizontal, 12)
        .padding(.vertical, 8)
        .background(.ultraThinMaterial)
    }

    private func toggle(_ title: String, _ flag: Binding<Bool>) -> some View {
        Button(title) { flag.wrappedValue.toggle() }
            .buttonStyle(.bordered)
            .tint(flag.wrappedValue ? .accentColor : nil)
    }
}
