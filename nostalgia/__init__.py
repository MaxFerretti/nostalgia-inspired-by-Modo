# SPDX-License-Identifier: GPL-3.0-or-later
"""Nostalgia - Inspired by Modo.

Modo-style workplane, action centers, selection modes, SubD toggle and hotkeys
on top of Blender's own tools. Nothing changes until Nostalgia Mode is enabled.
"""

import bpy
from bpy.props import EnumProperty, PointerProperty

from . import action_center, draw, falloff, keymaps, prefs, primitives, selection, ui, workplane

_classes = (
    prefs.NST_AddonPreferences,
    *workplane.classes,
    *falloff.classes,
    *action_center.classes,
    *selection.classes,
    *primitives.classes,
    *ui.classes,
)


def register():
    for cls in _classes:
        bpy.utils.register_class(cls)

    bpy.types.Scene.nostalgia_workplane = PointerProperty(type=workplane.NST_WorkplaneSettings)
    bpy.types.Scene.nostalgia_falloff = PointerProperty(type=falloff.NST_FalloffSettings)
    bpy.types.Scene.nostalgia_action_center = EnumProperty(
        name="Action Center",
        items=action_center.ACTION_CENTER_ITEMS,
        default='AUTO',
    )

    bpy.types.VIEW3D_HT_header.append(ui.draw_header)
    draw.register()

    if prefs.is_modo_mode():
        keymaps.register_keymaps()


def unregister():
    keymaps.unregister_keymaps()
    draw.unregister()
    bpy.types.VIEW3D_HT_header.remove(ui.draw_header)

    del bpy.types.Scene.nostalgia_action_center
    del bpy.types.Scene.nostalgia_falloff
    del bpy.types.Scene.nostalgia_workplane

    for cls in reversed(_classes):
        bpy.utils.unregister_class(cls)
