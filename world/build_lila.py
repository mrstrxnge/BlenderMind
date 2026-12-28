"""Lila — eigenständiges Low-Poly-Wesen inspiriert von Pinos Charme (rund, klein, neugierig),
aber klar eigenes Design: runder Körper MIT abgesetztem Kopf, kurzer gebogener Korallenschnabel
(kein Kiwi-Langsschnabel), Federhaube + Fächerschwanz + kleine Flügel, Lavendel/Creme-Palette,
große dunkle Augen, kleine Korallenbeine.

Baut die komplette Szene prozedural (kein externes Asset), exportiert .blend + .glb und rendert
Turnaround- und Hero-Previews.   blender -b --factory-startup -P world/build_lila.py
"""
import bpy
import bmesh
import math
import os
import sys
from mathutils import Vector, Euler

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "assets", "chars")
PREV_DIR = os.path.join(OUT_DIR, "previews")
os.makedirs(PREV_DIR, exist_ok=True)

# ------------------------------------------------------------------ Aufräumen
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene


sys.path.insert(0, ROOT)
from agent.lila_model import Builder, hexcol

builder = Builder()
model_col, root, parts = builder.create()
sc.collection.children.link(model_col)
mat, bm_to_obj = builder.mat, builder.bm_to_obj
make_cone, make_ico = builder.make_cone, builder.make_ico

M_GRASS = mat("PreviewGrass", "#7FA66B", 0.92)
M_GRASS2 = mat("PreviewGrass2", "#6C955C", 0.92)
M_STONE = mat("PreviewStone", "#B9B4A8", 0.92)
M_FLOOR = mat("PreviewFloor", "#DCE2CF", 0.95)
M_DIRT = mat("PreviewDirt", "#CDBFA6", 0.95)


# ------------------------------------------------------------------ Preview-Bühne
prev_col = bpy.data.collections.new("Preview")
sc.collection.children.link(prev_col)

# Boden (große Fläche + weicher Lichtkreis)
bm = bmesh.new()
bmesh.ops.create_circle(bm, cap_ends=True, segments=64, radius=30.0)
floor = bm_to_obj(bm, "prev_floor", M_FLOOR, prev_col)
floor.location = (0, 0, 0)
# senkrechte Studio-Rückwand (weicher Verlauf, nur im Hero sichtbar)
bm = bmesh.new()
v = [bm.verts.new((-25, -5.5, 0)), bm.verts.new((25, -5.5, 0)), bm.verts.new((25, -5.5, 18)), bm.verts.new((-25, -5.5, 18))]
bm.faces.new(v)
backdrop = bm_to_obj(bm, "prev_backdrop", mat("PreviewBackdrop", "#EDEFE4", 0.95), prev_col)
# kleine Wiesen-Insel unter Lila (organisch, 10-eckig)
bm = bmesh.new()
ring = []
n = 12
for i in range(n):
    a = 2 * math.pi * i / n
    rr = 1.18 + 0.14 * math.sin(a * 3 + 0.7) + 0.08 * math.cos(a * 5)
    ring.append(bm.verts.new((math.cos(a) * rr, math.sin(a) * rr, 0)))
center = bm.verts.new((0, 0, 0))
for i in range(n):
    bm.faces.new([center, ring[i], ring[(i + 1) % n]])
island = bm_to_obj(bm, "prev_island", M_GRASS, prev_col)
island.location = (0, 0, 0.004)
island.scale = (1.0, 1.0, 1.0)

# ein paar niedrige Grasbüschel & Steine (Deko, nur Preview)
for (gx, gy, gs, mat_) in [(0.72, 0.38, 1.0, M_GRASS2), (-0.66, 0.52, 0.8, M_GRASS2), (-0.34, -0.72, 0.9, M_GRASS2),
                            (0.86, -0.34, 0.7, M_GRASS2), (0.12, -0.98, 0.75, M_GRASS2)]:
    for k, (dx, dy, hh) in enumerate(((0, 0, 0.26), (0.07, 0.03, 0.19), (-0.06, 0.05, 0.16))):
        make_cone(f"prev_grass_{gx:.2f}_{k}", mat_, prev_col, (gx + dx * gs, gy + dy * gs, hh * gs * 0.5),
                  0.050 * gs, 0.004, hh * gs, segments=4, rot=(0.08 * k, 0.06, k * 1.1))
for (sx_, sy_, ss) in [(-0.86, -0.28, 0.085), (0.58, 0.82, 0.06), (0.98, 0.10, 0.045)]:
    make_ico(f"prev_stone_{sx_:.2f}", M_STONE, (sx_, sy_, ss * 0.55), ss, subdiv=1, coll=prev_col, scale=(1.15, 0.9, 0.7))

# Licht: Sonne (Key) + Flächen (Fill/Rim)
sun_d = bpy.data.lights.new("prev_sun", "SUN")
sun_d.energy = 3.2
sun_d.angle = math.radians(12)
sun_d.color = (1.0, 0.94, 0.86)
sun = bpy.data.objects.new("prev_sun", sun_d)
prev_col.objects.link(sun)
sun.rotation_euler = Euler((math.radians(52), 0, math.radians(38)), "XYZ")

fill_d = bpy.data.lights.new("prev_fill", "AREA")
fill_d.energy = 110
fill_d.size = 3.5
fill_d.color = (0.80, 0.86, 1.0)
fill = bpy.data.objects.new("prev_fill", fill_d)
prev_col.objects.link(fill)
fill.location = (2.6, 2.4, 2.0)
fill.rotation_euler = Euler((math.radians(58), 0, math.radians(140)), "XYZ")

rim_d = bpy.data.lights.new("prev_rim", "AREA")
rim_d.energy = 150
rim_d.size = 2.5
rim_d.color = (1.0, 0.88, 0.78)
rim = bpy.data.objects.new("prev_rim", rim_d)
prev_col.objects.link(rim)
rim.location = (-1.8, -2.4, 2.2)
rim.rotation_euler = Euler((math.radians(56), 0, math.radians(-40)), "XYZ")

# Welt-Hintergrund
world = bpy.data.worlds.new("LilaWorld")
sc.world = world
world.use_nodes = True
bg = world.node_tree.nodes.get("Background")
bg.inputs["Color"].default_value = hexcol("#E7E8DC")
bg.inputs["Strength"].default_value = 0.85

# Kamera
cam_d = bpy.data.cameras.new("prev_cam")
cam = bpy.data.objects.new("prev_cam", cam_d)
prev_col.objects.link(cam)
sc.camera = cam


def look_at(obj, target):
    d = Vector(target) - obj.location
    obj.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


# Render-Einstellungen
try:
    sc.render.engine = "BLENDER_EEVEE"
except TypeError:  # Blender 4.2–4.5
    sc.render.engine = "BLENDER_EEVEE_NEXT"
try:
    sc.eevee.taa_render_samples = 32
except Exception:
    pass
try:
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
except Exception:
    pass
sc.render.image_settings.file_format = "PNG"
sc.render.film_transparent = False
sc.render.resolution_percentage = 100


def render_to(path, res, cam_kind, cam_pos, target=(0, 0, 0.55), ortho_scale=1.35, lens=55, backdrop_visible=False):
    try:
        backdrop.hide_render = not backdrop_visible
    except Exception:
        pass
    sc.render.resolution_x, sc.render.resolution_y = res
    if cam_kind == "ORTHO":
        cam_d.type = "ORTHO"
        cam_d.ortho_scale = ortho_scale
    else:
        cam_d.type = "PERSP"
        cam_d.lens = lens
    cam_d.clip_start = 0.05
    cam_d.clip_end = 100
    cam.location = cam_pos
    look_at(cam, target)
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("RENDER", path)


# Hero (3/4, Gesicht sichtbar; Lila schaut nach +Y)
render_to(os.path.join(PREV_DIR, "lila_hero.png"), (1100, 1100), "PERSP", (1.55, 2.55, 1.08), target=(0, 0.02, 0.54), lens=62, backdrop_visible=True)
# Turnaround (orthografisch)
views = [("front", (0, 4.0, 0.56), (0, 0, 0)), ("threeq", (2.9, 2.9, 0.62), (0, 0, 0)),
         ("side", (4.0, 0, 0.56), (0, 0, 0)), ("back", (0, -4.0, 0.56), (0, 0, 0))]
for name, pos, tgt in views:
    render_to(os.path.join(PREV_DIR, f"lila_{name}.png"), (820, 900), "ORTHO", pos, target=(0, 0.0, 0.55), ortho_scale=1.30)

# ------------------------------------------------------------------ Export
# Previews für Export ausblenden/entfernen (nur Modell ins GLB)
for ob in list(prev_col.objects):
    bpy.data.objects.remove(ob, do_unlink=True)
bpy.data.collections.remove(prev_col)

# sauber auswählen: Root + alle Teile
bpy.ops.object.select_all(action="DESELECT")
for ob in [root] + parts:
    ob.select_set(True)
bpy.context.view_layer.objects.active = root

blend_path = os.path.join(OUT_DIR, "lila.blend")
if "FINISHED" not in bpy.ops.wm.save_as_mainfile(filepath=blend_path):
    raise RuntimeError("Blender export failed: bpy.ops.wm.save_as_mainfile")
print("SAVED", blend_path)

glb_path = os.path.join(OUT_DIR, "lila.glb")
if "FINISHED" not in bpy.ops.export_scene.gltf(filepath=glb_path, export_format="GLB", use_selection=True, export_apply=True,
                          export_yup=True, export_materials="EXPORT", export_cameras=False, export_lights=False):
    raise RuntimeError("Blender export failed: bpy.ops.export_scene.gltf")
print("EXPORTED", glb_path)

# Statistik
tris = 0
verts = 0
for ob in parts:
    if ob.type == "MESH":
        me = ob.data
        me.calc_loop_triangles()
        tris += len(me.loop_triangles)
        verts += len(me.vertices)
bbmin = Vector((9, 9, 9))
bbmax = Vector((-9, -9, -9))
for ob in parts:
    if ob.type == "MESH":
        for c in ob.bound_box:
            w = ob.matrix_world @ Vector(c)
            bbmin.x, bbmin.y, bbmin.z = min(bbmin.x, w.x), min(bbmin.y, w.y), min(bbmin.z, w.z)
            bbmax.x, bbmax.y, bbmax.z = max(bbmax.x, w.x), max(bbmax.y, w.y), max(bbmax.z, w.z)
print(f"STATS parts={len(parts)} verts={verts} tris={tris} bbox=({bbmin.x:.2f},{bbmin.y:.2f},{bbmin.z:.2f})..({bbmax.x:.2f},{bbmax.y:.2f},{bbmax.z:.2f})")
print("DONE")
