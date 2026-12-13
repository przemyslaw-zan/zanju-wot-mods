"""
zanju_si.main

Shows the shell types of the vehicle above the crosshair, in the order of the ammo bar, in the
arcade and sniper views. The current shell is green and the next shell is yellow. The client shows
a similar panel in the strategic view of an SPG, and the mod leaves that view to the client.

battle reads the shells in each battle, and hud puts the panel into the client's own battle HUD.
config holds where the panel stands, in the arcade view and in the sniper view, and shows it in
Mod Menu.

BigWorld scripting uses Python 2.7. Avoid Python-3-only syntax.
"""
from __future__ import absolute_import, print_function, unicode_literals

import logging

from . import battle, config, hud
from .constants import LOGGER_NAME, MOD_ID

_logger = logging.getLogger(LOGGER_NAME)


def init():
    # A failure inside init() that raises AttributeError disappears with no log line, so the
    # mod logs its own traceback. See docs/debugging.md.
    _logger.info('%s initializing', MOD_ID)
    try:
        config.load(_logger)
        if hud.install(_logger):
            battle.install(_logger)
        config.register_menu(MOD_ID, _logger)
        _logger.info('%s initialized', MOD_ID)
    except Exception:
        _logger.exception('%s failed to initialize', MOD_ID)


def fini():
    try:
        battle.uninstall(_logger)
        hud.uninstall(_logger)
    except Exception:
        _logger.exception('%s error in fini', MOD_ID)
