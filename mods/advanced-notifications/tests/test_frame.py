# -*- coding: utf-8 -*-
"""Tests of frame: the place and the size of the window."""
from __future__ import unicode_literals

import unittest

from zanju_an import frame

SCREEN = (1920, 1200)


class FrameTest(unittest.TestCase):

    def test_the_window_is_where_the_native_list_is(self):
        # 48 pixels from the right edge of the screen, and 66 above its bottom.
        self.assertEqual((1512, 514, 360, 620), frame.first_rect(frame.DEFAULT_FRAME, SCREEN))
        # A window larger than the screen shrinks to fit.
        self.assertEqual((0, 0, 1872, 1134), frame.first_rect((3000, 3000), SCREEN))

    def test_the_cursor_of_the_client_goes_to_pixels(self):
        self.assertEqual((960.0, 600.0), frame.to_parent((0.0, 0.0), SCREEN, SCREEN))
        self.assertEqual((0.0, 0.0), frame.to_parent((-1.0, 1.0), SCREEN, SCREEN))
        # At interface scale 2 the application has half the pixels of the screen.
        self.assertEqual((960.0, 600.0), frame.to_parent((1.0, -1.0), SCREEN, (960, 600)))

    def test_a_drag_keeps_the_bottom_right_corner(self):
        start = (1512, 514, 360, 620)
        self.assertEqual((1412, 514, 460, 620), frame.resize_rect('left', start, (1413, 900), (1, 386)))
        self.assertEqual((1512, 414, 360, 720), frame.resize_rect('top', start, (1600, 415), (88, 1)))
        self.assertEqual((1412, 414, 460, 720), frame.resize_rect('corner', start, (1412, 414), (0, 0)))

    def test_a_drag_has_limits(self):
        start = (1512, 514, 360, 620)
        # The smallest window has the size of the native list, and the window never leaves the screen.
        self.assertEqual((1550, 632, 322, 502), frame.resize_rect('corner', start, (1900, 1100), (0, 0)))
        self.assertEqual((0, 0, 1872, 1134), frame.resize_rect('corner', start, (-50, -50), (0, 0)))
