"""
zanju_tf.main

Adds more filters to the "Special" section of the carousel filter popup in the random garage.
carousel applies them to the vehicles of the carousel, and widget puts their buttons into the
popup.

BigWorld scripting uses Python 2.7. Avoid Python-3-only syntax.
"""
from __future__ import print_function, unicode_literals

import logging

from . import carousel, widget
from .constants import LOGGER_NAME, MOD_ID

_logger = logging.getLogger(LOGGER_NAME)


def init():
    _logger.info('%s initializing', MOD_ID)
    try:
        if carousel.install(_logger):
            widget.install(_logger)
        _logger.info('%s initialized', MOD_ID)
    except Exception:
        _logger.exception('%s failed to initialize', MOD_ID)


def fini():
    try:
        widget.uninstall(_logger)
        carousel.uninstall(_logger)
    except Exception:
        _logger.exception('%s error in fini', MOD_ID)
