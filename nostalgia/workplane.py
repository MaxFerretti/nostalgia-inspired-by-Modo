# SPDX-License-Identifier: GPL-3.0-or-later
"""Modo-style workplane.

Two states, as in Modo:
  * AUTO   - the plane follows the view: it snaps to the world plane (XY, XZ, YZ)
             that faces the camera most directly, always through the world origin.
  * LOCKED - an arbitrary plane (origin + axes) set by aligning to a selection,
             the view, the 3D cursor, or by rotating/offsetting it.

Blender has no workplane concept, so the plane is mirrored into:
  * the 3D cursor (used by Add, interactive Add tools and the Cursor pivot),
  * a custom transform orientation named "Workplane".
"""

import bmesh
import bpy
from bpy.props import (
    BoolProperty,
    EnumProperty,
    FloatProperty,
    FloatVectorProperty,
    IntProperty,
)
from mathutils import Matrix, Vector

from .prefs import get_prefs

ORIENTATION_NAME = "Workplane"
EPSILON = 1e-6

_IDENTITY_FLAT = (
    1.0, 0.0, 0.0, 0.0,
    0.0, 1.0, 0.0, 0.0,
    0.0, 0.0, 1.0, 0.0,
    0.0, 0.0, 0.0, 1.0,
)

# World planes used by the AUTO workplane, indexed by the dominant view axis.
_AUTO_PLANES = (
    # View mostly along X -> YZ plane (X: world Y, Y: world Z, normal: world X)
    Matrix(((0.0, 0.0, 1.0, 0.0),
            (1.0, 0.0, 0.0, 0.0),
            (0.0, 1.0, 0.0, 0.0),
            (0.0, 0.0, 0.0, 1.0))),
    # View mostly along Y -> XZ plane (X: world X, Y: world Z, normal: -world Y)
    Matrix(((1.0, 0.0, 0.0, 0.0),
            (0.0, 0.0, -1.0, 0.0),
            (0.0, 1.0, 0.0, 0.0),
            (0.0, 0.0, 0.0, 1.0))),
    # View mostly along Z -> XY plane
    Matrix.Identity(4),
)

_FLIP_NORMAL = Matrix.Diagonal((1.0, -1.0, -1.0, 1.0))


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------

def _redraw(self, context):
    tag_redraw_all(context)


def tag_redraw_all(context):
    wm = context.window_manager
    if wm is None:
        return
    for window in wm.windows:
        for area in window.screen.areas:
            if area.type == 'VIEW_3D':
                area.tag_redraw()


def get_rv3d(context):
    rv3d = getattr(context, "region_data", None)
    if isinstance(rv3d, bpy.types.RegionView3D):
        return rv3d
    space = getattr(context, "space_data", None)
    if space is not None and space.type == 'VIEW_3D':
        return space.region_3d
    return None


def build_matrix(origin, normal, tangent=None):
    """Orthonormal matrix with Z = normal, X = tangent projected on the plane."""
    z = Vector(normal)
    if z.length < EPSILON:
        z = Vector((0.0, 0.0, 1.0))
    z.normalize()

    x = Vector((0.0, 0.0, 0.0))
    if tangent is not None:
        t = Vector(tangent)
        x = t - z * t.dot(z)
    if x.length < EPSILON:
        x = z.orthogonal()
    x.normalize()

    y = z.cross(x)
    o = Vector(origin)
    return Matrix((
        (x.x, y.x, z.x, o.x),
        (x.y, y.y, z.y, o.y),
        (x.z, y.z, z.z, o.z),
        (0.0, 0.0, 0.0, 1.0),
    ))


def strip_scale(matrix):
    loc, rot, _scale = matrix.decompose()
    return Matrix.LocRotScale(loc, rot, None)


def auto_matrix_for_view(rv3d):
    view_dir = rv3d.view_rotation @ Vector((0.0, 0.0, -1.0))
    components = [abs(c) for c in view_dir]
    index = components.index(max(components))
    base = _AUTO_PLANES[index]
    normal = base.col[2].xyz
    if normal.dot(view_dir) > 0.0:
        return base @ _FLIP_NORMAL
    return base.copy()


def effective_matrix(context, rv3d=None):
    """The workplane as it is right now (AUTO depends on the view)."""
    wp = context.scene.nostalgia_workplane
    if wp.mode == 'LOCKED':
        return wp.get_matrix()
    if rv3d is None:
        rv3d = get_rv3d(context)
    if rv3d is None:
        return Matrix.Identity(4)
    return auto_matrix_for_view(rv3d)


def _find_view3d(context):
    wm = context.window_manager
    if wm is None:
        return None
    for window in wm.windows:
        for area in window.screen.areas:
            if area.type != 'VIEW_3D':
                continue
            for region in area.regions:
                if region.type == 'WINDOW':
                    return window, area, region
    return None


def write_orientation(context, matrix3):
    """Create/update the 'Workplane' custom transform orientation."""
    scene = context.scene
    slot = scene.transform_orientation_slots[0]
    previous = slot.type
    try:
        slot.type = ORIENTATION_NAME
    except TypeError:
        found = _find_view3d(context)
        if found is None:
            return False
        window, area, region = found
        with context.temp_override(window=window, area=area, region=region):
            bpy.ops.transform.create_orientation(
                name=ORIENTATION_NAME,
                use_view=True,
                use=False,
                overwrite=True,
            )
        try:
            slot.type = ORIENTATION_NAME
        except TypeError:
            return False

    slot.custom_orientation.matrix = matrix3
    if previous != ORIENTATION_NAME:
        slot.type = previous
    return True


def apply_floor_visibility(context):
    prefs = get_prefs(context)
    hide = False
    if prefs is not None and prefs.modo_mode and prefs.replace_blender_grid:
        hide = context.scene.nostalgia_workplane.show_grid
    wm = context.window_manager
    if wm is None:
        return
    for window in wm.windows:
        for area in window.screen.areas:
            if area.type != 'VIEW_3D':
                continue
            for space in area.spaces:
                if space.type == 'VIEW_3D':
                    space.overlay.show_floor = not hide
                    space.overlay.show_axis_x = not hide
                    space.overlay.show_axis_y = not hide


def sync_to_blender(context):
    """Mirror the workplane into the 3D cursor and the transform orientation."""
    prefs = get_prefs(context)
    if prefs is None or not prefs.modo_mode:
        tag_redraw_all(context)
        return

    scene = context.scene
    wp = scene.nostalgia_workplane
    if wp.mode == 'LOCKED':
        matrix = wp.get_matrix()
    else:
        matrix = Matrix.Identity(4)

    if prefs.sync_cursor and scene.nostalgia_action_center != 'ORIGIN':
        scene.cursor.matrix = matrix
    if prefs.sync_orientation:
        write_orientation(context, matrix.to_3x3())

    apply_floor_visibility(context)
    tag_redraw_all(context)


# --------------------------------------------------------------------------
# Selection analysis
# --------------------------------------------------------------------------

def _fit_plane(points):
    """Least-squares plane through points. Returns (normal, main direction)."""
    import numpy as np

    pts = np.array([p[:] for p in points], dtype=float)
    centered = pts - pts.mean(axis=0)
    _u, _s, vt = np.linalg.svd(centered)
    return Vector(vt[2]), Vector(vt[0])


def _gather_edit_selection(context):
    faces = []
    edges = []
    verts = []
    for ob in context.objects_in_mode:
        if ob.type != 'MESH':
            continue
        mw = ob.matrix_world
        nm = mw.to_3x3().inverted_safe().transposed()
        bm = bmesh.from_edit_mesh(ob.data)
        active_face = bm.faces.active

        for face in bm.faces:
            if not face.select:
                continue
            longest = max(face.edges, key=lambda e: e.calc_length())
            tangent = (mw @ longest.verts[1].co) - (mw @ longest.verts[0].co)
            entry = (mw @ face.calc_center_median(), (nm @ face.normal).normalized(), tangent)
            if face is active_face:
                faces.insert(0, entry)
            else:
                faces.append(entry)

        for edge in bm.edges:
            if not edge.select:
                continue
            a = mw @ edge.verts[0].co
            b = mw @ edge.verts[1].co
            normal = Vector((0.0, 0.0, 0.0))
            for link_face in edge.link_faces:
                normal += nm @ link_face.normal
            edges.append(((a + b) * 0.5, normal, b - a, a, b))

        for vert in bm.verts:
            if vert.select:
                verts.append(mw @ vert.co)
    return faces, edges, verts


def _average(points):
    total = Vector((0.0, 0.0, 0.0))
    for p in points:
        total += p
    return total / len(points)


def matrix_from_selection(context, current):
    rv3d = get_rv3d(context)
    view_z = None
    if rv3d is not None:
        view_z = rv3d.view_rotation @ Vector((0.0, 0.0, 1.0))

    if context.mode != 'EDIT_MESH':
        obj = context.active_object
        if obj is None:
            return None
        return strip_scale(obj.matrix_world)

    faces, edges, verts = _gather_edit_selection(context)
    face_based = False

    if faces:
        origin = _average([f[0] for f in faces])
        normal = Vector((0.0, 0.0, 0.0))
        for f in faces:
            normal += f[1]
        tangent = faces[0][2]
        face_based = True
    elif edges:
        origin = _average([e[0] for e in edges])
        normal = Vector((0.0, 0.0, 0.0))
        for e in edges:
            normal += e[1]
        tangent = edges[0][2]
        if normal.length < EPSILON and len(edges) > 1:
            points = []
            for e in edges:
                points.append(e[3])
                points.append(e[4])
            normal, _main = _fit_plane(points)
    elif verts:
        origin = _average(verts)
        if len(verts) >= 3:
            normal, tangent = _fit_plane(verts)
        elif len(verts) == 2:
            tangent = verts[1] - verts[0]
            normal = view_z if view_z is not None else Vector((0.0, 0.0, 1.0))
        else:
            result = current.copy()
            result.translation = origin
            return result
    else:
        return None

    if normal.length < EPSILON:
        normal = view_z if view_z is not None else Vector((0.0, 0.0, 1.0))

    # Fitted planes have no intrinsic side: point them at the viewer.
    if not face_based and view_z is not None and normal.dot(view_z) < 0.0:
        normal = -normal

    return build_matrix(origin, normal, tangent)


# --------------------------------------------------------------------------
# Property group
# --------------------------------------------------------------------------

class NST_WorkplaneSettings(bpy.types.PropertyGroup):
    mode: EnumProperty(
        name="Workplane Mode",
        items=(
            ('AUTO', "Auto", "The workplane follows the view and snaps to the closest world plane"),
            ('LOCKED', "Locked", "The workplane stays where it was aligned"),
        ),
        default='AUTO',
        update=_redraw,
    )
    # Stored row-major, flat, to avoid MATRIX-subtype transposition surprises.
    matrix_flat: FloatVectorProperty(size=16, default=_IDENTITY_FLAT)

    show_grid: BoolProperty(
        name="Show Grid",
        default=True,
        update=lambda self, context: (apply_floor_visibility(context), tag_redraw_all(context)),
    )
    grid_size: FloatProperty(
        name="Grid Spacing",
        default=1.0,
        min=0.0001,
        soft_max=100.0,
        subtype='DISTANCE',
        unit='LENGTH',
        update=_redraw,
    )
    grid_lines: IntProperty(
        name="Grid Lines",
        description="Number of lines on each side of the workplane origin",
        default=10,
        min=1,
        max=200,
        update=_redraw,
    )

    def get_matrix(self):
        f = self.matrix_flat
        return Matrix((f[0:4], f[4:8], f[8:12], f[12:16]))

    def set_matrix(self, matrix):
        flat = []
        for row in range(4):
            for col in range(4):
                flat.append(matrix[row][col])
        self.matrix_flat = flat


# --------------------------------------------------------------------------
# Operators
# --------------------------------------------------------------------------

def _lock(context, matrix):
    wp = context.scene.nostalgia_workplane
    wp.set_matrix(matrix)
    wp.mode = 'LOCKED'
    sync_to_blender(context)


class NST_OT_workplane_align_selection(bpy.types.Operator):
    """Align the workplane to the selected components (or the active object)"""
    bl_idname = "nostalgia.workplane_align_selection"
    bl_label = "Align Workplane to Selection"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        current = effective_matrix(context)
        matrix = matrix_from_selection(context, current)
        if matrix is None:
            self.report({'WARNING'}, "Nothing selected")
            return {'CANCELLED'}
        _lock(context, matrix)
        return {'FINISHED'}


class NST_OT_workplane_reset(bpy.types.Operator):
    """Reset the workplane to automatic (follows the view)"""
    bl_idname = "nostalgia.workplane_reset"
    bl_label = "Reset Workplane"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        wp = context.scene.nostalgia_workplane
        wp.set_matrix(Matrix.Identity(4))
        wp.mode = 'AUTO'
        sync_to_blender(context)
        return {'FINISHED'}


class NST_OT_workplane_align_view(bpy.types.Operator):
    """Align the workplane to the screen, keeping its origin"""
    bl_idname = "nostalgia.workplane_align_view"
    bl_label = "Align Workplane to View"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return get_rv3d(context) is not None

    def execute(self, context):
        rv3d = get_rv3d(context)
        current = effective_matrix(context, rv3d)
        normal = rv3d.view_rotation @ Vector((0.0, 0.0, 1.0))
        tangent = rv3d.view_rotation @ Vector((1.0, 0.0, 0.0))
        _lock(context, build_matrix(current.translation, normal, tangent))
        return {'FINISHED'}


class NST_OT_workplane_from_cursor(bpy.types.Operator):
    """Use the 3D cursor position and rotation as the workplane"""
    bl_idname = "nostalgia.workplane_from_cursor"
    bl_label = "Workplane from 3D Cursor"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        _lock(context, strip_scale(context.scene.cursor.matrix))
        return {'FINISHED'}


class NST_OT_workplane_lock_current(bpy.types.Operator):
    """Freeze the automatic workplane in its current orientation"""
    bl_idname = "nostalgia.workplane_lock_current"
    bl_label = "Lock Workplane"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        _lock(context, effective_matrix(context))
        return {'FINISHED'}


class NST_OT_workplane_transform(bpy.types.Operator):
    """Rotate and/or offset the workplane in its own space"""
    bl_idname = "nostalgia.workplane_transform"
    bl_label = "Transform Workplane"
    bl_options = {'REGISTER', 'UNDO'}

    axis: EnumProperty(
        name="Axis",
        items=(('X', "X", ""), ('Y', "Y", ""), ('Z', "Z", "")),
        default='X',
    )
    angle: FloatProperty(name="Angle", subtype='ANGLE', default=1.5707963267948966)
    offset: FloatProperty(name="Offset", description="Move along the workplane normal",
                          subtype='DISTANCE', unit='LENGTH', default=0.0)
    use_dialog: BoolProperty(options={'HIDDEN', 'SKIP_SAVE'})

    def invoke(self, context, event):
        if self.use_dialog:
            self.angle = 0.0
            return context.window_manager.invoke_props_dialog(self)
        return self.execute(context)

    def execute(self, context):
        matrix = effective_matrix(context)
        matrix = matrix @ Matrix.Rotation(self.angle, 4, self.axis)
        matrix = matrix @ Matrix.Translation((0.0, 0.0, self.offset))
        _lock(context, matrix)
        return {'FINISHED'}


class NST_OT_view_workplane(bpy.types.Operator):
    """Look straight down at the workplane"""
    bl_idname = "nostalgia.view_workplane"
    bl_label = "View Workplane"

    @classmethod
    def poll(cls, context):
        return get_rv3d(context) is not None

    def execute(self, context):
        rv3d = get_rv3d(context)
        matrix = effective_matrix(context, rv3d)
        rv3d.view_rotation = matrix.to_quaternion()
        rv3d.view_location = matrix.translation
        tag_redraw_all(context)
        return {'FINISHED'}


classes = (
    NST_WorkplaneSettings,
    NST_OT_workplane_align_selection,
    NST_OT_workplane_reset,
    NST_OT_workplane_align_view,
    NST_OT_workplane_from_cursor,
    NST_OT_workplane_lock_current,
    NST_OT_workplane_transform,
    NST_OT_view_workplane,
)
