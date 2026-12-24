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
