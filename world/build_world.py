"""Erzeugt world/world.blend aus agent/layout.py (dieselbe Quelle wie das Game-Fenster),
ergänzt Kameras, Licht, Welt und Render-Einstellungen.

Aufruf: blender -b --factory-startup -P world/build_world.py
"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
from agent import layout as LA  # noqa: E402

OUT = os.path.join(HERE, "world.blend")


def make_mat(name, rgb, rough=0.75):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (rgb[0], rgb[1], rgb[2], 1.0)
    b.inputs["Roughness"].default_value = rough
    return m


def add_primitive(p, material, parent=None):
    c = p["center"]
    if p["kind"] == "box":
        bpy.ops.mesh.primitive_cube_add(location=c)
        o = bpy.context.active_object
        s = p["size"]
        o.scale = (s[0] / 2, s[1] / 2, s[2] / 2)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        if p.get("rot_z_deg"):
            o.rotation_euler = (0.0, 0.0, math.radians(p["rot_z_deg"]))
    elif p["kind"] == "sphere":
        bpy.ops.mesh.primitive_uv_sphere_add(location=c, radius=p["radius"], segments=24, ring_count=12)
        o = bpy.context.active_object
        bpy.ops.object.shade_smooth()
    elif p["kind"] == "cylinder":
        bpy.ops.mesh.primitive_cylinder_add(location=c, radius=p["radius"], depth=p["height"], vertices=24)
        o = bpy.context.active_object
    else:
        raise ValueError(p["kind"])
    o.name = p["name"]
    o.data.materials.append(material)
    if parent is not None:
        o.parent = parent
    return o


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene

    mats = {}

    def mat_for(p):
        key = tuple(round(x, 3) for x in p["color"])
        if key not in mats:
            mats[key] = make_mat("m_" + p["name"][:18], p["color"])
        return mats[key]

    prims = LA.primitives()
    for p in prims:
        if p.get("group") != "char":
            add_primitive(p, mat_for(p))

    # --- Tür aus dynamic(): Blatt 1.2 x 0.06 x 2.2, Origin am Scharnier ---
    dd = LA.dynamic()["door"]
    door = add_primitive({"kind": "box", "name": "door", "center": dd["center"], "size": dd["size"],
                          "color": dd["color"]}, make_mat("m_door", dd["color"], rough=0.6))
    door.data.transform(Matrix.Translation((dd["size"][0] / 2, 0.0, 0.0)))
    door.location = dd["hinge"]
    knob = add_primitive({"kind": "sphere", "name": "door_knob", "center": (0.0, 0.0, 0.0), "radius": 0.05,
                          "color": LA.COLORS["eye"]}, make_mat("m_knob", LA.COLORS["eye"], rough=0.2), parent=door)
    knob.location = dd["knob"]

    # --- Charakter: char_root (Empty) + Char-Teile als Kinder (lokale Koordinaten) ---
    bpy.ops.object.empty_add(location=(0.0, 0.0, 0.0))
    root = bpy.context.active_object
    root.name = "char_root"
    for p in prims:
        if p.get("group") == "char":
            add_primitive(p, mat_for(p), parent=root)

    # --- Auge des Wesens (char_camera) ---
    cam_d = LA.dynamic()["camera"]
    bpy.ops.object.camera_add(location=(cam_d["forward"][0], cam_d["forward"][1], cam_d["forward"][2]),
                              rotation=(math.radians(90.0 + cam_d["pitch_deg"]), 0.0, 0.0))
    cam = bpy.context.active_object
    cam.name = "char_camera"
    cam.data.name = "char_camera"
    cam.data.lens = cam_d["lens_mm"]
    cam.data.sensor_width = cam_d["sensor_mm"]
    cam.data.clip_start = 0.05
    cam.data.clip_end = 200.0
    cam.parent = root

    # --- Übersichtskamera (für Tests) ---
    bpy.ops.object.camera_add(location=(0.0, -17.0, 16.0))
    god = bpy.context.active_object
    god.name = "god_camera"
    god.data.lens = 24.0
    direction = Vector((0.0, 1.5, 0.0)) - god.location
    god.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

    # --- Licht ---
    bpy.ops.object.light_add(type="SUN", location=(8.0, -6.0, 10.0))
    sun = bpy.context.active_object
    sun.name = "sun"
    sun.data.energy = 2.0
    sun.rotation_euler = (math.radians(50.0), 0.0, math.radians(30.0))
    bpy.ops.object.light_add(type="SUN", location=(-5.0, 5.0, 8.0))
    fill = bpy.context.active_object
    fill.name = "fill"
    fill.data.energy = 0.35
    fill.data.use_shadow = False
    fill.rotation_euler = (math.radians(25.0), 0.0, math.radians(-120.0))

    # --- Welt-Hintergrund ---
    world = bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.55, 0.72, 0.95, 1.0)
    bg.inputs[1].default_value = 0.5

    # --- Render-Einstellungen ---
    r = scene.render
    r.engine = "BLENDER_EEVEE"
    r.resolution_x, r.resolution_y = 448, 336
    r.resolution_percentage = 100
    r.image_settings.file_format = "PNG"
    r.film_transparent = False
    try:
        scene.eevee.taa_render_samples = 8
    except Exception as e:  # noqa: BLE001
        print("WARN eevee samples:", e)
    try:
        scene.view_settings.view_transform = "Standard"
        scene.view_settings.look = "None"
    except Exception as e:  # noqa: BLE001
        print("WARN view transform:", e)
    scene.camera = cam

    os.makedirs(HERE, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=OUT)
    print("WROTE", OUT, "objects:", len(bpy.data.objects))


if __name__ == "__main__":
    build()
