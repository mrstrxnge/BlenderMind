"""Blender-Live-Ansicht für BlenderMind.

Läuft in der Blender-GUI (wird beim Öffnen der Live-Datei per -P gestartet oder von Hand:
Scripting → Öffnen → diesen Text ausführen). Liest ~/Library/Application Support/BlenderMind/live_view.json
(die App schreibt sie laufend) und bewegt:
  char_root      = KI-Figur (Worker, 1,75 m)
  observer_root  = Beobachter (Ritter, 1,65 m)
  live_camera    = Kamera, die der KI folgt (folgt ihr in festem Abstand)
Alles in Originalgröße (Figuren werden im Paket-Bau passend skaliert).
"""
import json
import math
import os

import bpy
from mathutils import Vector

LIVE = os.path.join(os.path.expanduser("~"), "Library", "Application Support", "BlenderMind", "live_view.json")
_state = {"did": False}


def _apply():
    try:
        with open(LIVE, encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        return 0.2
    being = d.get("being") or {}
    obs = d.get("observer") or {}
    cr = bpy.data.objects.get("char_root")
    orr = bpy.data.objects.get("observer_root")
    if cr is not None and being:
        cr.location = (float(being.get("x", 0.0)), float(being.get("y", 0.0)), float(being.get("z", 0.0) or 0.0))
        cr.rotation_euler = (0.0, 0.0, -math.radians(float(being.get("yaw", 0.0))))
        body = d.get("body") or {}
        cr.rotation_euler.x = body.get("lean",0.)
        cr.rotation_euler.y = body.get("sway",0.)
        for side in ("L","R"):
            if not all(side+k in body for k in "xyz"):
                continue
            target = bpy.data.objects.get("bm_foot_"+side)
            if target is not None and target.parent is None:
                target.location = tuple(body[side+k] for k in "xyz")
                target.location.z += target.get("ankle_height",.08)
    if orr is not None and obs:
        orr.location = (float(obs.get("x", 0.0)), float(obs.get("y", 0.0)), float(obs.get("z", 0.0) or 0.0))
        orr.rotation_euler = (0.0, 0.0, -math.radians(float(obs.get("yaw", 0.0))))
    cam = bpy.data.objects.get("live_camera")
    if cam is not None and being:
        bx, by, bz = float(being.get("x", 0.0)), float(being.get("y", 0.0)), float(being.get("z", 0.0) or 0.0)
        loc = Vector((bx + 3.2, by - 4.5, bz + 2.4))
        cam.location = loc
        cam.rotation_euler = (Vector((bx, by, bz + 1.0)) - loc).to_track_quat("-Z", "Y").to_euler()
    if not _state["did"]:
        _state["did"] = True
        try:
            for scr in bpy.data.screens:
                for area in scr.areas:
                    if area.type == "VIEW_3D":
                        for sp in area.spaces:
                            if sp.type == "VIEW_3D" and sp.region_3d is not None:
                                sp.region_3d.view_perspective = "CAMERA"
        except Exception:  # noqa: BLE001
            pass
    try:
        for win in bpy.context.window_manager.windows:
            for area in win.screen.areas:
                if area.type == "VIEW_3D":
                    area.tag_redraw()
    except Exception:  # noqa: BLE001
        pass
    return 0.12


if not bpy.app.timers.is_registered(_apply):
    bpy.app.timers.register(_apply, first_interval=0.2, persistent=True)
print("BlenderMind Live-Ansicht aktiv — liest", LIVE)
