# -*- coding: utf-8 -*-
"""Tests of origins: who sent a notification, a function of the client or a mod."""
from __future__ import unicode_literals

import collections
import io
import os
import shutil
import sys
import tempfile
import types
import unittest
import zipfile

from zanju_an import origins


class FakeLogger(object):

    def __init__(self):
        self.lines = []

    def _add(self, message, *args):
        self.lines.append(message % args if args else message)

    info = warning = error = _add

    def exception(self, message, *args):
        self._add(message, *args)


class FakeCode(object):

    def __init__(self, name, varnames=()):
        self.co_name = name
        self.co_varnames = varnames
        self.co_code, self.co_names, self.co_consts = b'', (), ()


class FakeFrame(object):

    def __init__(self, module, function, back=None, owner=None, module_file=None):
        self.f_globals = {'__name__': module, '__file__': module_file}
        self.f_code = FakeCode(function, ('self',) if owner is not None else ())
        self.f_locals = {'self': owner} if owner is not None else {}
        self.f_back = back
        self.f_lineno = 1


class WotPlusController(object):
    pass


class FakeIndex(object):

    def __init__(self, mods):
        self.mods = mods

    def mod_of(self, module, module_file=None):
        return self.mods.get(module)


class PlumbingTest(unittest.TestCase):

    def test_the_message_functions_of_the_client_and_this_mod_are_plumbing(self):
        own = origins.__name__.rsplit('.', 1)[0]
        for module in ('gui.SystemMessages', 'adisp', own, own + '.main'):
            self.assertTrue(origins.is_plumbing(module, 'anything'), module)
        # SystemMessagesInterface passes messages on, but it also sends the greeting of the server.
        self.assertTrue(origins.is_plumbing('gui.Scaleform.SystemMessagesInterface', 'pushI18nMessage'))
        self.assertFalse(origins.is_plumbing('gui.Scaleform.SystemMessagesInterface', '__onConnected'))
        self.assertFalse(origins.is_plumbing('gui.game_control.wot_plus_controller', '_onAttendance'))
        # A module that only starts with the name of a plumbing module is not plumbing.
        self.assertFalse(origins.is_plumbing('adisp_extra', 'run'))

    def test_a_function_that_passes_a_message_on_is_plumbing_in_any_module(self):
        self.assertTrue(origins.is_plumbing('gui.mods.mod_wrapper', 'new_pushMessage'))


class RelayTest(unittest.TestCase):

    def test_the_listener_of_the_service_channel_is_a_relay(self):
        self.assertTrue(origins.is_relay({'by': 'notification.listeners.ServiceChannelListener.__onMessageReceived'}))
        self.assertFalse(origins.is_relay({'by': 'notification.listeners.RecruitReminderListener._notify'}))
        self.assertFalse(origins.is_relay({'by': None}))
        self.assertFalse(origins.is_relay(None))


class KeyTest(unittest.TestCase):

    def test_module_keys(self):
        self.assertEqual(('scripts/client/gui/mods/mod_x', 'scripts/client/gui/mods/mod_x/__init__'),
                         origins.module_keys('gui.mods.mod_X'))

    def test_file_key(self):
        self.assertEqual('scripts/client/gui/maneuverspro/notifications',
                         origins.file_key('res/scripts/client/gui/maneuverspro/notifications.pyc'))
        windows_path = 'C:\\Games\\res_mods\\Scripts\\Client\\gui\\mods\\mod_x.py'
        self.assertEqual('scripts/client/gui/mods/mod_x', origins.file_key(windows_path))
        self.assertIsNone(origins.file_key('mod_x.py'))
        self.assertIsNone(origins.file_key(None))

    def test_read_meta(self):
        meta = b'<root>\n  <id>aslain.balcalcmod</id>\n  <version>2.4.04</version>\n  <name>BalCalc Mod</name>\n</root>'
        self.assertEqual({'id': 'aslain.balcalcmod', 'name': 'BalCalc Mod'}, origins.read_meta(meta))
        self.assertEqual({}, origins.read_meta(b'<root><id></id></root>'))


class ModIndexTest(unittest.TestCase):

    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.mods = os.path.join(self.root, 'mods', '2.4.2.1')
        os.makedirs(os.path.join(self.mods, 'net.openwg'))
        with io.open(os.path.join(self.root, 'paths.xml'), 'w', encoding='utf-8') as handle:
            handle.write('<root><Paths>\n<Path cacheSubdirs="true">./res_mods/2.4.2.1</Path>\n'
                         '<Path mask="*.wotmod" mode="recursive" root="res">./mods/2.4.2.1</Path>\n</Paths></root>')
        self.package('aslain.balcalcmod_2.4.04.wotmod', b'<root><id>aslain.balcalcmod</id><name>BalCalc</name></root>',
                     ['res/scripts/client/gui/mods/mod_BalCalcMod.pyc'])
        self.package('net.openwg/net.openwg.gameface_1.2.2.wotmod', None,
                     ['res/scripts/client/gui/gameface/__init__.pyc', 'res/gui/gameface/x.js'])

    def tearDown(self):
        shutil.rmtree(self.root)

    def package(self, name, meta, scripts):
        with zipfile.ZipFile(os.path.join(self.mods, name), 'w') as archive:
            if meta is not None:
                archive.writestr('meta.xml', meta)
            for script in scripts:
                archive.writestr(script, b'bytes')

    def test_the_mods_folder_comes_from_paths_xml(self):
        self.assertEqual(os.path.normpath(self.mods), origins.find_mods_folder(['/nowhere', self.root]))
        self.assertIsNone(origins.find_mods_folder(['/nowhere']))

    def test_a_module_gets_the_mod_of_its_package(self):
        index = origins.ModIndex(FakeLogger(), [self.root])
        self.assertEqual({'id': 'aslain.balcalcmod', 'name': 'BalCalc'}, index.mod_of('gui.mods.mod_BalCalcMod'))
        # A package without meta.xml gets the name of its file, also in a subfolder.
        self.assertEqual('net.openwg.gameface_1.2.2.wotmod', index.mod_of('gui.gameface')['id'])
        self.assertEqual(2, index.packages)

    def test_a_module_of_the_client_has_no_mod(self):
        index = origins.ModIndex(FakeLogger(), [self.root])
        self.assertIsNone(index.mod_of('gui.game_control.wot_plus_controller'))

    def test_a_loose_script_in_res_mods_names_its_mod(self):
        index = origins.ModIndex(FakeLogger(), [self.root])
        self.assertEqual({'id': 'mod_loose', 'name': 'mod_loose'}, index.mod_of('gui.mods.mod_loose'))

    def test_the_file_of_a_module_also_finds_its_mod(self):
        index = origins.ModIndex(FakeLogger(), [self.root])
        mod = index.mod_of('mod_BalCalcMod', 'scripts/client/gui/mods/mod_BalCalcMod.pyc')
        self.assertEqual('aslain.balcalcmod', mod['id'])

    def test_no_mods_folder_means_no_mod(self):
        logger = FakeLogger()
        index = origins.ModIndex(logger, ['/nowhere'])
        self.assertIsNone(index.mod_of('gui.maneuverspro.notifications'))
        self.assertIn('no mods folder found', logger.lines[0])


def send_a_reward(R, text, push, code):
    """A function in the style of the client, for its bytecode."""
    if not code:
        return push('#system_messages:queue/isInQueue', 'no key: here')
    header = text(R.strings.grinch_progression.notification.board.rewardClaim.header())
    return push(text(R.strings.messages.dyn(code)()), header, R.images.gui.maps.icon())


class TranslationTest(unittest.TestCase):

    def test_the_code_of_a_function_names_its_translations(self):
        self.assertEqual(['grinch_progression.notification.board.rewardClaim.header', 'messages.dyn',
                          'system_messages:queue/isInQueue'], origins.translation_names(send_a_reward.__code__))
        self.assertEqual([], origins.translation_names((lambda: None).__code__))


class EventPackagesTest(unittest.TestCase):

    def test_the_client_lists_the_packages_of_its_events(self):
        package = collections.namedtuple('Extension', 'name dirName')
        client = types.ModuleType(str('ExtensionsManager'))
        client.g_extensionsManager = type(str('Manager'), (), {
            'activeExtensions': [package('Holiday Ops', 'holiday_ops'), package('comp7', 'comp7')]})()
        sys.modules['ExtensionsManager'] = client
        try:
            self.assertEqual({'holiday_ops', 'comp7'}, origins.event_packages())
        finally:
            del sys.modules['ExtensionsManager']


class SenderTest(unittest.TestCase):

    def test_the_sender_is_the_first_frame_outside_the_plumbing(self):
        caller = FakeFrame('gui.game_control.wot_plus_controller', '_onAttendance', owner=WotPlusController())
        stack = FakeFrame(origins.__name__, 'sender', FakeFrame('gui.SystemMessages', 'pushMessage', caller))
        found = origins.sender(stack, FakeIndex({}))
        self.assertEqual({'by': 'gui.game_control.wot_plus_controller.WotPlusController._onAttendance', 'mod': None,
                          'names': []}, found)

    def test_a_mod_that_sends_a_message_is_the_sender(self):
        mod = {'id': 'pet.auto.claim', 'name': 'Pet Gift Auto Claim'}
        caller = FakeFrame('gui.mods.mod_auto_pet_claim', '_claimed')
        stack = FakeFrame('gui.Scaleform.SystemMessagesInterface', 'pushMessage', caller)
        found = origins.sender(stack, FakeIndex({'gui.mods.mod_auto_pet_claim': mod}))
        self.assertEqual({'by': 'gui.mods.mod_auto_pet_claim._claimed', 'mod': mod, 'names': []}, found)

    def test_a_mod_further_out_on_the_stack_does_not_count(self):
        mod = {'id': 'some.mod', 'name': 'Some Mod'}
        outer = FakeFrame('gui.mods.mod_some', 'onClick')
        caller = FakeFrame('gui.shared.items_actions', 'doAction', outer)
        found = origins.sender(FakeFrame('gui.SystemMessages', 'pushMessage', caller),
                               FakeIndex({'gui.mods.mod_some': mod}))
        self.assertEqual({'by': 'gui.shared.items_actions.doAction', 'mod': None, 'names': []}, found)

    def test_a_stack_of_only_plumbing_has_no_sender(self):
        self.assertIsNone(origins.sender(FakeFrame('adisp', '_process', FakeFrame('BWUtil', 'call')), FakeIndex({})))
        self.assertIsNone(origins.sender(None, FakeIndex({})))
