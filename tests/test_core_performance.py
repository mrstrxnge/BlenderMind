"""Semantic safeguards for performance changes. No machine-specific timing limits."""
import math
import random
import tempfile
import unittest
from pathlib import Path

from agent import autonomy, geometry
from agent.foundation_protocol import atomic_json, read_json
from agent.navgrid import NavGrid
from agent.worlddata import cell_of


class CorePerformanceTests(unittest.TestCase):
    def test_goal_cache_rechecks_walkability_visits_and_exclusions(self):
        def new():
            return NavGrid(0,0,.5,40,40,bytearray([1]*1600))
        grid = new()
        def choose(nav, visited=(), excluded=()):
            return autonomy.pick_goal(nav,10.,10.,visited,cell_of,excluded)
        initial = choose(grid)
        cell = cell_of(*initial[:2])
        for v,e in (({cell},set()),(set(),{cell})):
            self.assertEqual(choose(grid,v,e),choose(new(),v,e))
            self.assertNotEqual(cell_of(*choose(grid,v,e)[:2]),cell)
        i,j = grid.ij(*initial[:2])
        grid.walk[j*grid.w+i] = 0
        reference = new()
        reference.walk[:] = grid.walk
        self.assertEqual(choose(grid),choose(reference))
        self.assertNotEqual(initial,choose(grid))
        self.assertEqual(choose(new()),initial)

    def test_padded_bucket_matches_full_scan(self):
        rng = random.Random(305)
        cols = [("box",-3,1,-1,2),("circle",2,3,.9),("box",3,6,0,2)]
        indexed = geometry.ColliderIndex(cols)
        for radius in (0., .22, .35, 1.5, 2.):
            for _ in range(500):
                x,y = rng.uniform(-6,8),rng.uniform(-5,7)
                self.assertEqual(geometry.circle_blocked(x,y,radius,cols),
                                 geometry.circle_blocked(x,y,radius,indexed))

    def test_blocked_corner_and_budget(self):
        grid = NavGrid(0,0,1,3,3,bytearray([1]*9))
        grid.walk[1] = 0
        path = grid.path(.5,.5,2.5,2.5)
        self.assertIn((.5,1.5),path)
        self.assertIsNone(grid.path(.5,.5,2.5,2.5,max_nodes=1))
        grid.walk[3] = 0
        self.assertIsNone(grid.path(.5,.5,2.5,2.5))

    def test_failed_json_write_preserves_previous_profile(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/"profile.json"
            atomic_json(path,{"name":"Mühle"})
            with self.assertRaises(ValueError):
                atomic_json(path,{"test":math.nan})
            self.assertEqual(read_json(path),{"name":"Mühle"})
            self.assertEqual(list(path.parent.iterdir()),[path])

    def test_equal_length_detours_preserve_route(self):
        # Skipping all closed neighbors changes predecessor updates at float ties.
        cells = bytearray([1]*81)
        for i in (38,40,52,59,65,67):
            cells[i] = 0
        path = NavGrid(0,0,1,9,9,cells).path(.5,.5,8.5,8.5)
        self.assertEqual(path[3],(2.5,1.5))
