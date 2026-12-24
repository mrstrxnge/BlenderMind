"""Benchmark: Modelle x Aufgaben x Läufe. Startet llama-server je Modell selbst.

python3 tools/benchmark.py --models 8b,4b --tasks freilauf,ball_auf_tisch,beschreiben --runs 3 --out runs/bench
"""
import argparse
import csv
import json
import os
import shutil
import signal
import socket
import statistics
import subprocess
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BLENDER = os.environ.get("BM_BLENDER") or shutil.which("blender") or "/Applications/Blender.app/Contents/MacOS/Blender"
LLAMA = os.environ.get("BM_LLAMA_SERVER") or shutil.which("llama-server") or "/opt/homebrew/bin/llama-server"

MODELS = {
    "8b": {"label": "Qwen3-VL-8B", "model": "qwen3vl-8b-q4.gguf", "mmproj": "qwen3vl-8b-mmproj.gguf"},
    "4b": {"label": "Qwen3-VL-4B", "model": "qwen3vl-4b-q4.gguf", "mmproj": "qwen3vl-4b-mmproj.gguf"},
}


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


class Server:
    def __init__(self, spec, log_path):
        self.port = free_port()
        self.url = f"http://127.0.0.1:{self.port}"
        model = os.path.join(ROOT, "models", spec["model"])
        mmproj = os.path.join(ROOT, "models", spec["mmproj"])
        self._log = open(log_path, "w")
        self.proc = subprocess.Popen(
            [LLAMA, "-m", model, "--mmproj", mmproj, "--port", str(self.port), "-ngl", "99",
             "-c", "8192", "--no-warmup", "--host", "127.0.0.1"],
            stdout=self._log, stderr=subprocess.STDOUT)

    def wait(self, timeout=180):
        t0 = time.time()
        while time.time() - t0 < timeout:
            if self.proc.poll() is not None:
                raise RuntimeError("llama-server beendet (Log: " + self._log.name + ")")
            try:
                with urllib.request.urlopen(self.url + "/health", timeout=2) as r:
                    if r.status == 200:
                        return time.time() - t0
            except Exception:  # noqa: BLE001
                time.sleep(1)
        raise RuntimeError("llama-server nicht bereit")

    def stop(self):
        if self.proc.poll() is None:
            self.proc.send_signal(signal.SIGTERM)
            try:
                self.proc.wait(timeout=10)
            except Exception:  # noqa: BLE001
                self.proc.kill()
        self._log.close()


def run_episode(out_dir, model_id, spec, task_id, run_idx, server_url, timeout):
    run_dir = os.path.join(out_dir, "episodes", model_id, f"{task_id}_r{run_idx}")
    shutil.rmtree(run_dir, ignore_errors=True)
    cmd = [BLENDER, "-b", "--python-exit-code", "1", os.path.join(ROOT, "world/world.blend"),
           "-P", os.path.join(ROOT, "agent/loop.py"), "--",
           "--task-id", task_id, "--server", server_url, "--model-label", spec["label"],
           "--run-dir", run_dir, "--godview"]
    t0 = time.time()
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        rc = p.returncode
    except subprocess.TimeoutExpired:
        rc = -9
    dur = time.time() - t0
    meta_path = os.path.join(run_dir, "meta.json")
    meta = {}
    if os.path.exists(meta_path):
        with open(meta_path, encoding="utf-8") as f:
            meta = json.load(f)
    return {
        "model": model_id, "task": task_id, "run": run_idx, "rc": rc,
        "success": bool(meta.get("success")),
        "ticks": meta.get("ticks", 0),
        "duration_s": round(meta.get("duration_s", dur), 1),
        "latency_p50": meta.get("latency_p50"),
        "latency_p90": meta.get("latency_p90"),
        "moved_total": meta.get("moved_total", 0),
        "collided_ticks": meta.get("collided_ticks", 0),
        "coverage": meta.get("coverage", 0),
        "described": len(meta.get("described_objects", [])),
        "error": (meta.get("error") or "")[-200:] if meta.get("error") or rc != 0 else "",
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default="8b,4b")
    ap.add_argument("--tasks", default="freilauf,ball_auf_tisch,beschreiben")
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--out", default=os.path.join(ROOT, "runs", "bench"))
    ap.add_argument("--timeout", type=int, default=420)
    args = ap.parse_args()

    os.makedirs(os.path.join(args.out, "logs"), exist_ok=True)
    rows = []
    for mid in [m.strip() for m in args.models.split(",") if m.strip()]:
        spec = MODELS[mid]
        print(f"=== Modell {mid} ({spec['label']}) startet …", flush=True)
        srv = Server(spec, os.path.join(args.out, "logs", f"server_{mid}.log"))
        try:
            load = srv.wait()
            print(f"    bereit nach {load:.0f} s", flush=True)
            for task in [t.strip() for t in args.tasks.split(",") if t.strip()]:
                for r in range(1, args.runs + 1):
                    row = run_episode(args.out, mid, spec, task, r, srv.url, args.timeout)
                    rows.append(row)
                    print(f"    {task} r{r}: success={row['success']} ticks={row['ticks']} "
                          f"p50={row['latency_p50']}s moved={row['moved_total']} err={row['error'][:60]!r}", flush=True)
        finally:
            srv.stop()

    csv_path = os.path.join(args.out, "summary.csv")
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    lines = ["# Benchmark", "", "| Modell | Aufgabe | Erfolg | Ticks (Ø) | Latenz p50 (Ø) | Meter (Ø) | Abdeckung (Ø) |", "|---|---|---|---|---|---|---|"]
    for mid in sorted({r["model"] for r in rows}):
        for task in [t.strip() for t in args.tasks.split(",") if t.strip()]:
            sub = [r for r in rows if r["model"] == mid and r["task"] == task]
            if not sub:
                continue
            ok = sum(1 for r in sub if r["success"])
            ticks = statistics.mean([r["ticks"] or 0 for r in sub])
            lats = [r["latency_p50"] for r in sub if r["latency_p50"]]
            lat = statistics.mean(lats) if lats else 0
            moved = statistics.mean([r["moved_total"] or 0 for r in sub])
            cov = statistics.mean([r["coverage"] or 0 for r in sub])
            lines.append(f"| {mid} | {task} | {ok}/{len(sub)} | {ticks:.1f} | {lat:.2f} s | {moved:.1f} | {cov:.0%} |")
    md = "\n".join(lines) + "\n"
    with open(os.path.join(args.out, "summary.md"), "w", encoding="utf-8") as f:
        f.write(md)
    print("\n" + md)
    print("geschrieben:", csv_path)


if __name__ == "__main__":
    main()
