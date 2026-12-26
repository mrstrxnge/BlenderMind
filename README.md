# BlenderMind

BlenderMind is a macOS experiment in embodied AI. Follow one resident through a Blender world and talk to it using a local vision-language model.

- **[Live](docs/LIFE.md)** lets you walk alongside the resident and switch models during a session.
- **[Foundation](docs/FOUNDATION.md)** lets you open a Blender scene, watch the resident return to familiar places and ask about past experiences. A local controller handles movement.

The two modes use separate profiles. A new [Live resident](docs/RESIDENT_AGENCY.md) starts without preset personality traits.

## Try Foundation

On macOS 14 or later, install Blender, Python 3 and the Swift toolchain. From the repository root, run

```bash
bash tools/run_foundation_mac.sh --fixture --mock
```

Click **Starten**, then **Einzelschritt**. The demo uses a temporary scene and scripted replies. See [local models](docs/MODELS.md) to try a real conversation.

[Documentation](docs/README.md) · [Engineering handoff](docs/HANDOFF_FULL.md) · [Open work](docs/TODO.md) · [Asset credits](assets/README.md)
