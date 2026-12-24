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


def _object_point(name, world):
    """(x, y, ungefährer Radius) des Objekts, oder None wenn gerade nicht in der Welt."""
    if name in W.BALL_NAMES:
        b = world.balls[name]
        return b["x"], b["y"], W.BALL_RADIUS
    o = W.OBJECTS.get(name)
    if o is None:
        return None
    x0, y0, x1, y1 = o["box"]
    return (x0 + x1) / 2.0, (y0 + y1) / 2.0, max(x1 - x0, y1 - y0) * 0.55


def visible_objects(state, world, half_fov=HALF_FOV_DEG):
    """Objekte aus SIGHT_OBJECTS, die im Blickfeld (±half_fov) und unverdeckt sind."""
    colliders = W.all_colliders(world)
    out = []
    for name in W.SIGHT_OBJECTS:
        pt = _object_point(name, world)
        if pt is None:
            continue
        ox, oy, orad = pt
        dx, dy = ox - state.x, oy - state.y
        dist = math.hypot(dx, dy)
        if dist < 1e-6:
            continue
        bearing = (math.degrees(math.atan2(dx, dy)) - state.yaw + 180.0) % 360.0 - 180.0
        if abs(bearing) > half_fov:
            continue
        hit = G.raycast(state.x, state.y, state.yaw + bearing, colliders, W.MAX_DIST)
        if hit >= dist - orad - 0.05:
            out.append(name)
    return out


def build_life_state_text(state, world, tick, self_lines, boredom_line, memory_lines, chat_lines,
                          last_result, recent, notebook, hint="", observer_line="",
                          handoff_lines=None, remarkable_lines=None, chat_history_lines=None,
                          needs_line="", offers_line="", skills_line=""):
    """Zustandstext im Lebensmodus (v3): Selbst → Handoff/Remarkable → Lage → Erinnerungen → Chat → Aktion."""
    rays = G.five_rays(state.x, state.y, state.yaw, W.all_colliders(world), W.MAX_DIST)
    lines = ["Du lebst im Waldlager. Niemand gibt dir Aufgaben — du entscheidest, was du tust."]
    lines.extend(self_lines or [])
    lines.extend(handoff_lines or [])
    lines.extend(remarkable_lines or [])
    lines.append(f"Tick {tick} · Position: (x={state.x:.2f}, y={state.y:.2f}) m · Blick: {state.yaw:.0f}° ({compass_name(state.yaw)})")
    lines.append(
        "Abstände Boden (0,25 m): "
        f"geradeaus (0°) {_fmt_dist(rays['geradeaus'])} · schräg links (−30°) {_fmt_dist(rays['schraeg_links'])} · "
        f"links (−60°) {_fmt_dist(rays['links'])} · schräg rechts (+30°) {_fmt_dist(rays['schraeg_rechts'])} · "
        f"rechts (+60°) {_fmt_dist(rays['rechts'])}")
    if rays["geradeaus"] < 1.2:
        lines.append(f"Achtung: vorne Hindernis in {rays['geradeaus']:.1f} m — nicht geradeaus weitergehen.")
    bits = []
    for n in visible_objects(state, world):
        pt = _object_point(n, world)
        if pt is None:
            continue
        dx, dy = pt[0] - state.x, pt[1] - state.y
        rel = (math.degrees(math.atan2(dx, dy)) - state.yaw + 180.0) % 360.0 - 180.0
        side = "Mitte" if abs(rel) <= 20 else ("rechts" if rel > 0 else "links")
        bits.append(f"{W.DISPLAY_NAMES.get(n, n)} ({side}, {math.hypot(dx, dy):.1f} m)")
    lines.append("Im Blickfeld: " + (" · ".join(bits) if bits else "nichts Bekanntes"))
    if observer_line:
        lines.append(observer_line)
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
