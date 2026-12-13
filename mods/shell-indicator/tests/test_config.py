# -*- coding: utf-8 -*-
"""Tests for the settings: the valid values, the form of the menu, and the reset button."""
from __future__ import absolute_import, print_function, unicode_literals

import os
import shutil
import sys
import tempfile
import types
import unittest

from zanju_si import config


class _Logger(object):

    def __init__(self):
        self.lines = []

    def info(self, message, *args):
        self.lines.append(message % args)

    def exception(self, message, *args):
        raise


class _Api(object):
    """Mod Menu as the mod sees it, with a window that is open or closed."""

    def __init__(self):
        self.templates = {}
        self.button_handlers = {}
        self.values = {}
        self.window = None

    def setModTemplate(self, linkage, template, callback, buttonHandler=None):
        self.templates[linkage] = template
        self.button_handlers[linkage] = buttonHandler

    def setModDefaults(self, linkage, defaults):
        pass

    def updateModSettings(self, linkage, values):
        self.values[linkage] = dict(values)

    def setControlValue(self, linkage, varName, value):
        if self.window is None:
            return False
        self.window[varName] = value
        return True


class _ConfigTest(unittest.TestCase):

    def setUp(self):
        self.base = tempfile.mkdtemp()
        self.saved_env = os.environ.get('APPDATA')
        os.environ['APPDATA'] = self.base
        self.saved_state = dict(config._state)
        config._state.clear()
        config._state.update(config.DEFAULTS)
        self.saved_modules = dict(sys.modules)
        self.api = _Api()
        module = types.ModuleType(str('gui.aslainMenu'))
        module.g_modsSettingsApi = self.api
        sys.modules[str('gui.aslainMenu')] = module
        self.logger = _Logger()

    def tearDown(self):
        sys.modules.clear()
        sys.modules.update(self.saved_modules)
        config._state.clear()
        config._state.update(self.saved_state)
        if self.saved_env is None:
            os.environ.pop('APPDATA', None)
        else:
            os.environ['APPDATA'] = self.saved_env
        shutil.rmtree(self.base)


class ValuesTest(_ConfigTest):

    def test_the_defaults_stand_above_the_crosshair(self):
        self.assertEqual(config.offset(config.ARCADE), -75)
        self.assertEqual(config.offset(config.SNIPER), -135)

    def test_below_the_crosshair_is_a_positive_offset(self):
        config.apply({'sniperSide': config.BELOW, 'sniperDistance': 233})
        self.assertEqual(config.offset(config.SNIPER), 233)
        self.assertEqual(config.offset(config.ARCADE), -75)

    def test_a_distance_is_clamped_and_rounded(self):
        self.assertEqual(config.sanitize({'arcadeDistance': 10}), {'arcadeDistance': 50})
        self.assertEqual(config.sanitize({'arcadeDistance': 900}), {'arcadeDistance': 500})
        self.assertEqual(config.sanitize({'arcadeDistance': 120.6}), {'arcadeDistance': 121})
        self.assertEqual(config.sanitize({'arcadeDistance': 'far'}), {})

    def test_an_unknown_side_or_key_is_dropped(self):
        self.assertEqual(config.sanitize({'arcadeSide': 'left', 'colour': 'red'}), {})

    def test_the_menu_stores_a_side_as_an_index(self):
        config.apply({'arcadeSide': config.BELOW})
        values = config.menu_values()
        self.assertEqual((values['arcadeSide'], values['sniperSide']), (1, 0))
        self.assertEqual(config.from_menu({'arcadeSide': 0, 'sniperSide': 1}),
                         {'arcadeSide': config.ABOVE, 'sniperSide': config.BELOW})

    def test_a_broken_side_from_the_menu_is_dropped(self):
        self.assertEqual(config.from_menu({'arcadeSide': 7}), {})

    def test_the_file_keeps_the_settings(self):
        config.apply({'arcadeDistance': 233})
        self.assertTrue(config.save(self.logger))
        config._state.update(config.DEFAULTS)
        config.load(self.logger)
        self.assertEqual(config.current()['arcadeDistance'], 233)


class MenuTest(_ConfigTest):

    def _register(self):
        config.register_menu('zanju.shellindicator', self.logger)
        linkage = list(self.api.templates)[0]
        return linkage, self.api.button_handlers[linkage]

    def test_the_template_carries_the_defaults_and_a_reset_button_for_each_view(self):
        config.apply({'arcadeDistance': 233})
        linkage, _ = self._register()
        template = self.api.templates[linkage]
        steppers = [control for column in ('column1', 'column2') for control in template[column]
                    if control['type'] == 'NumericStepper']
        self.assertEqual([control['value'] for control in steppers], [75, 135])
        self.assertEqual([control['button']['name'] for control in steppers], ['reset', 'reset'])
        self.assertEqual([(control['minimum'], control['maximum']) for control in steppers], [(50, 500)] * 2)
        self.assertEqual(self.api.values[linkage]['arcadeDistance'], 233)

    def test_a_reset_in_the_open_window_changes_the_controls_of_its_view_only(self):
        config.apply({'arcadeDistance': 233, 'arcadeSide': config.BELOW, 'sniperDistance': 300})
        linkage, handler = self._register()
        self.api.window = {}
        handler(linkage, 'arcadeDistance', 233, 'reset')
        self.assertEqual(self.api.window, {'arcadeDistance': 75, 'arcadeSide': 0})
        # The player keeps or cancels the change in the window, so the settings wait for that.
        self.assertEqual(config.current()['arcadeDistance'], 233)
        self.assertEqual(config.current()['sniperDistance'], 300)

    def test_a_reset_with_no_window_saves_the_defaults_at_once(self):
        config.apply({'sniperDistance': 300, 'sniperSide': config.BELOW})
        linkage, handler = self._register()
        handler(linkage, 'sniperDistance', 300, 'reset')
        self.assertEqual(config.offset(config.SNIPER), -135)
        self.assertEqual(self.api.values[linkage]['sniperDistance'], 135)
        self.assertIn('Reset of the sniper view to its defaults: sniperDistance, sniperSide', self.logger.lines)

    def test_a_button_of_another_control_does_nothing(self):
        config.apply({'arcadeDistance': 120, 'arcadeSide': config.BELOW})
        linkage, handler = self._register()
        handler(linkage, 'arcadeSide', 1, 'reset')
        handler(linkage, 'arcadeDistance', 120, 'other')
        self.assertEqual(config.offset(config.ARCADE), 120)


if __name__ == '__main__':
    unittest.main()
