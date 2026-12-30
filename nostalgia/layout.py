# SPDX-License-Identifier: GPL-3.0-or-later
"""Modo layout, built by script as Blender workspaces.

Workspaces:
  Model - toolbox | 3D viewport | Item List (top) / Properties (bottom)
  UV    - UV editor | 3D viewport

Blender applies workspace switches and area splits on the next event-loop
pass, so the build runs as a queue of small steps, one per timer tick.

Every step is logged to the system console and to a log file in the
extension's user folder (nothing is written into the .blend). "Copy Layout
Log" in the preferences puts it on the clipboard, ready to be sent back.
"""

import os
import time

import bpy

from . import hosts, session
from .prefs import get_prefs

LAYOUT_KEY = "nostalgia_layout"
LOG_FILE = "layout_log.txt"
TICK = 0.05
MAX_WAIT_TICKS = 40

# Each plan row: (part to split, direction, factor, role of left/bottom, role of right/top).
# Roles: a host role, 'VIEW_3D', 'UV', or 'SPLIT:<part>' to split that part in a later row.
MODEL_PLAN = (
    ("ROOT", 'VERTICAL', 0.14, 'TOOLBOX', 'SPLIT:REST'),
    ("REST", 'VERTICAL', 0.78, 'VIEW_3D', 'SPLIT:RIGHT'),
    ("RIGHT", 'HORIZONTAL', 0.42, 'PROPERTIES', 'ITEMS'),
)
UV_PLAN = (
    ("ROOT", 'VERTICAL', 0.5, 'UV', 'VIEW_3D'),
)
LAYOUTS = (
    ("Model", MODEL_PLAN),
    ("UV", UV_PLAN),
)
DEFAULT_LAYOUT = "Model"

_builder = None
_previous_workspace = ""


# --------------------------------------------------------------------------
# Logging
# --------------------------------------------------------------------------

def log_path():
    try:
        directory = bpy.utils.extension_path_user(__package__, path="", create=True)
    except (ValueError, TypeError, AttributeError):
        directory = bpy.utils.user_resource('CONFIG', path="nostalgia", create=True)
    return os.path.join(directory, LOG_FILE)


def log(message):
    prefs = get_prefs()
    if prefs is not None and not prefs.layout_log:
        return
    line = f"[Nostalgia layout {time.strftime('%H:%M:%S')}] {message}"
    print(line)
    try:
        with open(log_path(), "a", encoding="utf-8") as handle:
            handle.write(line + "\n")
    except OSError:
        pass


def _describe(area):
    return f"{area.type}/{area.ui_type} x={area.x} y={area.y} w={area.width} h={area.height}"


# --------------------------------------------------------------------------
# Queries
# --------------------------------------------------------------------------

def nostalgia_workspaces():
    return [ws for ws in bpy.data.workspaces if ws.get(LAYOUT_KEY)]


def find_layout(name):
    for ws in nostalgia_workspaces():
        if ws.get(LAYOUT_KEY) == name:
            return ws
    return None


def is_building():
    return _builder is not None


def _main_window():
    wm = bpy.context.window_manager
    if wm is None or not wm.windows:
        return None
    return wm.windows[0]


def _fallback_workspace():
    remembered = session.previous_workspace()
    if remembered:
        ws = bpy.data.workspaces.get(remembered)
        if ws is not None and not ws.get(LAYOUT_KEY):
            return ws
    if _previous_workspace:
        ws = bpy.data.workspaces.get(_previous_workspace)
        if ws is not None and not ws.get(LAYOUT_KEY):
            return ws
    ws = bpy.data.workspaces.get("Layout")
    if ws is not None:
        return ws
    for ws in bpy.data.workspaces:
        if not ws.get(LAYOUT_KEY):
            return ws
    return None


# --------------------------------------------------------------------------
# Step runner
# --------------------------------------------------------------------------

class _Builder:
    """Runs queued steps one per timer tick. A step returns True when done,
    False to be retried on the next tick."""

    def __init__(self, window, steps, label):
        self.window = window
        self.steps = list(steps)
        self.label = label
        self.waits = 0
        self.state = {}

    def tick(self):
        global _builder
        if not self.steps:
            log(f"{self.label}: done")
            _builder = None
            return None
        step = self.steps[0]
        try:
            finished = step(self)
        except Exception as error:  # keep Blender usable whatever happens
            log(f"{self.label}: step {step.__name__} failed: {error!r}")
            _builder = None
            return None
        if finished:
            self.steps.pop(0)
            self.waits = 0
        else:
            self.waits += 1
            if self.waits > MAX_WAIT_TICKS:
                log(f"{self.label}: step {step.__name__} timed out")
                _builder = None
                return None
        return TICK

    def override(self, **kwargs):
        screen = self.window.screen
        return bpy.context.temp_override(window=self.window, screen=screen, **kwargs)


def cancel():
    """Stop a running build (its finished steps stay as they are)."""
    global _builder
    if _builder is None:
        return
    if bpy.app.timers.is_registered(_builder.tick):
        bpy.app.timers.unregister(_builder.tick)
    log(f"{_builder.label}: cancelled")
    _builder = None


def _start(window, steps, label, replace=False):
    global _builder
    if _builder is not None:
        if not replace:
            log(f"{label}: ignored, '{_builder.label}' still running")
            return False
        cancel()
    _builder = _Builder(window, steps, label)
    log(f"{label}: start")
    bpy.app.timers.register(_builder.tick, first_interval=TICK)
    return True


# --------------------------------------------------------------------------
# Steps
# --------------------------------------------------------------------------

def _step_remember_previous(builder):
    global _previous_workspace
    current = builder.window.workspace
    if current is not None and not current.get(LAYOUT_KEY):
        _previous_workspace = current.name
        log(f"previous workspace: {current.name}")
    return True


def _make_duplicate_step(name):
    def duplicate(builder):
        before = {ws.as_pointer() for ws in bpy.data.workspaces}
        with builder.override():
            bpy.ops.workspace.duplicate()
        created = [ws for ws in bpy.data.workspaces if ws.as_pointer() not in before]
        if not created:
            raise RuntimeError("workspace.duplicate created nothing")
        ws = created[0]
        ws.name = name
        ws[LAYOUT_KEY] = name
        builder.state["workspace"] = ws
        builder.window.workspace = ws
        log(f"{name}: workspace created ({ws.name})")
        return True
    duplicate.__name__ = f"duplicate_{name}"
    return duplicate


def _wait_active(builder):
    ws = builder.state["workspace"]
    if builder.window.workspace != ws:
        return False
    log(f"{ws.name}: active, screen has {len(builder.window.screen.areas)} areas")
    return True


def _close_extra_areas(builder):
    screen = builder.window.screen
    if len(screen.areas) <= 1:
        area = screen.areas[0]
        area.type = 'VIEW_3D'
        builder.state["parts"] = {"ROOT": area}
        log(f"single area: {_describe(area)}")
        return True
    smallest = min(screen.areas, key=lambda a: a.width * a.height)
    with builder.override(area=smallest):
        bpy.ops.screen.area_close()
    return False


def _make_split_step(part, direction, factor):
    def split(builder):
        screen = builder.window.screen
        area = builder.state["parts"][part]
        before = {a.as_pointer() for a in screen.areas}
        with builder.override(area=area):
            bpy.ops.screen.area_split(direction=direction, factor=factor)
        created = [a for a in screen.areas if a.as_pointer() not in before]
        if not created:
            raise RuntimeError(f"area_split on {part} created nothing")
        builder.state["pending"] = (part, area, created[0], direction)
        return True
    split.__name__ = f"split_{part}"
    return split


def _make_resolve_step(first_role, second_role):
    def resolve(builder):
        part, original, created, direction = builder.state.pop("pending")
        pair = [original, created]
        if direction == 'VERTICAL':
            if original.x != created.x:
                pair.sort(key=lambda a: a.x)
            else:
                log(f"{part}: geometry not updated, assuming original area is left")
        else:
            if original.y != created.y:
                pair.sort(key=lambda a: a.y)
            else:
                log(f"{part}: geometry not updated, assuming original area is bottom")
        first, second = pair
        log(f"{part} {direction}: first={_describe(first)} | second={_describe(second)}")
        _assign(builder, first, first_role)
        _assign(builder, second, second_role)
        return True
    resolve.__name__ = "resolve"
    return resolve


def _assign(builder, area, role):
    if role.startswith("SPLIT:"):
        builder.state["parts"][role[6:]] = area
        return
    if role == 'VIEW_3D':
        area.type = 'VIEW_3D'
        space = area.spaces.active
        space.show_region_toolbar = False
        space.show_region_ui = False
        return
    if role == 'UV':
        area.ui_type = 'UV'
        return
    hosts.setup_host_area(area, role)


def _step_flip_toolbox(builder):
    """Put the toolbox sidebar on the left edge, so its tabs sit on the outside like Modo's."""
    for area in builder.window.screen.areas:
        if area.type != 'NODE_EDITOR':
            continue
        tree = area.spaces.active.node_tree
        if tree is None or tree.get(hosts.ROLE_KEY) != 'TOOLBOX':
            continue
        for region in area.regions:
            if region.type == 'UI' and region.alignment == 'RIGHT':
                with builder.override(area=area, region=region):
                    bpy.ops.screen.region_flip()
                log(f"toolbox sidebar flipped to the left ({_describe(area)})")
    return True


def _host_areas(screen):
    for area in screen.areas:
        if area.type != 'NODE_EDITOR':
            continue
        tree = area.spaces.active.node_tree
        if tree is not None and tree.get(hosts.ROLE_KEY):
            yield area


def _sidebar(area):
    for region in area.regions:
        if region.type == 'UI':
            return region
    return None


def _wait_sidebars(builder):
    """Sidebar sizes are known only after Blender has laid the regions out."""
    for area in _host_areas(builder.window.screen):
        region = _sidebar(area)
        if region is None or region.width <= 1:
            return False
    return True


_failed_fits = {}   # (screen, edge x) -> area width a move could not change


def fit_columns(window):
    """Make each column exactly as wide as its sidebar: no empty node canvas beside it.

    Returns the number of edges moved."""
    screen = window.screen
    moved_edges = set()
    for area in list(_host_areas(screen)):
        region = _sidebar(area)
        if region is None or region.width <= 1:
            continue  # sidebar hidden or not laid out yet
        excess = area.width - region.width
        if excess <= 2:
            continue
        on_left = area.x <= 1
        edge_x = area.x + area.width if on_left else area.x
        if edge_x in moved_edges:
            continue
        key = (screen.as_pointer(), edge_x)
        if _failed_fits.get(key) == area.width:
            continue  # this exact move did nothing last time: do not retry forever
        delta = -excess if on_left else excess
        before = area.width
        with bpy.context.temp_override(window=window, screen=screen, area=area):
            bpy.ops.screen.area_move(x=edge_x, y=area.y + area.height // 2, delta=delta)
        moved_edges.add(edge_x)
        if area.width == before:
            _failed_fits[key] = before
        else:
            _failed_fits.pop(key, None)
        log(f"fit column: moved edge at x={edge_x} by {delta}px "
            f"(sidebar {region.width}px, area {before}px -> {area.width}px)")
    return len(moved_edges)


def _step_fit_columns(builder):
    fit_columns(builder.window)
    return True


WATCH_INTERVAL = 0.5


def _watch_columns():
    """Blender scales areas proportionally when the window is resized (or a file
    opens in a window of another size), but a sidebar keeps its width: refit."""
    if _builder is None:
        wm = bpy.context.window_manager
        for window in (wm.windows if wm is not None else ()):
            workspace = window.workspace
            if workspace is None or not workspace.get(LAYOUT_KEY):
                continue
            try:
                fit_columns(window)
            except Exception as error:  # never break Blender's event loop
                log(f"fit column watch failed: {error!r}")
    return WATCH_INTERVAL


def start_watch():
    if not bpy.app.timers.is_registered(_watch_columns):
        bpy.app.timers.register(_watch_columns, first_interval=WATCH_INTERVAL, persistent=True)


def stop_watch():
    if bpy.app.timers.is_registered(_watch_columns):
        bpy.app.timers.unregister(_watch_columns)
    _failed_fits.clear()


def _make_layout_steps(name, plan):
    steps = [_make_duplicate_step(name), _wait_active, _close_extra_areas]
    for part, direction, factor, first_role, second_role in plan:
        steps.append(_make_split_step(part, direction, factor))
        steps.append(_make_resolve_step(first_role, second_role))
    if any('TOOLBOX' in (row[3], row[4]) for row in plan):
        steps.append(_step_flip_toolbox)
    if any(role in hosts.ROLES for row in plan for role in (row[3], row[4])):
        steps.append(_wait_sidebars)
        steps.append(_step_fit_columns)
    return steps


def _step_reorder(builder):
    for name, _plan in reversed(LAYOUTS):
        ws = find_layout(name)
        if ws is None:
            continue
        with builder.override(workspace=ws):
            bpy.ops.workspace.reorder_to_front()
    return True


def _make_activate_step(name):
    def activate(builder):
        ws = find_layout(name)
        if ws is not None:
            builder.window.workspace = ws
            log(f"activated {name}")
        return True
    activate.__name__ = f"activate_{name}"
    return activate


def _step_back_to_blender(builder):
    ws = _fallback_workspace()
    if ws is not None and builder.window.workspace.get(LAYOUT_KEY):
        builder.window.workspace = ws
        log(f"back to {ws.name}")
    return True


def _wait_not_nostalgia(builder):
    current = builder.window.workspace
    return current is None or not current.get(LAYOUT_KEY)


def _step_delete_layouts(builder):
    for ws in nostalgia_workspaces():
        name = ws.name
        try:
            with builder.override(workspace=ws):
                bpy.ops.workspace.delete()
        except RuntimeError as error:
            log(f"could not delete {name}: {error}")
    leftover = [ws.name for ws in nostalgia_workspaces()]
    if leftover:
        builder.state["delete_tries"] = builder.state.get("delete_tries", 0) + 1
        if builder.state["delete_tries"] < 5:
            return False
        log(f"workspaces left after deleting: {leftover}")
    else:
        log("Modo workspaces deleted")
    return True


def _step_restore_session(builder):
    with bpy.context.temp_override(window=builder.window):
        session.restore(bpy.context)
    return True


# --------------------------------------------------------------------------
# Public API
# --------------------------------------------------------------------------

def enter(context=None):
    """Nostalgia Mode on: build missing layouts, then show the Model layout."""
    window = _main_window()
    if window is None:
        return False
    steps = [_step_remember_previous]
    for name, plan in LAYOUTS:
        if find_layout(name) is None:
            steps.extend(_make_layout_steps(name, plan))
    steps.append(_step_reorder)
    steps.append(_make_activate_step(DEFAULT_LAYOUT))
    return _start(window, steps, "enter")


def leave(context=None):
    """Nostalgia Mode off: go back to the Blender workspace used before."""
    window = _main_window()
    if window is None:
        return False
    steps = [_step_back_to_blender, _wait_not_nostalgia, _step_restore_session]
    return _start(window, steps, "leave", replace=True)


def rebuild(context=None):
    window = _main_window()
    if window is None:
        return False
    steps = [_step_remember_previous, _step_back_to_blender, _wait_not_nostalgia, _step_delete_layouts]
    for name, plan in LAYOUTS:
        steps.extend(_make_layout_steps(name, plan))
    steps.append(_step_reorder)
    steps.append(_make_activate_step(DEFAULT_LAYOUT))
    return _start(window, steps, "rebuild")


def remove(context=None):
    window = _main_window()
    if window is None:
        return False
    steps = [_step_back_to_blender, _wait_not_nostalgia, _step_delete_layouts, _step_restore_session]
    return _start(window, steps, "remove", replace=True)


class NST_OT_layout_rebuild(bpy.types.Operator):
    """Delete and rebuild the Modo layout workspaces"""
    bl_idname = "nostalgia.layout_rebuild"
    bl_label = "Rebuild Modo Layout"

    def execute(self, context):
        if not rebuild(context):
            self.report({'WARNING'}, "A layout build is already running")
            return {'CANCELLED'}
        return {'FINISHED'}


class NST_OT_layout_remove(bpy.types.Operator):
    """Remove the Modo layout workspaces from this file"""
    bl_idname = "nostalgia.layout_remove"
    bl_label = "Remove Modo Layout"

    def execute(self, context):
        if not remove(context):
            self.report({'WARNING'}, "A layout build is already running")
            return {'CANCELLED'}
        return {'FINISHED'}


class NST_OT_layout_clear_log(bpy.types.Operator):
    """Empty the layout log file"""
    bl_idname = "nostalgia.layout_clear_log"
    bl_label = "Clear Layout Log"

    def execute(self, context):
        try:
            open(log_path(), "w", encoding="utf-8").close()
        except OSError as error:
            self.report({'WARNING'}, str(error))
            return {'CANCELLED'}
        return {'FINISHED'}


class NST_OT_layout_copy_log(bpy.types.Operator):
    """Copy the layout log to the clipboard, ready to paste in a message"""
    bl_idname = "nostalgia.layout_copy_log"
    bl_label = "Copy Layout Log"

    def execute(self, context):
        try:
            with open(log_path(), encoding="utf-8") as handle:
                content = handle.read()
        except OSError:
            content = ""
        context.window_manager.clipboard = content
        self.report({'INFO'}, f"Layout log copied ({content.count(chr(10))} lines)")
        return {'FINISHED'}


classes = (
    NST_OT_layout_rebuild,
    NST_OT_layout_remove,
    NST_OT_layout_clear_log,
    NST_OT_layout_copy_log,
)
