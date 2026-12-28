# Lila character design

Lila is a standalone low-poly bird with a lavender body, coral beak and three crest feathers. The model has 1,728 triangles and 30 named parts under `lila_root`. Its origin is at the feet, facing +Y in Blender. It is 1.14 m tall including the crest.

![Front, side and rear views of Lila](../assets/chars/previews/lila_turnaround.png)

[Blender source](../assets/chars/lila.blend) · [GLB export](../assets/chars/lila.glb) · [Preview](../assets/chars/previews/lila_hero.png) · [Generator](../world/build_lila.py)

The character is unrigged. Native mode and the exporter share the [model builder](../agent/lila_model.py). The observer sees an instance driven by Live position, heading, lean and sway. Native sight uses the model's eye height of 0.802 m. Legacy mode retains its existing character. See [native mode](NATIVE_LIVE.md) for isolation and acceptance checks. To regenerate the assets in a working copy, run `blender -b --factory-startup -P world/build_lila.py`. This writes generated files.

[Earlier detailed notes in German](https://github.com/mrstrxnge/BlenderMind/blob/70092261bed2ecaecd0ee745b6791adc25db3dfb/docs/LILA_DESIGN.md)
