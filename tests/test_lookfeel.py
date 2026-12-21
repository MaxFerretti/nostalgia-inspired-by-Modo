# SPDX-License-Identifier: GPL-3.0-or-later
"""Headless test. Run with: python tests/test_lookfeel.py (requires `pip install bpy`)."""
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

from nostalgia import hosts, icons, theme, ui  # noqa: E402

ctx = bpy.context
prefs_theme = ctx.preferences.themes[0]

# ---- icons: every PNG is loaded and every referenced custom icon exists
loaded = icons.names()
print("icons:", loaded)
assert len(loaded) >= 9
referenced = {c[2] for c in ui.WORKPLANE_COMMANDS + ui.WORKPLANE_ROTATIONS}
referenced |= {"workplane", "wp_offset", "wp_grid"}
referenced |= {a["icon"][4:] for a in hosts.ACTIONS.values() if a["icon"].startswith("nst:")}
missing = sorted(referenced - set(loaded))
assert not missing, missing

# ---- builtin icons used by the toolbox exist in this Blender
valid = set(bpy.types.UILayout.bl_rna.functions["prop"].parameters["icon"].enum_items.keys())
bad = sorted({a["icon"] for a in hosts.ACTIONS.values() if not a["icon"].startswith("nst:")} - valid)
bad += [i for i in ('LOOP_BACK', 'COLOR', 'MESH_CUBE') if i not in valid]
assert not bad, bad

# ---- toolbox: one panel per (tab, group), Modo tab order
tabs = []
for panel in hosts.TOOLBOX_PANELS:
    if panel.bl_category not in tabs:
        tabs.append(panel.bl_category)
print("toolbox tabs:", tabs)
assert tabs == ["Basic", "Mesh Edit", "Vertex", "Edge", "Polygon", "Deform"]
assert hosts.NST_PT_toolbox_falloff.bl_category == "Deform"
print("toolbox commands:", len(hosts.ACTIONS))

# ---- theme follows Nostalgia Mode
import nostalgia  # noqa: E402

prefs = ctx.preferences.addons["nostalgia"].preferences
if theme.has_backup():
    os.remove(theme.backup_path())


def snapshot():
    ui_theme = prefs_theme.user_interface
    return (tuple(round(c, 5) for c in ui_theme.wcol_regular.inner),
            prefs_theme.view_3d.space.gradients.background_type,
            round(ui_theme.wcol_regular.roundness, 5))


def is_modo_theme():
    return prefs_theme.view_3d.space.gradients.background_type == 'LINEAR' and \
        abs(prefs_theme.user_interface.wcol_regular.roundness - theme.ROUNDNESS) < 1e-6


# The user's own theme: change something so it is not Blender's default.
prefs_theme.user_interface.wcol_regular.inner = (0.5, 0.1, 0.1, 1.0)
users_theme = snapshot()

prefs.modo_mode = True
assert is_modo_theme() and theme.has_backup()
assert all(abs(a - b) < 1e-3 for a, b in zip(prefs_theme.user_interface.wcol_regular.inner, theme.WIDGET))
changed, skipped = theme.apply_theme(ctx)          # applying again must not touch the backup
print("theme values:", changed, "not in this Blender:", skipped)
assert changed > 150 and not skipped

# Off: exactly the user's theme, backup gone.
prefs.modo_mode = False
assert snapshot() == users_theme, (snapshot(), users_theme)
assert not theme.has_backup()

# Panels follow the switch (the main panel with the switch is always there).
from nostalgia import itemlist  # noqa: E402
assert not ui.NST_PT_workplane.poll(ctx) and not itemlist.NST_PT_item_list.poll(ctx)
assert ui.NST_PT_main.poll(ctx) if hasattr(ui.NST_PT_main, "poll") else True

# use_modo_theme off: switching on leaves the user's theme alone.
prefs.use_modo_theme = False
prefs.modo_mode = True
assert snapshot() == users_theme and not theme.has_backup()
assert ui.NST_PT_workplane.poll(ctx)
prefs.use_modo_theme = True                       # turned back on while active: applies now
assert is_modo_theme()

# Blender quits with Nostalgia on: user's colors back, backup kept.
nostalgia.unregister()
assert snapshot() == users_theme and theme.has_backup()
# Next session: Nostalgia still on -> Modo theme again (startup timer, run by hand here).
nostalgia.register()
prefs = ctx.preferences.addons["nostalgia"].preferences   # old reference died with unregister
assert prefs.modo_mode, "the switch must survive a restart"
nostalgia._restore_mode_at_startup()
assert is_modo_theme()
# ...and switching off still gives the ORIGINAL user theme back.
prefs.modo_mode = False
assert snapshot() == users_theme and not theme.has_backup()
print("theme follows Nostalgia Mode: OK")

# ---- operators are registered
assert "theme_restore" in dir(bpy.ops.nostalgia) and "theme_apply" not in dir(bpy.ops.nostalgia)
assert bpy.types.NST_MT_workplane.bl_label == "Workplane"

addon_utils.disable("nostalgia")
print("LOOK & FEEL TESTS PASSED")
