# SPDX-License-Identifier: GPL-3.0-or-later
"""Headless test. Run with: python tests/test_itemlist.py (requires `pip install bpy`)."""
import math
import os
import shutil
import sys
import tempfile

import bpy  # must come before addon_utils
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

from nostalgia import itemlist  # noqa: E402

ctx = bpy.context
scene = ctx.scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()


def add(kind, name, location):
    if kind == 'MESH':
        bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    elif kind == 'LIGHT':
        bpy.ops.object.light_add(type='POINT', location=location)
    else:
        bpy.ops.object.camera_add(location=location)
    ob = ctx.active_object
    ob.name = name
    return ob


a = add('MESH', "Alpha", (1, 0, 0))
b = add('MESH', "Beta", (3, 2, 0))
b.rotation_euler = (0, 0, math.radians(45))
light = add('LIGHT', "Key Light", (0, 0, 5))
cam = add('CAMERA', "Camera", (0, -8, 2))
ctx.view_layer.update()
world_b = b.matrix_world.copy()


def rows(search="", types=None):
    result = itemlist.compute_rows(scene.objects, search, types)
    names = [scene.objects[i].name for i in result.order]
    visible = [scene.objects[i].name for i in result.order if result.visible[i]]
    return names, visible, result


# ---- group A + B
for ob in scene.objects:
    ob.select_set(ob in (a, b))
ctx.view_layer.objects.active = a
bpy.ops.nostalgia.item_group(group_name="Props")
group = ctx.active_object
ctx.view_layer.update()
assert itemlist.is_group(group) and group.name == "Props"
assert a.parent == group and b.parent == group
assert (group.matrix_world.translation - Vector((2, 1, 0))).length < 1e-6
assert all(abs(x - y) < 1e-5 for r1, r2 in zip(b.matrix_world, world_b) for x, y in zip(r1, r2)), "B moved"
names, visible, result = rows()
print("tree:", names)
assert names.index("Props") < names.index("Alpha") < names.index("Beta")
assert result.info[a.as_pointer()][0] == 1 and result.info[group.as_pointer()][1] is True
assert itemlist.object_icon(group) == 'FILE_FOLDER'

# ---- collapse hides children
group.nostalgia_expanded = False
_n, visible, _r = rows()
assert "Alpha" not in visible and "Props" in visible
group.nostalgia_expanded = True

# ---- search keeps ancestors visible, marks them unmatched
_n, visible, result = rows("bet")
print("search 'bet':", visible)
assert visible == ["Props", "Beta"]
assert result.info[group.as_pointer()][2] is False and result.info[b.as_pointer()][2] is True

# ---- type filter: cameras only
_n, visible, _r = rows("", {'CAMERA'})
assert visible == ["Camera"], visible
_n, visible, _r = rows("", {'MESH'})
assert visible == ["Props", "Alpha", "Beta"], visible

# ---- sibling order
ctx.view_layer.objects.active = b
bpy.ops.nostalgia.item_move(direction='UP')
names, _v, _r = rows()
assert names.index("Beta") < names.index("Alpha"), names
bpy.ops.nostalgia.item_move(direction='DOWN')

# ---- parent / unparent keep world transform
for ob in scene.objects:
    ob.select_set(ob in (light, cam))
ctx.view_layer.objects.active = cam
light_world = light.matrix_world.copy()
bpy.ops.nostalgia.item_parent()
ctx.view_layer.update()
assert light.parent == cam
assert (light.matrix_world.translation - light_world.translation).length < 1e-5
for ob in scene.objects:
    ob.select_set(ob is light)
bpy.ops.nostalgia.item_unparent()
ctx.view_layer.update()
assert light.parent is None
assert (light.matrix_world.translation - light_world.translation).length < 1e-5

# ---- parenting loop is refused
for ob in scene.objects:
    ob.select_set(ob in (group, a))
ctx.view_layer.objects.active = a
bpy.ops.nostalgia.item_parent()
assert group.parent is None and a.parent == group

# ---- visibility column (get/set property, drag-toggleable)
a.nostalgia_visible = False
assert a.hide_get() is True
a.nostalgia_visible = True
assert a.hide_get() is False

# ---- Modo selection
names, visible, _r = rows()
itemlist._visible_order[:] = visible
itemlist.select_item(ctx, cam, 'SET')
assert [o.name for o in ctx.selected_objects] == ["Camera"]
itemlist.select_item(ctx, light, 'TOGGLE')
assert set(o.name for o in ctx.selected_objects) == {"Camera", "Key Light"}
itemlist.select_item(ctx, group, 'SET')
itemlist.select_item(ctx, b, 'RANGE')
print("range:", sorted(o.name for o in ctx.selected_objects), "order:", visible)
assert {"Props", "Alpha", "Beta"} <= set(o.name for o in ctx.selected_objects)
assert scene.nostalgia_item_index == scene.objects.find("Beta")

# clicking a row (index change) selects that item
scene.nostalgia_item_index = scene.objects.find("Camera")
assert [o.name for o in ctx.selected_objects] == ["Camera"]

# ---- ungroup keeps children in place
for ob in scene.objects:
    ob.select_set(ob is group)
ctx.view_layer.objects.active = group
bpy.ops.nostalgia.item_ungroup()
ctx.view_layer.update()
assert "Props" not in scene.objects
assert a.parent is None and b.parent is None
assert all(abs(x - y) < 1e-5 for r1, r2 in zip(b.matrix_world, world_b) for x, y in zip(r1, r2)), "B moved"

# ---- icons used by the panel exist
valid = set(bpy.types.UILayout.bl_rna.functions["prop"].parameters["icon"].enum_items.keys())
for icon in ['NEWFOLDER', 'FILE_FOLDER', 'LINKED', 'UNLINKED', 'TRIA_UP', 'TRIA_DOWN', 'VIEWZOOM',
             'DISCLOSURE_TRI_DOWN', 'DISCLOSURE_TRI_RIGHT', 'BLANK1', 'HIDE_OFF', 'HIDE_ON',
             'OUTLINER_OB_MESH', 'OUTLINER_OB_LIGHT', 'OUTLINER_OB_CAMERA', 'OUTLINER_OB_EMPTY',
             'OUTLINER_OB_CURVE', 'OBJECT_DATA']:
    assert icon in valid, icon
missing = [i for i in itemlist._TYPE_ICONS.values() if i not in valid]
print("type icons missing in this Blender (fallback used):", missing)

addon_utils.disable("nostalgia")
print("ITEM LIST TESTS PASSED")
