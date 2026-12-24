"""Erzeugt world/world.blend: der Hof (24x24 m) samt Charakter, Kameras, Licht.

Aufruf: blender -b --factory-startup -P world/build_world.py
Die Zahlen kommen aus agent/worlddata.py (single source of truth).
"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
from agent import worlddata as W  # noqa: E402

OUT = os.path.join(HERE, "world.blend")


def make_mat(name, rgb, rough=0.75, metal=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (rgb[0], rgb[1], rgb[2], 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    return m


def box(name, center, size, material):
    bpy.ops.mesh.primitive_cube_add(location=center)
    o = bpy.context.active_object
    o.name = name
    o.scale = (size[0] / 2, size[1] / 2, size[2] / 2)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(material)
    return o


def sphere(name, loc, radius, material, smooth=True):
    bpy.ops.mesh.primitive_uv_sphere_add(location=loc, radius=radius, segments=24, ring_count=12)
    o = bpy.context.active_object
    o.name = name
    if smooth:
        bpy.ops.object.shade_smooth()
    o.data.materials.append(material)
    return o


def cylinder(name, loc, radius, depth, material, verts=24):
    bpy.ops.mesh.primitive_cylinder_add(location=loc, radius=radius, depth=depth, vertices=verts)
    o = bpy.context.active_object
    o.name = name
    o.data.materials.append(material)
    return o


def join(objs, name):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    o = bpy.context.active_object
    o.name = name
    return o


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene

    m_grass = make_mat("m_grass", (0.30, 0.42, 0.22))
    m_path = make_mat("m_path", (0.52, 0.47, 0.38))
    m_wall = make_mat("m_wall", (0.78, 0.74, 0.66))
    m_wood = make_mat("m_wood", (0.45, 0.30, 0.15))
    m_crate = make_mat("m_crate", (0.60, 0.42, 0.20))
    m_trunk = make_mat("m_trunk", (0.25, 0.16, 0.08))
    m_crown = make_mat("m_crown", (0.10, 0.36, 0.10))
    m_body = make_mat("m_body", (0.75, 0.80, 0.88), rough=0.4)
    m_eye = make_mat("m_eye", (0.02, 0.02, 0.02), rough=0.2)
    m_door = make_mat("m_door", (0.36, 0.22, 0.10))
    m_ball_red = make_mat("m_ball_red", (0.85, 0.05, 0.05), rough=0.35)
    m_ball_blue = make_mat("m_ball_blue", (0.05, 0.15, 0.80), rough=0.35)

    # --- Boden ---
    box("floor", (0.0, 0.0, -0.05), (44.0, 44.0, 0.1), m_grass)
    # heller Weg vom Start zum Tisch (nur Optik, keine Kollision)
    box("path", (1.25, 0.5, 0.005), (1.2, 6.0, 0.012), m_path).rotation_euler.z = math.radians(-40)

    # --- Wände (24x24, 3 m hoch, 0.3 dick), Südwand mit Türlücke |x| < 0.6 ---
    half = W.ARENA_HALF
    thick = W.WALL_THICK
    h = W.WALL_HEIGHT
    dw = W.DOOR_HALF_WIDTH
    box("wall_n", (0.0, half + thick / 2, h / 2), (2 * half + thick, thick, h), m_wall)
    box("wall_s_w", (-(half + dw) / 2, -half - thick / 2, h / 2), (half - dw + thick / 2, thick, h), m_wall)
    box("wall_s_o", ((half + dw) / 2, -half - thick / 2, h / 2), (half - dw + thick / 2, thick, h), m_wall)
    box("wall_s_oben", (0.0, -half - thick / 2, 2.6), (2 * dw, thick, 0.8), m_wall)  # Sturz über der Tür
    box("wall_e", (half + thick / 2, 0.0, h / 2), (thick, 2 * half + thick, h), m_wall)
    box("wall_w", (-half - thick / 2, 0.0, h / 2), (thick, 2 * half + thick, h), m_wall)
    # Kammer hinter der Tür
    ax, ay = W.ALCOVE_X, W.ALCOVE_Y_FAR
    box("alcove_o", (ax + 0.075, (ay - half - thick) / 2, h / 2), (0.15, half + thick + ay, h), m_wall)
    box("alcove_w", (-ax - 0.075, (ay - half - thick) / 2, h / 2), (0.15, half + thick + ay, h), m_wall)
    box("alcove_s", (0.0, ay - 0.075, h / 2), (2 * ax + 0.3, 0.15, h), m_wall)

    # --- Tisch (Platte 1.6 x 0.9, Oberkante 0.79) ---
    tx, ty = W.OBJECTS["table"]["pos"]
    parts = [box("table_top", (tx, ty, 0.75), (1.6, 0.9, 0.08), m_wood)]
    for sx in (-0.68, 0.68):
        for sy in (-0.33, 0.33):
            parts.append(box("table_leg", (tx + sx, ty + sy, 0.355), (0.08, 0.08, 0.71), m_wood))
    join(parts, "table")

    # --- Kisten ---
    for name in ("crate_1", "crate_2"):
        o = W.OBJECTS[name]
        sx_, sy_, sz_ = o["size"]
        box(name, (o["pos"][0], o["pos"][1], sz_ / 2), (sx_, sy_, sz_), m_crate)

    # --- Baum ---
    tree_x, tree_y = W.OBJECTS["tree"]["pos"]
    cylinder("tree_trunk", (tree_x, tree_y, 1.3), 0.35, 2.6, m_trunk)
    sphere("tree_crown", (tree_x, tree_y, 3.3), 1.4, m_crown)
    sphere("tree_crown2", (tree_x + 0.6, tree_y - 0.4, 2.6), 0.9, m_crown)

    # --- Bälle ---
    for name, mat_ in (("red_ball", m_ball_red), ("blue_ball", m_ball_blue)):
        px, py = W.OBJECTS[name]["pos"]
        sphere(name, (px, py, W.BALL_RADIUS), W.BALL_RADIUS, mat_)

    # --- Tür: Blatt 1.2 x 0.06 x 2.2, Origin am Scharnier (x = -0.6, y = -12, z = 1.1) ---
    door = box("door", (0.0, -half, 1.1), (2 * dw, 0.06, 2.2), m_door)
    door.data.transform(Matrix.Translation((dw, 0.0, 0.0)))  # Mesh nach +x schieben → linke Kante am Ursprung
    door.location = (-dw, -half, 1.1)
    # kleiner Griff (nur Optik)
    knob = sphere("door_knob", (0.0, 0.0, 0.0), 0.05, m_eye)
    knob.parent = door
    knob.location = (2 * dw - 0.15, -0.05, 0.0)

    # --- Charakter: char_root (Empty) mit Körper, Kopf, Augen, Kamera ---
    bpy.ops.object.empty_add(location=(0.0, 0.0, 0.0))
    root = bpy.context.active_object
    root.name = "char_root"

    body = cylinder("char_body", (0.0, 0.0, 0.85), 0.26, 1.3, m_body)
    body.parent = root
    bpy.ops.object.shade_smooth()
    head = sphere("char_head", (0.0, 0.0, 1.5), 0.2, m_body)
    head.parent = root
    for sx in (-0.07, 0.07):
        eye = sphere("char_eye_l" if sx < 0 else "char_eye_r", (sx, 0.19, 1.53), 0.035, m_eye)
        eye.parent = root

    bpy.ops.object.camera_add(location=(0.0, 0.26, W.EYE_HEIGHT),
                              rotation=(math.radians(90.0 - 8.0), 0.0, 0.0))
    cam = bpy.context.active_object
    cam.name = "char_camera"
    cam.data.name = "char_camera"
    cam.data.lens = 18.0
    cam.data.sensor_width = 36.0
    cam.data.clip_start = 0.05
    cam.data.clip_end = 200.0
    cam.parent = root

    # --- Übersichtskamera (nur für MP4/Log) ---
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
