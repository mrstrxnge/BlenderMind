"""Executed in Blender by test_native_blender. Only accepts a disposable synthetic fixture."""
from pathlib import Path
import sys
import time
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from agent import native, native_view
from types import SimpleNamespace
from mathutils import Vector

# Use Blender's actual RNA registration. Background mode cannot exercise a GPU window.
for cls in (native_view.BM_OT_Play, native_view.BM_OT_Version):
    bpy.utils.register_class(cls)
commands, messages = [], []
native_view._session = SimpleNamespace(chat=messages.append, command=commands.append)
player = SimpleNamespace(typing=False, text="", keys=set(), leaving=False, paused=False)
for key, char in [('RET',''),('B','b'),('RET',''),('W',''),('SPACE',''),('SPACE',''),('B','')]:
    event = SimpleNamespace(type=key, value='PRESS', unicode=char, is_repeat=False)
    native_view.BM_OT_Play.modal(player, None, event)
assert commands == ['pause','resume','edit'] and messages == ['b']
player.leaving = False
event.type = 'X'
native_view.BM_OT_Play.modal(player, None, event)
assert commands[-1] == "stop"
assert not player.keys
player.leaving = False
for key in ('LEFTMOUSE','RET','ESC'):
    event.type = key
    native_view.BM_OT_Play.modal(player,None,event)
assert not player.typing and not player.look and not player.leaving and messages == ['b']
for key in ('LEFTMOUSE','W','WINDOW_DEACTIVATE'):
    event.type = key
    native_view.BM_OT_Play.modal(player,None,event)
assert not player.keys and not player.look
event.type = 'ESC'
native_view.BM_OT_Play.modal(player,None,event)
assert player.leaving and commands[-1] == "edit"
pos = Vector((0,0,0))
native_view.move(pos,{"W"},0,.1)
assert abs(pos.y-.4) < .001
assert native_view.png(1,1,bytes(4)).startswith(b'\x89PNG')
native_view._session = None
from agent.native_link import read

args = native.options(sys.argv[sys.argv.index('--')+1:])
session = native.Session(args)
try:
    native.Session(args)
except BlockingIOError:
    pass
else:
    raise AssertionError("Same map/profile opened twice")
scene = session.scene
assert scene is bpy.context.scene and not bpy.data.filepath
assert set(scene.objects.keys()) == {'Floor','Hidden','Wall','Area'}
wall = scene.objects['Wall']
assert wall.active_material.name == 'Brick' and wall.modifiers['Bevel']
assert scene.objects['Hidden'].hide_viewport and scene.objects['Hidden'].hide_render
assert scene.objects['Area'].data.energy == 700
hits = native.maps.sight(scene,(0,0,0),0)
assert len(hits) == 1 and 2.7 < hits[0]['distance'] < 3.2 and hits[0]['name'] == "Oberfläche", hits
assert not native.maps.sight(scene,(0,0,180),0)
session.start()
old = session.revision
assert not native.maps.valid_pose(session.city, (0,3,0))
deadline = time.monotonic()+90
try:
    while True:
        assert session.poll(native.background_frame) is None
        if session.status['y'] > .04:
            session.command('pause')
            break
        assert time.monotonic() < deadline
        time.sleep(.01)
    time.sleep(.18)
    session.poll(native.background_frame)
    pose = session.status['y']
    assert 0 < pose < 3.6, pose
    session.command("edit")
    assert session.worker.wait(timeout=20) == 0
    saved = read(session.mind / "world.json")
    assert abs(saved["y"]-pose) < .002
    assert saved["tick"] == 0 and read(session.run/"meta.json")["ticks_dieser_lauf"] == 0
    assert not (session.run / 'log.jsonl').read_text()
    assert scene is bpy.context.scene and scene.camera is None and not bpy.data.cameras
    # Never reinterpret a checkpoint in different units or silently drop it
    # onto a different elevation after editing.
    floor = scene.objects["Floor"]
    floor.location.z = -2.
    try:
        session.start()
    except ValueError as exc:
        assert "Boden" in str(exc), exc
    else:
        raise AssertionError("Resumed on a different level")
    floor.location.z = 0.
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 2.
    try:
        session.start()
    except ValueError as exc:
        assert "Maßstab" in str(exc), exc
    else:
        raise AssertionError("Reinterpreted old coordinates")
    scene.unit_settings.scale_length = 1.
    assert read(session.mind / "world.json") == saved
    wall.location.y = saved['y']
    try:
        session.start()
    except ValueError:
        pass
    else:
        raise AssertionError("Blocked pose was silently relocated")
    wall.location.x = 4
    session.start()
    assert session.revision != old and session.status['y'] == saved['y']
    assert native.maps.valid_pose(session.city, (0,3,0))
    assert not native.maps.valid_pose(session.city, (4,pose,0))
    while not (session.run / 'request.json').exists():
        assert session.worker.poll() is None and time.monotonic() < deadline
        time.sleep(.02)
    session.command("edit")
    assert session.worker.wait(timeout=15) == 0
    assert not (session.run / 'log.jsonl').read_text()
    try:
        native.maps.save_version(args.map, False)
    except ValueError:
        pass
    else:
        raise AssertionError("Unconfirmed save")
    version = native.maps.save_version(args.map, True)
    assert not bpy.data.filepath and version != args.map
    # Copy is an export. Continue playing the edited untitled map in the same profile.
    profile = session.mind
    session.start()
    assert session.mind == profile and session.status['y'] == saved['y']
    assert not native.maps.valid_pose(session.city, (4,pose,0))
    session.command("edit")
    assert session.worker.wait(timeout=15) == 0
    assert not (session.run / 'log.jsonl').read_text()
    other = native.Session(SimpleNamespace(**{**vars(args), "map": version}))
    assert other.home != session.home and not (other.mind/"world.json").exists()
    scene = other.scene
    assert scene.objects["Wall"].location.x == 4 and len(scene.objects) == 4
    assert scene.objects["Hidden"].hide_render and scene.objects["Wall"].active_material.name == "Brick"
    print("ROUNDTRIP_OK")
finally:
    if session.worker and session.worker.poll() is None:
        session.command("edit")
