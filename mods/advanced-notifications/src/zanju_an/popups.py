# -*- coding: utf-8 -*-
"""The native pop-ups while the window is open, and the rule that makes a notification unread.

The native list hides the pop-ups while it is open. It puts the model of the client in the list
state (NotificationsModel.setListDisplayState). The pop-up viewer then removes the pop-ups on the
screen and drops its queue. It shows no new pop-up and counts nothing until the model is in the
pop-up state again (NotificationPopUpViewer.__displayStateChangeHandler and
__onNotificationReceived).

The window of the mod uses the same state (Holder). While the window holds it, the mod does the two
jobs of the native list that the viewer stops. It shows each alert, and it adds each new
notification to the count of the bell (NotificationListView.__onNotificationReceived). The native
list does not show these notifications, thus the bell counts them.

The count of the bell treats a notification of the info group as read when the client shows it as a
pop-up or as an alert. Thus only the low priority counts there, because it shows no pop-up
(NotificationPopUpViewer.__incrementOrDecrementNotifiedMessagesCount). Invitations and offers count
also after their pop-up. A notification that the client does not mark to notify (isNotify) never
counts.

The player chose the same rule for the window of the mod on 17 December 2026 (counts,
read_after_popup and read_after_alert). The condition was that the window hides the pop-ups, as the
native list does. The client forgets its count when the garage closes for a battle. The mod keeps
its read state for the session.

Every client call stays inside a function, so the tests can import this module outside the game.
"""
from __future__ import absolute_import

import re
import weakref

# NotificationGroup and NotificationPriorityLevel of gui/shared/notifications.py, and
# NOTIFICATION_STATE of notification/settings.py.
INFO_GROUP = 'info'
LOW_PRIORITY = 'low'
POPUPS_STATE = 0
LIST_STATE = 1

# The automatic repair and resupply after a battle (AutoMaintenanceFormatter). A success has the
# template of the repair or of a purchase, with the low priority. A failure has the template of an
# error or of a warning.
_ROUTINE_SOURCE = 'autoMaintenance'
_ROUTINE_TEMPLATES = re.compile(r'^(RepairSysMessage|PurchaseFor\w+SysMessage)$')


def counts(notification):
    """True when the notification can be unread: the client marks it to notify. True also when the
    notification cannot tell, as before this rule."""
    method = getattr(notification, 'isNotify', None)
    if not callable(method):
        return True
    try:
        return bool(method())
    except Exception:
        return True


def always_read(source, template):
    """True for a notification that is never unread: a success of the automatic repair or
    resupply after a battle. The resupply holds the ammunition, the consumables, the directives
    and the rent of a style. The player chose this on 17 December 2026."""
    return source == _ROUTINE_SOURCE and bool(_ROUTINE_TEMPLATES.match(template or ''))


def read_after_popup(notification):
    """True when the pop-up of a notification makes it read. The pop-up viewer shows no pop-up for
    the low priority (NotificationPopUpViewer.__sendMessageForDisplay)."""
    return _call(notification, 'getGroup') == INFO_GROUP and _call(notification, 'getPriorityLevel') != LOW_PRIORITY


def read_after_alert(notification):
    """True when the alert of a notification makes it read: a notification of the info group."""
    return _call(notification, 'getGroup') == INFO_GROUP


class Holder(object):
    """Keeps the model of the client in the list state while the window is open.

    `native_open()` says whether the native list is open. That list then holds the state and does
    its own jobs. `show_alert(notification)` shows an alert. `guard(what, function, *args)` runs a
    function and stops each exception: an exception in a listener of a client event goes back to
    the client (Event.__call__).
    """

    def __init__(self, logger, guard, native_open, show_alert):
        self.logger = logger
        self.guard = guard
        self.native_open = native_open
        self.show_alert = show_alert
        self.wanted = False
        self.model = None
        self.received = lambda notification: self.guard('new notification', self.on_received, notification)
        self.updated = lambda notification, changed: self.guard('notification update', self.on_updated,
                                                                notification, changed)

    def open(self, model):
        """The window opened."""
        self.wanted = True
        self._take(model)

    def close(self, model):
        """The window closed. The pop-ups come back, unless the native list is open now."""
        self.wanted = False
        self._unsubscribe()
        if model is None or self.native_open():
            return
        if model.getDisplayState() == LIST_STATE:
            model.setPopupsDisplayState()
            self.logger.info('Native pop-ups shown again')

    def native_closed(self, model):
        """The native list closed and put the model in the pop-up state. An open window takes the
        list state back."""
        if self.wanted:
            self._take(model)

    def held_model(self):
        return self.model() if self.model is not None else None

    def on_received(self, notification):
        model = self.held_model()
        if model is None or self.native_open():
            return
        if _call(notification, 'isAlert'):
            self.show_alert(notification)
        if counts(notification):
            model.incrementNotifiedMessagesCount(*notification.getCounterInfo())

    def on_updated(self, notification, is_state_changed):
        model = self.held_model()
        if model is None or self.native_open():
            return
        if is_state_changed and counts(notification):
            model.incrementNotifiedMessagesCount(*notification.getCounterInfo())

    def _take(self, model):
        if model is None:
            return
        if model.getDisplayState() != LIST_STATE:
            model.setListDisplayState()
            self.logger.info('Native pop-ups hidden while the notification window is open')
        if self.held_model() is not model:
            self._unsubscribe()
            model.onNotificationReceived += self.received
            model.onNotificationUpdated += self.updated
            self.model = weakref.ref(model)

    def _unsubscribe(self):
        model = self.held_model()
        self.model = None
        if model is None:
            return
        model.onNotificationReceived -= self.received
        model.onNotificationUpdated -= self.updated


def _call(obj, name):
    method = getattr(obj, name, None)
    try:
        return method() if callable(method) else None
    except Exception:
        return None
