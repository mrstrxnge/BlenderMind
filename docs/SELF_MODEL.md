# Passive self-model for one Foundation resident

The first two phases describe selection patterns under the current controller. A repeated choice can reflect distance, existing scoring rules or a need. It cannot establish an inner motive. The inspector remains independent of the separate dialogue summary described below.

## Inspect a profile

From the repository root, replace PROFILE with the file for the desired map.

```sh
python3 tools/self_report.py "$HOME/Library/Application Support/BlenderMind/Foundation/profiles/PROFILE.json"
```

The command reads JSON directly. It does not open a resident, acquire its writer lock or update the profile. Output includes local object names, coordinates and state, so review it before sharing. An empty hypotheses object means the raw sample window contains no qualifying comparisons. The separate `history` field summarizes time-separated observations and can extend beyond that window. Check the assessment field on individual decisions to see why.

## Phase 1 — Evidence

The additive schema-1 profile field `self_model` stores a version, a monotonic sequence, 64 recent decisions and 96 comparable choices. Legacy profiles start empty. A profile identifies one resident on one map. Decision IDs are local to it. Episode IDs combine the decision, step and event ordinal. Episodes and decision details expire separately, so a link may outlive its target. Past decisions are never reconstructed from dialogue.

A route is grouped until arrival, interruption, obstruction or timeout. Records include simulation time, source, needs before and after, known target, steps, movement, failure flags and available comparison details. Rest and resumed returns are marked. Reloading a saved profile interrupts any unfinished physical route. Intervention outside the resident controller cannot add a choice. IDs are excluded from dialogue recall.

Only two comparison domains currently qualify.

- **Objects.** Local, confirmed interaction with a stable tagged mesh. Compare visible, eligible objects within 1.65 m. Exclude ambiguous IDs, tied scores, more than eight candidates, known active relief estimates and distance differences above 0.5 m. Candidates outside immediate reach provide no counterexample.
- **Familiar places.** Count an autonomous revisit only after confirmed arrival. Compare routes already verified by the planner. Early pruning or a failed bounded search makes the comparison incomplete. Exclude route length differences above 2 m. No additional path searches run.

Exploration, rest, remembered needs, continuations, failed attempts and single options cannot establish a preference. An alternative counts as a counterexample only in a qualified comparison. Choosing one of several options says nothing about disliking the others.

## Phase 2 — Assessment

The inspector reconstructs a deterministic history from retained samples on demand. This keeps scoring out of the action loop. For each subject the latest 12 opportunities supply support and counterexample IDs. Transitions are reconstructed within the retained history. Older transitions can expire. Duplicate decision IDs count once.

| Status | Initial heuristic |
| --- | --- |
| unknown | Insufficient or mixed evidence |
| tentative | At least 3 opportunities and a majority of selections |
| supported | At least 8 opportunities and at least 75% selected |
| stable | 10 or more selections in 12 opportunities with selections on both sides of the 0.55 energy threshold |
| challenged | A previously supported, stable or challenged pattern has at most one selection in the last four |
| retired | Five consecutive counterexamples after support or challenge. A fresh selection allows reassessment |

Reversal checks take precedence. These thresholds are engineering choices, not validated measures of human personality. The two energy bands are a minimal context check. Samples can be correlated, scores already incorporate earlier preferences and candidate sets can vary. No confidence probability, general personality trait or causal explanation is inferred. Inspect `last_observed` before interpreting old evidence.

## Verification

Run `python3 -m unittest tests.test_selfmodel`. The differential test compares actions, poses, snapshots, profile content apart from audit metadata, and recall against `Resident(passive=False)`. This test switch is internal to Python. The UI and Live controller are unchanged. The production-map comparison and long tests remain in [TODO](TODO.md).

## Time-aware dialogue access

The [query filter](../agent/selfquery.py) selects relevant questions. The [context builder](../agent/selfcontext.py) summarizes observations. Test both with `python3 -m unittest tests.test_selfquery`.

Foundation answers selected German questions about choices, habits or changes from a read-only summary. The earlier inspector status is diagnostic only. The new dialogue path uses a separate time filter. It never writes from a conversation, requests another inference or weights an action.

For up to 64 subjects the profile retains the most recent 12 comparable observations and totals from earlier observations. Per subject, choices less than 30 simulated seconds after the last accepted one are grouped. An older profile starts from retained samples only. The oldest last observation is evicted when the subject limit is exceeded. History is local to the map profile.

The selector returns at most two patterns. Fewer than four observations give limited evidence. A choice share at or above 75% or at or below 25% is reported descriptively. A trend requires at least six observations in each period and a difference of at least 25 percentage points for a direction. After 1,800 simulated seconds without evidence, only historical interpretation is available. These are engineering heuristics, not probabilities. Habits use counts in the retained episode book, which has selective retention. They cannot establish a preference.

No coordinates or internal keys enter this summary. Anonymous places share one display label. Object labels come from retained encounters. Keyword matching can miss questions or names. A real language model can still misinterpret evidence. Check German dialogue on the target Mac before extending access. The behavior controller never reads the summary.
