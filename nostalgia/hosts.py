# SPDX-License-Identifier: GPL-3.0-or-later
"""Panel host areas for the Modo layout.

Python cannot create new editors, so the side columns of the Modo layout are
Node Editors showing a custom "Nostalgia" tree type. Each column gets its own
tree datablock whose "nostalgia_role" says what to show in the sidebar:

  TOOLBOX     - left column, Modo toolbox: vertical tabs (Basic, Mesh Edit, Vertex,
                Edge, Polygon, Deform) with collapsible groups
  ITEMS       - right column top, tabs: Item List / Shading / Groups / Images
  PROPERTIES  - right column bottom, tabs: Properties / Display

Toolbox buttons run in the main 3D viewport of the window (not in the host
area), so tools and redo panels behave as if launched from the viewport.
"""

import bpy
from bpy.props import EnumProperty, IntProperty, StringProperty

from . import falloff, icons, itemlist
from .falloff import FALLOFF_TYPES

TREE_ID = "NostalgiaPanelTreeType"
ROLE_KEY = "nostalgia_role"
ROLES = ('TOOLBOX', 'ITEMS', 'PROPERTIES')


# --------------------------------------------------------------------------
# Host tree
# --------------------------------------------------------------------------

class NST_PanelTree(bpy.types.NodeTree):
    """Nostalgia panel host (Modo-style side columns)"""
    bl_idname = TREE_ID
    bl_label = "Nostalgia"
    bl_icon = 'MESH_MONKEY'


def host_tree(role):
    """The tree datablock for a role, created on demand."""
    for tree in bpy.data.node_groups:
        if tree.bl_idname == TREE_ID and tree.get(ROLE_KEY) == role:
            return tree
    tree = bpy.data.node_groups.new(f"Nostalgia {role.title()}", TREE_ID)
    tree[ROLE_KEY] = role
    tree.use_fake_user = True
    return tree


def host_role(context):
    space = context.space_data
    if space is None or space.type != 'NODE_EDITOR':
        return None
    if space.tree_type != TREE_ID:
        return None
    tree = space.node_tree
    if tree is None:
        return None
    return tree.get(ROLE_KEY)


def setup_host_area(area, role):
    """Turn an area into a Nostalgia host for `role`."""
    area.ui_type = TREE_ID
    space = area.spaces.active
    space.node_tree = host_tree(role)
    space.show_region_ui = True
    space.show_region_toolbar = False


# --------------------------------------------------------------------------
# Running things in the main viewport
# --------------------------------------------------------------------------

def find_viewport(context):
    window = context.window
    if window is None:
        return None
    best = None
    for area in window.screen.areas:
        if area.type != 'VIEW_3D':
            continue
        if best is None or area.width * area.height > best.width * best.height:
            best = area
    if best is None:
        return None
    for region in best.regions:
        if region.type == 'WINDOW':
            return window, best, region
    return None


def call_in_viewport(context, function):
    found = find_viewport(context)
    if found is None:
        return function()
    window, area, region = found
    with context.temp_override(window=window, area=area, region=region):
        return function()


# --------------------------------------------------------------------------
# Toolbox actions
# --------------------------------------------------------------------------
# kind TOOL    -> activate a Blender tool (persistent, like Modo tools)
# kind OP      -> run an operator once (EXEC), in the viewport
# kind INVOKE  -> run an operator interactively, in the viewport
# Operator names may list alternatives (renamed across Blender versions).

def _action(label, icon, kind, target, props=None, edit=True):
    return {"label": label, "icon": icon, "kind": kind, "target": target,
            "props": props or {}, "edit": edit}


def _tool(label, icon, tool_id):
    return _action(label, icon, 'TOOL', tool_id)


def _op(label, icon, idname, props=None, edit=True):
    return _action(label, icon, 'OP', idname, props, edit)


def _wp(label, icon, idname, props=None):
    return _action(label, "nst:" + icon, 'OP', idname, props, False)


# Modo-style toolbox: tab -> groups -> commands.
# Icons starting with "nst:" are Nostalgia's own (nostalgia/icons).
TOOLBOX_TABS = (
    ("Basic", (
        ("Primitives", (
            ("CUBE", _op("Cube", 'MESH_CUBE', "nostalgia.add_primitive", {"primitive": 'CUBE'}, False)),
            ("SPHERE", _op("Sphere", 'MESH_UVSPHERE', "nostalgia.add_primitive", {"primitive": 'UV_SPHERE'}, False)),
            ("CYLINDER", _op("Cylinder", 'MESH_CYLINDER', "nostalgia.add_primitive",
                             {"primitive": 'CYLINDER'}, False)),
            ("PLANE", _op("Plane", 'MESH_PLANE', "nostalgia.add_primitive", {"primitive": 'PLANE'}, False)),
            ("CONE", _op("Cone", 'MESH_CONE', "nostalgia.add_primitive", {"primitive": 'CONE'}, False)),
            ("TORUS", _op("Torus", 'MESH_TORUS', "nostalgia.add_primitive", {"primitive": 'TORUS'}, False)),
        )),
        ("Workplane", (
            ("WP_ALIGN", _wp("Align to Selection", "wp_align_selection", "nostalgia.workplane_align_selection")),
            ("WP_VIEW", _wp("Align to View", "wp_align_view", "nostalgia.workplane_align_view")),
            ("WP_CURSOR", _wp("From 3D Cursor", "wp_from_cursor", "nostalgia.workplane_from_cursor")),
            ("WP_LOCK", _wp("Lock Current", "wp_lock", "nostalgia.workplane_lock_current")),
            ("WP_RESET", _wp("Reset", "wp_reset", "nostalgia.workplane_reset")),
        )),
        ("Transform", (
            ("MOVE", _op("Move", 'EMPTY_ARROWS', "nostalgia.transform_tool", {"kind": 'MOVE'}, False)),
            ("ROTATE", _op("Rotate", 'DRIVER_ROTATIONAL_DIFFERENCE', "nostalgia.transform_tool",
                           {"kind": 'ROTATE'}, False)),
            ("SCALE", _op("Scale", 'FULLSCREEN_ENTER', "nostalgia.transform_tool", {"kind": 'SCALE'}, False)),
            ("TRANSFORM", _op("Transform", 'ORIENTATION_GIMBAL', "nostalgia.transform_tool",
                              {"kind": 'TRANSFORM'}, False)),
        )),
        ("Selection", (
            ("SEL_VERT", _op("Vertices", 'VERTEXSEL', "nostalgia.select_mode", {"mode": 'VERT'}, False)),
            ("SEL_EDGE", _op("Edges", 'EDGESEL', "nostalgia.select_mode", {"mode": 'EDGE'}, False)),
            ("SEL_FACE", _op("Polygons", 'FACESEL', "nostalgia.select_mode", {"mode": 'FACE'}, False)),
            ("SEL_ITEM", _op("Items", 'OBJECT_DATA', "nostalgia.select_mode", {"mode": 'ITEM'}, False)),
            ("LOOP", _op("Loop", 'EDGESEL', ("mesh.select_edge_loop_multi", "mesh.loop_multi_select"))),
            ("RING", _op("Ring", 'EDGESEL', ("mesh.select_edge_ring_multi", "mesh.loop_multi_select"))),
            ("MORE", _op("Expand", 'ADD', "mesh.select_more")),
            ("LESS", _op("Contract", 'REMOVE', "mesh.select_less")),
            ("CONNECTED", _op("Connected", 'LINKED', "mesh.select_linked")),
            ("INVERT", _op("Invert", 'ARROW_LEFTRIGHT', "mesh.select_all", {"action": 'INVERT'})),
        )),
    )),
    ("Mesh Edit", (
        ("Edit", (
            ("BEVEL", _tool("Bevel", 'MOD_BEVEL', "builtin.bevel")),
            ("EXTRUDE", _tool("Extrude", 'EXPORT', "builtin.extrude_region")),
            ("LOOP_SLICE", _tool("Loop Slice", 'MOD_MULTIRES', "builtin.loop_cut")),
            ("EDGE_SLICE", _tool("Edge Slice", 'SNAP_MIDPOINT', "builtin.offset_edge_loop_cut")),
            ("BRIDGE", _op("Bridge", 'MOD_REMESH', "mesh.bridge_edge_loops")),
            ("THICKEN", _op("Thicken", 'MOD_SOLIDIFY', "mesh.solidify")),
            ("SUBDIVIDE", _op("Subdivide", 'MOD_SUBSURF', "mesh.subdivide")),
            ("MERGE", _op("Merge", 'AUTOMERGE_OFF', "mesh.merge", {"type": 'CENTER'})),
            ("SYMMETRIZE", _op("Symmetrize", 'MOD_MIRROR', "mesh.symmetrize")),
        )),
        ("Cut & Draw", (
            ("KNIFE", _tool("Knife", 'SCULPTMODE_HLT', "builtin.knife")),
            ("SLICE", _tool("Slice", 'MOD_BOOLEAN', "builtin.bisect")),
            ("PEN", _tool("Pen", 'GREASEPENCIL', "builtin.poly_build")),
            ("SPIN", _tool("Spin", 'MOD_SCREW', "builtin.spin")),
        )),
    )),
    ("Vertex", (
        ("Vertex", (
            ("V_MERGE", _op("Merge", 'AUTOMERGE_OFF', "mesh.merge", {"type": 'CENTER'})),
            ("V_JOIN", _op("Join", 'LINKED', "mesh.vert_connect_path")),
            ("V_CHAMFER", _action("Chamfer", 'MOD_BEVEL', 'INVOKE', "mesh.bevel", {"affect": 'VERTICES'})),
            ("V_SLIDE", _tool("Slide", 'ARROW_LEFTRIGHT', "builtin.vertex_slide")),
            ("V_SMOOTH", _op("Smooth", 'MOD_SMOOTH', "mesh.vertices_smooth")),
            ("V_SPLIT", _tool("Split", 'MOD_EDGESPLIT', "builtin.rip_region")),
            ("V_REMOVE", _op("Remove", 'X', "mesh.dissolve_verts")),
        )),
    )),
    ("Edge", (
        ("Edge", (
            ("E_BEVEL", _tool("Bevel", 'MOD_BEVEL', "builtin.bevel")),
            ("E_SLIDE", _tool("Slide", 'ARROW_LEFTRIGHT', "builtin.edge_slide")),
            ("E_LOOP_SLICE", _tool("Loop Slice", 'MOD_MULTIRES', "builtin.loop_cut")),
            ("E_EXTEND", _tool("Extend", 'EXPORT', "builtin.extrude_region")),
            ("E_BRIDGE", _op("Bridge", 'MOD_REMESH', "mesh.bridge_edge_loops")),
            ("E_SPIN", _op("Spin Edge", 'FILE_REFRESH', "mesh.edge_rotate")),
            ("E_COLLAPSE", _op("Collapse", 'FULLSCREEN_EXIT', "mesh.edge_collapse")),
            ("E_REMOVE", _op("Remove", 'X', "mesh.dissolve_edges")),
        )),
    )),
    ("Polygon", (
        ("Polygon", (
            ("POLY_BEVEL", _op("Polygon Bevel", 'FACESEL', "nostalgia.polygon_bevel_tool", edit=False)),
            ("P_EXTRUDE", _tool("Extrude", 'EXPORT', "builtin.extrude_region")),
            ("SMOOTH_SHIFT", _tool("Smooth Shift", 'NORMALS_FACE', "builtin.extrude_along_normals")),
            ("P_THICKEN", _op("Thicken", 'MOD_SOLIDIFY', "mesh.solidify")),
            ("P_BRIDGE", _op("Bridge", 'MOD_REMESH', "mesh.bridge_edge_loops")),
            ("MAKE_POLY", _op("Make Polygon", 'MESH_PLANE', "mesh.edge_face_add")),
            ("FLIP", _op("Flip", 'NORMALS_FACE', "mesh.flip_normals")),
            ("TRIPLE", _op("Triple", 'MOD_TRIANGULATE', "mesh.quads_convert_to_tris")),
            ("QUADRUPLE", _op("Quadruple", 'MESH_GRID', "mesh.tris_convert_to_quads")),
            ("P_SUBDIVIDE", _op("Subdivide", 'MOD_SUBSURF', "mesh.subdivide")),
            ("P_REMOVE", _op("Remove", 'X', "mesh.dissolve_faces")),
        )),
    )),
    ("Deform", (
        ("Deform", (
            ("PUSH", _tool("Push", 'FULLSCREEN_EXIT', "builtin.push_pull")),
            ("SMOOTH", _tool("Smooth", 'MOD_SMOOTH', "builtin.smooth")),
            ("JITTER", _tool("Jitter", 'RNDCURVE', "builtin.randomize")),
            ("TO_SPHERE", _tool("To Sphere", 'SPHERE', "builtin.to_sphere")),
            ("SHEAR", _tool("Shear", 'MOD_SIMPLEDEFORM', "builtin.shear")),
        )),
    )),
)

ACTIONS = {}
for _tab, _groups in TOOLBOX_TABS:
    for _group, _items in _groups:
        for _key, _value in _items:
            ACTIONS[_key] = _value


def _resolve_operator(target):
    candidates = (target,) if isinstance(target, str) else target
    for idname in candidates:
        module_name, op_name = idname.split(".")
        module = getattr(bpy.ops, module_name, None)
        if module is not None and op_name in dir(module):
            return getattr(module, op_name)
    return None


def _ensure_edit_mode(context):
    if context.mode == 'EDIT_MESH':
        return True
    obj = context.active_object
    if obj is None or obj.type != 'MESH':
        return False
    bpy.ops.object.mode_set(mode='EDIT')
    return True


def run_action(context, key):
    """Run a toolbox action. Returns (ok, message)."""
    action = ACTIONS[key]

    def run():
        ctx = bpy.context
        if action["edit"] and not _ensure_edit_mode(ctx):
            return False, "Make a mesh active first"
        if action["kind"] == 'TOOL':
            bpy.ops.wm.tool_set_by_id(name=action["target"], space_type='VIEW_3D')
            return True, ""
        operator = _resolve_operator(action["target"])
        if operator is None:
            return False, f"{action['label']} is not available in this Blender version"
        if not operator.poll():
            return False, f"{action['label']}: nothing to do here"
        mode = 'INVOKE_DEFAULT' if action["kind"] == 'INVOKE' else 'EXEC_DEFAULT'
        operator(mode, **action["props"])
        return True, ""

    return call_in_viewport(context, run)


class NST_OT_toolbox(bpy.types.Operator):
    """Run a Modo toolbox command in the main 3D viewport"""
    bl_idname = "nostalgia.toolbox"
    bl_label = "Toolbox"
    bl_options = {'UNDO'}

    action: StringProperty(options={'HIDDEN'})

    @classmethod
    def description(cls, context, properties):
        action = ACTIONS.get(properties.action)
        if action is None:
            return ""
        if action["kind"] == 'TOOL':
            return f"{action['label']}: activate the tool in the viewport"
        return f"{action['label']}: run on the current selection"

    def execute(self, context):
        if self.action not in ACTIONS:
            return {'CANCELLED'}
        ok, message = run_action(context, self.action)
        if not ok:
            self.report({'INFO'}, message)
            return {'CANCELLED'}
        return {'FINISHED'}


# --------------------------------------------------------------------------
# Panels
# --------------------------------------------------------------------------

class _HostPanel:
    bl_space_type = 'NODE_EDITOR'
    bl_region_type = 'UI'
    bl_category = "Nostalgia"
    host_role = ''

    @classmethod
    def poll(cls, context):
        return host_role(context) == cls.host_role


def draw_action(layout, key):
    action = ACTIONS[key]
    icon = action["icon"]
    if icon.startswith("nst:"):
        op = layout.operator("nostalgia.toolbox", text=action["label"], icon_value=icons.get(icon[4:]))
    else:
        op = layout.operator("nostalgia.toolbox", text=action["label"], icon=icon)
    op.action = key


def _toolbox_group_panel(order, tab, group, items):
    def draw(self, context):
        col = self.layout.column(align=True)
        col.scale_y = 1.15
        for key, _action_data in items:
            draw_action(col, key)

    return type(
        f"NST_PT_toolbox_{order}",
        (_HostPanel, bpy.types.Panel),
        {
            "bl_label": group,
            "bl_category": tab,
            "bl_order": order,
            "host_role": 'TOOLBOX',
            "draw": draw,
        },
    )


class NST_PT_toolbox_falloff(_HostPanel, bpy.types.Panel):
    bl_label = "Falloff"
    bl_category = "Deform"
    bl_order = 500
    host_role = 'TOOLBOX'

    def draw(self, context):
        settings = context.scene.nostalgia_falloff
        grid = self.layout.grid_flow(columns=2, even_columns=True, align=True)
        for key, label, _desc, icon, _index in FALLOFF_TYPES:
            grid.operator("nostalgia.set_falloff", text=label, icon=icon,
                          depress=(settings.type == key)).type = key
        if settings.type in falloff.CUSTOM_TYPES:
            self.layout.prop(settings, "shape")


RIGHT_TABS = (
    ('ITEMS', "Items", "Item List", 'OUTLINER', 0),
    ('SHADING', "Shading", "Materials of the active item", 'MATERIAL', 1),
    ('GROUPS', "Groups", "Group locators in the scene", 'FILE_FOLDER', 2),
    ('IMAGES', "Images", "Images in the file", 'IMAGE_DATA', 3),
)

PROPERTY_TABS = (
    ('PROPERTIES', "Properties", "Transform and item properties", 'PROPERTIES', 0),
    ('DISPLAY', "Display", "Viewport display of the active item", 'RESTRICT_VIEW_OFF', 1),
)


class NST_PT_host_items(_HostPanel, bpy.types.Panel):
    bl_label = "Items"
    bl_options = {'HIDE_HEADER'}
    host_role = 'ITEMS'

    def draw(self, context):
        layout = self.layout
        scene = context.scene
        layout.prop(scene, "nostalgia_right_tab", expand=True)
        tab = scene.nostalgia_right_tab

        if tab == 'ITEMS':
            itemlist.draw_item_list(layout, context, list_id="host", rows=20)
        elif tab == 'SHADING':
            obj = context.active_object
            if obj is None:
                layout.label(text="No active item")
                return
            layout.template_list("MATERIAL_UL_matslots", "nostalgia", obj, "material_slots",
                                 obj, "active_material_index", rows=6)
            layout.template_ID(obj, "active_material", new="material.new")
            layout.label(text="Shader Tree: coming later", icon='INFO')
        elif tab == 'GROUPS':
            groups = [ob for ob in scene.objects if itemlist.is_group(ob)]
            if not groups:
                layout.label(text="No groups. Select items and press Ctrl+G")
            col = layout.column(align=True)
            for group in sorted(groups, key=lambda ob: ob.name.lower()):
                selected = group.select_get()
                op = col.operator("nostalgia.item_click", text=f"{group.name}  ({len(group.children)})",
                                  icon='FILE_FOLDER', emboss=selected, depress=selected)
                op.name = group.name
        else:
            layout.template_list("UI_UL_list", "nostalgia_images", bpy.data, "images",
                                 scene, "nostalgia_image_index", rows=8)


class NST_PT_host_properties(_HostPanel, bpy.types.Panel):
    bl_label = "Properties"
    bl_options = {'HIDE_HEADER'}
    host_role = 'PROPERTIES'

    def draw(self, context):
        layout = self.layout
        scene = context.scene
        layout.prop(scene, "nostalgia_property_tab", expand=True)
        obj = context.active_object
        if obj is None:
            layout.label(text="No active item")
            return

        if scene.nostalgia_property_tab == 'PROPERTIES':
            layout.prop(obj, "name", text="", icon=itemlist.object_icon(obj))
            col = layout.column()
            col.prop(obj, "location")
            if obj.rotation_mode == 'QUATERNION':
                col.prop(obj, "rotation_quaternion", text="Rotation")
            elif obj.rotation_mode == 'AXIS_ANGLE':
                col.prop(obj, "rotation_axis_angle", text="Rotation")
            else:
                col.prop(obj, "rotation_euler", text="Rotation")
            col.prop(obj, "rotation_mode", text="Order")
            col.prop(obj, "scale")
            if obj.type == 'MESH':
                col.prop(obj, "dimensions")
            row = layout.row()
            row.label(text=f"Parent: {obj.parent.name if obj.parent else '(none)'}")
        else:
            col = layout.column()
            col.prop(obj, "display_type")
            col.prop(obj, "color")
            col.prop(obj, "show_wire")
            col.prop(obj, "show_in_front")
            col.prop(obj, "show_name")
            col.prop(obj, "show_axis")


def _make_toolbox_panels():
    panels = []
    order = 0
    for tab, groups in TOOLBOX_TABS:
        for group, items in groups:
            panels.append(_toolbox_group_panel(order, tab, group, items))
            order += 1
    return tuple(panels)


TOOLBOX_PANELS = _make_toolbox_panels()

classes = (
    NST_PanelTree,
    NST_OT_toolbox,
    *TOOLBOX_PANELS,
    NST_PT_toolbox_falloff,
    NST_PT_host_items,
    NST_PT_host_properties,
)


# --------------------------------------------------------------------------
# Keep Blender's own Node Editor sidebar tabs out of the Nostalgia columns
# --------------------------------------------------------------------------

_patched = []      # (class, original poll classmethod or None)


def _in_host(context):
    space = getattr(context, "space_data", None)
    return space is not None and space.type == 'NODE_EDITOR' and space.tree_type == TREE_ID


def _blender_sidebar_panels():
    ours = {cls.__name__ for cls in classes}
    found = []
    for name in dir(bpy.types):
        cls = getattr(bpy.types, name, None)
        if not isinstance(cls, type) or not issubclass(cls, bpy.types.Panel):
            continue
        if name in ours or getattr(cls, "bl_space_type", "") != 'NODE_EDITOR':
            continue
        if getattr(cls, "bl_region_type", "") != 'UI' or getattr(cls, "bl_parent_id", ""):
            continue
        found.append(cls)
    return found


def install_panel_filter():
    """Hide Blender's Node Editor sidebar panels (Group, Tool, View, Node...) in
    Nostalgia columns only. Panels with a poll get it wrapped; panels without
    one are re-registered once with a poll (Blender reads 'has poll' at
    registration)."""
    if _patched:
        return
    for cls in _blender_sidebar_panels():
        original = cls.__dict__.get("poll")
        if original is not None:
            function = original.__func__

            def wrapped(panel_cls, context, _function=function):
                if _in_host(context):
                    return False
                return _function(panel_cls, context)

            cls.poll = classmethod(wrapped)
            _patched.append((cls, original, False))
        else:
            def added(panel_cls, context):
                return not _in_host(context)

            try:
                bpy.utils.unregister_class(cls)
                cls.poll = classmethod(added)
                bpy.utils.register_class(cls)
                _patched.append((cls, None, True))
            except (RuntimeError, ValueError) as error:
                print(f"[Nostalgia] could not filter panel {cls.__name__}: {error}")


def uninstall_panel_filter():
    for cls, original, reregistered in reversed(_patched):
        try:
            if reregistered:
                bpy.utils.unregister_class(cls)
                del cls.poll
                bpy.utils.register_class(cls)
            else:
                cls.poll = original
        except (RuntimeError, ValueError, AttributeError) as error:
            print(f"[Nostalgia] could not restore panel {cls.__name__}: {error}")
    _patched.clear()


def register_properties():
    install_panel_filter()
    bpy.types.Scene.nostalgia_right_tab = EnumProperty(name="Tab", items=RIGHT_TABS, default='ITEMS')
    bpy.types.Scene.nostalgia_property_tab = EnumProperty(name="Tab", items=PROPERTY_TABS, default='PROPERTIES')
    bpy.types.Scene.nostalgia_image_index = IntProperty(default=0)


def unregister_properties():
    uninstall_panel_filter()
    del bpy.types.Scene.nostalgia_image_index
    del bpy.types.Scene.nostalgia_property_tab
    del bpy.types.Scene.nostalgia_right_tab
