"""Blender-Tests: Szene, Szenen-Anbindung, POV-Render (Städtchen v4).

Aufruf: blender -b world/world.blend -P tests/test_blender.py
"""
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import bpy  # noqa: E402

from agent import act as A        # noqa: E402
from agent import observe as O    # noqa: E402
from agent import scene as S      # noqa: E402
from agent import worlddata as W  # noqa: E402


class SceneTests(unittest.TestCase):
    def setUp(self):
        self.state = A.CharState()
        self.world = W.World()

    def test_scene_objects_exist(self):
        for n in ("char_root", "char_model", "char_camera", "god_camera", "red_ball", "blue_ball",
                  "observer_root", "observer_model", "sun", "fill"):
            self.assertIn(n, bpy.data.objects, f"Objekt fehlt: {n}")
        meshes = [o for o in bpy.data.objects if o.type == "MESH"]
        self.assertGreater(len(meshes), 80)           # Map-Meshes importiert
        self.assertIn("Body", bpy.data.objects)        # KI-Figur (Worker_Male)
        self.assertTrue(list(bpy.data.objects["observer_model"].children_recursive))

    def test_camera_for_yaw(self):
        self.state.yaw = 90.0
        S.setup_world_objects(self.state, self.world)
        root = bpy.data.objects["char_root"]
        self.assertAlmostEqual(root.rotation_euler.z, -1.5708, places=3)
        self.assertAlmostEqual(root.location.x, W.SPAWN[0], places=3)
        self.assertAlmostEqual(root.location.y, W.SPAWN[1], places=3)
        cam = bpy.data.objects["char_camera"]
        self.assertAlmostEqual(cam.location.z, 1.6, places=3)
        self.assertEqual(cam.parent.name, "char_root")

    def test_scene_reflects_ball_positions(self):
        self.world.balls["red_ball"].update(x=2.5, y=2.8, z=0.94)
        S.setup_world_objects(self.state, self.world)
        loc = bpy.data.objects["red_ball"].location
        self.assertAlmostEqual(loc.x, 2.5, places=3)
        self.assertAlmostEqual(loc.y, 2.8, places=3)
        self.assertAlmostEqual(loc.z, 0.94, places=3)

    def test_observer_toggle(self):
        S.set_observer(None)
        self.assertTrue(bpy.data.objects["observer_root"].hide_render)
        S.set_observer(1.0, 2.0, 30.0)
        obs = bpy.data.objects["observer_root"]
        self.assertFalse(obs.hide_render)
        self.assertAlmostEqual(obs.location.x, 1.0, places=3)
        self.assertAlmostEqual(obs.location.y, 2.0, places=3)
        self.assertAlmostEqual(obs.rotation_euler.z, -0.5236, places=3)

    def test_pov_render_nonempty(self):
        S.setup_world_objects(self.state, self.world)
        S.set_observer(None)
        bpy.context.scene.camera = bpy.data.objects["char_camera"]
        out = os.path.join(tempfile.mkdtemp(prefix="bm_test_"), "pov.png")
        O.render_pov(out)
        self.assertGreater(os.path.getsize(out), 20000)

    def test_god_render_nonempty(self):
        S.setup_world_objects(self.state, self.world)
        out = os.path.join(tempfile.mkdtemp(prefix="bm_test_"), "god.png")
        O.render_view("god_camera", out)
        self.assertGreater(os.path.getsize(out), 20000)
        self.assertEqual(bpy.context.scene.camera.name, "char_camera")


if __name__ == "__main__":
    res = unittest.main(argv=[sys.argv[0]], exit=False, verbosity=2)
    sys.exit(0 if res.result.wasSuccessful() else 1)
