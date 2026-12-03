# -*- coding: utf-8 -*-
"""Tests for the parts of the collector that work outside the game: how it tells the Crucible
off on the server from a state that the client cannot tell yet."""
from __future__ import absolute_import, print_function, unicode_literals

import unittest

from zanju_crt import collector


class _Logger(object):
    """Takes the log lines. Outside the game, every read of the client fails and logs."""

    def debug(self, message, *args):
        pass

    info = exception = debug


_logger = _Logger()


class _Controller(object):
    def __init__(self, enabled):
        self.enabled = enabled

    @property
    def isEnabled(self):
        if self.enabled is None:
            # The client has no server settings before login, so the read fails.
            raise AttributeError("'NoneType' object has no attribute 'challengesConfig'")
        return self.enabled


class CollectorTest(unittest.TestCase):

    def setUp(self):
        self.saved_controller = collector._controller

    def tearDown(self):
        collector._controller = self.saved_controller

    def collect_with(self, controller):
        collector._controller = lambda logger: controller
        return collector.collect(_logger)

    def test_the_crucible_off_on_the_server_is_known_and_has_no_series(self):
        snapshot, conditions = self.collect_with(_Controller(False))
        self.assertIs(snapshot['enabled'], False)
        self.assertEqual((snapshot['series'], snapshot['active'], conditions), ([], None, None))

    def test_before_the_server_settings_nothing_is_known(self):
        snapshot, conditions = self.collect_with(_Controller(None))
        self.assertIsNone(snapshot['enabled'])
        self.assertIsNone(conditions)

    def test_with_no_controller_nothing_is_known(self):
        snapshot, _ = self.collect_with(None)
        self.assertIsNone(snapshot['enabled'])


if __name__ == '__main__':
    unittest.main()
