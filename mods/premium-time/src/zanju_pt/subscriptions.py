# -*- coding: utf-8 -*-
"""Current subscription end times, read from the running client.

The Premium Account end time comes from the account stats cache, the same fields the game's
own header presenter uses. The WoT Plus end time comes from the WoT Plus controller, which
also feeds the game's header button and tooltip. Each reader hands the rule in
`formatting.running_expiry` the values it needs.

Every client import happens lazily inside a try/except, so the reader degrades to '' rather
than breaking the tooltip it feeds: outside the game (tests), before the client is ready, or
on a client version that moved the API. Keeping it here rather than next to the code that
hooks the game also keeps this module importable on its own.

See docs/reference/wot-plus-subscriptions.md for the WoT Plus data model.
"""
from __future__ import print_function, unicode_literals

from .formatting import end_text_if_running, end_time_if_running, server_now


def premium_ends_on(logger):
    """'<date> <time> UTC+X' end time for the active Premium Account, or ''."""
    try:
        from helpers import dependency
        from skeletons.gui.shared import IItemsCache
        stats = dependency.instance(IItemsCache).items.stats
        if not stats.isPremium:
            return ''
        expiry = stats.activePremiumExpiryTime
    except Exception:
        logger.exception('Failed to read premium account expiry time')
        return ''
    return end_text_if_running(expiry, server_now())


def wot_plus_end_time(logger):
    """'<time> UTC+X' end time of a running WoT Plus subscription, or ''.

    An Active subscription renews at its end time, and a Cancelled one ends then. Both run
    until that time, and the game's tooltip shows the date for both.
    """
    try:
        from helpers import dependency
        from renewable_subscription_common.settings_constants import WotPlusState
        from skeletons.gui.game_control import IWotPlusController
        controller = dependency.instance(IWotPlusController)
        is_active = controller.getState() in (WotPlusState.ACTIVE, WotPlusState.CANCELLED)
        expiry = controller.getExpiryTime()
    except Exception:
        logger.exception('Failed to read the WoT Plus end time')
        return ''
    return end_time_if_running(expiry, server_now(), is_active)
