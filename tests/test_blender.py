"""Blender-Tests: Szene, Szenen-Anbindung, POV-Render.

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
        for n in ("char_root", "char_camera", "god_camera", "red_ball", "blue_ball", "table",
                  "crate_1", "crate_2", "tree_trunk", "tree_crown", "door", "floor", "wall_n"):
            self.assertIn(n, bpy.data.objects, f"Objekt fehlt: {n}")

    def test_camera_for_yaw(self):
        self.state.yaw = 90.0
        S.setup_world_objects(self.state, self.world)
        root = bpy.data.objects["char_root"]
        self.assertAlmostEqual(root.rotation_euler.z, -1.5708, places=3)
        self.assertAlmostEqual(root.location.x, 0.0, places=3)

    def test_scene_reflects_ball_on_table(self):
        self.world.balls["red_ball"].update(x=2.5, y=2.8, z=0.94, support="table")
        S.setup_world_objects(self.state, self.world)
        loc = bpy.data.objects["red_ball"].location
        self.assertAlmostEqual(loc.x, 2.5, places=3)
        self.assertAlmostEqual(loc.y, 2.8, places=3)
        self.assertAlmostEqual(loc.z, 0.94, places=3)

    def test_held_ball_position(self):
        self.state.x, self.state.y, self.state.yaw = 1.0, 2.0, 90.0
        self.world.held = "red_ball"
        self.world.balls["red_ball"]["support"] = "held"
        S.setup_world_objects(self.state, self.world)
        loc = bpy.data.objects["red_ball"].location
        self.assertAlmostEqual(loc.x, 1.35, places=3)   # 0,35 m nach Osten, außerhalb des POV-Bildrands
        self.assertAlmostEqual(loc.y, 2.0, places=3)
        self.assertAlmostEqual(loc.z, 0.95, places=3)

    def test_door_rotation_follows_state(self):
        S.setup_world_objects(self.state, self.world)
        self.assertAlmostEqual(bpy.data.objects["door"].rotation_euler.z, 0.0, places=4)
        self.world.door_open = True
        S.setup_world_objects(self.state, self.world)
        self.assertAlmostEqual(bpy.data.objects["door"].rotation_euler.z, 1.5708, places=3)

    def test_pov_render_nonempty(self):
        S.setup_world_objects(self.state, self.world)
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
