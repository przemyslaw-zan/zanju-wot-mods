# -*- coding: utf-8 -*-
"""The end time of day in the WoT Plus tooltip of the lobby header.

The WoT Plus button opens a param tooltip: a `ParamTooltipView` of the type
`wot_plus_header_widget`, in the Gameface tooltips document. Its line "Extends on <date>" or
"Expires on <date>" has no time of day. wotplus_tooltip.js adds a line with the time below it.

The tooltip view gets a child view of the mod's own in `_onLoading`, as the lobby header does
(see hangar_child). The child carries the inject model, so net.openwg.gameface loads the script
into the tooltips document, and a data model with the time. The time comes from Python because
the premium tooltip formats its time there, with the regional time format of the client. Client
2.4.2.1 took the child on every load, and the script ran before the window got its size, so the
window grows to fit the line. See docs/reference/wot-plus-subscriptions.md.

Every step catches its own errors: a failure costs the line, not the tooltip.
"""
from __future__ import absolute_import, print_function, unicode_literals

from frameworks.wulf import ViewModel

from .. import config, hangar_child
from ..subscriptions import wot_plus_end_time

_MODULE_URL = 'coui://gui/gameface/mods/zanju_premiumtime/wotplus_tooltip.js'
_INJECT_NAME = 'zanju_pt_wotplus_tooltip'
_DATA_PROPERTY = 'zanjuPtWotPlusTooltip'
_TOOLTIP_TYPE = 'wot_plus_header_widget'
# The position of the child in the tooltip view: `ZPTW`.
_POS_ID = 0x5A505457


class _TooltipDataModel(ViewModel):
    """The data of wotplus_tooltip.js: the end time of day, or '' when no subscription runs."""

    def __init__(self, end_time):
        self._end_time = end_time
        # `properties` must match the number added below, or wulf drops the extras.
        super(_TooltipDataModel, self).__init__(properties=1, commands=0)

    def _initialize(self):
        super(_TooltipDataModel, self)._initialize()
        self._addStringProperty('endTime', self._end_time)


_state = {
    'factory': None,
    'patch': None,
    'reported': False,
}


def install(logger):
    """Patch the WoT Plus tooltip to carry the end time. Returns True when active."""
    if _state['patch'] is not None:
        return True
    try:
        from gui.impl.common.param_tooltip_view import ParamTooltipView
    except Exception:
        logger.exception('The client has no ParamTooltipView; the WoT Plus tooltip line is disabled')
        return False
    factory = hangar_child.make_factory(logger, _INJECT_NAME, [], [_MODULE_URL], _DATA_PROPERTY,
                                        lambda: _TooltipDataModel(wot_plus_end_time(logger)))
    if factory is None:
        return False
    _state['factory'] = factory

    defined_here = '_onLoading' in ParamTooltipView.__dict__
    original = ParamTooltipView._onLoading

    def _on_loading_with_child(self, *args, **kwargs):
        result = original(self, *args, **kwargs)
        # The switch is read on each opening, so a change in Mod Menu reaches the next tooltip.
        if getattr(self, '_tooltipType', None) == _TOOLTIP_TYPE and config.wot_plus_enabled():
            _attach(self, logger)
        return result

    ParamTooltipView._onLoading = _on_loading_with_child
    _state['patch'] = (ParamTooltipView, original, defined_here)
    logger.info('WoT Plus tooltip integration installed (%s)', _MODULE_URL)
    return True


def uninstall(logger):
    patch = _state['patch']
    _state['patch'] = None
    _state['factory'] = None
    if patch is None:
        return
    view_class, original, defined_here = patch
    try:
        if defined_here:
            view_class._onLoading = original
        else:
            del view_class._onLoading
    except Exception:
        logger.exception('Failed to restore ParamTooltipView._onLoading')


def _attach(view, logger):
    try:
        if view.getChildView(_POS_ID) is not None:
            return
        child = _state['factory']()
        if child is None:
            return
        view.setChildView(_POS_ID, child)
        if view.getChildView(_POS_ID) is not None:
            if not _state['reported']:
                _state['reported'] = True
                logger.info('WoT Plus tooltip: the tooltip took the child')
            return
        logger.warning('WoT Plus tooltip: the tooltip did not take the child at %s', hex(_POS_ID))
    except Exception:
        logger.exception('WoT Plus tooltip: failed to add the child')
