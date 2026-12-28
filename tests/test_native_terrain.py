"""Native projection invariants independent of Blender and any user profile."""
import unittest
from unittest.mock import patch

from agent import act, geometry, native_map, native_terrain, worlddata as world
from agent.navgrid import NavGrid


class TerrainTests(unittest.TestCase):
    def test_first_link_cannot_skip_a_blocked_cell(self):
        grid = NavGrid(0,0,.5,10,2,bytearray([0,0]+[1]*8+[0]*10))
        cols = geometry.ColliderIndex([('box',.5,.75,-2.,2.)])
        with patch.dict(world.CITY,native_version=1), patch.object(world,'nav_grid',return_value=grid), \
                patch.object(world,'all_colliders',return_value=cols), patch.object(world,'in_bounds',return_value=True):
            state = act.CharState(.25,.25,0)
            result = act.apply_action(state,world.World(),dict(aktion='geh_zu',_ziel=(4.25,.25),dauer_s=2))
            self.assertTrue(result['collided'])
            self.assertEqual(state.x,.25)
            self.assertNotIn('path',result)

    def test_rounded_clearance(self):
        cols = geometry.ColliderIndex([('box',0,1,0,1)])
        self.assertFalse(geometry.swept_box_hit(-1,-.2,-.2,-.2,.22,cols))
        self.assertTrue(geometry.swept_box_hit(-1,-.1,-.1,-.1,.22,cols))

    def test_signed_elevation_no_legacy_sentinel(self):
        city = dict(bounds=[-2,-1,-3,-2], terrain=dict(step=1,mm=[[-60000,-60000],[-59900,-59900]]))
        self.assertAlmostEqual(native_terrain.ground(city,-1.5,-2.5),-59.95)
        city["terrain"]["mm"][1][1] = None
        with self.assertRaises(ValueError):
            native_terrain.ground(city,-1.5,-2.5)
        for pose in ([0,0], [0,0,float('nan')], ['0',1,1], None):
            self.assertFalse(native_map.valid_pose(city,pose))

    def test_coalesced_runs_and_fragmentation_limit(self):
        self.assertEqual(native_terrain.boxes([[1,1,0]]*400,-2,0,.5),[[-2,0,-1,200]])
        rows = [bytearray([1,0]*210),bytearray([0,1]*210)]*100
        with self.assertRaisesRegex(ValueError,'Sperrflächen'):
            native_terrain.boxes(rows,0,0,.5)
