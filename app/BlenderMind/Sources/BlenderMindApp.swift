import AppKit
import SwiftUI

final class AppDelegate: NSObject, NSApplicationDelegate {
    func applicationDidFinishLaunching(_ notification: Notification) {
        NSApp.setActivationPolicy(.regular)
        // Tests/Automation: nicht in den Vordergrund holen (BM_NO_FOREGROUND=1), sonst normal aktivieren
        if ProcessInfo.processInfo.environment["BM_NO_FOREGROUND"] != "1" {
            NSApp.activate(ignoringOtherApps: true)
        }
        if Engine.shared.nativeMode { return }
        // Das Wesen lebt ab dem Start: automatisch starten (Fortsetzung aus mind/).
        // Ohne BM_SKIP_MENU öffnet sich zuerst das Karten-Startmenü; Start erst nach Kartenwahl.
        if ProcessInfo.processInfo.environment["BM_NO_AUTOSTART"] != "1" {
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.4) {
                guard !Engine.shared.nativeMode else { return }
                if ProcessInfo.processInfo.environment["BM_SKIP_MENU"] == "1" {
                    Engine.shared.start()
                } else {
                    Engine.shared.showMapMenu = true
                }
            }
        }
        // Dev-Hook: nach 12 s einen Sicht-Snapshot schreiben (3D + Fenster mit Overlays)
        if let shotPath = ProcessInfo.processInfo.environment["BM_SNAPSHOT"], !shotPath.isEmpty {
            DispatchQueue.main.asyncAfter(deadline: .now() + 12) {
                if let v = Engine.shared.game.view {
                    let img = v.snapshot()
                    if let tiff = img.tiffRepresentation, let rep = NSBitmapImageRep(data: tiff),
                       let png = rep.representation(using: .png, properties: [:]) {
                        try? png.write(to: URL(fileURLWithPath: shotPath))
                    }
                }
                if let win = NSApp.windows.first(where: { $0.isVisible }), let cv = win.contentView,
                   let rep = cv.bitmapImageRepForCachingDisplay(in: cv.bounds) {
                    cv.cacheDisplay(in: cv.bounds, to: rep)
                    if let png = rep.representation(using: .png, properties: [:]) {
                        try? png.write(to: URL(fileURLWithPath: shotPath + ".ui.png"))
                    }
                }
            }
        }
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool {
        true
    }

    func applicationWillTerminate(_ notification: Notification) {
        Engine.shared.stop()
    }
}

@main
struct BlenderMindApp: App {
    @NSApplicationDelegateAdaptor(AppDelegate.self) private var appDelegate
    @StateObject private var engine = Engine.shared

    var body: some Scene {
        WindowGroup("BlenderMind") {
            ContentView()
                .environmentObject(engine)
                .frame(minWidth: 980, minHeight: 640)
        }
        .defaultSize(width: 1180, height: 760)
        .commands {
            CommandGroup(replacing: .newItem) {}
        }
    }
}
