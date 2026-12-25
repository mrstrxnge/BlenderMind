import AppKit
import SwiftUI

@main
@MainActor
struct FoundationApp: App {
    @NSApplicationDelegateAdaptor(FoundationDelegate.self) private var delegate

    var body: some Scene {
        WindowGroup("BlenderMind Foundation") {
            FoundationView(controller: .shared)
                .frame(minWidth: 820, minHeight: 640)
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

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            header
            if !controller.running { configuration }
            if let info = controller.state?.importStatus, !info.isEmpty {
                Text(info).font(.caption).textSelection(.enabled)
            }
            if controller.worldPath.lowercased().hasSuffix(".blend") {
                Button("In Blender bearbeiten") {
                    NSWorkspace.shared.open(URL(fileURLWithPath: controller.worldPath))
                }
            }
            HStack(alignment: .top, spacing: 20) {
                VStack(alignment: .leading, spacing: 8) {
                    HStack {
                        Text("Kamerabild").font(.headline)
                        Spacer()
                        if let tick = controller.state?.frameTick { Text("Schritt \(tick)").foregroundStyle(.secondary) }
                    }
                    Group {
                        if let image = controller.image {
                            Image(nsImage: image).resizable().aspectRatio(contentMode: .fit)
                        } else {
                            RoundedRectangle(cornerRadius: 8).fill(Color.black.opacity(0.82))
                                .overlay(Text("Noch kein POV-Bild").foregroundStyle(.white.opacity(0.65)))
                        }
                    }
                    .frame(minWidth: 360, minHeight: 260)
                    .background(Color.black, in: RoundedRectangle(cornerRadius: 8))
                    .clipShape(RoundedRectangle(cornerRadius: 8))
                    controls
                }
                VStack(alignment: .leading, spacing: 12) {
                    Text("Laufzeit").font(.headline)
                    detail("Blender", controller.state?.phase ?? "nicht gestartet")
                    detail("LLM", controller.state?.model ?? "nicht geprüft")
                    detail("Welt", controller.state?.world ?? "—")
                    detail("Schritt", String(controller.state?.tick ?? 0))
                    if let s = controller.state, s.pose.count == 3 {
                        detail("Position", String(format: "%.2f, %.2f · %.0f°", s.pose[0], s.pose[1], s.pose[2]))
                    }
                    if let result = controller.state?.lastResult {
                        Text(result.message ?? "Aktion abgeschlossen").font(.callout)
                        if result.collided == true {
                            Label("Kollision erkannt", systemImage: "exclamationmark.triangle")
                                .foregroundStyle(.orange).font(.caption)
                        }
                    }
                    Divider()
                    Text("Gespräch").font(.headline)
                    ScrollView {
                        Text(replyText)
                            .frame(maxWidth: .infinity, alignment: .leading)
                            .textSelection(.enabled)
                    }.frame(minHeight: 70, maxHeight: 100)
                    HStack {
                        TextField("Nachricht", text: $message).onSubmit(sendChat)
                        Button("Senden", action: sendChat)
                            .disabled(!controller.running || controller.stopping || message.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
                    }
                    if controller.pendingCount > 0 {
                        Text("\(controller.pendingCount) Befehl(e) ausstehend").font(.caption).foregroundStyle(.secondary)
                    }
                    Spacer(minLength: 0)
                }
                .frame(width: 290)
            }
            Spacer(minLength: 0)
            HStack {
                Text(controller.status).font(.caption).foregroundStyle(.secondary).textSelection(.enabled)
                Spacer()
                Button("Sitzungsordner") { controller.revealSession() }.disabled(controller.runDirectory == nil)
            }
        }
        .padding(22)
        .dropDestination(for: URL.self) { urls, _ in
            guard !controller.running, let url = urls.first, url.isFileURL,
                  url.pathExtension.lowercased() == "blend" else { return false }
            controller.worldPath = url.path
            return true
        }
    }

    private var header: some View {
        HStack {
            VStack(alignment: .leading, spacing: 3) {
                Text("BlenderMind").font(.largeTitle.bold())
                Text(controller.testModel ? "Foundation · TESTSERVER — kein echtes LLM" : "Foundation · Ein Bewohner, ein Controller, ein lokales Modell")
                    .foregroundStyle(controller.testModel ? Color.orange : Color.secondary)
            }
            Spacer()
            if controller.running {
                Button(controller.stopping ? "Stoppt …" : "Stop") { controller.stop() }
                    .disabled(controller.stopping)
                    .keyboardShortcut(".", modifiers: .command)
            } else {
                Button("Starten") { controller.start() }.buttonStyle(.borderedProminent)
            }
        }
    }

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

    private var controls: some View {
        HStack {
            Button("Einzelschritt") { controller.send("step") }
                .disabled(!controller.running || controller.stopping || controller.state?.auto == true || controller.state?.activeRequest != nil)
            Button(controller.state?.auto == true ? "Pause" : "Automatik") {
                controller.send(controller.state?.auto == true ? "pause" : "run")
            }.disabled(!controller.running || controller.stopping)
            Spacer()
            if controller.state?.activeRequest != nil { ProgressView().controlSize(.small) }
        }
    }

    private func detail(_ name: String, _ value: String) -> some View {
        HStack(alignment: .firstTextBaseline) {
            Text(name).foregroundStyle(.secondary)
            Spacer()
            Text(value).lineLimit(2).multilineTextAlignment(.trailing).textSelection(.enabled)
        }.font(.callout)
    }

    private var replyText: String {
        guard let reply = controller.state?.lastReply, !reply.isEmpty else { return "Noch keine Antwort." }
        return reply
    }

    private func sendChat() {
        let text = String(message.trimmingCharacters(in: .whitespacesAndNewlines).prefix(500))
        guard !text.isEmpty else { return }
        if controller.send("chat", text: text) { message = "" }
    }
}
