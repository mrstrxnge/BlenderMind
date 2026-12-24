"""Tick-Schleife (läuft in Blender).

blender -b world/world.blend -P agent/loop.py -- --task-id ID [--task-text T] [--max-ticks N]
        [--run-dir D] [--server URL] [--model-label M] [--scripted FILE] [--godview]
"""
import argparse
import json
import math
import os
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from agent import act as A      # noqa: E402
from agent import brain as B    # noqa: E402
from agent import log as L      # noqa: E402
from agent import observe as O  # noqa: E402
from agent import scene as S    # noqa: E402
from agent import worlddata as W  # noqa: E402


def parse_args(argv):
    p = argparse.ArgumentParser(prog="loop.py")
    p.add_argument("--task-id", default="freilauf")
    p.add_argument("--task-text", default=None)
    p.add_argument("--max-ticks", type=int, default=None)
    p.add_argument("--run-dir", default=None)
    p.add_argument("--server", default=None)
    p.add_argument("--model-label", default="unknown")
    p.add_argument("--scripted", default=None)
    p.add_argument("--godview", action="store_true")
    return p.parse_args(argv)


def main(argv):
    args = parse_args(argv)
    tasks = W.load_tasks(os.path.join(ROOT, "tasks.json"))
    task = next((t for t in tasks if t["id"] == args.task_id), None)
    run_dir = args.run_dir or os.path.join(ROOT, "runs", time.strftime("%Y%m%d-%H%M%S") + "-" + args.task_id)
    logger = L.EpisodeLogger(run_dir)
    started = time.time()
    meta = {"task_id": args.task_id, "model": args.model_label, "scripted": bool(args.scripted),
            "success": False, "ticks": 0, "max_ticks": args.max_ticks, "error": None,
            "started_at": time.strftime("%Y-%m-%dT%H:%M:%S")}
    try:
        if task is None:
            raise ValueError(f"unbekannte Aufgabe: {args.task_id}")
        task_text = args.task_text or task["text"]
        max_ticks = args.max_ticks or task["max_ticks"]
        meta.update({"task_text": task_text, "max_ticks": max_ticks, "predicate": task["predicate"]})

        script = None
        if args.scripted:
            with open(args.scripted, encoding="utf-8") as f:
                script = json.load(f)
            if isinstance(script, dict) and "actions" in script:
                script = script["actions"]
        brain = None
        if script is None:
            if not args.server:
                raise ValueError("ohne --scripted wird --server (llama-server-URL) gebraucht")
            brain = B.Brain(args.server, args.model_label)

        state = A.CharState()
        world = W.World()
        last_result = {"message": "noch keine"}
        recent = []
        transcript = []
        notebook = ""
        stuck_streak = 0
        prev_xy = (state.x, state.y)
        latencies = []
        success = False
        tick = 0

        for tick in range(1, max_ticks + 1):
            world.ticks = tick
            S.setup_world_objects(state, world)
            S.use_char_camera()
            frame = logger.frame_path(tick)
            O.render_pov(frame)
            logger.copy_current(frame)
            if args.godview:
                O.render_view("god_camera", logger.god_frame_path(tick))

            state_text = O.build_state_text(state, world, task_text, tick, max_ticks, last_result,
                                            recent, notebook, stuck_streak >= 3)
            entry = {"tick": tick, "x": round(state.x, 3), "y": round(state.y, 3), "yaw": round(state.yaw, 1),
                     "state_text": state_text}

            if script is not None:
                raw_action = script[tick - 1] if tick - 1 < len(script) else {"aktion": "warten"}
                action, warnings = B.validate_action(raw_action)
                raw, lat, ptok, otok, tps = json.dumps(raw_action, ensure_ascii=False), 0.0, 0, 0, 0.0
            else:
                dec = brain.decide(frame, state_text, task_text)
                action, warnings, raw = dec["action"], dec["warnings"], dec["raw"]
                lat, ptok, otok, tps = dec["latency_s"], dec["prompt_tokens"], dec["out_tokens"], dec["tok_per_s"]
                latencies.append(lat)

            result = A.apply_action(state, world, action)
            if action.get("notiz", "").strip():
                notebook = action["notiz"].strip()
            recent = (recent + [f"{action['aktion']}: {result['message']}"])[-2:]
            last_result = result
            transcript.append(action.get("sagen", "") + " " + action.get("denken", ""))

            disp = math.hypot(state.x - prev_xy[0], state.y - prev_xy[1])
            stuck_streak = stuck_streak + 1 if disp < 0.05 else 0
            prev_xy = (state.x, state.y)

            entry.update({"raw": raw, "action": action, "warnings": warnings, "result": result,
                          "latency_s": lat, "prompt_tokens": ptok, "out_tokens": otok, "tok_per_s": tps})
            logger.log_tick(entry)

            if world.predicate(task["predicate"], transcript="\n".join(transcript)):
                success = True
                break

        lat_sorted = sorted(latencies)
        meta.update({
            "success": bool(success), "ticks": tick, "duration_s": round(time.time() - started, 2),
            "latency_p50": round(lat_sorted[len(lat_sorted) // 2], 2) if lat_sorted else None,
            "latency_p90": round(lat_sorted[min(len(lat_sorted) - 1, int(len(lat_sorted) * 0.9))], 2) if lat_sorted else None,
            "moved_total": round(world.moved_total, 2), "collided_ticks": world.collided_ticks,
            "coverage": round(world.coverage(), 3), "held": world.held, "door_open": world.door_open,
            "described_objects": W.World.describe_objects("\n".join(transcript)),
            "final": {"x": round(state.x, 3), "y": round(state.y, 3), "yaw": round(state.yaw, 1)},
        })
        logger.write_meta(meta)
        logger.make_video("frames", "episode.mp4")
        logger.make_video("frames_god", "god.mp4")
        print("EPISODE_OK", json.dumps({k: meta[k] for k in ("task_id", "success", "ticks", "duration_s")}))
        logger.close()
        return 0
    except Exception as e:  # noqa: BLE001
        err = traceback.format_exc()
        meta.update({"success": False, "error": err[-2000:], "duration_s": round(time.time() - started, 2)})
        try:
            logger.write_meta(meta)
        except Exception:  # noqa: BLE001
            pass
        print("EPISODE_ERROR", e)
        print(err)
        logger.close()
        return 1


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    sys.exit(main(argv))
