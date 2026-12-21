# SPDX-License-Identifier: GPL-3.0-or-later
"""Draw Nostalgia's custom icons into nostalgia/icons/*.png.

Usage: pip install cairocffi && python scripts/make_icons.py

Original artwork (not Modo's icons): a perspective grid plane plus a symbol.
Edit the drawing functions and re-run to change them.
"""

import math
import pathlib

import cairocffi as cairo

SIZE = 64
OUT = pathlib.Path(__file__).resolve().parent.parent / "nostalgia" / "icons"

LIGHT = (0.86, 0.86, 0.86)
DIM = (0.62, 0.62, 0.62)
ACCENT = (1.0, 0.62, 0.18)
RED = (0.93, 0.33, 0.30)
GREEN = (0.45, 0.82, 0.35)
BLUE = (0.35, 0.58, 1.0)

# Plane corners in icon space: near-left, near-right, far-right, far-left.
PLANE = ((6, 46), (34, 58), (58, 42), (30, 30))


def _lerp(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def plane(ctx, corners=PLANE, lines=2, fill=0.28):
    p0, p1, p2, p3 = corners
    ctx.move_to(*p0)
    for p in (p1, p2, p3):
        ctx.line_to(*p)
    ctx.close_path()
    ctx.set_source_rgba(*LIGHT, fill)
    ctx.fill_preserve()
    ctx.set_source_rgba(*LIGHT, 1.0)
    ctx.set_line_width(3.4)
    ctx.stroke()

    ctx.set_line_width(2.2)
    ctx.set_source_rgba(*DIM, 0.9)
    for i in range(1, lines + 1):
        t = i / (lines + 1)
        a = _lerp(p0, p1, t)
        b = _lerp(p3, p2, t)
        ctx.move_to(*a)
        ctx.line_to(*b)
        a = _lerp(p0, p3, t)
        b = _lerp(p1, p2, t)
        ctx.move_to(*a)
        ctx.line_to(*b)
    ctx.stroke()


def plane_center(corners=PLANE):
    xs = [p[0] for p in corners]
    ys = [p[1] for p in corners]
    return (sum(xs) / 4.0, sum(ys) / 4.0)


def arrow(ctx, start, end, color, width=5.0, head=12.0):
    ctx.set_source_rgba(*color, 1.0)
    ctx.set_line_width(width)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.move_to(*start)
    ctx.line_to(*end)
    ctx.stroke()
    angle = math.atan2(end[1] - start[1], end[0] - start[0])
    ctx.move_to(*end)
    ctx.line_to(end[0] - head * math.cos(angle - 0.45), end[1] - head * math.sin(angle - 0.45))
    ctx.line_to(end[0] - head * math.cos(angle + 0.45), end[1] - head * math.sin(angle + 0.45))
    ctx.close_path()
    ctx.fill()


def curved_arrow(ctx, center, radius, start_deg, end_deg, color, width=5.0):
    ctx.set_source_rgba(*color, 1.0)
    ctx.set_line_width(width)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    a0 = math.radians(start_deg)
    a1 = math.radians(end_deg)
    ctx.arc(center[0], center[1], radius, a0, a1)
    ctx.stroke()
    tip = (center[0] + radius * math.cos(a1), center[1] + radius * math.sin(a1))
    tangent = a1 + math.pi / 2.0
    head = 11.0
    ctx.move_to(tip[0] + head * 0.6 * math.cos(tangent), tip[1] + head * 0.6 * math.sin(tangent))
    ctx.line_to(tip[0] + head * math.cos(tangent - 2.4), tip[1] + head * math.sin(tangent - 2.4))
    ctx.line_to(tip[0] + head * math.cos(tangent + 2.4), tip[1] + head * math.sin(tangent + 2.4))
    ctx.close_path()
    ctx.fill()


# --------------------------------------------------------------------------
# Icons
# --------------------------------------------------------------------------

def icon_workplane(ctx):
    plane(ctx)
    c = plane_center()
    ctx.set_line_width(5.0)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_source_rgb(*RED)
    ctx.move_to(*c)
    ctx.line_to(*_lerp(PLANE[1], PLANE[2], 0.5))
    ctx.stroke()
    ctx.set_source_rgb(*GREEN)
    ctx.move_to(*c)
    ctx.line_to(*_lerp(PLANE[2], PLANE[3], 0.5))
    ctx.stroke()


def icon_align_selection(ctx):
    plane(ctx)
    c = plane_center()
    face = [(c[0] - 14, c[1] + 2), (c[0] + 1, c[1] + 9), (c[0] + 15, c[1] - 1), (c[0], c[1] - 8)]
    ctx.move_to(*face[0])
    for p in face[1:]:
        ctx.line_to(*p)
    ctx.close_path()
    ctx.set_source_rgba(*ACCENT, 0.85)
    ctx.fill()
    arrow(ctx, (c[0], 2), (c[0], c[1] - 10), ACCENT)


def icon_reset(ctx):
    plane(ctx)
    curved_arrow(ctx, (42, 18), 14, 210, 500, ACCENT)


def icon_align_view(ctx):
    square = ((10, 50), (50, 50), (50, 14), (10, 14))
    plane(ctx, square)
    ctx.set_source_rgba(*ACCENT, 1.0)
    ctx.set_line_width(4.5)
    for x, y, dx, dy in ((4, 8, 8, 0), (4, 8, 0, 8), (56, 8, -8, 0), (56, 8, 0, 8),
                         (4, 56, 8, 0), (4, 56, 0, -8), (56, 56, -8, 0), (56, 56, 0, -8)):
        ctx.move_to(x, y)
        ctx.line_to(x + dx, y + dy)
    ctx.stroke()


def icon_from_cursor(ctx):
    plane(ctx)
    c = (plane_center()[0], 18.0)
    ctx.set_line_width(5.0)
    ctx.set_dash([5.0, 4.0])
    ctx.set_source_rgb(*RED)
    ctx.arc(c[0], c[1], 11, 0, 2 * math.pi)
    ctx.stroke()
    ctx.set_dash([])
    ctx.set_source_rgb(*LIGHT)
    ctx.set_line_width(3.0)
    ctx.move_to(c[0] - 17, c[1])
    ctx.line_to(c[0] + 17, c[1])
    ctx.move_to(c[0], c[1] - 17)
    ctx.line_to(c[0], c[1] + 17)
    ctx.stroke()
    


def icon_lock(ctx):
    plane(ctx)
    x, y = 20, 2
    ctx.set_source_rgb(*ACCENT)
    ctx.set_line_width(5.0)
    ctx.arc(x + 12, y + 12, 8, math.pi, 2 * math.pi)
    ctx.stroke()
    ctx.rectangle(x, y + 12, 24, 18)
    ctx.fill()


def icon_rotate(ctx):
    tilted = ((6, 40), (36, 56), (56, 34), (26, 22))
    plane(ctx, tilted)
    curved_arrow(ctx, (32, 19), 16, 160, 380, ACCENT)


def icon_offset(ctx):
    plane(ctx)
    c = plane_center()
    arrow(ctx, (c[0], c[1]), (c[0], 2), BLUE)


def icon_grid(ctx):
    plane(ctx, lines=3, fill=0.2)


ICONS = {
    "workplane": icon_workplane,
    "wp_align_selection": icon_align_selection,
    "wp_reset": icon_reset,
    "wp_align_view": icon_align_view,
    "wp_from_cursor": icon_from_cursor,
    "wp_lock": icon_lock,
    "wp_rotate": icon_rotate,
    "wp_offset": icon_offset,
    "wp_grid": icon_grid,
}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name, draw in ICONS.items():
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, SIZE, SIZE)
        ctx = cairo.Context(surface)
        ctx.set_antialias(cairo.ANTIALIAS_BEST)
        draw(ctx)
        surface.write_to_png(str(OUT / f"{name}.png"))
        print(OUT / f"{name}.png")


if __name__ == "__main__":
    main()
