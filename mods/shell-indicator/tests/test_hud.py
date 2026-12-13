# -*- coding: utf-8 -*-
"""Tests for what the battle session writes to the panel in the battle HUD."""
from __future__ import absolute_import, print_function, unicode_literals

import contextlib
import json
import unittest

from zanju_si import hud

_ROWS = [{'label': 'AP', 'state': 'current'}, {'label': 'HE', 'state': 'other'}]


class _Logger(object):

    def __init__(self):
        self.lines = []

    def info(self, message, *args):
        self.lines.append(message % args)

    def debug(self, message, *args):
        self.lines.append(message % args)

    def exception(self, *args):
        raise


class _Model(object):
    """A data model of one HUD build. A write counts only when its transaction ends."""

    def __init__(self):
        self.states = []
        self.held = None

    @contextlib.contextmanager
    def transaction(self):
        self.held = []
        yield self
        self.states.extend(self.held)
        self.held = None

    def setState(self, text):
        if self.held is None:
            raise AssertionError('a write outside a transaction')
        self.held.append(json.loads(text))


class FeedTest(unittest.TestCase):

    def setUp(self):
        del hud._models[:]
        hud._last_payload[0] = None
        self.model = _Model()
        hud._models.append(self.model)
        self.logger = _Logger()
        self.feed = hud.Feed(self.logger)

    def tearDown(self):
        del hud._models[:]
        hud._last_payload[0] = None

    def test_shells_show_the_panel(self):
        self.feed.set_rows(_ROWS)
        self.assertEqual(self.model.states, [{'shells': _ROWS, 'hidden': False, 'offset': None}])
        self.assertIn('Shell panel shown', self.logger.lines)

    def test_each_reason_hides_until_it_ends(self):
        self.feed.set_rows(_ROWS)
        self.feed.set_hidden('view', True)
        self.feed.set_hidden('stats:game/fullStats', True)
        self.feed.set_hidden('view', False)
        self.assertTrue(self.model.states[-1]['hidden'])
        self.feed.set_hidden('stats:game/fullStats', False)
        self.assertFalse(self.model.states[-1]['hidden'])
        self.assertEqual(self.logger.lines, ['Shell panel shown', 'Shell panel hidden: view', 'Shell panel shown'])

    def test_no_shells_hide_the_panel(self):
        self.feed.set_hidden('view', False)
        self.assertEqual(self.model.states, [{'shells': [], 'hidden': True, 'offset': None}])
        self.assertIn('Shell panel hidden: no shells', self.logger.lines)

    def test_the_same_state_writes_nothing(self):
        self.feed.set_rows(_ROWS)
        self.feed.set_rows(list(_ROWS))
        self.feed.set_hidden('gui', False)
        self.assertEqual(len(self.model.states), 1)

    def test_a_new_hud_starts_with_the_last_state(self):
        self.feed.set_rows(_ROWS)
        self.assertEqual(json.loads(hud._last_payload[0]), {'shells': _ROWS, 'hidden': False, 'offset': None})

    def test_the_end_of_a_battle_clears_the_panel(self):
        self.feed.set_rows(_ROWS)
        self.feed.close()
        self.assertEqual(self.model.states[-1], {'shells': [], 'hidden': True, 'offset': None})

    def test_the_offset_of_the_view_reaches_the_panel(self):
        self.feed.set_rows(_ROWS)
        self.feed.set_offset(-160)
        self.feed.set_offset(-160)
        self.assertEqual([state['offset'] for state in self.model.states], [None, -160])

    def test_a_model_of_a_hud_that_is_gone_is_skipped(self):
        class _Gone(object):
            def transaction(self):
                raise RuntimeError('the native model is gone')
        hud._models.insert(0, _Gone())
        self.feed.set_rows(_ROWS)
        self.assertEqual(len(self.model.states), 1)


if __name__ == '__main__':
    unittest.main()
