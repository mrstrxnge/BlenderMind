# BlenderMind

BlenderMind is a macOS experiment in embodied AI. Follow one resident through a Blender world and talk to it using a local vision-language model.

The Mac app uses [native Blender Live](docs/NATIVE_LIVE.md). Choose a local vision model and open a trusted .blend file. Press F3 to inspect movement, F4 for nearby collision footprints and measured rays, and B to edit the same scene. In edit mode, open the BlenderMind sidebar with N and mark small freestanding props as **Beweglich**. The resident decides whether to interact. See [build and test instructions](docs/MAC_PACKAGING_ACCEPTANCE.md).

The [resident](docs/RESIDENT_AGENCY.md) starts without preset personality traits. [Foundation](docs/FOUNDATION.md) is a separate development harness with its own controller and profiles.

## Try the developer fixture

On macOS 14 or later, install Blender, Python 3 and the Swift toolchain. From the repository root, run

```bash
bash tools/run_foundation_mac.sh --fixture --mock
```

Click **Starten**, then **Einzelschritt**. The demo uses a temporary scene and scripted replies. See [local models](docs/MODELS.md) to try a real conversation.

[Documentation](docs/README.md) · [Engineering handoff](docs/HANDOFF_FULL.md) · [Open work](docs/TODO.md) · [Asset credits](assets/README.md)
