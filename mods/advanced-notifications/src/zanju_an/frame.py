# -*- coding: utf-8 -*-
"""The geometry of the window: its place on the screen, and its size while the player drags an edge.
Every size is in pixels of the Flash application, which follow the interface scale of the client
(App.appWidth in lobby.swf)."""
from __future__ import absolute_import

# The bottom right corner of the window is where the native list has its own: above the footer of
# the garage, and RIGHT_MARGIN from the right edge of the screen (17 December 2026).
FOOTER_HEIGHT = 58
GAP = 8
RIGHT_MARGIN = 48
DEFAULT_FRAME = (360, 620)
MIN_FRAME = (322, 502)


def to_parent(cursor, screen, parent):
    """A cursor position in clip space (y up), in pixels of the parent."""
    x = (cursor[0] + 1.0) / 2.0 * screen[0]
    y = (1.0 - cursor[1]) / 2.0 * screen[1]
    return (x * parent[0] / screen[0] if screen[0] else x, y * parent[1] / screen[1] if screen[1] else y)


def first_rect(frame, parent):
    """The window at its place, (x, y, width, height). A window larger than that room shrinks to
    fit."""
    right = parent[0] - RIGHT_MARGIN
    bottom = parent[1] - FOOTER_HEIGHT - GAP
    width = max(0, min(int(round(frame[0])), int(right)))
    height = max(0, min(int(round(frame[1])), int(bottom)))
    return int(round(right - width)), int(round(bottom - height)), width, height


def resize_rect(edge, start, point, grab):
    """The window while the player drags an edge: 'left', 'top' or 'corner'. `start` is the window at
    the press, and its bottom right corner stays. `point` is the cursor, and `grab` is the offset of
    the cursor from the top left corner at the press."""
    x, y, width, height = start
    right, bottom = x + width, y + height
    if edge in ('left', 'corner'):
        width = right - (point[0] - grab[0])
    if edge in ('top', 'corner'):
        height = bottom - (point[1] - grab[1])
    width = int(round(max(MIN_FRAME[0], min(right, width))))
    height = int(round(max(MIN_FRAME[1], min(bottom, height))))
    return int(round(right - width)), int(round(bottom - height)), width, height
