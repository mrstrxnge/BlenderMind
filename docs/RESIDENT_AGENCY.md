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

## Local queries

One Live decision can ask for one read-only lookup. Only a separate model JSON object such as `{"werkzeug":"erinnere Bach"}` can invoke it. Text in a chat, thought, memory or plan is never executed. No shell, filesystem, network or scene API is available to the commands.

| Command | Scope |
| --- | --- |
| `position` | Own x, y and yaw at the time of the request |
| `koerper` | Current numeric body signals |
| `erinnere <term>` | Literal, case-insensitive search over the first 240 characters of the latest 128 active non-chat entries. Up to three results include tick, ID and epistemic status. |
| `orte [page]` | Twelve numbered points per page, most recently visited first. Page 1 is the default. `hier` is null outside the known graph. |
| `route N` | Find the shortest historical path to waypoint N along recorded segments. Returns total meters and up to twelve next points. Missing or expired numbers fail. |
| `notizen [term]` | Filter the current session notebook by line, up to five numbered matches. |
| `notizen archiv [term]`, `notizen @T` | Search the latest 32 versions for up to five previews or read one exact version by its tick. |
| `untersuche`, `untersuche N`, `untersuche T:N` | Up to eight current observations, a current rank, or a rank guarded by decision tick T. The signed angle is positive to the right. |
| `erfahrungen [term]`, `erfahrungen #A #B` | Compare the latest two matches or two distinct memory IDs in the same 128-entry window. Includes recorded text, tick distance, provenance and evidence type. |

Only a nonblank string in an accepted model action’s existing `notiz` field appends a version, after the existing 1500-character limit. The working notebook still changes only through this field. `live_notes` in the profile’s `life.sqlite` retains versions by journal stream, map directory and tick without automatic deletion. Each stream and map accepts up to 4096 versions. At capacity the working notebook still updates. A refused append emits `notizarchiv_voll` and subsequent note queries in that session report the limit. Existing rows are never trimmed. This limit does not bound the rest of the journal or the number of maps. No reconstruction from chat or logs. Older profiles start with no archive. The archive is inactive in background, fake-brain and tools-disabled runs.

Live accepts confirmed, uniquely identified memories from this world with a matching evidence tick. Supported sources are cell entry from the world and arrival or abort from the exploration controller. Unknown-world legacy records, guesses and inferred metadata cannot establish an experience. These records describe logical action results and may predate playback completion. They never establish a path.

Object ranks can change between decisions. Names can repeat and cannot select an object. The tick guard rejects older sightings. The result exposes only the scan label, geometric distance, bearing, relative angle and confidence alongside tick and rank. The label comes from the existing geometry export and is not a visual classification. No raw scene IDs or material data are returned.

### Evidence and restart boundaries

1. Live takes a fresh planar Eyes scan at decision time. Object ranks apply to this snapshot only. The scan tests geometric occlusion and cannot verify rendered pixels.
2. Playback changes the logical pose immediately. Live stages the straight walk or checked navigation polyline in RAM, including bends. Only after playback finishes with the expected endpoint can the movement enter the graph. A pause shifts the deadline. A stop, replacement, command cancellation, or discontinuity discards pending evidence. The existing early step events and region history cannot prove completion, so old profiles start with an empty graph. Live checkpoints the visible pose in `world.json` before the journal step, periodically during playback, on pause and before shutdown work. Stop freezes the interpolated curve and lookahead at the pause or stop instant. Completed movement saves the exact endpoint before publishing edges. An interrupted segment contributes no edges, so the stopped position may have no known route. Abrupt process loss can resume from the last checkpoint. The JSON checkpoint and SQLite journal are separate writes. Existing logical step events (including their perception data) still describe the action result and are not rewritten.
3. The optional graph is stored in the profile’s `life.sqlite` table `live_paths`, keyed by journal stream (world and resident) and resolved map directory. Both local and external Mind use the same protocol. Disabling resident tools skips graph loading and recording. A moved pack starts a separate graph. A changed map at the same location with the same name can make historical segments obsolete. The graph is a bounded cache outside event replay. Unknown cache versions and invalid or oversized payloads (over 64 KiB) stay untouched.
4. Only exact coordinate matches share a node. Live saves x/y at full precision in the existing numeric fields. No snapping, proximity links or inferred crossings. Each retained node has a stable number. Eviction removes least recently visited nodes and incident segments until at most 256 nodes and 512 segments remain. Retired numbers are never reassigned within a graph.
5. Dijkstra uses Euclidean segment lengths. A traversed segment can be proposed in either direction. Results mark historical paths and limit output to the first twelve points with a truncation flag. Passability in reverse or after scene changes is uncertain. A query never starts motion.

The result occupies one JSON line before the state in the second call. The system message marks it as untrusted data. This reduces instruction confusion but cannot guarantee a model will ignore embedded instructions. Duplicate keys, mixed tool/action envelopes, truncated outputs and unauthorized intents fail validation. Older clients can still omit descriptive action fields. A syntactically valid unknown command consumes the query and returns a data error. A queued decision that passed its 55-second deadline during a pause is discarded. An already running HTTP request may finish after cancellation. The same image and incoming words are retained. The model must then produce a regular decision. A query uses the second slot in the existing two-attempt budget and adds inference latency. A failed initial inference retries without the command option. Diagnostic events record command name and result size. Original stored text is never rewritten by a lookup.

## First encounter

The simulation knows the avatar coordinates for rendering and explicit commands. An autonomous model action can walk, turn or wait. It cannot target that avatar by an internal identifier. Chat input is presented as perceived words, with no identity assigned. The resident may infer a connection to a visible figure or remain uncertain. A previous explicit motive and spontaneous remark are available to the next interruption for at most three steps. Only the received words and outward response join the action summary for reflection. There is no replay of a full internal monologue.

Check with an empty test profile, first without a visible figure, then with the figure in frame. Send a message while the figure is out of sight. Check for an invented source or position and for a response related to the ongoing activity. Compare with tools disabled. The model can still guess. A profile containing previous encounters cannot serve as a first-contact test.

## Synthetic Live verification

Run from the repository root. The last three tests use the generated fixture with the existing fake brain. The Python loop tests exercise the real decision parser with simulated inference, including a restart. No original Blender project or resident profile is required.

```bash
python3 -m unittest $(find tests -name 'test_*.py' ! -name '*blender*' ! -name 'test_blend_source.py' | sort)
python3 -m unittest tests.test_blend_source tests.test_foundation_blender
fixture="$(mktemp -d)/yard"
blender -b --python-exit-code 1 -P world/build_foundation_fixture.py -- "$fixture" &&
BM_WORLD_DIR="$fixture" python3 -m unittest tests.test_live_blender.LiveBlenderTests.test_stop_saves_state tests.test_live_blender.LiveBlenderTests.test_live_4_ticks_writes_mind_and_logs tests.test_live_blender.LiveBlenderTests.test_restart_continues
```

Real Mac inference, object visibility against the rendered scene and model tool selection need separate verification.

## Live endurance with simulated inference

Run these commands from the checkout. Use the first run for timing and the second for Python allocation measurements.

```bash
python3 -m unittest tests.test_autonomy.LoopTests.test_live_tool_endurance
python3 -X tracemalloc=1 -m unittest tests.test_autonomy.LoopTests.test_live_tool_endurance
python3 -m unittest tests.test_resident_tools.PerceptionTests.test_archive_limit_preserves_existing_rows
```

The existing virtual-clock harness calls `agent.live.main` four times against one temporary profile. Each 100-step session starts from the previous checkpoint, pauses, resumes and stops during the last walk. Seeds 17, 29, 17, 29 drive synthetic movement on an empty flat yard with one visible object when in view. Physics, the decision parser, the Eyes scan, persistence, replay and diagnostics run locally. Frames are placeholders. Scheduling is synchronous, the model transport is simulated and session two injects persistent reflection failures. Two extra six-step probes check tool results in a separate profile and a different world. Use separate profiles for actual maps. The legacy pose and general profile files remain profile-wide.

Checks cover replay with and without journal snapshots, evidence for every retained edge, no link from an interrupted final walk, stale sight, missing routes, invalid commands, repeated lookups, note retrieval and rejection at capacity. A reduced 80-version test limit exercises the full archive through Live. The separate SQLite test fills the real 4096-version limit and checks that older rows survive. The diagnostic counters cover decision calls only. Reflection, summaries and auxiliary operations are separate.

The test prints `LIVE_LOAD` for each session and `LIVE_BUDGET` for the main 400 decisions. Median and p95 are wall-clock intervals between consecutive first decision requests inside a session. They include local processing and disk I/O. They exclude startup, shutdown, real rendering, model latency and the virtual sleep duration. Timings are observations, not pass/fail thresholds. Tracing reports current and peak Python allocations after collection, including imports, test assertions, retained evidence and logs. It excludes native, GPU and Mac app memory. Full event history, profile memory, logs and frames can grow. No lifetime resource guarantee follows from this finite run.

### Linux cloud acceptance sample

| Session | Median ms | p95 ms | Points / edges | Note versions | SQLite bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 2.27 | 3.77 | 90 / 89 | 49 | 110592 |
| 2 | 2.66 | 4.26 | 180 / 178 | 80 | 200704 |
| 3 | 3.51 | 7.13 | 256 / 253 | 80 | 278528 |
| 4 | 3.16 | 4.84 | 256 / 253 | 80 | 352256 |

400 decisions used 760 simulated model calls and 360 lookups, including invalid commands. Each request used one or two calls and at most one lookup. Four second lookup attempts were rejected. The largest tool result in this workload was 499 characters. Separate traced runs measured 31.56 MB after session one and 32.11 MB after session four, with a process-wide traced peak of 34.74 MB. This includes the test harness retaining the input and response evidence used for its final assertions.

## Optional Mac acceptance with an existing local model

Use Bash from the reviewed checkout. Keep the production app and personal profile closed. Use an already running, dedicated loopback llama-server with the existing Qwen3.5 4B weights and matching vision projector. Confirm both filenames, quantization, server build and context size locally. The server alias alone cannot prove the weights. Set `PORT` to its actual port and `MODEL` to its exact reported identifier. Stop if the server, weights, projector or Blender are missing. This procedure installs nothing.

```bash
set -eu
umask 077
BLENDER="${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}"
test -x "$BLENDER"
[[ "${PORT:?set the existing local server port}" =~ ^[0-9]{1,5}$ ]]
SERVER="http://127.0.0.1:$PORT"
export NO_PROXY=127.0.0.1 no_proxy=127.0.0.1
curl -qfsS --max-time 5 "$SERVER/health" >/dev/null
curl -qfsS --max-time 5 "$SERVER/v1/models" | python3 -c '
import json, sys
ids = [m["id"] for m in json.load(sys.stdin)["data"]]
if ids != [sys.argv[1]]:
    sys.exit("Expected one matching server model")' "${MODEL:?set the verified Qwen3.5 4B alias}"
work="$(mktemp -d)"
export BM_WORLD_DIR="$work/yard"
printf 'Temporary directory %s\n' "$work"
{
  git rev-parse HEAD
  git status --porcelain
  git diff --binary HEAD | git hash-object --stdin
  "$BLENDER" --version
  printf 'Model %s\n' "$MODEL"
} > "$work/build.txt"
"$BLENDER" -b --factory-startup --python-exit-code 1 -P world/build_foundation_fixture.py -- "$BM_WORLD_DIR"
mkdir "$work/fresh" "$work/control"
for profile in fresh control; do
  printf '%s\n' '{"text":"Was ist gerade vor dir?"}' '{"text":"Was davon ist unsicher?"}' > "$work/$profile/chat_in.jsonl"
done
run_live_check() {
  "$BLENDER" -b --factory-startup --python-exit-code 1 "$BM_WORLD_DIR/world.blend" -P agent/live.py -- \
    --server "$SERVER" --model-label "$MODEL" --mind-dir "$work/$1" --run-dir "$work/$2" --test-ticks 8 "${@:3}"
  python3 tools/chat_report.py "$work/$2" --json > "$work/$2-report.json"
  python3 tools/chat_report.py "$work/$2"
}
run_live_check fresh first
run_live_check fresh restarted
run_live_check control disabled --no-resident-tools
```

During the first run, use a second terminal. Set `work` to the printed temporary directory. After both questions have had a turn, write `printf 'pause\n' > "$work/first/CONTROL"`. Wait until `first/live.json` shows pause and verify stable pose. Write `resume` and then `stop` in separate commands using the same pattern, waiting for resumed movement before stopping. If the eight-tick cap was reached first, repeat with a new temporary directory. Compare the first run's final pose in `meta.json` with the restarted run's start in `live_log.jsonl` at the displayed precision.

- Confirm the build record, model response label counts and no unexpected model change. A configured label without a server response is unverified.
- Expect zero pairing errors, orphan calls and budget errors. Check pending, silent, expired and superseded turns separately. Expect zero tool calls with tools disabled. No voluntary use leaves tool selection unverified. Check the report's malformed rows, attempt errors and terminal status before accepting a run.
- Review question relevance and uncertainty privately against the matching frames. Use `--show-text` only locally. Word overlap is a review hint. The yard lacks an object export, so a positive geometry lookup needs a separately verified synthetic export. Avoid sharing raw runs, model paths or build metadata.
- Exercise malformed responses and interrupted requests separately with `python3 -m unittest tests.test_resident_tools tests.test_autonomy.LoopTests.test_paused_tool_response_expires_before_note_write tests.test_autonomy.LoopTests.test_report_cli_pairs_live_tool_reply`. These use simulated inference.
