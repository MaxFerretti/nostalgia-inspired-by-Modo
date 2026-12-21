# SPDX-License-Identifier: GPL-3.0-or-later
"""Add-on preferences and the global Modo / Blender mode switch."""

import bpy
from bpy.props import BoolProperty, FloatVectorProperty, IntProperty


def get_prefs(context=None):
    ctx = context if context is not None else bpy.context
    addon = ctx.preferences.addons.get(__package__)
    if addon is None:
        return None
    return addon.preferences


def is_modo_mode(context=None):
    prefs = get_prefs(context)
    if prefs is None:
        return False
    return prefs.modo_mode


def _on_modo_mode_changed(self, context):
    from . import keymaps, workplane

    if self.modo_mode:
        keymaps.register_keymaps()
    else:
        keymaps.unregister_keymaps()
    workplane.apply_floor_visibility(context)
    workplane.tag_redraw_all(context)


def _on_display_changed(self, context):
    from . import workplane

    workplane.apply_floor_visibility(context)
    workplane.tag_redraw_all(context)


class NST_AddonPreferences(bpy.types.AddonPreferences):
    bl_idname = __package__

    modo_mode: BoolProperty(
        name="Nostalgia Mode",
        description="Enable Modo-style hotkeys, workplane grid and behaviours. "
                    "When off, Blender behaves exactly as stock",
        default=False,
        update=_on_modo_mode_changed,
    )
    sync_cursor: BoolProperty(
        name="Workplane drives 3D Cursor",
        description="Keep the 3D cursor on the workplane, so Blender's Add menu, "
                    "interactive Add tools and the Cursor pivot all use it",
        default=True,
    )
    sync_orientation: BoolProperty(
        name="Workplane Transform Orientation",
        description="Keep a custom transform orientation called 'Workplane' in sync",
        default=True,
    )
    replace_blender_grid: BoolProperty(
        name="Replace Blender floor grid",
        description="Hide Blender's floor grid while the Modo workplane grid is shown",
        default=True,
        update=_on_display_changed,
    )
    grid_color: FloatVectorProperty(
        name="Grid Color",
        subtype='COLOR_GAMMA',
        size=4,
        min=0.0,
        max=1.0,
        default=(0.55, 0.55, 0.55, 0.35),
        update=_on_display_changed,
    )
    subd_levels: IntProperty(
        name="SubD Levels",
        description="Viewport/render levels used when Tab adds a subdivision modifier",
        default=2,
        min=0,
        max=6,
    )

    def draw(self, context):
        from . import keymaps

        layout = self.layout
        layout.prop(self, "modo_mode", toggle=True)

        col = layout.column(heading="Workplane")
        col.prop(self, "sync_cursor")
        col.prop(self, "sync_orientation")
        col.prop(self, "replace_blender_grid")
        col.prop(self, "grid_color")

        layout.prop(self, "subd_levels")

        box = layout.box()
        box.label(text="Hotkeys active in Nostalgia Mode", icon='KEYINGSET')
        grid = box.grid_flow(columns=2, even_columns=False)
        for binding in keymaps.BINDINGS:
            grid.label(text=keymaps.describe_key(binding))
            grid.label(text=binding.label)
