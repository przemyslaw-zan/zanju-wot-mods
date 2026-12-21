# -*- coding: utf-8 -*-
"""Tests of sources: the time in the corner of a notification."""
from __future__ import unicode_literals

import time
import unittest

from zanju_an import sources


def local(*fields):
    return time.mktime(tuple(fields) + (0, 0, -1))


class LinkTest(unittest.TestCase):

    def test_a_link_keeps_its_page_and_hides_the_player(self):
        # The log must not hold the ID of the account or a key.
        self.assertEqual('tour.example.eu/player/#/mission',
                         sources.link_path('https://tour.example.eu/player/512345678/mission/?token=abc#top'))
        self.assertEqual('example.eu/wot/2026', sources.link_path('http://example.eu/wot/2026'))
        self.assertEqual('', sources.link_path(None))


class FormatTimeTest(unittest.TestCase):

    def test_a_time_of_today_has_seconds(self):
        now = local(2026, 12, 15, 18, 36, 12)
        self.assertEqual('18:36:12', sources.format_time(now, now))
        self.assertEqual('08:05:09', sources.format_time(local(2026, 12, 15, 8, 5, 9), now))

    def test_a_time_of_another_day_has_the_date(self):
        now = local(2026, 12, 15, 18, 0, 0)
        self.assertEqual('13.12 08:05:09', sources.format_time(local(2026, 12, 13, 8, 5, 9), now))

    def test_no_time(self):
        for value in (0, -5, None, 'soon'):
            self.assertEqual('', sources.format_time(value, 100.0))


class FakeItem(object):

    def __init__(self, type_id, entity_id):
        self._type_id, self._entity_id = type_id, entity_id

    def getType(self):
        return self._type_id

    def getID(self):
        return self._entity_id


class OriginTest(unittest.TestCase):

    def test_a_message_has_the_sender_of_its_push(self):
        records = sources.Sources()
        records.on_origin(('m', 7), {'by': 'gui.game_control.trade.TradeInController.update', 'mod': None})
        records.on_origin(('n', 1, 7), {'by': 'notification.listeners.ServiceChannelListener.add', 'mod': None})
        found = records.origin_of(FakeItem(1, 7), True)
        self.assertEqual('gui.game_control.trade.TradeInController.update', found['by'])

    def test_a_notification_has_the_sender_of_its_add(self):
        records = sources.Sources()
        records.on_origin(('n', 13, 0), {'by': 'notification.listeners.RecruitReminderListener.notify', 'mod': None})
        self.assertEqual('notification.listeners.RecruitReminderListener.notify',
                         records.origin_of(FakeItem(13, 0), False)['by'])
        # A message that a mod added to the model itself has no push.
        records.on_origin(('n', 1, 900), {'by': 'gui.mods.mod_x.add', 'mod': {'id': 'x'}})
        self.assertEqual('x', records.origin_of(FakeItem(1, 900), True)['mod']['id'])

    def test_the_first_sender_stays(self):
        records = sources.Sources()
        records.on_origin(('m', 7), {'by': 'first'})
        records.on_origin(('m', 7), {'by': 'history'})
        records.on_origin(('m', 8), None)
        self.assertEqual('first', records.origin_of(FakeItem(1, 7), True)['by'])
        self.assertIsNone(records.origin_of(FakeItem(1, 8), True))


class FakeRaw(object):

    def __init__(self, type_id):
        self.type = type_id
        self.createdAt = None


class RawPairingTest(unittest.TestCase):

    def test_a_server_message_without_linked_settings_gets_the_type_of_the_raw_message(self):
        # The subformatters of token quests make the settings from other data (WoT Plus attendance).
        records = sources.Sources()
        records.on_message(5, {}, object(), FakeRaw(47))
        self.assertEqual('type 47', records.messages[5]['source'])

    def test_linked_settings_win(self):
        records = sources.Sources()
        settings = object()
        records.settings.put(settings, {'source': 'battleResults'})
        records.on_message(6, {}, settings, FakeRaw(47))
        self.assertEqual('battleResults', records.messages[6]['source'])


class FakeRawWithData(object):

    def __init__(self, type_id, data):
        self.type = type_id
        self.createdAt = None
        self.data = data


class FactsTest(unittest.TestCase):

    def test_a_currency_update_gives_the_sign_of_its_amount(self):
        self.assertEqual({'sign': 1}, sources.facts_of('currencyUpdate', {'amount_delta': 7, 'currency_name': 'gold'}))
        self.assertEqual({'sign': -1}, sources.facts_of('currencyUpdate', {'amount_delta': -10}))
        self.assertEqual({'sign': 0}, sources.facts_of('currencyUpdate', {}))

    def test_a_battle_result_gives_its_battle_its_result_and_its_mode(self):
        data = {'arenaUniqueID': 1234567890123456789, 'isWinner': True, 'guiType': 1, 'bonusType': 1, 'xp': 900,
                'vehTypeCompDescr': 'binary'}
        self.assertEqual({'au': 1234567890123456789, 'win': 1, 'gui': 1, 'bonus': 1},
                         sources.facts_of('battleResults', data))
        self.assertEqual({'au': 5}, sources.facts_of('grinchBattleResults', {'arenaUniqueID': 5, 'guiType': 'event'}))

    def test_an_invoice_and_a_retraining_order_have_the_sign_of_their_amount(self):
        # 500 gold taken away, and the delivery of 18 December 2026.
        self.assertEqual({'sign': -1}, sources.facts_of('invoiceReceived', {'assetType': 1, 'amount': -500}))
        self.assertEqual({'sign': 1}, sources.facts_of('invoiceReceived', {'assetType': 10, 'amount': 1}))
        self.assertEqual({'sign': 0}, sources.facts_of('invoiceReceived', {'assetType': 4, 'data': {}}))
        self.assertEqual({'sign': -1}, sources.facts_of('recertificationFinancial', {'operationType': 'buy'}))
        self.assertEqual({'sign': 1}, sources.facts_of('recertificationFinancial', {'operationType': 'sell'}))

    def test_other_data_gives_no_facts(self):
        self.assertEqual({}, sources.facts_of('goodieRemoved', {'amount': 1}))
        self.assertEqual({}, sources.facts_of('battleResults', None))
        self.assertEqual({}, sources.facts_of(None, {'amount_delta': 1}))

    def test_a_message_keeps_the_facts_of_its_raw_message_when_the_types_agree(self):
        original = sources.sys_type_name
        sources.sys_type_name = lambda index: {13: 'currencyUpdate', 2: 'battleResults'}.get(index)
        try:
            records = sources.Sources()
            records.on_message(5, {}, object(), FakeRawWithData(13, {'amount_delta': -3}))
            self.assertEqual({'sign': -1}, records.facts_of_item(FakeItem(1, 5), True))
            # A raw message of another type is not the raw message of this one.
            settings = object()
            records.settings.put(settings, {'source': 'battleResults'})
            records.on_message(6, {}, settings, FakeRawWithData(13, {'amount_delta': 3}))
            self.assertEqual({}, records.facts_of_item(FakeItem(1, 6), True))
            self.assertEqual({}, records.facts_of_item(FakeItem(13, 0), False))
        finally:
            sources.sys_type_name = original

    def test_the_raw_message_of_the_settings_wins_over_the_last_raw_message(self):
        # A repair waits for the items, and the raw message of a resupply comes in meanwhile.
        original = sources.sys_type_name
        sources.sys_type_name = lambda index: {10: 'autoMaintenance', 13: 'currencyUpdate'}.get(index)
        try:
            records = sources.Sources()
            settings = object()
            repair = FakeRawWithData(13, {'amount_delta': 5})
            records.on_server_settings(settings, repair)
            last = FakeRawWithData(13, {'amount_delta': -5})
            self.assertIs(repair, records.on_message(7, {}, settings, last))
            self.assertEqual({'sign': 1}, records.facts_of_item(FakeItem(1, 7), True))
            self.assertNotIn('raw', records.messages[7])
            # Without linked settings, the last raw message serves when its type fits.
            self.assertIs(last, records.on_message(8, {}, object(), last))
            self.assertIsNone(records.on_message(8, {}, object(), last))
            # Only the type of the first message is sure.
            self.assertEqual([False, True], [records.is_inferred(FakeItem(1, number), True) for number in (7, 8)])
        finally:
            sources.sys_type_name = original
