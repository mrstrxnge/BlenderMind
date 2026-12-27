# Open work

## Next Mac checks

- [ ] Repeat the [core performance check](CORE_PERFORMANCE.md) on macOS and measure app memory during profile saves and model switches.
- [ ] Run the [Mac smoke checks](ACCEPTANCE.md) in the original scene with a real model. Record the commit, model pair, context, scene and any failures.
- [ ] Verify [object preferences](FOUNDATION.md) in the Mac app after saving and reloading an edited production map. Automated coverage includes a rename, duplicate IDs and a move behind the camera.
- [ ] Compare prompts and actions with identical inputs before and after decision logging on the production map.
- [ ] Test Qwen3.5 9B against the 4B reference on the target Mac using the [short comparison](MODELS.md).
- [ ] On the Mac, revisit two water sources after changing one hydration value. Check the logged decisions, reloading the same map profile and dialogue with the real model.
- [ ] Inspect [passive self-model](SELF_MODEL.md) coverage on a tagged production map. Measure excluded comparisons, profile write time and sensitivity to scoring rules before considering behavioral feedback.
- [ ] Compare German self-questions with 4B and 9B on the same saved profile, including unknown traits, outdated evidence and neutral greetings.

## Deferred long tests

These remain open until the machine is available. The [400-step synthetic Live check](RESIDENT_AGENCY.md#live-endurance-with-simulated-inference) covers the tool protocol and restart boundaries. It does not measure model behavior or Mac memory pressure.

- [x] **Single-resident endurance (synthetic Linux Lab)** — 10,000 headless steps, replay comparison, collision/arrival/duplicate indicators, journal size and median/p95 are documented in [CORE_PERFORMANCE.md](CORE_PERFORMANCE.md#model-free-single-resident-endurance-on-a-synthetic-world). Mean 2.169 ms per step; zero collisions and false-arrival indicators. Repeat on the production map and Mac before generalizing.
- [ ] **Live memory comparison** — 800 ticks per model. Compare baseline and dedupe with fresh and copied historical profiles, two paired seeds per profile, 100 ticks per run. Hold the world, starting pose, messages and sampling settings constant. Use the [Phase 2 protocol](COGNITIVE_HOMEOSTASIS_PHASE2.md). Compare inference errors per request, accepted and rejected merges, legitimate repetition, lost evidence and latency.
- [ ] **Extended Mac session** — observe memory pressure and swap with Blender running. Switch models during inference, save and reload the map, then stop and restart. Check for stale replies, state loss and orphan processes.
- [ ] Evaluate the learning rate, age decay and retry intervals in long runs before tuning defaults. Keep the Live action interface separate until equivalent interaction evidence is available.

## Design decisions still open

- [ ] Evaluate retrieval budgets and time-based recovery of recall priority before enabling any new default.
- [ ] Decide whether a small intent interface adds value after examining traces. Keep Foundation chat separate from physical commands.
- [ ] Review Lila's design before rigging or replacing the runtime character.
