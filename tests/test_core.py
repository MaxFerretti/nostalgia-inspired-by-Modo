# SPDX-License-Identifier: GPL-3.0-or-later
"""Headless test. Run with: python tests/test_core.py (requires `pip install bpy`)."""
import math
import os
import sys
import tempfile
import shutil

import bpy
import addon_utils
from mathutils import Vector, Matrix

src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "nostalgia")
root = tempfile.mkdtemp()
addons_dir = os.path.join(root, "addons")
os.makedirs(addons_dir)
shutil.copytree(src, os.path.join(addons_dir, "nostalgia"))
sys.path.insert(0, addons_dir)

mod = addon_utils.enable("nostalgia", default_set=True, handle_error=None)
assert mod is not None, "enable failed"
ctx = bpy.context
prefs = ctx.preferences.addons["nostalgia"].preferences
prefs.modo_mode = True
print("modo mode on")

scene = ctx.scene
wp = scene.nostalgia_workplane
assert wp.mode == 'AUTO'

# Fresh mesh: cube rotated 30 deg around Z, moved
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()
bpy.ops.mesh.primitive_cube_add(size=2, location=(3, 0, 0), rotation=(0, 0, math.radians(30)))
cube = ctx.active_object

# Object mode align -> object matrix
bpy.ops.nostalgia.workplane_align_selection()
assert wp.mode == 'LOCKED'
assert (wp.get_matrix().translation - Vector((3, 0, 0))).length < 1e-5

# Edit mode: select +X face (local), expect normal = rotated X
bpy.ops.nostalgia.select_mode(mode='FACE')
assert ctx.mode == 'EDIT_MESH'
import bmesh
bm = bmesh.from_edit_mesh(cube.data)
for f in bm.faces:
    f.select_set(False)
target = max(bm.faces, key=lambda f: f.normal.x)
target.select_set(True)
bmesh.update_edit_mesh(cube.data)
bpy.ops.nostalgia.workplane_align_selection()
m = wp.get_matrix()
expected_n = Vector((math.cos(math.radians(30)), math.sin(math.radians(30)), 0))
print("normal", m.col[2].xyz, "origin", m.translation)
assert (m.col[2].xyz - expected_n).length < 1e-5
assert (m.translation - (Vector((3, 0, 0)) + expected_n)).length < 1e-5
assert abs(m.to_3x3().determinant() - 1.0) < 1e-5
assert (scene.cursor.location - m.translation).length < 1e-5, "cursor not synced"

# Vertex-fit (direct): tilted square
from nostalgia import workplane as W
pts=[Vector(p) for p in [(0,0,0),(1,0,1),(1,1,1),(0,1,0)]]
n,t=W._fit_plane(pts)
print("fit normal", n)
assert abs(abs(n.dot(Vector((-1,0,1)).normalized()))-1)<1e-6
bpy.ops.nostalgia.select_mode(mode='VERT')
# Cycle selection mode
bpy.ops.nostalgia.cycle_select_mode()
assert tuple(ctx.tool_settings.mesh_select_mode) == (False, True, False)

# Item mode
bpy.ops.nostalgia.select_mode(mode='ITEM')
assert ctx.mode == 'OBJECT'

# Transform workplane + add primitive resting on it
bpy.ops.nostalgia.workplane_reset()
assert wp.mode == 'AUTO'
bpy.ops.nostalgia.workplane_transform(axis='X', angle=math.radians(90), offset=0.0)
m = wp.get_matrix()
bpy.ops.nostalgia.add_primitive(primitive='CUBE', rest_on_plane=True)
new = ctx.active_object
exp = m @ Vector((0, 0, 1))
print("cube at", new.location, "expected", exp)
assert (new.location - exp).length < 1e-5
assert (new.matrix_world.to_3x3().normalized().col[2] - m.col[2].xyz).length < 1e-5

# Action centers
for key in ('AUTO', 'SELECTION', 'SELECTION_AUTO_AXIS', 'ELEMENT', 'LOCAL', 'ORIGIN', 'WORKPLANE'):
    bpy.ops.nostalgia.set_action_center(center=key)
    print(key, scene.tool_settings.transform_pivot_point,
          scene.transform_orientation_slots[0].type)

# SubD toggle
bpy.ops.object.select_all(action='DESELECT')
new.select_set(True)
ctx.view_layer.objects.active = new
bpy.ops.nostalgia.toggle_subd()
assert new.modifiers["SubD (Nostalgia)"].show_viewport
bpy.ops.nostalgia.toggle_subd()
assert not new.modifiers["SubD (Nostalgia)"].show_viewport

# Keymap table sanity: operators exist
from nostalgia import keymaps
for b in keymaps.BINDINGS:
    assert keymaps.resolve_idname(b) is not None, b.idname
print("registered keymap items:", len(keymaps._registered))
assert len(keymaps._registered) > 0

# Menus/panels icons: check icon names are valid
valid = set(bpy.types.UILayout.bl_rna.functions["prop"].parameters["icon"].enum_items.keys())
for icon in ['RESTRICT_SELECT_OFF', 'LOOP_BACK', 'VIEW_CAMERA', 'PIVOT_CURSOR', 'LOCKED', 'UNLOCKED',
             'DRIVER_ROTATIONAL_DIFFERENCE', 'GRID', 'MESH_CUBE', 'MESH_PLANE', 'MESH_CYLINDER',
             'MESH_UVSPHERE', 'MESH_ICOSPHERE', 'MESH_CONE', 'MESH_TORUS', 'PIVOT_MEDIAN',
             'ORIENTATION_NORMAL', 'ORIENTATION_GLOBAL', 'PIVOT_ACTIVE', 'PIVOT_INDIVIDUAL', 'WORLD',
             'VERTEXSEL', 'EDGESEL', 'FACESEL', 'OBJECT_DATA', 'MOD_SUBSURF', 'MOD_BEVEL',
             'CHECKBOX_HLT', 'CHECKBOX_DEHLT', 'INFO', 'KEYINGSET']:
    assert icon in valid, icon

prefs.modo_mode = False
addon_utils.disable("nostalgia")
print("ALL TESTS PASSED")
