# Live desktop app

Live combines the SwiftUI and SceneKit observer with [the Python loop](../agent/live.py), Blender and a local llama-server. You can walk alongside the resident and switch models during a session.

## Build on macOS

Use full Xcode, XcodeGen, Blender in /Applications and the Homebrew libraries referenced in [build_app.sh](../packaging/build_app.sh). Check the paths and library versions before packaging. The build copies local model weights into the app. A checkout alone does not include them.

For the default build, put `qwen35-4b-q4.gguf` and `qwen35-4b-mmproj.gguf` in the repository's `models/` directory.

```bash
bash packaging/build_app.sh 35-4b --dmg
```

Open the DMG in `dist/` and copy the app to Applications. See [local models](MODELS.md) to add another pair after installation.

## Run and edit a world

Choose a map. Move with WASD, look around with the mouse and press Escape to release the pointer. Use Command-Q to quit and allow the app to finish saving.

The data root is `~/Library/Application Support/BlenderMind/`. It holds profiles in `mind/`, session files in `runs/` and map packages in `maps/`. Back up your profile before experiments. Edit the map's source.blend and save it to trigger a rebuild. The generated world, physics grid and SceneKit view belong to the same map revision.

## Short local check

Use an isolated directory for a model-free background run. This exercises the local loop without rendering or live conversation.

```bash
demo="$(mktemp -d)"
python3 -m agent.live --background --mind-dir "$demo/mind" --run-dir "$demo/run" --test-ticks 3
python3 tools/cognition_report.py --run "$demo/run" --mind "$demo/mind"
python3 tools/decision_report.py "$demo/run"
```

Live uses `baseline` by default. To try write-time grouping on a separate test profile, add `--preset dedupe` to the Python command. Inspect log.jsonl, run_summary.json and policy_snapshot.json. The context audit estimates token counts. Keep raw logs private as they can contain conversation text.

The [decision report](AUTONOMY_AUDIT.md) counts steps by source and outcome. The cognition report compares stored memories and summarizes the run. Log analysis reads prompt text one line at a time. Similarity checks reuse temporary features during each batch. See [measurements and tradeoffs](CORE_PERFORMANCE.md#memory-analysis-and-reporting).

To inspect missed questions and repeated speech, run `python3 tools/chat_report.py "$demo/run"`. Add `--show-text` only for private review. See the [chat diagnostics guide](CHAT_DIAGNOSTICS.md).

See [acceptance](ACCEPTANCE.md) and [deferred tests](TODO.md).

[Earlier detailed notes in German](https://github.com/mrstrxnge/BlenderMind/blob/70092261bed2ecaecd0ee745b6791adc25db3dfb/docs/LIFE.md)

## One resident across sessions

A new Live profile starts without assigned traits, interests or a self-description. Body signals, perception, movement and the autopilot still work. Switching models keeps the same profile. A model can still bring its own conversational habits.

Live labels actions in reflection and memory prompts. For example, an observer command, an automatic return and a resident's own plan can all lead to the same place. The label records how a step was chosen. It cannot establish why the resident likes a place. See the [design and checks](RESIDENT_AGENCY.md).

## Perception and resident tools

Live renders the other figure through the POV camera. The model receives no role label, direction, distance or action targeting a hidden participant. Incoming words join the current scene without identifying a speaker. A follow-up can refer to the resident's most recent spontaneous utterance and motive. Saved profiles keep their prior knowledge. To check a first encounter, use an empty temporary profile.

The optional [resident commands](RESIDENT_AGENCY.md#local-queries) are enabled for live model calls. Pass `--no-resident-tools` to compare a run without them. Explicit movement commands from the UI still use the local controller.
