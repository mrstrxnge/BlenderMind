"""One resident. Simulation time advances only on committed physical actions."""
import math
from pathlib import Path
from .foundation_protocol import atomic_json, read_json
from . import autobiography, autonomy, experience, selfevidence, selfmodel
from .decisionaudit import trace

def unit(x):
    return min(1., max(0., x))

class Resident:
    def __init__(self, path=None, *, passive=True):
        self.passive = passive
        self.self_model = selfmodel.empty()
        self._audit = None
        self.path = Path(path) if path else None
        if self.path:
            import fcntl
            self.path.parent.mkdir(parents=True,exist_ok=True)
            self.lock = self.path.with_suffix(".lock").open("a")
            try:
                fcntl.flock(self.lock,fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                self.lock.close()
                raise RuntimeError("Dieses Bewohnerprofil ist bereits geöffnet")
        self.values = dict(energy=.85, curiosity=.68, drive=.65, contact=.22,
                           hunger=.25, thirst=.30, joy=.55, stress=.12, confidence=.5,
                           boredom=.1, frustration=0., safety=.1, autonomy=.6, competence=.4)
        self.traits = dict(openness=.72, persistence=.55, sociability=.45,
                           patience=.6, playfulness=.65, independence=.7, risk=.4)
        self.history, self.timeline, self.interests, self.places = [], [], {}, []
        self.place_stats = {}
        self.outcomes = {}
        self.episodes = []
        self.intention = None
        self.seconds = 0.
        self.successes = self.failures = 0
        self.chat = []
        self.calls = self.collisions = self.tokens = 0
        self.render_ms = self.model_ms = 0.
        self.last_share = -120.
        self.reset_world()
        if self.path and self.path.exists():
            data = read_json(self.path)
            if data.get("schema") != 1:
                raise ValueError("Unbekannte Profilversion")
            for key in self.saved():
                if key in ("place_stats", "outcomes", "intention", "episodes", "self_model"):
                    setattr(self, key, data.get(key, getattr(self, key)))
                elif key != "schema":
                    setattr(self, key, data[key])
            self.resources.update(o["need"] for o in self.outcomes.values())
            self.last_share = self.seconds
            # A physical route never resumes directly from a saved pose.
            selfmodel.interrupt(self.self_model, self.seconds)

    def reset_world(self):
        selfmodel.interrupt(self.self_model, self.seconds)
        self.resume_place = None
        self.intention = None
        self.seeking = False
        self.returning = None
        self.target = None
        self.focus = None
        self.cooldown = {}
        self.resting = False
        self.steps = 0
        self.resources = {o["need"] for o in self.outcomes.values()}
        self.blocked = {}
        self.visible = []
        self.held = ""
        self.goal = "Orientieren"
        self._continuing = False
        self.last_decision = None
        self._route_reason = "existing_target"

    def saved(self):
        return dict(schema=1, **{k:getattr(self,k) for k in (
            "values","traits","seconds","history","timeline","interests","places",
            "successes","failures","place_stats","outcomes","intention","episodes","self_model")})

    def close(self):
        if self.path:
            self.lock.close()

    def save(self):
        if self.path:
            atomic_json(self.path, self.saved())

    def note(self, text):
        self.history = (self.history + [dict(at=self.seconds, text=text)])[-100:]

    def say(self, who, text):
        self.chat = (self.chat + [dict(who=who,text=text)])[-40:]
        if who == "Du":
            self.values["contact"] = unit(self.values["contact"]-.35)
            self.last_share = self.seconds
            self.values["autonomy"] = unit(self.values["autonomy"]+.045)

    def snapshot(self):
        v = self.values.copy()
        for key in ("hunger","thirst"):
            if key not in self.resources:
                v.pop(key)
        v["satisfaction"] = unit((v["joy"]+v["energy"]+1-v["stress"])/3)
        return dict(values=v, traits=self.traits, goal=self.goal, history=self.history[-30:],
                    timeline=self.timeline, interests=self.interests, seconds=self.seconds,
                    chat=self.chat, calls=self.calls, tokens=self.tokens, collisions=self.collisions,
                    renderMs=self.render_ms, modelMs=self.model_ms, successes=self.successes,
                    failures=self.failures, held=self.held, visible=self.visible[:8],
                    target=list(self.target) if self.target else [])

    def advance(self, dt, result, new, rest=False):
        self.seconds += dt
        v = self.values
        moved = result.get("moved_m",0)
        failed = bool(result.get("blocked") or result.get("collided") or result.get("stuck"))
        self.collisions += int(bool(result.get("collided")))
        success = bool(result.get("arrived") or result.get("interaction")) and not failed
        self.successes += int(success)
        self.failures += int(failed)
        v["energy"] += .026*dt if rest else -.002*dt-.005*moved
        v["curiosity"] += .006*dt-.045*new
        v["drive"] += (.012 if rest else .003)*dt-.007*moved
        v["contact"] += .002*dt*self.traits["sociability"]
        for key, rate in (("hunger",.002),("thirst",.003)):
            if key in self.resources:
                v[key] += rate*(dt+.45*moved)
        v["stress"] += .14*failed - (.025 if rest else .004)*dt
        v["frustration"] += .22*failed-.012*dt
        v["boredom"] += .016*dt-.12*new-.12*success
        v["joy"] += .05*success+.025*new-.08*failed+(.5-v["joy"])*.01*dt
        v["confidence"] += .045*success-.07*failed
        v["competence"] += .005*dt-.05*success
        v["autonomy"] += .003*dt-.02*success
        v["safety"] = .7*v["stress"]+.3*(1-v["confidence"])
        for k in v:
            v[k] = unit(v[k])
        if success or failed:
            self.traits["persistence"] = unit(self.traits["persistence"] + .001*(success-failed))
        if not self.timeline or self.seconds-self.timeline[-1]["at"] >= 10:
            self.timeline = (self.timeline+[dict(at=self.seconds,energy=v["energy"],
                             joy=v["joy"],stress=v["stress"])])[-60:]

    def cancel(self, *, resting=False):
        if self._audit is None:
            selfmodel.interrupt(self.self_model, self.seconds)
        self.seeking = False
        if not resting:
            self.intention = None
            self.resume_place = None
        self.target = self.focus = self.returning = None
        self.steps = 0

    @staticmethod
    def place_key(xy):
        # Stable across reloads, independent of list order and grid resolution.
        return ",".join(float(v).hex() for v in xy)

    def record_visit(self, xy):
        """Keep the original anchor on return to avoid accumulating arrival error."""
        anchor = list(self.returning if self.returning is not None else xy)
        key = self.place_key(anchor)
        entry = self.place_stats.setdefault(key, dict(visits=0, value=.5))
        entry["visits"] += 1
        entry["last"] = self.seconds
        # A small, bounded preference update from the outcome of the trip.
        outcome = unit(.5 + .5 * (self.values["joy"] - self.values["stress"]))
        previous = entry["value"]
        entry["value"] += .1 * (outcome - previous)
        self._remember(self.seconds, "place/"+key, "", "visit", xy,
            visits=entry["visits"], preference=[round(previous,4), round(entry["value"],4)],
            joy=round(self.values["joy"],3), stress=round(self.values["stress"],3))
        self.places = ([p for p in self.places if p != anchor] + [anchor])[-20:]
        keep = {self.place_key(p) for p in self.places}
        self.place_stats = {k:v for k,v in self.place_stats.items() if k in keep}

    def choose_return(self, nav, xy, cell_of, resume=None):
        """Only consider known anchors still walkable on the current grid."""
        candidates = []
        for point in self.places:
            if resume is not None and tuple(point) != resume:
                continue
            distance = math.dist(xy, point)
            if (distance <= (0 if resume else 2) or distance >= 12
                    or cell_of(*point) in self.blocked):
                continue
            if not nav.ok(*nav.ij(*point)):
                continue
            stats = self.place_stats.get(self.place_key(point), {})
            age = self.seconds - stats.get("last", -60.)
            score = stats.get("value", .5) + .25 * unit(age / 60)
            candidates.append((score - .025 * distance, tuple(point)))
        best = None
        checked = []
        complete = True
        for upper, point in sorted(candidates, reverse=True):
            if best and upper <= best[0]:
                complete = False
                break
            route = nav.path(*xy, *point, max_nodes=2500)
            if not route:
                # The search budget may have run out. Do not infer exclusion.
                complete = False
                continue
            length = sum(map(math.dist, route, route[1:]))
            if length > 14:
                continue
            score = upper - .025 * max(0., length - math.dist(xy, point))
            if self._audit is not None:
                checked.append(dict(subject="place/"+self.place_key(point), distance=round(length,4),
                                    score=round(score,6), reachable=True, eligible=True,
                                    expected=self.place_stats.get(self.place_key(point),{}).get("value",.5)))
            if best is None or score > best[0]:
                best = (score, point)
        if best and self._audit is not None:
            for option in checked:
                option["chosen"] = option["subject"] == "place/"+self.place_key(best[1])
            self._audit.update(domain="place", complete=complete, options=checked)
        return best[1] if best else None

    def recollections(self, question):
        active = self.outcomes.get(self.intention, {}).get("key")
        return autobiography.recall(self.episodes, question, self.seconds, active)

    def expectation(self):
        return experience.recall(self.outcomes, self.intention)

    def recall_goal(self, scene, observations):
        """Revalidate a remembered purpose before selecting any new route."""
        from . import worlddata as W
        x, y, yaw = scene.pose()
        if self.target and not self.seeking:
            return
        choices = experience.candidates(self.outcomes, self.values, self.seconds,
                                        (x, y), self.intention)
        if self.seeking and (not choices or choices[0] != self.intention):
            self.cancel()
        self.intention = None
        for token in choices[:3]:
            item = self.outcomes[token]
            seen = next((o for o in observations if experience.identity(o) == item["key"]), None)
            if seen:
                if self.cooldown.get(seen["key"], 0) > self.seconds:
                    item["retry"] = self.cooldown[seen["key"]]
                    if self.seeking:
                        self.cancel()
                    continue
                self.cancel()
                self.focus = seen["key"]
                self.intention = token
                return
            px, py, angle = item["pose"]
            nav = W.nav_grid()
            near = math.dist((px, py), (x, y)) <= max(.45, nav.step)
            if not near and not self.seeking:
                if (self.blocked.get(W.cell_of(px, py), 0) > self.seconds
                        or not nav.ok(*nav.ij(px, py))
                        or not nav.path(x, y, px, py, max_nodes=2500)):
                    item["retry"] = self.seconds + 30
                    continue
            self.intention = token
            self.goal = "Erinnerung prüfen · " + item["name"]
            if not near:
                self.seeking = True
                self.target = (px, py)
                self._route_reason = "remembered_effect"
                return
            self.target = None
            self.seeking = False
            turn = (angle-yaw+180)%360-180
            if abs(turn) > 2:
                return self.commit(scene, dict(aktion="drehen", richtung_grad=turn, dauer_s=1.))
            # A missed sighting from the old viewpoint is weak evidence only.
            item["misses"] += 1
            item["checked"] = self.seconds
            item["retry"] = self.seconds + 90
            self._remember(self.seconds, "object/"+item["key"],
                                   item["name"], "not_seen", (x,y))
            self.note("Hier nicht wiedererkannt · " + item["name"])
            self.cancel()
            break

    def _remember(self, *args, **kwargs):
        autobiography.remember(self.episodes, *args, **kwargs)
        if self._audit is not None:
            self._new_events.append(self.episodes[-1])

    def step(self, scene):
        if not self.passive:
            return self._step(scene)
        start = self.seconds
        before = {k: round(v, 4) for k,v in self.values.items()}
        self._audit = {}
        self._new_events = []
        self._influence = None
        self._audit_target = None
        try:
            result = self._step(scene)
            decision = selfmodel.record(self.self_model, start, self.seconds, before,
                self.last_decision, self._audit, self._influence, self._audit_target,
                self._new_events, self.target is not None, self.values, result[0])
            self.last_decision["decision_id"] = decision["id"]
            self.last_decision["assessment"] = decision["assessment"]
            return result
        finally:
            self._audit = None

    def _step(self, scene):
        from . import worlddata as W
        self._continuing = self.target is not None
        v = self.values
        x,y,yaw = scene.pose()
        obs = scene.sense()
        self.resources.update(k for o in obs for k in o["needs"])
        self.visible = [o["name"] for o in obs]
        self.held = scene.held
        by_id = {o["key"]:o for o in obs}
        traits = self.traits
        self.resting = (v["energy"] < (.76 if self.resting else .22)
                        or v["stress"] > .84 or (v["drive"] < .12 and v["energy"] < .55))
        if self.resting:
            self._influence = "rest"
            if self.returning is not None:
                self.resume_place = self.returning
            self.cancel(resting=True)
            self.goal = "Ausruhen"
            return self.commit(scene,dict(aktion="warten",dauer_s=2.),rest=True)
        if self.focus and self.focus not in by_id:
            self.cancel()
        if not self.focus and self.resume_place is None and self.outcomes:
            action = self.recall_goal(scene, obs)
            if self.intention:
                self._influence = "remembered_need"
            if action is not None:
                self.last_decision = trace("local", "verify_view", "drehen", action[0])
                return action
        options = []
        for o in obs:
            if self.cooldown.get(o["key"],0)>self.seconds:
                continue
            # Value comes from measured relief, never from an unseen resource.
            need = max((v[m["need"]] * min(1., m["relief"]/.35)
                        for m in self.outcomes.values()
                        if m["key"] == experience.identity(o) and m["retry"] <= self.seconds),
                       default=0.)
            preference = self.interests.get(o.get("preference_key", o["name"]),{}).get("value",.5)
            score = max(need, .45*v["curiosity"]+.2*v["boredom"]+.25*preference+
                        .15*traits["openness"]+.1*v["competence"]+
                        .06*traits["playfulness"]*v["joy"])-.015*o["distance"]
            options.append((score,o["key"]))
        if options and not self.intention and (not self.target or max(options)[0]>.8):
            score,key = max(options)
            if score >= .35+.08*traits["independence"]*v["autonomy"] and self.focus != key:
                self.cancel()
                self._continuing = False
                self.focus = key
                if self._audit is not None:
                    self._audit.update(selfevidence.objects(options, by_id, key,
                        .35+.08*traits["independence"]*v["autonomy"], self.outcomes, self.seconds))
        if self.focus:
            obj = by_id[self.focus]
            self.goal = "Untersuchen · "+obj["name"]
            if obj["distance"] <= 1.65:
                before = v.copy()
                effect = scene.interact(obj, v)
                self.held = scene.held
                self.resources.update(effect.get("restore", {}))
                for k,amount in effect.get("restore",{}).items():
                    v[k] = unit(v[k]-amount)
                self.cooldown[self.focus] = self.seconds+35
                self.cancel()
                if effect.get("interaction"):
                    confirmed = not any(effect.get(k) for k in ("blocked", "collided", "stuck"))
                    if confirmed:
                        changes = experience.learn(self.outcomes, obj, (x,y,yaw), self.seconds,
                                                   before, v, effect.get("restore", {}))
                    name = obj["name"]
                    pref = obj.get("preference_key", name)
                    reward = unit(.5+.25*v["curiosity"]+.25*v["boredom"]-.3*v["stress"])
                    if pref is not None:
                        entry = self.interests.setdefault(pref, dict(count=0, value=.5))
                        entry["count"] += 1
                        previous = entry["value"]
                        entry["value"] += .12*(reward-previous)
                        if confirmed:
                            self._remember(self.seconds, "object/"+pref,
                                name, "interaction", (x,y), effects=changes,
                                action=effect.get("verb", "Interaktion"),
                                preference=[round(previous,4), round(entry["value"],4)],
                                curiosity=round(v["curiosity"],3), boredom=round(v["boredom"],3),
                                stress=round(v["stress"],3))
                        if len(self.interests)>64:
                            del self.interests[min(self.interests,key=lambda n:self.interests[n]["count"])]
                    self.goal = effect["message"]
                    self.note(self.goal)
                    traits["openness"] = unit(traits["openness"]+.002*(reward-.5))
                    if (v["contact"]>.65 and self.seconds-self.last_share>120
                            and effect.get("restore")):
                        self.say("Wesen", "Ich habe gerade "+name+" entdeckt.")
                        self.last_share = self.seconds
                self.advance(1.,effect,False)
                self.last_decision = trace("local", "in_reach", "interact", effect,
                                           target_by="local")
                return effect,1.
            self._route_reason = "investigate"
            self.target = obj["xy"]
        if not self.target:
            self._continuing = False
            nav = W.nav_grid()
            self.blocked = {k:t for k,t in self.blocked.items() if t>self.seconds}
            args = (nav,x,y,scene.world.visited_cells,W.cell_of,set(self.blocked))
            if self.resume_place is not None:
                self.returning = self.choose_return(nav, (x, y), W.cell_of, self.resume_place)
                if self.returning:
                    self._influence = "resumed"
                self.resume_place = None
            goal = None
            prefer_return = v["safety"] > .35 + .35*traits["risk"] or v["boredom"] > .75
            if prefer_return and not self.returning:
                self.returning = self.choose_return(nav, (x, y), W.cell_of)
            if not self.returning:
                goal = autonomy.pick_goal(*args) or autonomy.frontier(*args)
                if not goal and not prefer_return:
                    self.returning = self.choose_return(nav, (x, y), W.cell_of)
            if self.returning is not None:
                self.target = self.returning
                self.goal = "Vertrauten Ort besuchen"
                self._route_reason = "revisit"
            elif goal:
                self.target = goal[:2]
                self._route_reason = "explore"
                self.goal = "Umgebung erkunden"
            else:
                self.goal = "Umschauen"
                return self.commit(scene,dict(aktion="drehen",richtung_grad=65,dauer_s=1.))
        dt = round(.7+.6*v["drive"],2)
        return self.commit(scene,dict(aktion="geh_zu",_ziel=self.target,_tol=.45,dauer_s=dt))

    def commit(self, scene, action, rest=False):
        from . import worlddata as W
        n = len(scene.world.visited_cells)
        if self._audit is not None and action.get("_ziel") is not None:
            self._audit_target = list(action["_ziel"])
        result = scene.act.apply_action(scene.state,scene.world,action)
        dt = action["dauer_s"]
        if self.target and not self.focus and result.get("arrived"):
            # Navigation may snap blocked targets to another grid cell.
            if (any(result.get(k) for k in ("collided", "blocked", "stuck"))
                    or math.dist(scene.pose()[:2], self.target) > max(.45, W.nav_grid().step)):
                result = dict(result, arrived=False, blocked=True,
                              message="Ursprüngliches Ziel nicht erreicht.")
        self.advance(dt,result,len(scene.world.visited_cells)>n,rest)
        kind = action.get("aktion", "warten")
        moving = kind == "geh_zu"
        reason = self._route_reason if moving else ("rest" if rest else "no_target")
        self.last_decision = trace("local", reason, kind, result,
                                   stage="continue" if moving and self._continuing else "select",
                                   target_by="local" if moving else None)
        if self.target:
            self.steps += 1
            if result.get("arrived") and self.seeking:
                self.target = None
                self.seeking = False
                self.steps = 0
            elif result.get("arrived"):
                if not self.focus:
                    self.note(self.goal+" · angekommen")
                    self.record_visit(scene.pose()[:2])
                else:
                    self.cooldown[self.focus] = self.seconds+1
                self.cancel()
            elif (result.get("collided") or result.get("stuck") or result.get("blocked")
                  or self.steps>=round(7+5*self.traits["persistence"]+4*self.traits["patience"])):
                if self.intention in self.outcomes:
                    self.outcomes[self.intention]["retry"] = self.seconds + 30
                self.blocked[W.cell_of(*self.target)] = self.seconds+25
                if self.focus:
                    self.cooldown[self.focus] = self.seconds+15
                self.note("Weg versperrt · neues Ziel suchen")
                self.cancel()
        return result,dt
