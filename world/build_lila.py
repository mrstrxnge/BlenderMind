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
from mathutils import Vector, Euler

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "assets", "chars")
PREV_DIR = os.path.join(OUT_DIR, "previews")
os.makedirs(PREV_DIR, exist_ok=True)

# ------------------------------------------------------------------ Aufräumen
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene


# ------------------------------------------------------------------ Farben & Materialien
def srgb_to_lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hexcol(h):
    h = h.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    return (srgb_to_lin(r), srgb_to_lin(g), srgb_to_lin(b), 1.0)


def mat(name, hexc, rough=0.85, metallic=0.0, spec=0.25, emit=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bs = m.node_tree.nodes.get("Principled BSDF")
    col = hexcol(hexc)
    bs.inputs["Base Color"].default_value = col
    bs.inputs["Roughness"].default_value = rough
    bs.inputs["Metallic"].default_value = metallic
    try:
        bs.inputs["Specular IOR Level"].default_value = spec
    except Exception:
        pass
    if emit > 0:
        try:
            bs.inputs["Emission Color"].default_value = col
            bs.inputs["Emission Strength"].default_value = emit
        except Exception:
            pass
    m.diffuse_color = col
    return m


M_BODY = mat("LilaBody", "#8F86C9", 0.88)          # Lavendel
M_BELLY = mat("LilaBelly", "#F4EAD8", 0.90)        # Creme
M_FACE = mat("LilaFace", "#F7EFDF", 0.90)
M_WING = mat("LilaWing", "#7B72B4", 0.88)
M_PLUM = mat("LilaPlum", "#5C5292", 0.85)          # Haube / Schwanz
M_CORAL = mat("LilaCoral", "#F08C5E", 0.62)        # Schnabel / Füße
M_CORAL_D = mat("LilaCoralDark", "#CF6E48", 0.66)  # Unterschnabel
M_EYE = mat("LilaEye", "#1C1A2A", 0.12, spec=0.6)
M_GLINT = mat("LilaGlint", "#FFFFFF", 0.10, emit=0.35)
M_BLUSH = mat("LilaBlush", "#E7A3B6", 0.92)
M_GRASS = mat("PreviewGrass", "#7FA66B", 0.92)
M_GRASS2 = mat("PreviewGrass2", "#6C955C", 0.92)
M_STONE = mat("PreviewStone", "#B9B4A8", 0.92)
M_FLOOR = mat("PreviewFloor", "#DCE2CF", 0.95)
M_DIRT = mat("PreviewDirt", "#CDBFA6", 0.95)


# ------------------------------------------------------------------ Mesh-Helfer
def link(ob, coll):
    coll.objects.link(ob)
    return ob


def bm_to_obj(bm, name, material, coll, smooth=False, loc=(0, 0, 0), rot=None):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    if material is not None:
        if isinstance(material, (list, tuple)):
            for m in material:
                me.materials.append(m)
        else:
            me.materials.append(material)
    for p in me.polygons:
        p.use_smooth = smooth
    ob.location = loc
    if rot:
        ob.rotation_euler = Euler(rot, "XYZ")
    return ob


def make_ellipsoid(name, material, loc, radii, seg=12, rings=8, pear=0.0, smooth=False, coll=None):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=1.0)
    for v in bm.verts:
        x, y, z = v.co
        f = 1.0 - pear * z
        v.co = Vector((x * radii[0] * f, y * radii[1] * f, z * radii[2]))
    return bm_to_obj(bm, name, material, coll, smooth=smooth, loc=loc)


def make_ico(name, material, loc, radius, subdiv=1, smooth=False, coll=None, scale=None):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=radius)
    if scale:
        for v in bm.verts:
            v.co = Vector((v.co.x * scale[0], v.co.y * scale[1], v.co.z * scale[2]))
    return bm_to_obj(bm, name, material, coll, smooth=smooth, loc=loc)


def make_feather(name, material, tip_material, coll, root, length=0.22, width=0.085, thickness=0.010,
                 rot=(0, 0, 0), tip_from=0.68):
    """Flaches, facettiertes Federblatt (Loft über Ringe), Spitze in eigener Farbe."""
    stations = [(0.00, 0.16, 0.55), (0.12, 0.70, 1.00), (0.42, 0.95, 0.95), (0.68, 0.80, 0.78),
                (0.86, 0.48, 0.55), (1.00, 0.10, 0.20)]
    bm = bmesh.new()
    rings = []
    for t, wf, tf in stations:
        w = width * 0.5 * wf
        th = thickness * 0.5 * tf
        z = t * length
        vs = [bm.verts.new((-w, -th, z)), bm.verts.new((w, -th, z)), bm.verts.new((w, th, z)), bm.verts.new((-w, th, z))]
        rings.append((t, vs))
    for i in range(len(rings) - 1):
        t0, a = rings[i]
        t1, b = rings[i + 1]
        for k in range(4):
            v = [a[k], a[(k + 1) % 4], b[(k + 1) % 4], b[k]]
            f = bm.faces.new(v)
            f.material_index = 0 if t1 <= tip_from + 1e-6 else 1
    bm.faces.new(list(reversed(rings[0][1]))).material_index = 0
    bm.faces.new(rings[-1][1]).material_index = 1
    return bm_to_obj(bm, name, [material, tip_material], coll, loc=root, rot=rot)


def make_beak_part(name, material, coll, stations, tip, sides=8):
    """Schnabel-Hälfte aus elliptischen Ringen entlang +Y, Spitze als Punkt."""
    bm = bmesh.new()
    rings = []
    for (y, zc, rx, rz) in stations:
        vs = []
        for k in range(sides):
            a = 2 * math.pi * k / sides
            vs.append(bm.verts.new((math.cos(a) * rx, y, zc + math.sin(a) * rz)))
        rings.append(vs)
    for i in range(len(rings) - 1):
        a, b = rings[i], rings[i + 1]
        for k in range(sides):
            bm.faces.new([a[k], a[(k + 1) % sides], b[(k + 1) % sides], b[k]])
    tipv = bm.verts.new(tip)
    last = rings[-1]
    for k in range(sides):
        bm.faces.new([last[k], last[(k + 1) % sides], tipv])
    bm.faces.new(list(reversed(rings[0])))
    return bm_to_obj(bm, name, material, coll)


def make_cone(name, material, coll, loc, radius1, radius2, depth, segments=6, rot=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segments, radius1=radius1,
                          radius2=radius2, depth=depth)
    return bm_to_obj(bm, name, material, coll, loc=loc, rot=rot)


def make_toe(name, material, coll, root, yaw, length, w0, w1, h0, h1, drop=0.0):
    """Keilförmiger Zeh, liegt auf z=0, zeigt lokal +Y, dann um yaw gedreht."""
    bm = bmesh.new()
    z0, z1 = 0.0, 0.0
    lo = [bm.verts.new((-w0 / 2, 0, z0)), bm.verts.new((w0 / 2, 0, z0)),
          bm.verts.new((w0 / 2, 0, h0)), bm.verts.new((-w0 / 2, 0, h0))]
    hi = [bm.verts.new((-w1 / 2, length, z0 + drop)), bm.verts.new((w1 / 2, length, z0 + drop)),
          bm.verts.new((w1 / 2, length, z1 + h1 + drop)), bm.verts.new((-w1 / 2, length, z1 + h1 + drop))]
    bm.faces.new(list(reversed(lo)))
    bm.faces.new(hi)
    for k in range(4):
        bm.faces.new([lo[k], lo[(k + 1) % 4], hi[(k + 1) % 4], hi[k]])
    return bm_to_obj(bm, name, material, coll, loc=root, rot=(0, 0, yaw))


# ------------------------------------------------------------------ Modell bauen
model_col = bpy.data.collections.new("Lila")
sc.collection.children.link(model_col)
root = bpy.data.objects.new("lila_root", None)
root.empty_display_type = "PLAIN_AXES"
root.empty_display_size = 0.2
model_col.objects.link(root)
parts = []


def add(ob):
    ob.parent = root
    parts.append(ob)
    return ob


# Körper (leichte Birnenform, breiter unten) & abgesetzter runder Kopf → eigene Silhouette.
# Creme-Bauch und Creme-Gesichtsmaske sind direkte Materialflächen der Low-Poly-Körper (saubere Facetten,
# keine überlappenden Patch-Meshes → kein Z-Fighting/Facettenflimmern).
body = add(make_ellipsoid("lila_body", [M_BODY, M_BELLY], (0, 0, 0.47), (0.315, 0.335, 0.335), seg=12, rings=8, pear=0.11, coll=model_col))
for poly in body.data.polygons:
    c = poly.center
    nx, ny, nz = c.x / 0.315, c.y / 0.335, c.z / 0.335
    if ny > 0.28 and -0.82 < nz < 0.58 and abs(nx) < 0.72:
        poly.material_index = 1
head = add(make_ellipsoid("lila_head", [M_BODY, M_FACE], (0, 0.075, 0.765), (0.215, 0.205, 0.195), seg=12, rings=8, coll=model_col))
for poly in head.data.polygons:
    c = poly.center
    nx, ny, nz = c.x / 0.215, c.y / 0.205, c.z / 0.195
    if ny > 0.42 and -0.60 < nz < 0.60 and abs(nx) < 0.80:
        poly.material_index = 1

# Augen + Glanzlichter + Wangen
for sx, side in ((1, "L"), (-1, "R")):
    ec = (sx * 0.082, 0.271, 0.802)
    add(make_ellipsoid(f"lila_eye_{side}", M_EYE, ec, (0.047, 0.043, 0.047), seg=12, rings=8, smooth=True, coll=model_col))
    add(make_ico(f"lila_glint_{side}", M_GLINT, (ec[0] - 0.013, ec[1] + 0.038, ec[2] + 0.017), 0.0125, subdiv=2, smooth=True, coll=model_col))
    add(make_ico(f"lila_glint2_{side}", M_GLINT, (ec[0] + 0.014, ec[1] + 0.041, ec[2] - 0.014), 0.0055, subdiv=1, smooth=True, coll=model_col))
    add(make_ellipsoid(f"lila_blush_{side}", M_BLUSH, (sx * 0.137, 0.242, 0.741), (0.036, 0.022, 0.027), seg=10, rings=5, coll=model_col))

# Kurzer, leicht nach unten gebogener Korallenschnabel (bewusst kein Kiwi-Langsschnabel)
add(make_beak_part("lila_beak_upper", M_CORAL, model_col,
                   stations=[(0.268, 0.772, 0.056, 0.042), (0.325, 0.768, 0.047, 0.036),
                             (0.380, 0.750, 0.030, 0.024), (0.425, 0.726, 0.014, 0.011)],
                   tip=(0, 0.462, 0.704), sides=8))
add(make_beak_part("lila_beak_lower", M_CORAL_D, model_col,
                   stations=[(0.262, 0.744, 0.036, 0.020), (0.312, 0.735, 0.028, 0.016),
                             (0.355, 0.719, 0.016, 0.010)],
                   tip=(0, 0.408, 0.699), sides=6))

# Federhaube (3 klar getrennte Blattfedern, nach außen gefächert, kleine korallfarbene Spitzen)
add(make_feather("lila_crest_c", M_PLUM, M_CORAL, model_col, (0, 0.032, 0.916), length=0.230, width=0.120, thickness=0.030, rot=(math.radians(-12), 0, 0), tip_from=0.82))
add(make_feather("lila_crest_l", M_PLUM, M_CORAL, model_col, (0.060, 0.008, 0.892), length=0.190, width=0.105, thickness=0.024, rot=(math.radians(-18), math.radians(44), 0), tip_from=0.82))
add(make_feather("lila_crest_r", M_PLUM, M_CORAL, model_col, (-0.060, 0.008, 0.892), length=0.190, width=0.105, thickness=0.024, rot=(math.radians(-18), math.radians(-44), 0), tip_from=0.82))

# Kleine Flügel
for sx, side in ((1, "L"), (-1, "R")):
    add(make_ellipsoid(f"lila_wing_{side}", M_WING, (sx * 0.292, -0.020, 0.490), (0.052, 0.145, 0.118),
                       seg=10, rings=6, smooth=False, coll=model_col))
    # (Flügelobjekt leicht neigen)
    parts[-1].rotation_euler = Euler((math.radians(12), math.radians(sx * 8), math.radians(sx * -10)), "XYZ")

# Fächerschwanz (3 Federn, deutlich sichtbar nach hinten oben gefächert)
add(make_feather("lila_tail_c", M_PLUM, M_BELLY, model_col, (0, -0.292, 0.465), length=0.300, width=0.120, thickness=0.024, rot=(math.radians(46), 0, 0), tip_from=0.86))
add(make_feather("lila_tail_l", M_PLUM, M_BELLY, model_col, (0.072, -0.278, 0.452), length=0.250, width=0.108, thickness=0.020, rot=(math.radians(46), 0, math.radians(24)), tip_from=0.86))
add(make_feather("lila_tail_r", M_PLUM, M_BELLY, model_col, (-0.072, -0.278, 0.452), length=0.250, width=0.108, thickness=0.020, rot=(math.radians(46), 0, math.radians(-24)), tip_from=0.86))

# Beine (kurz, korallfarben, 6-kantig) & Füße (3 Zehen vorn + 1 hinten)
for sx, side in ((1, "L"), (-1, "R")):
    add(make_cone(f"lila_leg_{side}", M_CORAL, model_col, (sx * 0.112, 0.015, 0.105), 0.028, 0.040, 0.16, segments=6))
    fyaw = sx * math.radians(-7)
    for ti, (yaw_deg, ln) in enumerate(((-30, 0.115), (0, 0.135), (30, 0.115))):
        add(make_toe(f"lila_toe_{side}{ti}", M_CORAL, model_col, (sx * 0.112, 0.030, 0.0),
                     fyaw + math.radians(yaw_deg), ln, 0.044, 0.018, 0.034, 0.012))
    add(make_toe(f"lila_toe_{side}_back", M_CORAL, model_col, (sx * 0.112, 0.022, 0.0),
                 fyaw + math.pi, 0.070, 0.040, 0.016, 0.030, 0.010))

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
sc.render.engine = "BLENDER_EEVEE"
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
