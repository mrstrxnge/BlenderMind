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

private enum WorkspacePanel: String, CaseIterable {
    case resident = "Bewohner", chat = "Gespräch", log = "Diagnose"
    var symbol: String {
        switch self {
        case .resident: return "person.crop.circle"
        case .chat: return "bubble.left.and.bubble.right"
        case .log: return "waveform.path.ecg"
        }
    }
}

struct ContentView: View {
    @EnvironmentObject private var engine: Engine
    @State private var panel: WorkspacePanel? = .resident
    @State private var confirmNew = false
    @State private var chatText = ""
    @State private var unread = 0
    @FocusState private var typing: Bool
    private let accent = Color(red: 0.65, green: 0.91, blue: 0.71)
    private let ink = Color(red: 0.055, green: 0.079, blue: 0.085)
    private var mapName: String {
        engine.maps.first(where: { $0.id == engine.activeMapId })?.name ?? engine.activeMapId
    }

    var body: some View {
        if engine.nativeMode {
            VStack(alignment: .leading, spacing: 22) {
                Text("BlenderMind   /   Native").font(.largeTitle.bold())
                Text("Vorschau · Eine Szene für Spiel und Bau · Eigenes Profil je Karte")
                Picker("Modell", selection: $engine.modelId) {
                    ForEach(engine.models) { model in Text(model.label).tag(model.id) }
                }.disabled(engine.running)
                Button("Native .blend öffnen …") { engine.chooseNative() }
                    .buttonStyle(.borderedProminent).disabled(engine.running || engine.models.isEmpty)
                Text(engine.status)
                Text("Enter  Chat     Leertaste  Pause     B  Baumodus     WASD + Maus  Beobachten")
                Text("Vor dem Beenden die gewünschte Version im Baumodus sichern und Blender schließen.")
                    .foregroundStyle(.secondary)
            }.padding(40)
        } else {
            legacy
        }
    }

    private var legacy: some View {
        HStack(spacing: 0) {
            rail
            VStack(spacing: 0) {
                header
                HStack(spacing: 0) {
                    GameView(controller: engine.game)
                        .frame(maxWidth: .infinity, maxHeight: .infinity)
                        .overlay(alignment: .bottomLeading) {
                            if !engine.showMapMenu {
                                Text("WASD   Bewegen     ·     Klick   Mausblick     ·     Esc   Cursor")
                                    .font(.caption).padding(10).background(.black.opacity(0.55), in: Capsule())
                                    .padding(16).allowsHitTesting(false)
                            }
                        }
                        .overlay { if engine.showMapMenu { library } }
                        .clipShape(RoundedRectangle(cornerRadius: 18))
                    if let panel, !engine.showMapMenu {
                        inspector(panel).frame(width: 318).padding(.leading, 16)
                    }
                }
                HStack {
                    Text(engine.status).lineLimit(1).help(engine.status)
                    Spacer()
                    Text("Schritt \(engine.tick)").monospacedDigit()
                }.font(.caption).foregroundStyle(.secondary).padding(.vertical, 12)
            }.padding(.horizontal, 18)
        }
        .background(ink).preferredColorScheme(.dark).tint(accent)
        .onChange(of: engine.chat.count) { old, new in
            if new > old, panel != .chat, engine.chat.last?.von == "wesen" { unread += 1 }
        }
        .onChange(of: engine.showMapMenu) { _, open in
            if open { engine.game.exitLookMode() }
        }
        .alert("Neu beginnen?", isPresented: $confirmNew) {
            Button("Abbrechen", role: .cancel) {}
            Button("Neu beginnen", role: .destructive) { engine.newLife() }
        } message: { Text("Das bisherige Leben wird archiviert. Ein neues Profil wird angelegt.") }
    }

    private var rail: some View {
        VStack(spacing: 16) {
            Image(systemName: "cube.transparent.fill").font(.system(size: 26)).foregroundStyle(accent).padding(.bottom, 20)
            railButton("map", "Karten", engine.showMapMenu) {
                engine.game.exitLookMode()
                engine.showMapMenu.toggle()
            }
            railButton("viewfinder", "Nur Welt", panel == nil && !engine.showMapMenu) {
                engine.showMapMenu = false
                panel = nil
            }
            ForEach(WorkspacePanel.allCases, id: \.self) { item in
                railButton(item.symbol, item.rawValue, panel == item && !engine.showMapMenu) {
                    engine.game.exitLookMode()
                    let close = panel == item && !engine.showMapMenu
                    engine.showMapMenu = false
                    panel = close ? nil : item
                    if item == .chat { unread = 0; typing = !close }
                }.overlay(alignment: .topTrailing) {
                    if item == .chat && unread > 0 {
                        Text("\(unread)").font(.caption2.bold()).foregroundStyle(ink)
                            .padding(4).background(accent, in: Circle()).allowsHitTesting(false)
                    }
                }
            }
            Spacer()
            railButton("arrow.counterclockwise", "Neues Leben", false) { confirmNew = true }
        }
        .padding(.vertical, 22).frame(width: 72).background(.black.opacity(0.23))
    }

    private func railButton(_ icon: String, _ label: String, _ active: Bool,
                            action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Image(systemName: icon).font(.system(size: 18, weight: .medium))
                .frame(width: 44, height: 44)
                .foregroundStyle(active ? ink : Color.white.opacity(0.74))
                .background(active ? accent : Color.clear, in: RoundedRectangle(cornerRadius: 13))
                .contentShape(Rectangle())
        }.buttonStyle(.plain).help(label).accessibilityLabel(Text(label))
    }

    private var header: some View {
        HStack(spacing: 16) {
            Text("BlenderMind").font(.title2.bold())
            Divider().frame(height: 18)
            Text(mapName).lineLimit(1).foregroundStyle(.secondary)
            Spacer()
            Circle().fill(engine.running ? (engine.paused ? Color.orange : accent) : Color.gray).frame(width: 8,height: 8)
            Text(engine.running ? (engine.paused ? "Pausiert" : "Live") : "Bereit").font(.callout)
            if engine.models.count > 1 {
                Picker("LLM", selection: Binding(get: { engine.modelId }, set: { engine.selectModel($0) })) {
                    ForEach(engine.models) { model in Text(model.label).tag(model.id) }
                }.labelsHidden().frame(width: 190).help("LLM wechseln (wird beim Laufen neu gestartet, Welt bleibt)")
            }
            if engine.running {
                Button(engine.paused ? "Weiter" : "Pause") { engine.togglePause() }
                Button("Stopp") { engine.stop() }
            } else {
                Button("Starten") { engine.showMapMenu = false; engine.start() }
                    .buttonStyle(.borderedProminent).foregroundStyle(ink)
            }
        }.frame(height: 72)
    }

    private var library: some View {
        ZStack(alignment: .leading) {
            LinearGradient(colors: [ink.opacity(0.99),ink.opacity(0.88),ink.opacity(0.15)],
                           startPoint: .leading,endPoint: .trailing)
            VStack(alignment: .leading,spacing: 18) {
                Text("Welten").font(.system(size: 42,weight: .bold,design: .rounded))
                Text("Wähle die Karte für deinen Bewohner.").foregroundStyle(.secondary)
                ScrollView {
                    VStack(spacing: 10) {
                        ForEach(engine.maps) { map in
                            HStack(spacing: 12) {
                                Button {
                                    engine.chooseMap(map.id)
                                } label: {
                                    HStack(spacing: 14) {
                                        Image(systemName: map.isBuiltin ? "mountain.2.fill" : "square.3.layers.3d")
                                            .foregroundStyle(accent).font(.title2)
                                        VStack(alignment: .leading, spacing: 5) {
                                            Text(map.name).font(.headline)
                                            Text(map.id == engine.activeMapId ? "Aktuelle Welt" :
                                                 (map.isBuiltin ? "Mitgeliefert" : "Eigene Karte"))
                                                .font(.caption).foregroundStyle(.secondary)
                                        }
                                        Spacer()
                                        Image(systemName: "arrow.right")
                                    }.contentShape(Rectangle())
                                }.buttonStyle(.plain)
                                if engine.hasSource(map.id) {
                                    Button { engine.editMap(map.id) } label: { Image(systemName: "pencil") }.help("In Blender bearbeiten")
                                }
                                if engine.hasLiveBlend(map.id) {
                                    Button { engine.openLiveView(map.id) } label: { Image(systemName: "video") }.help("Blender-Liveansicht")
                                }
                            }.padding(18).background(.white.opacity(0.08),in: RoundedRectangle(cornerRadius: 16))
                            .overlay(RoundedRectangle(cornerRadius: 16).stroke(map.id == engine.activeMapId ? accent.opacity(0.65) : Color.clear))
                        }
                    }.padding(1)
                }
                Button("Native .blend · Vorschau") { engine.enterNative() }
                    .disabled(engine.running)
                Button("Kartenordner öffnen") {
                    let dir = engine.supportDir.appendingPathComponent("maps")
                    try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
                    NSWorkspace.shared.open(dir)
                }
            }.frame(width: 410).padding(44)
        }
    }

    private func inspector(_ selection: WorkspacePanel) -> some View {
        VStack(alignment: .leading, spacing: 16) {
            HStack {
                Text(selection.rawValue).font(.title2.bold())
                Spacer()
                Button { panel = nil } label: { Image(systemName: "sidebar.right") }
                    .buttonStyle(.plain).help("Seitenleiste schließen")
            }
            switch selection {
            case .resident: profile
            case .chat: conversation
            case .log: diagnostics
            }
        }.padding(18).frame(maxHeight: .infinity,alignment: .topLeading)
         .background(.white.opacity(0.048),in: RoundedRectangle(cornerRadius: 18))
    }

    private var profile: some View {
        ScrollView {
            VStack(alignment: .leading,spacing: 16) {
                if let image = engine.povImage {
                    Image(nsImage: image).resizable().scaledToFit()
                        .clipShape(RoundedRectangle(cornerRadius: 12))
                        .overlay(alignment: .bottomLeading) {
                            Text("Sicht des Wesens").font(.caption).padding(6)
                                .background(.black.opacity(0.6),in: Capsule()).padding(8)
                        }
                }
                if let life = engine.reading {
                    Label(life.sleep ? "Schläft" : "Wach",systemImage: life.sleep ? "moon.fill" : "sun.max.fill")
                        .foregroundStyle(accent)
                    if let focus = life.focusName { row("Im Blick",focus) }
                    meter("Aktivierung",life.arousal)
                    meter("Selbstvertrauen",life.confidence)
                    meter("Mentale Belastung",life.mental)
                    meter("Langeweile",engine.boredom/100)
                    row("Stimmung",String(format: "%+.2f",life.mood))
                } else {
                    Text("Die Messwerte erscheinen nach dem ersten Schritt.").font(.callout).foregroundStyle(.secondary)
                }
                if let data = engine.selfData {
                    Divider()
                    Text("Persönlichkeit").font(.headline)
                    if !data.selbstbild.isEmpty { Text(data.selbstbild).font(.callout) }
                    row("Eigenschaften",data.eigenschaften.joined(separator: ", "))
                    row("Interessen",data.interessen.joined(separator: ", "))
                    row("Mag",data.mag.joined(separator: ", "))
                    row("Mag nicht",data.mag_nicht.joined(separator: ", "))
                    row("Vorhaben",data.vorhaben.joined(separator: ", "))
                }
            }.frame(maxWidth: .infinity,alignment: .leading)
        }
    }

    private func meter(_ name: String,_ number: Double) -> some View {
        VStack(spacing: 5) {
            HStack { Text(name); Spacer(); Text(number,format: .percent.precision(.fractionLength(0))).monospacedDigit() }
            ProgressView(value: min(1,max(0,number))).tint(accent)
        }.font(.callout)
    }

    private func row(_ name: String,_ value: String) -> some View {
        VStack(alignment: .leading,spacing: 4) {
            Text(name).font(.caption).foregroundStyle(.secondary)
            Text(value.isEmpty ? "—" : value).font(.callout).textSelection(.enabled)
        }
    }

    private var conversation: some View {
        VStack(spacing: 12) {
            ScrollViewReader { reader in
                ScrollView {
                    LazyVStack(alignment: .leading,spacing: 12) {
                        ForEach(Array(engine.chat.enumerated()),id: \.offset) { _, m in
                            if m.von == "system" {
                                Text(m.text).font(.caption).foregroundStyle(.secondary)
                            } else { bubble(m.von == "beobachter",m.text) }
                        }
                        ForEach(Array(engine.pendingChat.enumerated()),id: \.offset) { _, t in
                            bubble(true,t).opacity(0.6)
                        }
                        Color.clear.frame(height: 1).id("end")
                    }
                }
                .onAppear { reader.scrollTo("end",anchor: .bottom) }
                .onChange(of: engine.chat.count + engine.pendingChat.count) { _,_ in reader.scrollTo("end",anchor: .bottom) }
            }
            HStack {
                TextField("Nachricht",text: $chatText).textFieldStyle(.plain).focused($typing).onSubmit(sendChat)
                Button(action: sendChat) { Image(systemName: "arrow.up.circle.fill").font(.title2) }
                    .buttonStyle(.plain).foregroundStyle(accent)
                    .disabled(!engine.running || chatText.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
            }.padding(12).background(.black.opacity(0.2),in: RoundedRectangle(cornerRadius: 14))
        }
    }

    private func bubble(_ mine: Bool,_ text: String) -> some View {
        Text(text).font(.callout).textSelection(.enabled).padding(11)
            .foregroundStyle(mine ? ink : Color.white)
            .background(mine ? accent : Color.white.opacity(0.09),in: RoundedRectangle(cornerRadius: 14))
            .frame(maxWidth: .infinity,alignment: mine ? .trailing : .leading)
    }

    private func sendChat() {
        guard engine.running, !chatText.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else { return }
        engine.sendChat(chatText)
        chatText = ""
    }

    private var diagnostics: some View {
        ScrollView {
            LazyVStack(alignment: .leading,spacing: 14) {
                row("Anzeige und Modell",String(format: "%.0f FPS · %.1f s pro Entscheidung",engine.fps,engine.lastLatency))
                if let life = engine.reading { row("Ereignisse",String(life.events)) }
                ForEach(engine.decisionScores.keys.sorted(),id: \.self) { key in
                    row(key,String(format:"%.2f",engine.decisionScores[key] ?? 0))
                }
                ForEach(Array(engine.rows.suffix(60).reversed()),id: \.tick) { entry in
                    Divider()
                    Text("Schritt \(entry.tick) · \(actionLine(entry))").font(.headline)
                    if let detail = entry.result.message { Text(detail).font(.callout) }
                    if let text = entry.action.denken, !text.isEmpty { Text(text).font(.caption).foregroundStyle(.secondary) }
                    if let text = entry.action.merk, !text.isEmpty { row("Notiz",text) }
                    if let error = entry.error { Text(error).foregroundStyle(.orange) }
                }
            }.frame(maxWidth: .infinity,alignment: .leading)
        }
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
}
