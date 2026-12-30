# SPDX-License-Identifier: GPL-3.0-or-later
"""Nostalgia - Inspired by Modo.

Modo-style workplane, action centers, selection modes, SubD toggle and hotkeys
on top of Blender's own tools. Nothing changes until Nostalgia Mode is enabled.
"""

import bpy
from bpy.app.handlers import persistent
from bpy.props import EnumProperty, PointerProperty

from . import (
    action_center,
    bevel,
    draw,
    falloff,
    handles,
    hosts,
    icons,
    itemlist,
    keymaps,
    layout,
    prefs,
    primitives,
    selection,
    session,
    theme,
    ui,
    workplane,
)

_classes = (
    prefs.NST_AddonPreferences,
    *workplane.classes,
    *falloff.classes,
    *handles.classes,
    *bevel.classes,
    *action_center.classes,
    *selection.classes,
    *primitives.classes,
    *ui.classes,
    *itemlist.classes,
    *hosts.classes,
    *layout.classes,
    *theme.classes,
)


def register():
    icons.register()
    for cls in _classes:
        bpy.utils.register_class(cls)

    bpy.types.Scene.nostalgia_workplane = PointerProperty(type=workplane.NST_WorkplaneSettings)
    bpy.types.Scene.nostalgia_falloff = PointerProperty(type=falloff.NST_FalloffSettings)
    bpy.types.Scene.nostalgia_action_center = EnumProperty(
        name="Action Center",
        items=action_center.ACTION_CENTER_ITEMS,
        default='AUTO',
    )

    itemlist.register()
    hosts.register_properties()
    handles.register()
    bevel.register()

    bpy.types.VIEW3D_HT_header.append(ui.draw_header)
    draw.register()

    if prefs.is_modo_mode():
        keymaps.register_keymaps()
        bpy.app.timers.register(_restore_mode_at_startup, first_interval=0.5)
    if _on_load_post not in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.append(_on_load_post)
    layout.start_watch()


def _restore_mode_at_startup():
    """Nostalgia was on when Blender closed: bring theme and layout back."""
    context = bpy.context
    addon_prefs = prefs.get_prefs(context)
    if addon_prefs is None or not addon_prefs.modo_mode:
        return None
    if context.window_manager is None or not context.window_manager.windows:
        return 0.5
    session.capture(context)
    if addon_prefs.use_modo_theme:
        theme.apply_theme(context)
        theme.redraw_all(context)
    if addon_prefs.use_modo_layout:
        layout.enter(context)
    return None


@persistent
def _on_load_post(_dummy):
    addon_prefs = prefs.get_prefs()
    if addon_prefs is not None and addon_prefs.modo_mode and addon_prefs.use_modo_layout:
        if not bpy.app.timers.is_registered(_restore_mode_at_startup):
            bpy.app.timers.register(_restore_mode_at_startup, first_interval=0.2)


def unregister():
    if _on_load_post in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_on_load_post)
    if bpy.app.timers.is_registered(_restore_mode_at_startup):
        bpy.app.timers.unregister(_restore_mode_at_startup)
    # Disabling the extension or quitting Blender: give the user's theme back
    # but keep the backup (see theme.py).
    if theme.has_backup():
        theme.restore_theme(bpy.context, keep_backup=True)
    layout.cancel()
    layout.stop_watch()
    keymaps.unregister_keymaps()
    draw.unregister()
    bpy.types.VIEW3D_HT_header.remove(ui.draw_header)

    bevel.unregister()
    handles.unregister()
    hosts.unregister_properties()
    itemlist.unregister()

    del bpy.types.Scene.nostalgia_action_center
    del bpy.types.Scene.nostalgia_falloff
    del bpy.types.Scene.nostalgia_workplane

    for cls in reversed(_classes):
        bpy.utils.unregister_class(cls)
    icons.unregister()
