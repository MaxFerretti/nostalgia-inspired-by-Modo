# SPDX-License-Identifier: GPL-3.0-or-later
"""Sidebar panels, pie menus and the header toggle."""

import bpy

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


def draw_header(self, context):
    _draw_modo_toggle(self.layout, context)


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
        pie.operator("nostalgia.workplane_align_selection", text="Align to Selection", icon='RESTRICT_SELECT_OFF')
        pie.operator("nostalgia.workplane_reset", text="Reset", icon='LOOP_BACK')
        pie.operator("nostalgia.workplane_align_view", text="Align to View", icon='VIEW_CAMERA')
        pie.operator("nostalgia.workplane_from_cursor", text="From 3D Cursor", icon='PIVOT_CURSOR')
        pie.operator("nostalgia.workplane_lock_current", text="Lock Current", icon='LOCKED')
        op = pie.operator("nostalgia.workplane_transform", text="Rotate 90° X", icon='DRIVER_ROTATIONAL_DIFFERENCE')
        op.axis = 'X'
        pie.prop(wp, "show_grid", icon='GRID')
        pie.menu("NST_MT_add_primitive", icon='MESH_CUBE')


class NST_MT_pie_action_center(bpy.types.Menu):
    bl_label = "Action Center"
    bl_idname = "NST_MT_pie_action_center"

    def draw(self, context):
        pie = self.layout.menu_pie()
        for key, label, _desc, icon, _index in ACTION_CENTER_ITEMS:
            pie.operator("nostalgia.set_action_center", text=label, icon=icon).center = key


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


class NST_PT_main(bpy.types.Panel):
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Nostalgia"
    bl_label = "Nostalgia"

    def draw(self, context):
        layout = self.layout
        _draw_modo_toggle(layout, context)
        prefs = get_prefs(context)
        if prefs is not None and not prefs.modo_mode:
            layout.label(text="Blender mode: stock hotkeys", icon='INFO')


class NST_PT_workplane(bpy.types.Panel):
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
            row.label(text="Locked", icon='LOCKED')
        else:
            row.label(text="Auto (follows view)", icon='UNLOCKED')

        col = layout.column(align=True)
        col.operator("nostalgia.workplane_align_selection", icon='RESTRICT_SELECT_OFF')
        col.operator("nostalgia.workplane_align_view", icon='VIEW_CAMERA')
        col.operator("nostalgia.workplane_from_cursor", icon='PIVOT_CURSOR')
        col.operator("nostalgia.workplane_lock_current", icon='LOCKED')
        col.operator("nostalgia.workplane_reset", icon='LOOP_BACK')

        row = layout.row(align=True)
        for axis in ('X', 'Y', 'Z'):
            op = row.operator("nostalgia.workplane_transform", text=f"Rot {axis}")
            op.axis = axis

        col = layout.column()
        col.prop(wp, "show_grid")
        sub = col.column(align=True)
        sub.active = wp.show_grid
        sub.prop(wp, "grid_size")
        sub.prop(wp, "grid_lines")


class NST_PT_falloff(bpy.types.Panel):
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


class NST_PT_action_center(bpy.types.Panel):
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


class NST_PT_modeling(bpy.types.Panel):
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
    NST_MT_pie_workplane,
    NST_MT_pie_action_center,
    NST_MT_pie_falloff,
    NST_PT_main,
    NST_PT_workplane,
    NST_PT_falloff,
    NST_PT_action_center,
    NST_PT_modeling,
)
