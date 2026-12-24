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


def build_state_text(state, world, task_text, tick, max_ticks, last_result, recent, notebook, stuck):
    """Kompakter Zustandstext für das Modell (Spec §6)."""
    rays = G.five_rays(state.x, state.y, state.yaw, W.all_colliders(world), W.MAX_DIST)
    lines = [
        f"Aufgabe: {task_text}",
        f"Tick {tick}/{max_ticks} · Position: (x={state.x:.2f}, y={state.y:.2f}) m · Blick: {state.yaw:.0f}° ({compass_name(state.yaw)})",
        "Abstände Boden (0,25 m): "
        f"geradeaus {_fmt_dist(rays['geradeaus'])} · schräg links {_fmt_dist(rays['schraeg_links'])} · "
        f"links {_fmt_dist(rays['links'])} · schräg rechts {_fmt_dist(rays['schraeg_rechts'])} · "
        f"rechts {_fmt_dist(rays['rechts'])}",
        f"Letzte Aktion: {last_result.get('message', 'noch keine')}",
    ]
    if recent:
        lines.append("Davor: " + " | ".join(recent[-2:]))
    held = W.DISPLAY_NAMES.get(world.held) if world.held else "nichts"
    lines.append(f"Getragen: {held} · Notizbuch: {notebook or '(leer)'}")
    if stuck:
        lines.append("Hinweis: Du steckst fest — ändere die Richtung oder drehe dich.")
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
