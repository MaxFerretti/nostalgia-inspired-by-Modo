# SPDX-License-Identifier: GPL-3.0-or-later
"""Headless test. Run with: python tests/test_handles.py (requires `pip install bpy`).

Gizmo dragging and the measurement overlay need a window and are tested by hand;
this checks tools, shortcuts, orientation, pivot and the transform behind the handles.
"""
import math
import os
import shutil
import sys
import tempfile

import bpy  # must come before addon_utils
import addon_utils
import bmesh
from mathutils import Matrix, Vector

src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "nostalgia")
root = tempfile.mkdtemp()
addons_dir = os.path.join(root, "addons")
os.makedirs(addons_dir)
shutil.copytree(src, os.path.join(addons_dir, "nostalgia"))
sys.path.insert(0, addons_dir)
addon = addon_utils.enable("nostalgia", default_set=True, handle_error=None)
assert addon is not None

from nostalgia import handles, keymaps  # noqa: E402
from bl_ui.space_toolsystem_common import ToolDef  # noqa: E402
from bl_ui.space_toolsystem_toolbar import VIEW3D_PT_tools_active  # noqa: E402

ctx = bpy.context
scene = ctx.scene
prefs = ctx.preferences.addons["nostalgia"].preferences


def tool_ids(mode):
    ids = []

    def walk(items):
        for item in items:
            if item is None:
                continue
            if isinstance(item, ToolDef):
                ids.append(item.idname)
            elif isinstance(item, (tuple, list)):
                walk(item)
            elif callable(item):
                walk(item(ctx))

    walk(VIEW3D_PT_tools_active._tools[mode])
    return ids


def active_tool():
    return ctx.workspace.tools.from_space_view3d_mode(ctx.mode, create=False).idname


# ---- the four tools exist in Object and Edit Mesh mode
for mode in handles.TOOL_MODES:
    ids = tool_ids(mode)
    for tool_id in handles.TOOL_IDS.values():
        assert tool_id in ids, (mode, tool_id)
print("tools registered:", sorted(handles.TOOL_IDS.values()))

# ---- W / E / R / T
bindings = {b.key: b for b in keymaps.BINDINGS if b.idname == "nostalgia.transform_tool"}
assert sorted(bindings) == ['E', 'R', 'T', 'W'], sorted(bindings)
assert bindings['T'].props["kind"] == 'TRANSFORM'

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()
bpy.ops.mesh.primitive_cube_add(size=2, location=(1, 2, 3))
cube = ctx.active_object
prefs.modo_mode = True

for kind, tool_id in handles.TOOL_IDS.items():
    bpy.ops.nostalgia.transform_tool(kind=kind)
    assert active_tool() == tool_id, (kind, active_tool())
print("W/E/R/T -> Nostalgia tools: OK")

# Element falloff keeps Blender's tools (Proportional Editing needs them)
bpy.ops.nostalgia.set_falloff(type='ELEMENT')
bpy.ops.nostalgia.transform_tool(kind='MOVE')
assert active_tool() == "builtin.move"
bpy.ops.nostalgia.set_falloff(type='NONE')
prefs.use_nostalgia_handles = False
bpy.ops.nostalgia.transform_tool(kind='ROTATE')
assert active_tool() == "builtin.rotate"
prefs.use_nostalgia_handles = True

# ---- gizmo group shows only with its tool and a selection
bpy.ops.nostalgia.transform_tool(kind='MOVE')
handles.invalidate()
assert handles.GIZMO_GROUPS[0].poll(ctx)
assert not handles.GIZMO_GROUPS[1].poll(ctx)
cube.select_set(False)
handles.invalidate()
assert not handles.GIZMO_GROUPS[0].poll(ctx)
cube.select_set(True)

# ---- orientation follows the active transform orientation
slot = scene.transform_orientation_slots[0]
cube.rotation_euler = (0, 0, math.radians(30))
ctx.view_layer.update()
slot.type = 'GLOBAL'
assert handles.orientation_matrix(ctx) == Matrix.Identity(3)
slot.type = 'LOCAL'
local = handles.orientation_matrix(ctx)
assert abs(local.col[0].y - math.sin(math.radians(30))) < 1e-5
slot.type = 'GLOBAL'
cube.rotation_euler = (0, 0, 0)
ctx.view_layer.update()

# ---- pivot: selection median, cached, invalidated
handles.invalidate()
assert (handles.selection_pivot(ctx) - Vector((1, 2, 3))).length < 1e-6
bpy.ops.object.mode_set(mode='EDIT')
bm = bmesh.from_edit_mesh(cube.data)
for v in bm.verts:
    v.select_set(v.co.x > 0)
bm.select_flush(True)
bmesh.update_edit_mesh(cube.data)
handles.invalidate()
pivot = handles.selection_pivot(ctx)
print("edit pivot:", tuple(round(c, 4) for c in pivot))
assert (pivot - Vector((2, 2, 3))).length < 1e-6

# ---- the transform behind the handles, no falloff: only the selection moves
before = [v.co.copy() for v in bm.verts]
bpy.ops.nostalgia.falloff_transform(mode='MOVE', delta=(0, 0, 1))
bm = bmesh.from_edit_mesh(cube.data)
for v, old in zip(bm.verts, before):
    moved = (v.co - old).length > 1e-6
    assert moved == (old.x > 0), (tuple(old), moved)

# ---- axial scale: stretch along X only
bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.mode_set(mode='EDIT')
bm = bmesh.from_edit_mesh(cube.data)
for v in bm.verts:
    v.select_set(True)
bmesh.update_edit_mesh(cube.data)
before = [v.co.copy() for v in bm.verts]
bpy.ops.nostalgia.falloff_transform(mode='SCALE', factor=2.0, axial=True, axis=(1, 0, 0),
                                    pivot=(1, 2, 3), pivot_set=True)
bm = bmesh.from_edit_mesh(cube.data)
for v, old in zip(bm.verts, before):
    assert abs(v.co.x - old.x * 2.0) < 1e-5 and abs(v.co.y - old.y) < 1e-5 and abs(v.co.z - old.z) < 1e-5
print("axial scale: OK")

# ---- object mode axial scale stretches the object along the axis
bpy.ops.object.mode_set(mode='OBJECT')
cube.scale = (1, 1, 1)
ctx.view_layer.update()
bpy.ops.nostalgia.falloff_transform(mode='SCALE', factor=3.0, axial=True, axis=(0, 1, 0),
                                    pivot=tuple(cube.location), pivot_set=True)
ctx.view_layer.update()
print("object scale after axial Y x3:", tuple(round(c, 4) for c in cube.matrix_world.to_scale()))
assert all(abs(a - b) < 1e-5 for a, b in zip(cube.matrix_world.to_scale(), (1, 3, 1)))

# ---- operator properties used by the gizmos
props = bpy.ops.nostalgia.falloff_transform.get_rna_type().properties
assert "constraint" in props and "release_confirm" in props

# ---- measurements: units and state
scene.unit_settings.system = 'METRIC'
print("units:", handles._units(ctx, 1.25), "|", handles._units(ctx, 0.004))
assert "m" in handles._units(ctx, 1.25)
handles.set_measure({"mode": 'MOVE'})
assert handles._measure is not None
handles.set_measure(None)

prefs.modo_mode = False
addon_utils.disable("nostalgia")
print("HANDLES TESTS PASSED")
