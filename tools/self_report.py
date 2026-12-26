"""Read a saved Foundation profile without starting the resident or writing files."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from agent.selfmodel import empty, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", type=Path)
    args = parser.parse_args()
    data = json.loads(args.profile.read_text(encoding="utf-8"))
    if data.get("schema") != 1 or "values" not in data:
        parser.error("Expected a Foundation schema-1 profile")
    print(json.dumps(report(data.get("self_model", empty())), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
