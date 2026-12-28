"""Observer-only Lila. Called on Blender's main thread, never by the Live worker."""
from math import radians

import bpy

_active = None


def before_load():
    if _active is not None:
        _active.close()


def require_editor():
    # Even when detached for a POV, the private data blocks still exist.
    if _active is not None:
        raise RuntimeError("Erst in den Baumodus wechseln.")


def require_clear_view():
    if _active is not None and _active.linked:
        raise RuntimeError("Figur noch im Sichtfeld der Kamera.")


class Actor:
    """One collection instance. Ownership uses references, never names or an orphan purge."""

    def __init__(self, scene):
        global _active
        require_editor()
        self.scene = scene
        self.linked = False
        self.instance = self.pose = self.builder = None
        self.warning = ""
        _active = self
        try:
            from .lila_model import Builder
            self.builder = Builder()
            collection, _, _ = self.builder.create()
            # Only the instance is ever linked to the active scene.
            obj = self.builder.new(bpy.data.objects, "BlenderMind Runtime", None)
            obj.instance_type = 'COLLECTION'
            obj.instance_collection = collection
            obj.hide_select = True
            self.instance = obj
        except Exception as exc:
            self.close()
            self.warning = "Figur fehlt · Positionsmarke (" + type(exc).__name__ + ")"
            print("NATIVE_ACTOR_FALLBACK", repr(exc), flush=True)

    def show(self, status, ground, scale=1.):
        if self.instance is None:
            return
        body = status.get('body', {})
        pose = (status['x'], status['y'], ground, body.get('lean', 0.),
                -body.get('sway', 0.), -radians(status['yaw']))
        if pose != self.pose:
            # Same live torso values as SceneKit, mapped from Y-up to Blender Z-up.
            self.instance.location = tuple(v/scale for v in pose[:3])
            self.instance.scale = (1/scale,)*3
            self.instance.rotation_euler = pose[3:]
            self.pose = pose
        if not self.linked:
            self.scene.collection.objects.link(self.instance)
            self.linked = True

    def hide(self):
        if self.linked:
            self.scene.collection.objects.unlink(self.instance)
            self.linked = False
            bpy.context.view_layer.update()

    def close(self):
        global _active
        if _active is not self:
            return
        self.hide()
        if self.builder and self.builder.owned:
            bpy.data.batch_remove(ids=self.builder.owned)
            self.builder.owned.clear()
        self.instance = None
        _active = None
