"""Wahrnehmung: Zustandstext (pur) + POV-Render (bpy, nur in Funktionen importiert)."""
import math
import os

from . import geometry as G
from . import mind as M
from . import worlddata as W

COMPASS = ["N", "NO", "O", "SO", "S", "SW", "W", "NW"]
RESOLUTION = (448, 336)
POV_PITCH_DEG = -8.0
HALF_FOV_DEG = 50.0


def compass_name(yaw_deg):
    return COMPASS[int(((yaw_deg % 360.0) + 22.5) // 45.0) % 8]


def _fmt_dist(v):
    return ">30 m (frei)" if v >= W.MAX_DIST - 0.05 else f"{v:.1f} m"


def build_life_state_text(state, world, tick, self_lines, boredom_line, memory_lines, chat_lines,
                          last_result, recent, notebook, hint="", observer_line="",
                          handoff_lines=None, remarkable_lines=None, chat_history_lines=None,
                          needs_line="", offers_line="", skills_line="", delta_line="", task_line=""):
    """Zustandstext im Lebensmodus (v3): Selbst → Handoff/Remarkable → Lage → Erinnerungen → Chat → Aktion."""
    rays = G.five_rays(state.x, state.y, state.yaw, W.all_colliders(world), W.MAX_DIST)
    lines = [f"Du lebst in {W.NAME}. Niemand gibt dir Aufgaben — du entscheidest, was du tust. Du siehst dein Kamerabild."]
    lines.extend(self_lines or [])
    lines.extend(handoff_lines or [])
    lines.extend(remarkable_lines or [])
    lines.append(f"Tick {tick} · Position: (x={state.x:.2f}, y={state.y:.2f}) m · Blick: {state.yaw:.0f}° ({compass_name(state.yaw)})")
    if delta_line:
        lines.append(delta_line)
    lines.append(
        "Abstände Boden (0,25 m): "
        f"geradeaus (0°) {_fmt_dist(rays['geradeaus'])} · schräg links (−30°) {_fmt_dist(rays['schraeg_links'])} · "
        f"links (−60°) {_fmt_dist(rays['links'])} · schräg rechts (+30°) {_fmt_dist(rays['schraeg_rechts'])} · "
        f"rechts (+60°) {_fmt_dist(rays['rechts'])}")
    if rays["geradeaus"] < 1.2:
        lines.append(f"Achtung: vorne Hindernis in {rays['geradeaus']:.1f} m — nicht geradeaus weitergehen.")
    if observer_line:
        lines.append(observer_line)
    if task_line:
        lines.append(task_line)
    if boredom_line:
        lines.append(boredom_line)
    if needs_line:
        lines.append(needs_line)
    if offers_line:
        lines.append(offers_line)
    if skills_line:
        lines.append(skills_line)
    for m in memory_lines or []:
        lines.append(f"Erinnerung: {m}")
    lines.extend(chat_history_lines or [])
    lines.extend(chat_lines or [])
    lines.append(f"Letzte Aktion: {last_result.get('message', 'noch keine')}")
    if recent:
        lines.append("Davor: " + " | ".join(recent[-2:]))
    lines.append(f"Notizbuch: {notebook or '(leer)'}")
    if hint:
        lines.append(hint)
    return "\n".join(lines)


# --- Blender-Teil ---------------------------------------------------------

def render_pov(out_path, resolution=RESOLUTION, samples=8):
    """POV-Bild aus char_camera rendern (EEVEE, headless-tauglich)."""
    import bpy
    scene = bpy.context.scene
    r = scene.render
    try:
        r.engine = "BLENDER_EEVEE"
    except TypeError:  # Blender 4.2–4.x
        r.engine = "BLENDER_EEVEE_NEXT"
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
