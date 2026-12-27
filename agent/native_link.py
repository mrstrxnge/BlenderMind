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
        token = uuid4().hex
        request = dict(revision=self.revision, token=token, pose=[state.x,state.y,state.yaw])
        atomic(self.run / 'request.json', request)
        deadline = time.monotonic() + 45
        while time.monotonic() < deadline:
            if self.command() in ('stop','edit','pause'):
                return False
            ready = read(self.run / 'ready.json')
            if ready.get('request') == request:
                self.visible = dict(enumerate(ready['hits']))
                os.replace(self.run / 'pov.png', path)
                return True
            time.sleep(.015)
        raise TimeoutError("Missing native POV")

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
