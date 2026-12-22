# SPDX-License-Identifier: GPL-3.0-or-later
"""Modo selection modes (1/2/3/5, Space), SubD toggle (Tab) and context tools."""

import bpy
from bpy.props import EnumProperty

from .prefs import get_prefs

SUBD_MODIFIER_NAME = "SubD (Nostalgia)"
COMPONENT_CYCLE = ('VERT', 'EDGE', 'FACE')


def _current_component(context):
    mode = context.tool_settings.mesh_select_mode
    if mode[2]:
        return 'FACE'
    if mode[1]:
        return 'EDGE'
    return 'VERT'


def set_selection_mode(operator, context, mode):
    if mode == 'ITEM':
        if context.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        return {'FINISHED'}

    if context.mode != 'EDIT_MESH':
        obj = context.active_object
        if obj is None or obj.type != 'MESH':
            operator.report({'INFO'}, "Make a mesh active to edit its components")
            return {'CANCELLED'}
        bpy.ops.object.mode_set(mode='EDIT')

    bpy.ops.mesh.select_mode(type=mode)
    return {'FINISHED'}


class NST_OT_select_mode(bpy.types.Operator):
    """Modo selection mode: Vertices, Edges, Polygons or Items"""
    bl_idname = "nostalgia.select_mode"
    bl_label = "Selection Mode"
    bl_options = {'REGISTER', 'UNDO'}

    mode: EnumProperty(
        name="Mode",
        items=(
            ('VERT', "Vertices", "", 'VERTEXSEL', 0),
            ('EDGE', "Edges", "", 'EDGESEL', 1),
            ('FACE', "Polygons", "", 'FACESEL', 2),
            ('ITEM', "Items", "", 'OBJECT_DATA', 3),
        ),
        default='VERT',
    )

    def execute(self, context):
        return set_selection_mode(self, context, self.mode)


class NST_OT_cycle_select_mode(bpy.types.Operator):
    """Cycle Vertices > Edges > Polygons (Modo Space bar)"""
    bl_idname = "nostalgia.cycle_select_mode"
    bl_label = "Cycle Selection Mode"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        if context.mode != 'EDIT_MESH':
            return set_selection_mode(self, context, 'VERT')
        current = _current_component(context)
        index = COMPONENT_CYCLE.index(current)
        following = COMPONENT_CYCLE[(index + 1) % len(COMPONENT_CYCLE)]
        return set_selection_mode(self, context, following)


class NST_OT_toggle_subd(bpy.types.Operator):
    """Toggle subdivision surface preview on the selected meshes (Modo Tab)"""
    bl_idname = "nostalgia.toggle_subd"
    bl_label = "Toggle SubD"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        if context.mode == 'EDIT_MESH':
            objects = list(context.objects_in_mode)
        else:
            objects = list(context.selected_objects)
            if not objects and context.active_object is not None:
                objects = [context.active_object]
        objects = [ob for ob in objects if ob.type == 'MESH']
        if not objects:
            self.report({'INFO'}, "No mesh selected")
            return {'CANCELLED'}

        enable = False
        for ob in objects:
            mod = ob.modifiers.get(SUBD_MODIFIER_NAME)
            if mod is None or not mod.show_viewport:
                enable = True
                break

        prefs = get_prefs(context)
        levels = prefs.subd_levels if prefs is not None else 2
        for ob in objects:
            mod = ob.modifiers.get(SUBD_MODIFIER_NAME)
            if mod is None:
                if not enable:
                    continue
                mod = ob.modifiers.new(SUBD_MODIFIER_NAME, 'SUBSURF')
                mod.levels = levels
                mod.render_levels = levels
                mod.show_on_cage = False
            mod.show_viewport = enable
            mod.show_in_editmode = enable
        return {'FINISHED'}


class NST_OT_context_bevel(bpy.types.Operator):
    """Modo-style Bevel: Polygon Bevel tool in polygon mode, edge or vertex bevel otherwise"""
    bl_idname = "nostalgia.context_bevel"
    bl_label = "Bevel"

    @classmethod
    def poll(cls, context):
        return context.mode == 'EDIT_MESH'

    def invoke(self, context, event):
        component = _current_component(context)
        prefs = get_prefs(context)
        if component == 'FACE' and prefs is not None and prefs.use_nostalgia_handles:
            bpy.ops.nostalgia.polygon_bevel_tool()
        elif component == 'FACE':
            bpy.ops.mesh.inset('INVOKE_DEFAULT')
        elif component == 'EDGE':
            bpy.ops.mesh.bevel('INVOKE_DEFAULT', affect='EDGES')
        else:
            bpy.ops.mesh.bevel('INVOKE_DEFAULT', affect='VERTICES')
        return {'FINISHED'}

    def execute(self, context):
        return self.invoke(context, None)


class NST_OT_context_delete(bpy.types.Operator):
    """Delete the selected components of the current selection type (Modo Delete)"""
    bl_idname = "nostalgia.context_delete"
    bl_label = "Delete Components"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.mode == 'EDIT_MESH'

    def execute(self, context):
        bpy.ops.mesh.delete(type=_current_component(context))
        return {'FINISHED'}


classes = (
    NST_OT_select_mode,
    NST_OT_cycle_select_mode,
    NST_OT_toggle_subd,
    NST_OT_context_bevel,
    NST_OT_context_delete,
)
