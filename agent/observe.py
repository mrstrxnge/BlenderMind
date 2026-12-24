"""Wahrnehmung: Zustandstext (pur) + POV-Render (bpy, nur in Funktionen importiert)."""
import os

from . import geometry as G
from . import worlddata as W

COMPASS = ["N", "NO", "O", "SO", "S", "SW", "W", "NW"]
RESOLUTION = (448, 336)
POV_PITCH_DEG = -8.0


def compass_name(yaw_deg):
    return COMPASS[int(((yaw_deg % 360.0) + 22.5) // 45.0) % 8]


def _fmt_dist(v):
    return ">30 m (frei)" if v >= W.MAX_DIST - 0.05 else f"{v:.1f} m"


def balls_in_reach(state, world):
    """Ballnamen, die der Charakter jetzt greifen könnte (≤ REACH Abstand)."""
    out = []
    for name, b in world.balls.items():
        if b["support"] not in ("ground", "table"):
            continue
        if ((b["x"] - state.x) ** 2 + (b["y"] - state.y) ** 2) ** 0.5 <= W.REACH + 1e-6:
            out.append(name)
    return out


def build_state_text(state, world, task_text, tick, max_ticks, last_result, recent, notebook, hint=""):
    """Kompakter Zustandstext für das Modell (Spec §6)."""
    rays = G.five_rays(state.x, state.y, state.yaw, W.all_colliders(world), W.MAX_DIST)
    lines = [
        f"Aufgabe: {task_text}",
        f"Tick {tick}/{max_ticks} · Position: (x={state.x:.2f}, y={state.y:.2f}) m · Blick: {state.yaw:.0f}° ({compass_name(state.yaw)})",
        "Abstände Boden (0,25 m): "
        f"geradeaus {_fmt_dist(rays['geradeaus'])} · schräg links {_fmt_dist(rays['schraeg_links'])} · "
        f"links {_fmt_dist(rays['links'])} · schräg rechts {_fmt_dist(rays['schraeg_rechts'])} · "
        f"rechts {_fmt_dist(rays['rechts'])}",
    ]
    if rays["geradeaus"] < 1.2:
        lines.append(f"Achtung: vorne Hindernis in {rays['geradeaus']:.1f} m — nicht geradeaus weitergehen.")
    reach = balls_in_reach(state, world)
    lines.append("In Greifreichweite: " + (", ".join(W.DISPLAY_NAMES[n] for n in reach) if reach else "nichts"))
    lines.append(f"Letzte Aktion: {last_result.get('message', 'noch keine')}")
    if recent:
        lines.append("Davor: " + " | ".join(recent[-2:]))
    held = W.DISPLAY_NAMES.get(world.held) if world.held else "nichts"
    lines.append(f"Getragen: {held} · Notizbuch: {notebook or '(leer)'}")
    if hint:
        lines.append(hint)
    return "\n".join(lines)


# --- Blender-Teil ---------------------------------------------------------

def render_pov(out_path, resolution=RESOLUTION, samples=8):
    """POV-Bild aus char_camera rendern (EEVEE, headless-tauglich)."""
    import bpy
    scene = bpy.context.scene
    r = scene.render
    r.engine = "BLENDER_EEVEE"
    r.resolution_x, r.resolution_y = resolution
    r.resolution_percentage = 100
    r.image_settings.file_format = "PNG"
    r.filepath = out_path
    scene.eevee.taa_render_samples = samples
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    bpy.ops.render.render(write_still=True)
    return out_path


def render_view(camera_name, out_path, resolution=RESOLUTION, samples=8):
    """Render aus einer beliebigen Kamera (z. B. god_camera) ohne scene.camera zu ändern."""
    import bpy
    scene = bpy.context.scene
    prev = scene.camera
    scene.camera = bpy.data.objects[camera_name]
    try:
        return render_pov(out_path, resolution, samples)
    finally:
        scene.camera = prev
