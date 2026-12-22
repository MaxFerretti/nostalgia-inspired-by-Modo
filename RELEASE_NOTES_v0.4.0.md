# Nostalgia v0.4.0

The Modo Polygon Bevel arrives, with its two handles, together with a views pie and an
exact return to Blender when Nostalgia is switched off.

Requires Blender 5.0 or later. Install the zip below from
**Edit → Preferences → Get Extensions → ▾ → Install from Disk…**

## New features

### Polygon Bevel, Modo-style
- **One live tool, two handles.** Press **B** in polygon mode (or *Polygon Bevel* in the
  toolbox): a blue arrow along the normal sets **Shift** (extrude), an orange handle across
  the polygons sets **Inset**.
- **Haul.** Drag anywhere in the viewport: left/right insets, up/down shifts.
- **Stays live, like in Modo.** The next drag on the same polygons keeps adjusting the same
  bevel instead of adding new geometry. Inset and Shift can also be typed in the tool header.
- **Undo and redo.** Every drag is one undo step, with an F9 panel to fine-tune the values.
- **Group Polygons.** Bevel connected polygons as one region, or each polygon on its own.
- **Measurements.** Inset and Shift are shown in the viewport while dragging, in the scene's
  units.

### Views pie
- **Ctrl+Space**: Top, Bottom, Front, Back, Left, Right, Camera, Perspective / Ortho, and
  **Workplane** to look straight down at the workplane.

## Bug fixes
- **Switching Nostalgia off now gives Blender back exactly as it was.** Nostalgia saves a
  snapshot when switched on (kept in the file if you save with Nostalgia on) and restores the
  active workspace, 3D cursor, pivot point, transform orientation, proportional editing,
  viewport overlays and active tool. It removes only what it created, and logs any
  difference left.
- **Modo columns fill their area:** no empty strip beside the toolbox, the item list and the
  properties.
- **Blender's Node Editor tabs** (Group, Tool, View…) no longer appear in the Modo columns.
- **Viewport floor and axes** come back as you had them, instead of always being shown.
- **Switching off during the layout build** now cancels it and goes back to Blender.
- **Modo workspaces** are removed reliably, and anything left behind is reported in the log.

## Changes
- **B** in polygon mode opens the Polygon Bevel tool; edge and vertex mode keep Blender's
  bevel.
- In Nostalgia Mode **Ctrl+Space** opens the Views pie instead of maximising the area.
- The layout log is now a file, not a text in your .blend: *Copy Layout Log* in the
  preferences copies it to the clipboard.

## Known limitations
- Polygon Bevel is for polygons; edge and vertex bevels use Blender's tool for now.
- Changing *Group Polygons* applies to the next bevel.
- Switching off restores the active tool for the current mode only.
- Widening a Modo column by hand also needs its sidebar widened, or an empty strip reappears.

Full history: [CHANGELOG.md](CHANGELOG.md)
