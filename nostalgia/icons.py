# SPDX-License-Identifier: GPL-3.0-or-later
"""Custom icons (nostalgia/icons/*.png, drawn by scripts/make_icons.py).

Use in layouts as icon_value=icons.get("wp_reset").
"""

import os

import bpy.utils.previews

_DIRECTORY = os.path.join(os.path.dirname(__file__), "icons")
_collection = None


def get(name):
    """Icon id for `name`, or 0 (no icon) if it is missing."""
    if _collection is None:
        return 0
    icon = _collection.get(name)
    if icon is None:
        return 0
    return icon.icon_id


def names():
    if _collection is None:
        return []
    return sorted(_collection.keys())


def register():
    global _collection
    _collection = bpy.utils.previews.new()
    if not os.path.isdir(_DIRECTORY):
        return
    for filename in sorted(os.listdir(_DIRECTORY)):
        if filename.lower().endswith(".png"):
            name = os.path.splitext(filename)[0]
            _collection.load(name, os.path.join(_DIRECTORY, filename), 'IMAGE')


def unregister():
    global _collection
    if _collection is not None:
        bpy.utils.previews.remove(_collection)
        _collection = None
