# -*- coding: utf-8 -*-
"""Tests for what the shell panel shows."""
from __future__ import absolute_import, print_function, unicode_literals

import unittest

from zanju_si import shells

_AP, _APCR, _HE = 101, 102, 103
_ORDER = [(_AP, 'ARMOR_PIERCING'), (_APCR, 'ARMOR_PIERCING_CR'), (_HE, 'HIGH_EXPLOSIVE')]
_SHORT = {'ARMOR_PIERCING': 'AP', 'ARMOR_PIERCING_CR': 'APCR', 'HIGH_EXPLOSIVE': 'HE'}


def _states(rows):
    return [row['state'] for row in rows]


class ShellRowsTest(unittest.TestCase):

    def test_boxes_follow_the_order_of_the_ammo_bar(self):
        rows = shells.shell_rows(_ORDER, _AP, _AP, _SHORT.get)
        self.assertEqual([row['label'] for row in rows], ['AP', 'APCR', 'HE'])

    def test_only_the_current_shell_is_green_when_the_next_is_the_same(self):
        rows = shells.shell_rows(_ORDER, _APCR, _APCR, _SHORT.get)
        self.assertEqual(_states(rows), [shells.OTHER, shells.CURRENT, shells.OTHER])

    def test_a_selected_other_shell_is_next(self):
        rows = shells.shell_rows(_ORDER, _AP, _HE, _SHORT.get)
        self.assertEqual(_states(rows), [shells.CURRENT, shells.OTHER, shells.NEXT])

    def test_no_next_shell_marks_none(self):
        rows = shells.shell_rows(_ORDER, _AP, None, _SHORT.get)
        self.assertEqual(_states(rows), [shells.CURRENT, shells.OTHER, shells.OTHER])

    def test_no_current_shell_leaves_every_box_neutral(self):
        rows = shells.shell_rows(_ORDER, None, None, _SHORT.get)
        self.assertEqual(_states(rows), [shells.OTHER] * 3)

    def test_two_shells_of_one_kind_keep_a_box_each(self):
        order = [(_HE, 'HIGH_EXPLOSIVE'), (201, 'HIGH_EXPLOSIVE'), (_AP, 'ARMOR_PIERCING')]
        rows = shells.shell_rows(order, 201, 201, _SHORT.get)
        self.assertEqual([row['label'] for row in rows], ['HE', 'HE', 'AP'])
        self.assertEqual(_states(rows), [shells.OTHER, shells.CURRENT, shells.OTHER])

    def test_no_shells_give_no_boxes(self):
        self.assertEqual(shells.shell_rows([], None, None, _SHORT.get), [])


if __name__ == '__main__':
    unittest.main()
