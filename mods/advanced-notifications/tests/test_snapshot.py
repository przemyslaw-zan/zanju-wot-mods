# -*- coding: utf-8 -*-
"""Tests of snapshot: the notifications of the client model as the payload of the window."""
from __future__ import unicode_literals

import time
import unittest

from zanju_an import snapshot
from zanju_an.sources import Sources


class FakeItem(object):

    def __init__(self, type_id, entity_id, message, group='info', priority='medium', pinned=False, popup=False):
        self._type_id, self._entity_id, self._message = type_id, entity_id, message
        self._group, self._priority, self._pinned, self._popup = group, priority, pinned, popup

    def getType(self):
        return self._type_id

    def getID(self):
        return self._entity_id

    def getGroup(self):
        return self._group

    def getPriorityLevel(self):
        return self._priority

    def isPinned(self):
        return self._pinned

    def onlyPopUp(self):
        return self._popup

    def getListVO(self):
        return {'typeID': self._type_id, 'entityID': self._entity_id, 'message': dict(self._message)}


class FakeCollection(object):

    def __init__(self, items):
        self.items = items

    def getListIterator(self):
        return iter(self.items)


class FakeModel(object):

    def __init__(self, items):
        self.collection = FakeCollection(items)


class ItemTest(unittest.TestCase):

    def test_an_item_has_its_key_its_tab_its_time_and_its_text(self):
        item = FakeItem(1, 86, {'message': '<font>Victory!</font><br/>Battle: Abbey', 'type': 'battleResult',
                                'savedData': 1234567890123})
        sources = Sources()
        sources.messages[86] = {'template': 'battleVictoryResult', 'source': 'battleResults', 'arrived': 100.0}
        found = snapshot.build(FakeModel([item]), sources, {1: 'MESSAGE'}, 100.0, None)
        self.assertEqual(1, len(found))
        self.assertEqual(('1:86', 'info', 'battleResult', 'Victory! Battle: Abbey', 'battles', '1234567890123'),
                         tuple(found[0][name] for name in ('k', 'g', 'st', 'tx', 'c', 'au')))
        self.assertEqual(['MESSAGE', 'battleResults', 'battleVictoryResult', 'standard', '', '', '', ''],
                         found[0]['cl'])
        self.assertEqual(snapshot.format_time(100.0, 100.0), found[0]['tm'])

    def test_the_sender_of_a_free_text_gives_its_tab(self):
        sources = Sources()
        sources.events = frozenset(['grinch_progression'])
        sources.messages[7] = {'template': 'InformationHeaderSysMessage', 'source': 'client:InformationHeader'}
        sources.messages[8] = dict(sources.messages[7])
        reward = {'by': 'grinch_progression.x.OpenStepForChapter._successHandler', 'mod': None,
                  'names': ['grinch_progression.notification.board.rewardClaim.header']}
        sources.on_origin(('m', 7), reward)
        sources.on_origin(('m', 8), {'by': 'grinch_progression.x.Board.show', 'key': '#grinch_progression:board/rules'})
        items = [FakeItem(1, 7, {'message': 'Reward claimed<br/>Bonds added: 250'}),
                 FakeItem(1, 8, {'message': 'Rules'})]
        found = snapshot.build(FakeModel(items), sources, {1: 'MESSAGE'}, 0, None)
        self.assertEqual([('earnings', 'words'), ('special', 'words')], [(item['c'], item['ru']) for item in found])
        self.assertEqual(['grinch_progression.notification.board.rewardClaim.header',
                          '#grinch_progression:board/rules'], [item['cl'][-1] for item in found])

    def test_the_push_call_names_the_type_of_a_client_message(self):
        # The settings of the trophy of 18 December 2026 had no type, so its label was client:None.
        sources = Sources()
        sources.messages[9] = {'template': 'achievementEarningSingle', 'source': 'client:None'}
        sender = 'gui.game_control.achievements_earning_controller.NotificationCommand.execute'
        sources.on_origin(('m', 9), {'by': sender, 'kind': 'ACHIEVEMENTS20_EARNING_SM_TYPE'})
        model = FakeModel([FakeItem(1, 9, {'message': 'Trophy earned'})])
        found = snapshot.build(model, sources, {1: 'MESSAGE'}, 0, None)
        self.assertEqual(('client:ACHIEVEMENTS20_EARNING_SM_TYPE', 'earnings', 'flag'),
                         (found[0]['cl'][1], found[0]['c'], found[0]['ru']))

    def test_an_item_that_fails_stays_out_and_a_pop_up_is_not_in_the_list(self):
        class Broken(FakeItem):
            def getListVO(self):
                raise ValueError('the client changed')
        failed = []
        items = [Broken(1, 1, {}), FakeItem(1, 2, {}, popup=True), FakeItem(1, 3, {})]
        found = snapshot.build(FakeModel(items), Sources(), {}, 0, failed.append)
        self.assertEqual(['1:3'], [item['k'] for item in found])
        self.assertEqual([items[0]], failed)

    def test_the_renderer_names_the_layout(self):
        self.assertEqual(('standard', ''), snapshot.renderer_of({}))
        self.assertEqual(('flash', 'PM3Quest'), snapshot.renderer_of({'linkage': 'PM3Quest'}))
        message = {'linkage': 'GamefaceNotification', 'gfViewName': 'SeniorityAwardsTokens'}
        self.assertEqual(('gameface', 'SeniorityAwardsTokens'), snapshot.renderer_of(message))

    def test_the_time_is_the_arrival_and_falls_back(self):
        battle = time.mktime((2026, 12, 16, 18, 36, 12, 0, 0, -1))
        arrived = time.mktime((2026, 12, 16, 18, 44, 2, 0, 0, -1))
        self.assertEqual(arrived, snapshot.time_of({'timestamp': battle}, 50, arrived))
        self.assertEqual(battle, snapshot.time_of({'timestamp': battle}, 50, None))
        self.assertEqual(50, snapshot.time_of({}, 50, None))
        self.assertEqual(0, snapshot.time_of({}, None, None))

    def test_the_battle_of_a_result(self):
        self.assertEqual('1234567890123', snapshot.battle_id(1234567890123, None))
        self.assertEqual('77', snapshot.battle_id(None, {'au': 77}))
        self.assertEqual('', snapshot.battle_id(True, None))


class OutlineTest(unittest.TestCase):

    def test_the_outline_shows_the_shape_of_the_data(self):
        data = {'credits': 100, 'vehicles': [{'a': {'b': {'c': 1}}}, 2], 'blob': b'\xff\xfe', 'long': 'x' * 100}
        found = snapshot.outline(data)
        self.assertEqual(100, found['credits'])
        self.assertEqual([{'a': '{1 keys}'}, '2 items'], found['vehicles'])
        self.assertEqual('x' * 80 + '...', found['long'])
        self.assertIn('xff', found['blob'])
        self.assertEqual('{"a...', snapshot.summary({'a': 1}, 3))


class FakeWebItem(FakeItem):
    pass


class ReceiptTest(unittest.TestCase):

    def setUp(self):
        # The link comes from the store of the client, which the tests do not have.
        self._web_link = snapshot.web_link
        snapshot.web_link = lambda item: 'wgcg.example/supply'

    def tearDown(self):
        snapshot.web_link = self._web_link

    def test_a_title_of_a_receipt_makes_a_receipt(self):
        self.assertTrue(snapshot.is_receipt(['Receipt', 'Date: 17/12/2026']))
        self.assertFalse(snapshot.is_receipt(['Congratulations!']))
        self.assertFalse(snapshot.is_receipt([]))

    def test_a_web_notification_gets_its_link_and_its_tab(self):
        items = [FakeWebItem(4, 229613449796653940, {'message': '<font size="15">Receipt</font><br/>Date: 17/12/2026'}),
                 FakeWebItem(4, 229613449796653941, {'message': 'Congratulations! You have completed a Tour mission.'}),
                 FakeWebItem(4, 229613449796653942, {'message': 'Clan news'})]
        payload = snapshot.build(FakeModel(items), Sources(), {4: 'WGNC_POP_UP'}, 0, None)
        self.assertEqual('wgnc:wgcg.example/supply', payload[0]['cl'][1])
        # The title of a receipt and the text about a Tour mission tell more than the type.
        self.assertEqual([('earnings', 'name'), ('earnings', 'words'), ('system', 'flag')],
                         [(entry['c'], entry['ru']) for entry in payload])

    def test_a_link_that_the_mod_cannot_read_leaves_the_notification_in_the_list(self):
        def broken(item):
            raise AttributeError('the client changed')
        snapshot.web_link = broken
        items = [FakeWebItem(4, 7, {'message': 'Clan news'})]
        payload = snapshot.build(FakeModel(items), Sources(), {4: 'WGNC_POP_UP'}, 0, None)
        self.assertEqual(['wgnc:', 'system'], [payload[0]['cl'][1], payload[0]['c']])


class FakeQuietItem(FakeItem):

    def isNotify(self):
        return False


class UnreadRuleTest(unittest.TestCase):

    def test_a_notification_that_the_client_does_not_count_is_never_unread(self):
        items = [FakeItem(1, 5, {'message': 'Repair'}), FakeQuietItem(17, 1, {'message': 'Recruits'})]
        payload = snapshot.build(FakeModel(items), Sources(), {1: 'MESSAGE'}, 0, None)
        self.assertEqual([None, 1], [entry.get('q') for entry in payload])
        self.assertEqual(['1:5', '17:1'], [entry['k'] for entry in payload])
        self.assertEqual('17:1', snapshot.key_of(items[1]))

    def test_the_routine_after_a_battle_is_never_unread(self):
        item = FakeItem(1, 5, {'message': 'Repair'})
        self.assertTrue(snapshot.never_unread(item, 'autoMaintenance', 'RepairSysMessage'))
        self.assertFalse(snapshot.never_unread(item, 'autoMaintenance', 'ErrorSysMessage'))
        self.assertTrue(snapshot.never_unread(FakeQuietItem(1, 6, {}), 'battleResults', 'battleVictoryResult'))
        self.assertFalse(snapshot.never_unread(item, 'battleResults', 'battleVictoryResult'))
