# -*- coding: utf-8 -*-
"""Puts the buttons of the mod into the "Special" section of the carousel filter popup.

The popup is part of the garage's own Gameface document, `mono/hangar/main`.
`net.openwg.gameface` loads `filters.js` into that document from a `ModInjectModel` on a child
sub-view of the mod's own, which hangar_child adds to the random garage. Our data model
(`zanjuTfFilters`) carries the filters as JSON: the text, the icon and the state of each button,
and the vehicle counts for the filter button of the client.

The script sends two commands back. `onToggle` turns one filter on or off, and `onReset` turns
off all of them when the player resets the popup. carousel applies the change and tells this
module, which writes the new state to each live data model.

See docs/reference/gameface-mod-widgets.md for the wider set of rules this follows.
"""
from __future__ import absolute_import, print_function, unicode_literals

import json
import logging

from . import carousel, filters, hangar_child
from .constants import LOGGER_NAME
from .localization import get_text

_MODULE_URL = 'coui://gui/gameface/mods/zanju_tankfilters/filters.js'
_STYLE_URL = 'coui://gui/gameface/mods/zanju_tankfilters/filters.css'
_INJECT_NAME = 'zanju_tf_filters'
_DATA_PROPERTY = 'zanjuTfFilters'
# Where the mod's own child sits among the children of the random garage view: 'ZNTF' in ASCII.
# Each of our mods has its own ID, listed in docs/reference/gameface-mod-widgets.md.
_POS_ID = 0x5A4E5446

# The tooltip title and text of each button.
_TEXT_KEYS = {
    filters.RESEARCH: ('FILTER_RESEARCH_TITLE', 'FILTER_RESEARCH_BODY'),
    filters.UPGRADES: ('FILTER_UPGRADES_TITLE', 'FILTER_UPGRADES_BODY'),
    filters.FIELD_MODS: ('FILTER_FIELD_MODS_TITLE', 'FILTER_FIELD_MODS_BODY'),
    filters.ELITE_REWARDS: ('FILTER_ELITE_REWARDS_TITLE', 'FILTER_ELITE_REWARDS_BODY'),
    filters.MORE_CREDITS: ('FILTER_MORE_CREDITS_TITLE', 'FILTER_MORE_CREDITS_BODY'),
    filters.PREFERENTIAL: ('FILTER_PREFERENTIAL_TITLE', 'FILTER_PREFERENTIAL_BODY'),
    filters.LOCKED_CUSTOMIZATION: ('FILTER_LOCKED_CUSTOMIZATION_TITLE', 'FILTER_LOCKED_CUSTOMIZATION_BODY'),
    filters.RENTAL: ('FILTER_RENTAL_TITLE', 'FILTER_RENTAL_BODY'),
}

_logger = logging.getLogger(LOGGER_NAME)

# How many data models to keep, newest last. The client builds one garage document at a time, so
# only the last one is on screen. The others cover a rebuild that overlaps the last one.
_MAX_LIVE_MODELS = 4
_models = []
_model_class = []
_installed = []
# The last state written, so a change that changes nothing writes nothing.
_last_payload = [None]


def build_payload(text=get_text):
    """The state of the buttons as the JSON that filters.js reads."""
    entries = []
    for key in filters.ORDER:
        title_key, body_key = _TEXT_KEYS[key]
        entries.append({
            'key': key,
            'title': text(title_key),
            'body': text(body_key),
            'active': carousel.is_active(key),
            'group': filters.group_of(key),
            'rental': key == filters.RENTAL,
            'icon': filters.icon_spec(key),
        })
    return json.dumps({'filters': entries, 'counts': carousel.counts(), 'paused': carousel.is_paused()},
                      sort_keys=True)


def command_key(arg):
    """The filter key in the one map argument that a wulf command carries, or None."""
    if isinstance(arg, dict):
        return arg.get('key')
    getter = getattr(arg, 'get', None)
    if callable(getter):
        try:
            return getter('key')
        except Exception:
            return None
    return None


def _on_toggle(*args):
    # A command handler runs inside the client's own dispatch, so nothing may leave it.
    try:
        key = command_key(args[0] if args else None)
        if key:
            carousel.toggle(str(key))
    except Exception:
        _logger.exception('Failed to toggle a filter')


def _on_reset(*args):
    try:
        carousel.clear()
    except Exception:
        _logger.exception('Failed to reset the filters')


def _get_model_class():
    if _model_class:
        return _model_class[0]
    from frameworks.wulf import ViewModel

    class _FiltersModel(ViewModel):
        """The state of the buttons and the commands of filters.js."""

        _STATE_INDEX = 0

        def __init__(self, payload):
            self._payload = payload
            # One property and two commands, which _initialize adds in this order.
            super(_FiltersModel, self).__init__(properties=1, commands=2)

        def _initialize(self):
            super(_FiltersModel, self)._initialize()
            # The state travels as JSON in one string property. The script renders it whole,
            # so a wulf array of nested models would buy nothing.
            self._addStringProperty('state', self._payload)
            self.onToggle = self._addCommand('onToggle')
            self.onToggle += _on_toggle
            self.onReset = self._addCommand('onReset')
            self.onReset += _on_reset

        def setState(self, payload):
            self._payload = payload
            self._setString(self._STATE_INDEX, payload)

    _model_class.append(_FiltersModel)
    return _FiltersModel


def _build_data_model():
    """The data model for one garage build. hangar_child calls this from the child's model."""
    payload = build_payload()
    _last_payload[0] = payload
    model = _get_model_class()(payload)
    _models.append(model)
    del _models[:-_MAX_LIVE_MODELS]
    _logger.info('Filter buttons attached (%d kept)', len(_models))
    return model


def _push():
    payload = build_payload()
    if payload == _last_payload[0]:
        return
    _last_payload[0] = payload
    for model in list(_models):
        try:
            model.setState(payload)
        except Exception:
            # A model of a garage that is gone. The next garage build drops it from the list.
            _logger.debug('Could not write to an old data model', exc_info=True)


def install(logger):
    """Give the random garage a child view that carries the buttons. Returns True on success."""
    if _installed:
        return True
    route = hangar_child.install(logger, _POS_ID, _INJECT_NAME, [_STYLE_URL], [_MODULE_URL],
                                 _DATA_PROPERTY, _build_data_model)
    if route is None:
        logger.warning('The garage child view could not be set up; the filter buttons are disabled')
        return False
    carousel.add_listener(_push)
    _installed.append(route)
    logger.info('Filter buttons installed (route %s)', route)
    return True


def uninstall(logger):
    del _installed[:]
    carousel.remove_listener(_push)
    hangar_child.uninstall(logger)
    del _models[:]
    _last_payload[0] = None
