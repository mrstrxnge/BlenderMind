"""Original Lila model shared by the exporter and the native observer.

No scene reset, file accesses, name lookups or global material edits here.
"""
import bmesh
import bpy
import math
from mathutils import Vector, Euler

EYE_HEIGHT = 0.802


def srgb_to_lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hexcol(h):
    h = h.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    return (srgb_to_lin(r), srgb_to_lin(g), srgb_to_lin(b), 1.0)


class Builder:
    def __init__(self):
        self.owned = []

    def new(self, group, *args):
        block = group.new(*args)
        self.owned.append(block)
        return block

    def mat(self, name, hexc, rough=0.85, metallic=0.0, spec=0.25, emit=0.0):
        m = self.new(bpy.data.materials, name)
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

    def bm_to_obj(self, bm, name, material, coll, smooth=False, loc=(0, 0, 0), rot=None):
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        me = self.new(bpy.data.meshes, name)
        bm.to_mesh(me)
        bm.free()
        ob = self.new(bpy.data.objects, name, me)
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

    def make_ellipsoid(self, name, material, loc, radii, seg=12, rings=8, pear=0.0, smooth=False, coll=None):
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=1.0)
        for v in bm.verts:
            x, y, z = v.co
            f = 1.0 - pear * z
            v.co = Vector((x * radii[0] * f, y * radii[1] * f, z * radii[2]))
        return self.bm_to_obj(bm, name, material, coll, smooth=smooth, loc=loc)

    def make_ico(self, name, material, loc, radius, subdiv=1, smooth=False, coll=None, scale=None):
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=radius)
        if scale:
            for v in bm.verts:
                v.co = Vector((v.co.x * scale[0], v.co.y * scale[1], v.co.z * scale[2]))
        return self.bm_to_obj(bm, name, material, coll, smooth=smooth, loc=loc)

    def make_feather(self, name, material, tip_material, coll, root, length=0.22, width=0.085, thickness=0.010,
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
        return self.bm_to_obj(bm, name, [material, tip_material], coll, loc=root, rot=rot)

    def make_beak_part(self, name, material, coll, stations, tip, sides=8):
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
        return self.bm_to_obj(bm, name, material, coll)

    def make_cone(self, name, material, coll, loc, radius1, radius2, depth, segments=6, rot=(0, 0, 0)):
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segments, radius1=radius1,
                              radius2=radius2, depth=depth)
        return self.bm_to_obj(bm, name, material, coll, loc=loc, rot=rot)

    def make_toe(self, name, material, coll, root, yaw, length, w0, w1, h0, h1, drop=0.0):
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
        return self.bm_to_obj(bm, name, material, coll, loc=root, rot=(0, 0, yaw))

    def create(self):
        M_BODY = self.mat("LilaBody", "#8F86C9", 0.88)          # Lavendel
        M_BELLY = self.mat("LilaBelly", "#F4EAD8", 0.90)        # Creme
        M_FACE = self.mat("LilaFace", "#F7EFDF", 0.90)
        M_WING = self.mat("LilaWing", "#7B72B4", 0.88)
        M_PLUM = self.mat("LilaPlum", "#5C5292", 0.85)          # Haube / Schwanz
        M_CORAL = self.mat("LilaCoral", "#F08C5E", 0.62)        # Schnabel / Füße
        M_CORAL_D = self.mat("LilaCoralDark", "#CF6E48", 0.66)  # Unterschnabel
        M_EYE = self.mat("LilaEye", "#1C1A2A", 0.12, spec=0.6)
        M_GLINT = self.mat("LilaGlint", "#FFFFFF", 0.10, emit=0.35)
        M_BLUSH = self.mat("LilaBlush", "#E7A3B6", 0.92)

        model_col = self.new(bpy.data.collections, "Lila")
        root = self.new(bpy.data.objects, "lila_root", None)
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
        body = add(self.make_ellipsoid("lila_body", [M_BODY, M_BELLY], (0, 0, 0.47), (0.315, 0.335, 0.335), seg=12, rings=8, pear=0.11, coll=model_col))
        for poly in body.data.polygons:
            c = poly.center
            nx, ny, nz = c.x / 0.315, c.y / 0.335, c.z / 0.335
            if ny > 0.28 and -0.82 < nz < 0.58 and abs(nx) < 0.72:
                poly.material_index = 1
        head = add(self.make_ellipsoid("lila_head", [M_BODY, M_FACE], (0, 0.075, 0.765), (0.215, 0.205, 0.195), seg=12, rings=8, coll=model_col))
        for poly in head.data.polygons:
            c = poly.center
            nx, ny, nz = c.x / 0.215, c.y / 0.205, c.z / 0.195
            if ny > 0.42 and -0.60 < nz < 0.60 and abs(nx) < 0.80:
                poly.material_index = 1

        # Augen + Glanzlichter + Wangen
        for sx, side in ((1, "L"), (-1, "R")):
            ec = (sx * 0.082, 0.271, EYE_HEIGHT)
            add(self.make_ellipsoid(f"lila_eye_{side}", M_EYE, ec, (0.047, 0.043, 0.047), seg=12, rings=8, smooth=True, coll=model_col))
            add(self.make_ico(f"lila_glint_{side}", M_GLINT, (ec[0] - 0.013, ec[1] + 0.038, ec[2] + 0.017), 0.0125, subdiv=2, smooth=True, coll=model_col))
            add(self.make_ico(f"lila_glint2_{side}", M_GLINT, (ec[0] + 0.014, ec[1] + 0.041, ec[2] - 0.014), 0.0055, subdiv=1, smooth=True, coll=model_col))
            add(self.make_ellipsoid(f"lila_blush_{side}", M_BLUSH, (sx * 0.137, 0.242, 0.741), (0.036, 0.022, 0.027), seg=10, rings=5, coll=model_col))

        # Kurzer, leicht nach unten gebogener Korallenschnabel (bewusst kein Kiwi-Langsschnabel)
        add(self.make_beak_part("lila_beak_upper", M_CORAL, model_col,
                           stations=[(0.268, 0.772, 0.056, 0.042), (0.325, 0.768, 0.047, 0.036),
                                     (0.380, 0.750, 0.030, 0.024), (0.425, 0.726, 0.014, 0.011)],
                           tip=(0, 0.462, 0.704), sides=8))
        add(self.make_beak_part("lila_beak_lower", M_CORAL_D, model_col,
                           stations=[(0.262, 0.744, 0.036, 0.020), (0.312, 0.735, 0.028, 0.016),
                                     (0.355, 0.719, 0.016, 0.010)],
                           tip=(0, 0.408, 0.699), sides=6))

        # Federhaube (3 klar getrennte Blattfedern, nach außen gefächert, kleine korallfarbene Spitzen)
        add(self.make_feather("lila_crest_c", M_PLUM, M_CORAL, model_col, (0, 0.032, 0.916), length=0.230, width=0.120, thickness=0.030, rot=(math.radians(-12), 0, 0), tip_from=0.82))
        add(self.make_feather("lila_crest_l", M_PLUM, M_CORAL, model_col, (0.060, 0.008, 0.892), length=0.190, width=0.105, thickness=0.024, rot=(math.radians(-18), math.radians(44), 0), tip_from=0.82))
        add(self.make_feather("lila_crest_r", M_PLUM, M_CORAL, model_col, (-0.060, 0.008, 0.892), length=0.190, width=0.105, thickness=0.024, rot=(math.radians(-18), math.radians(-44), 0), tip_from=0.82))

        # Kleine Flügel
        for sx, side in ((1, "L"), (-1, "R")):
            add(self.make_ellipsoid(f"lila_wing_{side}", M_WING, (sx * 0.292, -0.020, 0.490), (0.052, 0.145, 0.118),
                               seg=10, rings=6, smooth=False, coll=model_col))
            # (Flügelobjekt leicht neigen)
            parts[-1].rotation_euler = Euler((math.radians(12), math.radians(sx * 8), math.radians(sx * -10)), "XYZ")

        # Fächerschwanz (3 Federn, deutlich sichtbar nach hinten oben gefächert)
        add(self.make_feather("lila_tail_c", M_PLUM, M_BELLY, model_col, (0, -0.292, 0.465), length=0.300, width=0.120, thickness=0.024, rot=(math.radians(46), 0, 0), tip_from=0.86))
        add(self.make_feather("lila_tail_l", M_PLUM, M_BELLY, model_col, (0.072, -0.278, 0.452), length=0.250, width=0.108, thickness=0.020, rot=(math.radians(46), 0, math.radians(24)), tip_from=0.86))
        add(self.make_feather("lila_tail_r", M_PLUM, M_BELLY, model_col, (-0.072, -0.278, 0.452), length=0.250, width=0.108, thickness=0.020, rot=(math.radians(46), 0, math.radians(-24)), tip_from=0.86))

        # Beine (kurz, korallfarben, 6-kantig) & Füße (3 Zehen vorn + 1 hinten)
        for sx, side in ((1, "L"), (-1, "R")):
            add(self.make_cone(f"lila_leg_{side}", M_CORAL, model_col, (sx * 0.112, 0.015, 0.105), 0.028, 0.040, 0.16, segments=6))
            fyaw = sx * math.radians(-7)
            for ti, (yaw_deg, ln) in enumerate(((-30, 0.115), (0, 0.135), (30, 0.115))):
                add(self.make_toe(f"lila_toe_{side}{ti}", M_CORAL, model_col, (sx * 0.112, 0.030, 0.0),
                             fyaw + math.radians(yaw_deg), ln, 0.044, 0.018, 0.034, 0.012))
            add(self.make_toe(f"lila_toe_{side}_back", M_CORAL, model_col, (sx * 0.112, 0.022, 0.0),
                         fyaw + math.pi, 0.070, 0.040, 0.016, 0.030, 0.010))
        return model_col, root, parts
