"""Live side of the private per-revision bridge. Never import bpy in this process."""
import json
import os
import time
from pathlib import Path
from uuid import uuid4


def atomic(path, obj):
    temp = path.with_suffix('.part')
    temp.write_text(json.dumps(obj, allow_nan=False), encoding='utf8')
    os.replace(temp, path)


def read(path):
    try:
        return json.loads(path.read_text(encoding='utf8'))
    except FileNotFoundError:
        return {}


class Link:
    def __init__(self, run, city, revision, parent):
        if city.get("native_version") != 1 or city.get("revision") != revision or parent != os.getppid():
            raise ValueError("Wrong native session")
        self.frame_token = None
        self.parent = parent
        self.run = Path(run)
        self.revision = revision

    def command(self):
        if self.parent != os.getppid():
            return "edit"
        try:
            return (self.run / 'CONTROL').read_text().strip()
        except FileNotFoundError:
            return ""

    def frame(self, state, path):
        self.frame_token = None
        token = uuid4().hex
        request = dict(revision=self.revision, token=token, pose=[state.x,state.y,state.yaw])
        atomic(self.run / 'request.json', request)
        deadline = time.monotonic() + 45
        while time.monotonic() < deadline:
            if self.command() in ('stop','edit','pause'):
                return False
            ready = read(self.run / 'ready.json')
            if ready.get('request') == request:
                self.frame_token = request
                self.visible = dict(enumerate(ready['hits']))
                os.replace(self.run / 'pov.png', path)
                return True
            time.sleep(.015)
        raise TimeoutError("Missing native POV")

    def interact(self, state, deadline):
        frame, self.frame_token = self.frame_token, None
        remaining = deadline-time.time()
        if (not frame or frame.get("revision") != self.revision or frame["pose"] != [state.x,state.y,state.yaw] or remaining <= 0
                or self.command() in ("pause","stop","edit")):
            return None
        op = dict(frame=frame,pid=os.getpid(),until=time.monotonic()+min(3.,remaining))
        atomic(self.run/"interaction.json",op)
        while time.monotonic() < op["until"]+.5:
            reply = read(self.run/"interaction_result.json")
            if reply.get("op") == op:
                result = reply["result"]
                if result in ("up","down"):
                    from . import worlddata as W
                    W.update_native_items(reply["state"], reply["boxes"], result)
                elif result != "none":
                    raise ValueError("Unknown interaction reply")
                return result
            if self.command() in ("stop","edit"):
                # A successful effect always has an acknowledgement. A stop
                # without one must not become an invented failed experience.
                if read(self.run/"interaction_result.json").get("op") == op:
                    continue
                return None
            time.sleep(.015)
        # Unknown outcome. Never continue playing with a potentially different collider set.
        raise TimeoutError("Missing interaction acknowledgement")

    def animate(self, playback, show, checkpoint):
        """Do not publish a target, visited cell or arrival before its actual completion."""
        paused_at = None
        last = 0.
        while True:
            now = time.time()
            cmd = self.command()
            if cmd in ('edit', 'stop'):
                if paused_at is not None:
                    playback.shift(now - paused_at)
                playback.freeze(now)
                return False
            if cmd == 'pause':
                if paused_at is None:
                    paused_at = now
                    checkpoint(now)
            elif paused_at is not None:
                playback.shift(now - paused_at)
                paused_at = None
            if paused_at is None and playback.done(now):
                return True
            if now-last >= .05:
                show(paused_at or now)
                last = now
            time.sleep(.015)
