# -*- coding: utf-8 -*-
"""Tests of popups: the list state while the window is open, and the rule that makes a notification
unread."""
from __future__ import unicode_literals

import unittest

from zanju_an import popups


class FakeEvent(list):
    """Event.Event of the client: a list of listeners that ignores a second add and a missing
    remove."""

    def __iadd__(self, delegate):
        if delegate not in self:
            self.append(delegate)
        return self

    def __isub__(self, delegate):
        if delegate in self:
            self.remove(delegate)
        return self

    def __call__(self, *args):
        for delegate in self[:]:
            delegate(*args)


class FakeModel(object):

    def __init__(self, state=popups.POPUPS_STATE):
        self.state = state
        self.changes = []
        self.counted = []
        self.onNotificationReceived = FakeEvent()
        self.onNotificationUpdated = FakeEvent()

    def getDisplayState(self):
        return self.state

    def setListDisplayState(self):
        self.state = popups.LIST_STATE
        self.changes.append('list')

    def setPopupsDisplayState(self):
        self.state = popups.POPUPS_STATE
        self.changes.append('popups')

    def incrementNotifiedMessagesCount(self, *info):
        self.counted.append(info)


class FakeNotification(object):

    def __init__(self, group='info', priority='medium', notify=True, alert=False, entity_id=7):
        self.group, self.priority, self.notify, self.alert, self.entity_id = group, priority, notify, alert, entity_id

    def getGroup(self):
        return self.group

    def getPriorityLevel(self):
        return self.priority

    def isNotify(self):
        return self.notify

    def isAlert(self):
        return self.alert

    def getCounterInfo(self):
        return (self.group, 1, self.entity_id, False)


class FakeLogger(object):

    def __init__(self):
        self.lines = []

    def info(self, text, *args):
        self.lines.append(text % args)


def make_holder(native=None, alerts=None):
    native = native if native is not None else [False]
    alerts = alerts if alerts is not None else []
    holder = popups.Holder(FakeLogger(), lambda what, function, *args: function(*args), lambda: native[0],
                           alerts.append)
    return holder, native, alerts


class RuleTest(unittest.TestCase):

    def test_a_pop_up_makes_only_the_info_group_read(self):
        # The bell counts only the low priority of the info group, because only that priority shows
        # no pop-up. Invitations and offers stay unread after their pop-up.
        self.assertTrue(popups.read_after_popup(FakeNotification('info', 'medium')))
        self.assertTrue(popups.read_after_popup(FakeNotification('info', 'high')))
        self.assertFalse(popups.read_after_popup(FakeNotification('info', 'low')))
        self.assertFalse(popups.read_after_popup(FakeNotification('invite', 'medium')))
        self.assertFalse(popups.read_after_popup(FakeNotification('offer', 'high')))

    def test_an_alert_makes_the_info_group_read(self):
        self.assertTrue(popups.read_after_alert(FakeNotification('info', 'low')))
        self.assertFalse(popups.read_after_alert(FakeNotification('invite')))

    def test_the_routine_after_a_battle_is_always_read(self):
        # A success of the automatic repair or resupply. A failure stays as it is.
        self.assertTrue(popups.always_read('autoMaintenance', 'RepairSysMessage'))
        self.assertTrue(popups.always_read('autoMaintenance', 'PurchaseForCreditsSysMessage'))
        self.assertTrue(popups.always_read('autoMaintenance', 'PurchaseForGoldSysMessage'))
        self.assertFalse(popups.always_read('autoMaintenance', 'ErrorSysMessage'))
        self.assertFalse(popups.always_read('autoMaintenance', 'WarningSysMessage'))
        self.assertFalse(popups.always_read('autoMaintenance', None))
        # A purchase of the player is not a routine.
        self.assertFalse(popups.always_read('client:PurchaseForCredits', 'PurchaseForCreditsSysMessage'))

    def test_a_notification_without_notify_is_never_unread(self):
        self.assertTrue(popups.counts(FakeNotification(notify=True)))
        self.assertFalse(popups.counts(FakeNotification(notify=False)))
        # A notification that cannot tell counts, as before the rule.
        self.assertTrue(popups.counts(object()))


class HolderTest(unittest.TestCase):

    def test_the_window_hides_the_pop_ups_while_it_is_open(self):
        holder, _, _ = make_holder()
        model = FakeModel()
        holder.open(model)
        self.assertEqual(popups.LIST_STATE, model.state)
        self.assertEqual(1, len(model.onNotificationReceived))
        holder.close(model)
        self.assertEqual(['list', 'popups'], model.changes)
        self.assertEqual(0, len(model.onNotificationReceived))
        self.assertEqual(0, len(model.onNotificationUpdated))
        self.assertEqual(['Native pop-ups hidden while the notification window is open', 'Native pop-ups shown again'],
                         holder.logger.lines)

    def test_the_open_native_list_keeps_its_state(self):
        # The native list holds the list state and puts the pop-up state back when it closes.
        holder, native, _ = make_holder([True])
        model = FakeModel(popups.LIST_STATE)
        holder.open(model)
        holder.close(model)
        self.assertEqual([], model.changes)
        self.assertEqual(popups.LIST_STATE, model.state)

    def test_the_window_takes_the_state_back_after_the_native_list(self):
        holder, native, _ = make_holder()
        model = FakeModel()
        holder.open(model)
        model.setPopupsDisplayState()
        holder.native_closed(model)
        self.assertEqual(popups.LIST_STATE, model.state)
        self.assertEqual(1, len(model.onNotificationReceived))
        # A closed window does not.
        holder.close(model)
        model.changes = []
        holder.native_closed(model)
        self.assertEqual([], model.changes)

    def test_a_new_notification_counts_for_the_bell_and_an_alert_shows(self):
        holder, native, alerts = make_holder()
        model = FakeModel()
        holder.open(model)
        model.onNotificationReceived(FakeNotification(entity_id=1))
        model.onNotificationReceived(FakeNotification(notify=False, entity_id=2))
        alert = FakeNotification(alert=True, entity_id=3)
        model.onNotificationReceived(alert)
        self.assertEqual([('info', 1, 1, False), ('info', 1, 3, False)], model.counted)
        self.assertEqual([alert], alerts)
        # A change of state counts again, as in the native list. Another update does not.
        model.onNotificationUpdated(FakeNotification(entity_id=4), True)
        model.onNotificationUpdated(FakeNotification(entity_id=5), False)
        self.assertEqual(('info', 1, 4, False), model.counted[-1])
        self.assertEqual(3, len(model.counted))

    def test_the_native_list_does_its_own_jobs(self):
        holder, native, alerts = make_holder()
        model = FakeModel()
        holder.open(model)
        native[0] = True
        model.onNotificationReceived(FakeNotification(alert=True))
        self.assertEqual([], model.counted)
        self.assertEqual([], alerts)

    def test_a_new_model_gets_the_listeners(self):
        # The client builds a new model after each battle.
        holder, _, _ = make_holder()
        old, new = FakeModel(), FakeModel()
        holder.open(old)
        holder.close(None)
        self.assertEqual(0, len(old.onNotificationReceived))
        holder.open(new)
        self.assertEqual(1, len(new.onNotificationReceived))
        self.assertIs(new, holder.held_model())
