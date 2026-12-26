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

Three runs per revision yielded 5.615, 5.240 and 6.135 ms per step before, and 3.707, 3.011 and 2.887 ms after. All 900 paired event payloads matched exactly. Each run recorded 44 arrivals, 7 revisits, 136 visited cells and zero collisions. The 10,000-step endurance and real Mac measurements remain open.

A discarded optimization skipped predecessor updates on closed A* nodes. It changed an equal-length route, which later affected decisions. The regression case is in `tests/test_core_performance.py`.
