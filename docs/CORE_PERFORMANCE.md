# Python core performance check

The comparison uses Python 3.12.16 on the Linux development runner and the same local city data on both sides. The baseline is the source immediately after the Foundation dialogue change. These measurements do not include rendering, the Swift host or LLM inference. Disk latency varies.

## Reproduce

Run `python3 -m tools.bench_core` from the repository root. To measure a previous revision, copy the same benchmark script into that checkout. Each number is the median of five batches after warm-up, divided by the number of operations in each batch. The last column measures peak Python allocations for one additional call with tracemalloc. It excludes previously allocated caches, native memory and GPU memory.

| Workload | Before, ms | After, ms | Peak bytes before → after |
| --- | ---: | ---: | ---: |
| Repeat exploration search at the same pose | 1.307 | 0.053 | 73,896 → 7,240 |
| Ten searches at different poses | 10.402 | 5.340 | 76,928 → 71,064 |
| A* detour | 14.765 | 8.741 | 671,656 → 671,624 |
| Forty German statement comparisons | 3.205 | 1.999 | 22,501 → 27,424 |
| Atomic save of 500 synthetic records | 8.384 | 3.872 | 84,606 → 135,664 |

A compact JSON buffer reduces the synthetic file from 74,890 to 64,891 bytes at the cost of higher transient memory. Foundation retains fsync and atomic replacement. Live retains its existing atomic replacement. The goal cache stores at most one candidate list per grid, up to 4,096 entries. Every search still consults current walkability, visited cells and exclusions. Small collision queries use a single padded spatial bucket. Larger queries use the original search.

## Replay

Run `python3 -m agent.lab /tmp/new-run.db --ticks 300` with a fresh path for each run. Compare the SQLite result of `SELECT payload FROM events ORDER BY id` across revisions as well as each run's own replay check. Exclude timestamps outside the payload. This measures the headless lab controller, not the full app.

Three runs per revision yielded 5.615, 5.240 and 6.135 ms per step before, and 3.707, 3.011 and 2.887 ms after. All 900 paired event payloads matched exactly. Each run recorded 44 arrivals, 7 revisits, 136 visited cells and zero collisions. A subsequent 10,000-step synthetic Lab endurance check is documented below. Real Mac measurements remain open.

A discarded optimization skipped predecessor updates on closed A* nodes. It changed an equal-length route, which later affected decisions. The regression case is in `tests/test_core_performance.py`.

## Memory analysis and reporting

Run `python3 -m tools.bench_memory` on a clean checkout. For the baseline, copy the same script into revision `700acf7`. The table shows local Linux measurements with Python 3.12.16 on synthetic German text. Each timing is the median of five batches per operation. The last column shows peak Python allocations measured separately with tracemalloc. These figures exclude Blender, the model and native memory.

| Workload | Before, ms | After, ms | Peak bytes before → after |
| --- | ---: | ---: | ---: |
| Cross-channel audit | 6.732 | 0.548 | 26,215 → 84,045 |
| New statement against 120 entries | 5.202 | 0.496 | 11,492 → 2,484 |
| Duplicate report for 120 entries | 433.444 | 11.575 | 40,038 → 301,357 |
| Summary of 2,000 rows with 4,096-character prompts | 18.968 | 18.080 | 10,338,303 → 321,863 |

Batch-local comparison features trade temporary memory for speed. The duplicate report indexes shared content tokens, handles exact text separately and counts near matches in one pass. Dense inputs can still require quadratic work. A local trigram index uses exact bit sets for up to 4,096 distinct trigrams and falls back to ordinary sets. No index persists across requests.

Run summaries retain numeric series for exact quantiles and stream log text. The main improvement for long prompt logs is peak memory. Timing differences for the summary alone are small enough to vary between runs.

Run `python3 -m unittest tests.test_memory_performance` for the threshold, fallback, ordering and streaming regression checks.


## Model-free single-resident endurance on a synthetic world

The existing `agent.lab` runner can report median/p95 per-step latency, both replay modes,
completed-target and duplicate-tick indicators, the count of arrivals outside the navigation
arrival tolerance, snapped target offsets, and journal/state size. This uses the existing
Lab controller, not the Live model or Blender renderer. The arrival check compares the actual
pose to the snapped grid target using the same tolerance as `geh_zu`. Counting repeated exact
completed targets (excluding revisits by the reducer) does not by itself establish faulty learning.

Reproduce in a new temporary directory from the repository root; the synthetic city is separate
from all real maps and profiles. No model or Blender runtime is necessary.

```sh
set -eu
work="$(mktemp -d)"
mkdir "$work/yard"
cat > "$work/yard/city.json" <<'JSON'
{"name":"Synthetic Lab Yard","bounds":[-12,12,-12,12],"spawn":[0,0,0],"ground_z":0,"blockers":[[-2,2,2,2.5],[4,-4,4.5,4]]}
JSON
BM_WORLD_DIR="$work/yard" PYTHONHASHSEED=0 python3 -m agent.lab "$work/smoke.sqlite" --ticks 100 --seconds 3
BM_WORLD_DIR="$work/yard" PYTHONHASHSEED=0 python3 -m agent.lab "$work/endurance.sqlite" --ticks 10000 --seconds 3
BM_WORLD_DIR="$work/yard" PYTHONHASHSEED=0 python3 -m agent.lab "$work/traced.sqlite" --ticks 10000 --seconds 3 --trace-memory
```

Cloud sample (Linux, Python 3.12, December 27, 2026; normal timings without allocation tracing):

| Steps | Median ms | p95 ms | SQLite bytes | Reducer state JSON bytes | Snapshot/full replay |
| --- | ---: | ---: | ---: | ---: | --- |
| 100 | 0.718 | 2.919 | 73,728 | 5,488 | Equal |
| 10,000 | 1.485 | 5.811 | 9,191,424 | 49,708 | Equal |

At 10,000 steps: 100 snapshots, 3,214 arrivals (including 2,986 revisits), 228 uniquely
completed targets, 564 visited cells, zero duplicate-tick rejections, zero repeated exact
completed targets, zero collisions, and zero arrivals outside the checked snapped-target tolerance.
Snapshot replay took 6.232 ms; full replay took 1,276.286 ms; both matched the live reducer state.
The measured normal mean was 2.169 ms per step, including journal writes and diagnostics, below the
10 ms target on this map and computer. The journal still grows with recorded events; the finite test
cannot establish bounded lifetime memory. Normal timings exclude the final replay; allocation tracing
is a separate run and distorts timings. The optional traced heap covers Python allocations during
the loop (including diagnostic timing samples), not process RSS, native SQLite or GPU memory. The separate traced
10,000-step run reported a 789,799-byte increase in traced heap and 847,863-byte traced peak before
final replay. Its 10,000 ordered event payloads matched the untraced run exactly (database
timestamps excluded).

Existing tests plus `python3 -m unittest tests.test_lab_endurance` check the CLI report on temporary
worlds. A real production-world Mac endurance check and the real-model Live memory comparison
remain separate and unverified.
