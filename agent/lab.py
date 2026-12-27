"""Headless single-resident regression runner and read-only event replay. Run python3 -m agent.lab --help."""
import argparse
from collections import Counter
import json
import math
from pathlib import Path
import statistics
import time
import tracemalloc
from . import act, autonomy, cognition, journal, perception, pino, motivation, worlddata as W


def run(path, ticks, count, dt, *, trace_memory=False):
    if count != 1:
        raise ValueError("BlenderMind supports one resident only")
    if ticks <= 0 or dt <= 0:
        raise ValueError("Use positive ticks and seconds")
    eyes = perception.Eyes(W.OBJECTS, W.all_colliders())
    grid = W.nav_grid()
    point = grid.nearest(*W.SPAWN[:2])
    if point is None:
        raise ValueError("Kein Startpunkt")
    db = journal.Journal(path, W.NAME)
    if db.state["events"]:
        db.db.close()
        raise ValueError("Für einen neuen Versuch eine neue Datenbank wählen")
    a, w, p, n, metrics = (act.CharState(*point, 0), W.World(), autonomy.Pilot(),
                            pino.Needs(), Counter())
    tracing = trace_memory or tracemalloc.is_tracing()
    trace_owner = trace_memory and not tracemalloc.is_tracing()
    if trace_owner:
        tracemalloc.start()
    heap_before = tracemalloc.get_traced_memory()[0] if tracing else 0
    try:
        step_ms = []
        metrics.update({"duplicate_tick_rejections": 0, "false_arrivals": 0, "target_snap_offsets": 0})
        started = time.monotonic()
        for tick in range(1,ticks+1):
            step_started = time.perf_counter()
            s = db.state
            goal = None
            if not p.goal and n.v["neugier"] >= .30:
                goal = p.candidate(grid,a,w,W.cell_of,tick)
            scores = cognition.forecast(s,n.v,goal)
            weights = dict(n.v, ruhe=scores["rest"])
            if goal:
                weights["neugier"] = scores["explore"]+.02*goal[2]
            if n.v["muedigkeit"] >= .85 or (s["sleep"] and n.v["muedigkeit"] > .45):
                p.cancel()
                move = autonomy.action()
            else:
                move = p.select(weights,lambda:goal,0)
            if move is None and n.v["muedigkeit"] < .75:
                p.excluded = {cell:end for cell,end in p.excluded.items() if end > tick}
                places = motivation.remembered_places(s,tick,(a.x,a.y,a.yaw))
                other = motivation.revisit(grid,(a.x,a.y),places,W.cell_of,p.excluded)
                if other and motivation.revisit_score(s,n.v,other[2]) >= max(.45,scores["rest"]-.1*min(p.repeats,3)):
                    p.goal,p.goal_kind = other[:2],"revisit"
                    move = autonomy.action(p.goal)
                    move["motiv"] = "vertrauten Ort erneut besuchen"
            if not move:
                move = (dict(aktion="drehen",richtung_grad=60,dauer_s=1.) if tick % 5 == 0
                        else dict(aktion="warten",dauer_s=3.))
            old = len(w.visited_cells)
            result = act.apply_action(a,w,move)
            auto = p.record("autopilot" if move.get("motiv") else "idle",
                            result,tick,W.cell_of,0)
            new = len(w.visited_cells)>old
            n.step(dt,akt=move["aktion"],new_cell=new)
            pose = [a.x,a.y,a.yaw]
            seen,missing = eyes.scan(pose,s["objects"]) if W.OBJECTS_READY else ({},[])
            accepted = db.append(dict(type="step",tick=tick,dt=dt,pose=pose,action=move["aktion"],
                           source="lab",status=auto.get("auto_result"),target=auto.get("auto_goal_xy"),
                           intent=auto.get("auto_intent"),needs=n.to_dict(),seen=seen,missing=missing,messages=[],new=new))
            metrics["duplicate_tick_rejections"] += int(not accepted)
            if auto.get("auto_result") == "arrived":
                target = auto.get("auto_goal_xy")
                snapped = grid.nearest(*target, 8.0) if target is not None else None
                tolerance = max(float(move.get("_tol") or .8), grid.step)
                if snapped is None or math.dist((a.x, a.y), snapped) > tolerance + 1e-8:
                    metrics["false_arrivals"] += 1
                if snapped is not None and math.dist(target, snapped) > 1e-8:
                    metrics["target_snap_offsets"] += 1
            metrics[auto.get("auto_result","idle")] += 1
            metrics.setdefault("revisited",0)
            if auto.get("auto_intent") == "revisit" and auto.get("auto_result") == "arrived":
                metrics["revisited"] += 1
            metrics["collisions"] += int(result.get("collided",False))
            step_ms.append((time.perf_counter() - step_started) * 1000)
        elapsed = time.monotonic()-started
        heap = {}
        if tracing:
            current_heap, peak_heap = tracemalloc.get_traced_memory()
            heap = dict(traced_heap_delta_bytes=current_heap - heap_before,
                        traced_heap_peak_bytes=peak_heap)
        before = time.perf_counter()
        snapshot_replay = db.replay(use_snapshots=True)
        snapshot_replay_ms = (time.perf_counter() - before) * 1000
        before = time.perf_counter()
        full_replay = db.replay(use_snapshots=False)
        full_replay_ms = (time.perf_counter() - before) * 1000
        completed = [tuple(target) for target in db.state["completed"]]
        ordered = sorted(step_ms)
        report = dict(metrics, cells=len(w.visited_cells), events=db.state["events"],
                      snapshots=db.db.execute("SELECT count(*) FROM snapshots WHERE stream=?",
                                              (db.key,)).fetchone()[0],
                      completed_unique_targets=len(set(completed)),
                      duplicate_completed_targets=len(completed)-len(set(completed)),
                      episodes=len(db.state["episodes"]),
                      state_json_bytes=len(json.dumps(db.state, ensure_ascii=False).encode()),
                      ms_per_step=round(elapsed*1000/ticks,3),
                      step_ms_median=round(statistics.median(step_ms),3),
                      step_ms_p95=round(ordered[math.ceil(.95*len(ordered))-1],3),
                      replay_snapshot_ms=round(snapshot_replay_ms,3),
                      replay_full_ms=round(full_replay_ms,3),
                      replay_equal=snapshot_replay == full_replay == db.state,
                      tracing=tracing, **heap)
    finally:
        db.db.close()
        if trace_owner:
            tracemalloc.stop()
    report["database_bytes"] = Path(path).stat().st_size if str(path) != ":memory:" else None
    return [report]  # Preserve the old JSON report shape.


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("database", type=Path)
    parser.add_argument("--ticks",type=int,default=1000)
    parser.add_argument("--agents",type=int,default=1,choices=[1])
    parser.add_argument("--seconds",type=float,default=3.)
    parser.add_argument("--trace-memory",action="store_true",help="Trace Python heap; run separately from timing measurements")
    parser.add_argument("--replay",help="Stream ID (local, or historical IDs)")
    parser.add_argument("--until",type=int,default=2**63-1)
    parser.add_argument("--world",default=W.NAME)
    parser.add_argument("--biography",action="store_true")
    parser.add_argument("--fork",type=Path,help="New SQLite file containing one stream up to --until")
    args = parser.parse_args()
    if args.replay is not None:
        db = journal.Journal.reader(args.database,args.world,args.replay)
        if args.fork:
            state = db.fork(args.fork,args.until)
            print(json.dumps(dict(events=state["events"],seconds=state["seconds"]),indent=2))
        elif args.biography:
            print("\n".join(db.biography(args.until)))
        else:
            print(json.dumps(db.replay(args.until),ensure_ascii=False,indent=2))
        db.db.close()
    elif args.database.exists() or min(args.agents,args.seconds,args.ticks) <= 0:
        parser.error("Use a new database and positive parameters")
    else:
        print(json.dumps(run(args.database,args.ticks,args.agents,args.seconds,trace_memory=args.trace_memory),indent=2))


if __name__ == "__main__":
    main()
