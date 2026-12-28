"""Static launcher contracts. Real process callbacks require macOS."""
from pathlib import Path
import unittest


class EngineContract(unittest.TestCase):
    app = Path(__file__).resolve().parents[1] / "app/BlenderMind"
    source = (app / "Sources/Engine.swift").read_text()

    def test_no_name_only_or_group_signals(self):
        for forbidden in ("kill(", "pids.json", "cleanupOrphans", "blender.terminate", "removeItem("):
            self.assertNotIn(forbidden, self.source)
        self.assertIn("let process = server, process.isRunning { process.terminate()", self.source)

    def test_old_callbacks_cannot_act_on_new_run(self):
        callback = self.source.split("private func waitForServer(")[1].split("DispatchQueue.main.async {")[1]
        self.assertIn("self.server === process", callback.split("done(true)")[0])
        self.assertIn("process: process", callback)
        self.assertIn("guard server === proc, running, !shuttingDown", self.source)
        self.assertIn("self.blender === proc", self.source)

    def test_native_only(self):
        files = list((self.app / "Sources").glob("*.swift")) + list(self.app.glob("*.xcodeproj/project.pbxproj"))
        source = "".join(p.read_text() for p in files)
        for key in ("SceneKit", "GameScene", "nativeMode", "world.blend", ".usdz", "BM_SKIP_MENU",
                    "build_flatmap", "live.blend", "active_map", "mapsRoot", "newLife", "BM_SNAPSHOT"):
            self.assertNotIn(key, source)
        self.assertIn("engine.chooseNative()", source)
        for key in ("--factory-startup", "-Y", "agent/native.py", "native-v1", "BLENDER_USER_RESOURCES",
                    "guard let port = freePort()", "fm.isExecutableFile", "127.0.0.1", "source.pathExtension"):
            self.assertIn(key, self.source)
