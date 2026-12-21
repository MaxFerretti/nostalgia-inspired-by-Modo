# SPDX-License-Identifier: GPL-3.0-or-later
"""Viewport drawing: workplane grid, falloff shape and falloff weight preview."""

import math

import bpy
import gpu
from gpu_extras.batch import batch_for_shader
from mathutils import Vector

from . import falloff, workplane
from .prefs import get_prefs

_handle = None
_shaders = {}

AXIS_X_COLOR = (0.90, 0.25, 0.25)
AXIS_Y_COLOR = (0.30, 0.85, 0.30)
NORMAL_COLOR = (0.30, 0.50, 1.00)
FALLOFF_COLOR = (1.00, 0.65, 0.10)
ELLIPSE_SEGMENTS = 64


def _shader(*names):
    """First available builtin shader among names (names changed across versions)."""
    key = names
    if key not in _shaders:
        last_error = None
        for name in names:
            try:
                _shaders[key] = gpu.shader.from_builtin(name)
                break
            except ValueError as error:
                last_error = error
        else:
            raise last_error
    return _shaders[key]


def _uniform_shader():
    return _shader('UNIFORM_COLOR')


def _point_uniform_shader():
    return _shader('POINT_UNIFORM_COLOR', 'UNIFORM_COLOR')


def _point_flat_shader():
    return _shader('POINT_FLAT_COLOR', 'FLAT_COLOR')


def _draw(shader, primitive, coords, color):
    batch = batch_for_shader(shader, primitive, {"pos": coords})
    shader.uniform_float("color", color)
    batch.draw(shader)


# --------------------------------------------------------------------------
# Workplane
# --------------------------------------------------------------------------

def _grid_coords(size, count):
    half = size * count
    coords = []
    for i in range(-count, count + 1):
        if i == 0:
            continue
        offset = i * size
        coords.append((offset, -half, 0.0))
        coords.append((offset, half, 0.0))
        coords.append((-half, offset, 0.0))
        coords.append((half, offset, 0.0))
    return coords


def _draw_workplane(context, rv3d, prefs):
    wp = context.scene.nostalgia_workplane
    if not wp.show_grid:
        return
    matrix = workplane.effective_matrix(context, rv3d)
    half = wp.grid_size * wp.grid_lines
    alpha = prefs.grid_color[3]

    grid = [matrix @ Vector(p) for p in _grid_coords(wp.grid_size, wp.grid_lines)]
    axis_x = [matrix @ Vector((-half, 0.0, 0.0)), matrix @ Vector((half, 0.0, 0.0))]
    axis_y = [matrix @ Vector((0.0, -half, 0.0)), matrix @ Vector((0.0, half, 0.0))]
    normal = [matrix @ Vector((0.0, 0.0, 0.0)), matrix @ Vector((0.0, 0.0, wp.grid_size))]

    shader = _uniform_shader()
    gpu.state.depth_test_set('LESS_EQUAL')
    gpu.state.line_width_set(1.0)
    _draw(shader, 'LINES', grid, tuple(prefs.grid_color))
    _draw(shader, 'LINES', axis_x, (*AXIS_X_COLOR, min(1.0, alpha * 2.0)))
    _draw(shader, 'LINES', axis_y, (*AXIS_Y_COLOR, min(1.0, alpha * 2.0)))
    if wp.mode == 'LOCKED':
        gpu.state.line_width_set(2.0)
        _draw(shader, 'LINES', normal, (*NORMAL_COLOR, 1.0))
        gpu.state.line_width_set(1.0)


# --------------------------------------------------------------------------
# Falloff
# --------------------------------------------------------------------------

def _ellipse(center, axis_a, axis_b):
    coords = []
    for i in range(ELLIPSE_SEGMENTS):
        for j in (i, i + 1):
            t = 2.0 * math.pi * j / ELLIPSE_SEGMENTS
            coords.append(center + axis_a * math.cos(t) + axis_b * math.sin(t))
    return coords


def _draw_falloff_shape(settings):
    shader = _uniform_shader()
    gpu.state.depth_test_set('NONE')

    if settings.type == 'LINEAR':
        start = Vector(settings.linear_start)
        end = Vector(settings.linear_end)
        gpu.state.line_width_set(2.0)
        _draw(shader, 'LINES', [start, end], (*FALLOFF_COLOR, 0.9))
        gpu.state.line_width_set(1.0)
        points = _point_uniform_shader()
        gpu.state.point_size_set(10.0)
        _draw(points, 'POINTS', [start], (*FALLOFF_COLOR, 1.0))
        gpu.state.point_size_set(6.0)
        _draw(points, 'POINTS', [end], (*FALLOFF_COLOR, 0.6))

    elif settings.type == 'RADIAL':
        center = Vector(settings.radial_center)
        sx, sy, sz = settings.radial_size
        x = Vector((sx, 0.0, 0.0))
        y = Vector((0.0, sy, 0.0))
        z = Vector((0.0, 0.0, sz))
        coords = _ellipse(center, x, y) + _ellipse(center, x, z) + _ellipse(center, y, z)
        gpu.state.line_width_set(1.5)
        _draw(shader, 'LINES', coords, (*FALLOFF_COLOR, 0.7))
        gpu.state.line_width_set(1.0)
        points = _point_uniform_shader()
        gpu.state.point_size_set(8.0)
        _draw(points, 'POINTS', [center], (*FALLOFF_COLOR, 1.0))


def _draw_falloff_weights(context):
    total = 0
    for ob in context.objects_in_mode:
        if ob.type == 'MESH':
            total += len(ob.data.vertices)
    if total > falloff.PREVIEW_VERTEX_LIMIT:
        return

    coords = []
    colors = []
    for target in falloff.gather_targets(context):
        for point, weight in zip(target.original, target.weights):
            coords.append(tuple(point))
            w = float(weight)
            colors.append((1.0, 0.25 + 0.75 * w, 0.1 * (1.0 - w), 0.35 + 0.65 * w))
    if not coords:
        return

    shader = _point_flat_shader()
    batch = batch_for_shader(shader, 'POINTS', {"pos": coords, "color": colors})
    gpu.state.depth_test_set('NONE')
    gpu.state.point_size_set(5.0)
    batch.draw(shader)


def _draw_falloff(context):
    settings = context.scene.nostalgia_falloff
    if settings.type not in falloff.CUSTOM_TYPES:
        return
    _draw_falloff_shape(settings)
    if settings.show_weights and context.mode == 'EDIT_MESH':
        _draw_falloff_weights(context)


# --------------------------------------------------------------------------
# Callback
# --------------------------------------------------------------------------

def _draw_callback():
    context = bpy.context
    prefs = get_prefs(context)
    if prefs is None or not prefs.modo_mode:
        return
    if context.scene is None:
        return
    rv3d = context.region_data
    if rv3d is None:
        return

    gpu.state.blend_set('ALPHA')
    gpu.state.depth_mask_set(False)
    try:
        _draw_workplane(context, rv3d, prefs)
        _draw_falloff(context)
    finally:
        gpu.state.point_size_set(1.0)
        gpu.state.line_width_set(1.0)
        gpu.state.depth_mask_set(True)
        gpu.state.depth_test_set('NONE')
        gpu.state.blend_set('NONE')


def register():
    global _handle
    if _handle is None and not bpy.app.background:
        _handle = bpy.types.SpaceView3D.draw_handler_add(
            _draw_callback, (), 'WINDOW', 'POST_VIEW')


def unregister():
    global _handle
    if _handle is not None:
        bpy.types.SpaceView3D.draw_handler_remove(_handle, 'WINDOW')
        _handle = None
    _shaders.clear()
