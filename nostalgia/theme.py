# SPDX-License-Identifier: GPL-3.0-or-later
"""Modo-like color theme, tied to Nostalgia Mode.

Nostalgia Mode on  -> the user's current values for every key listed below are
                      saved to a backup file, then the Modo palette is applied.
Nostalgia Mode off -> the saved values are written back and the backup removed.

The backup is the source of truth for "the user's theme": it is only written
when absent, so applying twice never overwrites the user's colors. When
Blender exits (add-ons are unregistered) the user's colors are put back but
the backup is kept, so whatever Preferences get saved, the next session with
Nostalgia on re-applies the Modo palette and switching off restores the
user's theme.

The palette approximates Modo's dark interface: tune the constants to taste.
"""

import json
import os

import bpy

# --------------------------------------------------------------------------
# Palette
# --------------------------------------------------------------------------

def _hex(value, alpha=1.0):
    value = value.lstrip("#")
    return (int(value[0:2], 16) / 255.0, int(value[2:4], 16) / 255.0, int(value[4:6], 16) / 255.0, alpha)


EDITOR_BACK = _hex("262729")
REGION_BACK = _hex("2d2e31")
HEADER_BACK = _hex("333438")
PANEL_BACK = _hex("303134")
PANEL_HEADER = _hex("38393d")
SUB_BACK = _hex("2a2b2e")
OUTLINE = _hex("1b1c1e")
WIDGET = _hex("45474c")
WIDGET_DARK = _hex("232427")
WIDGET_LIGHT = _hex("55585e")
TEXT = _hex("cfd1d4")
TEXT_DIM = _hex("9a9da3")
TEXT_SEL = _hex("ffffff")
ACCENT = _hex("d9892b")        # Modo-ish orange: active tools, selection
ACCENT_SOFT = _hex("8a6a45")   # selected rows / menu hover
VIEWPORT_TOP = _hex("53565c")
VIEWPORT_BOTTOM = _hex("2c2d31")
ROUNDNESS = 0.12               # Modo widgets are almost square


def _widget(inner, inner_sel=ACCENT, text=TEXT, text_sel=TEXT_SEL, outline=OUTLINE, item=None, shaded=False):
    values = {
        "inner": inner,
        "inner_sel": inner_sel,
        "outline": outline,
        "text": text,
        "text_sel": text_sel,
        "show_shaded": shaded,
        "roundness": ROUNDNESS,
    }
    if item is not None:
        values["item"] = item
    return values


WIDGETS = {
    "wcol_regular": _widget(WIDGET, ACCENT),
    "wcol_tool": _widget(WIDGET, ACCENT),
    "wcol_toolbar_item": _widget(WIDGET_DARK, ACCENT),
    "wcol_radio": _widget(WIDGET_DARK, ACCENT),
    "wcol_toggle": _widget(WIDGET, ACCENT),
    "wcol_option": _widget(WIDGET_DARK, ACCENT, item=TEXT_SEL),
    "wcol_text": _widget(WIDGET_DARK, _hex("1f2022"), item=ACCENT),
    "wcol_num": _widget(WIDGET_DARK, _hex("1f2022"), item=TEXT_DIM),
    "wcol_numslider": _widget(WIDGET_DARK, _hex("1f2022"), item=ACCENT_SOFT),
    "wcol_box": _widget(SUB_BACK, ACCENT_SOFT),
    "wcol_menu": _widget(WIDGET, WIDGET_LIGHT, item=TEXT),
    "wcol_pulldown": _widget(HEADER_BACK, ACCENT_SOFT),
    "wcol_menu_back": _widget(_hex("2b2c2f"), _hex("2b2c2f")),
    "wcol_pie_menu": _widget(_hex("2b2c2f", 0.95), ACCENT, item=ACCENT),
    "wcol_tooltip": _widget(_hex("1e1f21"), _hex("1e1f21")),
    "wcol_menu_item": _widget(_hex("000000", 0.0), ACCENT_SOFT),
    "wcol_list_item": _widget(_hex("000000", 0.0), ACCENT_SOFT),
    "wcol_tab": _widget(SUB_BACK, PANEL_BACK, text=TEXT_DIM, text_sel=TEXT_SEL),
    "wcol_scroll": _widget(_hex("1f2022", 0.5), _hex("5a5d63"), item=_hex("5a5d63")),
    "wcol_progress": _widget(WIDGET_DARK, ACCENT, item=ACCENT),
    "wcol_curve": _widget(WIDGET_DARK, ACCENT),
}

USER_INTERFACE = {
    "panel_header": PANEL_HEADER,
    "panel_back": PANEL_BACK,
    "panel_sub_back": SUB_BACK,
    "panel_outline": OUTLINE,
    "panel_title": TEXT,
    "panel_text": TEXT,
    "panel_active": ACCENT,
    "panel_roundness": 0.1,
    "editor_border": _hex("141516"),
    "editor_outline": OUTLINE,
    "editor_outline_active": ACCENT,
    "widget_text_cursor": ACCENT,
    "gizmo_hi": _hex("ffd27a"),
    "gizmo_primary": ACCENT,
    "icon_alpha": 1.0,
}

VIEW_3D = {
    "space.gradients.background_type": 'LINEAR',
    "space.gradients.high_gradient": VIEWPORT_TOP,
    "space.gradients.gradient": VIEWPORT_BOTTOM,
    "space.header": HEADER_BACK,
    "space.text": TEXT,
    "space.text_hi": TEXT_SEL,
    "grid": _hex("62656b", 0.6),
    "wire": _hex("101113"),
    "wire_edit": _hex("1a1b1e"),
    "object_selected": _hex("e39a3c"),
    "object_active": _hex("ffc977"),
    "vertex": _hex("101113"),
    "vertex_select": _hex("ffa53a"),
    "edge_select": _hex("ffb24f"),
    "edge_mode_select": _hex("ffb24f"),
    "face": _hex("000000", 0.06),
    "face_select": _hex("ff9d2e", 0.30),
    "face_mode_select": _hex("ff9d2e", 0.30),
    "editmesh_active": _hex("ffffff", 0.5),
    "camera": _hex("101113"),
    "empty": _hex("101113"),
    "light": _hex("101113", 0.6),
}

# Editors that get the same backgrounds and header colors.
SPACES = (
    "node_editor", "properties", "outliner", "image_editor", "text_editor", "graph_editor",
    "dopesheet_editor", "nla_editor", "sequence_editor", "file_browser", "info", "console",
    "clip_editor", "preferences", "spreadsheet", "topbar", "statusbar",
)
SPACE_VALUES = {
    "space.back": EDITOR_BACK,
    "space.header": HEADER_BACK,
    "space.text": TEXT,
    "space.text_hi": TEXT_SEL,
}

REGIONS = {
    "regions.sidebars.back": _hex("2d2e31", 1.0),
    "regions.sidebars.tab_back": _hex("1f2022", 1.0),
    "regions.channels.back": REGION_BACK,
    "regions.channels.text_selected": ACCENT,
    "regions.scrubbing.back": HEADER_BACK,
}


def assignments():
    """(path, value) pairs relative to the theme, in apply order."""
    result = []
    for widget, values in WIDGETS.items():
        for key, value in values.items():
            result.append((f"user_interface.{widget}.{key}", value))
    for key, value in USER_INTERFACE.items():
        result.append((f"user_interface.{key}", value))
    for key, value in VIEW_3D.items():
        result.append((f"view_3d.{key}", value))
    for space in SPACES:
        for key, value in SPACE_VALUES.items():
            result.append((f"{space}.{key}", value))
    for key, value in REGIONS.items():
        result.append((key, value))
    return result


# --------------------------------------------------------------------------
# Apply / restore
# --------------------------------------------------------------------------

def _resolve(theme, path):
    parts = path.split(".")
    owner = theme
    for part in parts[:-1]:
        owner = getattr(owner, part, None)
        if owner is None:
            return None, None
    if not hasattr(owner, parts[-1]):
        return None, None
    return owner, parts[-1]


def _read(owner, name):
    value = getattr(owner, name)
    if isinstance(value, (bool, int, float, str)):
        return value
    return list(value)


def _write(owner, name, value):
    current = getattr(owner, name)
    if isinstance(value, (tuple, list)) and not isinstance(current, (bool, int, float, str)):
        size = len(current)
        value = list(value)[:size] + [1.0] * max(0, size - len(value))
    setattr(owner, name, value)


def backup_path():
    try:
        directory = bpy.utils.extension_path_user(__package__, path="", create=True)
    except (ValueError, TypeError, AttributeError):
        directory = bpy.utils.user_resource('CONFIG', path="nostalgia", create=True)
    return os.path.join(directory, "theme_backup.json")


def has_backup():
    return os.path.isfile(backup_path())


def apply_theme(context):
    """Apply the palette. Returns (changed, skipped paths)."""
    theme = context.preferences.themes[0]
    backup = {}
    if has_backup():
        with open(backup_path(), encoding="utf-8") as handle:
            backup = json.load(handle)

    changed = 0
    skipped = []
    for path, value in assignments():
        owner, name = _resolve(theme, path)
        if owner is None:
            skipped.append(path)
            continue
        try:
            if path not in backup:
                backup[path] = _read(owner, name)
            _write(owner, name, value)
            changed += 1
        except (TypeError, ValueError, AttributeError):
            skipped.append(path)

    with open(backup_path(), "w", encoding="utf-8") as handle:
        json.dump(backup, handle, indent=1)
    return changed, skipped


def restore_theme(context, keep_backup=False):
    """Put back the values saved by apply_theme. Returns how many were restored."""
    if not has_backup():
        return 0
    theme = context.preferences.themes[0]
    with open(backup_path(), encoding="utf-8") as handle:
        backup = json.load(handle)
    restored = 0
    for path, value in backup.items():
        owner, name = _resolve(theme, path)
        if owner is None:
            continue
        try:
            _write(owner, name, value)
            restored += 1
        except (TypeError, ValueError, AttributeError):
            pass
    if not keep_backup:
        os.remove(backup_path())
    return restored


def redraw_all(context):
    wm = context.window_manager
    if wm is None:
        return
    for window in wm.windows:
        for area in window.screen.areas:
            area.tag_redraw()


class NST_OT_theme_restore(bpy.types.Operator):
    """Recovery: put back your saved theme colors (only needed if Nostalgia was
    turned off in an unusual way and the Modo colors stayed)"""
    bl_idname = "nostalgia.theme_restore"
    bl_label = "Restore My Theme"

    @classmethod
    def poll(cls, context):
        from .prefs import is_modo_mode

        return has_backup() and not is_modo_mode(context)

    def execute(self, context):
        restored = restore_theme(context)
        redraw_all(context)
        self.report({'INFO'}, f"Your theme was restored ({restored} values)")
        return {'FINISHED'}


classes = (
    NST_OT_theme_restore,
)
