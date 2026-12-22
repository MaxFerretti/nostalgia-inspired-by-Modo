# SPDX-License-Identifier: GPL-3.0-or-later
"""Sidebar panels, pie menus and the header toggle."""

import bpy

from . import icons
from .action_center import ACTION_CENTER_ITEMS
from .falloff import FALLOFF_TYPES
from .primitives import PRIMITIVES
from .prefs import get_prefs


def _draw_modo_toggle(layout, context):
    prefs = get_prefs(context)
    if prefs is None:
        return
    layout.prop(prefs, "modo_mode", text="Nostalgia", toggle=True,
                icon='CHECKBOX_HLT' if prefs.modo_mode else 'CHECKBOX_DEHLT')


# Workplane commands shared by the menu, the pie, the sidebar and the toolbox:
# (operator, label, custom icon, properties)
WORKPLANE_COMMANDS = (
    ("nostalgia.workplane_align_selection", "Align to Selection", "wp_align_selection", {}),
    ("nostalgia.workplane_align_view", "Align to View", "wp_align_view", {}),
    ("nostalgia.workplane_from_cursor", "From 3D Cursor", "wp_from_cursor", {}),
    ("nostalgia.workplane_lock_current", "Lock Current", "wp_lock", {}),
    ("nostalgia.workplane_reset", "Reset", "wp_reset", {}),
)
WORKPLANE_ROTATIONS = (
    ("nostalgia.workplane_transform", "Rotate 90° X", "wp_rotate", {"axis": 'X'}),
    ("nostalgia.workplane_transform", "Rotate 90° Y", "wp_rotate", {"axis": 'Y'}),
    ("nostalgia.workplane_transform", "Rotate 90° Z", "wp_rotate", {"axis": 'Z'}),
)


def workplane_button(layout, command, text=None):
    idname, label, icon, props = command
    op = layout.operator(idname, text=label if text is None else text, icon_value=icons.get(icon))
    for key, value in props.items():
        setattr(op, key, value)
    return op


def draw_header(self, context):
    _draw_modo_toggle(self.layout, context)
    prefs = get_prefs(context)
    if prefs is not None and prefs.modo_mode:
        self.layout.menu("NST_MT_workplane", text="Workplane", icon_value=icons.get("workplane"))


class NST_MT_workplane(bpy.types.Menu):
    bl_label = "Workplane"
    bl_idname = "NST_MT_workplane"

    def draw(self, context):
        layout = self.layout
        wp = context.scene.nostalgia_workplane
        state = "Locked" if wp.mode == 'LOCKED' else "Auto (follows view)"
        layout.label(text=f"Workplane: {state}", icon_value=icons.get("workplane"))
        layout.separator()
        for command in WORKPLANE_COMMANDS:
            workplane_button(layout, command)
        layout.separator()
        for command in WORKPLANE_ROTATIONS:
            workplane_button(layout, command)
        layout.operator_context = 'INVOKE_DEFAULT'
        op = layout.operator("nostalgia.workplane_transform", text="Offset / Rotate...",
                             icon_value=icons.get("wp_offset"))
        op.use_dialog = True
        layout.separator()
        layout.prop(wp, "show_grid", icon_value=icons.get("wp_grid"))
        layout.prop(wp, "grid_size")
        layout.prop(wp, "grid_lines")
        layout.separator()
        layout.menu("NST_MT_add_primitive", icon='MESH_CUBE')


class NST_MT_add_primitive(bpy.types.Menu):
    bl_label = "Add on Workplane"
    bl_idname = "NST_MT_add_primitive"

    def draw(self, context):
        layout = self.layout
        for key, (label, icon, _op, _offset) in PRIMITIVES.items():
            layout.operator("nostalgia.add_primitive", text=label, icon=icon).primitive = key


class NST_MT_pie_workplane(bpy.types.Menu):
    bl_label = "Workplane"
    bl_idname = "NST_MT_pie_workplane"

    def draw(self, context):
        wp = context.scene.nostalgia_workplane
        pie = self.layout.menu_pie()
        # Order: W, E, S, N, NW, NE, SW, SE
        commands = {c[2]: c for c in WORKPLANE_COMMANDS}
        workplane_button(pie, commands["wp_align_selection"])
        workplane_button(pie, commands["wp_reset"])
        workplane_button(pie, commands["wp_align_view"])
        workplane_button(pie, commands["wp_from_cursor"])
        workplane_button(pie, commands["wp_lock"])
        workplane_button(pie, WORKPLANE_ROTATIONS[0])
        pie.prop(wp, "show_grid", icon_value=icons.get("wp_grid"))
        pie.menu("NST_MT_add_primitive", icon='MESH_CUBE')


class NST_MT_pie_action_center(bpy.types.Menu):
    bl_label = "Action Center"
    bl_idname = "NST_MT_pie_action_center"

    def draw(self, context):
        pie = self.layout.menu_pie()
        for key, label, _desc, icon, _index in ACTION_CENTER_ITEMS:
            pie.operator("nostalgia.set_action_center", text=label, icon=icon).center = key


class NST_MT_pie_views(bpy.types.Menu):
    bl_label = "Views"
    bl_idname = "NST_MT_pie_views"

    def draw(self, context):
        pie = self.layout.menu_pie()
        # Order: W, E, S, N, NW, NE, SW, SE
        pie.operator("view3d.view_axis", text="Left", icon='AXIS_SIDE').type = 'LEFT'
        pie.operator("view3d.view_axis", text="Right", icon='AXIS_SIDE').type = 'RIGHT'
        pie.operator("view3d.view_axis", text="Bottom", icon='AXIS_TOP').type = 'BOTTOM'
        pie.operator("view3d.view_axis", text="Top", icon='AXIS_TOP').type = 'TOP'
        pie.operator("view3d.view_axis", text="Front", icon='AXIS_FRONT').type = 'FRONT'
        pie.operator("view3d.view_axis", text="Back", icon='AXIS_FRONT').type = 'BACK'
        pie.operator("view3d.view_camera", text="Camera", icon='CAMERA_DATA')
        col = pie.column(align=True)
        col.operator("view3d.view_persportho", text="Perspective / Ortho", icon='VIEW_PERSPECTIVE')
        col.operator("nostalgia.view_workplane", text="Workplane", icon_value=icons.get("workplane"))


class NST_MT_pie_falloff(bpy.types.Menu):
    bl_label = "Falloff"
    bl_idname = "NST_MT_pie_falloff"

    def draw(self, context):
        settings = context.scene.nostalgia_falloff
        pie = self.layout.menu_pie()
        # Order: W, E, S, N, NW, NE, SW, SE
        for key in ('NONE', 'LINEAR', 'RADIAL', 'ELEMENT', 'SELECTION'):
            item = next(i for i in FALLOFF_TYPES if i[0] == key)
            pie.operator("nostalgia.set_falloff", text=item[1], icon=item[3]).type = key
        pie.operator("nostalgia.falloff_place", text="Place (drag)", icon='MOUSE_LMB_DRAG')
        pie.operator("nostalgia.falloff_fit", text="Auto Size", icon='FULLSCREEN_ENTER')
        pie.prop(settings, "invert", icon='ARROW_LEFTRIGHT')


class _ModoOnlyPanel:
    """Shown only while Nostalgia Mode is on."""

    @classmethod
    def poll(cls, context):
        prefs = get_prefs(context)
        return prefs is not None and prefs.modo_mode


class NST_PT_main(bpy.types.Panel):
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Nostalgia"
    bl_label = "Nostalgia"
    bl_order = 0

    def draw(self, context):
        layout = self.layout
        _draw_modo_toggle(layout, context)
        prefs = get_prefs(context)
        if prefs is not None and not prefs.modo_mode:
            layout.label(text="Off: Blender as you set it up", icon='INFO')
            layout.label(text="Turn on for Modo theme, layout and tools")


class NST_PT_workplane(_ModoOnlyPanel, bpy.types.Panel):
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Nostalgia"
    bl_label = "Workplane"
    bl_parent_id = "NST_PT_main"

    def draw(self, context):
        layout = self.layout
        wp = context.scene.nostalgia_workplane

        row = layout.row()
        if wp.mode == 'LOCKED':
            row.label(text="Locked", icon_value=icons.get("wp_lock"))
        else:
            row.label(text="Auto (follows view)", icon_value=icons.get("workplane"))

        col = layout.column(align=True)
        for command in WORKPLANE_COMMANDS:
            workplane_button(col, command)

        row = layout.row(align=True)
        for command in WORKPLANE_ROTATIONS:
            workplane_button(row, command, text=command[3]["axis"])

        col = layout.column()
        col.prop(wp, "show_grid")
        sub = col.column(align=True)
        sub.active = wp.show_grid
        sub.prop(wp, "grid_size")
        sub.prop(wp, "grid_lines")


class NST_PT_falloff(_ModoOnlyPanel, bpy.types.Panel):
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Nostalgia"
    bl_label = "Falloff"
    bl_parent_id = "NST_PT_main"

    def draw(self, context):
        layout = self.layout
        settings = context.scene.nostalgia_falloff

        grid = layout.grid_flow(columns=3, align=True)
        for key, label, _desc, icon, _index in FALLOFF_TYPES:
            grid.operator("nostalgia.set_falloff", text=label, icon=icon, depress=(settings.type == key)).type = key

        if settings.type == 'NONE':
            return

        col = layout.column()
        col.prop(settings, "shape")
        row = col.row(align=True)
        row.prop(settings, "invert", toggle=True)
        row.prop(settings, "show_weights", toggle=True)

        if settings.type == 'LINEAR':
            col.prop(settings, "linear_start")
            col.prop(settings, "linear_end")
            row = col.row(align=True)
            row.operator("nostalgia.falloff_from_cursor", text="Start → Cursor").handle = 'START'
            row.operator("nostalgia.falloff_from_cursor", text="End → Cursor").handle = 'END'
            col.operator("nostalgia.falloff_reverse", icon='ARROW_LEFTRIGHT')
        elif settings.type == 'RADIAL':
            col.prop(settings, "radial_center")
            col.prop(settings, "radial_size")
            col.operator("nostalgia.falloff_from_cursor", text="Center → Cursor").handle = 'CENTER'
        elif settings.type == 'SELECTION':
            col.prop(settings, "selection_steps")
        elif settings.type == 'ELEMENT':
            col.prop(settings, "element_radius")
            col.label(text="Uses Blender Proportional Editing", icon='INFO')

        if settings.type in {'LINEAR', 'RADIAL'}:
            row = col.row(align=True)
            row.operator("nostalgia.falloff_place", text="Place (drag)", icon='MOUSE_LMB_DRAG')
            row.operator("nostalgia.falloff_fit", text="Auto Size", icon='FULLSCREEN_ENTER')
        col.prop(settings, "fit_on_set")


class NST_PT_action_center(_ModoOnlyPanel, bpy.types.Panel):
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Nostalgia"
    bl_label = "Action Center"
    bl_parent_id = "NST_PT_main"

    def draw(self, context):
        layout = self.layout
        current = context.scene.nostalgia_action_center
        col = layout.column(align=True)
        for key, label, _desc, icon, _index in ACTION_CENTER_ITEMS:
            op = col.operator("nostalgia.set_action_center", text=label, icon=icon, depress=(key == current))
            op.center = key


class NST_PT_modeling(_ModoOnlyPanel, bpy.types.Panel):
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Nostalgia"
    bl_label = "Modeling"
    bl_parent_id = "NST_PT_main"

    def draw(self, context):
        layout = self.layout
        row = layout.row(align=True)
        row.operator("nostalgia.select_mode", text="", icon='VERTEXSEL').mode = 'VERT'
        row.operator("nostalgia.select_mode", text="", icon='EDGESEL').mode = 'EDGE'
        row.operator("nostalgia.select_mode", text="", icon='FACESEL').mode = 'FACE'
        row.operator("nostalgia.select_mode", text="", icon='OBJECT_DATA').mode = 'ITEM'

        col = layout.column(align=True)
        col.operator("nostalgia.toggle_subd", icon='MOD_SUBSURF')
        col.operator("nostalgia.context_bevel", icon='MOD_BEVEL')
        col.menu("NST_MT_add_primitive", icon='MESH_CUBE')


classes = (
    NST_MT_add_primitive,
    NST_MT_workplane,
    NST_MT_pie_workplane,
    NST_MT_pie_action_center,
    NST_MT_pie_falloff,
    NST_MT_pie_views,
    NST_PT_main,
    NST_PT_workplane,
    NST_PT_falloff,
    NST_PT_action_center,
    NST_PT_modeling,
)
