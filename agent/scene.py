"""Szenen-Anbindung: spiegelt CharState/World in Blender-Objekte. bpy nur in Funktionen."""
import math

from . import worlddata as W


def setup_world_objects(state, world):
    """Char-Figur (Roboter) und Bälle an den Spielzustand anpassen (Städtchen ist statisch)."""
    import bpy
    D = bpy.data.objects

    root = D["char_root"]
    root.location = (state.x, state.y, 0.0)
    # yaw 0 = +y (Norden); Blender dreht CCW um +z → negativer Winkel
    root.rotation_euler = (0.0, 0.0, -math.radians(state.yaw))

    for name in W.BALL_NAMES:
        b = world.balls[name]
        D[name].location = (b["x"], b["y"], b["z"])


def use_char_camera():
    import bpy
    bpy.context.scene.camera = bpy.data.objects["char_camera"]


# --- Beobachter-Figur (zweiter Charakter, orange) --------------------------

def ensure_observer():
    """Beobachter-Figur liegt fertig im world.blend (observer_root, Ritter, orange)."""
    import bpy
    return bpy.data.objects.get("observer_root")


def set_observer(x=None, y=None, yaw=None):
    """Beobachter-Figur setzen; x=None blendet sie aus."""
    import bpy
    root = bpy.data.objects.get("observer_root")
    if root is None:
        return
    if x is None:
        root.hide_render = True
        root.hide_viewport = True
        return
    root.location = (x, y, 0.0)
    root.rotation_euler = (0.0, 0.0, -math.radians(yaw or 0.0))
    root.hide_render = False
    root.hide_viewport = False
