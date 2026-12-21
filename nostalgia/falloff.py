# SPDX-License-Identifier: GPL-3.0-or-later
"""Modo-style falloffs.

  * ELEMENT   -> Blender Proportional Editing (connected). Native, interactive.
  * LINEAR    -> 100% at Start, 0% at End, along the segment Start->End.
  * RADIAL    -> 100% at Center, 0% on the surface of an ellipsoid (world axes).
  * SELECTION -> 100% on the selection, fading over N edge steps outside it.

LINEAR / RADIAL / SELECTION are not known to Blender's transform system, so
they are applied by NST_OT_falloff_transform, a modal Move/Rotate/Scale that
weights every element. Rotation scales the angle by the weight (twist), scale
scales the factor, move scales the offset.
"""

import math

import bmesh
import bpy
import numpy as np
from bpy.props import BoolProperty, EnumProperty, FloatProperty, FloatVectorProperty, IntProperty
from bpy_extras import view3d_utils
from mathutils import Matrix, Vector, geometry

from . import handles, workplane
from .prefs import get_prefs

FALLOFF_TYPES = (
    ('NONE', "None", "No falloff: tools affect the selection uniformly", 'X', 0),
    ('LINEAR', "Linear", "Strength fades from Start (100%) to End (0%)", 'IPO_LINEAR', 1),
    ('RADIAL', "Radial", "Strength fades from the Center to the ellipsoid surface", 'SPHERECURVE', 2),
    ('ELEMENT', "Element", "Blender Proportional Editing (connected) around the selection", 'PROP_CON', 3),
    ('SELECTION', "Selection", "Full on the selection, fading over N edge steps outside it",
     'RESTRICT_SELECT_OFF', 4),
)

SHAPES = (
    ('LINEAR', "Linear", "Constant fade"),
    ('EASE_IN', "Ease-In", "Slow start, fast end (x²)"),
    ('EASE_OUT', "Ease-Out", "Fast start, slow end"),
    ('SMOOTH', "Smooth", "Smoothstep"),
)

# Falloffs computed by this add-on (everything except NONE and ELEMENT).
CUSTOM_TYPES = {'LINEAR', 'RADIAL', 'SELECTION'}

# Closest Blender proportional curves for ELEMENT.
_PROPORTIONAL_CURVE = {
    'LINEAR': 'LINEAR',
    'EASE_IN': 'SHARP',
    'EASE_OUT': 'ROOT',
    'SMOOTH': 'SMOOTH',
}

PREVIEW_VERTEX_LIMIT = 100000
EPSILON = 1e-9


# --------------------------------------------------------------------------
# Settings
# --------------------------------------------------------------------------

def sync_proportional(context):
    """Drive Blender Proportional Editing from the ELEMENT falloff."""
    settings = context.scene.nostalgia_falloff
    ts = context.scene.tool_settings
    is_element = settings.type == 'ELEMENT'

    if is_element:
        ts.use_proportional_edit = True
        ts.use_proportional_edit_objects = True
        ts.use_proportional_connected = True
        ts.proportional_edit_falloff = _PROPORTIONAL_CURVE[settings.shape]
        ts.proportional_size = settings.element_radius
    elif settings.was_element:
        # Only switch it off if we were the ones who switched it on.
        ts.use_proportional_edit = False
        ts.use_proportional_edit_objects = False
    settings.was_element = is_element


def _on_settings_changed(self, context):
    sync_proportional(context)
    workplane.tag_redraw_all(context)


def _on_display_changed(self, context):
    workplane.tag_redraw_all(context)


class NST_FalloffSettings(bpy.types.PropertyGroup):
    type: EnumProperty(name="Falloff", items=FALLOFF_TYPES, default='NONE', update=_on_settings_changed)
    shape: EnumProperty(name="Shape", items=SHAPES, default='LINEAR', update=_on_settings_changed)
    invert: BoolProperty(name="Invert", default=False, update=_on_display_changed)
    show_weights: BoolProperty(name="Show Weights", description="Preview per-vertex strength in the viewport",
                               default=True, update=_on_display_changed)
    fit_on_set: BoolProperty(name="Auto Size",
                             description="Fit Linear/Radial to the selection when the falloff is chosen",
                             default=True)

    linear_start: FloatVectorProperty(name="Start", subtype='TRANSLATION', unit='LENGTH',
                                      default=(0.0, 0.0, -1.0), update=_on_display_changed)
    linear_end: FloatVectorProperty(name="End", subtype='TRANSLATION', unit='LENGTH',
                                    default=(0.0, 0.0, 1.0), update=_on_display_changed)

    radial_center: FloatVectorProperty(name="Center", subtype='TRANSLATION', unit='LENGTH',
                                       default=(0.0, 0.0, 0.0), update=_on_display_changed)
    radial_size: FloatVectorProperty(name="Size", subtype='XYZ', unit='LENGTH', min=0.0001,
                                     default=(1.0, 1.0, 1.0), update=_on_display_changed)

    selection_steps: IntProperty(name="Steps", description="Edge steps over which strength fades to zero",
                                 default=3, min=1, max=100, update=_on_display_changed)

    element_radius: FloatProperty(name="Radius", subtype='DISTANCE', unit='LENGTH', min=0.0001,
                                  default=1.0, update=_on_settings_changed)

    was_element: BoolProperty(options={'HIDDEN'})


# --------------------------------------------------------------------------
# Weights
# --------------------------------------------------------------------------

def apply_shape(x, shape):
    x = np.clip(x, 0.0, 1.0)
    if shape == 'EASE_IN':
        return x * x
    if shape == 'EASE_OUT':
        return 1.0 - (1.0 - x) ** 2
    if shape == 'SMOOTH':
        return x * x * (3.0 - 2.0 * x)
    return x


def _linear_strength(settings, points):
    a = np.array(settings.linear_start, dtype=float)
    b = np.array(settings.linear_end, dtype=float)
    ab = b - a
    length_sq = float(ab @ ab)
    if length_sq < EPSILON:
        return np.ones(len(points))
    t = ((points - a) @ ab) / length_sq
    return 1.0 - np.clip(t, 0.0, 1.0)


def _radial_strength(settings, points):
    center = np.array(settings.radial_center, dtype=float)
    size = np.maximum(np.array(settings.radial_size, dtype=float), 1e-6)
    distance = np.linalg.norm((points - center) / size, axis=1)
    return 1.0 - np.clip(distance, 0.0, 1.0)


def selection_step_distance(bm, steps):
    """Edge-step distance from the selected vertices, up to `steps`."""
    bm.verts.index_update()
    distance = np.full(len(bm.verts), -1, dtype=int)
    frontier = [v for v in bm.verts if v.select and not v.hide]
    for v in frontier:
        distance[v.index] = 0
    for step in range(1, steps + 1):
        following = []
        for v in frontier:
            for edge in v.link_edges:
                other = edge.other_vert(v)
                if other.hide:
                    continue
                if distance[other.index] < 0:
                    distance[other.index] = step
                    following.append(other)
        frontier = following
        if not frontier:
            break
    return distance


def compute_weights(settings, points, selected, bm=None):
    """Per-point strength in [0, 1]. Unaffected points get 0."""
    count = len(points)
    kind = settings.type
    if count == 0:
        return np.zeros(0)

    if kind == 'LINEAR':
        raw = _linear_strength(settings, points)
    elif kind == 'RADIAL':
        raw = _radial_strength(settings, points)
    elif kind == 'SELECTION':
        if bm is None:
            raw = np.ones(count)
        else:
            steps = settings.selection_steps
            distance = selection_step_distance(bm, steps)
            raw = np.where(distance >= 0, 1.0 - distance / (steps + 1.0), 0.0)
    else:
        # No falloff (or Element, handled by Blender): exactly the selection.
        return selected.astype(float)

    weights = apply_shape(raw, settings.shape)
    if settings.invert and kind != 'SELECTION':
        weights = 1.0 - weights
    elif settings.invert:
        weights = np.where(raw > 0.0, 1.0 - weights, 0.0)

    # Linear/Radial restrict to the selection when there is one (Modo behaviour);
    # with nothing selected they act on the whole mesh.
    if kind != 'SELECTION' and selected.any():
        weights = np.where(selected, weights, 0.0)
    return weights


# --------------------------------------------------------------------------
# Targets (edit-mode meshes or objects)
# --------------------------------------------------------------------------

def _rotate_points(points, pivot, axis, angles):
    k = axis / max(np.linalg.norm(axis), EPSILON)
    v = points - pivot
    cos = np.cos(angles)[:, None]
    sin = np.sin(angles)[:, None]
    k_cross_v = np.cross(k, v)
    k_dot_v = (v @ k)[:, None]
    return pivot + v * cos + k_cross_v * sin + k[None, :] * k_dot_v * (1.0 - cos)


def transform_points(points, weights, mode, pivot, delta, axis, angle, factor, axial=False):
    """Weighted transform. With axial=True, SCALE only stretches along `axis`."""
    if mode == 'MOVE':
        return points + weights[:, None] * delta
    if mode == 'ROTATE':
        return _rotate_points(points, pivot, axis, angle * weights)
    scales = 1.0 + (factor - 1.0) * weights
    if axial:
        k = axis / max(np.linalg.norm(axis), EPSILON)
        along = (points - pivot) @ k
        return points + k[None, :] * (along * (scales - 1.0))[:, None]
    return pivot + (points - pivot) * scales[:, None]


class MeshTarget:
    def __init__(self, ob, settings):
        self.ob = ob
        self.bm = bmesh.from_edit_mesh(ob.data)
        self.bm.verts.ensure_lookup_table()
        verts = self.bm.verts
        local = np.array([v.co[:] for v in verts], dtype=float).reshape(-1, 3)
        self.selected = np.array([v.select for v in verts], dtype=bool)
        hidden = np.array([v.hide for v in verts], dtype=bool)

        mw = np.array(ob.matrix_world, dtype=float)
        self.inverse = np.linalg.inv(mw)
        self.world = local @ mw[:3, :3].T + mw[:3, 3]

        weights = compute_weights(settings, self.world, self.selected, self.bm)
        weights = np.where(hidden, 0.0, weights)
        self.indices = np.nonzero(weights > 0.0)[0]
        self.weights = weights[self.indices]
        self.original = self.world[self.indices].copy()
        self.original_selected = self.selected[self.indices]

    @property
    def count(self):
        return len(self.indices)

    def _write(self, world_points):
        local = world_points @ self.inverse[:3, :3].T + self.inverse[:3, 3]
        verts = self.bm.verts
        for index, co in zip(self.indices, local):
            verts[int(index)].co = co
        bmesh.update_edit_mesh(self.ob.data, loop_triangles=False, destructive=False)

    def apply(self, mode, pivot, delta, axis, angle, factor, axial=False):
        result = transform_points(self.original, self.weights, mode, pivot, delta, axis, angle, factor, axial)
        self._write(result)

    def restore(self):
        self._write(self.original)


class ObjectTarget:
    def __init__(self, objects, settings):
        selected_set = set(objects)
        self.objects = []
        for ob in objects:
            parent = ob.parent
            skip = False
            while parent is not None:
                if parent in selected_set:
                    skip = True
                    break
                parent = parent.parent
            if not skip:
                self.objects.append(ob)

        self.matrices = [ob.matrix_world.copy() for ob in self.objects]
        points = np.array([m.translation[:] for m in self.matrices], dtype=float).reshape(-1, 3)
        selected = np.ones(len(points), dtype=bool)
        weights = compute_weights(settings, points, selected)
        if settings.type == 'SELECTION':
            weights = np.ones(len(points))
        self.indices = np.nonzero(weights > 0.0)[0]
        self.weights = weights[self.indices]
        self.original = points[self.indices].copy()
        self.original_selected = selected[self.indices]

    @property
    def count(self):
        return len(self.indices)

    def apply(self, mode, pivot, delta, axis, angle, factor, axial=False):
        result = transform_points(self.original, self.weights, mode, pivot, delta, axis, angle, factor, axial)
        axis_vector = Vector(axis).normalized()
        for slot, index in enumerate(self.indices):
            ob = self.objects[int(index)]
            original = self.matrices[int(index)]
            weight = float(self.weights[slot])
            basis = original.to_3x3()
            if mode == 'ROTATE':
                basis = Matrix.Rotation(angle * weight, 3, axis_vector) @ basis
            elif mode == 'SCALE' and axial:
                stretch = Matrix.Identity(3)
                outer = Matrix([[axis_vector[r] * axis_vector[c] for c in range(3)] for r in range(3)])
                for r in range(3):
                    for c in range(3):
                        stretch[r][c] += (factor - 1.0) * weight * outer[r][c]
                basis = stretch @ basis
            elif mode == 'SCALE':
                basis = basis * (1.0 + (factor - 1.0) * weight)
            matrix = basis.to_4x4()
            matrix.translation = Vector(result[slot])
            ob.matrix_world = matrix

    def restore(self):
        for index in self.indices:
            self.objects[int(index)].matrix_world = self.matrices[int(index)]


def gather_targets(context):
    settings = context.scene.nostalgia_falloff
    targets = []
    if context.mode == 'EDIT_MESH':
        for ob in context.objects_in_mode:
            if ob.type == 'MESH':
                targets.append(MeshTarget(ob, settings))
    elif context.mode == 'OBJECT':
        objects = list(context.selected_objects)
        if objects:
            targets.append(ObjectTarget(objects, settings))
    return [t for t in targets if t.count > 0]


def compute_pivot(context, targets):
    scene = context.scene
    if scene.tool_settings.transform_pivot_point == 'CURSOR':
        return Vector(scene.cursor.location)
    selected_points = [t.original[t.original_selected] for t in targets]
    selected_points = [p for p in selected_points if len(p)]
    if selected_points:
        return Vector(np.concatenate(selected_points).mean(axis=0))
    return Vector(np.concatenate([t.original for t in targets]).mean(axis=0))


# --------------------------------------------------------------------------
# Bounds / fitting
# --------------------------------------------------------------------------

def affected_bounds(context):
    points = []
    if context.mode == 'EDIT_MESH':
        for ob in context.objects_in_mode:
            if ob.type != 'MESH':
                continue
            mw = ob.matrix_world
            bm = bmesh.from_edit_mesh(ob.data)
            selected = [mw @ v.co for v in bm.verts if v.select and not v.hide]
            if not selected:
                selected = [mw @ v.co for v in bm.verts if not v.hide]
            points.extend(selected)
    else:
        objects = list(context.selected_objects) or list(context.visible_objects)
        for ob in objects:
            mw = ob.matrix_world
            corners = getattr(ob, "bound_box", None)
            if corners:
                points.extend(mw @ Vector(c) for c in corners)
            else:
                points.append(mw.translation.copy())
    if not points:
        return None
    array = np.array([p[:] for p in points], dtype=float)
    return array.min(axis=0), array.max(axis=0)


def fit_falloff(context, axis='AUTO'):
    settings = context.scene.nostalgia_falloff
    bounds = affected_bounds(context)
    if bounds is None:
        return False
    low, high = bounds
    center = (low + high) * 0.5
    extent = high - low

    if settings.type == 'LINEAR':
        index = int(np.argmax(extent)) if axis == 'AUTO' else "XYZ".index(axis)
        start = center.copy()
        end = center.copy()
        start[index] = low[index]
        end[index] = high[index]
        if extent[index] < 1e-6:
            end[index] = start[index] + 1.0
        settings.linear_start = start
        settings.linear_end = end
    elif settings.type == 'RADIAL':
        half = extent * 0.5
        biggest = max(float(half.max()), 0.5)
        size = np.where(half < biggest * 0.01, biggest, half)
        settings.radial_center = center
        settings.radial_size = size
    elif settings.type == 'ELEMENT':
        settings.element_radius = max(float(extent.max()) * 0.5, 0.01)
    else:
        return False
    return True


# --------------------------------------------------------------------------
# Viewport helpers
# --------------------------------------------------------------------------

def find_window_region(context):
    region = context.region
    if region is not None and region.type == 'WINDOW':
        return region, context.region_data
    area = context.area
    if area is None or area.type != 'VIEW_3D':
        return None, None
    for candidate in area.regions:
        if candidate.type == 'WINDOW':
            return candidate, area.spaces.active.region_3d
    return None, None


def mouse_on_workplane(context, region, rv3d, coord):
    matrix = workplane.effective_matrix(context, rv3d)
    origin = view3d_utils.region_2d_to_origin_3d(region, rv3d, coord)
    direction = view3d_utils.region_2d_to_vector_3d(region, rv3d, coord)
    hit = geometry.intersect_line_plane(origin, origin + direction, matrix.translation, matrix.col[2].xyz)
    if hit is None:
        return view3d_utils.region_2d_to_location_3d(region, rv3d, coord, matrix.translation)
    return hit


# --------------------------------------------------------------------------
# Operators
# --------------------------------------------------------------------------

class NST_OT_set_falloff(bpy.types.Operator):
    """Set the active Modo falloff"""
    bl_idname = "nostalgia.set_falloff"
    bl_label = "Set Falloff"
    bl_options = {'REGISTER', 'UNDO'}

    type: EnumProperty(name="Falloff", items=FALLOFF_TYPES, default='LINEAR')

    def execute(self, context):
        settings = context.scene.nostalgia_falloff
        settings.type = self.type
        if settings.fit_on_set and self.type in {'LINEAR', 'RADIAL', 'ELEMENT'}:
            fit_falloff(context)
        sync_proportional(context)
        workplane.tag_redraw_all(context)
        return {'FINISHED'}


class NST_OT_falloff_fit(bpy.types.Operator):
    """Fit the falloff to the selection (or the whole mesh/scene when nothing is selected)"""
    bl_idname = "nostalgia.falloff_fit"
    bl_label = "Auto Size Falloff"
    bl_options = {'REGISTER', 'UNDO'}

    axis: EnumProperty(
        name="Axis",
        items=(('AUTO', "Longest", ""), ('X', "X", ""), ('Y', "Y", ""), ('Z', "Z", "")),
        default='AUTO',
    )

    def execute(self, context):
        if not fit_falloff(context, self.axis):
            self.report({'INFO'}, "Nothing to fit (choose Linear, Radial or Element)")
            return {'CANCELLED'}
        sync_proportional(context)
        workplane.tag_redraw_all(context)
        return {'FINISHED'}


class NST_OT_falloff_reverse(bpy.types.Operator):
    """Swap Start and End of the Linear falloff"""
    bl_idname = "nostalgia.falloff_reverse"
    bl_label = "Reverse Linear Falloff"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        settings = context.scene.nostalgia_falloff
        start = tuple(settings.linear_start)
        settings.linear_start = settings.linear_end
        settings.linear_end = start
        return {'FINISHED'}


class NST_OT_falloff_from_cursor(bpy.types.Operator):
    """Move a falloff handle to the 3D cursor"""
    bl_idname = "nostalgia.falloff_from_cursor"
    bl_label = "Falloff Handle to Cursor"
    bl_options = {'REGISTER', 'UNDO'}

    handle: EnumProperty(
        name="Handle",
        items=(('START', "Start", ""), ('END', "End", ""), ('CENTER', "Center", "")),
        default='START',
    )

    def execute(self, context):
        settings = context.scene.nostalgia_falloff
        location = context.scene.cursor.location.copy()
        if self.handle == 'START':
            settings.linear_start = location
        elif self.handle == 'END':
            settings.linear_end = location
        else:
            settings.radial_center = location
        return {'FINISHED'}


class NST_OT_falloff_place(bpy.types.Operator):
    """Click-drag on the workplane: Linear goes Start to End, Radial goes Center to radius"""
    bl_idname = "nostalgia.falloff_place"
    bl_label = "Place Falloff"
    bl_options = {'REGISTER', 'UNDO', 'BLOCKING'}

    def invoke(self, context, event):
        region, rv3d = find_window_region(context)
        if region is None:
            self.report({'WARNING'}, "Run it from the 3D viewport")
            return {'CANCELLED'}
        settings = context.scene.nostalgia_falloff
        if settings.type not in {'LINEAR', 'RADIAL'}:
            settings.type = 'LINEAR'
        self._region = region
        self._rv3d = rv3d
        self._dragging = False
        self._anchor = None
        self._saved = (tuple(settings.linear_start), tuple(settings.linear_end),
                       tuple(settings.radial_center), tuple(settings.radial_size))
        context.area.header_text_set("Place falloff: click-drag on the workplane · Esc/RMB cancel")
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def _coord(self, context, event):
        x = event.mouse_x - self._region.x
        y = event.mouse_y - self._region.y
        return mouse_on_workplane(context, self._region, self._rv3d, (x, y))

    def _finish(self, context):
        context.area.header_text_set(None)
        workplane.tag_redraw_all(context)

    def modal(self, context, event):
        settings = context.scene.nostalgia_falloff
        if event.type in {'RIGHTMOUSE', 'ESC'} and event.value == 'PRESS':
            settings.linear_start, settings.linear_end, settings.radial_center, settings.radial_size = self._saved
            self._finish(context)
            return {'CANCELLED'}

        if event.type == 'LEFTMOUSE' and event.value == 'PRESS':
            self._anchor = self._coord(context, event)
            self._dragging = True
            if settings.type == 'LINEAR':
                settings.linear_start = self._anchor
                settings.linear_end = self._anchor
            else:
                settings.radial_center = self._anchor
            return {'RUNNING_MODAL'}

        if event.type == 'MOUSEMOVE' and self._dragging:
            point = self._coord(context, event)
            if settings.type == 'LINEAR':
                settings.linear_end = point
            else:
                radius = max((point - self._anchor).length, 0.0001)
                settings.radial_size = (radius, radius, radius)
            workplane.tag_redraw_all(context)
            return {'RUNNING_MODAL'}

        if event.type == 'LEFTMOUSE' and event.value == 'RELEASE' and self._dragging:
            self._finish(context)
            return {'FINISHED'}

        if event.type in {'MIDDLEMOUSE', 'WHEELUPMOUSE', 'WHEELDOWNMOUSE'} and not self._dragging:
            return {'PASS_THROUGH'}
        return {'RUNNING_MODAL'}


class NST_OT_falloff_transform(bpy.types.Operator):
    """Move / Rotate / Scale, weighted by the active falloff (or the plain selection)"""
    bl_idname = "nostalgia.falloff_transform"
    bl_label = "Nostalgia Transform"
    bl_options = {'REGISTER', 'UNDO', 'BLOCKING', 'GRAB_CURSOR'}

    mode: EnumProperty(
        name="Mode",
        items=(('MOVE', "Move", ""), ('ROTATE', "Rotate", ""), ('SCALE', "Scale", "")),
        default='MOVE',
    )
    delta: FloatVectorProperty(name="Offset", subtype='TRANSLATION', unit='LENGTH')
    angle: FloatProperty(name="Angle", subtype='ANGLE')
    factor: FloatProperty(name="Factor", default=1.0)
    axis: FloatVectorProperty(name="Axis", subtype='DIRECTION', default=(0.0, 0.0, 1.0))
    axial: BoolProperty(name="Along Axis", description="Scale only along Axis")
    pivot: FloatVectorProperty(name="Pivot", subtype='TRANSLATION', unit='LENGTH')
    pivot_set: BoolProperty(options={'HIDDEN', 'SKIP_SAVE'})
    constraint: EnumProperty(
        name="Constraint",
        description="Axis of the active orientation to start constrained to (used by handles)",
        items=(('NONE', "None", ""), ('X', "X", ""), ('Y', "Y", ""), ('Z', "Z", "")),
        default='NONE',
        options={'SKIP_SAVE'},
    )
    release_confirm: BoolProperty(
        name="Confirm on Release",
        description="Finish when the mouse button is released (used by handles)",
        options={'SKIP_SAVE'},
    )

    @classmethod
    def poll(cls, context):
        return context.mode in {'OBJECT', 'EDIT_MESH'}

    # -- shared -------------------------------------------------------------
    def _prepare(self, context):
        self._targets = gather_targets(context)
        if not self._targets:
            return False
        if not self.pivot_set:
            self.pivot = compute_pivot(context, self._targets)
            self.pivot_set = True
        return True

    def _apply(self):
        pivot = np.array(self.pivot, dtype=float)
        delta = np.array(self.delta, dtype=float)
        axis = np.array(self.axis, dtype=float)
        for target in self._targets:
            target.apply(self.mode, pivot, delta, axis, self.angle, self.factor, self.axial)
        handles.invalidate()

    def _restore(self):
        for target in self._targets:
            target.restore()
        handles.invalidate()

    def execute(self, context):
        if not self._prepare(context):
            self.report({'WARNING'}, "Nothing to transform")
            return {'CANCELLED'}
        self._apply()
        return {'FINISHED'}

    # -- modal --------------------------------------------------------------
    def invoke(self, context, event):
        region, rv3d = find_window_region(context)
        if region is None:
            self.report({'WARNING'}, "Run it from the 3D viewport")
            return {'CANCELLED'}
        self.pivot_set = False
        self.delta = (0.0, 0.0, 0.0)
        self.angle = 0.0
        self.factor = 1.0
        self.axial = False
        if not self._prepare(context):
            self.report({'WARNING'}, "Nothing to transform")
            return {'CANCELLED'}

        self._region = region
        self._rv3d = rv3d
        self._start = self._mouse(event)
        pivot_2d = view3d_utils.location_3d_to_region_2d(region, rv3d, Vector(self.pivot))
        self._pivot_2d = pivot_2d if pivot_2d is not None else self._start
        self._view_axis = rv3d.view_rotation @ Vector((0.0, 0.0, 1.0))
        self._constraint = None if self.constraint == 'NONE' else self.constraint
        self._accumulated = 0.0
        self._last_angle = self._screen_angle(self._start)
        self.axis = self._view_axis

        context.window_manager.modal_handler_add(self)
        self._publish(context)
        self._header(context)
        return {'RUNNING_MODAL'}

    def _mouse(self, event):
        return Vector((event.mouse_x - self._region.x, event.mouse_y - self._region.y))

    def _screen_angle(self, mouse):
        offset = mouse - self._pivot_2d
        return math.atan2(offset.y, offset.x)

    def _constraint_vector(self, context):
        if self._constraint is None:
            return None
        matrix = handles.orientation_matrix(context, self._rv3d)
        return matrix.col["XYZ".index(self._constraint)].normalized()

    def _axis_parameter(self, coord, axis):
        """Position along the line pivot + t*axis closest to the mouse ray."""
        origin = view3d_utils.region_2d_to_origin_3d(self._region, self._rv3d, coord)
        direction = view3d_utils.region_2d_to_vector_3d(self._region, self._rv3d, coord)
        pivot = Vector(self.pivot)
        closest = geometry.intersect_line_line(pivot, pivot + axis, origin, origin + direction)
        if closest is None:
            return None
        return (closest[0] - pivot).dot(axis)

    def _update(self, context, event):
        mouse = self._mouse(event)
        constraint = self._constraint_vector(context)
        snap = event.ctrl

        if self.mode == 'MOVE':
            pivot = Vector(self.pivot)
            delta = None
            if constraint is not None:
                t0 = self._axis_parameter(self._start, constraint)
                t1 = self._axis_parameter(mouse, constraint)
                if t0 is not None and t1 is not None:
                    delta = constraint * (t1 - t0)
            if delta is None:
                p0 = view3d_utils.region_2d_to_location_3d(self._region, self._rv3d, self._start, pivot)
                p1 = view3d_utils.region_2d_to_location_3d(self._region, self._rv3d, mouse, pivot)
                delta = p1 - p0
                if constraint is not None:
                    delta = constraint * delta.dot(constraint)
            if snap:
                step = context.scene.nostalgia_workplane.grid_size
                delta = Vector([round(c / step) * step for c in delta])
            self.delta = delta

        elif self.mode == 'ROTATE':
            current = self._screen_angle(mouse)
            step_angle = current - self._last_angle
            step_angle = (step_angle + math.pi) % (2.0 * math.pi) - math.pi
            self._accumulated += step_angle
            self._last_angle = current
            angle = self._accumulated
            axis = self._view_axis
            if constraint is not None:
                axis = constraint if constraint.dot(self._view_axis) >= 0.0 else -constraint
            if snap:
                increment = math.radians(5.0)
                angle = round(angle / increment) * increment
            self.axis = axis
            self.angle = angle

        else:
            start_distance = max((self._start - self._pivot_2d).length, 5.0)
            factor = (mouse - self._pivot_2d).length / start_distance
            if snap:
                factor = round(factor * 10.0) / 10.0
            self.factor = factor
            self.axial = constraint is not None
            if constraint is not None:
                self.axis = constraint

        self._apply()
        self._publish(context)
        self._header(context)

    def _publish(self, context):
        handles.set_measure({
            "region": self._region.as_pointer(),
            "mode": self.mode,
            "pivot": Vector(self.pivot),
            "delta": Vector(self.delta),
            "angle": self.angle,
            "axis": Vector(self.axis),
            "factor": self.factor,
            "constraint": self._constraint,
            "falloff": context.scene.nostalgia_falloff.type,
        })

    def _header(self, context):
        axis = f" [{self._constraint}]" if self._constraint else ""
        if self.mode == 'MOVE':
            value = "D: {:.4f} {:.4f} {:.4f}".format(*self.delta)
        elif self.mode == 'ROTATE':
            value = f"Angle: {math.degrees(self.angle):.2f}°"
        else:
            value = f"Scale: {self.factor:.4f}"
        falloff = context.scene.nostalgia_falloff.type
        label = "" if falloff in {'NONE', 'ELEMENT'} else f" ({falloff.title()} falloff)"
        context.area.header_text_set(
            f"{self.mode.title()}{label}{axis}  {value}   "
            f"X/Y/Z: constrain · Ctrl: snap · LMB/Enter: confirm · RMB/Esc: cancel")

    def _finish(self, context):
        handles.set_measure(None)
        context.area.header_text_set(None)
        context.area.tag_redraw()

    def modal(self, context, event):
        if event.type == 'MOUSEMOVE':
            self._update(context, event)
            return {'RUNNING_MODAL'}

        if event.type in {'X', 'Y', 'Z'} and event.value == 'PRESS':
            self._constraint = None if self._constraint == event.type else event.type
            self._update(context, event)
            return {'RUNNING_MODAL'}

        if event.type in {'LEFT_CTRL', 'RIGHT_CTRL'}:
            self._update(context, event)
            return {'RUNNING_MODAL'}

        if self.release_confirm and event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
            self._finish(context)
            return {'FINISHED'}

        if event.type in {'LEFTMOUSE', 'RET', 'NUMPAD_ENTER', 'SPACE'} and event.value == 'PRESS':
            self._finish(context)
            return {'FINISHED'}

        if event.type in {'RIGHTMOUSE', 'ESC'} and event.value == 'PRESS':
            self._restore()
            self._finish(context)
            return {'CANCELLED'}

        return {'RUNNING_MODAL'}


class NST_OT_transform_tool(bpy.types.Operator):
    """Modo transform tool (W / E / R / T): Nostalgia handles, falloff aware"""
    bl_idname = "nostalgia.transform_tool"
    bl_label = "Transform Tool"

    kind: EnumProperty(
        name="Tool",
        items=(('MOVE', "Move", ""), ('ROTATE', "Rotate", ""),
               ('SCALE', "Scale", ""), ('TRANSFORM', "Transform", "")),
        default='MOVE',
    )

    _NATIVE = {
        'MOVE': "builtin.move",
        'ROTATE': "builtin.rotate",
        'SCALE': "builtin.scale",
        'TRANSFORM': "builtin.transform",
    }

    def _uses_handles(self, context):
        """Nostalgia handles, unless turned off or the falloff is Element
        (Proportional Editing only works with Blender's own tools)."""
        prefs = get_prefs(context)
        if prefs is None or not prefs.use_nostalgia_handles:
            return False
        if context.scene.nostalgia_falloff.type == 'ELEMENT':
            return False
        return context.mode in handles.TOOL_MODES

    def invoke(self, context, event):
        if self._uses_handles(context):
            return self.execute(context)
        settings = context.scene.nostalgia_falloff
        in_viewport = context.area is not None and context.area.type == 'VIEW_3D'
        if settings.type in CUSTOM_TYPES and in_viewport and context.mode in handles.TOOL_MODES:
            mode = 'MOVE' if self.kind == 'TRANSFORM' else self.kind
            result = bpy.ops.nostalgia.falloff_transform('INVOKE_DEFAULT', mode=mode)
            if 'CANCELLED' in result:
                return {'CANCELLED'}
            return {'FINISHED'}
        return self.execute(context)

    def execute(self, context):
        if self._uses_handles(context):
            bpy.ops.wm.tool_set_by_id(name=handles.TOOL_IDS[self.kind], space_type='VIEW_3D')
        else:
            bpy.ops.wm.tool_set_by_id(name=self._NATIVE[self.kind], space_type='VIEW_3D')
        return {'FINISHED'}


classes = (
    NST_FalloffSettings,
    NST_OT_set_falloff,
    NST_OT_falloff_fit,
    NST_OT_falloff_reverse,
    NST_OT_falloff_from_cursor,
    NST_OT_falloff_place,
    NST_OT_falloff_transform,
    NST_OT_transform_tool,
)
