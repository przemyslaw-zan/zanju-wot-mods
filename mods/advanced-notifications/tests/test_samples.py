# -*- coding: utf-8 -*-
"""Tests of samples: the custom cards of the client for a comparison."""
from __future__ import unicode_literals

import sys
import types
import unittest

from zanju_an import samples


class FakeTemplates(object):

    def format(self, template, ctx=None, data=None, bgIconSource=None):
        if template == 'achievementEditing':
            raise KeyError('the client changed')
        return {'message': template, 'linkageData': data['linkageData'], 'bgIcon': bgIconSource,
                'buttonsLayout': [{'type': 'submit', 'action': 'claimRewardPostProgress', 'label': 'Claim'}]}


class FakeDecorator(object):

    def __init__(self, entity_id, entity, settings, model):
        self.entity_id, self.entity, self.settings = entity_id, entity, settings


class FakeModel(object):

    def __init__(self):
        self.items = {}

    def getNotification(self, type_id, entity_id):
        return self.items.get((type_id, entity_id))

    def addNotification(self, item):
        self.items[(1, item.entity_id)] = item

    def removeNotification(self, type_id, entity_id):
        del self.items[(type_id, entity_id)]


class SamplesTest(unittest.TestCase):

    def setUp(self):
        self._modules = dict(sys.modules)
        for name in ('gui', 'gui.shared', 'gui.shared.notifications', 'messenger', 'notification',
                     'notification.decorators'):
            sys.modules[name] = types.ModuleType(str(name))
        notifications = sys.modules['gui.shared.notifications']
        notifications.NotificationGroup = types.ModuleType(str('group'))
        notifications.NotificationGroup.INFO = 'info'
        notifications.NotificationPriorityLevel = types.ModuleType(str('priority'))
        notifications.NotificationPriorityLevel.LOW = 'low'
        notifications.NotificationGuiSettings = lambda **fields: fields
        sys.modules['messenger'].g_settings = types.ModuleType(str('settings'))
        sys.modules['messenger'].g_settings.msgTemplates = FakeTemplates()
        sys.modules['notification.decorators'].MessageDecorator = FakeDecorator

    def tearDown(self):
        sys.modules.clear()
        sys.modules.update(self._modules)

    def test_the_samples_go_in_quietly_and_their_buttons_do_nothing(self):
        model, stamped, failed = FakeModel(), [], []
        count = samples.add(model, 1000, lambda type_id, entity_id: stamped.append(entity_id), failed.append)
        # A template that fails leaves the others in.
        self.assertEqual(['achievementEditing'], failed)
        self.assertEqual(len(samples.samples_of(1000)) - 1, count)
        self.assertEqual(count, len(model.items))
        item = model.items[(1, samples.FIRST_ID)]
        self.assertEqual([samples.ACTION], [button['action'] for button in item.entity['buttonsLayout']])
        # They never count and never pop up.
        self.assertEqual((False, 'low', 'info'), (item.settings['isNotify'], item.settings['priorityLevel'],
                                                  item.settings['groupID']))
        self.assertEqual(samples.FIRST_ID, stamped[0])
        self.assertTrue(samples.present(model))
        self.assertEqual(count, samples.remove(model))
        self.assertEqual({}, model.items)
        self.assertFalse(samples.present(model))

    def test_only_a_sample_is_a_sample(self):
        self.assertTrue(samples.is_sample('1:900001'))
        self.assertFalse(samples.is_sample('1:57'))
        # A web notification can have a long ID too.
        self.assertFalse(samples.is_sample('4:229613449796653940'))
