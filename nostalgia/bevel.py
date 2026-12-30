# SPDX-License-Identifier: GPL-3.0-or-later
"""Modo-style Polygon Bevel: one live tool, two handles, Inset and Shift.

How it stays live: Blender's inset (bmesh.ops.inset_region / inset_individual)
moves every vertex linearly in its two parameters, so for the selected
polygons the result is

    P(inset, shift) = P0 + inset * A + shift * B

P0, A and B are computed once per bevel (a "session"); dragging a handle only
moves vertices. Each drag is its own undo step with an F9 redo panel, and
the next drag on the same polygons keeps adjusting the same bevel, like Modo.
A session is recognised from the mesh itself (vertex count + a least-squares
fit on the session's vertices), so undo, redo and header edits stay in sync.
"""

import math

import bmesh
import bpy
import numpy as np
from bpy.app.handlers import persistent
from bpy.props import BoolProperty, EnumProperty, FloatProperty
from bpy_extras import view3d_utils
from mathutils import Matrix, Vector, geometry

from . import handles

TOOL_ID = "nostalgia.polygon_bevel"
EPSILON = 1e-9

_sessions = {}           # object name -> BevelSession
_frame_cache = {"valid": False, "value": None}
_syncing_settings = False


# --------------------------------------------------------------------------
# Session: the linear model of one bevel on one object
# --------------------------------------------------------------------------

def _positions(bm):
    bm.verts.ensure_lookup_table()
    return np.array([v.co[:] for v in bm.verts], dtype=float).reshape(-1, 3)


def _run_inset(bm, face_indices, inset, shift, group):
    bm.faces.ensure_lookup_table()
    faces = [bm.faces[i] for i in face_indices]
    if group:
        bmesh.ops.inset_region(bm, faces=faces, thickness=inset, depth=shift, use_even_offset=True)
    else:
        bmesh.ops.inset_individual(bm, faces=faces, thickness=inset, depth=shift, use_even_offset=True)


class BevelSession:
    def __init__(self, ob, bm, group):
        """Build the bevel on `bm` (the live edit mesh) at inset = shift = 0."""
        self.object_name = ob.name
        self.group = group
        bm.faces.ensure_lookup_table()
        self.face_indices = [f.index for f in bm.faces if f.select and not f.hide]
        self.original = bm.copy()

        unit_inset = self.original.copy()
        _run_inset(unit_inset, self.face_indices, 1.0, 0.0, group)
        unit_shift = self.original.copy()
        _run_inset(unit_shift, self.face_indices, 0.0, 1.0, group)

        _run_inset(bm, self.face_indices, 0.0, 0.0, group)
        _reselect(bm, self.face_indices)

        p0 = _positions(bm)
        a = _positions(unit_inset) - p0
        b = _positions(unit_shift) - p0
        unit_inset.free()
        unit_shift.free()

        moving = np.nonzero((np.abs(a).sum(axis=1) > EPSILON) | (np.abs(b).sum(axis=1) > EPSILON))[0]
        self.vertex_count = len(p0)
        self.indices = moving
        self.p0 = p0[moving]
        self.a = a[moving]
        self.b = b[moving]

    def matches(self, bm):
        """Same mesh and same selected polygons: a new selection starts a new bevel."""
        if len(bm.verts) != self.vertex_count:
            return False
        selected = {f.index for f in bm.faces if f.select and not f.hide}
        return selected == set(self.face_indices)

    def fit(self, bm):
        """(inset, shift) of the mesh as it is now, or None if it is not this bevel."""
        if not self.matches(bm) or not len(self.indices):
            return None
        bm.verts.ensure_lookup_table()
        current = np.array([bm.verts[int(i)].co[:] for i in self.indices], dtype=float)
        offset = (current - self.p0).ravel()
        basis = np.stack([self.a.ravel(), self.b.ravel()], axis=1)
        values, _residual, _rank, _sv = np.linalg.lstsq(basis, offset, rcond=None)
        error = np.abs(basis @ values - offset).max()
        if error > 1e-4:
            return None
        return float(values[0]), float(values[1])

    def apply(self, bm, inset, shift):
        positions = self.p0 + inset * self.a + shift * self.b
        bm.verts.ensure_lookup_table()
        for index, co in zip(self.indices, positions):
            bm.verts[int(index)].co = co
        # The new side polygons are created flat (zero area), so their normals
        # must be recomputed after every move or they draw black.
        bm.normal_update()

    def restore_original(self, ob):
        """Remove the bevel entirely (used when a new bevel ends at zero)."""
        bm = bmesh.from_edit_mesh(ob.data)
        mesh = bpy.data.meshes.new("nostalgia_bevel_restore")
        try:
            self.original.to_mesh(mesh)
            bm.clear()
            bm.from_mesh(mesh)
        finally:
            bpy.data.meshes.remove(mesh)
        bmesh.update_edit_mesh(ob.data)

    def free(self):
        if self.original is not None and self.original.is_valid:
            self.original.free()
        self.original = None


def _reselect(bm, face_indices):
    for face in bm.faces:
        face.select_set(False)
    bm.faces.ensure_lookup_table()
    for index in face_indices:
        bm.faces[index].select_set(True)
    bm.select_flush_mode()


def _selected_face_count(bm):
    return sum(1 for f in bm.faces if f.select and not f.hide)


def find_session(ob):
    """The bevel this object's mesh is currently showing, with its values."""
    session = _sessions.get(ob.name)
    if session is None:
        return None, None
    bm = bmesh.from_edit_mesh(ob.data)
    values = session.fit(bm)
    if values is None:
        return None, None
    return session, values


def start_sessions(context, group, allow_new=True, force_new=False):
    """[(object, session, (inset, shift), is_new)] for every edited mesh with selected polygons.

    force_new: bevel again on top of the current result (Modo: Shift + drag),
    instead of adjusting the bevel the mesh is showing."""
    result = []
    for ob in context.objects_in_mode:
        if ob.type != 'MESH':
            continue
        if not force_new:
            session, values = find_session(ob)
            if session is not None:
                result.append((ob, session, values, False))
                continue
        if not allow_new:
            continue
        bm = bmesh.from_edit_mesh(ob.data)
        if _selected_face_count(bm) == 0:
            continue
        old = _sessions.pop(ob.name, None)
        if old is not None:
            old.free()
        session = BevelSession(ob, bm, group)
        bmesh.update_edit_mesh(ob.data)
        _sessions[ob.name] = session
        result.append((ob, session, (0.0, 0.0), True))
    return result


def apply_all(entries, inset, shift):
    for ob, session, _values, _new in entries:
        bm = bmesh.from_edit_mesh(ob.data)
        session.apply(bm, inset, shift)
        bmesh.update_edit_mesh(ob.data, loop_triangles=True, destructive=False)
    invalidate()


def clear_sessions():
    for session in _sessions.values():
        session.free()
    _sessions.clear()


# --------------------------------------------------------------------------
# Frame of the selection (where the handles go)
# --------------------------------------------------------------------------

def invalidate():
    _frame_cache["valid"] = False


@persistent
def _on_depsgraph_update(_scene, _depsgraph):
    invalidate()


def selection_frame(context):
    """(center, normal, tangent) of the selected polygons in world space, or None."""
    if _frame_cache["valid"]:
        return _frame_cache["value"]
    center = Vector((0.0, 0.0, 0.0))
    normal = Vector((0.0, 0.0, 0.0))
    tangent = None
    count = 0
    for ob in context.objects_in_mode:
        if ob.type != 'MESH':
            continue
        mw = ob.matrix_world
        nm = mw.to_3x3().inverted_safe().transposed()
        bm = bmesh.from_edit_mesh(ob.data)
        for face in bm.faces:
            if not face.select or face.hide:
                continue
            center += mw @ face.calc_center_median()
            normal += nm @ face.normal
            if tangent is None:
                # Inset handle: from the polygon center out to the middle of an edge,
                # so dragging it inward insets and outward grows, like a scale.
                edge = face.edges[0]
                middle = (edge.verts[0].co + edge.verts[1].co) / 2.0
                tangent = (mw @ middle) - (mw @ face.calc_center_median())
            count += 1
    value = None
    if count:
        center /= count
        if normal.length < EPSILON:
            normal = Vector((0.0, 0.0, 1.0))
        normal.normalize()
        if tangent is None or tangent.length < EPSILON or tangent.cross(normal).length < EPSILON:
            tangent = normal.orthogonal()
        tangent = (tangent - normal * tangent.dot(normal)).normalized()
        value = (center, normal, tangent)
    _frame_cache["value"] = value
    _frame_cache["valid"] = True
    return value


def _mean_scale(context):
    scales = [sum(ob.matrix_world.to_scale()) / 3.0 for ob in context.objects_in_mode if ob.type == 'MESH']
    if not scales:
        return 1.0
    return max(sum(scales) / len(scales), 1e-6)


# --------------------------------------------------------------------------
# Settings (tool header) and live editing
# --------------------------------------------------------------------------

def _on_value_changed(self, context):
    if _syncing_settings or context.mode != 'EDIT_MESH':
        return
    entries = start_sessions(context, self.group, allow_new=False)
    if entries:
        apply_all(entries, self.inset, self.shift)


class NST_BevelSettings(bpy.types.PropertyGroup):
    inset: FloatProperty(name="Inset", subtype='DISTANCE', unit='LENGTH', soft_min=-10.0, soft_max=10.0,
                         description="Positive shrinks the polygons inward, negative grows them outward",
                         update=_on_value_changed)
    shift: FloatProperty(name="Shift", subtype='DISTANCE', unit='LENGTH', soft_min=-10.0, soft_max=10.0,
                         update=_on_value_changed)
    group: BoolProperty(name="Group Polygons",
                        description="Bevel connected polygons as one region (off: each polygon on its own). "
                                    "Applies to the next bevel",
                        default=True)


def _sync_settings(context, inset, shift):
    global _syncing_settings
    _syncing_settings = True
    try:
        settings = context.scene.nostalgia_bevel
        settings.inset = inset
        settings.shift = shift
    finally:
        _syncing_settings = False


# --------------------------------------------------------------------------
# The drag operator (handles, haul, redo)
# --------------------------------------------------------------------------

class NST_OT_bevel_drag(bpy.types.Operator):
    """Modo Polygon Bevel: drag to set Inset and Shift"""
    bl_idname = "nostalgia.bevel_drag"
    bl_label = "Polygon Bevel"
    bl_options = {'REGISTER', 'UNDO', 'BLOCKING', 'GRAB_CURSOR'}

    handle: EnumProperty(
        name="Handle",
        items=(('SHIFT', "Shift", "Drag along the normal"),
               ('INSET', "Inset", "Drag across the polygons"),
               ('HAUL', "Haul", "Drag anywhere: left/right insets, up/down shifts")),
        default='HAUL',
        options={'SKIP_SAVE'},
    )
    inset: FloatProperty(name="Inset", subtype='DISTANCE', unit='LENGTH')
    shift: FloatProperty(name="Shift", subtype='DISTANCE', unit='LENGTH')
    group: BoolProperty(name="Group Polygons", default=True)
    new_bevel: BoolProperty(name="New Bevel",
                            description="Bevel again on top of the current result instead of adjusting it "
                                        "(hold Shift when you start dragging)")
    release_confirm: BoolProperty(options={'SKIP_SAVE', 'HIDDEN'})

    @classmethod
    def poll(cls, context):
        return context.mode == 'EDIT_MESH'

    def execute(self, context):
        entries = start_sessions(context, self.group, force_new=self.new_bevel)
        if not entries:
            self.report({'WARNING'}, "Select polygons to bevel")
            return {'CANCELLED'}
        apply_all(entries, self.inset, self.shift)
        _sync_settings(context, self.inset, self.shift)
        return {'FINISHED'}

    def invoke(self, context, event):
        region = context.region
        rv3d = context.region_data
        if region is None or region.type != 'WINDOW' or rv3d is None:
            self.report({'WARNING'}, "Run it from the 3D viewport")
            return {'CANCELLED'}
        self.group = context.scene.nostalgia_bevel.group
        if event.shift:
            self.new_bevel = True
        self._entries = start_sessions(context, self.group, force_new=self.new_bevel)
        if not self._entries:
            self.report({'WARNING'}, "Select polygons to bevel")
            return {'CANCELLED'}
        invalidate()
        frame = selection_frame(context)
        if frame is None:
            return {'CANCELLED'}

        self._region = region
        self._rv3d = rv3d
        self._center, self._normal, self._tangent = frame
        self._start_values = self._entries[0][2]
        self._new = any(entry[3] for entry in self._entries)
        self._scale = _mean_scale(context)
        self._start = Vector((event.mouse_region_x, event.mouse_region_y))
        self._pixel = handles._pixel_size(region, rv3d, self._center) / self._scale
        self._shift_start = self._axis_parameter(self._start, self._normal)
        self._inset_start = self._axis_parameter(self._start, self._tangent)
        self.inset, self.shift = self._start_values

        context.window_manager.modal_handler_add(self)
        self._publish(context)
        return {'RUNNING_MODAL'}

    def _axis_parameter(self, coord, axis):
        origin = view3d_utils.region_2d_to_origin_3d(self._region, self._rv3d, coord)
        direction = view3d_utils.region_2d_to_vector_3d(self._region, self._rv3d, coord)
        closest = geometry.intersect_line_line(self._center, self._center + axis, origin, origin + direction)
        if closest is None:
            return None
        return (closest[0] - self._center).dot(axis) / self._scale

    def _update(self, context, event):
        mouse = Vector((event.mouse_region_x, event.mouse_region_y))
        inset, shift = self._start_values
        if self.handle == 'SHIFT':
            now = self._axis_parameter(mouse, self._normal)
            if now is not None and self._shift_start is not None:
                shift = self._start_values[1] + now - self._shift_start
        elif self.handle == 'INSET':
            now = self._axis_parameter(mouse, self._tangent)
            if now is not None and self._inset_start is not None:
                inset = self._start_values[0] - (now - self._inset_start)
        else:
            delta = mouse - self._start
            inset = self._start_values[0] + delta.x * self._pixel
            shift = self._start_values[1] + delta.y * self._pixel
        if event.ctrl:
            step = context.scene.nostalgia_workplane.grid_size / 10.0
            inset = round(inset / step) * step
            shift = round(shift / step) * step
        self.inset = inset
        self.shift = shift
        apply_all(self._entries, self.inset, self.shift)
        self._publish(context)

    def _publish(self, context):
        handles.set_measure({
            "region": self._region.as_pointer(),
            "mode": 'BEVEL',
            "pivot": self._center.copy(),
            "normal": self._normal.copy(),
            "delta": Vector(),
            "angle": 0.0,
            "axis": self._normal.copy(),
            "factor": 1.0,
            "inset": self.inset,
            "shift": self.shift,
            "constraint": None,
            "falloff": 'NONE',
        })
        context.area.header_text_set(
            f"Polygon Bevel   Inset: {self.inset:.4f}   Shift: {self.shift:.4f}   "
            "Ctrl: snap · LMB/Enter: confirm · RMB/Esc: cancel")

    def _finish(self, context):
        handles.set_measure(None)
        context.area.header_text_set(None)
        context.area.tag_redraw()

    def modal(self, context, event):
        if event.type == 'MOUSEMOVE':
            self._update(context, event)
            return {'RUNNING_MODAL'}
        if event.type in {'LEFT_CTRL', 'RIGHT_CTRL'}:
            self._update(context, event)
            return {'RUNNING_MODAL'}
        if self.release_confirm:
            click = event.type == 'LEFTMOUSE' and event.value == 'RELEASE'
        else:
            click = event.type == 'LEFTMOUSE' and event.value == 'PRESS'
        key = event.type in {'RET', 'NUMPAD_ENTER', 'SPACE'} and event.value == 'PRESS'
        if click or key:
            if self._new and self.inset == 0.0 and self.shift == 0.0:
                self._discard_new()
                self._finish(context)
                return {'CANCELLED'}
            _sync_settings(context, self.inset, self.shift)
            self._finish(context)
            return {'FINISHED'}
        if event.type in {'RIGHTMOUSE', 'ESC'} and event.value == 'PRESS':
            if self._new:
                self._discard_new()
            else:
                apply_all(self._entries, *self._start_values)
            self._finish(context)
            return {'CANCELLED'}
        return {'RUNNING_MODAL'}

    def _discard_new(self):
        for ob, session, _values, is_new in self._entries:
            if is_new:
                session.restore_original(ob)
                _sessions.pop(ob.name, None)
                session.free()
        invalidate()


class NST_OT_polygon_bevel_tool(bpy.types.Operator):
    """Modo Polygon Bevel tool: handles for Inset and Shift"""
    bl_idname = "nostalgia.polygon_bevel_tool"
    bl_label = "Polygon Bevel Tool"

    def execute(self, context):
        if context.mode != 'EDIT_MESH':
            obj = context.active_object
            if obj is None or obj.type != 'MESH':
                self.report({'INFO'}, "Make a mesh active first")
                return {'CANCELLED'}
            bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_mode(type='FACE')
        bpy.ops.wm.tool_set_by_id(name=TOOL_ID, space_type='VIEW_3D')
        return {'FINISHED'}


# --------------------------------------------------------------------------
# Handles
# --------------------------------------------------------------------------

def _z_to(direction):
    """Rotation matrix (4x4) turning +Z into `direction`."""
    return direction.to_track_quat('Z', 'Y').to_matrix().to_4x4()


class NST_GGT_polygon_bevel(bpy.types.GizmoGroup):
    bl_idname = "NST_GGT_polygon_bevel"
    bl_label = "Nostalgia Polygon Bevel"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'WINDOW'
    bl_options = {'3D', 'PERSISTENT', 'SCALE'}

    @classmethod
    def poll(cls, context):
        if context.mode != 'EDIT_MESH':
            return False
        if handles._active_tool_id(context) != TOOL_ID:
            return False
        return selection_frame(context) is not None

    def setup(self, context):
        ui_theme = context.preferences.themes[0].user_interface
        shift = self.gizmos.new("GIZMO_GT_arrow_3d")
        handles._set(shift, "draw_style", 'NORMAL')
        shift.line_width = 3.0
        handles._style(shift, tuple(ui_theme.axis_z))
        props = shift.target_set_operator("nostalgia.bevel_drag")
        props.handle = 'SHIFT'
        props.release_confirm = True

        inset = self.gizmos.new("GIZMO_GT_arrow_3d")
        handles._set(inset, "draw_style", 'BOX')
        handles._set(inset, "length", 0.7)
        inset.line_width = 3.0
        handles._style(inset, handles.ACCENT)
        props = inset.target_set_operator("nostalgia.bevel_drag")
        props.handle = 'INSET'
        props.release_confirm = True

        self.shift_gizmo = shift
        self.inset_gizmo = inset

    def draw_prepare(self, context):
        frame = selection_frame(context)
        if frame is None:
            self.shift_gizmo.hide = True
            self.inset_gizmo.hide = True
            return
        center, normal, tangent = frame
        location = Matrix.Translation(center)
        self.shift_gizmo.hide = False
        self.inset_gizmo.hide = False
        self.shift_gizmo.matrix_basis = location @ _z_to(normal)
        self.inset_gizmo.matrix_basis = location @ _z_to(tangent)


# --------------------------------------------------------------------------
# Tool
# --------------------------------------------------------------------------

class NST_TOOL_polygon_bevel(bpy.types.WorkSpaceTool):
    bl_space_type = 'VIEW_3D'
    bl_context_mode = 'EDIT_MESH'
    bl_idname = TOOL_ID
    bl_label = "Nostalgia Polygon Bevel"
    bl_description = ("Modo Polygon Bevel: drag the blue handle to shift, the orange one to inset "
                      "(inward insets, outward grows), or drag anywhere (left/right inset, up/down shift). "
                      "Hold Shift when you start dragging to bevel again on top of the result")
    bl_icon = "ops.mesh.inset"
    bl_widget = None
    bl_keymap = (
        ("view3d.select", {"type": 'LEFTMOUSE', "value": 'CLICK'}, {"properties": [("deselect_all", True)]}),
        ("view3d.select", {"type": 'LEFTMOUSE', "value": 'CLICK', "shift": True},
         {"properties": [("toggle", True)]}),
        ("nostalgia.bevel_drag", {"type": 'LEFTMOUSE', "value": 'CLICK_DRAG'},
         {"properties": [("handle", 'HAUL'), ("release_confirm", True)]}),
        ("nostalgia.bevel_drag", {"type": 'LEFTMOUSE', "value": 'CLICK_DRAG', "shift": True},
         {"properties": [("handle", 'HAUL'), ("release_confirm", True), ("new_bevel", True)]}),
    )

    def draw_settings(context, layout, tool):
        settings = context.scene.nostalgia_bevel
        layout.prop(settings, "inset")
        layout.prop(settings, "shift")
        layout.prop(settings, "group")


classes = (
    NST_BevelSettings,
    NST_OT_bevel_drag,
    NST_OT_polygon_bevel_tool,
    NST_GGT_polygon_bevel,
)

_tool_registered = []


def register():
    bpy.types.Scene.nostalgia_bevel = bpy.props.PointerProperty(type=NST_BevelSettings)
    if _on_depsgraph_update not in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.append(_on_depsgraph_update)
    try:
        bpy.utils.register_tool(NST_TOOL_polygon_bevel, after={"builtin.inset_faces"}, group=False)
        _tool_registered.append(NST_TOOL_polygon_bevel)
    except (ValueError, RuntimeError) as error:
        print(f"[Nostalgia] could not register the Polygon Bevel tool: {error}")


def unregister():
    for tool in _tool_registered:
        try:
            bpy.utils.unregister_tool(tool)
        except (ValueError, RuntimeError):
            pass
    _tool_registered.clear()
    if _on_depsgraph_update in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.remove(_on_depsgraph_update)
    clear_sessions()
    del bpy.types.Scene.nostalgia_bevel
