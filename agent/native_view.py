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
from . import native_actor, native_map
from .native_link import atomic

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
        label(24,h-70,"   ".join(f"{k} {v:.0%}" for k,v in data.get("needs",{}).items()),14)
        if data.get("speech"):
            label(24,h-124,"Lila    "+data["speech"][:110],17,mint)
        label(24,h-98,"Gedanke    "+data.get("thought","")[:110])
        for i,(speaker,line) in enumerate(reversed(data.get("dialogue",[]))):
            label(24,94+22*i,speaker+"    "+line[:110],17,mint)
        label(24,62,("› "+self.text[-90:]+"▏") if self.typing else "Enter   Nachricht schreiben",17)
        label(24,26,"WASD  fliegen    Q/E  Höhe    Klick  Umsehen    Leertaste  Pause    B / Esc  Bauen    X  Beenden",14)
        if not self.actor.warning:
            return
        label(24,h-152,self.actor.warning,16,(1,.65,.25,1))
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
                code = s.worker.poll() if self.leaving else s.poll(self.request_frame)
                if code is not None:
                    _notice = self.error or ("Live beendet" if code == 0 else "Live-Fehler · worker.log prüfen")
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


def header(self,context):
    if _session and not _playing and context.scene == _session.scene:
        self.layout.operator("wm.bm_native_play", icon='PLAY')
        self.layout.operator("wm.bm_native_version", text="Version speichern",icon='FILE_TICK')
        if _notice:
            self.layout.label(text=_notice[:70])


def install(session):
    global _session
    _session = session
    bpy.utils.register_class(BM_OT_Play)
    bpy.utils.register_class(BM_OT_Version)
    bpy.types.VIEW3D_HT_header.prepend(header)

    def before_load(_):
        global _session
        if session.worker and session.worker.poll() is None:
            session.command("edit")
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
