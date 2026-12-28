import AppKit
import SwiftUI

final class AppDelegate: NSObject, NSApplicationDelegate {
    func applicationDidFinishLaunching(_ notification: Notification) {
        NSApp.setActivationPolicy(.regular)
        // Tests/Automation: nicht in den Vordergrund holen (BM_NO_FOREGROUND=1), sonst normal aktivieren
        if ProcessInfo.processInfo.environment["BM_NO_FOREGROUND"] != "1" {
            NSApp.activate(ignoringOtherApps: true)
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
                .frame(minWidth: 560, minHeight: 380)
        }
        .defaultSize(width: 640, height: 430)
        .commands {
            CommandGroup(replacing: .newItem) {}
        }
    }
}
