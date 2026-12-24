"""Kennzahlen eines Lebens-Laufs aus log.jsonl + live_log.jsonl.

Aufruf: python3 tools/life_stats.py <run-dir> [<run-dir> ...] [--window 20]
"""
import argparse
import json
import os
import statistics


def read_jsonl(path):
    if not os.path.exists(path):
        return []
    out = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    out.append(json.loads(line))
                except json.JSONDecodeError:
                    pass
    return out


def max_repeat(pairs):
    best = cur = 0
    prev = None
    for p in pairs:
        cur = cur + 1 if p == prev else 1
        prev = p
        best = max(best, cur)
    return best


def window_stats(rows, window):
    """Beste 20-Tick-Fenster (ohne Chat-Antwort-Ticks) für die Autonomie-Abnahme."""
    best = None
    for i in range(0, max(0, len(rows) - window + 1)):
        w = rows[i:i + window]
        pairs = [(r["action"].get("aktion"), r["action"].get("richtung_grad")) for r in w]
        boring = [r.get("boredom") for r in w if r.get("boredom") is not None]
        st = {
            "start_tick": w[0]["tick"],
            "end_tick": w[-1]["tick"],
            "max_repeat": max_repeat(pairs),
            "distinct_actions": len(set(pairs)),
            "distinct_kinds": len({a for a, _ in pairs}),
            "merks": sum(1 for r in w if (r["action"].get("merk") or "").strip()),
            "boredom_min": round(min(boring), 1) if boring else None,
            "boredom_max": round(max(boring), 1) if boring else None,
            "boredom_rose_and_fell": bool(boring) and max(boring) > boring[0] and min(boring) < max(boring),
            "collided_ticks": sum(1 for r in w if r["result"].get("collided")),
        }
        ok = (st["max_repeat"] < 3 and st["distinct_actions"] >= 5 and st["merks"] >= 1
              and st["boredom_rose_and_fell"])
        st["ok"] = ok
        if best is None or (ok and not best["ok"]) or (ok == best["ok"] and st["distinct_actions"] > best["distinct_actions"]):
            best = st
    return best


def stats(run_dir, window=20):
    rows = read_jsonl(os.path.join(run_dir, "log.jsonl"))
    evts = read_jsonl(os.path.join(run_dir, "live_log.jsonl"))
    meta = {}
    mp = os.path.join(run_dir, "meta.json")
    if os.path.exists(mp):
        try:
            meta = json.load(open(mp, encoding="utf-8"))
        except Exception:
            meta = {}
    lat = [r.get("latency_s") or 0 for r in rows if (r.get("latency_s") or 0) > 0]
    render = [e.get("render_ms") for e in evts if e.get("evt") == "tick" and e.get("render_ms")]
    cadence = [e.get("hz") for e in evts if e.get("evt") == "cadence"]
    out = {
        "run": os.path.basename(run_dir.rstrip("/")),
        "ticks": len(rows),
        "first_tick": rows[0]["tick"] if rows else None,
        "last_tick": rows[-1]["tick"] if rows else None,
        "moved_m": round(sum((r["result"].get("moved_m") or 0) for r in rows), 1),
        "collided_ticks": sum(1 for r in rows if r["result"].get("collided")),
        "latency_p50": round(statistics.median(lat), 2) if lat else None,
        "latency_max": round(max(lat), 2) if lat else None,
        "render_ms_p50": round(statistics.median(render), 1) if render else None,
        "render_ms_max": round(max(render), 1) if render else None,
        "loop_hz_p50": round(statistics.median(cadence), 1) if cadence else None,
        "meta_gestoppt": meta.get("gestoppt"),
        "meta_error": bool(meta.get("error")),
    }
    if rows:
        out["autonomy_window"] = window_stats(rows, window) if len(rows) >= window else None
        out["chats_answered"] = sum(1 for r in rows if r.get("chat_antwort"))
        out["boredom_first_last"] = [round(rows[0].get("boredom") or 0, 1), round(rows[-1].get("boredom") or 0, 1)]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", nargs="+")
    ap.add_argument("--window", type=int, default=20)
    a = ap.parse_args()
    for d in a.runs:
        print(json.dumps(stats(d, a.window), ensure_ascii=False))


if __name__ == "__main__":
    main()
