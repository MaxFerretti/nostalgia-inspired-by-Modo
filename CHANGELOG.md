# Changelog

All notable changes to Nostalgia - Inspired by Modo are documented here.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project follows [Semantic Versioning](https://semver.org/).

## [0.4.2] - 2026-12-30

### Fixed
- **Polygon Bevel: side polygons drew black.** Their normals were never recomputed after
  the handles moved them; they now follow the geometry on every drag.
- **Polygon Bevel kept editing the previous polygons** after selecting others: the handles
  moved to the new selection, but the drag still changed the old bevel. A new selection
  now starts a new bevel.
- **Modo columns left an empty strip beside their panels** after the window was resized,
  or when a file opened in a window of another size. The columns now refit to their panels
  automatically.
- **1 / 2 / 3 / 5 did nothing with Blender's "Emulate Numpad" on**: Blender turns the
  number row into numpad keys first, so the selection-mode keys are now bound to those too
  (only when Emulate Numpad is on, so a real numpad keeps its views).

### Added
- **Polygon Bevel: Shift + drag bevels again** on top of the result (on a handle or
  anywhere in the viewport), so the same polygons can be extruded several times, like
  Modo. Without Shift a drag keeps adjusting the current bevel.

### Changed
- **Polygon Bevel Inset can go negative**: dragging the Inset handle past zero grows the
  polygons outward instead of stopping.
- **The Inset handle points from the polygon center to an edge**: drag it inward to inset,
  outward to grow, like a scale.

## [0.4.1] - 2026-12-30

### Fixed
- **Blender crashed when switching to Nostalgia** (seen on Blender 5.2: access violation
  while drawing panels). Nostalgia was hiding Blender's own Node Editor sidebar tabs in the
  Modo columns by re-registering and patching Blender's panel classes; it no longer touches
  Blender's classes at all.

### Known limitations
- Blender's own Node Editor sidebar tabs (Group, Tool, View…) are visible again in the Modo
  columns, next to Nostalgia's tabs.

## [0.4.0] - 2026-12-22

### Added
- **Polygon Bevel tool**, Modo-style (B in polygon mode, or *Polygon Bevel* in the toolbox):
  one live tool with two handles, a blue arrow along the normal for **Shift** (extrude) and an
  orange handle across the polygons for **Inset**. Dragging anywhere in the viewport hauls
  both (left/right insets, up/down shifts).
- The bevel stays live like in Modo: the next drag on the same polygons keeps adjusting the
  same bevel instead of adding geometry, and Inset / Shift can be typed in the tool header.
  Every drag is an undo step with an F9 redo panel.
- *Group Polygons* option: bevel connected polygons as one region, or each on its own.
- Inset and Shift shown in the viewport while dragging (advanced handles).
- **Views pie** (Ctrl+Space): Top, Bottom, Front, Back, Left, Right, Camera,
  Perspective / Ortho, and *Workplane* to look straight down at the workplane.

### Fixed
- **Switching Nostalgia off now gives Blender back exactly as it was.** When switched on,
  Nostalgia saves a snapshot (also kept in the file if you save with Nostalgia on) of the
  active workspace, 3D cursor, pivot point, transform orientation, proportional editing
  settings, viewport floor/axis overlays and active tools. Switching off restores all of it,
  deletes only what Nostalgia created (Modo workspaces, the "Workplane" orientation, the
  column editors' data) and logs any difference left.
- Modo layout columns fill their area: no more empty node-editor strip beside the toolbox,
  the item list and the properties.
- Blender's own Node Editor sidebar tabs (Group, Tool, View…) no longer appear in the Modo
  columns; other Node Editors are unchanged.
- Viewport floor and axes are put back as you had them when Nostalgia is switched off,
  instead of always being shown again.
- Switching Nostalgia off while the Modo layout is still being built cancels the build and
  goes back to Blender, instead of being ignored.
- Removing the Modo workspaces is retried if Blender has not released them yet, and any
  workspace left behind is reported in the log.

### Changed
- **B** in polygon mode activates the Polygon Bevel tool (before: Blender's interactive
  inset). In edge and vertex mode B still runs Blender's bevel.
- *Polygon Bevel* in the toolbox's Polygon tab uses the new tool.
- In Nostalgia Mode **Ctrl+Space** opens the Views pie instead of maximising the area.
- The layout log is written to a file in the extension's user folder instead of a text
  datablock in the .blend; *Copy Layout Log* in the preferences puts it on the clipboard.

### Known limitations
- Polygon Bevel works on polygons; edge and vertex bevels still use Blender's tool.
- Changing *Group Polygons* applies to the next bevel, not to the one being adjusted.
- When switching Nostalgia off, the active tool is restored for the current mode only
  (Object or Edit Mesh).
- If you widen a Modo column by hand, widen its sidebar too, or an empty strip reappears:
  Blender does not let add-ons set a sidebar's width.

## [0.3.1] - 2026-12-21

### Added
- **Tool handles on W / E / R / T**: Nostalgia Move, Rotate, Scale and Transform tools
  (Object and Edit Mesh mode) with their own handles at the pivot, oriented like the active
  transform orientation, so they follow the Action Center.
- Per-axis arrows, rotation rings and scale boxes, plus free view-aligned handles. Dragging a
  handle is constrained to its axis and confirmed on release; clicking elsewhere selects,
  dragging elsewhere box-selects.
- **Advanced handles**: while dragging, the viewport shows the distance and per-axis offset
  with a ruler (move), the angle with an arc (rotate) and the percentage (scale), in the
  scene's units.
- Scale constrained to one axis stretches along that axis (vertices and objects).
- Preferences: *Nostalgia Handles* (off = Blender's own tools on W / E / R / T) and
  *Advanced Handles*.

### Changed
- The Transform tool moved from **Y** to **T**; Y is no longer bound. In Nostalgia Mode, T no
  longer toggles Blender's toolbar.
- W / E / R / T activate Nostalgia's tools instead of Blender's. The Linear, Radial and
  Selection falloffs now apply to handle drags too. With the Element falloff, Blender's tools
  are still used so that Proportional Editing keeps working.
- Axis constraints of the Nostalgia transform follow the active transform orientation instead
  of always the workplane axes, and moving along an axis follows the mouse precisely even
  when the axis points towards the camera.

### Known limitations
- Nostalgia handles use their own transform: Blender's snapping and numeric input are not
  available while dragging them yet (Ctrl snaps to the workplane grid, 5° steps, 10% steps).

## [0.3.0] - 2026-12-21

First public release. Requires Blender 5.0 or later (developed and tested on 5.3).

### Added

#### Nostalgia Mode
- A single switch (3D View header, *Nostalgia* sidebar tab, or Preferences) that turns the
  whole Modo experience on and off. When it is off, Blender behaves exactly as you set it up.
- On: saves your current theme, then applies the Modo theme, hotkeys, menus, panels, the
  workplane grid and the Modo layout.
- Off: restores your own theme, removes hotkeys, menus and panels, and returns to the
  workspace you were using.
- The state survives restarts: if Blender is closed with Nostalgia on, theme and layout come
  back at the next launch, and switching off still restores your original theme.
- Preferences to choose whether the switch also drives the theme (*Modo Theme*) and the layout
  (*Modo Layout*), and whether the Modo workspaces are removed when switching off.

#### Look & Feel
- Modo-like dark color theme: neutral grey editors and panels, nearly square widgets, orange
  accent for active tools and selection, gradient viewport background, orange component
  selection. About 265 theme values; your own values are backed up and restored exactly.
- Custom workplane icons (original artwork), generated by `scripts/make_icons.py`.

#### Modo Layout
- Workspaces built by script: **Model** (toolbox | 3D viewport | item list over properties)
  and **UV** (UV editor | 3D viewport), placed first among the workspace tabs.
- Side columns hosted in a "Nostalgia" editor (a custom node tree type), also available from
  the editor type menu.
- Right column: *Items / Shading / Groups / Images* tabs on top, *Properties / Display* below.
- Every build step is logged to the console and to the *Nostalgia Layout Log* text.

#### Toolbox
- Modo-style left toolbox with vertical tabs (Basic, Mesh Edit, Vertex, Edge, Polygon,
  Deform), collapsible groups and full-width buttons: 69 commands.
- Tools (Bevel, Polygon Bevel, Extrude, Loop Slice, Edge Slice, Knife, Pen, Spin, Smooth
  Shift, Push, Jitter…) activate Blender's tool in the viewport; commands (Bridge, Thicken,
  Subdivide, Merge, Make Polygon, Triple, Quadruple…) run in the viewport so F9 works there.

#### Workplane
- *Auto* workplane that follows the view and snaps to the most frontal world plane.
- Align to selection (polygons, edges, best-fit plane through vertices, or the active item),
  to the view, or to the 3D cursor; lock, reset, rotate by 90°, offset along the normal.
- The workplane drives the 3D cursor and a "Workplane" transform orientation, so Blender's
  Add menu and interactive Add tools work on it.
- Workplane grid drawn in the viewport, optionally replacing Blender's floor.
- Primitives added on the workplane, optionally resting on it.
- **Workplane** menu in the 3D View header, plus a pie menu (Ctrl+Shift+W).

#### Falloff
- Linear, Radial and Selection falloffs with Linear, Ease-In, Ease-Out and Smooth shapes and
  Invert; Element falloff mapped to Blender's Proportional Editing.
- Falloff-aware Move, Rotate (twist) and Scale on W / E / R / Y, in edit mode (multi-object)
  and object mode, with axis constraints, snapping and redo panel.
- Place a falloff by dragging on the workplane, or fit it to the selection.
- Viewport preview of the falloff shape and of per-vertex weights.
- Falloff pie menu (Ctrl+Shift+F).

#### Item List
- Modo-style item list: one clean hierarchy based on parenting, expand/collapse, an icon per
  item type, groups shown as folders, instances marked.
- Search by name and filters by type, keeping the ancestors of matches visible.
- Visibility, render and lock columns, drag-toggleable across rows.
- Modo selection: click, Ctrl+click to toggle, Shift+click for a range; kept in sync with the
  viewport.
- Group (Ctrl+G) and Ungroup (Ctrl+Shift+G) with group locators, Parent / Unparent keeping
  world transforms, sibling reordering, expand / collapse all.

#### Modeling and Selection
- Selection modes on 1 / 2 / 3 / 5 (vertices, edges, polygons, items) and Space to cycle.
- Tab toggles subdivision preview ("SubD (Nostalgia)" modifier).
- Contextual Bevel on B, Extrude, Loop Slice, Delete and Remove, loop / ring / grow / shrink /
  connected / invert selection.
- Action Centers (Automatic, Selection, Selection Center Auto Axis, Element, Local, Origin,
  Workplane) as pivot + orientation presets, with a pie menu (Ctrl+Alt+A).
- Alt + left mouse navigation, A / Shift+A to fit.

#### Project
- Headless test suite (core, falloff, item list, layout, look & feel) running Blender as a
  Python module.
- GitHub Actions: tests on every push; tagging `v*` builds the extension zip and publishes a
  GitHub Release.
- `scripts/build.py` packages the extension without needing Blender.

### Known limitations
- Python cannot add drag & drop to list rows: in the Item List, reparenting and reordering use
  buttons and hotkeys.
- Python cannot create new editors: the Modo columns are Node Editors showing a custom tree
  type, so Blender's own sidebar tabs (Node, Tool, View) may appear next to Nostalgia's.
- The Modo layout is built by script and still being tuned; area proportions may need manual
  adjustment.
- Hotkeys are a starting proposal and should be checked against your Modo configuration.
- The Shader Tree is not included yet.

[0.4.2]: https://github.com/MaxFerretti/nostalgia-inspired-by-Modo/compare/v0.4.1...v0.4.2
[0.4.1]: https://github.com/MaxFerretti/nostalgia-inspired-by-Modo/compare/v0.4.0...v0.4.1
[0.4.0]: https://github.com/MaxFerretti/nostalgia-inspired-by-Modo/compare/v0.3.1...v0.4.0
[0.3.1]: https://github.com/MaxFerretti/nostalgia-inspired-by-Modo/compare/v0.3.0...v0.3.1
[0.3.0]: https://github.com/MaxFerretti/nostalgia-inspired-by-Modo/releases/tag/v0.3.0
