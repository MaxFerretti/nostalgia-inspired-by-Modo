# SPDX-License-Identifier: GPL-3.0-or-later
"""Headless test. Run with: python tests/test_session.py (requires `pip install bpy`).

Switching Nostalgia off must give back exactly what was there before.
"""
import math
import os
import shutil
import sys
import tempfile
import types

import bpy  # must come before addon_utils
import addon_utils
from mathutils import Matrix

src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "nostalgia")
root = tempfile.mkdtemp()
addons_dir = os.path.join(root, "addons")
os.makedirs(addons_dir)
shutil.copytree(src, os.path.join(addons_dir, "nostalgia"))
sys.path.insert(0, addons_dir)
addon = addon_utils.enable("nostalgia", default_set=True, handle_error=None)
assert addon is not None

from nostalgia import hosts, layout, session  # noqa: E402

ctx = bpy.context
scene = ctx.scene
prefs = ctx.preferences.addons["nostalgia"].preferences
prefs.use_modo_theme = False          # theme has its own test

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()
bpy.ops.mesh.primitive_cube_add(location=(2, 0, 0))

# ---- the user's own, unusual, setup
viewports = [a for w in ctx.window_manager.windows for a in w.screen.areas if a.type == 'VIEW_3D']
assert viewports, "headless Blender should still have a 3D viewport"
viewports[0].spaces.active.overlay.show_floor = False
viewports[0].spaces.active.overlay.show_axis_y = False
scene.cursor.matrix = Matrix.Translation((1, 2, 3)) @ Matrix.Rotation(math.radians(20), 4, 'Z')
ts = scene.tool_settings
ts.transform_pivot_point = 'INDIVIDUAL_ORIGINS'
ts.proportional_edit_falloff = 'SPHERE'
ts.proportional_size = 3.5
ts.use_proportional_edit = False
scene.transform_orientation_slots[0].type = 'LOCAL'
nodes_before = sorted(ng.name for ng in bpy.data.node_groups)
before = session._scene_state(scene)
overlays_before = session._overlay_state()

# ---- Nostalgia on, and use everything that changes Blender's state
prefs.modo_mode = True
assert session.has_snapshot(scene)
layout.cancel()                                          # no window loop here
bpy.ops.nostalgia.workplane_align_selection()            # moves the cursor, creates 'Workplane'
bpy.ops.nostalgia.set_action_center(center='WORKPLANE')  # pivot + orientation
bpy.ops.nostalgia.set_falloff(type='ELEMENT')            # proportional editing on
for role in hosts.ROLES:
    hosts.host_tree(role)                                # column hosts
bpy.ops.nostalgia.transform_tool(kind='SCALE')
bpy.ops.nostalgia.set_falloff(type='NONE')
bpy.ops.nostalgia.transform_tool(kind='MOVE')
assert ts.transform_pivot_point == 'CURSOR'
assert session._orientation_exists(scene)
assert not viewports[0].spaces.active.overlay.show_axis_x, "grid replaces the floor while on"

# turning it on again must not overwrite the real 'before'
assert session.capture(ctx) is False

# ---- Nostalgia off: run the remove steps by hand
prefs.modo_mode = False
for _ in range(20):
    builder = layout._builder
    if builder is None:
        break
    builder.tick()
assert not layout.is_building()

after = session._scene_state(scene)
assert after == before, (after, before)
assert session._overlay_state() == overlays_before
assert not session._orientation_exists(scene), "'Workplane' orientation must be deleted"
assert sorted(ng.name for ng in bpy.data.node_groups) == nodes_before, "host trees must be deleted"
assert not session.has_snapshot(scene), "snapshot must be cleared"
assert bpy.data.texts.get(session.LEGACY_LOG_TEXT) is None
with open(layout.log_path(), encoding="utf-8") as handle:
    log_text = handle.read()
assert "restore: exact" in log_text, log_text[-800:]
print("Nostalgia off restores exactly: OK")

# ---- the 'Workplane' orientation the USER had before is kept
window = ctx.window_manager.windows[0]
area = viewports[0]
region = next(r for r in area.regions if r.type == 'WINDOW')
with ctx.temp_override(window=window, area=area, region=region):
    bpy.ops.transform.create_orientation(name="Workplane", use_view=True, use=False, overwrite=True)
assert session._orientation_exists(scene)
prefs.modo_mode = True
layout.cancel()
prefs.modo_mode = False
for _ in range(20):
    if layout._builder is None:
        break
    layout._builder.tick()
assert session._orientation_exists(scene), "a pre-existing 'Workplane' orientation must survive"

# ---- Blender's Node Editor tabs are hidden in Nostalgia columns only
host_context = types.SimpleNamespace(space_data=types.SimpleNamespace(type='NODE_EDITOR', tree_type=hosts.TREE_ID))
patched = {cls.__name__: cls for cls, _orig, _re in hosts._patched}
for name in ("NODE_PT_active_tool", "NODE_PT_annotation", "NODE_PT_node_tree_properties"):
    assert name in patched, name
    assert patched[name].poll(host_context) is False, name
assert "poll" in bpy.types.NODE_PT_active_tool.__dict__
print("filtered Blender panels:", len(hosts._patched))

addon_utils.disable("nostalgia")
assert "poll" not in bpy.types.NODE_PT_active_tool.__dict__, "filter must be removed with the extension"
print("SESSION TESTS PASSED")
