"""Small props in one live scene. All Blender operations run on the UI thread."""
import hashlib
import json
import math
import re
import time
from uuid import uuid4

import bpy
from mathutils import Vector

from . import geometry, native_actor
from .native_map import EYE_HEIGHT

KEY = "blendermind_movable_v1"
LIMIT = 16
GRIP = .51
_active = None


def restore():
    global _active
    if _active:
        for prop in _active.items.values():
            prop.obj.location = prop.original
        bpy.context.view_layer.update()
        _active = None


def require_clean():
    if _active:
        raise RuntimeError("Erst in den Baumodus wechseln.")


class Prop:
    def __init__(self, obj, scale):
        if (obj.type != 'MESH' or obj.library or obj.override_library or obj.data.library
                or obj.parent or obj.children or obj.modifiers or obj.constraints or obj.rigid_body
                or obj.animation_data or obj.data.animation_data or obj.data.shape_keys
                or obj.instance_type != "NONE" or obj.hide_render or not obj.visible_camera
                or not obj.visible_get() or len(obj.users_scene) != 1
                or obj.is_instancer or obj.is_holdout or obj.is_shadow_catcher
                or len(obj.data.vertices) > 2048 or not obj.data.polygons or len(obj.data.loops) > 12288):
            raise ValueError("Nur sichtbare, freie lokale Meshes ohne Animation oder Modifier.")
        if any(obj.lock_location) or any(u.bl_rna.identifier not in ("Collection","Scene")
                                        for u in bpy.data.user_map(subset={obj})[obj]):
            raise ValueError("Position gesperrt oder von anderen Daten verwendet.")
        self.obj, self.scale = obj, scale
        self.original = obj.location.copy()
        corners = [obj.matrix_world @ Vector(v) * scale for v in obj.bound_box]
        low = Vector(tuple(map(min,zip(*corners))))
        high = Vector(tuple(map(max,zip(*corners))))
        size = high-low
        if not (.03 <= min(size) and size.z <= .16 and math.hypot(size.x,size.y) <= .22):
            raise ValueError("Mind. 3 cm pro Achse, höchstens 16 cm hoch und 22 cm Bodendiagonale.")
        self.geometry = hashlib.sha256(json.dumps([
            [tuple(obj.matrix_world @ v.co) for v in obj.data.vertices],
            [tuple(f.vertices) for f in obj.data.polygons]], allow_nan=False).encode()).hexdigest()
        self.center = (low+high)/2
        self.half = size/2
        self.floor = low.z
        self.xy = tuple(self.center[:2])

    def box(self):
        x,y = self.xy
        return [x-self.half.x, y-self.half.y, x+self.half.x, y+self.half.y]

    def move(self, xy, z):
        self.obj.location = self.original + (Vector((*xy,z))-self.center)/self.scale


def toggle(obj, scene):
    require_clean()
    if obj.library or obj.override_library:
        raise ValueError("Nur lokale Objekte.")
    if KEY in obj:
        del obj[KEY]
    else:
        units = scene.unit_settings
        bpy.context.view_layer.update()
        Prop(obj, units.scale_length if units.system != "NONE" else 1.)
        if sum(KEY in o for o in scene.objects) >= LIMIT:
            raise ValueError("Maximal 16 bewegliche Objekte.")
        obj[KEY] = uuid4().hex


def tagged(scene):
    result = {}
    for obj in scene.objects:
        if KEY not in obj:
            continue
        key = obj[KEY]
        if (not isinstance(key,str) or not re.fullmatch("[0-9a-f]{32}", key)
                or key in result or len(result) >= LIMIT):
            raise ValueError("Doppelte/ungültige Objekt-ID oder Limit. Markierung entfernen und neu setzen.")
        result[key] = obj
    return result


def ahead(pose, distance):
    x,y,yaw = pose
    a = math.radians(yaw)
    return x+distance*math.sin(a), y+distance*math.cos(a)


class Items:
    def __init__(self, scene, city, pose, saved):
        self.scene, self.city = scene, city
        self.held = self.sample = None
        self.status = ""
        self.scale = city["scale"]
        self.floor = city["ground_z"]
        self.items = {key:Prop(o,self.scale) for key,o in tagged(scene).items()}
        if not self.items:
            return
        if "terrain" in city:
            raise ValueError("Bewegliche Gegenstände erfordern in dieser Version ebenen Boden.")
        self.static = city["blockers"][:]
        # No names in the identity. Editing layout or authored transforms invalidates offsets.
        layout = [city["bounds"], self.scale, self.floor, self.static,
                  sorted((k,p.geometry,tuple(p.center),tuple(p.half)) for k,p in self.items.items())]
        self.signature = hashlib.sha256(json.dumps(layout).encode()).hexdigest()
        for p in self.items.values():
            if abs(p.floor-self.floor) > .002 or not self.clear(p,p.xy,p.xy):
                raise ValueError("Bewegliche Objekte frei auf den ebenen Boden stellen.")
        if saved is not None and (not isinstance(saved,dict) or not isinstance(saved.get("layout"),str)
                                  or not re.fullmatch("[0-9a-f]{64}",saved["layout"])):
            raise ValueError("Ungültiger Objektstand.")
        if saved and saved.get("layout") == self.signature:
            locations = saved.get("locations")
            self.held = saved.get("held")
            if (not isinstance(locations,dict) or locations.keys() != self.items.keys() or
                    self.held is not None and (not isinstance(self.held,str) or self.held not in self.items)):
                raise ValueError("Objektstand und Karte stimmen nicht überein.")
            for key,xy in locations.items():
                if not (isinstance(xy,list) and len(xy)==2 and
                        all(type(v) in (int,float) and abs(v)<100000 for v in xy)):
                    raise ValueError("Ungültige Objektposition.")
                self.items[key].xy = tuple(xy)
            for k,p in self.items.items():
                if k != self.held and not self.clear(p,p.xy,p.xy):
                    raise ValueError("Gespeicherte Ablage blockiert.")
        elif saved:
            self.status = "Geänderte Karte · Objektstand verworfen"
        if self.held and not self.free_grip(pose,self.items[self.held]):
            raise ValueError("Zu wenig Platz für den getragenen Gegenstand.")
        self.sync()

    def activate(self, pose):
        global _active
        if not self.items:
            return
        require_clean()
        _active = self
        for k,p in self.items.items():
            if k != self.held:
                p.move(p.xy,self.floor+p.half.z)
        self.follow(pose)
        bpy.context.view_layer.update()

    def follow(self, pose):
        if self.held:
            self.items[self.held].move(ahead(pose,GRIP),self.floor+.57)

    def sync(self):
        self.city["blockers"] = self.static + [p.box() for k,p in self.items.items() if k != self.held]
        self.city["item_base"] = len(self.static)
        self.city["item_state"] = dict(layout=self.signature,held=self.held,
                                        locations={k:p.xy for k,p in self.items.items()})

    def obstacles(self, prop):
        boxes = self.static + [p.box() for k,p in self.items.items() if k != self.held and p != prop]
        return [("box",a,c,b,d) for a,b,c,d in boxes]

    def inside(self, pt, radius):
        a,b,c,d = self.city["bounds"]
        x,y = pt
        return a+radius <= x <= b-radius and c+radius <= y <= d-radius

    def free_grip(self, pose, prop):
        return self.inside(pose[:2],.65) and not geometry.circle_blocked(*pose[:2],.65,self.obstacles(prop))

    def clear(self, prop, start, end):
        if not self.inside(end,.12) or geometry.swept_box_hit(*start,*end,.12,self.obstacles(prop)):
            return False
        # Check actual floor support below the prop. Never snap onto a ledge.
        deps = bpy.context.evaluated_depsgraph_get()
        for u,v in ((0,0),(-1,-1),(-1,1),(1,-1),(1,1)):
            pos = Vector((end[0]+u*prop.half.x,end[1]+v*prop.half.y,self.floor-.03))
            hit,location,normal,*_ = self.scene.ray_cast(deps,pos/self.scale,(0,0,1),distance=.04/self.scale)
            if not hit or abs(location.z*self.scale-self.floor)>.002 or normal.z < .999:
                return False
        return True

    def target(self, pose):
        native_actor.require_clear_view()
        # A single lower-centre ray, within the real camera frustum. Only the first hit counts.
        origin = Vector((*pose[:2],self.floor+EYE_HEIGHT))
        aim = Vector((*ahead(pose, GRIP if self.held else .90),
                      self.floor+(.57 if self.held else .07)))
        hit,loc,_,_,obj,_ = self.scene.ray_cast(bpy.context.evaluated_depsgraph_get(),
            origin/self.scale,(aim-origin).normalized(),distance=1.35/self.scale)
        if not hit:
            return None
        for k,p in self.items.items():
            if p.obj == obj and obj.visible_get() and not obj.hide_render and obj.visible_camera:
                if self.held:
                    return k if k == self.held else None
                if .75 <= math.dist(p.xy,pose[:2]) <= 1.12:
                    return k
        return None

    def capture(self, frame):
        self.sample = (dict(frame,pose=list(frame["pose"])), time.monotonic(),
                       self.target(frame["pose"]) if self.items else None)

    def interact(self, frame, until):
        sample, self.sample = self.sample, None
        now = time.monotonic()
        self.status = "keine Änderung"
        if (not sample or sample[0] != frame or not now < until <= now+4
                or not 0 <= now-sample[1] <= 55 or not sample[2]):
            return "none"
        pose = frame["pose"]
        key = self.target(pose)
        if key != sample[2]:
            return "none"
        prop = self.items[key]
        dropping = bool(self.held)
        start,end = ((ahead(pose,GRIP),ahead(pose,.90)) if dropping else (prop.xy,ahead(pose,GRIP)))
        if not self.free_grip(pose,prop) or not self.clear(prop,start,end) or time.monotonic() >= until:
            self.status = "blockiert oder abgelaufen"
            return "none"
        if dropping:
            prop.xy = end
            prop.move(end,self.floor+prop.half.z)
            self.held = None
        else:
            self.held = key
            self.follow(pose)
        bpy.context.view_layer.update()
        if not dropping and self.target(pose) != key:
            # A hollow or asymmetric mesh may cease to intersect the grip ray.
            self.held = None
            prop.move(prop.xy,self.floor+prop.half.z)
            bpy.context.view_layer.update()
            return "none"
        self.sync()
        self.status = "abgelegt" if dropping else "aufgenommen"
        return "down" if dropping else "up"
