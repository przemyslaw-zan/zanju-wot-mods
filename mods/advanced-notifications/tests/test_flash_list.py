# -*- coding: utf-8 -*-
"""Tests of flash_list: the content, the frame and the mouse of the window with the cards of the
client."""
from __future__ import unicode_literals

import sys
import types
import unittest

from zanju_an import flash_list

FRAME = (100, 50, 360, 620)


class FakeItem(object):

    def __init__(self, text):
        self.vo = {'typeID': 1, 'entityID': 0, 'message': {'message': text, 'timestamp': 1765000000, 'linkage': ''}}

    def getListVO(self, flash_id):
        return dict(self.vo, entityID=flash_id)


class FakeView(object):

    def __init__(self, controller):
        self.controller = controller
        self.calls = []

    def as_getStageS(self):
        return '1920,1200'

    def send(self, name, *args):
        what = name.replace('as_set', '').lower()
        if what == 'tabs':
            args = ([(tab['id'], tab['count'], tab['unread']) for tab in args[0] if tab['count']],)
        elif what in ('list', 'infos'):
            # The list also gets its data and the text of an empty tab.
            cards = args[0] if what == 'infos' else args[1]
            args = ([(card['id'], card['time'], card['marked']) for card in cards],)
        self.calls.append((what, args[0] if len(args) == 1 else args))

    def destroy(self):
        self.calls.append('destroyed')
        self.controller.view_closed(self)


class FakeLogger(object):

    def info(self, *args):
        pass

    warning = info


def make_list():
    events = []
    handlers = flash_list.Handlers(
        ready=lambda: events.append('ready'), tab=lambda tab: events.append(('tab', tab)), option=None,
        action=lambda *args: events.append(args), read=lambda key: events.append(('read', key)), copy=None,
        open=lambda is_open: events.append(('open', is_open)))
    flash = flash_list.FlashList(FakeLogger(), lambda what, function, *args: function(*args), handlers)
    return flash, events


class DataTest(unittest.TestCase):

    def test_a_card_has_no_native_time_and_the_native_data_stays(self):
        item = FakeItem('Repair')
        card = flash_list.card_vo(item.getListVO(3))
        self.assertEqual((3, -1, ''), (card['entityID'], card['message']['timestamp'], card['message']['timestampStr']))
        self.assertEqual(1765000000, item.vo['message']['timestamp'])
        self.assertNotIn('timestampStr', item.vo['message'])

    def test_the_tabs_have_their_counts(self):
        items = [('1:1', 'battles'), ('1:2', 'battles'), ('1:3', 'other')]
        tabs = flash_list.tabs_of(items, set(['1:2']), 'battles')
        self.assertEqual(6, len(tabs))
        self.assertEqual({'id': 'battles', 'label': 'Battles', 'count': 2, 'unread': 1, 'active': True}, tabs[0])
        # The samples get a tab only while they are in the list.
        self.assertEqual('samples', flash_list.tabs_of(items + [('1:900001', 'samples')], set(), 'battles')[-1]['id'])


class EdgeTest(unittest.TestCase):

    def test_the_mouse_finds_the_left_edge_the_top_edge_and_their_corner(self):
        for edge, point in (('left', (102, 400)), ('left', (96, 400)), ('top', (300, 52)), ('corner', (101, 60)),
                            ('corner', (110, 51)), (None, (130, 80)), (None, (94, 400)), (None, (458, 400)),
                            (None, (300, 668)), (None, (500, 52))):
            self.assertEqual(edge, flash_list.edge_at(point, FRAME), point)
        self.assertTrue(flash_list.inside((460, 670), FRAME))
        self.assertFalse(flash_list.inside((470, 670), FRAME))


class FlashListTest(unittest.TestCase):

    def setUp(self):
        self._old = sys.modules.get('BigWorld')
        module = sys.modules['BigWorld'] = types.ModuleType(str('BigWorld'))
        module.callback = lambda delay, function: 1

    def tearDown(self):
        if self._old is None:
            del sys.modules['BigWorld']
        else:
            sys.modules['BigWorld'] = self._old

    def opened(self):
        flash, events = make_list()
        view = FakeView(flash)
        flash.view_opened(view)
        self.assertEqual([('open', True), 'ready'], events)
        view.calls = []
        return flash, view, events

    def test_the_window_opens_at_the_place_of_the_native_list(self):
        flash, _ = make_list()
        view = FakeView(flash)
        flash.view_opened(view)
        # 48 pixels from the right edge of the screen and 66 above its bottom.
        self.assertEqual([('title', 'Advanced Notifications'), ('frame', (1512.0, 514.0, 360.0, 620.0))], view.calls)

    def test_the_same_cards_are_not_sent_again(self):
        # A new list scrolls to its end, so only a change of the cards may send it.
        flash, view, _ = self.opened()
        cards = [('1:5', FakeItem('Repair'), '10:00:00'), ('1:9', FakeItem('Victory!'), '10:05:00')]
        tabs = flash_list.tabs_of([('1:5', 'battles'), ('1:9', 'battles')], set(['1:9']), 'battles')
        flash.show(tabs, None, cards, set(['1:9']))
        self.assertEqual(('list', [(1, '10:00:00', False), (2, '10:05:00', True)]), view.calls[-1])
        # The player read the notification, so its dot goes away. The list keeps its place.
        view.calls = []
        flash.show(flash_list.tabs_of([('1:5', 'battles'), ('1:9', 'battles')], set(), 'battles'), None, cards, set())
        self.assertEqual([('tabs', [('battles', 2, 0)]), ('option', None),
                          ('infos', [(1, '10:00:00', False), (2, '10:05:00', False)])], view.calls)
        flash.show(tabs, {'label': 'x', 'checked': True}, cards[:1], set())
        self.assertEqual(('list', [(1, '10:00:00', False)]), view.calls[-1])

    def test_a_click_on_a_card_finds_its_notification(self):
        # The ID of a web notification does not fit a Flash number, so a card has an ID of its own.
        flash, events = make_list()
        number = flash.flash_id('4:229613449796653940')
        self.assertEqual(number, flash.flash_id('4:229613449796653940'))
        flash.card_action(float(number), 'openUrl')
        flash.card_action(99, 'openUrl')
        self.assertEqual([('4', '229613449796653940', 'openUrl')], events)

    def test_a_card_under_the_mouse_is_read(self):
        flash, events = make_list()
        flash.card_read(float(flash.flash_id('4:229613449796653940')))
        flash.card_read(99)
        self.assertEqual([('read', '4:229613449796653940')], events)

    def test_a_drag_of_an_edge_resizes_the_window(self):
        flash, view, _ = self.opened()
        x, y, width, height = flash.rect
        flash.on_mouse((x + 1, y + 300), False, True)
        self.assertEqual([('edge', 'left')], view.calls)
        flash.on_mouse((x + 1, y + 300), True, True)
        flash.on_mouse((x - 99, y + 250), True, True)
        self.assertEqual((x - 100, y, width + 100, height), flash.rect)
        flash.on_mouse((x - 99, y + 250), False, True)
        self.assertEqual((460, 620), flash.size)
        # The size stays for the next window of the session, but the window never gets too small.
        flash.on_mouse((x - 99, y + 2), True, True)
        flash.on_mouse((3000, 3000), True, True)
        self.assertEqual((322, 502), flash.rect[2:])

    def test_a_press_outside_closes_the_window_but_the_opening_press_does_not(self):
        flash, view, events = self.opened()
        # The bell is outside the window, and its press is still down.
        flash.on_mouse((10, 10), True, True)
        flash.on_mouse((10, 10), False, True)
        self.assertNotIn('destroyed', view.calls)
        flash.on_mouse((flash.rect[0] + 50, flash.rect[1] + 50), True, True)
        flash.on_mouse((10, 10), True, True)
        flash.on_mouse((10, 10), False, True)
        self.assertNotIn('destroyed', view.calls)
        flash.on_mouse((10, 10), True, True)
        self.assertIn('destroyed', view.calls)
        self.assertEqual(('open', False), events[-1])
        self.assertTrue(flash.just_closed())
