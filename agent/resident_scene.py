"""Blender-only perception and explicitly enabled, session-local interactions."""
import math
from .object_identity import preference_keys


class Interactions:
    def setup_interactions(self):
        import bpy
        self.held = ""
        self.used = set()
        self.resources = set()
        self.preference_keys = preference_keys(bpy.context.scene.objects)
        self.targets = []
        for obj in bpy.context.scene.objects:
            if obj.type != "MESH" or obj.hide_render:
                continue
            if obj.get("bm_edible"):
                self.resources.add("hunger")
            if obj.get("bm_drinkable"):
                self.resources.add("thirst")
            if any(obj.get(k) for k in ("bm_edible","bm_drinkable","bm_pickable","bm_usable","bm_touchable")):
                self.targets.append(obj)

    def sense(self):
        import bpy
        from mathutils import Vector
        from bpy_extras.object_utils import world_to_camera_view
        self.scene.setup_world_objects(self.state,self.world)
        bpy.context.view_layer.update()
        sc = bpy.context.scene
        camera = sc.camera
        origin = camera.matrix_world.translation
        dg = bpy.context.evaluated_depsgraph_get()
        visible = {}
        def probe(point):
            delta = point-origin
            if not .01 < delta.length <= 12:
                return
            hit,loc,_,_,obj,_ = sc.ray_cast(dg,origin,delta.normalized(),distance=delta.length+.05)
            if not hit or obj.type != "MESH" or obj.hide_render or obj.name == self.held:
                return
            if obj.name in self.used or obj.name.lower().startswith(("ground","floor","terrain")):
                return
            key = obj.name
            needs = []
            if obj.get("bm_drinkable"):
                needs.append("thirst")
            if obj.get("bm_edible"):
                needs.append("hunger")
            distance = (loc-origin).length
            if distance < visible.get(key,{}).get("distance",100):
                visible[key] = dict(key=key,name=key,
                                    preference_key=self.preference_keys.get(key),
                                    xy=[loc.x,loc.y],distance=distance,needs=needs)
        for obj in self.targets:
            if obj.name == self.held or obj.hide_render:
                continue
            point = obj.matrix_world @ (sum((Vector(c) for c in obj.bound_box),Vector((0,0,0)))/8)
            if (point-origin).length <= 12:
                uv = world_to_camera_view(sc,camera,point)
                if uv.z>0 and 0<=uv.x<=1 and 0<=uv.y<=1:
                    probe(point)
        corners = camera.data.view_frame(scene=sc)
        for u in (.15,.5,.85):
            for v in (.35,.6,.85):
                ray = corners[0].lerp(corners[1],v).lerp(corners[3].lerp(corners[2],v),u)
                probe(origin + (camera.matrix_world.to_quaternion() @ ray).normalized()*11.99)
        return sorted(visible.values(),key=lambda o:(o["distance"],o["key"]))

    def interact(self, obj, values):
        import bpy
        item = bpy.data.objects[obj["key"]]
        name = item.name
        def amount(key):
            v = item.get(key,.35)
            return min(1.,max(0.,v)) if type(v) in (float,int) and math.isfinite(v) else 0.
        restore = {}
        verb = "Untersucht"
        if item.get("bm_drinkable") and values["thirst"]>.2:
            restore["thirst"] = amount("bm_hydration")
            verb = "Getrunken"
        elif item.get("bm_edible") and values["hunger"]>.2:
            restore["hunger"] = amount("bm_nutrition")
            verb = "Gegessen"
            item.hide_render = True
            self.used.add(name)
        elif item.get("bm_usable"):
            item["bm_active"] = not bool(item.get("bm_active"))
            verb = "Aktiviert" if item["bm_active"] else "Deaktiviert"
        elif item.get("bm_touchable"):
            item["bm_touches"] = int(item.get("bm_touches",0))+1
            verb = "Berührt"
        return dict(interaction=True,verb=verb,restore=restore,message=verb+" · "+name,moved_m=0.,collided=False)

    def carry(self, drop):
        import bpy
        from mathutils import Vector
        from . import worlddata as W, geometry
        if drop:
            if not self.held:
                return False
            item = bpy.data.objects[self.held]
            x,y,a = self.pose()
            x += .8*math.sin(math.radians(a))
            y += .8*math.cos(math.radians(a))
            if not W.in_bounds(x,y,.4) or geometry.circle_blocked(x,y,.35,W.all_colliders()):
                return False
            item.location = (x,y,W.height_at(x,y)+self.bottom)
            item.hide_render = False
            self.held = ""
            return True
        if self.held:
            return False
        for obs in self.sense():
            item = bpy.data.objects[obs["key"]]
            if (obs["distance"]<=1.65 and item.get("bm_pickable") and not item.parent
                    and not item.children and not item.library and max(item.dimensions)<=.6):
                self.bottom = item.location.z-min((item.matrix_world @ Vector(c)).z for c in item.bound_box)
                self.held = item.name
                item.hide_render = True
                return True
        return False

    def render_display(self, path, mode, angle, distance):
        import bpy
        from mathutils import Vector
        from . import worlddata as W
        sc = bpy.context.scene
        camera = sc.camera
        view = bpy.data.objects.new("Foundation display",bpy.data.cameras.new("Display"))
        sc.collection.objects.link(view)
        data = view.data
        marker = None
        try:
            x,y,yaw = self.pose()
            z = W.height_at(x,y)
            center = Vector((x,y,z+.85))
            if mode == "Übersicht":
                view.location = center + Vector((0,-.01,16))
                data.type = "ORTHO"
                data.ortho_scale = 21
            else:
                a = math.radians(yaw if mode == "Verfolgen" else angle)
                d = 4 if mode == "Verfolgen" else distance
                view.location = center + Vector((-math.sin(a)*d, math.cos(a)*-d, .55*d))
            view.rotation_euler = (center-view.location).to_track_quat("-Z","Y").to_euler()
            data.lens = 30
            sc.camera = view
            # A temporary directional marker exists only in observer renders.
            bpy.ops.mesh.primitive_cone_add(vertices=12, radius1=.28,radius2=.14,
                                            depth=1.5,location=(x,y,z+.75))
            marker = bpy.context.object
            self.observe.render_pov(str(path),resolution=self.resolution,samples=3)
        finally:
            sc.camera = camera
            if marker:
                mesh = marker.data
                bpy.data.objects.remove(marker,do_unlink=True)
                bpy.data.meshes.remove(mesh)
            bpy.data.objects.remove(view,do_unlink=True)
            bpy.data.cameras.remove(data)
