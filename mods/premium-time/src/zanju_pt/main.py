"""
zanju_pt.main

Integrates remaining subscription time into the lobby header: the Premium Account and
WoT Plus buttons show a live countdown instead of their static labels, and their hover
tooltips gain the exact end time. Two settings turn the Premium Account part and the WoT
Plus part on or off (see config).

BigWorld scripting uses Python 2.7. Avoid Python-3-only syntax.
"""
from __future__ import print_function, unicode_literals

import logging

from . import config, tooltip_blocks
from .constants import MOD_ID
from .gameface import header_inject, wot_plus_tooltip

_logger = logging.getLogger('zanju.premiumtime')


def init():
    _logger.info('%s initializing', MOD_ID)
    try:
        config.load(_logger)
        header_inject.install(_logger)
        tooltip_blocks.install(_logger)
        wot_plus_tooltip.install(_logger)
        config.register_menu(MOD_ID, _logger, _on_settings_changed)
        _logger.info('%s initialized', MOD_ID)
    except Exception:
        _logger.exception('%s failed to initialize', MOD_ID)


def _on_settings_changed(keys):
    # The tooltips read the settings on each opening. The header counters run all the time, so
    # they get the change pushed.
    header_inject.on_settings_changed(_logger)


def fini():
    try:
        wot_plus_tooltip.uninstall(_logger)
        tooltip_blocks.uninstall(_logger)
        header_inject.uninstall(_logger)
    except Exception:
        _logger.exception('%s error in fini', MOD_ID)
