# SPDX-License-Identifier: GPL-3.0-or-later
"""Add primitives aligned to the workplane."""

import bpy
from bpy.props import BoolProperty, EnumProperty
from mathutils import Vector

from . import workplane

# primitive id -> (label, icon, operator name, offset along normal to rest on plane)
PRIMITIVES = {
    'CUBE': ("Cube", 'MESH_CUBE', "primitive_cube_add", 1.0),
    'PLANE': ("Plane", 'MESH_PLANE', "primitive_plane_add", 0.0),
    'CYLINDER': ("Cylinder", 'MESH_CYLINDER', "primitive_cylinder_add", 1.0),
    'UV_SPHERE': ("Sphere", 'MESH_UVSPHERE', "primitive_uv_sphere_add", 1.0),
    'ICO_SPHERE': ("Ico Sphere", 'MESH_ICOSPHERE', "primitive_ico_sphere_add", 1.0),
    'CONE': ("Cone", 'MESH_CONE', "primitive_cone_add", 1.0),
    'TORUS': ("Torus", 'MESH_TORUS', "primitive_torus_add", 0.25),
}

PRIMITIVE_ITEMS = tuple(
    (key, value[0], "", value[1], index)
    for index, (key, value) in enumerate(PRIMITIVES.items())
)


class NST_OT_add_primitive(bpy.types.Operator):
    """Add a primitive lying on the current workplane"""
    bl_idname = "nostalgia.add_primitive"
    bl_label = "Add Primitive on Workplane"
    bl_options = {'REGISTER', 'UNDO'}

    primitive: EnumProperty(name="Primitive", items=PRIMITIVE_ITEMS, default='CUBE')
    rest_on_plane: BoolProperty(
        name="Rest on Workplane",
        description="Place the primitive on top of the workplane instead of centered on it",
        default=True,
    )

    @classmethod
    def poll(cls, context):
        return context.mode in {'OBJECT', 'EDIT_MESH'}

    def execute(self, context):
        _label, _icon, op_name, rest_offset = PRIMITIVES[self.primitive]
        matrix = workplane.effective_matrix(context)
        offset = rest_offset if self.rest_on_plane else 0.0
        location = matrix @ Vector((0.0, 0.0, offset))
        rotation = matrix.to_quaternion().to_euler()

        operator = getattr(bpy.ops.mesh, op_name)
        operator(align='WORLD', location=location, rotation=rotation)
        return {'FINISHED'}


classes = (
    NST_OT_add_primitive,
)
