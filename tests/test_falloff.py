# SPDX-License-Identifier: GPL-3.0-or-later
"""Headless test. Run with: python tests/test_falloff.py (requires `pip install bpy`)."""
import math
import os
import sys
import tempfile
import shutil

import bpy
import bmesh
import addon_utils
from mathutils import Vector

src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "nostalgia")
root = tempfile.mkdtemp()
addons_dir = os.path.join(root, "addons")
os.makedirs(addons_dir)
shutil.copytree(src, os.path.join(addons_dir, "nostalgia"))
sys.path.insert(0, addons_dir)
addon = addon_utils.enable("nostalgia", default_set=True, handle_error=None)
assert addon is not None

ctx = bpy.context
scene = ctx.scene
prefs = ctx.preferences.addons["nostalgia"].preferences
prefs.modo_mode = True
fs = scene.nostalgia_falloff

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()


def make_grid():
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=10, y_subdivisions=10, size=10)
    ob = ctx.active_object
    bpy.ops.object.mode_set(mode='EDIT')
    bm = bmesh.from_edit_mesh(ob.data)
    for v in bm.verts:
        v.select_set(False)
    bm.select_flush(False)
    bmesh.update_edit_mesh(ob.data)
    return ob


def zs(ob):
    bm = bmesh.from_edit_mesh(ob.data)
    return [(v.co.x, v.co.y, v.co.z) for v in bm.verts]


# ---------------- LINEAR, nothing selected -> whole mesh
ob = make_grid()
fs.fit_on_set = False
bpy.ops.nostalgia.set_falloff(type='LINEAR')
fs.linear_start = (-5, 0, 0)
fs.linear_end = (5, 0, 0)
fs.shape = 'LINEAR'
bpy.ops.nostalgia.falloff_transform(mode='MOVE', delta=(0, 0, 1))
err = max(abs(z - (1 - (x + 5) / 10)) for x, y, z in zs(ob))
print("linear max err", err)
assert err < 1e-5

# Auto size fits along longest axis
bpy.ops.ed.undo_push()
fs.fit_on_set = True
bpy.ops.nostalgia.set_falloff(type='LINEAR')
print("fit", tuple(fs.linear_start), tuple(fs.linear_end))
bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.delete()

# ---------------- RADIAL with smooth shape
ob = make_grid()
fs.fit_on_set = False
bpy.ops.nostalgia.set_falloff(type='RADIAL')
fs.radial_center = (0, 0, 0)
fs.radial_size = (5, 5, 5)
fs.shape = 'SMOOTH'
bpy.ops.nostalgia.falloff_transform(mode='MOVE', delta=(0, 0, 2))
err = 0.0
for x, y, z in zs(ob):
    d = min(1.0, math.hypot(x, y) / 5)
    t = 1 - d
    err = max(err, abs(z - 2 * t * t * (3 - 2 * t)))
print("radial max err", err)
assert err < 1e-5

# ---------------- RADIAL restricted to selection
bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.delete()
ob = make_grid()
bm = bmesh.from_edit_mesh(ob.data)
for v in bm.verts:
    v.select_set(v.co.x < 0)
bm.select_flush(True)
bmesh.update_edit_mesh(ob.data)
fs.shape = 'LINEAR'
bpy.ops.nostalgia.falloff_transform(mode='MOVE', delta=(0, 0, 1))
moved_right = [z for x, y, z in zs(ob) if x > 0.01 and abs(z) > 1e-6]
moved_left = [z for x, y, z in zs(ob) if x < -0.01 and abs(z) > 1e-6]
print("restricted: moved left", len(moved_left), "moved right", len(moved_right))
assert not moved_right and moved_left

# ---------------- SELECTION steps
bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.delete()
ob = make_grid()
bm = bmesh.from_edit_mesh(ob.data)
center = min(bm.verts, key=lambda v: v.co.length)
center.select_set(True)
bmesh.update_edit_mesh(ob.data)
bpy.ops.nostalgia.set_falloff(type='SELECTION')
fs.selection_steps = 2
bpy.ops.nostalgia.falloff_transform(mode='MOVE', delta=(0, 0, 3))
heights = sorted({round(z, 4) for x, y, z in zs(ob)}, reverse=True)
print("selection heights", heights)
assert heights == [3.0, 2.0, 1.0, 0.0]

# ---------------- OBJECT mode twist with linear
bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()
objs = []
for i in range(3):
    bpy.ops.mesh.primitive_cube_add(size=0.5, location=(i * 2, 0, 0))
    objs.append(ctx.active_object)
for o in objs:
    o.select_set(True)
bpy.ops.nostalgia.set_falloff(type='LINEAR')
fs.linear_start = (0, 0, 0)
fs.linear_end = (4, 0, 0)
bpy.ops.nostalgia.falloff_transform(mode='ROTATE', angle=math.radians(90), axis=(0, 0, 1),
                              pivot=(0, 0, 0), pivot_set=True)
angles = [round(math.degrees(o.matrix_world.to_euler().z), 3) for o in objs]
print("object twist angles", angles, [tuple(round(c, 3) for c in o.location) for o in objs])
assert angles == [90.0, 45.0, 0.0]

# scale factor weighting
bpy.ops.nostalgia.set_falloff(type='LINEAR')
fs.linear_start = (0, 0, 0)
fs.linear_end = (4, 0, 0)

# ---------------- ELEMENT -> proportional editing
bpy.ops.nostalgia.set_falloff(type='ELEMENT')
ts = scene.tool_settings
assert ts.use_proportional_edit and ts.use_proportional_connected
fs.shape = 'SMOOTH'
assert ts.proportional_edit_falloff == 'SMOOTH'
bpy.ops.nostalgia.set_falloff(type='NONE')
assert not ts.use_proportional_edit
print("element <-> proportional OK")

# Icons + keymaps
valid = set(bpy.types.UILayout.bl_rna.functions["prop"].parameters["icon"].enum_items.keys())
for icon in ['X', 'IPO_LINEAR', 'SPHERECURVE', 'PROP_CON', 'RESTRICT_SELECT_OFF',
             'MOUSE_LMB_DRAG', 'FULLSCREEN_ENTER', 'ARROW_LEFTRIGHT']:
    assert icon in valid, icon
from nostalgia import keymaps
for b in keymaps.BINDINGS:
    assert keymaps.resolve_idname(b) is not None, b.idname
print("keymap items", len(keymaps._registered))

prefs.modo_mode = False
addon_utils.disable("nostalgia")
print("FALLOFF TESTS PASSED")
