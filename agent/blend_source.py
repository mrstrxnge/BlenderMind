"""Build saved Blender revisions in isolation. Only the main thread swaps scenes."""
import importlib
import os
from pathlib import Path
import subprocess
import time
import uuid


class Source:
    def __init__(self, path, ipc):
        import bpy
        self.binary = bpy.app.binary_path
        self.path = Path(path).resolve()
        self.ipc = ipc
        self.builder = Path(__file__).resolve().parents[1] / "world/build_flatmap.py"
        self.process = None
        self.active = None
        self.last = None
        self.observed = None
        self.notice = ""

    def stamp(self):
        try:
            st = self.path.stat()
            return st.st_ino, st.st_size, st.st_mtime_ns
        except OSError:
            return None

    def begin(self, stamp):
        self.last = stamp
        self.target = self.ipc.root / "imports" / uuid.uuid4().hex
        self.target.mkdir(parents=True)
        env = dict(os.environ, BM_PACK_DIR=str(self.target), BM_FOUNDATION_IMPORT="1",
                   BM_MAP_NAME=self.path.stem)
        with (self.target / "build.log").open("w") as log:
            self.process = subprocess.Popen([self.binary, "-b", "-Y", "-t", "2", str(self.path),
                "--python-exit-code", "1", "-P", str(self.builder)], env=env,
                stdout=log, stderr=subprocess.STDOUT)
        self.notice = "Karte wird berechnet …"

    def close(self):
        if self.process and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()

    def poll(self):
        stamp = self.stamp()
        if stamp != self.observed:
            self.observed, self.changed = stamp, time.monotonic()
        if self.process:
            code = self.process.poll()
            if code is None:
                return
            self.process = None
            if stamp != self.last:
                return
            if code or not all((self.target / f).is_file() for f in ("world.blend","city.json")):
                raise RuntimeError(f"Import fehlgeschlagen. Siehe {self.target}/build.log")
            return self.target
        if stamp and stamp != self.last and time.monotonic() - self.changed >= .8:
            self.begin(stamp)

    def open(self, folder, factory, pose=None):
        import bpy
        os.environ["BM_WORLD_DIR"] = str(folder)
        if "FINISHED" not in bpy.ops.wm.open_mainfile(filepath=str(folder / "world.blend"),
                                                      load_ui=False, use_scripts=False):
            raise RuntimeError("Karte konnte nicht geöffnet werden")
        from agent import worlddata, geometry
        importlib.reload(worlddata)
        scene = factory()
        if pose:
            x,y,yaw = pose
            if (worlddata.in_bounds(x,y,.35) and not geometry.circle_blocked(
                    x,y,worlddata.CHAR_RADIUS,worlddata.all_colliders())):
                scene.state.x,scene.state.y,scene.state.yaw = x,y,yaw
            else:
                point = worlddata.nav_grid().nearest(x,y,8)
                if point:
                    scene.state.x,scene.state.y = point
                scene.state.yaw = yaw
        return scene
