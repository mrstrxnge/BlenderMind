"""Reproducible local workloads for memory comparisons and run summaries."""
import json
from pathlib import Path
import statistics
import tempfile
import timeit
import tracemalloc

from agent import contextaudit, memorypolicy, runsummary


def measure(label, function, count):
    function()
    times = timeit.repeat(function, number=count, repeat=5)
    tracemalloc.start()
    function()
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    print(label, round(statistics.median(times)*1000/count, 3), "ms", peak, "bytes", flush=True)


def main():
    names = ("Brunnen", "Mühle", "Brücke", "Felsen", "Bach", "Zaun")
    rows = [dict(id=i, text=f"Am {names[i%6]} habe ich {i%13} Spuren neben Baum{i%17} gesehen.",
                 origin="hypothesis", epistemic_status="hypothesized") for i in range(120)]
    sections = {key:[r["text"] for r in rows[i:i+8]]
                for i,key in enumerate(("memory","handoff","remarkable","episodes","chat_history"))}
    measure("audit", lambda: contextaudit.build_audit(1,sections), 3)
    measure("ingest", lambda: memorypolicy.decide(dict(text="Am See schwimmen Enten."),rows), 5)
    measure("duplicates", lambda: runsummary.duplicate_analysis(rows), 1)
    with tempfile.TemporaryDirectory() as d:
        line = json.dumps(dict(quelle="modell", state_text="A"*4096, prompt_tokens=1024,
                               out_tokens=32, latency_s=.5, action=dict(sagen="Hallo"))) + "\n"
        (Path(d)/"log.jsonl").write_text(line*2000, encoding="utf-8")
        measure("summary", lambda: runsummary.build_run_summary(d), 2)


if __name__ == "__main__":
    main()
