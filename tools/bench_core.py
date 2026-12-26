"""Small repeatable offline workloads. Run as python -m tools.bench_core."""
import statistics
import tempfile
import timeit
import tracemalloc
from pathlib import Path

from agent import autonomy, similarity, worlddata as W
from agent.foundation_protocol import atomic_json, read_json
from agent.navgrid import NavGrid


def main():
    grid = NavGrid(0,0,.5,96,96,bytearray([1]*96*96))
    for j in range(70):
        grid.walk[j*96+48] = 0
    phrases = [f"Bei der Mühle habe ich heute {i} neue Bäume entdeckt." for i in range(40)]
    rows = [dict(name="Erinnerung", index=i, values=[.25,.875,.125]*5) for i in range(500)]
    def measure(name, task, n):
        task()
        timings = timeit.repeat(task, repeat=5, number=n)
        tracemalloc.start()
        task()
        peak = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
        print(name, round(statistics.median(timings)*1000/n,3), "ms", peak, "peak bytes")

    measure("goal_stationary",lambda: autonomy.pick_goal(grid,16.,16.,set(),W.cell_of,set()),60)
    measure("goal_moving_10",lambda: [autonomy.pick_goal(grid,9+i,16.,set(),W.cell_of,set())
                                      for i in range(10)],5)
    measure("path_detour",lambda: grid.path(16.,16.,30.,16.),4)
    measure("claims_40",lambda: [similarity.compare_claims(phrases[0],x) for x in phrases],10)
    with tempfile.TemporaryDirectory() as d:
        path = Path(d)/"profile.json"
        measure("atomic_save",lambda: atomic_json(path,rows),8)
        assert read_json(path) == rows
        print("file_bytes",path.stat().st_size)


if __name__ == "__main__":
    main()
