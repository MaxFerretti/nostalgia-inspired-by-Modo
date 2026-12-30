# SPDX-License-Identifier: GPL-3.0-or-later
"""Headless test. Run with: python tests/test_bevel.py (requires `pip install bpy`).

Handle dragging needs a window and is tested by hand; this checks the bevel
itself, its live sessions, the tool and the views pie.
"""
import os
import shutil
import sys
import tempfile

import bpy  # must come before addon_utils
import addon_utils
import bmesh
import numpy as np

src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "nostalgia")
root = tempfile.mkdtemp()
addons_dir = os.path.join(root, "addons")
os.makedirs(addons_dir)
shutil.copytree(src, os.path.join(addons_dir, "nostalgia"))
sys.path.insert(0, addons_dir)
addon = addon_utils.enable("nostalgia", default_set=True, handle_error=None)
assert addon is not None

from nostalgia import bevel, handles, keymaps  # noqa: E402
from bl_ui.space_toolsystem_common import ToolDef  # noqa: E402
from bl_ui.space_toolsystem_toolbar import VIEW3D_PT_tools_active  # noqa: E402

ctx = bpy.context
scene = ctx.scene
prefs = ctx.preferences.addons["nostalgia"].preferences
prefs.modo_mode = True


def fresh_cube():
    if ctx.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()
    bevel.clear_sessions()
    bpy.ops.mesh.primitive_cube_add(size=2)
    ob = ctx.active_object
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_mode(type='FACE')
    return ob


def select_faces(ob, predicate):
    bm = bmesh.from_edit_mesh(ob.data)
    for face in bm.faces:
        face.select_set(predicate(face))
    bm.select_flush_mode()
    bmesh.update_edit_mesh(ob.data)


def reference(ob_mesh_before, face_test, inset, shift, group):
    """What Blender's own inset gives, for comparison."""
    bm = bmesh.new()
    bm.from_mesh(ob_mesh_before)
    faces = [f for f in bm.faces if face_test(f)]
    if group:
        bmesh.ops.inset_region(bm, faces=faces, thickness=inset, depth=shift, use_even_offset=True)
    else:
        bmesh.ops.inset_individual(bm, faces=faces, thickness=inset, depth=shift, use_even_offset=True)
    result = np.array([v.co[:] for v in bm.verts])
    bm.free()
    return result


def positions(ob):
    bm = bmesh.from_edit_mesh(ob.data)
    return np.array([v.co[:] for v in bm.verts])


top = lambda f: f.normal.z > 0.9          # noqa: E731
top_and_front = lambda f: f.normal.z > 0.9 or f.normal.y < -0.9   # noqa: E731

# ---- bevel matches Blender's inset exactly
ob = fresh_cube()
select_faces(ob, top)
bpy.ops.object.mode_set(mode='OBJECT')
before_mesh = ob.data.copy()
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.nostalgia.bevel_drag(inset=0.2, shift=0.5)
expected = reference(before_mesh, top, 0.2, 0.5, True)
assert positions(ob).shape == expected.shape
assert np.abs(positions(ob) - expected).max() < 1e-5
bm = bmesh.from_edit_mesh(ob.data)
selected = [f for f in bm.faces if f.select]
assert len(selected) == 1 and abs(selected[0].calc_center_median().z - 1.5) < 1e-5, "inner polygon stays selected"
print("bevel = Blender inset: OK, vertices", len(bm.verts))

# ---- the next drag keeps adjusting the SAME bevel (no new geometry)
bpy.ops.nostalgia.bevel_drag(inset=0.1, shift=-0.25)
assert len(bmesh.from_edit_mesh(ob.data).verts) == 12
session, values = bevel.find_session(ob)
assert session is not None and abs(values[0] - 0.1) < 1e-6 and abs(values[1] + 0.25) < 1e-6
assert np.abs(positions(ob) - reference(before_mesh, top, 0.1, -0.25, True)).max() < 1e-5
print("second drag continues the same bevel: OK")

# ---- tool header values edit the bevel live
scene.nostalgia_bevel.shift = 0.75
assert abs(bevel.find_session(ob)[1][1] - 0.75) < 1e-6
assert np.abs(positions(ob) - reference(before_mesh, top, 0.1, 0.75, True)).max() < 1e-5

# ---- normals follow the moved geometry (no black side polygons)
bm = bmesh.from_edit_mesh(ob.data)
for face in bm.faces:
    stored = face.normal.copy()
    assert stored.length > 0.5, "every polygon has a normal"
    face.normal_update()
    assert (face.normal - stored).length < 1e-5, "stored normal is up to date"
print("normals updated after the drag: OK")

# ---- negative inset grows the polygons outward
scene.nostalgia_bevel.inset = -0.3
assert abs(bevel.find_session(ob)[1][0] + 0.3) < 1e-6
assert np.abs(positions(ob) - reference(before_mesh, top, -0.3, 0.75, True)).max() < 1e-5
scene.nostalgia_bevel.inset = 0.1
print("negative inset: OK")

# ---- selecting other polygons starts a new bevel on them
bm = bmesh.from_edit_mesh(ob.data)
side = max(bm.faces, key=lambda f: f.normal.x)
select_faces(ob, lambda f: f.index == side.index)
assert bevel.find_session(ob)[0] is None, "the old bevel must not capture the new selection"
count = len(bmesh.from_edit_mesh(ob.data).verts)
bpy.ops.nostalgia.bevel_drag(inset=0.1, shift=0.2)
assert len(bmesh.from_edit_mesh(ob.data).verts) == count + 4
session, values = bevel.find_session(ob)
assert session.face_indices == [side.index]
select_faces(ob, top)   # back to the cube top for the next checks
print("new selection -> new bevel: OK")

# ---- Shift: bevel again on top of the result (extrude the same polygon several times)
ob = fresh_cube()
select_faces(ob, top)
bpy.ops.nostalgia.bevel_drag(inset=0.0, shift=0.5)
count_one = len(bmesh.from_edit_mesh(ob.data).verts)
bpy.ops.nostalgia.bevel_drag(inset=0.0, shift=0.5)            # no Shift: same bevel adjusted
assert len(bmesh.from_edit_mesh(ob.data).verts) == count_one
bpy.ops.nostalgia.bevel_drag(inset=0.0, shift=0.5, new_bevel=True)
bm = bmesh.from_edit_mesh(ob.data)
assert len(bm.verts) == count_one + 4, "a second extrusion adds a new ring"
top_z = max(v.co.z for v in bm.verts)
assert abs(top_z - 2.0) < 1e-5, f"two 0.5 extrusions on a z=1 face reach z=2, got {top_z}"
session, values = bevel.find_session(ob)
assert abs(values[1] - 0.5) < 1e-6
print("Shift + drag bevels again: OK")

# ---- positive inset shrinks, negative grows (same polygon)
ob = fresh_cube()
select_faces(ob, top)
bpy.ops.nostalgia.bevel_drag(inset=0.25, shift=0.0)
bm = bmesh.from_edit_mesh(ob.data)
inner = [f for f in bm.faces if f.select][0]
assert abs(inner.calc_area() - 1.5 ** 2) < 1e-5, inner.calc_area()
scene.nostalgia_bevel.inset = -0.25
inner = [f for f in bmesh.from_edit_mesh(ob.data).faces if f.select][0]
assert abs(inner.calc_area() - 2.5 ** 2) < 1e-5, inner.calc_area()
print("inset shrinks / negative inset grows: OK")

# ---- changed topology: a new bevel starts
bpy.ops.mesh.subdivide()
assert bevel.find_session(ob)[0] is None
select_faces(ob, top)
count = len(bmesh.from_edit_mesh(ob.data).verts)
bpy.ops.nostalgia.bevel_drag(inset=0.05, shift=0.1)
assert len(bmesh.from_edit_mesh(ob.data).verts) > count
print("new topology -> new bevel: OK")

# ---- group off: each polygon on its own
ob = fresh_cube()
select_faces(ob, top_and_front)
bpy.ops.object.mode_set(mode='OBJECT')
before_mesh = ob.data.copy()
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.nostalgia.bevel_drag(inset=0.15, shift=0.2, group=False)
assert np.abs(positions(ob) - reference(before_mesh, top_and_front, 0.15, 0.2, False)).max() < 1e-5
grouped = reference(before_mesh, top_and_front, 0.15, 0.2, True)
assert positions(ob).shape != grouped.shape, "individual and grouped bevels differ in topology"
print("individual polygons: OK")

# ---- a new bevel that ends at zero leaves the mesh untouched
ob = fresh_cube()
select_faces(ob, top)
entries = bevel.start_sessions(ctx, True)
assert len(bmesh.from_edit_mesh(ob.data).verts) == 12
entries[0][1].restore_original(ob)
assert len(bmesh.from_edit_mesh(ob.data).verts) == 8
print("zero bevel discarded: OK")

# ---- tool, B, handles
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


walk(VIEW3D_PT_tools_active._tools['EDIT_MESH'])
assert bevel.TOOL_ID in ids
select_faces(ob, top)
bpy.ops.nostalgia.context_bevel('INVOKE_DEFAULT')        # B in polygon mode
assert ctx.workspace.tools.from_space_view3d_mode('EDIT_MESH', create=False).idname == bevel.TOOL_ID
bevel.invalidate()
assert bevel.NST_GGT_polygon_bevel.poll(ctx)
center, normal, tangent = bevel.selection_frame(ctx)
assert abs(normal.z - 1.0) < 1e-6 and abs(normal.dot(tangent)) < 1e-6
props = bpy.ops.nostalgia.bevel_drag.get_rna_type().properties
assert "release_confirm" in props and "handle" in props

# ---- views pie
assert bpy.types.NST_MT_pie_views.bl_label == "Views"
pie = [b for b in keymaps.BINDINGS if b.props.get("name") == "NST_MT_pie_views"]
assert pie and pie[0].key == 'SPACE' and pie[0].mods.get("ctrl")
assert "view_workplane" in dir(bpy.ops.nostalgia)
valid = set(bpy.types.UILayout.bl_rna.functions["prop"].parameters["icon"].enum_items.keys())
for icon in ('AXIS_SIDE', 'AXIS_TOP', 'AXIS_FRONT', 'CAMERA_DATA', 'VIEW_PERSPECTIVE'):
    assert icon in valid, icon

bpy.ops.object.mode_set(mode='OBJECT')
prefs.modo_mode = False
addon_utils.disable("nostalgia")
print("BEVEL TESTS PASSED")
