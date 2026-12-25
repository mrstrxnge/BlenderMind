# BlenderMind A–Z scope

One persistent resident explores a changing world. The human observes and converses with it. These are engineering goals. See the [handoff](HANDOFF.md) for shipped behavior and [open work](TODO.md) for pending checks.

| Area | Requirements |
| --- | --- |
| World and perception (F, J, K) | Preserve explicit object relationships. Use visible evidence, stable IDs and map revisions. A renamed object keeps its identity. A copy needs a new one. Absence does not prove destruction. |
| Time and needs (A, M, T) | Charge action time once. Pause grants no rest. Use existing needs and recovery thresholds. Interrupt rest on contact. Avoid invented offline events. |
| Memory (D, I, L, R, S) | Validate versioned events and unique IDs. Separate claims from evidence. Bound retrieval by relevance and age. Derive biography from the journal. |
| Learning (H, N, Q) | Apply a confirmed outcome once. Treat interruption neutrally. Adapt interests slowly without prescribing hobbies. |
| Decisions (B, C, E, O) | Check feasibility locally. Keep one active free goal. Prioritize user control. Use the model for interpretation and optional proposals. Avoid inference per waypoint. |
| Actions (P) | Use existing A*, short plans and bounded retries. Confirm arrival physically. |
| Body (G, U) | Keep previews and animation independent of collision results. Validate the rig in the original scene before integration. |
| Runtime (V, W, X, Z) | Serialize model calls, discard stale replies and keep Stop responsive. Preserve one writer, validated snapshots, migrations and diagnostic replay. Test the actual app. |
| Excluded (Y) | No additional AI residents, inter-agent conversations or simulated society. |

## Development order

Validate the existing app first. Address event integrity, restart and inference failures before expanding perception, memory or goal selection. Follow with recovery behavior and animation. Run short regressions throughout. The [endurance checks](TODO.md#deferred-long-tests) remain deferred.

Keep existing compatible data and working A–H components. Remote and fork utilities remain legacy features. New independent mind processes, alternate timelines, dreams, general-purpose planners and broad object manipulation are outside scope. Existing bounded interactions remain available.

## Scenario for acceptance

Move a previously observed landmark behind a wall during a map edit. The resident should notice its absence only after seeing the old location, learn the new position only on observation and update its memory without counting the same event twice. Repeat across restart and model change. Verify that Stop suppresses stale actions.

[Earlier detailed notes in German](https://github.com/mrstrxnge/BlenderMind/blob/70092261bed2ecaecd0ee745b6791adc25db3dfb/docs/VISION_I_Z.md)
