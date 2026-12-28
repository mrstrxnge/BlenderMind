"""Single-scene Blender HUD. All bpy/GPU work is confined to Blender callbacks."""
from collections import deque
import math
import struct
import time
import zlib

import bpy
import blf
import gpu
from bpy_extras.view3d_utils import location_3d_to_region_2d
from mathutils import Euler, Matrix, Vector
from . import native_actor, native_map, native_debug, native_items
from .native_link import atomic, read

_session = None
_playing = False
_notice = ""


def png(width, height, pixels):
    """RGBA UBYTE framebuffer, bottom-up. Never create an image datablock."""
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    stride = width*4
    if len(pixels) != stride*height:
        raise ValueError("Wrong framebuffer size")
    scan = b"".join(b"\0" + pixels[i:i+stride] for i in range(len(pixels)-stride,-1,-stride))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB",width,height,8,6,0,0,0))
            + chunk(b"IDAT",zlib.compress(scan,1)) + chunk(b"IEND",b""))


def rotation(yaw, pitch):
    return Euler((math.radians(90+pitch),0,-math.radians(yaw))).to_quaternion()


def draw_eye(session, pose, target):
    native_actor.require_clear_view()
    ctx = bpy.context
    w,h = 448,336
    x,y,yaw = pose
    scale = session.city["scale"]
    z = native_map.ground(session.city,x,y) + native_map.EYE_HEIGHT
    eye = Matrix.Translation((x/scale,y/scale,z/scale)) @ rotation(yaw,-8).to_matrix().to_4x4()
    f = 1/math.tan(math.radians(50))
    near,far = .05/scale,1000/scale
    projection = Matrix(((f,0,0,0),(0,f*w/h,0,0),
                         (0,0,(far+near)/(near-far),2*far*near/(near-far)),(0,0,-1,0)))
    buffer = gpu.types.GPUOffScreen(w,h)
    try:
        buffer.draw_view3d(session.scene,ctx.view_layer,ctx.space_data,ctx.region,
                           eye.inverted(),projection,do_color_management=True,draw_background=True)
        with buffer.bind():
            data = gpu.state.active_framebuffer_get().read_color(0,0,w,h,4,0,'UBYTE')
            data.dimensions = w*h*4
            target.write_bytes(png(w,h,bytes(data)))
    finally:
        buffer.free()


def label(x,y,text,size=16,color=(1,1,1,1)):
    blf.size(0,size)
    blf.color(0,*color)
    blf.enable(0,blf.SHADOW)
    blf.shadow(0,5,0,0,0,1)
    blf.position(0,x,y,0)
    blf.draw(0,text)
    blf.disable(0,blf.SHADOW)


def move(pos, keys, yaw, dt):
    angle = math.radians(yaw)
    forward = int("W" in keys)-int("S" in keys)
    right = int("D" in keys)-int("A" in keys)
    speed = min(.1,dt)*4
    pos.x += speed*(math.sin(angle)*forward+math.cos(angle)*right)
    pos.y += speed*(math.cos(angle)*forward-math.sin(angle)*right)
    pos.z += speed*(int("E" in keys)-int("Q" in keys))


def strokes(groups):
    """POST_PIXEL primitives only. Restore GPU state even on unsupported backends."""
    from gpu_extras.batch import batch_for_shader
    shader = gpu.shader.from_builtin("UNIFORM_COLOR")
    width = gpu.state.line_width_get()
    try:
        gpu.state.line_width_set(2)
        for color, vertices in groups.items():
            if vertices:
                batch = batch_for_shader(shader, "LINES", {"pos": vertices})
                shader.bind()
                shader.uniform_float("color", color)
                batch.draw(shader)
    finally:
        gpu.state.line_width_set(width)


def debug_view(player, ctx, session):
    data = session.status
    info = native_debug.checked(data, session.revision, session.worker.pid)
    w, h = ctx.region.width, ctx.region.height
    left = max(12, w-345)
    if not info or info["stopped"]:
        label(left,h-78,"Warte auf Live …" if not info else "Live beendet")
        return
    green, amber = (.25,1,.45,1), (1,.68,.1,1)
    red, blue = (1,.28,.31,1), (.22,.82,1,1)
    lines = {c: [] for c in (green,amber,red,blue)}
    x,y,yaw = data["x"],data["y"],data["yaw"]
    base = native_map.ground(session.city,x,y)
    def screen(x,y,z):
        v = Vector((x,y,z))/player.scale
        return location_3d_to_region_2d(ctx.region,player.space.region_3d,v)

    def foot(p):
        try:
            return screen(*p,native_map.ground(session.city,*p)+.07)
        except ValueError:
            return None  # Never interpolate across an unmeasured hole.

    def segment(a,b,color):
        if a is not None and b is not None:
            lines[color].extend((tuple(a),tuple(b)))

    for key, color in (("done", green),("planned", amber)):
        pts = [foot(p) for p in info[key]]
        for a,b in zip(pts,pts[1:]):
            segment(a,b,color)
        if key == "planned" and pts and pts[-1] is not None:
            label(pts[-1].x,pts[-1].y,"◆ Schrittende",13,amber)
    if info.get("goal"):
        goal = foot(info["goal"])
        if goal is not None:
            label(goal.x,goal.y+16,"◎ Ziel",17,amber)
    angle = math.radians(yaw)
    eye = base + native_map.EYE_HEIGHT
    segment(screen(x,y,eye), screen(x+math.sin(angle),y+math.cos(angle),eye), blue)
    rays = []
    if player.geometry:
        now = time.monotonic()
        if now >= player.next_boxes:
            player.boxes = native_debug.nearby(session.city,x,y)
            player.next_boxes = now+.5
        for a,b,c,d in player.boxes:
            # A 2D footprint reference plane, not an obstacle height estimate.
            pts = [screen(i,j,base+.04) for i,j in ((a,b),(c,b),(c,d),(a,d),(a,b))]
            for start,end in zip(pts,pts[1:]):
                segment(start,end,red)
        if session.samples:
            request, hits = session.samples
            if (request == session.request and request["revision"] == session.revision and
                    all(abs(a-b) <= eps for a,b,eps in zip(request["pose"],(x,y,yaw),(.001,.001,.051)))):
                rays = hits[:15]
                for start,end in rays:
                    segment(screen(*start),screen(*end),blue)
    strokes(lines)
    hz = len(player.samples)*1000 / max(1,sum(player.samples))
    phase = "Pause" if player.paused else "Entscheidung" if info["busy"] else "Live"
    state = info.get("state", "")
    if state == "läuft" and player.paused:
        state = "pausiert"
    rows = [
        (f'{session.revision[:8]}   {session.args.model_label[:20]}   Health {info["health"]}', (1,1,1,1)),
        (f'{phase}   Timer {hz:.0f} Hz   POV {session.times.get("last_pov_ms",0):.0f} ms', (1,1,1,1)),
        (f'{x:.2f} / {y:.2f} m    Blick {yaw:.0f}°', blue),
        (f'#{info.get("number","–")}  {info.get("source","")}  {data.get("aktion","")[:18]}  {state}', (1,1,1,1)),
        ("Zurückgelegt",green),
        ("Geplant · Schrittende ◆ · Ziel ◎",amber),
    ]
    if session.props.items or session.props.status:
        carry = "unterwegs mit Objekt" if session.props.held else "frei"
        rows.append((f"{carry} · {session.props.status}", blue))
    if info.get("goal"):
        gx,gy = info["goal"]
        rows.append((f"Zielwunsch {gx:.1f} / {gy:.1f} m",amber))
    if info.get("limited"):
        rows.append(("Zu viele Segmente · Linie aus",amber))
    if info.get("arrived"):
        rows.append(("Im Zielradius",green))
    if info.get("issue") and info.get("state") == "läuft":
        rows.append(("Begrenzung · "+info["issue"], red))
    block = info["last_block"]
    if block and native_debug.point(block[2]):
        bx,by = block[2]
        rows.append((f"Letzter Halt #{block[0]}  {block[1]}  {bx:.1f}/{by:.1f}",red))
    if player.geometry:
        rows.append((f"{len(player.boxes)} Sperrflächen · XY auf Fußhöhe",red))
        rows.append((f"Blick + {len(rays)} Messtreffer · kein KI-Wissen",blue))
    for i,(line,color) in enumerate(rows):
        label(left,h-76-21*i,line,14,color)


class BM_OT_Play(bpy.types.Operator):
    bl_idname = "wm.bm_native_play"
    bl_label = "BlenderMind · Spielen"
    bl_options = {'BLOCKING'}

    @classmethod
    def poll(cls, context):
        return bool(_session and not _playing and context.mode == 'OBJECT'
                    and context.area and context.area.type == 'VIEW_3D'
                    and context.scene == _session.scene)

    def invoke(self, context, event):
        global _playing, _notice
        s = _session
        try:
            if context.screen.is_animation_playing or len(context.window_manager.windows) != 1:
                raise ValueError("Animation anhalten und weitere Blender-Fenster schließen.")
            if context.space_data.local_view or context.space_data.region_quadviews:
                raise ValueError("Lokale Ansicht und Vierfachansicht zuerst verlassen.")
            s.start()
        except Exception as exc:
            _notice = str(exc)
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}
        self.debug = self.geometry = False
        self.debug_error = ""
        self.next_boxes = 0.
        self.boxes = []
        self.keys = set()
        self.typing = self.look = self.paused = self.rendering = False
        self.text = self.error = _notice = ""
        self.pending = None
        self.leaving = False
        self.last = time.monotonic()
        self.last_observer = 0.
        self.samples = deque(maxlen=300)
        self.scale = s.city["scale"]
        z = native_map.ground(s.city,s.status['x'],s.status['y'])
        self.pos = Vector((s.status['x'],s.status['y']-3,z+2))
        self.yaw,self.pitch = 0.,-12.
        self.window = context.window
        self.full = False
        self.handle = self.timer = self.actor = None
        self.space = context.space_data
        self.clips = self.space.clip_start,self.space.clip_end
        self.previous = (self.space.shading.type,self.space.overlay.show_overlays,
                         self.space.show_gizmo,self.space.region_3d.view_matrix.copy(),
                         self.space.region_3d.view_distance,self.space.region_3d.view_perspective)
        try:
            self.actor = native_actor.Actor(s.scene)
            self.actor.show(s.status, z, self.scale)
            self.space.clip_start,self.space.clip_end = .05/self.scale,1000/self.scale
            self.space.overlay.show_overlays = False
            self.space.show_gizmo = False
            self.space.shading.type = 'RENDERED'
            if not context.screen.show_fullscreen:
                self.full = 'FINISHED' in bpy.ops.screen.screen_full_area(use_hide_panels=True)
            self.handle = bpy.types.SpaceView3D.draw_handler_add(self.draw_hud, (), 'WINDOW', 'POST_PIXEL')
            self.timer = context.window_manager.event_timer_add(1/30, window=self.window)
            context.window_manager.modal_handler_add(self)
            _playing = True
            return {'RUNNING_MODAL'}
        except Exception:
            s.command("edit")
            self.cleanup(context)
            raise

    def draw_hud(self):
        ctx = bpy.context
        if _session is None or self.rendering or ctx.space_data != self.space:
            return
        s = _session
        if self.pending and not self.leaving:
            pose,path = self.pending
            self.pending = None
            self.rendering = True
            try:
                start = time.monotonic()
                draw_eye(s,pose,path)
                s.times["last_pov_ms"] = round(1000*(time.monotonic()-start),2)
                s.ready(self.request)
            except Exception as exc:
                self.error = "POV: "+str(exc)
            finally:
                self.rendering = False
        data = s.status
        h = ctx.region.height
        mint = (.48,1,.78,1)
        mode = "Wechsel …" if self.leaving else "Pause" if self.paused else "Live"
        label(24,h-40,"BlenderMind    /    "+mode+"    ·    "+str(data.get("tick",0)),22,mint)
        label(24,h-62,s.args.app_version,14,mint)
        label(24,h-86,"   ".join(f"{k} {v:.0%}" for k,v in data.get("needs",{}).items()),14)
        if data.get("speech"):
            label(24,h-138,"Lila    "+data["speech"][:110],17,mint)
        label(24,h-112,"Gedanke    "+data.get("thought","")[:110])
        for i,(speaker,line) in enumerate(reversed(data.get("dialogue",[]))):
            label(24,94+22*i,speaker+"    "+line[:110],17,mint)
        label(24,62,("› "+self.text[-90:]+"▏") if self.typing else "Enter   Nachricht schreiben",17)
        label(24,26,"WASD  fliegen    Q/E  Höhe    Klick  Umsehen    Leertaste  Pause    B / Esc  Bauen    X  Beenden",14)
        if not self.leaving:
            edge = ctx.region.width
            label(edge-290,h-40,"F3  Diagnose  "+("an" if self.debug else "aus"),15,mint)
            if self.debug:
                label(edge-135,h-40,"F4  Geo "+("an" if self.geometry else "aus"),15,mint)
                try:
                    debug_view(self,ctx,s)
                except Exception as exc:
                    self.debug = self.geometry = False
                    self.debug_error = "Diagnose deaktiviert · "+type(exc).__name__
            if self.debug_error:
                label(edge-330,h-70,self.debug_error,14)
        if not self.actor.warning:
            return
        label(24,h-166,self.actor.warning,16,(1,.65,.25,1))
        z = native_map.ground(s.city,data["x"],data["y"])
        point = Vector((data["x"],data["y"],z+native_map.EYE_HEIGHT))/self.scale
        screen = location_3d_to_region_2d(ctx.region, self.space.region_3d, point)
        delta = point-self.pos/self.scale
        if screen and delta.length > .1 and not s.scene.ray_cast(
                ctx.evaluated_depsgraph_get(),self.pos/self.scale,delta.normalized(),distance=delta.length)[0]:
            label(screen.x-18,screen.y,"● Lila",18,mint)

    def cleanup(self, context):
        global _playing
        _playing = False
        native_items.restore()
        if self.actor:
            self.actor.close()
        if self.handle:
            bpy.types.SpaceView3D.draw_handler_remove(self.handle, 'WINDOW')
            self.handle = None
        if self.timer:
            context.window_manager.event_timer_remove(self.timer)
            self.timer = None
        if self.full and context.screen.show_fullscreen:
            bpy.ops.screen.screen_full_area(use_hide_panels=True)
        shading,overlay,gizmo,matrix,distance,perspective = self.previous
        self.space.clip_start,self.space.clip_end = self.clips
        self.space.shading.type = shading
        self.space.overlay.show_overlays = overlay
        self.space.show_gizmo = gizmo
        view = self.space.region_3d
        view.view_distance = distance
        view.view_matrix = matrix
        view.view_perspective = perspective

    def cancel(self,context):
        if _session and _session.worker.poll() is None:
            _session.command("edit")
        self.cleanup(context)

    def request_frame(self,session,pose,path):
        # Schedule rendering in a draw callback where a GPU context is current.
        # RNA writes belong in the timer, not in POST_PIXEL. Detach before
        # rendering and keep detached through the matching geometric samples.
        self.actor.hide()
        self.request = session.request
        self.pending = pose,path
        return False

    def modal(self, context, event):
        global _notice
        s = _session
        if event.type == 'TIMER':
            now = time.monotonic()
            self.samples.append((now-self.last)*1000)
            dt,self.last = now-self.last,now
            try:
                if self.error and not self.leaving:
                    self.leaving = True
                    s.command('edit')
                code = s.worker.poll() if self.leaving else s.poll(self.request_frame, self.actor.hide)
                if code is not None:
                    _notice = self.error or ("Live beendet" if code == 0 else "Live-Fehler · worker.log prüfen")
                    if self.debug and code == 0 and not self.error:
                        # During an edit transition poll() no longer ingests poses.
                        # Read only the terminated worker's final observer status.
                        try:
                            final = native_debug.checked(read(s.run/"live.json"), s.revision, s.worker.pid)
                            if final and final.get("state") == "abgebrochen":
                                _notice = "Live beendet · Schritt abgebrochen"
                        except (OSError, ValueError, TypeError, AttributeError):
                            pass
                    self.cleanup(context)
                    s.times["last300_timer_p95_ms"] = round(sorted(self.samples)[math.ceil(.95*len(self.samples))-1],2)
                    atomic(s.run/"viewport.json",s.times)
                    return {'FINISHED'}
                if self.pending is None and not self.leaving:
                    z = native_map.ground(s.city,s.status["x"],s.status["y"])
                    self.actor.show(s.status,z,self.scale)
                move(self.pos,self.keys,self.yaw,dt)
                view = self.space.region_3d
                view.view_perspective = 'PERSP'
                view.view_distance = .1
                view.view_rotation = rotation(self.yaw,self.pitch)
                view.view_location = self.pos/self.scale + view.view_rotation @ Vector((0,0,-.1))
                if now-self.last_observer > .15:
                    atomic(s.run/"observer.json",dict(x=self.pos.x,y=self.pos.y,yaw=self.yaw,t=time.time()))
                    self.last_observer = now
                for area in self.window.screen.areas:
                    if area.type == 'VIEW_3D':
                        area.tag_redraw()
            except Exception as exc:
                self.error = str(exc)
        elif event.type == 'WINDOW_DEACTIVATE':
            self.keys.clear()
            self.look = False
        elif not self.leaving:
            key = event.type
            if self.typing:
                if event.value == 'PRESS':
                    if key in ('RET','NUMPAD_ENTER','ESC') and not event.is_repeat:
                        if key != 'ESC':
                            s.chat(self.text)
                        self.text,self.typing = "",False
                    elif key == 'BACK_SPACE':
                        self.text = self.text[:-1]
                    elif event.unicode and event.unicode.isprintable():
                        self.text = (self.text+event.unicode)[:1000]
            elif key in ('W','A','S','D','Q','E'):
                (self.keys.add if event.value == 'PRESS' else self.keys.discard)(key)
            elif key == 'MOUSEMOVE' and self.look:
                self.yaw = (self.yaw + .22*(event.mouse_x-event.mouse_prev_x)) % 360
                self.pitch = max(-85,min(85,self.pitch+.22*(event.mouse_y-event.mouse_prev_y)))
            elif event.value == 'PRESS' and not event.is_repeat:
                if key in ('ESC','B','X'):
                    self.look = False
                    self.keys.clear()
                    self.leaving = True
                    s.command('stop' if key == 'X' else 'edit')
                elif key == 'SPACE':
                    self.paused = not self.paused
                    s.command('pause' if self.paused else 'resume')
                elif key in ('F3','F4','LEFTMOUSE'):
                    if key == 'LEFTMOUSE' and context and context.region:
                        dx = context.region.width-event.mouse_region_x
                        dy = context.region.height-event.mouse_region_y
                        if 17 <= dy <= 51:
                            if 140 <= dx <= 295:
                                key = 'F3'
                            elif self.debug and 10 <= dx < 140:
                                key = 'F4'
                    if key == 'F3':
                        self.debug = not self.debug
                        self.geometry = False
                        self.debug_error = ""
                    elif key == 'F4' and self.debug:
                        self.geometry = not self.geometry
                        self.next_boxes = 0.
                    elif key == 'LEFTMOUSE':
                        self.look = not self.look
                elif key in ('RET','NUMPAD_ENTER'):
                    self.keys.clear()
                    self.look = False
                    self.typing = True
        return {'RUNNING_MODAL'}


class BM_OT_Version(bpy.types.Operator):
    bl_idname = "wm.bm_native_version"
    bl_label = "Neue .blend-Kopie neben der Quelle speichern?"

    @classmethod
    def poll(cls, context):
        return bool(_session and not _playing and context.scene == _session.scene
                    and context.mode == 'OBJECT' and
                    (_session.worker is None or _session.worker.poll() is not None))

    def invoke(self, context, event):
        self.requested = True
        return context.window_manager.invoke_confirm(self,event)

    def execute(self, context):
        if not getattr(self, "requested", False):
            return {'CANCELLED'}
        self.requested = False
        try:
            path = native_map.save_version(_session.args.map, True)
        except (ValueError, RuntimeError, OSError) as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        self.report({'INFO'}, path.name)
        return {'FINISHED'}


class BM_OT_Movable(bpy.types.Operator):
    bl_idname = "object.bm_movable"
    bl_label = "Beweglichkeit umschalten"
    bl_options = {'REGISTER','UNDO'}

    @classmethod
    def poll(cls, context):
        return bool(BM_OT_Version.poll(context) and context.active_object and
                    context.active_object.select_get())

    def execute(self, context):
        try:
            native_items.toggle(context.active_object, context.scene)
        except ValueError as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        return {'FINISHED'}


class BM_PT_Items(bpy.types.Panel):
    bl_label = "BlenderMind · Objekteigenschaften"
    bl_idname = "BM_PT_items"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "BlenderMind"

    @classmethod
    def poll(cls, context):
        return BM_OT_Version.poll(context)

    def draw(self, context):
        ui = self.layout
        obj = context.active_object
        if not obj or not obj.select_get():
            ui.label(text="Gegenstand auswählen")
            return
        ui.label(text=obj.name)
        marked = native_items.KEY in obj
        ui.operator("object.bm_movable", text="Beweglich", depress=marked,
                    icon='CHECKBOX_HLT' if marked else 'CHECKBOX_DEHLT')
        ui.label(text="Freies Mesh auf ebenem Boden")
        ui.label(text="3–16 cm hoch, Diagonale ≤ 22 cm")
        if marked:
            try:
                native_items.tagged(context.scene)
            except ValueError:
                ui.label(text="Kopie neu markieren",icon='ERROR')


def header(self,context):
    if _session and not _playing and context.scene == _session.scene:
        self.layout.operator("wm.bm_native_play", icon='PLAY')
        self.layout.operator("wm.bm_native_version", text="Version speichern",icon='FILE_TICK')
        self.layout.label(text=_session.args.app_version)
        if _notice:
            self.layout.label(text=_notice[:70])


def install(session):
    global _session
    _session = session
    bpy.utils.register_class(BM_OT_Play)
    bpy.utils.register_class(BM_OT_Version)
    bpy.utils.register_class(BM_OT_Movable)
    bpy.utils.register_class(BM_PT_Items)
    bpy.types.VIEW3D_HT_header.prepend(header)

    def before_load(_):
        global _session
        if session.worker and session.worker.poll() is None:
            session.command("edit")
        native_items.restore()
        native_actor.before_load()
        _session = None
        bpy.types.VIEW3D_HT_header.remove(header)

    bpy.app.handlers.load_pre.append(before_load)

    def begin():
        global _notice
        window = bpy.context.window_manager.windows[0]
        area = next((a for a in window.screen.areas if a.type == 'VIEW_3D'),None)
        if area is None:
            return .25
        region = next(r for r in area.regions if r.type == 'WINDOW')
        with bpy.context.temp_override(window=window,area=area,region=region):
            try:
                bpy.ops.wm.bm_native_play('INVOKE_DEFAULT')
            except RuntimeError as exc:
                _notice = str(exc)
        return None
    bpy.app.timers.register(begin, first_interval=.5)
