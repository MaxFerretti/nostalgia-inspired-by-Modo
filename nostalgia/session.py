# SPDX-License-Identifier: GPL-3.0-or-later
"""Exact return to Blender: what Nostalgia Mode may change, saved and restored.

capture() runs when Nostalgia is switched on, before anything changes. It
stores, as JSON in a custom property of every scene (so it survives saving the
file with Nostalgia on):

  * the active workspace;
  * per scene: 3D cursor, pivot point, transform orientation, proportional
    editing settings;
  * per 3D viewport of the Blender workspaces: floor and axis overlays;
  * the active 3D View tool of every Blender workspace for the current mode;
  * which datablocks already existed (so only Nostalgia's own get removed).

restore() runs after the Modo workspaces are gone. It puts all of that back,
removes the datablocks Nostalgia created (the "Workplane" orientation, the
panel-host trees, the old log text), then compares the result with the
snapshot and logs every difference left.
"""

import json

import bpy

SNAPSHOT_KEY = "nostalgia_snapshot"
ORIENTATION_NAME = "Workplane"
HOST_TREE_TYPE = "NostalgiaPanelTreeType"
LEGACY_LOG_TEXT = "Nostalgia Layout Log"
LAYOUT_KEY = "nostalgia_layout"

TOOL_SETTINGS = (
    "transform_pivot_point",
    "use_proportional_edit",
    "use_proportional_edit_objects",
    "use_proportional_connected",
    "use_proportional_projected",
    "proportional_edit_falloff",
    "proportional_size",
)
OVERLAYS = ("show_floor", "show_axis_x", "show_axis_y", "show_axis_z")


def _log(message):
    from . import layout

    layout.log(message)


# --------------------------------------------------------------------------
# Reading the current state
# --------------------------------------------------------------------------

def _scene_state(scene):
    ts = scene.tool_settings
    settings = {}
    for name in TOOL_SETTINGS:
        if hasattr(ts, name):
            settings[name] = getattr(ts, name)
    return {
        "cursor": [list(row) for row in scene.cursor.matrix],
        "tool_settings": settings,
        "orientation": scene.transform_orientation_slots[0].type,
    }


def _viewport_key(screen, index):
    return f"{screen.name}#{index}"


def _overlay_state():
    state = {}
    for screen in bpy.data.screens:
        workspace_is_ours = any(ws.get(LAYOUT_KEY) and screen in ws.screens[:] for ws in bpy.data.workspaces)
        if workspace_is_ours:
            continue
        for index, area in enumerate(screen.areas):
            if area.type != 'VIEW_3D':
                continue
            space = area.spaces.active
            state[_viewport_key(screen, index)] = {name: getattr(space.overlay, name) for name in OVERLAYS}
    return state


def _tool_state(context):
    tools = {}
    mode = context.mode
    for ws in bpy.data.workspaces:
        if ws.get(LAYOUT_KEY):
            continue
        try:
            tool = ws.tools.from_space_view3d_mode(mode, create=False)
        except (TypeError, ValueError):
            tool = None
        if tool is not None:
            tools[ws.name] = tool.idname
    return {"mode": mode, "tools": tools}


def _datablocks():
    return {
        "workspaces": sorted(ws.name for ws in bpy.data.workspaces if not ws.get(LAYOUT_KEY)),
        "node_groups": sorted(ng.name for ng in bpy.data.node_groups),
        "texts": sorted(t.name for t in bpy.data.texts),
        "orientation_existed": _orientation_exists(bpy.context.scene),
    }


def _orientation_exists(scene):
    slot = scene.transform_orientation_slots[0]
    previous = slot.type
    try:
        slot.type = ORIENTATION_NAME
    except TypeError:
        return False
    slot.type = previous
    return True


# --------------------------------------------------------------------------
# Capture / restore
# --------------------------------------------------------------------------

def has_snapshot(scene=None):
    scene = scene or bpy.context.scene
    return scene is not None and SNAPSHOT_KEY in scene


def capture(context):
    """Save the pre-Nostalgia state, unless this file already has one
    (saved with Nostalgia on: that older snapshot is the real 'before')."""
    if has_snapshot(context.scene):
        _log("snapshot: kept the one already in this file")
        return False
    window = context.window or (context.window_manager.windows[0] if context.window_manager.windows else None)
    workspace = window.workspace.name if window is not None and window.workspace is not None else ""
    shared = {
        "workspace": workspace,
        "overlays": _overlay_state(),
        "tools": _tool_state(context),
        "datablocks": _datablocks(),
    }
    for scene in bpy.data.scenes:
        snapshot = dict(shared)
        snapshot["scene"] = _scene_state(scene)
        scene[SNAPSHOT_KEY] = json.dumps(snapshot)
    _log(f"snapshot: saved (workspace '{workspace}', {len(shared['overlays'])} viewports, "
         f"{len(bpy.data.scenes)} scenes)")
    return True


def _restore_scene(scene, state):
    matrix = scene.cursor.matrix.copy()
    for row_index, row in enumerate(state["cursor"]):
        for col_index, value in enumerate(row):
            matrix[row_index][col_index] = value
    scene.cursor.matrix = matrix
    ts = scene.tool_settings
    for name, value in state["tool_settings"].items():
        try:
            setattr(ts, name, value)
        except (TypeError, ValueError, AttributeError):
            pass


def _restore_overlays(state):
    for screen in bpy.data.screens:
        for index, area in enumerate(screen.areas):
            values = state.get(_viewport_key(screen, index))
            if values is None or area.type != 'VIEW_3D':
                continue
            for name, value in values.items():
                setattr(area.spaces.active.overlay, name, value)


def _restore_tools(context, state):
    if context.mode != state["mode"]:
        _log(f"tools: mode is {context.mode}, snapshot was {state['mode']}: tools left as they are")
        return
    window = context.window or context.window_manager.windows[0]
    for ws_name, idname in state["tools"].items():
        ws = bpy.data.workspaces.get(ws_name)
        if ws is None:
            continue
        tool = ws.tools.from_space_view3d_mode(context.mode, create=False)
        if tool is not None and tool.idname == idname:
            continue
        try:
            with context.temp_override(window=window, workspace=ws):
                bpy.ops.wm.tool_set_by_id(name=idname, space_type='VIEW_3D')
        except (RuntimeError, TypeError) as error:
            _log(f"tools: could not restore '{idname}' in {ws_name}: {error}")


def _delete_orientation(context, scene, keep):
    if keep or not _orientation_exists(scene):
        return
    slot = scene.transform_orientation_slots[0]
    wanted = slot.type
    slot.type = ORIENTATION_NAME
    window = context.window or context.window_manager.windows[0]
    area = next((a for a in window.screen.areas if a.type == 'VIEW_3D'), None)
    try:
        if area is not None:
            region = next(r for r in area.regions if r.type == 'WINDOW')
            with context.temp_override(window=window, area=area, region=region, scene=scene):
                bpy.ops.transform.delete_orientation()
        else:
            with context.temp_override(window=window, scene=scene):
                bpy.ops.transform.delete_orientation()
    except RuntimeError as error:
        _log(f"orientation: could not delete '{ORIENTATION_NAME}': {error}")
    if wanted != ORIENTATION_NAME:
        try:
            slot.type = wanted
        except TypeError:
            pass


def _delete_created_datablocks(before):
    for tree in list(bpy.data.node_groups):
        if tree.bl_idname == HOST_TREE_TYPE and tree.name not in before["node_groups"]:
            bpy.data.node_groups.remove(tree)
    text = bpy.data.texts.get(LEGACY_LOG_TEXT)
    if text is not None and LEGACY_LOG_TEXT not in before["texts"]:
        bpy.data.texts.remove(text)


def restore(context):
    """Back to the snapshot. Returns the list of differences left (empty = exact)."""
    scene = context.scene
    if not has_snapshot(scene):
        _log("restore: no snapshot in this file, nothing to restore")
        return []
    snapshot = json.loads(scene[SNAPSHOT_KEY])

    for each in bpy.data.scenes:
        if SNAPSHOT_KEY not in each:
            continue
        state = json.loads(each[SNAPSHOT_KEY])
        _delete_orientation(context, each, state["datablocks"]["orientation_existed"])
        _restore_scene(each, state["scene"])
        orientation = state["scene"]["orientation"]
        try:
            each.transform_orientation_slots[0].type = orientation
        except TypeError:
            pass
    _restore_overlays(snapshot["overlays"])
    _restore_tools(context, snapshot["tools"])
    _delete_created_datablocks(snapshot["datablocks"])

    differences = compare(context, snapshot)
    for each in bpy.data.scenes:
        if SNAPSHOT_KEY in each:
            del each[SNAPSHOT_KEY]
    if differences:
        for line in differences:
            _log(f"restore: DIFFERENCE {line}")
    else:
        _log("restore: exact, nothing differs from before Nostalgia")
    return differences


def compare(context, snapshot):
    """Human-readable differences between now and the snapshot."""
    differences = []
    current = _scene_state(context.scene)
    before = snapshot["scene"]
    for row_now, row_before in zip(current["cursor"], before["cursor"]):
        if any(abs(a - b) > 1e-6 for a, b in zip(row_now, row_before)):
            differences.append("3D cursor moved")
            break
    for name, value in before["tool_settings"].items():
        now = current["tool_settings"].get(name)
        if isinstance(value, float):
            same = now is not None and abs(now - value) < 1e-6
        else:
            same = now == value
        if not same:
            differences.append(f"tool setting {name}: {value!r} -> {now!r}")
    if current["orientation"] != before["orientation"]:
        differences.append(f"transform orientation: {before['orientation']} -> {current['orientation']}")

    overlays = _overlay_state()
    for key, values in snapshot["overlays"].items():
        if key in overlays and overlays[key] != values:
            differences.append(f"viewport {key} overlays: {values} -> {overlays[key]}")

    blocks = _datablocks()
    old = snapshot["datablocks"]
    for kind in ("workspaces", "node_groups", "texts"):
        added = sorted(set(blocks[kind]) - set(old[kind]))
        if added:
            differences.append(f"{kind} added: {added}")
    leftover = [ws.name for ws in bpy.data.workspaces if ws.get(LAYOUT_KEY)]
    if leftover:
        differences.append(f"Modo workspaces still present: {leftover}")
    if blocks["orientation_existed"] and not old["orientation_existed"]:
        differences.append(f"'{ORIENTATION_NAME}' orientation still present")

    window = context.window or (context.window_manager.windows[0] if context.window_manager.windows else None)
    if window is not None and snapshot["workspace"] and window.workspace.name != snapshot["workspace"]:
        differences.append(f"workspace: {snapshot['workspace']} -> {window.workspace.name} (may switch on next redraw)")
    return differences


def previous_workspace(context=None):
    context = context or bpy.context
    scene = context.scene
    if scene is None or not has_snapshot(scene):
        return ""
    return json.loads(scene[SNAPSHOT_KEY]).get("workspace", "")
