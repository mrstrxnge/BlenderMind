# Who chooses each action?

This audit covers movement and interaction in the Python controllers. It measures the execution path of each step. Several steps can serve one intention. Counts cannot establish an agent's degree of independence.

Run the read-only inspector from the repository root with Python 3.

```bash
python3 tools/decision_report.py /path/to/run
python3 tools/decision_report.py /path/to/run/events.jsonl --steps
python3 tools/decision_report.py /path/to/run/log.jsonl --steps
```

The optional trace prints one JSON object per classified step followed by the summary. It omits prompts, raw dialogue and coordinates. Older entries without decision metadata count as unclassified. Malformed lines count separately. A discarded Foundation request is not a physical step.

## Findings

| Path | Who chooses | What constrains the decision |
| --- | --- | --- |
| Foundation resident | Local rules in Resident.step | Rest overrides travel. Energy below 0.22 triggers rest and the recovery threshold is 0.76. Stress or low drive can also trigger it. Visible object scores compete with travel. |
| Foundation resident dialogue | Model generates text | The controller logs dialogue separately. Sending a chat can change contact and autonomy values, so it can indirectly influence later choices. |
| Foundation compatibility mode | Model proposes an action | Controller validates and applies it. A manual step initiates the request. |
| Live | Model, observer command, local investigation or autopilot | An exploration intent delegates coordinates to the local planner. Queued model actions execute without fresh inference. Fatigue can force rest. |
| Live fallback | Controller | Model errors and exploration without a target can cause waiting. A model wait with validation warnings is marked for review. |

## Reading the evidence

The existing Live tick log and Foundation action_result events now carry an additive decision object. Owner describes the source of the step, stage distinguishes selections, continuations, command steps, fallbacks and uncertain waits. A queued model plan retains the model label. Autopilot steps carry the local label even when following a model-selected goal. The optional target_by field identifies local coordinate resolution. Outcome describes what the controller reported, not a second physical verification.

A high local step count may reflect a long route. Inspect the sequence around interruptions, fallback waits and repeated selections before changing behavior. Compare runs with the same world, profile copy and model. Keep model errors separate from voluntary rest. Running the inspector makes no model requests and writes no profile data.

## Limits

The step report counts executed actions. In Foundation resident mode, the passive recorder also groups route steps under a profile-local `decision_id`. The selection may still be pending in an early step. Inspect the [saved profile](SELF_MODEL.md) for the final outcome, exclusions and counterexamples. Live does not share these profile IDs.

Manual inventory commands, hidden model reasoning and some rejected candidates are outside the step report. Dialogue never counts as movement. The dialogue summary uses selected evidence, not the raw diagnostic trace.
