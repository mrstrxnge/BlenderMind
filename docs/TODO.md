# Open work

## Short checks

- [ ] Run the [Mac smoke checks](ACCEPTANCE.md) in the original scene with a real model. Record the commit, model pair, context, scene and any failures.
- [ ] Review [PR #1](https://github.com/mrstrxnge/BlenderMind/pull/1) for reachable revisits, return after rest, visit counts and old profile compatibility.
- [ ] Review [PR #2](https://github.com/mrstrxnge/BlenderMind/pull/2) for decision provenance. Check both modes and their combined behavior with #1. Confirm that diagnostics leave actions and prompts unchanged.
- [ ] Check stable object identity across renames and duplicates. Verify that a hidden move does not reveal the new location to the resident.
- [ ] Test Qwen3.5 9B against the 4B reference on the target Mac using the [short comparison](MODELS.md).

## Deferred long tests

These remain open until the machine is available. Short smoke tests can proceed independently.

- [ ] **Single-resident endurance** — 10,000 headless steps. Compare replay with and without snapshots. Record collisions, false arrivals, duplicate learning, memory growth, median and p95 step time. Below 10 ms per step is a target.
- [ ] **Live memory comparison** — 800 ticks per model. Compare baseline and dedupe with fresh and copied historical profiles, two paired seeds per profile, 100 ticks per run. Hold the world, starting pose, messages and sampling settings constant. Use the [Phase 2 protocol](COGNITIVE_HOMEOSTASIS_PHASE2.md). Compare inference errors per request, accepted and rejected merges, legitimate repetition, lost evidence and latency.
- [ ] **Extended Mac session** — observe memory pressure and swap with Blender running. Switch models during inference, save and reload the map, then stop and restart. Check for stale replies, state loss and orphan processes.

## Design decisions still open

- [ ] Evaluate retrieval budgets and time-based recovery of recall priority before enabling any new default.
- [ ] Decide whether a small intent interface adds value after examining traces. Keep Foundation chat separate from physical commands.
- [ ] Review Lila's design before rigging or replacing the runtime character.
