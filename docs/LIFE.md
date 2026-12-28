# Live desktop app

The Mac app launches [native Blender Live](NATIVE_LIVE.md) with a local vision model. Blender displays the scene and hosts both play and edit views. The Live worker runs separately without loading another scene.

## Build on macOS

Use full Xcode, XcodeGen, Blender in /Applications and the Homebrew libraries referenced in [build_app.sh](../packaging/build_app.sh). Check the paths and library versions before packaging. The build copies local model weights into the app. A checkout alone does not include them.

For the default build, put `qwen35-4b-q4.gguf` and `qwen35-4b-mmproj.gguf` in the repository's `models/` directory.

```bash
bash packaging/build_app.sh 35-4b --dmg
```

Use [the isolated acceptance instructions](MAC_PACKAGING_ACCEPTANCE.md) before installing. See [local models](MODELS.md) to add another pair.

## Run and edit a world

Select a model and open a trusted .blend file. Move with WASD, click for mouse look, press Enter to chat and Space to pause. F3 toggles observer diagnostics and F4 adds geometry. B or Escape outside the chat returns to editing. Confirm a new version to save a separate copy. Close Blender before the launcher.

Profiles live under ~/Library/Application Support/BlenderMind/native-v1/maps/ by resolved file path. A new path starts separately. Back up the source and linked resources before editing. Previous profiles and map packages are left untouched.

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

Native Live uses a free observer camera. The resident POV omits the runtime figure and observer HUD. The model receives no role label, direction, distance or action targeting a hidden participant. Incoming words join the current scene without identifying a speaker. A follow-up can refer to the resident's most recent spontaneous utterance and motive. Saved profiles keep their prior knowledge. To check a first encounter, use an empty temporary profile.

The optional [resident commands](RESIDENT_AGENCY.md#local-queries) are enabled for live model calls. Pass `--no-resident-tools` to compare a run without them. Explicit movement commands from the UI still use the local controller.
