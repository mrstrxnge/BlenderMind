# BlenderMind

BlenderMind is an experimental embodied AI project in which a locally running language model inhabits a 3D world built in Blender. The agent explores its surroundings, develops memories and preferences, and interacts with a human observer through conversation.

The goal is to study how individual behavior emerges from perception, simulated needs and experience over time.

## Features

- First-person visual perception from the agent's own camera.
- Autonomous exploration, pathfinding and collision-aware movement.
- Persistent memories, simulated needs and evolving preferences.
- Live conversation with the agent.
- Runtime switching between compatible local vision-language models.
- Editable Blender environments with live scene reloading.
- Cognitive diagnostics and optional memory deduplication to study feedback loops.

## Getting started

BlenderMind runs as a native macOS app built with SwiftUI and SceneKit, using Blender, Python and llama.cpp.

Install the macOS DMG if available, or build it from source with Xcode and the required local model files:

```bash
bash packaging/build_app.sh 35-4b --dmg --install
```

Choose a map, observe the agent and interact with it. Use WASD and the mouse to move around the world.

### Foundation

Foundation is a separate development mode for experimenting with the resident architecture. To launch a test world with a mock model server:

```bash
bash tools/run_foundation_mac.sh --fixture --mock
```

## Development

BlenderMind is an evolving research project focused on model-independent identity, spatial memory and experience-based autonomy.

- [Development vision](docs/VISION_I_Z.md)
- [Foundation guide](docs/FOUNDATION.md)
- [Cognitive Homeostasis](docs/COGNITIVE_HOMEOSTASIS_PHASE2.md)
- [Development history](docs/HANDOFF.md)
- [Testing and acceptance](docs/ACCEPTANCE.md)
- [Asset credits and licenses](assets/README.md)
