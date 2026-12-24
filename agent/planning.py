"""Small bounded planner. Re-check each transition against live geometry."""
import math


def plan(pose, target, nav, cell_of, excluded):
    x,y,yaw = pose
    dx,dy = target[0]-x,target[1]-y
    distance = math.hypot(dx,dy)
    if distance <= 2:
        turn = (math.degrees(math.atan2(dx,dy))-yaw+180)%360-180
        return [("turn",turn),("inspect",target)] if abs(turn)>10 else [("inspect",target)]
    tx,ty = nav.nearest(target[0]-dx/distance, target[1]-dy/distance, 2) or (None,None)
    if tx is None or cell_of(tx,ty) in excluded or distance > 12:
        return []
    path = nav.path(x,y,tx,ty,max_nodes=2500)
    if not path or sum(math.dist(a,b) for a,b in zip(path,path[1:])) > 12:
        return []
    return [("approach",(tx,ty)),("face",target),("inspect",target)]


def next_action(question, pose, nav, cell_of, excluded):
    steps = plan(pose, question["xy"],nav,cell_of,excluded)
    kind,arg = steps[0] if steps else ("failed",None)
    action = dict(aktion="warten", dauer_s=.5, richtung_grad=0, denken="", sagen="",
                  plan=[],merk="",notiz="",motiv="Veränderung prüfen")
    if kind == "approach":
        action.update(aktion="geh_zu",_ziel=arg,_tol=.5,dauer_s=3.)
    elif kind == "turn":
        action.update(aktion="drehen",richtung_grad=arg)
    return action, dict(key=question["key"],kind=kind,steps=steps)
