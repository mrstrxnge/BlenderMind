"""Szenen-Anbindung: spiegelt CharState/World in Blender-Objekte. bpy nur in Funktionen."""
import math

from . import worlddata as W


def setup_world_objects(state, world):
    """Charakter, Bälle und Tür im Blender-Szene an den Spielzustand anpassen."""
    import bpy
    D = bpy.data.objects

    root = D["char_root"]
    root.location = (state.x, state.y, 0.0)
    # yaw 0 = +y (Norden); Blender dreht CCW um +z → negativer Winkel
    root.rotation_euler = (0.0, 0.0, -math.radians(state.yaw))

    for name in W.BALL_NAMES:
        b = world.balls[name]
        o = D[name]
        if b["support"] == "held":
            # 0,35 m voraus, z=0,95: unterhalb des POV-Bildrands → das Modell hält den
            # getragenen Ball nicht für einen Ball auf dem Boden (Zustandstext: Getragen).
            a = math.radians(state.yaw)
            o.location = (state.x + math.sin(a) * 0.35, state.y + math.cos(a) * 0.35, 0.95)
        else:
            o.location = (b["x"], b["y"], b["z"])

    D["door"].rotation_euler = (0.0, 0.0, math.radians(90.0) if world.door_open else 0.0)


def use_char_camera():
    import bpy
    bpy.context.scene.camera = bpy.data.objects["char_camera"]


# --- Beobachter-Charakter (zweiter Charakter, orange) ----------------------

def _observer_mat(name, rgb):
    import bpy
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    if b:
        b.inputs["Base Color"].default_value = (rgb[0], rgb[1], rgb[2], 1.0)
    return m


def ensure_observer():
    """Legt den Beobachter (Kapsel + Kopf + Augen) an, falls noch nicht da; unsichtbar bis gesetzt."""
    import bpy
    D = bpy.data.objects
    if "observer_root" in D:
        return D["observer_root"]
    orange = (1.0, 0.52, 0.08)
    dark = (0.02, 0.02, 0.02)
    bpy.ops.object.empty_add(location=(0.0, 0.0, 0.0))
    root = bpy.context.active_object
    root.name = "observer_root"
    parts = []
    bpy.ops.mesh.primitive_cylinder_add(location=(0.0, 0.0, 0.85), radius=0.26, depth=1.3, vertices=24)
    body = bpy.context.active_object
    body.name = "observer_body"
    body.data.materials.append(_observer_mat("m_observer", orange))
    parts.append(body)
    bpy.ops.mesh.primitive_uv_sphere_add(location=(0.0, 0.0, 1.5), radius=0.2, segments=24, ring_count=12)
    head = bpy.context.active_object
    head.name = "observer_head"
    bpy.ops.object.shade_smooth()
    head.data.materials.append(_observer_mat("m_observer", orange))
    parts.append(head)
    for i, sx in enumerate((-0.07, 0.07)):
        bpy.ops.mesh.primitive_uv_sphere_add(location=(sx, 0.19, 1.53), radius=0.035, segments=16, ring_count=8)
        eye = bpy.context.active_object
        eye.name = f"observer_eye_{i}"
        eye.data.materials.append(_observer_mat("m_observer_eye", dark))
        parts.append(eye)
    for o in parts:
        o.parent = root
    root.hide_render = True
    root.hide_viewport = True
    return root


def set_observer(x=None, y=None, yaw=None):
    """Beobachter-Capsule setzen; x=None blendet ihn aus."""
    import bpy
    root = ensure_observer()
    if x is None:
        root.hide_render = True
        return
    root.location = (x, y, 0.0)
    root.rotation_euler = (0.0, 0.0, -math.radians(yaw or 0.0))
    root.hide_render = False
