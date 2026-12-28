"""Collision and cancellation invariants. No Blender, model or production data."""
from contextlib import ExitStack
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

from agent import act, geometry as G, native_link, worlddata as W


class ItemTests(unittest.TestCase):
    def test_carry_radius_navigation_and_released_obstacle(self):
        with ExitStack() as stack:
            for name in ("CHAR_RADIUS","_NAV","_INDEX","_INDEX_SOURCE","BLOCKERS","BOUNDS","CITY"):
                stack.enter_context(patch.object(W,name,getattr(W,name)))
            W.BOUNDS = (-5,5,-5,5)
            W._NAV = None
            W.BLOCKERS = ((-2,2,2,2.2),(-.07,.83,.07,.97))
            state = dict(held=None,locations={"a":[0,.90]},layout="fixture")
            W.CITY = dict(native_version=1,item_state=state,item_base=1,blockers=list(W.BLOCKERS))
            grid = W.nav_grid()
            self.assertTrue(G.circle_blocked(0,.9,.22,W.all_colliders()))
            W.update_native_items(dict(state,held="a"),[],"up")
            self.assertEqual(W.CHAR_RADIUS,.65)
            self.assertFalse(G.circle_blocked(0,.9,.65,W.all_colliders()))
            self.assertIsNot(grid,W.nav_grid())
            char = act.CharState(0,0,0)
            attempt = act.apply_action(char,W.World(),dict(aktion="gehen",dauer_s=2))
            self.assertTrue(attempt["collided"])
            self.assertLessEqual(char.y,1.351)
            with self.assertRaises(ValueError):
                W.update_native_items(dict(state,layout="old"),[],"down")
            self.assertEqual(W.CHAR_RADIUS,.65)
            W.update_native_items(dict(state,locations={"a":[1,0]}),[[.93,-.07,1.07,.07]],"down")
            self.assertEqual(W.CHAR_RADIUS,.22)
            self.assertTrue(G.circle_blocked(1,0,.22,W.all_colliders()))
            self.assertFalse(G.circle_blocked(0,.9,.22,W.all_colliders()))

    def test_expired_command_or_unmatched_pose_never_requests_effect(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            link = native_link.Link(root,dict(native_version=1,revision="r"),"r",os.getppid())
            for cmd,rev,y,t in (("edit","r",0,4),("stop","r",0,4),("pause","r",0,4),
                                ("","r",1,4),("","r",0,-1),("","old",0,4)):
                (root/"CONTROL").write_text(cmd)
                link.frame_token = dict(revision=rev,pose=[0,y,0])
                self.assertIsNone(link.interact(act.CharState(0,0,0),time.time()+t))
                self.assertFalse((root/"interaction.json").exists())
                self.assertIsNone(link.frame_token)
