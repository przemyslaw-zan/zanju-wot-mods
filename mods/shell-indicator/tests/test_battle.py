# -*- coding: utf-8 -*-
"""Tests for the battle session: what it reads from the ammo controller."""
from __future__ import absolute_import, print_function, unicode_literals

import unittest

from zanju_si import battle, shells


class _Descriptor(object):

    def __init__(self, kind):
        self.kind = kind


class _Ammo(object):

    def __init__(self, layout, current, next_shell):
        self.layout = layout
        self.current = current
        self.next_shell = next_shell

    def getOrderedShellsLayout(self):
        # The client gives (intCD, descriptor, quantity, quantityInClip, gunSettings, isInfinite).
        return [(int_cd, _Descriptor(kind), quantity, 0, None, False) for int_cd, kind, quantity in self.layout]

    def getCurrentShellCD(self):
        return self.current

    def getNextShellCD(self):
        return self.next_shell


class _Shared(object):

    def __init__(self, ammo):
        self.ammo = ammo


class _Provider(object):

    def __init__(self, ammo):
        self.shared = _Shared(ammo)


class _Panel(object):

    def __init__(self):
        self.rows = None

    def set_rows(self, rows):
        self.rows = rows


class _Logger(object):

    def __init__(self):
        self.lines = []

    def info(self, message, *args):
        self.lines.append(message % args)


def _session(layout, current, next_shell):
    logger = _Logger()
    session = battle._Session(logger, _Provider(_Ammo(layout, current, next_shell)))
    session.panel = _Panel()
    return session, logger


class RefreshTest(unittest.TestCase):

    def test_reads_the_order_and_the_shells_of_the_ammo_bar(self):
        session, _ = _session([(1, 'HIGH_EXPLOSIVE', 30), (2, 'HIGH_EXPLOSIVE', 0), (3, 'ARMOR_PIERCING', 0)], 1, 3)
        session.labels = {'HIGH_EXPLOSIVE': 'HE', 'ARMOR_PIERCING': 'AP'}
        session.refresh()
        self.assertEqual(session.panel.rows, [
            {'label': 'HE', 'state': shells.CURRENT},
            {'label': 'HE', 'state': shells.OTHER},
            {'label': 'AP', 'state': shells.NEXT},
        ])

    def test_a_kind_with_no_client_name_shows_the_kind(self):
        # Outside the client there is no name, which is the same path as a kind the client does
        # not name.
        session, _ = _session([(1, 'SMOKE', 5)], 1, 1)
        session.refresh()
        self.assertEqual(session.panel.rows, [{'label': 'SMOKE', 'state': shells.CURRENT}])

    def test_a_line_only_when_the_shell_types_change(self):
        session, logger = _session([(1, 'ARMOR_PIERCING', 5), (2, 'HIGH_EXPLOSIVE', 5)], 1, 1)
        session.labels = {'HIGH_EXPLOSIVE': 'HE', 'ARMOR_PIERCING': 'AP'}
        session.refresh()
        session.provider.shared.ammo.current = 2
        session.refresh()
        self.assertEqual(logger.lines, ['Shell panel: AP, HE'])


if __name__ == '__main__':
    unittest.main()
