"""Run with Blender --factory-startup -Y -P agent/native.py -- --help."""
import sys

# Blender embeds Python. A cache beside any imported module breaks the signed bundle.
sys.dont_write_bytecode = True

import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time
from uuid import uuid4
from urllib.parse import urlsplit

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agent import native_map as maps, native_items
from agent.native_link import atomic, read


def options(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument("--map", required=True, type=Path)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--app-version", default="Direktstart · App-Version unbekannt")
    parser.add_argument("--model-label", default="unknown")
    parser.add_argument("--test-ticks", type=int, default=0)
    parser.add_argument("--no-autopilot", action="store_true")
    parser.add_argument("--no-resident-tools", action="store_true")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--server")
    group.add_argument("--fake-brain", type=Path)
    args = parser.parse_args(argv)
    if not args.app_version.isprintable() or not 0 < len(args.app_version) <= 100:
        parser.error("Invalid app version label")
    if args.server:
        url = urlsplit(args.server)
        if (url.scheme != 'http' or url.hostname != '127.0.0.1' or not url.port
                or url.username or url.password or url.path or url.query or url.fragment):
            parser.error("Use http://127.0.0.1:PORT")
    if args.test_ticks < 0 or (bpy.app.background and not args.test_ticks):
        parser.error("Background tests require a positive --test-ticks")
    if args.fake_brain and not args.test_ticks:
        parser.error("Synthetic input requires --test-ticks")
    args.map = args.map.resolve(strict=True)
    args.root = args.root.resolve()
    return args


class Session:
    """One process lock and private storage per native source and profile root."""
    def __init__(self, args):
        self.args = args
        key = hashlib.sha256(os.fsencode(args.map)).hexdigest()
        self.home = args.root / ('test' if args.test_ticks else 'maps') / key
        self.home.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.lock = (self.home / 'session.lock').open('a')
        fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        self.mind = self.home / 'mind'
        self.mind.mkdir(exist_ok=True, mode=0o700)
        self.scene = maps.load(args.map)
        self.worker = None
        self.run = None
        self.status = {}
        self.revision = None
        self.times = {}

    def start(self):
        if self.worker is not None and self.worker.poll() is None:
            raise RuntimeError("Live is still running")
        start = time.monotonic()
        revision = uuid4().hex
        maps.resources(self.args.map)
        city = maps.project(self.scene, revision)
        pose = city["spawn"]
        checkpoint = self.mind / "world.json"
        saved = read(checkpoint)
        if checkpoint.exists() and not saved:
            raise ValueError("Leerer Spielstand. Sicherung prüfen.")
        if saved:
            if not isinstance(saved, dict) or saved.get("unit_scale", 1.) != city["scale"]:
                raise ValueError("Geänderter Maßstab. Als separate Karte öffnen.")
            pose = [saved.get(k) for k in ("x","y","yaw")]
        self.props = native_items.Items(self.scene,city,pose,saved.get("native_items"))
        if not maps.valid_pose(city, pose):
            raise ValueError("Standort blockiert oder kein Boden. Karte korrigieren.")
        height = maps.ground(city, *pose[:2])
        if saved and "floor_m" in saved:
            old = saved["floor_m"]
            if type(old) not in (int,float) or not abs(old-height) <= .15:
                raise ValueError("Boden unter der gespeicherten Position hat sich geändert.")
        self.city, self.revision = city, revision
        self.samples = None
        self.status = dict(zip(("x","y","yaw"),pose))
        self.run = self.home / revision
        self.run.mkdir(mode=0o700)
        self.times = {"projection_ms": round((time.monotonic()-start)*1000, 2)}
        atomic(self.run / "city.json", city)
        args = self.args
        cmd = [sys.executable, "-I", "-B", str(ROOT/"agent/live.py"),
               "--native-revision", revision, "--native-parent", str(os.getpid()),
               "--run-dir", str(self.run), "--mind-dir", str(self.mind),
               "--test-ticks", str(args.test_ticks), "--model-label", args.model_label]
        if args.fake_brain:
            cmd.extend(["--fake-brain", str(args.fake_brain.resolve())])
        else:
            cmd.extend(["--server", args.server])
        if args.no_autopilot:
            cmd.append("--no-autopilot")
        if args.no_resident_tools:
            cmd.append("--no-resident-tools")
        env = dict(os.environ, BM_WORLD_DIR=str(self.run), NO_PROXY="127.0.0.1", no_proxy="127.0.0.1")
        self.last_interaction = None
        self.control = ""
        try:
            self.props.activate(pose)
            with (self.run / "worker.log").open("xb") as log:
                self.worker = subprocess.Popen(cmd, cwd=self.run, stdout=log, stderr=log,
                                               env=env, pass_fds=(self.lock.fileno(),))
        except Exception:
            native_items.restore()
            raise
        print("NATIVE_RUN", self.run, flush=True)

    def command(self, text):
        if text not in ("stop","edit","pause","resume"):
            raise ValueError(text)
        self.control = text
        if text != "resume":
            self.props.sample = None
        tmp = self.run / 'control.tmp'
        tmp.write_text(text, encoding='utf8')
        os.replace(tmp, self.run / "CONTROL")

    def chat(self, text):
        if text.strip():
            with (self.mind/"chat_in.jsonl").open("a", encoding="utf8") as fh:
                fh.write(json.dumps(dict(text=text.strip()[:2000]))+"\n")

    def ready(self, request):
        rays = []
        hits = [] if self.args.no_resident_tools else maps.sight(
            self.scene, request["pose"], maps.ground(self.city, *request["pose"][:2]),
            self.city["scale"], rays=rays)
        self.samples = (request, rays)
        if self.control in ("", "resume"):
            self.props.capture(request)
        atomic(self.run / "ready.json", dict(request=request, hits=hits))

    def handle_interaction(self, detach):
        op = read(self.run / "interaction.json")
        if not op or op == self.last_interaction:
            return
        self.last_interaction = op
        result = "none"
        if (self.control in ("", "resume") and op.get("pid") == self.worker.pid
                and self.samples and op.get("frame") == self.samples[0]
                and op["frame"]["revision"] == self.revision and self.worker.poll() is None):
            if detach:
                detach()
            result = self.props.interact(op["frame"], op["until"])
        reply = dict(op=op, result=result)
        if result != "none":
            reply.update(state=self.city["item_state"], boxes=self.city["blockers"][self.city["item_base"]:])
        atomic(self.run / "interaction_result.json", reply)

    def poll(self, render, detach=None):
        if self.worker is None:
            return None
        data = read(self.run / "live.json")
        if data.get("revision") == self.revision:
            self.status = data
        code = self.worker.poll()
        if code is not None:
            native_items.restore()
            return code
        if self.props.held:
            self.props.follow([self.status[k] for k in ("x","y","yaw")])
        self.handle_interaction(detach)
        request = read(self.run / "request.json")
        if request and request != read(self.run / "ready.json").get("request"):
            if request.get("revision") != self.revision or not maps.valid_pose(self.city, request["pose"]):
                raise ValueError("Invalid POV request")
            start = time.monotonic()
            self.request = request
            if self.props.held:
                self.props.follow(request["pose"])
                bpy.context.view_layer.update()
            if render(self, request["pose"], self.run / "pov.png") is False:
                return None
            self.times["last_pov_ms"] = round((time.monotonic() - start)*1000, 2)
            self.ready(request)
        return None


def background_frame(session, pose, path):
    """Only used by background smoke tests. Restore every setting touched."""
    from math import radians
    from agent.native_actor import require_clear_view
    require_clear_view()
    scene = session.scene
    r = scene.render
    data = bpy.data.cameras.new("Temporary test eye")
    eye = bpy.data.objects.new("Temporary test eye", data)
    scene.collection.objects.link(eye)
    x,y,yaw = pose
    scale = session.city["scale"]
    eye.location = (x/scale,y/scale,(maps.ground(session.city,x,y)+maps.EYE_HEIGHT)/scale)
    data.clip_start, data.clip_end = .05/scale, 1000/scale
    eye.rotation_euler = (radians(82),0,-radians(yaw))
    data.angle = radians(100)
    settings = [(scene,'camera',eye), (r,'resolution_x',448), (r,'resolution_y',336),
                (r,'resolution_percentage',100), (r,'use_compositing',False), (r,'use_sequencer',False),
                (r,'use_border',False), (r,'use_multiview',False),
                (r.image_settings,'file_format','PNG'), (r,'filepath',str(path))]
    if scene.render.engine.startswith("BLENDER_EEVEE") and hasattr(getattr(scene, "eevee", None), "taa_render_samples"):
        settings.append((scene.eevee,'taa_render_samples',1))
    previous = []
    try:
        for owner,key,value in settings:
            previous.append((owner,key,getattr(owner,key)))
            setattr(owner,key,value)
        if 'FINISHED' not in bpy.ops.render.render(write_still=True):
            raise RuntimeError("POV cancelled")
    finally:
        for owner,key,value in reversed(previous):
            setattr(owner,key,value)
        bpy.data.objects.remove(eye, do_unlink=True)
        bpy.data.cameras.remove(data)


def main(argv):
    args = options(argv)
    session = Session(args)
    if not bpy.app.background:
        from agent import native_view
        native_view.install(session)
        return
    session.start()
    try:
        while (code := session.poll(background_frame)) is None:
            time.sleep(.02)
        if code:
            raise RuntimeError(f"Live failed ({code}), see worker.log")
        print("NATIVE_OK", session.times)
    finally:
        if session.worker.poll() is None:
            session.command("stop")


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--")+1:])
