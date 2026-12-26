# How BlenderMind works

One resident explores a changing world. The human can watch, chat and edit the scene. The model sees the resident's camera image. The controller also has geometry for collision checks and navigation. A remembered location can become outdated when the scene changes.

| | Live | Foundation resident |
| --- | --- | --- |
| Entry point | [Desktop engine](../app/BlenderMind/Sources/Engine.swift) | [Swift host](../app/Foundation/Sources/BlenderMindFoundation/FoundationController.swift) |
| Movement | Model proposals, queued steps, local pilot and observer commands | Local scoring, rest rules and A* |
| Dialogue | Part of the Live decision loop | Text only, with independent movement during automatic mode |
| Memory | Mind files, episode index and SQLite journal | Separate profile per absolute map path |
| Model choice | App selector for compatible local pairs | Launcher arguments or existing local server |

## Who makes a decision?

In [Live](../agent/live.py), a model can request exploration. Software resolves the coordinates. A queued step can execute without a new model call. Fatigue can trigger local rest, and a failed model call can produce a wait. These waits have different causes even when the movement looks identical.

In [Foundation](../agent/resident.py), the resident evaluates nearby visible objects, needs, familiar places and exploration candidates. Chat can affect simulated social needs. The controller processes physical steps and saves outcomes. A manual step initiates a decision without specifying its destination.

## How to interpret memory

Live records the source of a memory separately from its evidence status. A model's guess stays a hypothesis. The optional dedupe policy groups similar statements while retaining references. The [offline report](COGNITIVE_HOMEOSTASIS_PHASE2.md) describes the measured effect on stored entries. It does not establish an improvement in live dialogue.

Foundation keeps [personal episodes](FOUNDATION.md#autobiographical-memory) in the map profile. A visit can be frequent because it meets a need. The [self-model](SELF_MODEL.md) separately records choices between comparable alternatives. Selected German questions can retrieve a small summary of earlier and recent choices. Chat cannot add evidence or change the selection rules.

Use the [decision report](AUTONOMY_AUDIT.md) to trace physical steps. A single goal can span several steps. Use the [profile inspector](SELF_MODEL.md#inspect-a-profile) for grouped choices and counterexamples.

See the [A–Z scope](VISION_I_Z.md) for design requirements and the [handoff](HANDOFF.md) for implementation status.

[Earlier detailed notes in German](https://github.com/mrstrxnge/BlenderMind/blob/70092261bed2ecaecd0ee745b6791adc25db3dfb/docs/BESCHREIBUNG.md)
