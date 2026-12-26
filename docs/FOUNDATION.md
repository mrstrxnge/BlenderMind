# Foundation resident

The [SwiftPM app](../app/Foundation/) starts the [controller](../agent/foundation.py) with `--resident`. This is a separate development mode. Its profiles are independent of Live.

## First run

On macOS 14 or newer, install the Swift toolchain, Blender and Python 3. Set `BM_FOUNDATION_BLENDER` if Blender is outside /Applications. From the repository root run

```bash
bash tools/run_foundation_mac.sh --fixture --mock
```

Click **Starten** and wait for the first camera frame. Use **Einzelschritt** to advance once. Send a message while paused and check that the pose and tick stay fixed. Toggle **Automatik**, then **Pause** and **Stop**. The mock server gives scripted replies. See [model setup](MODELS.md) for local vision inference.

## Your own scene

Run `bash tools/run_foundation_mac.sh --mock` and select a .blend file before starting. Use a connected floor and a clear spawn. Edit the source in Blender and save. Foundation exports a working copy and keeps the previous map active if export fails. Successful reload invalidates pending requests. Check the new camera frame before resending a message. The floor grid may misrepresent stacked floors and overhangs.

## What the UI shows

- **Welt** displays the resident camera and optional observer views. Only the resident view goes to the model. The navigation preview shows the grid and route.
- **Bewohner** shows simulated needs. Hunger and thirst appear after the resident observes a corresponding resource or recalls its effect.
- **Erinnerungen** and **Entwicklung** show recent experiences, preferences and trends.
- **System** reports controller results, timings, server token counts and collisions.

## Scene properties

Add boolean custom properties to visible meshes. Contact requires a visible hit within 1.65 m. Changes affect the runtime copy.

| Property | Behavior |
| --- | --- |
| `bm_drinkable` | Restore hydration using bm_hydration, default 0.35 |
| `bm_edible` | Restore nutrition using bm_nutrition, default 0.35, then hide the item |
| `bm_pickable` | Pick up or drop while paused. Use a free mesh without parents or children, at most 0.6 m per axis |
| `bm_touchable` | Increment bm_touches |
| `bm_usable` | Toggle bm_active |

The collision grid stays static after eating or carrying an item. Reload resets runtime object changes.

## Places and object preferences

The resident remembers up to 20 place anchors. It checks routes before returning and can resume a return after resting. Only arrival near the anchor counts. A reload clears pending travel.

To keep preferences across object renames, prepare a copy once from the repository root and use that copy for subsequent edits.

```sh
blender -b source.blend --python-exit-code 1 -P tools/prepare_object_ids.py -- prepared.blend
```

The tool assigns a unique string UUID in `bm_id` to local meshes and refuses existing output paths. Save changes and reload the scene to refresh identity checks. Untagged meshes retain name-based preferences. Old name-based entries are never automatically attributed to a UUID. The map path still determines the profile.

Blender copies custom properties when duplicating meshes. Remove `bm_id` from the new copy and assign it a fresh UUID to preserve the original's preference. Invalid or repeated IDs disable preference lookup and learning for affected meshes. Running the tool on an ambiguous pair assigns fresh IDs to both local meshes. Linked meshes must be prepared in their source file. IDs carry no coordinates. Losing sight cancels object pursuit.

## Learning from interactions

One resident keeps up to 64 object and need pairs per map profile. Hunger and thirst become active after seeing a corresponding resource or recalling a previous effect. A successful interaction records the actual drop before normal time progression, the resident's position and viewing direction. Repeated evidence updates the expected relief. An ineffective attempt lowers it. Chat cannot supply evidence.

When a need grows, the resident may revisit a useful viewpoint. Selection weighs relief, urgency, distance, age and missed sightings. The planner checks up to three candidates using bounded A*. A blocked path delays another attempt without changing the remembered effect. Arrival alone proves nothing about the object. The resident turns to the old view and checks again. A missed sighting reduces confidence without revealing a new location or proving deletion.

The profile stores one pending purpose, never the active route. After rest or restart the controller reassesses need and reachability. Explicit cancellation and scene reload clear the purpose. Dialogue receives a short, unverified expectation while a purpose is active. The model cannot set it. Older profiles start with no inferred outcomes.

The current scope covers food and drink in Foundation. The event reducer shares the prediction update with unchanged arithmetic. Live and Foundation keep separate storage and action interfaces.

Run `python3 -m unittest tests.test_experience` and `blender -b --factory-startup --python-exit-code 1 -P tests/resident_objects_blender.py`.

## Autobiographical memory

The same resident profile holds up to 96 episodes. Confirmed interactions record the action, the observed change in hunger or thirst and the expectation before and after learning. Object preference is a separate value influenced by curiosity, boredom and stress. Visits record the change in place preference alongside joy and stress. A missed sighting records only that the object was not recognized from the remembered viewpoint.

Routine repetitions are evicted before first encounters, latest encounters and changes in expected relief when possible. The oldest entry leaves if no routine repetition remains. Old profiles start with an empty episode list. Chat, guesses and ambiguous object identities never create episodes.

Try asking *Was hat sich am Bach verändert?* or *Was hast du erlebt?* The local selector matches object names, German keywords and relevant active intentions. The dialogue model receives up to three past observations in chronological order, with relative simulation times and temporary labels for related events. These replace recent event text for that request. The stored coordinates and internal IDs stay local. The model may still misinterpret an episode. Recall does not modify navigation, reward or preference.

Run `python3 -m unittest tests.test_autobiography tests.test_experience` to check recall, changes in expectations, isolation and persistence.

## Passive self-model

The [self-model report](SELF_MODEL.md) reconstructs patterns in comparable object choices and successful returns. It tracks contrary evidence and changes in support. The controller never uses these assessments. Selected German self-questions receive a separate time-aware summary with uncertainty and counterexamples.

For a short check with a real model, ask *Was magst du?* and *Warum kommst du immer wieder hierher?* The first asks about choices. The second asks about repeated encounters. Try *Hast du dich verändert?* after collecting comparable observations over time. An empty profile has no history to support a trend. The scripted fixture checks the interface only.

## Sessions and ownership

The Swift host writes commands and heartbeats. The controller acknowledges commands, applies physical actions on Blender's main thread and publishes state.json, frames and events.jsonl. Acceptance of a command does not prove arrival. Dialogue uses a worker while the local controller can continue moving. The older CLI without `--resident` accepts validated model action proposals.

Profiles under `~/Library/Application Support/BlenderMind/Foundation/profiles/` use the absolute map path. Renaming or moving a map can select a different profile. Values, interests, experiences, simulation time and known places persist. Pose, carried items and chat do not resume from the profile. Session logs may contain chat. Only one writer may open a profile.

[Acceptance checks](ACCEPTANCE.md) · [Open work](TODO.md)

[Earlier detailed notes in German](https://github.com/mrstrxnge/BlenderMind/blob/70092261bed2ecaecd0ee745b6791adc25db3dfb/docs/FOUNDATION.md)
