# -*- coding: utf-8 -*-
"""Tests for the state of the filters and how carousel applies it to the inventory filter.

The client classes do not exist outside the game. Each test gives a fake inventory filter that
acts like `VehiclesFilterComponent`, and the tests that need a client module put a fake one into
`sys.modules` for their run.
"""
from __future__ import print_function, unicode_literals

import json
import logging
import sys
import types
import unittest

from zanju_tf import carousel, filters


class FakeCriteria(object):
    """Acts like RequestCriteria: `|` joins the conditions, and an item must pass each one."""

    def __init__(self, *conditions):
        self.conditions = conditions

    def __call__(self, item):
        return all(condition(item) for condition in self.conditions)

    def __or__(self, other):
        return FakeCriteria(*(self.conditions + other.conditions))


class FakeReqCriteria(object):

    @staticmethod
    def CUSTOM(predicate):
        return FakeCriteria(predicate)


class FakeInventory(object):
    """Acts like VehiclesFilterComponent: `_setCriteria` gets the vehicles again and reports
    the vehicles that came in or went out."""

    def __init__(self, vehicles):
        self.all = vehicles
        self.criteria = FakeCriteria()
        self.vehicles = self.select()
        self.diffs = []
        # VehiclesFilterComponent reads the vehicles from the items cache of the client.
        inventory = self
        self._itemsCache = type(str('ItemsCache'), (), {})()
        self._itemsCache.items = type(str('Items'), (), {})()
        self._itemsCache.items.getVehicles = lambda criteria: dict(
            (cd, vehicle) for cd, vehicle in inventory.all.items() if criteria(vehicle))

    def select(self):
        return dict((cd, vehicle) for cd, vehicle in self.all.items() if self.criteria(vehicle))

    def _setCriteria(self, criteria):
        old = set(self.vehicles)
        self.criteria = criteria
        self.vehicles = self.select()
        self.onDiff(old ^ set(self.vehicles))

    def onDiff(self, cds):
        self.diffs.append(set(cds))


class Vehicle(object):

    def __init__(self, name, rented=False, premium=False):
        self.name = name
        self.isRented = rented
        self.isWotPlus = False
        self.isPremium = premium
        self.isSpecial = False
        self.isOnlyForEpicBattles = False


class FakeCarouselFilter(object):

    def __init__(self, rented):
        self.rented = rented

    def getFilters(self):
        return {'rented': self.rented}


def _install_module(name, **attrs):
    """Put a fake module into sys.modules. Returns what was there, for _restore_modules."""
    saved = {}
    parts = name.split('.')
    for index in range(1, len(parts) + 1):
        path = '.'.join(parts[:index])
        if path not in sys.modules:
            saved[path] = None
            sys.modules[path] = types.ModuleType(str(path))
    module = sys.modules[name]
    for key, value in attrs.items():
        saved.setdefault((name, key), getattr(module, key, None))
        setattr(module, key, value)
    return saved


def _restore_modules(saved):
    created = [key for key, value in saved.items() if not isinstance(key, tuple) and value is None]
    for key, value in saved.items():
        # A module that the test made goes away whole. Only a module that was there before gets
        # its old attributes back.
        if isinstance(key, tuple) and key[0] not in created:
            setattr(sys.modules[key[0]], key[1], value)
    for name in created:
        sys.modules.pop(name, None)


class CarouselTestCase(unittest.TestCase):

    def setUp(self):
        self.saved = _install_module('gui.shared.utils.requesters', REQ_CRITERIA=FakeReqCriteria)
        carousel._state.update({
            'active': [], 'listeners': [], 'inventory': None, 'base': None, 'carousel': None,
            'members': None, 'paused': False, 'counts': None, 'logger': logging.getLogger('test.tankfilters'),
            'error_logged': False,
        })
        self.a = Vehicle('ussr:A', rented=True)
        self.b = Vehicle('ussr:B')
        self.c = Vehicle('ussr:C', premium=True)
        self.inventory = FakeInventory({1: self.a, 2: self.b, 3: self.c})
        carousel._state['inventory'] = self.inventory
        carousel._state['base'] = self.inventory.criteria

    def tearDown(self):
        carousel._state['inventory'] = None
        carousel._state['active'] = []
        _restore_modules(self.saved)


class StateTest(CarouselTestCase):

    def test_toggle_keeps_the_order_of_the_buttons(self):
        carousel.toggle(filters.RENTAL)
        carousel.toggle(filters.MORE_CREDITS)
        self.assertEqual(carousel.active_keys(), [filters.MORE_CREDITS, filters.RENTAL])

    def test_an_unknown_key_is_ignored(self):
        carousel.toggle('notAFilter')
        self.assertEqual(carousel.active_keys(), [])

    def test_listeners_hear_each_change_but_not_a_repeat(self):
        calls = []
        carousel.add_listener(lambda: calls.append(carousel.active_keys()))
        carousel.set_active(filters.RENTAL, True)
        carousel.set_active(filters.RENTAL, True)
        carousel.clear()
        carousel.clear()
        self.assertEqual(calls, [[filters.RENTAL], []])


class ApplyTest(CarouselTestCase):

    def test_an_active_filter_keeps_only_the_vehicles_that_pass(self):
        carousel.toggle(filters.RENTAL)
        self.assertEqual(set(self.inventory.vehicles), set([1]))
        self.assertEqual(self.inventory.diffs[-1], set([2, 3]))

    def test_filters_combine_with_the_criteria_of_the_client(self):
        # The client's own criteria drop vehicle 1. The mod adds its condition to them.
        self.inventory._setCriteria(FakeCriteria(lambda vehicle: vehicle is not self.a))
        carousel._state['base'] = self.inventory.criteria
        carousel.toggle(filters.MORE_CREDITS)
        self.assertEqual(set(self.inventory.vehicles), set([3]))

    def test_turning_the_last_filter_off_gives_back_the_criteria_of_the_client(self):
        base = carousel._state['base']
        carousel.toggle(filters.RENTAL)
        carousel.toggle(filters.RENTAL)
        self.assertIs(self.inventory.criteria, base)
        self.assertEqual(set(self.inventory.vehicles), set([1, 2, 3]))

    def test_a_filter_that_fails_shows_the_vehicle(self):
        broken = Vehicle('ussr:D')
        del broken.isRented
        self.inventory.all[4] = broken
        carousel.toggle(filters.RENTAL)
        self.assertEqual(set(self.inventory.vehicles), set([1, 4]))


class ResyncTest(CarouselTestCase):

    def test_reports_a_change_that_the_client_found_but_did_not_report(self):
        carousel.toggle(filters.RENTAL)
        self.b.isRented = True
        # The client got the vehicles again after a sync, but it reported only the vehicles
        # that the sync named, and vehicle 2 was not one of them.
        self.inventory.vehicles = self.inventory.select()
        del self.inventory.diffs[:]
        carousel._resync()
        self.assertIn(set([2]), self.inventory.diffs)

    def test_reports_a_change_that_the_client_did_not_find_once(self):
        carousel.toggle(filters.RENTAL)
        self.b.isRented = True
        del self.inventory.diffs[:]
        carousel._resync()
        self.assertEqual([diff for diff in self.inventory.diffs if diff], [set([2])])

    def test_does_nothing_while_no_filter_is_on(self):
        carousel._resync()
        self.assertEqual(self.inventory.diffs, [])


class CountsTest(CarouselTestCase):

    def test_no_counts_while_no_filter_is_on(self):
        self.assertIsNone(carousel.counts())

    def test_counts_the_shown_vehicles_and_all_the_vehicles(self):
        carousel.toggle(filters.RENTAL)
        self.assertEqual(carousel.counts(), {'shown': 1, 'total': 3})

    def test_the_total_is_the_one_of_the_client_criteria(self):
        # The client's own criteria drop vehicle 3. The total does not count it either.
        self.inventory._setCriteria(FakeCriteria(lambda vehicle: vehicle is not self.c))
        carousel._state['base'] = self.inventory.criteria
        carousel.toggle(filters.RENTAL)
        self.assertEqual(carousel.counts(), {'shown': 1, 'total': 2})

    def test_no_counts_during_a_pause(self):
        carousel.toggle(filters.RENTAL)
        carousel.set_paused(True)
        self.assertIsNone(carousel.counts())
        carousel.set_paused(False)
        self.assertEqual(carousel.counts(), {'shown': 1, 'total': 3})

    def test_a_new_vehicle_updates_the_counts_and_tells_the_listeners(self):
        carousel.toggle(filters.RENTAL)
        calls = []
        carousel.add_listener(lambda: calls.append(carousel.counts()))
        self.inventory.all[4] = Vehicle('ussr:D')
        carousel._resync()
        self.assertEqual(calls, [{'shown': 1, 'total': 4}])

    def test_a_sync_that_changes_nothing_tells_no_listener(self):
        carousel.toggle(filters.RENTAL)
        calls = []
        carousel.add_listener(lambda: calls.append(carousel.counts()))
        carousel._resync()
        self.assertEqual(calls, [])


class PauseTest(CarouselTestCase):

    def test_a_pause_gives_back_all_vehicles_and_keeps_the_state(self):
        carousel.toggle(filters.RENTAL)
        carousel.set_paused(True)
        self.assertEqual(set(self.inventory.vehicles), set([1, 2, 3]))
        self.assertIs(self.inventory.criteria, carousel._state['base'])
        self.assertTrue(carousel.is_active(filters.RENTAL))

    def test_the_end_of_a_pause_applies_the_filters_again(self):
        carousel.toggle(filters.RENTAL)
        carousel.set_paused(True)
        carousel.set_paused(False)
        self.assertEqual(set(self.inventory.vehicles), set([1]))

    def test_a_filter_turned_on_during_a_pause_waits_for_its_end(self):
        carousel.set_paused(True)
        carousel.toggle(filters.RENTAL)
        self.assertEqual(set(self.inventory.vehicles), set([1, 2, 3]))
        carousel.set_paused(False)
        self.assertEqual(set(self.inventory.vehicles), set([1]))

    def test_no_resync_during_a_pause(self):
        carousel.toggle(filters.RENTAL)
        carousel.set_paused(True)
        self.b.isRented = True
        del self.inventory.diffs[:]
        carousel._resync()
        self.assertEqual(self.inventory.diffs, [])

    def test_the_editor_hooks_pause_and_resume(self):
        calls = []

        class Editor(object):
            def _onEntered(self, event):
                calls.append(('entered', carousel._state['paused']))

            def _onExited(self):
                calls.append(('exited', carousel._state['paused']))

        entered = carousel._pause_before(Editor._onEntered)
        exited = carousel._resume_after(Editor._onExited)
        editor = Editor()
        entered(editor, None)
        exited(editor)
        # The filters pause before the editor builds, and come back after it is gone.
        self.assertEqual(calls, [('entered', True), ('exited', True)])
        self.assertFalse(carousel._state['paused'])


class NativeRentalTest(CarouselTestCase):

    def setUp(self):
        super(NativeRentalTest, self).setUp()
        self.carousel_filter = FakeCarouselFilter(rented=True)
        carousel._state['carousel'] = self.carousel_filter
        self.provider = type(str('Provider'), (), {})()
        setattr(self.provider, carousel._PROVIDER_FILTER_ATTR, self.carousel_filter)
        carousel.set_active(filters.RENTAL, True)

    def save(self, specials, provider=None):
        args = {'filters': json.dumps({'specials': specials})}
        carousel._on_native_save(provider or self.provider, args)

    def test_turning_the_client_rental_filter_off_turns_ours_off(self):
        self.save(['premium'])
        self.assertFalse(carousel.is_active(filters.RENTAL))

    def test_a_save_with_the_client_rental_filter_on_keeps_ours(self):
        self.save(['rented', 'premium'])
        self.assertTrue(carousel.is_active(filters.RENTAL))

    def test_a_save_of_another_carousel_is_ignored(self):
        other = type(str('Other'), (), {})()
        setattr(other, carousel._PROVIDER_FILTER_ATTR, FakeCarouselFilter(rented=False))
        self.save([], provider=other)
        self.assertTrue(carousel.is_active(filters.RENTAL))


class TrackTest(CarouselTestCase):

    def setUp(self):
        super(TrackTest, self).setUp()

        class RandomHangar(object):
            pass

        self.hangar_class = RandomHangar
        self.saved_hangar = _install_module('gui.impl.lobby.hangar.random.random_hangar', RandomHangar=RandomHangar)

    def tearDown(self):
        _restore_modules(self.saved_hangar)
        super(TrackTest, self).tearDown()

    def make_hangar(self, rented):
        hangar = self.hangar_class()
        inventory = FakeInventory({1: self.a, 2: self.b})
        setattr(hangar, carousel._INVENTORY_FILTER_ATTR, inventory)
        setattr(hangar, carousel._CAROUSEL_FILTER_ATTR, FakeCarouselFilter(rented=rented))
        return hangar, inventory

    def test_a_new_garage_gets_the_active_filters(self):
        carousel.set_active(filters.RENTAL, True)
        hangar, inventory = self.make_hangar(rented=True)
        carousel._track(hangar)
        self.assertEqual(set(inventory.vehicles), set([1]))

    def test_a_garage_with_the_client_rental_filter_off_turns_ours_off(self):
        carousel.set_active(filters.RENTAL, True)
        hangar, inventory = self.make_hangar(rented=False)
        carousel._track(hangar)
        self.assertFalse(carousel.is_active(filters.RENTAL))
        self.assertEqual(set(inventory.vehicles), set([1, 2]))

    def test_a_mode_garage_that_extends_the_random_one_is_skipped(self):
        class ModeHangar(self.hangar_class):
            pass

        hangar = ModeHangar()
        setattr(hangar, carousel._INVENTORY_FILTER_ATTR, FakeInventory({}))
        carousel._track(hangar)
        self.assertIs(carousel._state['inventory'], self.inventory)


if __name__ == '__main__':
    unittest.main()
