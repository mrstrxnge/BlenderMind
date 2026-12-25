import AppKit
import SwiftUI
import Charts

@main
@MainActor
struct FoundationApp: App {
    @NSApplicationDelegateAdaptor(FoundationDelegate.self) private var delegate

    var body: some Scene {
        WindowGroup("BlenderMind Foundation") {
            FoundationView(controller: .shared)
                .frame(minWidth: 1000, minHeight: 700)
        }
    }
}

@MainActor
final class FoundationDelegate: NSObject, NSApplicationDelegate {
    private var quitting = false

    func applicationDidFinishLaunching(_ notification: Notification) {
        NSApp.setActivationPolicy(.regular)
        NSApp.activate(ignoringOtherApps: true)
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }

    func applicationShouldTerminate(_ sender: NSApplication) -> NSApplication.TerminateReply {
        let controller = FoundationController.shared
        guard controller.running else { return .terminateNow }
        if !quitting {
            quitting = true
            controller.stop()
            Task { @MainActor in
                while controller.running {
                    controller.poll()
                    try? await Task.sleep(nanoseconds: 200_000_000)
                }
                sender.reply(toApplicationShouldTerminate: true)
            }
        }
        return .terminateLater
    }
}

@MainActor
struct FoundationView: View {
    @ObservedObject var controller: FoundationController
    @State private var message = ""

    private var configuration: some View {
        Grid(alignment: .leading, horizontalSpacing: 12, verticalSpacing: 8) {
            GridRow { Text("Projekt").foregroundStyle(.secondary); TextField("Repository", text: $controller.rootPath) }
            GridRow { Text("Blender").foregroundStyle(.secondary); TextField("Blender-Programm", text: $controller.blenderPath) }
            GridRow {
                Text("Welt").foregroundStyle(.secondary)
                HStack {
                    TextField("Kartenordner oder .blend", text: $controller.worldPath)
                    Button(".blend wählen") { controller.chooseBlend() }
                }
            }
            if controller.worldPath.lowercased().hasSuffix(".blend") {
                GridRow {
                    Text("Start X,Y")
                    TextField("Automatisch, z. B. 2.5,4", text: $controller.startXY)
                }
            }
            GridRow { Text("Modell").foregroundStyle(.secondary); TextField("http://127.0.0.1:8080", text: $controller.serverURL) }
        }
        .textFieldStyle(.roundedBorder)
    }

    @State private var tab = "Welt"
    @State private var settings = false
    @State private var chatOpen = true
    @State private var mapOpen = false
    @State private var angle = 0.0
    @State private var distance = 6.0
    private var s: FoundationState? { controller.state }
    private var r: ResidentState? { s?.resident }
    private let mint = Color(red: 0.44, green: 0.86, blue: 0.73)
    private let sections = ["Welt", "Bewohner", "Erinnerungen", "Entwicklung", "System"]
    private let icons = ["globe.europe.africa", "person", "clock", "chart.xyaxis.line", "cpu"]
    private let names = ["energy":"Energie","curiosity":"Neugier","drive":"Tatendrang","contact":"Kontaktbedarf",
                         "hunger":"Hunger","thirst":"Durst","joy":"Freude","stress":"Stress","confidence":"Selbstvertrauen",
                         "boredom":"Langeweile","frustration":"Frustration","safety":"Schutzbedarf","autonomy":"Autonomie",
                         "competence":"Lernbedarf","satisfaction":"Zufriedenheit","openness":"Offenheit",
                         "persistence":"Beharrlichkeit","sociability":"Geselligkeit","patience":"Geduld",
                         "playfulness":"Verspieltheit","independence":"Selbstständigkeit","risk":"Risikobereitschaft"]

    var body: some View {
        VStack(spacing: 0) {
            HStack(spacing: 16) {
                Image(systemName: "circle.hexagongrid").font(.title).foregroundStyle(mint)
                Text("BlenderMind").font(.title2.bold())
                Divider().frame(height: 20)
                Text(s?.world ?? "Foundation").foregroundStyle(.secondary).lineLimit(1)
                Spacer()
                if let info = s?.importStatus, !info.isEmpty {
                    Text(info).lineLimit(1).font(.caption).help(info)
                }
                if controller.testModel { Text("Testserver").foregroundStyle(.orange) }
                if controller.worldPath.lowercased().hasSuffix(".blend") {
                    Button("In Blender bearbeiten") { NSWorkspace.shared.open(URL(fileURLWithPath: controller.worldPath)) }
                }
                Button { settings = true } label: { Image(systemName: "gearshape") }.disabled(controller.running)
                if controller.running {
                    Button("Stop") { controller.stop() }.disabled(controller.stopping)
                } else {
                    Button("Starten") { controller.start() }.buttonStyle(.borderedProminent)
                }
            }.padding(18)
            Divider()
            HStack(spacing: 12) {
                ForEach(sections.indices, id: \.self) { i in
                    Button { tab = sections[i] } label: {
                        Label(sections[i], systemImage: icons[i]).padding(.horizontal, 12).padding(.vertical, 8)
                            .background(tab == sections[i] ? mint.opacity(0.13) : Color.clear, in: Capsule())
                            .foregroundStyle(tab == sections[i] ? mint : Color.secondary)
                    }.buttonStyle(.plain)
                }
                Spacer()
                Button { chatOpen.toggle() } label: { Label("Chat", systemImage: "bubble.left") }
            }.padding(.horizontal, 16).padding(.vertical, 10)
            HStack(spacing: 16) {
                VStack(alignment: .leading, spacing: 12) {
                    if tab == "Welt" { world } else { inspector }
                    transport
                }.frame(maxWidth: .infinity, maxHeight: .infinity)
                if chatOpen { side.frame(width: 285) }
            }.padding(.horizontal, 18)
            HStack {
                Text(controller.status)
                    .lineLimit(2).textSelection(.enabled)
                Spacer()
                Text("Schritt \(s?.tick ?? 0)").monospacedDigit()
                Button("Sitzungsordner") { controller.revealSession() }.disabled(controller.runDirectory == nil)
            }.font(.caption).foregroundStyle(.secondary).padding(16)
        }
        .background(Color(red: 0.064, green: 0.082, blue: 0.099))
        .preferredColorScheme(.dark).tint(mint)
        .onChange(of: controller.running) { _, active in if !active { mapOpen = false } }
        .sheet(isPresented: $settings) {
            VStack(alignment: .leading, spacing: 20) {
                Text("Welt und Modell").font(.title2.bold())
                configuration
                HStack { Spacer(); Button("Fertig") { settings = false }.keyboardShortcut(.defaultAction) }
            }.padding(24).frame(width: 680)
        }
        .dropDestination(for: URL.self) { urls, _ in
            guard !controller.running, let url = urls.first, url.isFileURL,
                  url.pathExtension.lowercased() == "blend" else { return false }
            controller.worldPath = url.path
            return true
        }
    }

    private var world: some View {
        ZStack {
            Color.black.opacity(0.65)
            if controller.running && mapOpen, let state = s, let root = controller.runDirectory, let revision = state.mapRevision, revision >= 0 {
                RouteView(state: state, mapURL: root.appendingPathComponent("map_\(revision).json"))
                    .id(state.session + String(revision))
            } else if controller.running, let image = controller.image {
                Image(nsImage: image).resizable().scaledToFit()
            } else if controller.running {
                VStack { ProgressView(); Text(controller.status) }
            } else {
                VStack(spacing: 16) {
                    Image(systemName: "cube.transparent").font(.system(size: 50)).foregroundStyle(mint)
                    Text("Welt öffnen").font(.title.bold())
                    Text("Ziehe eine .blend-Datei hierher oder wähle sie im Finder.").foregroundStyle(.secondary)
                    Button("Datei wählen") { controller.chooseBlend() }
                    Text(controller.worldPath).lineLimit(2).font(.caption).textSelection(.enabled)
                }.padding()
            }
        }.clipShape(RoundedRectangle(cornerRadius: 16))
        .overlay(alignment: .topLeading) {
            if controller.running {
                HStack {
                    ForEach(["POV","Verfolgen","Übersicht","Orbit"], id: \.self) { mode in
                        Button(mode) { mapOpen = false; controller.send("camera", text: mode) }
                            .tint((s?.viewMode ?? "POV") == mode ? mint : .gray)
                    }
                    Button("Navigation") {
                        mapOpen = true
                        controller.send("camera", text: "POV")
                    }
                }.padding(12)
            }
        }
        .overlay(alignment: .bottomLeading) {
            if s?.viewMode == "Orbit" && controller.running {
                HStack {
                    Text("Winkel"); Slider(value: $angle, in: -180...180)
                    Text("Abstand"); Slider(value: $distance, in: 2...20)
                    Button("Übernehmen") { controller.send("camera", text: "Orbit,\(angle),\(distance)") }
                }.padding(12).background(.ultraThinMaterial)
            }
        }
    }

    private var transport: some View {
        HStack {
            Button(s?.auto == true ? "Pause" : "Automatik") { controller.send(s?.auto == true ? "pause" : "run") }
                .buttonStyle(.borderedProminent)
            Button("Einzelschritt") { controller.send("step") }.disabled(s?.auto == true || s?.activeRequest != nil)
            Button(r?.held.isEmpty == false ? "Ablegen" : "Aufnehmen") {
                controller.send(r?.held.isEmpty == false ? "drop" : "pickup")
            }.disabled(s?.auto == true || s?.activeRequest != nil)
            Spacer()
            if s?.activeRequest != nil { ProgressView().controlSize(.small) }
            Text(s?.auto == true ? "Aktiv" : "Pausiert").foregroundStyle(.secondary)
        }.disabled(!controller.running || controller.stopping || r == nil)
    }

    private var side: some View {
        VStack(alignment: .leading, spacing: 14) {
            Text("Aktuelles Ziel").font(.caption).foregroundStyle(.secondary)
            Text(r?.goal ?? "Bereit").font(.title3.bold()).lineLimit(2)
            meters(["energy","joy","curiosity","drive","hunger","thirst"], r?.values ?? [:])
            Divider()
            Text("Gespräch").font(.headline)
            ScrollViewReader { reader in
                ScrollView {
                    VStack(alignment: .leading, spacing: 10) {
                        ForEach(Array((r?.chat ?? []).enumerated()), id: \.offset) { i, item in
                            VStack(alignment: .leading) {
                                Text(item.who).font(.caption.bold()).foregroundStyle(item.who == "Du" ? Color.secondary : mint)
                                Text(item.text).textSelection(.enabled)
                            }.frame(maxWidth: .infinity, alignment: .leading).id(i)
                        }
                    }
                }.onChange(of: r?.chat.last?.text) { _,_ in reader.scrollTo((r?.chat.count ?? 1)-1,anchor: .bottom) }
            }
            if message.unicodeScalars.count > 500 {
                Text("Maximal 500 Zeichen").foregroundStyle(.orange).font(.caption)
            }
            HStack {
                TextField("Nachricht", text: $message).onSubmit(sendChat)
                Button(action: sendChat) { Image(systemName: "arrow.up") }
            }.disabled(!controller.running || controller.stopping || r == nil)
        }.padding(18).background(.white.opacity(0.045), in: RoundedRectangle(cornerRadius: 16))
    }

    private func meters(_ keys: [String], _ values: [String:Double]) -> some View {
        ForEach(keys, id: \.self) { key in
            if let value = values[key] {
                VStack(spacing: 4) {
                    HStack { Text(names[key] ?? key); Spacer(); Text(value,format: .percent.precision(.fractionLength(0))).monospacedDigit() }.font(.callout)
                    ProgressView(value: value).tint(["hunger","thirst","stress","frustration"].contains(key) ? .orange : mint)
                }
            }
        }
    }

    private var inspector: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                Text(tab).font(.title.bold())
                if let r {
                    switch tab {
                    case "Bewohner":
                        Text(r.goal).foregroundStyle(mint)
                        meters(r.values.keys.sorted(), r.values)
                        Text("Persönlichkeit").font(.headline)
                        meters(r.traits.keys.sorted(), r.traits)
                    case "Erinnerungen":
                        ForEach(Array(r.history.reversed().enumerated()), id: \.offset) { _, item in
                            HStack {
                                Text("\(Int(item.at)) s").monospacedDigit().foregroundStyle(.secondary)
                                Text(item.text)
                            }
                        }
                        if r.history.isEmpty { Text("Noch keine bestätigten Erlebnisse.") }
                    case "Entwicklung":
                        Text("Energie, Freude und Stress über die Simulationszeit").font(.headline)
                        Chart {
                            ForEach(r.timeline, id: \.at) { point in
                                LineMark(x: .value("Sekunden", point.at), y: .value("Wert", point.energy)).foregroundStyle(by: .value("Wert", "Energie"))
                                LineMark(x: .value("Sekunden", point.at), y: .value("Wert", point.joy)).foregroundStyle(by: .value("Wert", "Freude"))
                                LineMark(x: .value("Sekunden", point.at), y: .value("Wert", point.stress)).foregroundStyle(by: .value("Wert", "Stress"))
                            }
                        }.chartYScale(domain: 0...1).frame(height: 180)
                        Text("Interessen").font(.headline)
                        ForEach(r.interests.keys.sorted(), id: \.self) { key in
                            if let entry = r.interests[key] {
                                HStack { Text(key); Spacer(); Text("\(entry.count) Kontakte"); Text(entry.value,format: .percent) }
                            }
                        }
                        Text("\(r.successes) Erfolge · \(r.failures) gescheiterte Versuche")
                    default:
                        Text(controller.status).textSelection(.enabled)
                        Text("Modell  \(s?.model ?? "—") · \(r.calls) Gesprächsanfragen")
                        Text("Letzte Anfrage  \(Int(r.modelMs)) ms · Render  \(Int(r.renderMs)) ms")
                        Text("Vom Server gemeldete Tokens  \(r.tokens)")
                        Text("Kollisionen  \(r.collisions)")
                        Text(s?.lastResult?.message ?? "Kein Aktionsergebnis")
                        Text("Im Blickfeld").font(.headline)
                        Text(r.visible.joined(separator: " · "))
                        Text("Getragen  \(r.held.isEmpty ? "—" : r.held)")
                        Text("Simulationszeit  \(Int(r.seconds)) s")
                    }
                } else { Text("Starte eine Welt, um den Bewohner zu beobachten.") }
            }.padding(20).frame(maxWidth: .infinity, alignment: .leading)
        }.background(.white.opacity(0.045), in: RoundedRectangle(cornerRadius: 16))
    }

    private func sendChat() {
        let text = message.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !text.isEmpty, text.unicodeScalars.count <= 500 else { return }
        if controller.send("chat", text: text) { message = "" }
    }
}
