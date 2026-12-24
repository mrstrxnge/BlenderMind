import json, sys, os

def show(d):
    mpath = os.path.join(d, "meta.json")
    if os.path.exists(mpath):
        m = json.load(open(mpath))
        print("META", {k: m.get(k) for k in ("success", "ticks", "latency_p50", "latency_p90", "moved_total",
                                            "collided_ticks", "coverage", "described_objects", "held")})
    else:
        print("META: läuft noch")
    for line in open(os.path.join(d, "log.jsonl")):
        r = json.loads(line)
        a = r["action"]
        print(f"T{r['tick']:02d} [{r.get('latency_s',0)}s] {a['aktion']} r={a['richtung_grad']} d={a['dauer_s']} z={a['ziel']} "
              f"| -> {r['result']['message']}")
        print(f"     denken: {a['denken'][:170]}")
        print(f"     sagen : {a['sagen'][:140]}  | notiz: {a['notiz'][:120]}")

for d in sys.argv[1:]:
    show(d)
    print("=" * 100)
