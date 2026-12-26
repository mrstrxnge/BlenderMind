# Live resident agency

## Design decisions

BlenderMind runs one resident per Live profile. The simulation owns perception, body signals, collisions, route finding and routine movement. The model can choose actions and express interests. The same action can have several origins. A visit count alone cannot establish preference.

- Fresh profiles start with empty traits, protected traits and self-description. Empty fields take no space in the prompt. The model still brings its training and sees the available actions.
- Existing profiles retain their saved self-image and protected traits. An explicit empty `saat` stays empty. In older profiles missing that key, only historical seed traits already present are protected. Unreadable JSON or a field of an incompatible type stops loading so later saves cannot replace the profile with a fresh identity. Recover a damaged file from a verified backup.
- The previous seed is available through `--legacy-seed` when creating a fresh test profile. The flag cannot reseed an existing self.json. It restores only the starting traits and description.
- Routine movement, needs, chat publication, the loop monitor and Foundation keep their existing behavior. A familiar route can be a habit. Repeating it does not produce a personality label.
- Reflection can return empty strings and arrays. An empty list leaves existing plans intact. To finish all plans, return an empty `vorhaben` with `vorhaben_beendet` set to true. A new list replaces the old plans. Confirmed navigation outcomes still update the separate exploration bonus.

## How to interpret a step

The action log's `decision` is the source for reflection, handoff and emergency handoff. Labels describe observable control flow. They cannot establish motivation or guarantee the model's interpretation.

| Case | What the next memory prompt receives |
| --- | --- |
| Direct model action or queued step | Own decision or continuation of a plan |
| Model requests exploration | Own intent with a locally chosen target |
| Pilot continues that trip | Automatic movement following the resident's intent, including the arrival step |
| Command, forced rest or routine return | Observer instruction, forced rest or automatic revisit |
| Missing attribution | Unknown origin |
| Model request fails | Diagnostic remains in the log. The technical wait stays out of reflection and handoff event lists. |

The pilot clears the initiating source on completion, cancellation or abandonment. Events arriving while a summary is running stay pending for the next window. The existing input windows still cap reflection at 15 recent actions and handoff at 45. Model-generated summaries can omit details. Use the original log to audit a decision.

## Short acceptance check

1. Run `python3 -m unittest tests.test_mind tests.test_context tests.test_autonomy tests.test_live_blender` with Blender available. The integration suite uses a fake model.
2. On the Mac, use separate temporary directories for each test. Keep the resident's real profile untouched. Compare fresh runs with and without `--legacy-seed`, using the same map, starting pose, model and sampling settings. Keep the same seed when the backend supports it.
3. Repeat each condition a few times. Try a greeting, an observer command and a quiet period. Inspect the first state text, decision sources, answers, and changes to self.json after reflection and restart. Check whether automatic actions are described as preferences. Allow silence and familiar routines.
4. Repeat with the second model when its vision adapter is available. Test an in-session model switch separately. Keep the profile fixed and record which model produced each response. This comparison checks continuity, not identical wording.

Real-model comparison, multi-session observation and long endurance runs remain open. No score from this check is fed into the resident.
