"""Read one Foundation or Live session. No model or Blender dependencies."""
import argparse
from collections import Counter
import json
from pathlib import Path


def summarize(path, emit=None):
    if path.is_dir():
        candidates = [p for p in (path/"events.jsonl", path/"log.jsonl") if p.is_file()]
        if len(candidates) != 1:
            raise ValueError("Select exactly one events.jsonl or log.jsonl")
        path = candidates[0]
    counts = Counter()
    groups = {key: Counter() for key in ("owner", "stage", "reason", "outcome")}
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                counts["malformed"] += 1
                continue
            if not isinstance(row, dict):
                counts["malformed"] += 1
                continue
            if row.get("kind") != "action_result" and "quelle" not in row:
                if row.get("kind") == "discarded":
                    counts["discarded"] += 1
                continue
            counts["steps"] += 1
            d = row.get("decision")
            fields = (*groups, "action")
            if not (isinstance(d, dict) and d.get("version") == 1
                    and all(isinstance(d.get(k), str) for k in fields)):
                counts["unclassified"] += 1
                continue
            for key, group in groups.items():
                group[d[key]] += 1
            if emit:
                emit(dict(tick=row.get("tick"), **{k:d[k] for k in fields},
                          target_by=d.get("target_by")))
    return dict(counts=dict(counts), **{k:dict(v) for k,v in groups.items()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("session", type=Path)
    parser.add_argument("--steps", action="store_true", help="Print one JSON record per traced step")
    args = parser.parse_args()
    try:
        summary = summarize(args.session, (lambda d: print(json.dumps(d))) if args.steps else None)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(summary, indent=2, sort_keys=True))
