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


def apply_mode(context, prefs):
    """Make Blender match prefs.modo_mode: everything on, or everything back."""
    from . import keymaps, layout, session, theme, workplane

    if prefs.modo_mode:
        session.capture(context)
        keymaps.register_keymaps()
        if prefs.use_modo_theme:
            theme.apply_theme(context)
        if prefs.use_modo_layout:
            layout.enter(context)
    else:
        keymaps.unregister_keymaps()
        if theme.has_backup():
            theme.restore_theme(context)
        workplane.apply_floor_visibility(context)
        # The layout steps end by restoring the session (after the Modo
        # workspaces are gone); without them, restore right away.
        started = False
        if prefs.use_modo_layout:
            if prefs.remove_layout_on_leave:
                started = layout.remove(context)
            else:
                started = layout.leave(context)
        if not started:
            session.restore(context)
        theme.redraw_all(context)
        return
    workplane.apply_floor_visibility(context)
    theme.redraw_all(context)


def _on_modo_mode_changed(self, context):
    apply_mode(context, self)


def _on_use_theme_changed(self, context):
    from . import theme

    if not self.modo_mode:
        return
    if self.use_modo_theme:
        theme.apply_theme(context)
    elif theme.has_backup():
        theme.restore_theme(context)
    theme.redraw_all(context)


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
    use_modo_theme: BoolProperty(
        name="Modo Theme",
        description="Nostalgia Mode on applies the Modo colors (your theme is saved first); "
                    "off puts your theme back, whatever it is",
        default=True,
        update=_on_use_theme_changed,
    )
    use_modo_layout: BoolProperty(
        name="Modo Layout",
        description="Nostalgia Mode on builds and shows the Modo layout workspaces; "
                    "off goes back to the Blender workspace used before",
        default=True,
    )
    remove_layout_on_leave: BoolProperty(
        name="Remove Layout When Off",
        description="Nostalgia Mode off also removes the Modo workspaces from the file, "
                    "so Blender's workspace tabs are exactly as before. "
                    "They are rebuilt the next time Nostalgia is turned on",
        default=True,
    )
    layout_log: BoolProperty(
        name="Log Layout Build",
        description="Write every layout build step to the console and to the "
                    "'Nostalgia Layout Log' text",
        default=True,
    )
    use_nostalgia_handles: BoolProperty(
        name="Nostalgia Handles",
        description="W / E / R / T activate Nostalgia's Move, Rotate, Scale and Transform tools, "
                    "whose handles follow the falloff. Off: Blender's own tools "
                    "(Element falloff always uses Blender's tools)",
        default=True,
    )
    advanced_handles: BoolProperty(
        name="Advanced Handles",
        description="While dragging a Nostalgia handle, show distance, per-axis offset, "
                    "angle and scale in the viewport, like Modo's advanced tool handles",
        default=True,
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

        box = layout.box()
        box.label(text="What Nostalgia Mode switches", icon='COLOR')
        box.label(text="Hotkeys, menus, panels and the workplane grid always follow the switch.")
        box.prop(self, "use_modo_theme")
        box.prop(self, "use_modo_layout")
        sub = box.column()
        sub.active = self.use_modo_layout
        sub.prop(self, "remove_layout_on_leave")
        sub.prop(self, "layout_log")
        box.operator("nostalgia.theme_restore", icon='LOOP_BACK')
        row = box.row(align=True)
        row.operator("nostalgia.layout_rebuild", icon='FILE_REFRESH')
        row.operator("nostalgia.layout_remove", icon='TRASH')
        row = box.row(align=True)
        row.operator("nostalgia.layout_copy_log", icon='COPYDOWN')
        row.operator("nostalgia.layout_clear_log", icon='X')

        col = layout.column(heading="Tools")
        col.prop(self, "use_nostalgia_handles")
        sub = col.column()
        sub.active = self.use_nostalgia_handles
        sub.prop(self, "advanced_handles")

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
