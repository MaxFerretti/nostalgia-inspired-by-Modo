# SPDX-License-Identifier: GPL-3.0-or-later
"""Modo Action Centers mapped onto Blender pivot point + transform orientation.

Modo couples "where" (center) and "which axes" (axis) into one choice.
Blender keeps them separate, so each preset sets both.
"""

import bpy
from bpy.props import EnumProperty

from . import workplane

ACTION_CENTER_ITEMS = (
    ('AUTO', "Automatic", "Median of selection; workplane axes when locked, otherwise global", 'PIVOT_MEDIAN', 0),
    ('SELECTION', "Selection", "Median of selection, axes from selection normal", 'ORIENTATION_NORMAL', 1),
    ('SELECTION_AUTO_AXIS', "Selection Center Auto Axis", "Median of selection, global axes", 'ORIENTATION_GLOBAL', 2),
    ('ELEMENT', "Element", "Active element, its normal as axes", 'PIVOT_ACTIVE', 3),
    ('LOCAL', "Local", "Each island/object around its own center", 'PIVOT_INDIVIDUAL', 4),
    ('ORIGIN', "Origin", "World origin, global axes (uses the 3D cursor)", 'WORLD', 5),
    ('WORKPLANE', "Workplane", "Workplane origin and axes", 'GRID', 6),
)


def _set_orientation(context, slot, kind):
    if kind == ORIENTATION_WORKPLANE:
        matrix = context.scene.nostalgia_workplane.get_matrix()
        if context.scene.nostalgia_workplane.mode != 'LOCKED':
            matrix = matrix.Identity(4)
        if workplane.write_orientation(context, matrix.to_3x3()):
            slot.type = workplane.ORIENTATION_NAME
            return
        kind = 'GLOBAL'
    slot.type = kind


ORIENTATION_WORKPLANE = "__WORKPLANE__"


def apply_action_center(context, key):
    scene = context.scene
    ts = scene.tool_settings
    slot = scene.transform_orientation_slots[0]
    wp = scene.nostalgia_workplane
    in_edit = context.mode == 'EDIT_MESH'
    previous = scene.nostalgia_action_center
    scene.nostalgia_action_center = key

    if key == 'AUTO':
        ts.transform_pivot_point = 'MEDIAN_POINT'
        if wp.mode == 'LOCKED':
            _set_orientation(context, slot, ORIENTATION_WORKPLANE)
        else:
            _set_orientation(context, slot, 'GLOBAL')
    elif key == 'SELECTION':
        ts.transform_pivot_point = 'MEDIAN_POINT'
        _set_orientation(context, slot, 'NORMAL' if in_edit else 'LOCAL')
    elif key == 'SELECTION_AUTO_AXIS':
        ts.transform_pivot_point = 'MEDIAN_POINT'
        _set_orientation(context, slot, 'GLOBAL')
    elif key == 'ELEMENT':
        ts.transform_pivot_point = 'ACTIVE_ELEMENT'
        _set_orientation(context, slot, 'NORMAL' if in_edit else 'LOCAL')
    elif key == 'LOCAL':
        ts.transform_pivot_point = 'INDIVIDUAL_ORIGINS'
        _set_orientation(context, slot, 'NORMAL' if in_edit else 'LOCAL')
    elif key == 'ORIGIN':
        scene.cursor.matrix = scene.cursor.matrix.Identity(4)
        ts.transform_pivot_point = 'CURSOR'
        _set_orientation(context, slot, 'GLOBAL')
    elif key == 'WORKPLANE':
        ts.transform_pivot_point = 'CURSOR'
        _set_orientation(context, slot, ORIENTATION_WORKPLANE)

    # Leaving ORIGIN: put the cursor back on the workplane.
    if previous == 'ORIGIN' and key != 'ORIGIN':
        workplane.sync_to_blender(context)


class NST_OT_set_action_center(bpy.types.Operator):
    """Set a Modo-style Action Center (pivot point + transform orientation)"""
    bl_idname = "nostalgia.set_action_center"
    bl_label = "Set Action Center"
    bl_options = {'REGISTER', 'UNDO'}

    center: EnumProperty(name="Action Center", items=ACTION_CENTER_ITEMS, default='AUTO')

    def execute(self, context):
        apply_action_center(context, self.center)
        return {'FINISHED'}


classes = (
    NST_OT_set_action_center,
)
