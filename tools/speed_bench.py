"""Modell-Geschwindigkeits-Benchmark für BlenderMind (Entscheidungs-Latenz).

Misst mit ECHTEM Prompt, ECHTEM Schema und ECHTEM Zustandstext (aus einem Lauf),
wie schnell jeder Kandidat eine gültige Aktion liefert.

    python3 tools/speed_bench.py \
        --state-from runs/life_t1/log.jsonl --tick 3 \
        --cand "qwen35-2b|models/qwen35-2b-q4.gguf|models/qwen35-2b-mmproj.gguf|" \
        [--cand ...] [--runs 5] [--extra-args "-np 1"] [--out runs/speed_bench/result.json]

Jeder Kandidat bekommt einen eigenen frische gestarteten llama-server auf Port 8170+.
"""
import argparse
import json
import os
import signal
import statistics
import subprocess
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from agent import brain as B  # noqa: E402


def llama_server_bin():
    return os.environ.get("BM_LLAMA_SERVER") or "/opt/homebrew/bin/llama-server"


def wait_health(port, proc, timeout=90):
    t0 = time.time()
    while time.time() - t0 < timeout:
        if proc.poll() is not None:
            return False
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=1.5) as r:
                if r.status == 200 and b"ok" in r.read():
                    return True
        except Exception:  # noqa: BLE001
            pass
        time.sleep(0.4)
    return False


def start_server(model, mmproj, port, extra, log_path):
    args = [llama_server_bin(), "-m", os.path.join(ROOT, model), "--mmproj", os.path.join(ROOT, mmproj),
            "--port", str(port), "-ngl", "99", "-c", "4096", "--no-warmup", "--host", "127.0.0.1",
            "--reasoning", "off"] + extra
    with open(log_path, "w", encoding="utf-8") as log:
        p = subprocess.Popen(args, stdout=log, stderr=log, start_new_session=True)
    try:
        if not wait_health(port, p):
            raise RuntimeError(f"llama-server nicht bereit (log: {log_path})")
        return p
    except BaseException:
        stop_server(p)
        raise


def stop_server(p):
    if p.poll() is not None:
        return
    # start_new_session=True makes this child the process group leader.
    try:
        os.killpg(p.pid, signal.SIGTERM)
        p.wait(timeout=8)
    except subprocess.TimeoutExpired:
        if p.poll() is None:
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            p.wait(timeout=8)
    except ProcessLookupError:
        p.wait(timeout=8)


def bench_candidate(cand, png, state_text, port, runs, extra, out_dir):
    label, model, mmproj, cand_extra = (cand.split("|") + ["", "", "", ""])[:4]
    log_path = os.path.join(out_dir, f"{label}.server.log")
    extra_args = [a for a in (extra or "").split() if a] + [a for a in cand_extra.split() if a]
    t_start = time.time()
    proc = start_server(model, mmproj, port, extra_args, log_path)
    boot_s = time.time() - t_start
    try:
        br = B.Brain(f"http://127.0.0.1:{port}", label, timeout=180)
        # Aufwärmen (2 Entscheidungen, verworfen)
        for _ in range(2):
            try:
                br.decide(png, state_text)
            except B.BrainError:
                pass
        results, errors = [], 0
        samples = []
        for _ in range(runs):
            try:
                r = br.decide(png, state_text)
                results.append(r)
                if len(samples) < 2:
                    samples.append({"aktion": r["action"]["aktion"], "denken": r["action"]["denken"][:90],
                                    "raw_head": r["raw"][:120]})
            except B.BrainError as e:
                errors += 1
                samples.append({"error": str(e)[:120]})
        lat = [r["latency_s"] for r in results]
        outs = [r["out_tokens"] for r in results]
        tps = [r["tok_per_s"] for r in results if r["tok_per_s"]]
        pts = [r["prompt_tokens"] for r in results]
        row = {
            "label": label, "model": model, "mmproj": mmproj, "extra": extra_args,
            "boot_s": round(boot_s, 1), "n": len(results), "errors": errors,
            "latency_p50": round(statistics.median(lat), 2) if lat else None,
            "latency_max": round(max(lat), 2) if lat else None,
            "out_tokens_mean": round(statistics.mean(outs), 1) if outs else None,
            "prompt_tokens_mean": round(statistics.mean(pts), 0) if pts else None,
            "tok_per_s_mean": round(statistics.mean(tps), 1) if tps else None,
            "samples": samples,
        }
        return row
    finally:
        stop_server(proc)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cand", action="append", required=True, help="label|model|mmproj[|extra args]")
    ap.add_argument("--runs", type=int, default=5)
    ap.add_argument("--state-from", default=os.path.join(ROOT, "runs", "speed_bench", "state_text.txt"))
    ap.add_argument("--tick", type=int, default=3)
    ap.add_argument("--image", default=None)
    ap.add_argument("--extra-args", default="")
    ap.add_argument("--port", type=int, default=8170)
    ap.add_argument("--out", default=os.path.join(ROOT, "runs", "speed_bench", "result.json"))
    a = ap.parse_args()

    out_dir = os.path.join(ROOT, "runs", "speed_bench")
    os.makedirs(out_dir, exist_ok=True)

    state_text = None
    image = a.image
    if os.path.exists(a.state_from):
        if a.state_from.endswith(".jsonl"):
            rows = [json.loads(l) for l in open(a.state_from, encoding="utf-8") if l.strip()]
            row = next((r for r in rows if r.get("tick") == a.tick), rows[min(a.tick - 1, len(rows) - 1)])
            state_text = row["state_text"]
            if image is None:
                run_dir = os.path.dirname(a.state_from)
                image = os.path.join(run_dir, "frames", f"tick_{a.tick:04d}.png")
        else:
            state_text = open(a.state_from, encoding="utf-8").read()
            if image is None:
                cands = sorted(d for d in os.listdir(os.path.join(ROOT, "runs")) if d.startswith("life_"))
                for d in cands:
                    p = os.path.join(ROOT, "runs", d, "frames", f"tick_{a.tick:04d}.png")
                    if os.path.exists(p):
                        image = p
                        break
    if not state_text or not image or not os.path.exists(image):
        print("FEHLER: Zustandstext/Bild nicht gefunden:", a.state_from, image)
        return 2
    print(f"Bench: Zustandstext {len(state_text)} Zeichen, Bild {image}, runs={a.runs}")

    rows = []
    for i, cand in enumerate(a.cand):
        try:
            row = bench_candidate(cand, image, state_text, a.port + i, a.runs, a.extra_args, out_dir)
        except Exception as e:  # noqa: BLE001
            row = {"label": cand.split("|")[0], "error": str(e)[:300]}
        rows.append(row)
        print(json.dumps({k: v for k, v in row.items() if k != "samples"}, ensure_ascii=False))
        for s in row.get("samples", []):
            print("    sample:", json.dumps(s, ensure_ascii=False)[:220])
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=1)
    print("GESCHRIEBEN", a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
