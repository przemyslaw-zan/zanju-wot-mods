# -*- coding: utf-8 -*-
"""Tests for the predicates of the filters.

Each test gives a fake vehicle and a fake `env`, the two things a predicate reads.
"""
from __future__ import print_function, unicode_literals

import unittest

from zanju_tf import filters


class FakeCompletion(object):
    """Stands in for PostProgressionCompletion, an Enum whose value is a string."""

    def __init__(self, value):
        self.value = value


class FakeProgression(object):

    def __init__(self, skill_tree=False, completion='partial'):
        self._skill_tree = skill_tree
        self._completion = completion

    def isVehSkillTree(self):
        return self._skill_tree

    def getCompletion(self):
        return FakeCompletion(self._completion)


class FakeVehicle(object):

    def __init__(self, **kwargs):
        self.intCD = kwargs.get('intCD', 1)
        self.name = kwargs.get('name', 'ussr:R04_T-34')
        self.unlocks = kwargs.get('unlocks', [])
        self.postProgression = kwargs.get('progression', FakeProgression())
        self.available = kwargs.get('available', True)
        self.isPremium = kwargs.get('isPremium', False)
        self.isSpecial = kwargs.get('isSpecial', False)
        self.isOnlyForEpicBattles = kwargs.get('isOnlyForEpicBattles', False)
        self.isOutfitLocked = kwargs.get('isOutfitLocked', False)
        self.isRented = kwargs.get('isRented', False)
        self.isWotPlus = kwargs.get('isWotPlus', False)

    def getUnlocksDescrs(self):
        for index, int_cd in enumerate(self.unlocks):
            yield index, 1000, int_cd, set()

    def postProgressionAvailability(self, unlockOnly=False):
        assert unlockOnly, 'the filters ask whether the player can buy a step, not whether the vehicle is ready'
        return self.available


class FakeEnv(object):

    def __init__(self, unlocks=(), milestones=None, level=0, blocked=True, received=()):
        self._unlocks = set(unlocks)
        self._milestones = milestones or {}
        self._level = level
        self._blocked = blocked
        self._received = set(received)

    def unlocks(self):
        return self._unlocks

    def milestones(self, int_cd):
        return self._milestones

    def elite_level(self, int_cd):
        return self._level, self._blocked

    def received_milestones(self, int_cd):
        return self._received


class ResearchTest(unittest.TestCase):

    def test_an_item_not_researched_passes(self):
        vehicle = FakeVehicle(unlocks=[10, 11, 12])
        self.assertTrue(filters.incomplete_research(vehicle, FakeEnv(unlocks=[10, 12])))

    def test_all_items_researched_fails(self):
        vehicle = FakeVehicle(unlocks=[10, 11])
        self.assertFalse(filters.incomplete_research(vehicle, FakeEnv(unlocks=[10, 11, 99])))

    def test_a_vehicle_with_no_research_menu_fails(self):
        self.assertFalse(filters.incomplete_research(FakeVehicle(unlocks=[]), FakeEnv()))


class ProgressionTest(unittest.TestCase):

    def test_field_mods_partial_passes(self):
        vehicle = FakeVehicle(progression=FakeProgression(skill_tree=False, completion='partial'))
        self.assertTrue(filters.incomplete_field_mods(vehicle, FakeEnv()))
        self.assertFalse(filters.incomplete_upgrades(vehicle, FakeEnv()))

    def test_field_mods_with_no_step_bought_passes(self):
        vehicle = FakeVehicle(progression=FakeProgression(skill_tree=False, completion='empty'))
        self.assertTrue(filters.incomplete_field_mods(vehicle, FakeEnv()))

    def test_field_mods_complete_fails(self):
        vehicle = FakeVehicle(progression=FakeProgression(skill_tree=False, completion='full'))
        self.assertFalse(filters.incomplete_field_mods(vehicle, FakeEnv()))

    def test_field_mods_that_are_not_open_fail(self):
        vehicle = FakeVehicle(progression=FakeProgression(skill_tree=False, completion='empty'), available=False)
        self.assertFalse(filters.incomplete_field_mods(vehicle, FakeEnv()))

    def test_upgrades_partial_passes_only_the_upgrade_filter(self):
        vehicle = FakeVehicle(progression=FakeProgression(skill_tree=True, completion='partial'))
        self.assertTrue(filters.incomplete_upgrades(vehicle, FakeEnv()))
        self.assertFalse(filters.incomplete_field_mods(vehicle, FakeEnv()))

    def test_upgrades_complete_fails(self):
        vehicle = FakeVehicle(progression=FakeProgression(skill_tree=True, completion='full'))
        self.assertFalse(filters.incomplete_upgrades(vehicle, FakeEnv()))

    def test_a_plain_string_completion_is_read_too(self):
        progression = FakeProgression(skill_tree=True)
        progression.getCompletion = lambda: 'full'
        self.assertFalse(filters.incomplete_upgrades(FakeVehicle(progression=progression), FakeEnv()))


class EliteRewardsTest(unittest.TestCase):
    MILESTONES = {10: {}, 25: {}, 50: {}}

    def test_a_vehicle_with_no_rewards_fails(self):
        self.assertFalse(filters.incomplete_elite_rewards(FakeVehicle(), FakeEnv(milestones={})))

    def test_blocked_rewards_fail(self):
        env = FakeEnv(milestones=self.MILESTONES, level=0, blocked=True)
        self.assertFalse(filters.incomplete_elite_rewards(FakeVehicle(), env))

    def test_a_level_below_the_last_reward_passes(self):
        env = FakeEnv(milestones=self.MILESTONES, level=30, blocked=False, received=[10, 25])
        self.assertTrue(filters.incomplete_elite_rewards(FakeVehicle(), env))

    def test_a_reached_reward_that_was_not_received_passes(self):
        env = FakeEnv(milestones=self.MILESTONES, level=60, blocked=False, received=[10, 50])
        self.assertTrue(filters.incomplete_elite_rewards(FakeVehicle(), env))

    def test_all_rewards_received_fails(self):
        env = FakeEnv(milestones=self.MILESTONES, level=60, blocked=False, received=[10, 25, 50])
        self.assertFalse(filters.incomplete_elite_rewards(FakeVehicle(), env))

    def test_level_zero_with_points_is_not_blocked(self):
        # The client blocks the rewards only for the default prestige, (0, 0).
        env = FakeEnv(milestones=self.MILESTONES, level=0, blocked=False, received=[])
        self.assertTrue(filters.incomplete_elite_rewards(FakeVehicle(), env))


class SimpleFiltersTest(unittest.TestCase):

    def test_more_credits(self):
        self.assertTrue(filters.more_credits(FakeVehicle(isPremium=True), FakeEnv()))
        self.assertFalse(filters.more_credits(FakeVehicle(isPremium=False), FakeEnv()))
        self.assertFalse(filters.more_credits(FakeVehicle(isPremium=True, isSpecial=True), FakeEnv()))
        self.assertFalse(filters.more_credits(FakeVehicle(isPremium=True, isOnlyForEpicBattles=True), FakeEnv()))

    def test_preferential_matchmaking(self):
        self.assertTrue(filters.preferential_matchmaking(FakeVehicle(name='ussr:R54_KV-5'), FakeEnv()))
        self.assertFalse(filters.preferential_matchmaking(FakeVehicle(name='ussr:R04_T-34'), FakeEnv()))

    def test_the_preferential_list_has_38_type_names(self):
        self.assertEqual(len(filters.PREFERENTIAL_VEHICLES), 38)
        for name in filters.PREFERENTIAL_VEHICLES:
            nation, _sep, tag = name.partition(':')
            self.assertIn(nation, ('ussr', 'germany', 'usa', 'china', 'france', 'uk'), name)
            self.assertTrue(tag, name)

    def test_locked_customization(self):
        self.assertTrue(filters.locked_customization(FakeVehicle(isOutfitLocked=True), FakeEnv()))
        self.assertFalse(filters.locked_customization(FakeVehicle(), FakeEnv()))

    def test_rental(self):
        self.assertTrue(filters.rental(FakeVehicle(isRented=True), FakeEnv()))
        self.assertFalse(filters.rental(FakeVehicle(), FakeEnv()))

    def test_a_wot_plus_vehicle_is_no_rental_like_in_the_client_filter(self):
        self.assertFalse(filters.rental(FakeVehicle(isRented=True, isWotPlus=True), FakeEnv()))


class MatchesTest(unittest.TestCase):

    def test_no_active_filter_lets_every_vehicle_pass(self):
        self.assertTrue(filters.matches(FakeVehicle(), [], FakeEnv()))

    def test_the_other_filters_combine_with_and(self):
        vehicle = FakeVehicle(isPremium=True, isRented=True)
        self.assertTrue(filters.matches(vehicle, [filters.MORE_CREDITS, filters.RENTAL], FakeEnv()))
        self.assertFalse(filters.matches(vehicle, [filters.MORE_CREDITS, filters.LOCKED_CUSTOMIZATION], FakeEnv()))

    def test_the_incomplete_filters_combine_with_or(self):
        field_mods_left = FakeVehicle(progression=FakeProgression(skill_tree=False, completion='partial'))
        keys = [filters.RESEARCH, filters.UPGRADES, filters.FIELD_MODS]
        self.assertTrue(filters.matches(field_mods_left, keys, FakeEnv()))

    def test_a_vehicle_must_pass_one_incomplete_filter(self):
        finished = FakeVehicle(progression=FakeProgression(skill_tree=False, completion='full'))
        keys = [filters.RESEARCH, filters.UPGRADES, filters.FIELD_MODS]
        self.assertFalse(filters.matches(finished, keys, FakeEnv()))

    def test_the_two_groups_combine_with_and(self):
        vehicle = FakeVehicle(isPremium=True, progression=FakeProgression(skill_tree=False, completion='partial'))
        keys = [filters.RESEARCH, filters.FIELD_MODS, filters.MORE_CREDITS]
        self.assertTrue(filters.matches(vehicle, keys, FakeEnv()))
        self.assertFalse(filters.matches(vehicle, [filters.FIELD_MODS, filters.LOCKED_CUSTOMIZATION], FakeEnv()))

    def test_the_groups(self):
        incomplete = [key for key in filters.ORDER if filters.group_of(key) == filters.GROUP_INCOMPLETE]
        self.assertEqual(incomplete, [filters.RESEARCH, filters.UPGRADES, filters.FIELD_MODS, filters.ELITE_REWARDS])


class DefinitionsTest(unittest.TestCase):

    def test_each_filter_has_a_predicate_and_an_icon(self):
        self.assertEqual(set(filters.ORDER), set(filters.PREDICATES))
        self.assertEqual(set(filters.ORDER), set(filters.ICONS))

    def test_the_order_is_the_agreed_one(self):
        self.assertEqual(filters.ORDER, (
            filters.RESEARCH, filters.UPGRADES, filters.FIELD_MODS, filters.ELITE_REWARDS,
            filters.MORE_CREDITS, filters.PREFERENTIAL, filters.LOCKED_CUSTOMIZATION, filters.RENTAL))

    def test_an_icon_spec_is_a_client_url_with_an_optional_crop(self):
        spec = filters.icon_spec(filters.RESEARCH)
        self.assertEqual(spec['normal']['url'], 'img://gui/maps/icons/hangar/vehicleMenu/small/research_engine.png')
        self.assertEqual(spec['normal']['size'], [42.5, 42.5])
        self.assertEqual(spec['upscale']['pos'], [-8.0, -8.3])
        credits = filters.icon_spec(filters.MORE_CREDITS)
        self.assertNotIn('size', credits['normal'])
        self.assertTrue(credits['upscale']['url'].endswith('credits_48x48.png'))


if __name__ == '__main__':
    unittest.main()
