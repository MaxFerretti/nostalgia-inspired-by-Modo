# SPDX-License-Identifier: GPL-3.0-or-later
"""Modo hotkeys, registered in the add-on keyconfig only while Nostalgia Mode is on.

Add-on keymap items take priority over Blender's defaults for the same key in
the same keymap, so switching Nostalgia Mode off restores stock Blender instantly.

Blender evaluates mode keymaps ("Mesh", "Object Mode") before "3D View",
so viewport-wide keys are bound in all three.

Edit BINDINGS to change hotkeys. Verify them against your Modo version/config.
"""

from collections import namedtuple

import bpy

Binding = namedtuple("Binding", "keymaps idname key mods props label")

VIEWPORT = (("3D View", 'VIEW_3D'), ("Mesh", 'EMPTY'), ("Object Mode", 'EMPTY'))
EDIT_MESH = (("Mesh", 'EMPTY'),)
MODES = (("Mesh", 'EMPTY'), ("Object Mode", 'EMPTY'))
OBJECT_NON_MODAL = (("Object Non-modal", 'EMPTY'),)
OBJECT_MODE = (("Object Mode", 'EMPTY'),)

ALT = {"alt": True}
SHIFT = {"shift": True}
CTRL = {"ctrl": True}
NONE = {}

BINDINGS = (
    # Selection modes
    Binding(MODES, "nostalgia.select_mode", 'ONE', NONE, {"mode": 'VERT'}, "Vertices mode"),
    Binding(MODES, "nostalgia.select_mode", 'TWO', NONE, {"mode": 'EDGE'}, "Edges mode"),
    Binding(MODES, "nostalgia.select_mode", 'THREE', NONE, {"mode": 'FACE'}, "Polygons mode"),
    Binding(MODES, "nostalgia.select_mode", 'FIVE', NONE, {"mode": 'ITEM'}, "Items mode"),
    Binding(MODES, "nostalgia.cycle_select_mode", 'SPACE', NONE, {}, "Cycle selection mode"),

    # SubD
    Binding(OBJECT_NON_MODAL, "nostalgia.toggle_subd", 'TAB', NONE, {}, "Toggle SubD"),

    # Transform tools: Nostalgia handles (falloff aware, with measurements),
    # or Blender's own tools if "Nostalgia Handles" is off.
    Binding(VIEWPORT, "nostalgia.transform_tool", 'W', NONE, {"kind": 'MOVE'}, "Move handles"),
    Binding(VIEWPORT, "nostalgia.transform_tool", 'E', NONE, {"kind": 'ROTATE'}, "Rotate handles"),
    Binding(VIEWPORT, "nostalgia.transform_tool", 'R', NONE, {"kind": 'SCALE'}, "Scale handles"),
    Binding(VIEWPORT, "nostalgia.transform_tool", 'T', NONE, {"kind": 'TRANSFORM'}, "Transform handles"),
    Binding(VIEWPORT, "wm.tool_set_by_id", 'Q', NONE, {"name": "builtin.select_box"}, "Drop tool"),

    # Navigation (Modo default: Alt + left mouse)
    Binding(VIEWPORT, "view3d.rotate", 'LEFTMOUSE', ALT, {}, "Orbit"),
    Binding(VIEWPORT, "view3d.move", 'LEFTMOUSE', {"alt": True, "shift": True}, {}, "Pan"),
    Binding(VIEWPORT, "view3d.zoom", 'LEFTMOUSE', {"alt": True, "ctrl": True}, {}, "Zoom"),
    Binding(VIEWPORT, "view3d.view_all", 'A', NONE, {"center": False}, "Fit all"),
    Binding(VIEWPORT, "view3d.view_selected", 'A', SHIFT, {}, "Fit selected"),

    # Mesh editing
    Binding(EDIT_MESH, "nostalgia.context_bevel", 'B', NONE, {}, "Bevel (contextual)"),
    Binding(EDIT_MESH, "view3d.edit_mesh_extrude_move_normal", 'X', SHIFT, {}, "Extrude"),
    Binding(EDIT_MESH, "mesh.loopcut_slide", 'C', ALT, {}, "Loop slice"),
    Binding(EDIT_MESH, "nostalgia.context_delete", 'DEL', NONE, {}, "Delete"),
    Binding(EDIT_MESH, "mesh.dissolve_mode", 'BACK_SPACE', NONE, {}, "Remove (dissolve)"),

    # Selection tools
    # Blender 5.x renamed mesh.loop_multi_select(ring=False) to mesh.select_edge_loop_multi
    Binding(EDIT_MESH, ("mesh.select_edge_loop_multi", "mesh.loop_multi_select"), 'L', NONE, {},
            "Select loop"),
    Binding(EDIT_MESH, "mesh.select_more", 'UP_ARROW', SHIFT, {}, "Expand selection"),
    Binding(EDIT_MESH, "mesh.select_less", 'DOWN_ARROW', SHIFT, {}, "Contract selection"),
    Binding(EDIT_MESH, "mesh.select_linked", 'RIGHT_BRACKET', NONE, {}, "Select connected"),
    Binding(EDIT_MESH, "mesh.select_all", 'LEFT_BRACKET', NONE, {"action": 'INVERT'}, "Invert selection"),

    # Item List
    Binding(OBJECT_MODE, "nostalgia.item_group", 'G', CTRL, {}, "Group items"),
    Binding(OBJECT_MODE, "nostalgia.item_ungroup", 'G', {"ctrl": True, "shift": True}, {}, "Ungroup"),

    # Pie menus
    Binding(VIEWPORT, "wm.call_menu_pie", 'W', {"ctrl": True, "shift": True},
            {"name": "NST_MT_pie_workplane"}, "Workplane pie"),
    Binding(VIEWPORT, "wm.call_menu_pie", 'A', {"ctrl": True, "alt": True},
            {"name": "NST_MT_pie_action_center"}, "Action Center pie"),
    Binding(VIEWPORT, "wm.call_menu_pie", 'F', {"ctrl": True, "shift": True},
            {"name": "NST_MT_pie_falloff"}, "Falloff pie"),
    Binding(VIEWPORT, "wm.call_menu_pie", 'SPACE', {"ctrl": True},
            {"name": "NST_MT_pie_views"}, "Views pie"),
)

_registered = []


def operator_exists(idname):
    module_name, op_name = idname.split(".")
    module = getattr(bpy.ops, module_name, None)
    if module is None:
        return False
    return op_name in dir(module)


def resolve_idname(binding):
    """A binding may list alternatives (renamed operators across versions)."""
    if isinstance(binding.idname, str):
        return binding.idname
    for candidate in binding.idname:
        if operator_exists(candidate):
            return candidate
    return None


def describe_key(binding):
    parts = []
    if binding.mods.get("ctrl"):
        parts.append("Ctrl")
    if binding.mods.get("alt"):
        parts.append("Alt")
    if binding.mods.get("shift"):
        parts.append("Shift")
    key = binding.key
    pretty = {
        'ONE': "1", 'TWO': "2", 'THREE': "3", 'FIVE': "5",
        'LEFTMOUSE': "LMB", 'BACK_SPACE': "Backspace", 'DEL': "Delete",
        'UP_ARROW': "Up", 'DOWN_ARROW': "Down",
        'LEFT_BRACKET': "[", 'RIGHT_BRACKET': "]",
        'SPACE': "Space", 'TAB': "Tab",
    }
    parts.append(pretty.get(key, key))
    return " + ".join(parts)


# With "Emulate Numpad" on, Blender turns the number row into numpad keys
# before any keymap sees them, so 1/2/3/5 must also be bound as numpad keys.
NUMPAD_TWINS = {'ONE': 'NUMPAD_1', 'TWO': 'NUMPAD_2', 'THREE': 'NUMPAD_3', 'FIVE': 'NUMPAD_5'}


def _emulate_numpad():
    try:
        return bool(bpy.context.preferences.inputs.use_emulate_numpad)
    except AttributeError:
        return False


def _keys(binding):
    yield binding.key
    if binding.key in NUMPAD_TWINS and _emulate_numpad():
        yield NUMPAD_TWINS[binding.key]


def register_keymaps():
    if _registered:
        return
    wm = bpy.context.window_manager
    if wm is None:
        return
    kc = wm.keyconfigs.addon
    if kc is None:
        return
    for binding in BINDINGS:
        idname = resolve_idname(binding)
        if idname is None:
            continue
        for km_name, space_type in binding.keymaps:
            km = kc.keymaps.new(name=km_name, space_type=space_type)
            for key in _keys(binding):
                kmi = km.keymap_items.new(
                    idname,
                    key,
                    'PRESS',
                    ctrl=binding.mods.get("ctrl", False),
                    alt=binding.mods.get("alt", False),
                    shift=binding.mods.get("shift", False),
                )
                for name, value in binding.props.items():
                    setattr(kmi.properties, name, value)
                _registered.append((km, kmi))


def unregister_keymaps():
    for km, kmi in _registered:
        try:
            km.keymap_items.remove(kmi)
        except (ReferenceError, RuntimeError):
            pass
    _registered.clear()
