# SPDX-License-Identifier: GPL-3.0-or-later
"""Nostalgia tool handles (W / E / R / T) and Modo-style advanced handles.

* Four workspace tools - Nostalgia Move, Rotate, Scale, Transform - for Object
  and Edit Mesh mode. Each shows its own gizmos at the pivot, oriented like
  the active transform orientation (so they follow the Action Center).
* Dragging a handle runs nostalgia.falloff_transform, constrained to that
  axis and confirmed on release: handles work with or without a falloff.
* While dragging, "advanced handles" draw the measurements in the viewport:
  distance and per-axis offset (with a ruler) for move, angle with an arc
  for rotate, percentage for scale. Units follow the scene unit system.
"""

import math

import blf
import bmesh
import bpy
import gpu
from bpy.app.handlers import persistent
from bpy_extras import view3d_utils
from gpu_extras.batch import batch_for_shader
from mathutils import Matrix, Vector

from .prefs import get_prefs

TOOL_MODES = ('OBJECT', 'EDIT_MESH')
TOOL_IDS = {
    'MOVE': "nostalgia.move_tool",
    'ROTATE': "nostalgia.rotate_tool",
    'SCALE': "nostalgia.scale_tool",
    'TRANSFORM': "nostalgia.transform_tool_handles",
}
TOOL_LABELS = {
    'MOVE': ("Nostalgia Move", "ops.transform.translate"),
    'ROTATE': ("Nostalgia Rotate", "ops.transform.rotate"),
    'SCALE': ("Nostalgia Scale", "ops.transform.resize"),
    'TRANSFORM': ("Nostalgia Transform", "ops.transform.transform"),
}

# Local rotations that turn a gizmo's +Z into +X, +Y, +Z.
_AXIS_ROTATIONS = (
    Matrix.Rotation(math.pi / 2.0, 4, 'Y'),
    Matrix.Rotation(-math.pi / 2.0, 4, 'X'),
    Matrix.Identity(4),
)
ACCENT = (1.0, 0.62, 0.18)

_pivot_cache = {"valid": False, "value": None}
_measure = None
_draw_handles = []
_registered_tools = []


# --------------------------------------------------------------------------
# Orientation and pivot (shared with the transform operator)
# --------------------------------------------------------------------------

def orientation_matrix(context, rv3d=None):
    """3x3 axes of the active transform orientation."""
    scene = context.scene
    slot = scene.transform_orientation_slots[0]
    kind = slot.type
    if kind == 'GLOBAL':
        return Matrix.Identity(3)
    if kind == 'VIEW':
        if rv3d is None:
            space = getattr(context, "space_data", None)
            rv3d = getattr(space, "region_3d", None)
        if rv3d is not None:
            return rv3d.view_rotation.to_matrix()
        return Matrix.Identity(3)
    if kind == 'CURSOR':
        return scene.cursor.matrix.to_3x3().normalized()
    if kind in {'LOCAL', 'NORMAL', 'GIMBAL', 'PARENT'}:
        obj = context.active_object
        if obj is not None:
            return obj.matrix_world.to_3x3().normalized()
        return Matrix.Identity(3)
    custom = slot.custom_orientation
    if custom is not None:
        return custom.matrix.copy().normalized()
    return Matrix.Identity(3)


def invalidate():
    _pivot_cache["valid"] = False


def selection_pivot(context):
    """Where the handles go: the 3D cursor, or the median of the selection."""
    if context.scene.tool_settings.transform_pivot_point == 'CURSOR':
        return context.scene.cursor.location.copy()
    if _pivot_cache["valid"]:
        return _pivot_cache["value"]

    total = Vector((0.0, 0.0, 0.0))
    count = 0
    if context.mode == 'EDIT_MESH':
        for ob in context.objects_in_mode:
            if ob.type != 'MESH':
                continue
            mw = ob.matrix_world
            bm = bmesh.from_edit_mesh(ob.data)
            for vert in bm.verts:
                if vert.select and not vert.hide:
                    total += mw @ vert.co
                    count += 1
    elif context.mode == 'OBJECT':
        for ob in context.selected_objects:
            total += ob.matrix_world.translation
            count += 1

    value = total / count if count else None
    _pivot_cache["value"] = value
    _pivot_cache["valid"] = True
    return value


@persistent
def _on_depsgraph_update(_scene, _depsgraph):
    invalidate()


def _active_tool_id(context):
    workspace = context.workspace
    if workspace is None:
        return None
    tool = workspace.tools.from_space_view3d_mode(context.mode, create=False)
    return tool.idname if tool is not None else None


# --------------------------------------------------------------------------
# Gizmo groups
# --------------------------------------------------------------------------

def _axis_colors(context):
    ui_theme = context.preferences.themes[0].user_interface
    return (tuple(ui_theme.axis_x), tuple(ui_theme.axis_y), tuple(ui_theme.axis_z))


def _bind(gizmo, mode, constraint):
    props = gizmo.target_set_operator("nostalgia.falloff_transform")
    props.mode = mode
    props.constraint = constraint
    props.release_confirm = True


def _set(gizmo, name, value):
    """Set a gizmo property; log instead of failing if this Blender lacks it."""
    try:
        setattr(gizmo, name, value)
    except (AttributeError, TypeError, ValueError) as error:
        print(f"[Nostalgia] gizmo {gizmo.bl_idname}: cannot set {name}: {error}")


def _style(gizmo, color, alpha=0.9):
    gizmo.color = color
    gizmo.alpha = alpha
    gizmo.color_highlight = tuple(min(1.0, c + 0.35) for c in color)
    gizmo.alpha_highlight = 1.0
    gizmo.use_draw_modal = False


def _make_gizmo_group(kind):
    with_move = kind in {'MOVE', 'TRANSFORM'}
    with_rotate = kind in {'ROTATE', 'TRANSFORM'}
    with_scale = kind in {'SCALE', 'TRANSFORM'}

    def poll(cls, context):
        if context.mode not in TOOL_MODES:
            return False
        if _active_tool_id(context) != TOOL_IDS[kind]:
            return False
        return selection_pivot(context) is not None

    def setup(self, context):
        colors = _axis_colors(context)
        self.items = []
        if with_move:
            for index in range(3):
                gizmo = self.gizmos.new("GIZMO_GT_arrow_3d")
                _set(gizmo, "draw_style", 'NORMAL')
                gizmo.line_width = 3.0
                _style(gizmo, colors[index])
                _bind(gizmo, 'MOVE', "XYZ"[index])
                self.items.append((gizmo, 'AXIS', index, None))
            gizmo = self.gizmos.new("GIZMO_GT_move_3d")
            _set(gizmo, "draw_options", {'FILL_SELECT', 'ALIGN_VIEW'})
            gizmo.scale_basis = 0.18
            _style(gizmo, (1.0, 1.0, 1.0), 0.6)
            _bind(gizmo, 'MOVE', 'NONE')
            self.items.append((gizmo, 'VIEW', -1, None))
        if with_rotate:
            for index in range(3):
                gizmo = self.gizmos.new("GIZMO_GT_dial_3d")
                _set(gizmo, "draw_options", {'CLIP'})
                gizmo.line_width = 3.0
                _style(gizmo, colors[index])
                _bind(gizmo, 'ROTATE', "XYZ"[index])
                gizmo.scale_basis = 1.0 if kind == 'ROTATE' else 1.15
                self.items.append((gizmo, 'AXIS', index, None))
            gizmo = self.gizmos.new("GIZMO_GT_dial_3d")
            gizmo.line_width = 2.0
            gizmo.scale_basis = 1.25 if kind == 'ROTATE' else 1.4
            _style(gizmo, (1.0, 1.0, 1.0), 0.5)
            _bind(gizmo, 'ROTATE', 'NONE')
            self.items.append((gizmo, 'VIEW', -1, None))
        if with_scale:
            for index in range(3):
                gizmo = self.gizmos.new("GIZMO_GT_arrow_3d")
                _set(gizmo, "draw_style", 'BOX')
                gizmo.line_width = 3.0
                _set(gizmo, "length", 0.6 if kind == 'TRANSFORM' else 1.0)
                _style(gizmo, colors[index])
                _bind(gizmo, 'SCALE', "XYZ"[index])
                self.items.append((gizmo, 'AXIS', index, None))
            if kind == 'SCALE':
                gizmo = self.gizmos.new("GIZMO_GT_move_3d")
                _set(gizmo, "draw_options", {'ALIGN_VIEW'})
                gizmo.scale_basis = 0.3
                _style(gizmo, (1.0, 1.0, 1.0), 0.6)
                _bind(gizmo, 'SCALE', 'NONE')
                self.items.append((gizmo, 'VIEW', -1, None))

    def draw_prepare(self, context):
        pivot = selection_pivot(context)
        if pivot is None:
            for gizmo, _role, _index, _scale in self.items:
                gizmo.hide = True
            return
        rv3d = context.region_data
        orientation = orientation_matrix(context, rv3d).to_4x4()
        view = rv3d.view_rotation.to_matrix().to_4x4() if rv3d is not None else Matrix.Identity(4)
        location = Matrix.Translation(pivot)
        for gizmo, role, index, _unused in self.items:
            gizmo.hide = False
            if role == 'AXIS':
                gizmo.matrix_basis = location @ orientation @ _AXIS_ROTATIONS[index]
            else:
                gizmo.matrix_basis = location @ view

    label = TOOL_LABELS[kind][0]
    return type(
        f"NST_GGT_{kind.lower()}",
        (bpy.types.GizmoGroup,),
        {
            "bl_idname": f"NST_GGT_{kind.lower()}",
            "bl_label": label,
            "bl_space_type": 'VIEW_3D',
            "bl_region_type": 'WINDOW',
            "bl_options": {'3D', 'PERSISTENT', 'SCALE'},
            "poll": classmethod(poll),
            "setup": setup,
            "draw_prepare": draw_prepare,
        },
    )


GIZMO_GROUPS = tuple(_make_gizmo_group(kind) for kind in ('MOVE', 'ROTATE', 'SCALE', 'TRANSFORM'))


# --------------------------------------------------------------------------
# Workspace tools
# --------------------------------------------------------------------------

_TOOL_KEYMAP = (
    ("view3d.select", {"type": 'LEFTMOUSE', "value": 'CLICK'}, {"properties": [("deselect_all", True)]}),
    ("view3d.select", {"type": 'LEFTMOUSE', "value": 'CLICK', "shift": True}, {"properties": [("toggle", True)]}),
    ("view3d.select_box", {"type": 'LEFTMOUSE', "value": 'CLICK_DRAG'}, None),
    ("view3d.select_box", {"type": 'LEFTMOUSE', "value": 'CLICK_DRAG', "shift": True},
     {"properties": [("mode", 'ADD')]}),
    ("view3d.select_box", {"type": 'LEFTMOUSE', "value": 'CLICK_DRAG', "ctrl": True},
     {"properties": [("mode", 'SUB')]}),
)


def _make_tool(kind, mode):
    label, icon = TOOL_LABELS[kind]
    return type(
        f"NST_TOOL_{kind.lower()}_{mode.lower()}",
        (bpy.types.WorkSpaceTool,),
        {
            "bl_space_type": 'VIEW_3D',
            "bl_context_mode": mode,
            "bl_idname": TOOL_IDS[kind],
            "bl_label": label,
            "bl_description": f"{label}: Modo-style handles, falloff aware, with measurements",
            "bl_icon": icon,
            "bl_widget": None,
            "bl_keymap": _TOOL_KEYMAP,
        },
    )


TOOLS = tuple(_make_tool(kind, mode) for mode in TOOL_MODES for kind in ('MOVE', 'ROTATE', 'SCALE', 'TRANSFORM'))


# --------------------------------------------------------------------------
# Advanced handles: measurements while dragging
# --------------------------------------------------------------------------

def set_measure(state):
    """Called by the transform operator on every update; None when it ends."""
    global _measure
    _measure = state


def _advanced_enabled(context):
    prefs = get_prefs(context)
    return prefs is not None and prefs.modo_mode and prefs.advanced_handles


def _units(context, value, category='LENGTH'):
    unit_settings = context.scene.unit_settings
    try:
        return bpy.utils.units.to_string(unit_settings.system, category, value, precision=4)
    except (ValueError, TypeError):
        return f"{value:.4f}"


def _pixel_size(region, rv3d, location):
    """World length of one pixel at `location`."""
    screen = view3d_utils.location_3d_to_region_2d(region, rv3d, location)
    if screen is None:
        return 0.01
    a = view3d_utils.region_2d_to_location_3d(region, rv3d, screen, location)
    b = view3d_utils.region_2d_to_location_3d(region, rv3d, screen + Vector((1.0, 0.0)), location)
    return max((b - a).length, 1e-6)


def _shader():
    return gpu.shader.from_builtin('UNIFORM_COLOR')


def _draw_view():
    context = bpy.context
    state = _measure
    if state is None or not _advanced_enabled(context):
        return
    region = context.region
    rv3d = context.region_data
    if region is None or rv3d is None or region.as_pointer() != state["region"]:
        return

    shader = _shader()
    pivot = state["pivot"]
    gpu.state.blend_set('ALPHA')
    gpu.state.depth_test_set('NONE')

    if state["mode"] == 'MOVE':
        end = pivot + state["delta"]
        gpu.state.line_width_set(2.0)
        batch = batch_for_shader(shader, 'LINES', {"pos": [pivot, end]})
        shader.uniform_float("color", (*ACCENT, 0.9))
        batch.draw(shader)
        # Ruler ticks every grid step along the move.
        length = state["delta"].length
        step = context.scene.nostalgia_workplane.grid_size
        if length > 1e-6 and step > 0.0 and length / step <= 200:
            direction = state["delta"] / length
            side = direction.cross(rv3d.view_rotation @ Vector((0.0, 0.0, 1.0)))
            if side.length < 1e-6:
                side = direction.orthogonal()
            side.normalize()
            tick = _pixel_size(region, rv3d, pivot) * 6.0
            coords = []
            count = int(length / step)
            for i in range(count + 1):
                point = pivot + direction * (i * step)
                size = tick * (1.6 if i % 5 == 0 else 1.0)
                coords.append(point - side * size)
                coords.append(point + side * size)
            gpu.state.line_width_set(1.5)
            batch = batch_for_shader(shader, 'LINES', {"pos": coords})
            shader.uniform_float("color", (*ACCENT, 0.8))
            batch.draw(shader)

    elif state["mode"] == 'BEVEL':
        top = pivot + state["normal"] * state["shift"]
        gpu.state.line_width_set(2.0)
        batch = batch_for_shader(shader, 'LINES', {"pos": [pivot, top]})
        shader.uniform_float("color", (0.35, 0.58, 1.0, 0.9))
        batch.draw(shader)

    elif state["mode"] == 'ROTATE' and abs(state["angle"]) > 1e-6:
        axis = state["axis"].normalized()
        start = axis.orthogonal().normalized()
        radius = _pixel_size(region, rv3d, pivot) * 70.0
        steps = max(8, int(abs(state["angle"]) / math.radians(3.0)))
        fan = []
        outline = []
        previous = None
        for i in range(steps + 1):
            angle = state["angle"] * i / steps
            point = pivot + (Matrix.Rotation(angle, 3, axis) @ start) * radius
            if previous is not None:
                fan.extend((pivot, previous, point))
                outline.extend((previous, point))
            previous = point
        batch = batch_for_shader(shader, 'TRIS', {"pos": fan})
        shader.uniform_float("color", (*ACCENT, 0.25))
        batch.draw(shader)
        gpu.state.line_width_set(2.0)
        edges = [pivot, pivot + start * radius, pivot, previous] + outline
        batch = batch_for_shader(shader, 'LINES', {"pos": edges})
        shader.uniform_float("color", (*ACCENT, 0.9))
        batch.draw(shader)

    gpu.state.line_width_set(1.0)
    gpu.state.blend_set('NONE')


def _text(x, y, text, color, size):
    font = 0
    blf.size(font, size)
    blf.enable(font, blf.SHADOW)
    blf.shadow(font, 3, 0.0, 0.0, 0.0, 0.85)
    blf.shadow_offset(font, 1, -1)
    blf.color(font, *color, 1.0)
    blf.position(font, x, y, 0)
    blf.draw(font, text)
    blf.disable(font, blf.SHADOW)
    return blf.dimensions(font, text)


def _draw_pixel():
    context = bpy.context
    state = _measure
    if state is None or not _advanced_enabled(context):
        return
    region = context.region
    rv3d = context.region_data
    if region is None or rv3d is None or region.as_pointer() != state["region"]:
        return

    scale = context.preferences.system.ui_scale
    anchor_3d = state["pivot"] + (state["delta"] if state["mode"] == 'MOVE' else Vector())
    anchor = view3d_utils.location_3d_to_region_2d(region, rv3d, anchor_3d)
    if anchor is None:
        return
    x = anchor.x + 24 * scale
    y = anchor.y + 18 * scale
    big = 15 * scale
    small = 11 * scale
    axis_colors = [c[:3] for c in _axis_colors(context)]
    white = (0.95, 0.95, 0.95)

    if state["mode"] == 'MOVE':
        delta = state["delta"]
        _text(x, y, _units(context, delta.length), white, big)
        y -= 16 * scale
        offset = x
        for index, label in enumerate("XYZ"):
            width, _height = _text(offset, y, f"{label} {_units(context, delta[index])}", axis_colors[index], small)
            offset += width + 10 * scale
    elif state["mode"] == 'BEVEL':
        _text(x, y, f"Inset {_units(context, state['inset'])}", ACCENT, big)
        _text(x, y - 18 * scale, f"Shift {_units(context, state['shift'])}", (0.45, 0.68, 1.0), big)
        return
    elif state["mode"] == 'ROTATE':
        _text(x, y, f"{math.degrees(state['angle']):.2f}°", white, big)
    else:
        _text(x, y, f"{state['factor'] * 100.0:.1f}%", white, big)

    details = []
    if state["constraint"]:
        details.append(f"axis {state['constraint']}")
    if state["falloff"] not in {'NONE', 'ELEMENT'}:
        details.append(f"{state['falloff'].title()} falloff")
    if details:
        _text(x, y - 16 * scale, " · ".join(details), (0.75, 0.75, 0.75), small)


# --------------------------------------------------------------------------
# Registration
# --------------------------------------------------------------------------

classes = GIZMO_GROUPS


def register():
    if _on_depsgraph_update not in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.append(_on_depsgraph_update)
    for tool in TOOLS:
        try:
            bpy.utils.register_tool(tool, after={"builtin.transform"}, group=False)
            _registered_tools.append(tool)
        except (ValueError, RuntimeError) as error:
            print(f"[Nostalgia] could not register tool {tool.bl_idname}: {error}")
    if not bpy.app.background:
        _draw_handles.append((bpy.types.SpaceView3D.draw_handler_add(_draw_view, (), 'WINDOW', 'POST_VIEW'),
                              'WINDOW'))
        _draw_handles.append((bpy.types.SpaceView3D.draw_handler_add(_draw_pixel, (), 'WINDOW', 'POST_PIXEL'),
                              'WINDOW'))


def unregister():
    for handle, region_type in _draw_handles:
        bpy.types.SpaceView3D.draw_handler_remove(handle, region_type)
    _draw_handles.clear()
    for tool in reversed(_registered_tools):
        try:
            bpy.utils.unregister_tool(tool)
        except (ValueError, RuntimeError):
            pass
    _registered_tools.clear()
    if _on_depsgraph_update in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.remove(_on_depsgraph_update)
    set_measure(None)
