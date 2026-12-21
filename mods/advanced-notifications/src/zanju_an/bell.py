# -*- coding: utf-8 -*-
"""The bell of the client in the garage footer: its press, its count and its tooltip.

The footer is a Gameface document of the client (LobbyFooter), and its script asks Python for each of
the three. Thus the mod changes them without a script of its own, and it needs no
net.openwg.gameface. Confirmed in the game on client 2.4.2.2, on 20 December 2026:

* A press asks the footer for the popover `notificationsList` (ViewImpl.createPopOver). The mod opens
  its window instead. With Ctrl down, the client opens the native list as before.
* The mouse over the bell asks the footer for a tooltip, and gives the two texts of the client with
  the request (ViewImpl.createToolTip). The client makes the tooltip from these texts, so the mod
  gives it others.
* The count is a property of a model (NotificationsCenterPresenter). The bell counts with other rules
  than the window, so the mod puts the count of the window there.

Every client import stays inside a function, so the tests can import this module outside the game.
"""
from __future__ import absolute_import

import weakref

from . import text

_POPOVER = u'notificationsList'
# The header of the tooltip of the bell: "Notification Center" in the language of the client.
_NATIVE_HEADER = '#tooltips:loby_messenger/service_button/header'


def is_press(event):
    """True for the request for a popover that a press on the bell makes."""
    return text.to_unicode(event.getArgument('popoverId')) == _POPOVER


def own_tooltip(event, header, body):
    """The request for a tooltip with the texts of the mod, if it comes from the bell. Any other
    request stays as it is."""
    from gui.impl.pub import SimpleToolTipWindow
    from helpers import i18n
    # The client also accepts the number of a text, and makeString gives the text of both.
    wanted = text.to_unicode(SimpleToolTipWindow.makeString(event.getArgument('header', '')))
    if not wanted or wanted != text.to_unicode(i18n.makeString(_NATIVE_HEADER)):
        return event
    return _Request(event, header, body)


class _Request(object):
    """A request of the client for a tooltip (ViewEvent), with other texts."""

    def __init__(self, event, header, body):
        self._event = event
        self._texts = {'header': header, 'body': body}

    def __getattr__(self, name):
        return getattr(self._event, name)

    def getArgument(self, name, default=None):
        return self._texts.get(name, default)


class Count(object):
    """The count of the window on the bell. The client makes a new bell each time the garage opens."""

    def __init__(self):
        self.number = 0
        self._bells = []

    def attach(self, bell):
        """The client updates the count of a bell (NotificationsCenterPresenter)."""
        if not any(reference() is bell for reference in self._bells):
            self._bells.append(weakref.ref(bell))
        bell.viewModel.setNewNotificationsCount(self.number)
        return True

    def set(self, number):
        if number == self.number:
            return
        self.number = number
        for reference in list(self._bells):
            try:
                reference().viewModel.setNewNotificationsCount(number)
            except Exception:
                # The client destroyed this bell with its footer.
                self._bells.remove(reference)
