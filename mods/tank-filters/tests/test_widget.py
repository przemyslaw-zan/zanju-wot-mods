# -*- coding: utf-8 -*-
"""Tests for the state that widget gives to filters.js, and for the commands it reads."""
from __future__ import print_function, unicode_literals

import json
import unittest

from zanju_tf import carousel, filters, widget


class PayloadTest(unittest.TestCase):

    def tearDown(self):
        carousel._state['active'] = []

    def test_lists_every_filter_in_order_with_its_text(self):
        payload = json.loads(widget.build_payload(text=lambda key: '<' + key + '>'))
        entries = payload['filters']
        self.assertEqual([entry['key'] for entry in entries], list(filters.ORDER))
        research = entries[0]
        self.assertEqual(research['title'], '<FILTER_RESEARCH_TITLE>')
        self.assertEqual(research['body'], '<FILTER_RESEARCH_BODY>')
        self.assertEqual(research['icon'], filters.icon_spec(filters.RESEARCH))

    def test_marks_the_active_filters_and_the_rental_filter(self):
        carousel._state['active'] = [filters.RENTAL]
        entries = json.loads(widget.build_payload(text=lambda key: key))['filters']
        active = [entry['key'] for entry in entries if entry['active']]
        rental = [entry['key'] for entry in entries if entry['rental']]
        self.assertEqual(active, [filters.RENTAL])
        self.assertEqual(rental, [filters.RENTAL])

    def test_carries_the_counts_and_the_pause(self):
        carousel._state['counts'] = (12, 159)
        carousel._state['paused'] = False
        try:
            payload = json.loads(widget.build_payload(text=lambda key: key))
        finally:
            carousel._state['counts'] = None
        self.assertEqual(payload['counts'], {'shown': 12, 'total': 159})
        self.assertFalse(payload['paused'])

    def test_gives_each_filter_its_group(self):
        entries = json.loads(widget.build_payload(text=lambda key: key))['filters']
        groups = [entry['group'] for entry in entries]
        self.assertEqual(groups, [filters.GROUP_INCOMPLETE] * 4 + [filters.GROUP_OTHER] * 4)

    def test_each_text_key_is_in_the_english_file(self):
        import io
        import os
        path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'i18n', 'en.yml')
        with io.open(path, encoding='utf-8') as handle:
            english = handle.read()
        for title_key, body_key in widget._TEXT_KEYS.values():
            self.assertIn(title_key + ':', english)
            self.assertIn(body_key + ':', english)


class CommandKeyTest(unittest.TestCase):

    def test_reads_a_dict(self):
        self.assertEqual(widget.command_key({'key': 'rental'}), 'rental')

    def test_reads_a_wulf_argument_map(self):
        class Arguments(object):
            def get(self, name):
                return {'key': 'research'}.get(name)

        self.assertEqual(widget.command_key(Arguments()), 'research')

    def test_gives_none_for_anything_else(self):
        self.assertIsNone(widget.command_key(None))
        self.assertIsNone(widget.command_key('rental'))


if __name__ == '__main__':
    unittest.main()
