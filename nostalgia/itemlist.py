# SPDX-License-Identifier: GPL-3.0-or-later
"""Modo-style Item List in the 3D View sidebar.

Shows every object of the scene as one clean hierarchy (parenting, not
collections), with:
  * indentation, expand/collapse, an icon per item type, groups as folders;
  * search and type filters (matches stay visible with their ancestors);
  * visibility / render / lock columns, drag-toggleable like Blender's own;
  * Modo selection: click = select, Ctrl+click = toggle, Shift+click = range;
  * Group / Ungroup (group locators), Parent / Unparent, sibling order.

Python cannot add drag & drop to list rows, so reparenting and reordering are
operators (buttons and hotkeys) instead of drags.
"""

import bpy
from bpy.app.handlers import persistent
from bpy.props import BoolProperty, EnumProperty, IntProperty, StringProperty
from mathutils import Matrix, Vector

INDENT = 1.4

TYPE_FILTERS = (
    ('MESH', "Meshes", "Show meshes", 'OUTLINER_OB_MESH', 1),
    ('LIGHT', "Lights", "Show lights", 'OUTLINER_OB_LIGHT', 2),
    ('CAMERA', "Cameras", "Show cameras", 'OUTLINER_OB_CAMERA', 4),
    ('LOCATOR', "Locators & Groups", "Show empties and groups", 'OUTLINER_OB_EMPTY', 8),
    ('CURVE', "Curves & Text", "Show curves, surfaces and text", 'OUTLINER_OB_CURVE', 16),
    ('OTHER', "Other", "Show every other item type", 'OBJECT_DATA', 32),
)
ALL_TYPES = {item[0] for item in TYPE_FILTERS}

_TYPE_ICONS = {
    'MESH': 'OUTLINER_OB_MESH',
    'LIGHT': 'OUTLINER_OB_LIGHT',
    'CAMERA': 'OUTLINER_OB_CAMERA',
    'EMPTY': 'OUTLINER_OB_EMPTY',
    'CURVE': 'OUTLINER_OB_CURVE',
    'SURFACE': 'OUTLINER_OB_SURFACE',
    'FONT': 'OUTLINER_OB_FONT',
    'META': 'OUTLINER_OB_META',
    'ARMATURE': 'OUTLINER_OB_ARMATURE',
    'LATTICE': 'OUTLINER_OB_LATTICE',
    'GREASEPENCIL': 'OUTLINER_OB_GREASEPENCIL',
    'LIGHT_PROBE': 'OUTLINER_OB_LIGHTPROBE',
    'SPEAKER': 'OUTLINER_OB_SPEAKER',
    'VOLUME': 'OUTLINER_OB_VOLUME',
    'POINTCLOUD': 'OUTLINER_OB_POINTCLOUD',
    'CURVES': 'OUTLINER_OB_CURVES',
}
_GROUP_ICON = 'FILE_FOLDER'
_FALLBACK_ICON = 'OBJECT_DATA'
_valid_icons = None

# Filled by filter_items, read by draw_item and by range selection.
_row_info = {}
_visible_order = []
_syncing_index = False
_msgbus_owner = object()


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------

def _icon_is_valid(name):
    global _valid_icons
    if _valid_icons is None:
        enum_items = bpy.types.UILayout.bl_rna.functions["prop"].parameters["icon"].enum_items
        _valid_icons = set(enum_items.keys())
    return name in _valid_icons


def is_group(ob):
    return ob.type == 'EMPTY' and ob.nostalgia_group


def type_category(ob):
    if ob.type in {'MESH', 'LIGHT', 'CAMERA'}:
        return ob.type
    if ob.type == 'EMPTY':
        return 'LOCATOR'
    if ob.type in {'CURVE', 'SURFACE', 'FONT', 'CURVES'}:
        return 'CURVE'
    return 'OTHER'


def object_icon(ob):
    if is_group(ob):
        return _GROUP_ICON
    icon = _TYPE_ICONS.get(ob.type, _FALLBACK_ICON)
    if not _icon_is_valid(icon):
        return _FALLBACK_ICON
    return icon


def is_instance(ob):
    data = ob.data
    return data is not None and data.users > 1


def sibling_key(ob):
    return (ob.nostalgia_order, ob.name.lower())


class RowsResult:
    __slots__ = ("order", "visible", "info")

    def __init__(self):
        self.order = []
        self.visible = {}
        self.info = {}


def compute_rows(objects, search="", type_filter=None):
    """Depth-first order of `objects` as a hierarchy.

    Returns RowsResult with:
      order   - indices into `objects`, depth-first, siblings by (order, name)
      visible - index -> bool (collapsed branches and filtered-out items hidden)
      info    - pointer -> (depth, has_children, matched)
    """
    if type_filter is None:
        type_filter = ALL_TYPES
    objs = list(objects)
    index_of = {}
    for i, ob in enumerate(objs):
        index_of[ob.as_pointer()] = i

    children = {}
    for ob in objs:
        parent = ob.parent
        key = None
        if parent is not None and parent.as_pointer() in index_of:
            key = parent.as_pointer()
        children.setdefault(key, []).append(ob)
    for kids in children.values():
        kids.sort(key=sibling_key)

    needle = search.strip().lower()
    filtering = bool(needle) or set(type_filter) != ALL_TYPES

    def is_match(ob):
        if needle and needle not in ob.name.lower():
            return False
        return type_category(ob) in type_filter

    subtree_match = {}

    def compute_match(ob):
        ptr = ob.as_pointer()
        found = is_match(ob)
        for kid in children.get(ptr, ()):
            if compute_match(kid):
                found = True
        subtree_match[ptr] = found
        return found

    for root in children.get(None, ()):
        compute_match(root)

    result = RowsResult()

    def visit(ob, depth, shown):
        ptr = ob.as_pointer()
        index = index_of[ptr]
        kids = children.get(ptr, ())
        matched = is_match(ob)
        if filtering:
            visible = shown and subtree_match[ptr]
        else:
            visible = shown
        result.order.append(index)
        result.visible[index] = visible
        result.info[ptr] = (depth, bool(kids), matched or not filtering)
        if filtering:
            kids_shown = visible
        else:
            kids_shown = visible and ob.nostalgia_expanded
        for kid in kids:
            visit(kid, depth + 1, kids_shown)

    for root in children.get(None, ()):
        visit(root, 0, True)
    return result


def reparent_keep_world(ob, new_parent):
    world = ob.matrix_world.copy()
    ob.parent = new_parent
    ob.matrix_parent_inverse = Matrix.Identity(4)
    ob.matrix_world = world


def selected_roots(context):
    """Selected objects whose ancestors are not selected."""
    selected = set(context.selected_objects)
    roots = []
    for ob in context.selected_objects:
        parent = ob.parent
        nested = False
        while parent is not None:
            if parent in selected:
                nested = True
                break
            parent = parent.parent
        if not nested:
            roots.append(ob)
    return roots


def sync_index_to_active(context):
    global _syncing_index
    scene = context.scene
    view_layer = context.view_layer
    if scene is None or view_layer is None:
        return
    active = view_layer.objects.active
    if active is None:
        return
    index = scene.objects.find(active.name)
    if index < 0 or scene.nostalgia_item_index == index:
        return
    _syncing_index = True
    try:
        scene.nostalgia_item_index = index
    finally:
        _syncing_index = False


def select_item(context, ob, mode='SET'):
    """Modo item selection. mode: SET, TOGGLE or RANGE."""
    if context.mode != 'OBJECT' and context.active_object is not None:
        bpy.ops.object.mode_set(mode='OBJECT')
    view_layer = context.view_layer
    active = view_layer.objects.active

    if mode == 'TOGGLE':
        state = not ob.select_get()
        ob.select_set(state)
        if state:
            view_layer.objects.active = ob
    elif mode == 'RANGE' and active is not None and active.name in _visible_order \
            and ob.name in _visible_order:
        start = _visible_order.index(active.name)
        end = _visible_order.index(ob.name)
        if start > end:
            start, end = end, start
        for name in _visible_order[start:end + 1]:
            target = context.scene.objects.get(name)
            if target is not None and target.visible_get():
                target.select_set(True)
        view_layer.objects.active = ob
    else:
        for other in list(context.selected_objects):
            other.select_set(False)
        ob.select_set(True)
        view_layer.objects.active = ob
    sync_index_to_active(context)


# --------------------------------------------------------------------------
# Properties
# --------------------------------------------------------------------------

def _get_visible(self):
    try:
        return not self.hide_get()
    except RuntimeError:
        return True


def _set_visible(self, value):
    try:
        self.hide_set(not value)
    except RuntimeError:
        pass


def _on_index_changed(self, context):
    if _syncing_index:
        return
    objects = self.objects
    if 0 <= self.nostalgia_item_index < len(objects):
        select_item(context, objects[self.nostalgia_item_index], 'SET')


class NST_ItemListSettings(bpy.types.PropertyGroup):
    search: StringProperty(name="Search", description="Filter items by name", options={'TEXTEDIT_UPDATE'})
    type_filter: EnumProperty(
        name="Item Types",
        items=TYPE_FILTERS,
        options={'ENUM_FLAG'},
        default=ALL_TYPES,
    )


def register_properties():
    bpy.types.Object.nostalgia_expanded = BoolProperty(
        name="Expanded", description="Show children in the Item List", default=True)
    bpy.types.Object.nostalgia_order = IntProperty(
        name="Item Order", description="Position among siblings in the Item List", default=0)
    bpy.types.Object.nostalgia_group = BoolProperty(
        name="Group", description="This empty is a Nostalgia group locator", default=False)
    bpy.types.Object.nostalgia_visible = BoolProperty(
        name="Visible", description="Show in viewport (drag to toggle several)",
        get=_get_visible, set=_set_visible)
    bpy.types.Scene.nostalgia_item_list = bpy.props.PointerProperty(type=NST_ItemListSettings)
    bpy.types.Scene.nostalgia_item_index = IntProperty(default=-1, update=_on_index_changed)


def unregister_properties():
    del bpy.types.Scene.nostalgia_item_index
    del bpy.types.Scene.nostalgia_item_list
    del bpy.types.Object.nostalgia_visible
    del bpy.types.Object.nostalgia_group
    del bpy.types.Object.nostalgia_order
    del bpy.types.Object.nostalgia_expanded


# --------------------------------------------------------------------------
# List
# --------------------------------------------------------------------------

class NST_UL_items(bpy.types.UIList):
    bl_idname = "NST_UL_items"

    def filter_items(self, context, data, propname):
        items = getattr(data, propname)
        settings = context.scene.nostalgia_item_list
        result = compute_rows(items, settings.search, settings.type_filter)

        _row_info.clear()
        _row_info.update(result.info)
        _visible_order.clear()

        count = len(items)
        flags = [0] * count
        new_order = [0] * count
        for position, index in enumerate(result.order):
            new_order[index] = position
            if result.visible[index]:
                flags[index] = self.bitflag_filter_item
                _visible_order.append(items[index].name)
        return flags, new_order

    def draw_filter(self, context, layout):
        # Search and type filters live in the panel, Modo-style.
        pass

    def draw_item(self, context, layout, data, item, icon, active_data, active_propname, index):
        ob = item
        depth, has_children, matched = _row_info.get(ob.as_pointer(), (0, False, True))
        selected = ob.select_get()

        row = layout.row(align=True)
        left = row.row(align=True)
        left.alignment = 'LEFT'
        if depth:
            left.separator(factor=depth * INDENT)
        if has_children:
            arrow = 'DISCLOSURE_TRI_DOWN' if ob.nostalgia_expanded else 'DISCLOSURE_TRI_RIGHT'
            left.prop(ob, "nostalgia_expanded", text="", emboss=False, icon=arrow)
        else:
            left.label(text="", icon='BLANK1')
        left.label(text="", icon=object_icon(ob))

        name = left.row(align=True)
        name.active = matched
        op = name.operator("nostalgia.item_click", text=ob.name, emboss=selected, depress=selected)
        op.name = ob.name
        if is_instance(ob):
            left.label(text="", icon='LINKED')

        right = row.row(align=True)
        right.alignment = 'RIGHT'
        visible = ob.nostalgia_visible
        right.prop(ob, "nostalgia_visible", text="", emboss=False, icon='HIDE_OFF' if visible else 'HIDE_ON')
        right.prop(ob, "hide_render", text="", emboss=False)
        right.prop(ob, "hide_select", text="", emboss=False)


# --------------------------------------------------------------------------
# Operators
# --------------------------------------------------------------------------

class NST_OT_item_click(bpy.types.Operator):
    """Click: select. Ctrl+click: toggle. Shift+click: select range"""
    bl_idname = "nostalgia.item_click"
    bl_label = "Select Item"
    bl_options = {'UNDO'}

    name: StringProperty(options={'HIDDEN', 'SKIP_SAVE'})
    mode: EnumProperty(
        items=(('SET', "Set", ""), ('TOGGLE', "Toggle", ""), ('RANGE', "Range", "")),
        default='SET',
        options={'SKIP_SAVE'},
    )

    def invoke(self, context, event):
        if event.ctrl:
            self.mode = 'TOGGLE'
        elif event.shift:
            self.mode = 'RANGE'
        return self.execute(context)

    def execute(self, context):
        ob = context.scene.objects.get(self.name)
        if ob is None:
            return {'CANCELLED'}
        select_item(context, ob, self.mode)
        return {'FINISHED'}


class NST_OT_item_group(bpy.types.Operator):
    """Put the selected items under a new group locator"""
    bl_idname = "nostalgia.item_group"
    bl_label = "Group Items"
    bl_options = {'REGISTER', 'UNDO'}

    group_name: StringProperty(name="Name", default="Group")
    center: EnumProperty(
        name="Center",
        items=(('SELECTION', "Selection Center", "Place the group at the center of the items"),
               ('ORIGIN', "World Origin", "Place the group at the world origin")),
        default='SELECTION',
    )

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT' and bool(context.selected_objects)

    def execute(self, context):
        roots = selected_roots(context)
        roots.sort(key=sibling_key)
        parents = {ob.parent for ob in roots}
        common_parent = parents.pop() if len(parents) == 1 else None

        location = Vector((0.0, 0.0, 0.0))
        if self.center == 'SELECTION':
            for ob in roots:
                location += ob.matrix_world.translation
            location /= len(roots)

        group = bpy.data.objects.new(self.group_name, None)
        group.empty_display_type = 'PLAIN_AXES'
        group.empty_display_size = 0.25
        group.nostalgia_group = True
        group.nostalgia_order = min(ob.nostalgia_order for ob in roots)
        collections = roots[0].users_collection
        target_collection = collections[0] if collections else context.collection
        target_collection.objects.link(group)

        group.parent = common_parent
        group.matrix_world = Matrix.Translation(location)
        context.view_layer.update()

        for position, ob in enumerate(roots):
            reparent_keep_world(ob, group)
            ob.nostalgia_order = position

        for ob in list(context.selected_objects):
            ob.select_set(False)
        group.select_set(True)
        context.view_layer.objects.active = group
        sync_index_to_active(context)
        return {'FINISHED'}


class NST_OT_item_ungroup(bpy.types.Operator):
    """Remove the selected group locators, keeping their children in place"""
    bl_idname = "nostalgia.item_ungroup"
    bl_label = "Ungroup"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT' and any(is_group(ob) for ob in context.selected_objects)

    def execute(self, context):
        groups = [ob for ob in context.selected_objects if is_group(ob)]
        released = []
        for group in groups:
            parent = group.parent
            base_order = group.nostalgia_order
            for offset, child in enumerate(sorted(group.children, key=sibling_key)):
                reparent_keep_world(child, parent)
                child.nostalgia_order = base_order + offset
                released.append(child)
            bpy.data.objects.remove(group, do_unlink=True)
        for child in released:
            child.select_set(True)
        if released:
            context.view_layer.objects.active = released[0]
            sync_index_to_active(context)
        return {'FINISHED'}


class NST_OT_item_parent(bpy.types.Operator):
    """Parent the selected items to the active one, keeping their position"""
    bl_idname = "nostalgia.item_parent"
    bl_label = "Parent to Active"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        active = context.active_object
        return (context.mode == 'OBJECT' and active is not None
                and any(ob is not active for ob in context.selected_objects))

    def execute(self, context):
        active = context.active_object
        skipped = 0
        for ob in selected_roots(context):
            if ob is active:
                continue
            ancestor = active
            loops = False
            while ancestor is not None:
                if ancestor is ob:
                    loops = True
                    break
                ancestor = ancestor.parent
            if loops:
                skipped += 1
                continue
            reparent_keep_world(ob, active)
        active.nostalgia_expanded = True
        if skipped:
            self.report({'WARNING'}, f"{skipped} item(s) skipped: would create a loop")
        return {'FINISHED'}


class NST_OT_item_unparent(bpy.types.Operator):
    """Move the selected items to the top level, keeping their position"""
    bl_idname = "nostalgia.item_unparent"
    bl_label = "Unparent"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT' and any(ob.parent for ob in context.selected_objects)

    def execute(self, context):
        for ob in context.selected_objects:
            if ob.parent is not None:
                reparent_keep_world(ob, None)
        return {'FINISHED'}


class NST_OT_item_move(bpy.types.Operator):
    """Move the active item up or down among its siblings"""
    bl_idname = "nostalgia.item_move"
    bl_label = "Move Item"
    bl_options = {'REGISTER', 'UNDO'}

    direction: EnumProperty(items=(('UP', "Up", ""), ('DOWN', "Down", "")), default='UP')

    @classmethod
    def poll(cls, context):
        return context.active_object is not None

    def execute(self, context):
        active = context.active_object
        siblings = [ob for ob in context.scene.objects if ob.parent == active.parent]
        siblings.sort(key=sibling_key)
        for position, ob in enumerate(siblings):
            ob.nostalgia_order = position
        index = siblings.index(active)
        other = index - 1 if self.direction == 'UP' else index + 1
        if other < 0 or other >= len(siblings):
            return {'CANCELLED'}
        neighbour = siblings[other]
        active.nostalgia_order, neighbour.nostalgia_order = neighbour.nostalgia_order, active.nostalgia_order
        return {'FINISHED'}


class NST_OT_item_expand_all(bpy.types.Operator):
    """Expand or collapse every branch of the Item List"""
    bl_idname = "nostalgia.item_expand_all"
    bl_label = "Expand / Collapse All"
    bl_options = {'REGISTER', 'UNDO'}

    expand: BoolProperty(default=True)

    def execute(self, context):
        for ob in context.scene.objects:
            ob.nostalgia_expanded = self.expand
        return {'FINISHED'}


# --------------------------------------------------------------------------
# Panel
# --------------------------------------------------------------------------

class NST_PT_item_list(bpy.types.Panel):
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Nostalgia"
    bl_label = "Item List"
    bl_order = 1

    @classmethod
    def poll(cls, context):
        from .prefs import is_modo_mode

        return is_modo_mode(context)

    def draw(self, context):
        draw_item_list(self.layout, context)


def draw_item_list(layout, context, list_id="", rows=12):
    """Search, type filters, the list and its buttons. Shared by every host."""
    scene = context.scene
    settings = scene.nostalgia_item_list

    layout.prop(settings, "search", text="", icon='VIEWZOOM')
    row = layout.row(align=True)
    row.prop(settings, "type_filter", expand=True, icon_only=True)

    row = layout.row()
    row.template_list("NST_UL_items", list_id, scene, "objects", scene, "nostalgia_item_index", rows=rows)

    col = row.column(align=True)
    col.operator("nostalgia.item_group", text="", icon='NEWFOLDER')
    col.operator("nostalgia.item_ungroup", text="", icon='FILE_FOLDER')
    col.separator()
    col.operator("nostalgia.item_parent", text="", icon='LINKED')
    col.operator("nostalgia.item_unparent", text="", icon='UNLINKED')
    col.separator()
    col.operator("nostalgia.item_move", text="", icon='TRIA_UP').direction = 'UP'
    col.operator("nostalgia.item_move", text="", icon='TRIA_DOWN').direction = 'DOWN'
    col.separator()
    col.operator("nostalgia.item_expand_all", text="", icon='DISCLOSURE_TRI_DOWN').expand = True
    col.operator("nostalgia.item_expand_all", text="", icon='DISCLOSURE_TRI_RIGHT').expand = False

    selected = len(context.selected_objects)
    layout.label(text=f"{len(scene.objects)} items · {selected} selected")


# --------------------------------------------------------------------------
# Active-object sync
# --------------------------------------------------------------------------

def _on_active_changed():
    sync_index_to_active(bpy.context)


def _subscribe():
    bpy.msgbus.clear_by_owner(_msgbus_owner)
    bpy.msgbus.subscribe_rna(
        key=(bpy.types.LayerObjects, "active"),
        owner=_msgbus_owner,
        args=(),
        notify=_on_active_changed,
    )


@persistent
def _on_load_post(_dummy):
    _subscribe()


classes = (
    NST_ItemListSettings,
    NST_UL_items,
    NST_OT_item_click,
    NST_OT_item_group,
    NST_OT_item_ungroup,
    NST_OT_item_parent,
    NST_OT_item_unparent,
    NST_OT_item_move,
    NST_OT_item_expand_all,
    NST_PT_item_list,
)


def register():
    register_properties()
    _subscribe()
    if _on_load_post not in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.append(_on_load_post)


def unregister():
    if _on_load_post in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_on_load_post)
    bpy.msgbus.clear_by_owner(_msgbus_owner)
    unregister_properties()
