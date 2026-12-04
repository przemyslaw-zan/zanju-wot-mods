# -*- coding: utf-8 -*-
"""Tests for the settings: the two parts of the mod, the master switch, and the menu form."""
from __future__ import absolute_import, print_function, unicode_literals

import unittest

from zanju_pt import config


class ConfigTest(unittest.TestCase):

    def setUp(self):
        config._state.clear()
        config._state.update(config.DEFAULTS)

    def test_both_parts_are_on_by_default(self):
        self.assertTrue(config.premium_enabled())
        self.assertTrue(config.wot_plus_enabled())

    def test_each_switch_turns_off_only_its_own_part(self):
        config.apply({'premiumEnabled': False})
        self.assertFalse(config.premium_enabled())
        self.assertTrue(config.wot_plus_enabled())
        config.apply({'premiumEnabled': True, 'wotPlusEnabled': False})
        self.assertTrue(config.premium_enabled())
        self.assertFalse(config.wot_plus_enabled())

    def test_the_master_switch_turns_off_both_parts(self):
        config.apply({'enabled': False})
        self.assertFalse(config.premium_enabled())
        self.assertFalse(config.wot_plus_enabled())

    def test_an_unknown_key_is_dropped(self):
        self.assertEqual(config.sanitize({'other': 1, 'premiumEnabled': 0}), {'premiumEnabled': False})

    def test_apply_reports_only_what_changed(self):
        self.assertEqual(config.apply({'wotPlusEnabled': False, 'enabled': True}), ['wotPlusEnabled'])
        self.assertEqual(config.apply({'wotPlusEnabled': False}), [])

    def test_the_menu_form_is_the_flags(self):
        config.apply({'premiumEnabled': False})
        self.assertEqual(config.menu_values(),
                         {'enabled': True, 'premiumEnabled': False, 'wotPlusEnabled': True})
        self.assertEqual(config.from_menu({'wotPlusEnabled': False, 'other': True}), {'wotPlusEnabled': False})

    def test_the_template_carries_the_author_the_version_and_the_link(self):
        template = config.menu_template()
        self.assertEqual(template['modAuthor'], config.MOD_AUTHOR)
        self.assertEqual(template['modVersion'], config.MOD_VERSION)
        self.assertEqual(template['modUrl'], config.MOD_URL)

    def test_the_template_has_one_check_box_for_each_part(self):
        template = config.menu_template()
        controls = template['column1'] + template['column2']
        self.assertEqual([(c['type'], c['varName']) for c in controls],
                         [('CheckBox', 'premiumEnabled'), ('CheckBox', 'wotPlusEnabled')])

    def test_the_template_carries_the_defaults_not_the_current_values(self):
        config.apply({'enabled': False, 'premiumEnabled': False, 'wotPlusEnabled': False})
        template = config.menu_template()
        self.assertTrue(template['enabled'])
        self.assertTrue(template['column1'][0]['value'])
        self.assertTrue(template['column2'][0]['value'])


if __name__ == '__main__':
    unittest.main()
