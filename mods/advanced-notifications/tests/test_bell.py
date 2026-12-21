# -*- coding: utf-8 -*-
"""Tests of bell: the press, the tooltip and the count of the bell of the client."""
from __future__ import unicode_literals

import sys
import types
import unittest

from zanju_an import bell

HEADER, BODY = 'Advanced Notifications', 'View notifications.'
NATIVE = {'#tooltips:loby_messenger/service_button/header': b'Centrum powiadomie\xc5\x84'}
# The client also accepts the number of a text.
NUMBERS = {77: NATIVE['#tooltips:loby_messenger/service_button/header'], 78: b'Kontakty'}


class FakeEvent(object):
    """ViewEvent of the client."""
    contentID = 12
    decoratorID = 34

    def __init__(self, **arguments):
        self.arguments = arguments

    def getArgument(self, name, default=None):
        return self.arguments.get(name, default)


class FakeToolTipWindow(object):

    @staticmethod
    def makeString(value):
        return value if isinstance(value, (type(b''), type(u''))) else NUMBERS[int(value)]


class PressTest(unittest.TestCase):

    def test_only_the_popover_of_the_native_list_is_a_press_on_the_bell(self):
        self.assertTrue(bell.is_press(FakeEvent(popoverId=b'notificationsList')))
        self.assertTrue(bell.is_press(FakeEvent(popoverId='notificationsList', popoverArgs=None)))
        self.assertFalse(bell.is_press(FakeEvent(popoverId='contactsList')))
        # A popover of the footer with a view of its own has no name.
        self.assertFalse(bell.is_press(FakeEvent()))


class ToolTipTest(unittest.TestCase):

    def setUp(self):
        self._modules = dict(sys.modules)
        for name in ('gui', 'gui.impl', 'gui.impl.pub', 'helpers'):
            sys.modules[name] = types.ModuleType(str(name))
        sys.modules['gui.impl.pub'].SimpleToolTipWindow = FakeToolTipWindow
        sys.modules['helpers'].i18n = types.ModuleType(str('i18n'))
        sys.modules['helpers'].i18n.makeString = lambda key: NATIVE[key]

    def tearDown(self):
        sys.modules.clear()
        sys.modules.update(self._modules)

    def test_the_tooltip_of_the_bell_gets_the_texts_of_the_mod_in_every_language(self):
        for header in (b'Centrum powiadomie\xc5\x84', 'Centrum powiadomie\u0144', 77):
            event = bell.own_tooltip(FakeEvent(header=header, body='Wyniki bitew', note='x'), HEADER, BODY)
            self.assertEqual((HEADER, BODY), (event.getArgument('header', ''), event.getArgument('body', '')))
            # The bell has no note, and the client asks for one with a default.
            self.assertEqual('', event.getArgument('note', ''))
            # The place and the frame of the tooltip stay.
            self.assertEqual((12, 34), (event.contentID, event.decoratorID))

    def test_any_other_tooltip_stays(self):
        for arguments in ({'header': 'Kontakty'}, {'header': 78}, {}, {'tooltipId': 'serverInfo'}):
            event = FakeEvent(**arguments)
            self.assertIs(event, bell.own_tooltip(event, HEADER, BODY))


class FakeModel(object):

    def __init__(self):
        self.counts = []

    def setNewNotificationsCount(self, count):
        self.counts.append(count)


class FakeBell(object):

    def __init__(self):
        self.viewModel = FakeModel()


class CountTest(unittest.TestCase):

    def test_the_bell_shows_the_count_of_the_window(self):
        count, first = bell.Count(), FakeBell()
        self.assertTrue(count.attach(first))
        count.set(3)
        count.set(3)
        # The client asks for its own count, and the bell keeps the one of the window.
        count.attach(first)
        self.assertEqual([0, 3, 3], first.viewModel.counts)

    def test_a_new_garage_has_a_new_bell(self):
        count, old = bell.Count(), FakeBell()
        count.attach(old)
        count.set(2)
        old.viewModel = None
        new = FakeBell()
        count.attach(new)
        count.set(5)
        self.assertEqual([2, 5], new.viewModel.counts)
        del new
        count.set(6)
        self.assertEqual(6, count.number)


if __name__ == '__main__':
    unittest.main()
