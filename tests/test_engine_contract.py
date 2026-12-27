"""Source contracts only. Exercise real callbacks and BSD ps separately on macOS."""
from pathlib import Path
import unittest


class EngineContract(unittest.TestCase):
    source = (Path(__file__).resolve().parents[1] / "app/BlenderMind/Sources/Engine.swift").read_text()

    def section(self, name):
        return self.source.split("func " + name + "(", 1)[1].split("\n    }", 1)[0]

    def test_no_name_only_or_group_signals(self):
        cleanup = self.section("cleanupOrphans")
        self.assertNotIn("contains(", cleanup)
        before = cleanup.split("kill(pid, SIGTERM)")[0]
        for check in ("pid > 1", "let expected = identities[role]", "processIdentity(pid, parent: 1) == expected"):
            self.assertIn(check, before)
        self.assertIn("ppid=,lstart=,comm=", self.section("processIdentity"))
        self.assertIn("parent: getpid()", self.section("writePids"))

    def test_old_callbacks_cannot_act_on_new_run(self):
        callback = self.section("waitForServer").split("DispatchQueue.main.async {")[1]
        self.assertIn("self.server === process", callback.split("done(true)")[0])
        self.assertIn("process: process", callback)
        self.assertIn("self.server === proc", self.section("serverExited"))
        self.assertIn("self.serverGeneration == generation", self.section("selectModel"))
        self.assertIn("guard blender === proc", self.section("blenderFinished"))
        self.assertNotIn("asyncAfter", self.section("finishMapReload"))

    def test_archive_failure_prevents_fresh_start(self):
        new = self.section("newLife")
        self.assertNotIn("try? fm.moveItem", new)
        self.assertIn("return", new.split("catch {")[1].split("}")[0])

    def test_map_and_relaunch_fail_closed(self):
        for method in ("rebuildStaleMaps", "rebuildAndReloadMap", "chooseMap"):
            body = self.section(method)
            self.assertIn("terminationStatus", body)
            self.assertNotIn("try? b.run()", body)
        self.assertIn("mapReloadFailed()", self.section("rebuildAndReloadMap"))
        self.assertIn("reloadingMap = false", self.section("mapReloadFailed"))

    def test_partial_utf8_and_heightmap_guards(self):
        for name in ("loadChatHistory", "readNewLines"):
            body = self.section(name)
            self.assertIn("data.lastIndex(of: 0x0A)", body)
            self.assertIn("UInt64(complete.count)", body)
        scene = (Path(__file__).resolve().parents[1] / "app/BlenderMind/Sources/GameScene.swift").read_text()
        for check in ("hm.step > 0", "hm.z.count == hm.h", "$0.count == hm.w", "fx.isFinite, fy.isFinite"):
            self.assertIn(check, scene)
