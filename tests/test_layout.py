# SPDX-License-Identifier: GPL-3.0-or-later
"""Headless test. Run with: python tests/test_layout.py (requires `pip install bpy`).

The workspace build itself needs a Blender window and is tested by hand; this
checks everything around it.
"""
import os
import shutil
import sys
import tempfile

import bpy  # must come before addon_utils
import addon_utils

src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "nostalgia")
root = tempfile.mkdtemp()
addons_dir = os.path.join(root, "addons")
os.makedirs(addons_dir)
shutil.copytree(src, os.path.join(addons_dir, "nostalgia"))
sys.path.insert(0, addons_dir)
addon = addon_utils.enable("nostalgia", default_set=True, handle_error=None)
assert addon is not None

from nostalgia import hosts, layout  # noqa: E402
from bl_ui.space_toolsystem_common import ToolDef  # noqa: E402
from bl_ui.space_toolsystem_toolbar import VIEW3D_PT_tools_active  # noqa: E402

ctx = bpy.context

# ---- host trees: one per role, reused, survive as fake users
trees = {role: hosts.host_tree(role) for role in hosts.ROLES}
assert all(t.bl_idname == hosts.TREE_ID for t in trees.values())
assert hosts.host_tree('ITEMS') is trees['ITEMS']
assert trees['TOOLBOX'][hosts.ROLE_KEY] == 'TOOLBOX' and trees['TOOLBOX'].use_fake_user
print("host trees:", [t.name for t in trees.values()])

# ---- every toolbox action resolves to a real tool or operator
tool_ids = []


def walk(items):
    for item in items:
        if item is None:
            continue
        if isinstance(item, ToolDef):
            tool_ids.append(item.idname)
        elif isinstance(item, (tuple, list)):
            walk(item)
        elif callable(item):
            walk(item(ctx))


walk(VIEW3D_PT_tools_active._tools['EDIT_MESH'])
for key, action in hosts.ACTIONS.items():
    if action["kind"] == 'TOOL':
        assert action["target"] in tool_ids, (key, action["target"])
    else:
        assert hosts._resolve_operator(action["target"]) is not None, (key, action["target"])
print("toolbox actions:", len(hosts.ACTIONS), "all resolved")

# ---- icons
valid = set(bpy.types.UILayout.bl_rna.functions["prop"].parameters["icon"].enum_items.keys())
icons = [a["icon"] for a in hosts.ACTIONS.values() if not a["icon"].startswith("nst:")]
icons += [t[3] for t in hosts.RIGHT_TABS] + [t[3] for t in hosts.PROPERTY_TABS]
icons += ['WORKSPACE', 'FILE_REFRESH', 'TRASH', 'MESH_MONKEY']
bad = sorted({i for i in icons if i not in valid})
assert not bad, bad

# ---- running commands without a viewport falls back to the current context
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()
bpy.ops.mesh.primitive_cube_add()
cube = ctx.active_object
ok, message = hosts.run_action(ctx, 'SUBDIVIDE')
assert ok, message
assert ctx.mode == 'EDIT_MESH', "SUBDIVIDE should enter edit mode"
bpy.ops.object.mode_set(mode='OBJECT')
print("vertices after subdivide:", len(cube.data.vertices))
assert len(cube.data.vertices) > 8
ok, message = hosts.run_action(ctx, 'SEL_ITEM')
assert ok and ctx.mode == 'OBJECT'
ok, message = hosts.run_action(ctx, 'CUBE')
assert ok and len(ctx.scene.objects) == 2

# ---- layout plans are consistent: every SPLIT target is split later
for name, plan in layout.LAYOUTS:
    parts = {"ROOT"}
    for part, direction, factor, first, second in plan:
        assert part in parts, (name, part)
        assert direction in {'VERTICAL', 'HORIZONTAL'} and 0.0 < factor < 1.0
        for role in (first, second):
            if role.startswith("SPLIT:"):
                parts.add(role[6:])
            else:
                assert role in hosts.ROLES or role in {'VIEW_3D', 'UV'}, role
    steps = layout._make_layout_steps(name, plan)
    print(f"layout {name}: {len(steps)} steps")

# ---- the switch queues a build; switching off cancels it and goes back.
# (Timers do not run headless, so no step executes here.)
prefs = ctx.preferences.addons["nostalgia"].preferences
prefs.modo_mode = True
assert layout.is_building() and layout._builder.label == "enter"
assert layout.enter() is False, "a second enter must be ignored while building"
prefs.modo_mode = False
assert layout.is_building() and layout._builder.label == "remove", "remove (default) must replace enter"
layout.cancel()
assert not layout.is_building()
with open(layout.log_path(), encoding="utf-8") as handle:
    assert "cancelled" in handle.read()

# ---- the column watcher runs while the extension is on, and stops with it
from nostalgia import layout as _layout  # noqa: E402
assert bpy.app.timers.is_registered(_layout._watch_columns)
assert _layout.fit_columns(bpy.context.window_manager.windows[0]) >= 0
addon_utils.disable("nostalgia")
assert not bpy.app.timers.is_registered(_layout._watch_columns)
print("column watcher: OK")
print("LAYOUT TESTS PASSED")
