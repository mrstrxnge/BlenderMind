"""BlenderMind Foundation: one controller, one local model, one UI session.

Launch inside Blender (headless). The transport and controller can also be
tested with a fake scene without importing bpy. No legacy mind files are touched.
"""
import argparse
import math
import os
from pathlib import Path
import queue
import sys
import threading
import time
import traceback

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agent.foundation_model import LocalModel, validate_proposal
from agent.foundation_protocol import Mailbox, read_json, atomic_json


from agent.resident import Resident
from agent.selfcontext import query as self_query
from agent.decisionaudit import trace
from agent.resident_scene import Interactions


class Controller:
    """All scene, action, IPC and state changes belong to this thread."""

    def __init__(self, mailbox, scene, model, *, cadence=.5, require_host=False):
        self.ipc, self.scene, self.model = mailbox, scene, model
        self.cadence = max(.25, cadence)
        self.tick = 0
        self.generation = 0
        self.auto = False
        self.pending = None
        self.job = None
        self.results = queue.Queue()
        self.frame = None
        self.frame_tick = None
        self.phase = "starting"
        self.model_status = "unchecked"
        self.last_result = None
        self.last_reply = ""
        self.last_error = ""
        self.last_write = 0
        self.next_due = 0
        self.stopping = False
        self.request_id = 0
        self.require_host = require_host
        self.source = None
        self.revision = 0
        self.resident = None
        self.view_mode, self.angle, self.distance = "POV",0.,6.
        self.view_frame = None
        self.view_no = 0
        self.static_tick = None
        self.map_revision = -1

    def publish(self):
        self.ipc.snapshot(
            map_revision=self.map_revision,view_mode=self.view_mode,view_frame=self.view_frame,
            resident=self.resident.snapshot() if self.resident else None,
            phase=self.phase, auto=self.auto, tick=self.tick,
            import_status=self.source.notice if self.source else "",
            world=self.scene.name, pose=list(self.scene.pose()),
            frame=self.frame, frame_tick=self.frame_tick, model=self.model_status,
            last_result=self.last_result, last_reply=self.last_reply,
            error=self.last_error, active_request=self.job["id"] if self.job else None,
            heartbeat=time.time())
        self.last_write = time.monotonic()

    def invalidate(self, reason):
        self.generation += 1
        if self.pending:
            self.ipc.event("command_cancelled", sequence=self.pending[0], reason=reason)
        self.pending = None

    def commands(self):
        if self.require_host:
            try:
                host = read_json(self.ipc.root / "host.json")
                age = time.time() - float(host["heartbeat"])
                alive = host["version"] == 1 and host["session"] == self.ipc.session and -5 <= age <= 20
            except (OSError, KeyError, TypeError, ValueError):
                alive = False
            if not alive:
                self.invalidate("host disconnected")
                self.stopping = True
                self.auto = False
                self.ipc.event("host_disconnected")
                return
        rows = self.ipc.poll()
        stop = next((row for row in rows if row["kind"] == "stop"), None)
        if stop:
            self.invalidate("stop")
            self.auto = False
            self.stopping = True
            for row in rows:
                accepted = row is stop
                self.ipc.ack(row["sequence"], accepted, "" if accepted else "superseded by stop")
            self.ipc.event("stop_requested", sequence=stop["sequence"])
            return
        for row in rows:
            kind, seq = row["kind"], row["sequence"]
            accepted, reason = True, ""
            if kind == "pause":
                self.auto = False
                self.invalidate("pause")
                self.phase = "paused"
            elif kind == "run":
                self.auto = True
                self.last_error = ""
            elif kind == "step":
                if self.auto or self.pending or (self.job and self.job["kind"] != "health"):
                    accepted, reason = False, "Pause automatic mode and wait for the active request"
                else:
                    self.pending = (seq, "")
                    self.last_error = ""
            elif kind == "camera":
                parts = row["text"].split(",")
                try:
                    if not self.resident or parts[0] not in ("POV","Übersicht","Verfolgen","Orbit"):
                        raise ValueError()
                    if len(parts)>1:
                        angle,distance = map(float,parts[1:])
                        if not -180<=angle<=180 or not 2<=distance<=20:
                            raise ValueError()
                        self.angle,self.distance = angle,distance
                    self.view_mode = parts[0]
                    self.view_frame = None
                except ValueError:
                    accepted, reason = False, "Ungültige Kamera"
            elif kind in ("pickup","drop"):
                if not self.resident or self.job or self.pending or self.auto:
                    accepted, reason = False, "Zuerst pausieren"
                elif self.scene.carry(kind=="drop"):
                    self.revision += 1
                    self.frame_tick = None
                    self.resident.held = self.scene.held
                    self.resident.note("Abgelegt" if kind=="drop" else "Aufgenommen · "+self.scene.held)
                    self.resident.cancel()
                else:
                    accepted,reason = False,"Kein geeignetes Objekt oder Platz in Reichweite"
            elif kind == "chat":
                # A new human message supersedes a prior in-flight model proposal.
                self.invalidate("new chat")
                self.pending = (seq, row["text"])
                if self.resident:
                    self.resident.say("Du",row["text"])
                self.last_error = ""
            self.ipc.ack(seq, accepted, reason)
            self.ipc.event("command", sequence=seq, command=kind, accepted=accepted,
                           text=row.get("text", ""), reason=reason)
        if rows:
            self.publish()

    def publish_map(self):
        from agent import worlddata as W
        self.map_revision += 1
        atomic_json(self.ipc.root / f"map_{self.map_revision}.json",
                    dict(bounds=W.BOUNDS,boxes=W.BLOCKERS))

    def render(self):
        self.phase = "rendering"
        self.publish()
        relative = f"frames/frame_{self.tick:06d}.png" if not self.revision else f"frames/r{self.revision}_frame_{self.tick:06d}.png"
        started = time.monotonic()
        self.scene.render(self.ipc.root / relative)
        if self.resident:
            self.resident.render_ms = (time.monotonic()-started)*1000
        self.frame, self.frame_tick = relative, self.tick
        self.view_frame = None
        self.ipc.event("frame", tick=self.tick, frame=relative, pose=list(self.scene.pose()))
        self.phase = "ready"
        self.publish()

    def launch(self, kind, sequence=None, chat=""):
        self.request_id += 1
        job = dict(id=self.request_id, generation=self.generation, kind=kind,
                   sequence=sequence, chat=chat, frame=self.frame, tick=self.tick)
        self.job = job
        frame = self.ipc.root / self.frame if self.frame else None
        last_result = self.last_result
        job["started"] = time.monotonic()
        if kind == "dialogue":
            r = self.resident
            r.calls += 1
            evidence = self_query(r.self_model, r.episodes, chat, r.seconds)
            past = r.recollections(chat)
            last_result = dict(goal=r.goal, values=r.snapshot()["values"],
                               events=[] if past or evidence else r.history[-4:],
                               dialogue=r.chat[-7:-1],visible=r.visible[:5],
                               expectation=r.expectation(), past_episodes=past)
            if evidence:
                last_result["self_evidence"] = evidence
        self.model_status = "checking" if kind == "health" else "thinking"
        self.phase = "checking_model" if kind == "health" else "thinking"
        self.ipc.event("request", request_id=job["id"], request_type=kind,
                       sequence=sequence, tick=self.tick, frame=self.frame)
        self.publish()

        def work():
            # Never access Blender, the controller or any files except this immutable frame.
            try:
                if kind == "dialogue":
                    result = self.model.converse(frame,last_result,chat)
                else:
                    result = self.model.health() if kind == "health" else self.model.decide(frame, last_result, chat)
                self.results.put((job, result, None))
            except Exception as e:
                self.results.put((job, None, f"{type(e).__name__}: {e}"[:300]))

        threading.Thread(target=work, daemon=True, name="foundation-model").start()

    def collect(self):
        try:
            job, result, error = self.results.get_nowait()
        except queue.Empty:
            return
        self.job = None
        self.model_status = "error" if error else "ready"
        if self.resident and job["kind"] == "dialogue" and not error:
            self.resident.tokens += getattr(self.model,"last_tokens",0)
        if job["generation"] != self.generation:
            self.ipc.event("discarded", request_id=job["id"], reason="generation changed")
            self.phase = "ready" if self.auto or self.pending else "paused"
            self.publish()
            return
        if not error and job["kind"] == "action":
            try:
                result = validate_proposal(result, chat=bool(job["chat"]))
            except (TypeError, ValueError) as e:
                error = str(e)
        if self.resident:
            self.resident.model_ms = (time.monotonic()-job["started"])*1000
        if error:
            if not self.resident:
                self.auto = False
            self.phase = "error"
            self.model_status = "error"
            self.last_error = error
            self.ipc.event("model_error", request_id=job["id"], error=error)
        elif job["kind"] == "dialogue":
            self.last_reply = result
            self.resident.say("Wesen",result)
            self.last_error = ""
            self.phase = "ready" if self.auto else "paused"
            self.ipc.event("reply",sequence=job["sequence"],text=result)
        elif job["kind"] == "health":
            self.phase = "ready"
            self.ipc.event("model_ready", request_id=job["id"])
        else:
            before = list(self.scene.pose())
            actual = self.scene.apply(result)
            self.tick += 1
            self.last_result = actual
            if result["reply"]:
                self.last_reply = result["reply"]
            self.last_error = ""
            self.ipc.event("action_result", request_id=job["id"], sequence=job["sequence"],
                           tick=self.tick, input_frame=job["frame"], before=before,
                           after=list(self.scene.pose()), proposal=result, result=actual,
                           decision=trace("model", "validated_proposal", result["action"], actual))
            self.next_due = time.monotonic() + max(self.cadence, result["duration_s"])
            self.phase = "ready" if self.auto else "paused"
        self.publish()

    def reload_saved(self):
        try:
            folder = self.source.poll()
        except (OSError, RuntimeError) as e:
            self.source.notice = str(e)
            self.ipc.event("import_failed", error=str(e))
            return
        if not folder:
            return
        pose = self.scene.pose()
        factory = lambda: BlenderScene(self.scene.resolution)
        self.invalidate("world changed")
        self.revision += 1
        previous = self.last_result
        try:
            self.scene = self.source.open(folder, factory, pose)
            self.last_result = None
            self.render()
        except Exception as e:
            self.scene = self.source.open(self.source.active, factory, pose)
            self.last_result = previous
            self.source.notice = "Alte Karte wiederhergestellt: " + str(e)
            self.ipc.event("reload_failed", error=str(e))
        else:
            if self.resident:
                self.resident.reset_world()
                self.publish_map()
            self.source.active = folder
            self.source.notice = f"Karte aktualisiert ({self.revision})"
            self.ipc.event("reload", before=list(pose), after=list(self.scene.pose()))
        self.publish()
        self.commands()

    def physical_step(self, seq=None):
        before = list(self.scene.pose())
        result, dt = self.resident.step(self.scene)
        self.tick += 1
        self.last_result = result
        self.ipc.event("action_result",tick=self.tick,sequence=seq,before=before,
                       after=list(self.scene.pose()),source="resident",dt=dt,
                       input_frame=self.frame,result=result,goal=self.resident.goal,
                       decision=self.resident.last_decision)
        if self.resident.resting and before == list(self.scene.pose()):
            # A static rest has no visual delta. Preserve the last true frame tick.
            self.static_tick = self.tick
        self.resident.save()
        self.next_due = time.monotonic()+dt
        self.phase = "ready" if self.auto else "paused"
        self.publish()

    def run(self):
        self.publish()
        health_started = False
        while not self.stopping:
            self.commands()
            if self.stopping:
                break
            if self.source:
                self.reload_saved()
                if self.stopping:
                    break
            self.collect()
            if self.frame_tick != self.tick and (self.frame_tick is None or self.static_tick != self.tick):
                self.render()
                # Model dispatch never happens until commands received during render are read.
                self.commands()
                if self.stopping:
                    break
            if self.view_mode != "POV" and not self.view_frame:
                self.view_no += 1
                path = f"frames/view_{self.view_no}.png"
                try:
                    self.scene.render_display(self.ipc.root / path,self.view_mode,self.angle,self.distance)
                    self.view_frame = path
                except Exception as e:
                    self.view_mode = "POV"
                    self.last_error = str(e)[:250]
                self.publish()
                continue
            if (self.resident and self.auto and self.job and self.job["kind"] == "dialogue"
                    and not self.pending and time.monotonic() >= self.next_due):
                self.physical_step()
            if self.job is None:
                if self.pending:
                    seq, chat = self.pending
                    self.pending = None
                    health_started = True
                    if self.resident and not chat:
                        self.physical_step(seq)
                    else:
                        self.launch("dialogue" if self.resident else "action", seq, chat)
                elif not health_started:
                    health_started = True
                    self.launch("health")
                elif self.auto and time.monotonic() >= self.next_due:
                    if self.resident:
                        self.physical_step()
                    else:
                        self.launch("action")
                elif self.phase == "ready" and not self.auto:
                    self.phase = "paused"
                    self.publish()
            if time.monotonic() - self.last_write >= 1:
                self.publish()
            time.sleep(.025)
        if self.job:
            self.ipc.event("discarded", request_id=self.job["id"], reason="stop")
        if self.resident:
            self.resident.save()
        self.phase = "stopped"
        self.auto = False
        self.job = None
        self.ipc.event("stopped", tick=self.tick)
        self.publish()


class BlenderScene(Interactions):
    """Minimal adapter to the real world, camera and collision controller."""

    def __init__(self, resolution):
        import bpy
        from agent import act, scene, worlddata, observe, geometry
        self.act, self.scene, self.observe = act, scene, observe
        self.world = worlddata.World()
        self.name = worlddata.NAME
        self.state = act.CharState(*worlddata.SPAWN)
        self.resolution = resolution
        world_path = Path(os.environ["BM_WORLD_DIR"]) / "world.blend"
        if Path(bpy.data.filepath).resolve() != world_path.resolve():
            raise ValueError("Opened Blender scene and selected physics map do not match")
        root = bpy.data.objects.get("char_root")
        camera = bpy.data.objects.get("char_camera")
        ancestor = camera.parent if camera is not None else None
        while ancestor is not None and ancestor != root:
            ancestor = ancestor.parent
        if root is None or camera is None or camera.type != "CAMERA" or ancestor != root:
            raise ValueError("world.blend requires char_camera attached to char_root")
        x, y, yaw = self.pose()
        if (not all(math.isfinite(v) for v in (x,y,yaw))
                or not worlddata.in_bounds(x,y,.35)
                or geometry.circle_blocked(x,y,worlddata.CHAR_RADIUS,worlddata.all_colliders())):
            raise ValueError("Map spawn is invalid or blocked")
        scene.set_observer()  # No second autonomous resident.
        scene.use_char_camera()
        self.setup_interactions()
        scene.setup_world_objects(self.state, self.world)

    def pose(self):
        return self.state.x, self.state.y, self.state.yaw

    def render(self, path):
        self.scene.setup_world_objects(self.state, self.world)
        self.observe.render_pov(str(path), resolution=self.resolution, samples=4)

    def apply(self, proposal):
        action = {"aktion": {"walk": "gehen", "turn": "drehen", "wait": "warten"}[proposal["action"]],
                  "richtung_grad": proposal["direction_deg"], "dauer_s": proposal["duration_s"]}
        # Legacy turning interprets zero degrees as a U-turn; Foundation defines it as no-op.
        if proposal["action"] == "turn" and proposal["direction_deg"] == 0:
            action["aktion"] = "warten"
        result = self.act.apply_action(self.state, self.world, action)
        self.scene.setup_world_objects(self.state, self.world)
        return result


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--session", required=True)
    p.add_argument("--run-dir", required=True)
    p.add_argument("--world-dir", required=True)
    p.add_argument("--source")
    p.add_argument("--resident",action="store_true")
    p.add_argument("--profile-dir")
    p.add_argument("--server", default="http://127.0.0.1:8080")
    p.add_argument("--require-host", action="store_true", help="Stop if the native UI heartbeat disappears")
    p.add_argument("--timeout", type=float, default=15)
    p.add_argument("--resolution", nargs=2, type=int, default=(448, 336))
    args = p.parse_args(argv)
    ipc = Mailbox(args.run_dir, args.session)
    os.environ["BM_WORLD_DIR"] = str(Path(args.world_dir).resolve())
    controller = source = None
    try:
        if not 0 < args.timeout <= 60 or any(not 64 <= n <= 1024 for n in args.resolution):
            raise ValueError("Invalid timeout or resolution")
        ipc.snapshot(phase="starting", auto=False, tick=0, world="", pose=[0, 0, 0],
                     frame=None, frame_tick=None, model="unchecked", last_result=None,
                     last_reply="", error="", active_request=None, heartbeat=time.time())
        model = LocalModel(args.server, timeout=args.timeout)
        factory = lambda: BlenderScene(tuple(args.resolution))
        if args.source:
            from agent.blend_source import Source
            source = Source(args.source, ipc)
            if not source.stamp():
                raise FileNotFoundError(args.source)
            source.begin(source.stamp())
            while True:
                if args.require_host and time.time() - read_json(ipc.root / "host.json")["heartbeat"] > 20:
                    raise RuntimeError("Host getrennt")
                stop = False
                for row in ipc.poll():
                    accepted = row["kind"] == "stop"
                    ipc.ack(row["sequence"], accepted, "" if accepted else "Import läuft")
                    stop |= accepted
                if stop:
                    ipc.snapshot(phase="stopped", auto=False, tick=0, world="", pose=[0,0,0],
                                 model="unchecked", last_reply="", error="", heartbeat=time.time())
                    return 0
                folder = source.poll()
                if folder:
                    break
                time.sleep(.1)
            scene = source.open(folder, factory)
            source.active = folder
            source.notice = "Live · Speichern in Blender lädt die Karte neu"
        else:
            scene = factory()
        controller = Controller(ipc, scene, model, require_host=args.require_host)
        if args.resident:
            import hashlib
            identity = str(Path(args.source or args.world_dir).resolve())
            key = hashlib.sha256(identity.encode()).hexdigest()[:32]
            profile = Path(args.profile_dir or ipc.root) / (key+".json")
            controller.resident = Resident(profile)
            controller.publish_map()
        controller.source = source
        controller.run()
    except Exception as e:
        ipc.event("fatal", error=f"{type(e).__name__}: {e}"[:500])
        if controller is not None:
            controller.phase = "failed"
            controller.auto = False
            controller.last_error = str(e)[:500]
            controller.job = None
            controller.publish()
        else:
            ipc.snapshot(phase="failed", auto=False, tick=0, world="", pose=[0, 0, 0],
                         frame=None, frame_tick=None, model="unknown", last_result=None,
                         last_reply="", error=str(e)[:500], active_request=None, heartbeat=time.time())
        traceback.print_exc()
        return 1
    finally:
        if controller and controller.resident:
            controller.resident.close()
        if source:
            source.close()
    return 0


if __name__ == "__main__":
    arguments = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    sys.exit(main(arguments))
