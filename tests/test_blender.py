"""Blender-Tests: Szene, Szenen-Anbindung (Bodenhöhe), POV-Render (Creek Village v6).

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
        for n in ("char_root", "char_model", "char_camera", "god_camera",
                  "observer_root", "observer_model"):
            self.assertIn(n, bpy.data.objects, f"Objekt fehlt: {n}")
        # Map vereinfacht: Gras/kleine Details weg, flacher (map_scale 0,6), Bach mit einfacher Farbe
        meshes = [o for o in bpy.data.objects if o.type == "MESH"]
        self.assertGreater(len(meshes), 3000)
        self.assertLess(len(meshes), 12000)
        self.assertFalse(any(o.name.startswith("V5_") for o in meshes))           # Gras entfernt
        self.assertIn("Warm late afternoon sun", bpy.data.objects)               # Quell-Licht
        self.assertIn("01_bridge_eye", bpy.data.objects)                         # Quell-Kamera
        self.assertIn("V4_Terrain_110x100m_Excavated_S_creek", bpy.data.objects)
        self.assertIn("map_scale", bpy.data.objects)
        self.assertAlmostEqual(bpy.data.objects["map_scale"].scale.z, 0.6, places=3)
        water = bpy.data.objects.get("Living_S_creek_water_real_channel")
        self.assertIsNotNone(water)
        self.assertEqual([m.name for m in water.data.materials if m], ["m_wasser"])
        self.assertFalse(water.animation_data is not None and water.animation_data.action is not None)
        self.assertNotIn("red_ball", bpy.data.objects)
        self.assertNotIn("blue_ball", bpy.data.objects)
        self.assertIn("Body", bpy.data.objects)        # KI-Figur (Worker_Male)
        self.assertTrue(list(bpy.data.objects["observer_model"].children_recursive))

    def test_char_stands_on_ground_height(self):
        S.setup_world_objects(self.state, self.world)
        root = bpy.data.objects["char_root"]
        self.assertAlmostEqual(root.location.x, W.SPAWN[0], places=3)
        self.assertAlmostEqual(root.location.y, W.SPAWN[1], places=3)
        self.assertAlmostEqual(root.location.z, W.height_at(self.state.x, self.state.y), places=3)
        cam = bpy.data.objects["char_camera"]
        self.assertAlmostEqual(cam.location.z, 1.6, places=3)
        self.assertEqual(cam.parent.name, "char_root")

    def test_scene_follows_state_and_height(self):
        # Punkt mit anderer Höhe suchen (Höhenkarte variiert)
        target = None
        for (x, y) in self.world.reachable_cells():
            if abs(W.height_at(x + 0.5, y + 0.5) - W.height_at(W.SPAWN[0], W.SPAWN[1])) > 1.0:
                target = (x + 0.5, y + 0.5)
                break
        self.assertIsNotNone(target)
        self.state.x, self.state.y, self.state.yaw = target[0], target[1], 90.0
        S.setup_world_objects(self.state, self.world)
        root = bpy.data.objects["char_root"]
        self.assertAlmostEqual(root.location.z, W.height_at(target[0], target[1]), places=3)
        self.assertAlmostEqual(root.rotation_euler.z, -1.5708, places=3)

    def test_observer_toggle(self):
        S.set_observer(None)
        self.assertTrue(bpy.data.objects["observer_root"].hide_render)
        S.set_observer(1.0, 2.0, 30.0)
        obs = bpy.data.objects["observer_root"]
        self.assertFalse(obs.hide_render)
        self.assertAlmostEqual(obs.location.x, 1.0, places=3)
        self.assertAlmostEqual(obs.location.y, 2.0, places=3)
        self.assertAlmostEqual(obs.location.z, W.height_at(1.0, 2.0), places=3)
        self.assertAlmostEqual(obs.rotation_euler.z, -0.5236, places=3)
        S.set_observer(None)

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
