"""Local read-only chat report. Pass --show-text only when reading privately."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from agent.chatreport import analyze


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("--tick", type=int)
    parser.add_argument("--find", help="Begriff im Zustand und in der Ausgabe verfolgen")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--show-text", action="store_true")
    args = parser.parse_args()
    if not any((args.run / f).is_file() for f in ("log.jsonl", "diagnostics.jsonl", "live_log.jsonl")):
        parser.error("Kein Live-Run unter diesem Pfad")
    r = analyze(args.run, show_text=args.show_text, tick=args.tick, find=args.find)
    if args.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
        return
    print("Run", args.run.name, "· Summary", r["phase"], "·", r["counts"].get("ticks", 0), "Ticks")
    print("Werkzeuge", dict(r["tools"]), "· Steuerung", dict(r["controls"]))
    print("Zuordnung und Budget", {k: r["counts"][k] for k in
          ("paired", "pairing_errors", "budget_errors", "orphan_calls", "expired", "superseded")})
    print("Chat", dict(r["status"]), "· Prüfhilfen", dict(r["review"]))
    print("Wortüberschneidung allein bewertet keine Antwort. Altlogs zeigen nur rekonstruierbare Züge.")
    for m in r["messages"]:
        print(f"  #{m.get('tick', m.get('received_tick'))} {m['id']}  {m['status']}  "
              f"{m.get('model', m['route'])}  {m.get('latency_ms', '?')} ms  "
              f"{','.join(m.get('review', []))}  Vorläufer #{m.get('repeat_tick', m.get('phrase_tick','–'))}")
        if args.show_text and "question" in m:
            print("    Frage", repr(m["question"]), "\n    Antwort", repr(m["answer"]))
        if m.get("other_matches"):
            print("    Weitere Worttreffer", m["other_matches"], "· Erinnerungen", m.get("memory_ids", []))
    print("Freie Äußerungen", r["counts"].get("free_speech", 0), "· Häufigste Einstiege", r["starts"][:3])
    print("Wiederholungen", r["repeats"][:3], "· Modelle", r["models"])
    print("Aufruffehler", r["counts"].get("attempt_errors", 0), "· Handoff-Fehler", r["counts"].get("handoff_fehler", 0))
    if args.find:
        print("Suchtreffer nach Feld", dict(r["watch_counts"]))
        for hit in r["watch"][:30]:
            print("  #", hit["tick"], ", ".join(hit["fields"]), "· Müdigkeit", hit["fatigue"])
    if r["malformed"]:
        print("Unlesbare Zeilen", dict(r["malformed"]))


if __name__ == "__main__":
    main()
