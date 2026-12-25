"""Headless shared-map lab and read-only event replay. Run python3 -m agent.lab --help."""
import argparse
from collections import Counter
import json
import math
from pathlib import Path
import time
from . import act, autonomy, cognition, journal, perception, pino, motivation, worlddata as W


def run(path, ticks, count, dt):
    eyes = perception.Eyes(W.OBJECTS, W.all_colliders())
    grid = W.nav_grid()
    agents = []
    for i in range(count):
        db = journal.Journal(path, W.NAME, str(i))
        if db.state["events"]:
            db.db.close()
            raise ValueError("Für einen neuen Versuch eine neue Datenbank wählen")
        point = grid.nearest(W.SPAWN[0]+i*2,W.SPAWN[1])
        if point is None:
            raise ValueError("Kein Startpunkt")
        agents.append((db, act.CharState(*point, i*90), W.World(), autonomy.Pilot(),
                       pino.Needs(), Counter()))
    started = time.monotonic()
    for tick in range(1,ticks+1):
        previous = [(a.x,a.y,store.state.get("region")) for store,a,*_ in agents]
        for i,(db,a,w,p,n,metrics) in enumerate(agents):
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
            seen,missing = eyes.scan(pose,s["objects"])
            messages = []
            for j,(x,y,r) in enumerate(previous):
                if j != i and r and math.hypot(x-a.x,y-a.y) <= 5 and tick % 20 == 0:
                    messages.append([str(j), "Ich war in Region "+r])
            db.append(dict(type="step",tick=tick,dt=dt,pose=pose,action=move["aktion"],
                           source="lab",status=auto.get("auto_result"),target=auto.get("auto_goal_xy"),
                           intent=auto.get("auto_intent"),needs=n.to_dict(),seen=seen,missing=missing,messages=messages,new=new))
            metrics[auto.get("auto_result","idle")] += 1
            metrics.setdefault("revisited",0)
            if auto.get("auto_intent") == "revisit" and auto.get("auto_result") == "arrived":
                metrics["revisited"] += 1
            metrics["collisions"] += int(result.get("collided",False))
    elapsed = time.monotonic()-started
    report = []
    for db,a,w,p,n,metrics in agents:
        report.append(dict(metrics, cells=len(w.visited_cells), contacts=db.state["social"],
                           ms_per_step=round(elapsed*1000/(count*ticks),3)))
        db.db.close()
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("database", type=Path)
    parser.add_argument("--ticks",type=int,default=1000)
    parser.add_argument("--agents",type=int,default=2)
    parser.add_argument("--seconds",type=float,default=3.)
    parser.add_argument("--replay",help="Agent ID, e.g. local or 0")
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
        print(json.dumps(run(args.database,args.ticks,args.agents,args.seconds),indent=2))


if __name__ == "__main__":
    main()
