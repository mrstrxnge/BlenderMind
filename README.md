# BlenderMind

BlenderMind is a macOS experiment in embodied AI. Watch a single resident explore a Blender world, remember places and respond to you through a local vision-language model.

**Live** lets you walk alongside the resident and switch models during a session. **Foundation** lets you open a Blender scene and observe how local navigation, needs and memory shape behavior.

## Try Foundation

With Blender, Python 3 and the Swift toolchain installed on macOS, run this from the repository root.

```bash
bash tools/run_foundation_mac.sh --fixture --mock
```

Click **Starten**. The demo uses a temporary world and scripted replies. See the [Foundation guide](docs/FOUNDATION.md) to use a real model or your own scene.

[Live app](docs/LIFE.md) · [Local models](docs/MODELS.md) · [Documentation](docs/README.md) · [To-do](docs/TODO.md) · [Asset credits](assets/README.md)
