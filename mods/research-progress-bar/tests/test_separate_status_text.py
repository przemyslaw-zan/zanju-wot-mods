# -*- coding: utf-8 -*-
"""Tests for the reminder text above the mode buttons.

The bar changes modes without a new payload from Python. Before this fix, the payload
had one reminder text, for the mode that Python saw at its last refresh. After a mode
click, the bar kept the text of the old mode until a marker hover caused a refresh.
Now each mode keeps its own text.
"""
from __future__ import unicode_literals

import unittest

from zanju_rpb.scaleform import modes


class FakeVehicle(object):

    userName = 'Tier X Test Vehicle'
    intCD = 12345


def make_data(vehicle_xp):
    # A tier X vehicle: research has only the hypothetical tier 11 vehicle, which costs
    # more than the vehicle XP. The next field modification costs 40,000 XP.
    hypothetical_t11 = {
        'intcd': -1,
        'xp_cost': 300000,
        'item_type': 'vehicle',
        'name': 'Hypothetical',
        'is_available': True,
        'is_hypothetical_t11': True,
    }
    return {
        'vehicle': {'tier': 10},
        'tech_tree': {
            'is_elite': True,
            'vehicle_xp': vehicle_xp,
            'free_xp': 0,
            'visible_unlocks': [hypothetical_t11],
            'available_unlocks': [hypothetical_t11],
        },
        'field_mods': {
            'exists': True,
            'tier_plan': {
                'enabled': True,
                'max_level': 6,
                'current_level': 2,
                'next_level': 3,
                'next_level_xp_cost': 40000,
                'xp_per_level': 40000,
            },
        },
    }


def build_payload(vehicle_xp, preferred_mode_id=None):
    return modes.build_scaleform_view_payload(
        FakeVehicle(),
        make_data(vehicle_xp),
        mode_preferences={},
        preferred_mode_id=preferred_mode_id,
    )


def status_text_by_mode(payload):
    return dict((mode['id'], mode['separateStatusText']) for mode in payload['modes'])


class SeparateStatusTextTest(unittest.TestCase):

    RESEARCH_NOW = modes._loc('SEPARATE_STATUS_RESEARCH_NOW')

    def test_each_mode_keeps_its_own_text(self):
        # The reported bug: the field mods text must not stay on the research mode.
        texts = status_text_by_mode(build_payload(vehicle_xp=50000))
        self.assertEqual('', texts[modes.MODE_REGULAR_RESEARCH])
        self.assertEqual(self.RESEARCH_NOW, texts[modes.MODE_FIELD_MODS])

    def test_no_mode_shows_the_text_when_the_xp_is_not_sufficient(self):
        texts = status_text_by_mode(build_payload(vehicle_xp=1000))
        self.assertEqual('', texts[modes.MODE_REGULAR_RESEARCH])
        self.assertEqual('', texts[modes.MODE_FIELD_MODS])

    def test_the_payload_text_follows_the_selected_mode(self):
        for mode_id in (modes.MODE_REGULAR_RESEARCH, modes.MODE_FIELD_MODS):
            payload = build_payload(vehicle_xp=50000, preferred_mode_id=mode_id)
            self.assertEqual(mode_id, payload['selectedModeId'])
            self.assertEqual(
                status_text_by_mode(payload)[mode_id],
                payload['separateStatusText'],
            )

    def test_the_reminder_setting_removes_the_text_from_all_modes(self):
        payload = modes.build_scaleform_view_payload(
            FakeVehicle(),
            make_data(vehicle_xp=50000),
            mode_preferences={'showResearchReminder': False},
        )
        self.assertEqual(
            set(['']),
            set(status_text_by_mode(payload).values()),
        )
        self.assertEqual('', payload['separateStatusText'])


if __name__ == '__main__':
    unittest.main()
