# -*- coding: utf-8 -*-
"""The filters of the mod: which vehicles each one shows, and the icon of its button.

Each filter is a predicate on a vehicle of the client's items cache. The four "Incomplete"
filters are one group: a vehicle passes the group when it passes any filter of the group that is
on. A vehicle must pass the group and each other filter that is on. The filter popup of the client
works the same way: the tiers of the "Tier" section combine with OR, because no vehicle has two
tiers, and the "Special" filters combine with AND. The "Incomplete" filters cannot overlap in the
same way, because each one is for different tiers or for a different stage of one tier.

A predicate reads the client only through the vehicle and through `env`. Thus a test can give a
fake for each. `ClientEnv` reads the real client.

Checked against the code of WoT 2.4.2.1.
"""
from __future__ import absolute_import, print_function, unicode_literals

RESEARCH = 'research'
UPGRADES = 'upgrades'
FIELD_MODS = 'fieldMods'
ELITE_REWARDS = 'eliteRewards'
MORE_CREDITS = 'moreCredits'
PREFERENTIAL = 'preferential'
LOCKED_CUSTOMIZATION = 'lockedCustomization'
RENTAL = 'rental'

# The order of the buttons in the popup.
ORDER = (RESEARCH, UPGRADES, FIELD_MODS, ELITE_REWARDS, MORE_CREDITS, PREFERENTIAL, LOCKED_CUSTOMIZATION, RENTAL)

# The groups of the buttons. The filters of the "Incomplete" group combine with OR, and the
# filters of the other group with AND. Each group starts a new row in the popup.
GROUP_INCOMPLETE = 'incomplete'
GROUP_OTHER = 'other'
_INCOMPLETE = frozenset([RESEARCH, UPGRADES, FIELD_MODS, ELITE_REWARDS])


def group_of(key):
    return GROUP_INCOMPLETE if key in _INCOMPLETE else GROUP_OTHER


# The value of PostProgressionCompletion.FULL. A string, so this module does not import the client.
_COMPLETION_FULL = 'full'

# The vehicles with preferential matchmaking, by the type name of the client (`nation:tag`).
# The client has no flag for this. WG added no vehicle to this group for years, so a fixed list
# is enough.
PREFERENTIAL_VEHICLES = frozenset([
    # Tier II
    'germany:G53_PzI',
    'uk:GB76_Mk_VIC',
    'usa:A93_T7_Combat_Car',
    # Tier IV
    'germany:G35_B-1bis_captured',
    'ussr:R31_Valentine_LL',
    'ussr:R68_A-32',
    # Tier V
    'germany:G104_Stug_IV',
    'germany:G32_PzV_PzIV',
    'germany:G32_PzV_PzIV_ausf_Alfa',
    'germany:G70_PzIV_Hydro',
    'uk:GB51_Excelsior',
    'uk:GB68_Matilda_Black_Prince',
    'usa:A21_T14',
    'usa:A44_M4A2E4',
    'ussr:R32_Matilda_II_LL',
    'ussr:R33_Churchill_LL',
    'ussr:R38_KV-220',
    'ussr:R78_SU_85I',
    # Tier VI
    'uk:GB63_TOG_II',
    # Tier VII
    'germany:G48_E-25',
    'germany:G78_Panther_M10',
    'uk:GB71_AT_15A',
    'usa:A86_T23E3',
    'ussr:R99_T44_122',
    # Tier VIII
    'china:Ch01_Type59',
    'china:Ch01_Type59_Gold',
    'china:Ch03_WZ-111',
    'china:Ch03_WZ_111_A',
    'china:Ch14_T34_3',
    'china:Ch23_112',
    'china:Ch65_Type59_IC4_3DSt',
    'france:F65_FCM_50t',
    'germany:G65_JagdTiger_SdKfz_185',
    'usa:A45_M6A2E1',
    'usa:A80_T26_E4_SuperPershing',
    'ussr:R54_KV-5',
    'ussr:R61_Object252',
    'ussr:R61_Object252_BF',
])

# The icon of each button. Each one is a file of the client, so the mod ships no image.
# `normal` is for the usual UI scale and `upscale` for the large one, the same pair that the
# client's own "Special" icons have. A crop is (width, height, x, y) of the image in rem, for the
# 24 rem icon box. It cuts the empty border from an icon of the garage's vehicle menu, so that
# its symbol has the size of a built-in icon. An icon with no crop fills the box.
_ICON_ROOT = 'img://gui/maps/icons/'
ICONS = {
    RESEARCH: (
        ('hangar/vehicleMenu/small/research_engine.png', (42.5, 42.5, -8.87, -9.63)),
        ('hangar/vehicleMenu/upscale/research_engine.png', (39.67, 39.67, -8.0, -8.3)),
    ),
    UPGRADES: (
        ('hangar/vehicleMenu/small/vehSkillTree_warning.png', (39.76, 39.76, -7.52, -7.88)),
        ('hangar/vehicleMenu/upscale/vehSkillTree_warning.png', (39.67, 39.67, -7.68, -7.53)),
    ),
    FIELD_MODS: (
        ('hangar/vehicleMenu/small/fieldModification_warning.png', (41.08, 41.08, -9.27, -8.91)),
        ('hangar/vehicleMenu/upscale/fieldModification_warning.png', (39.13, 39.13, -7.25, -7.87)),
    ),
    ELITE_REWARDS: (
        ('prestige/emblem/48x48/prestige.png', None),
        ('prestige/emblem/72x72/prestige.png', None),
    ),
    MORE_CREDITS: (
        ('library/currency/credits_24x24.png', None),
        ('library/currency/credits_48x48.png', None),
    ),
    PREFERENTIAL: (
        ('customization/rarity/sign/s26x26/epic.png', None),
        ('customization/rarity/sign/s52x52/epic.png', None),
    ),
    LOCKED_CUSTOMIZATION: (
        ('quests/bonuses/small/style_3d.png', None),
        ('quests/bonuses/small/style_3d.png', None),
    ),
    RENTAL: (
        ('quests/bonuses/small/vehicles_rent.png', None),
        ('library/bonuses/vehicles_rent.png', None),
    ),
}


def icon_spec(key):
    """The icon of one button, as the Gameface script reads it."""
    normal, upscale = ICONS[key]
    return {'normal': _image_spec(normal), 'upscale': _image_spec(upscale)}


def _image_spec(entry):
    path, crop = entry
    spec = {'url': _ICON_ROOT + path}
    if crop:
        spec['size'] = [crop[0], crop[1]]
        spec['pos'] = [crop[2], crop[3]]
    return spec


def incomplete_research(vehicle, env):
    """A module or a vehicle in the research menu of this vehicle is not researched.

    The research menu shows each entry of the unlock list of the vehicle. Elite status does not
    tell this: a vehicle keeps it when WG adds a new item to the list later.
    """
    unlocks = env.unlocks()
    for _index, _xp_cost, int_cd, _required in vehicle.getUnlocksDescrs():
        if int_cd not in unlocks:
            return True
    return False


def incomplete_upgrades(vehicle, env):
    """Tier XI: the upgrade tree is open and not complete."""
    return _progression_incomplete(vehicle, skill_tree=True)


def incomplete_field_mods(vehicle, env):
    """Tiers VI to X: the field modifications are open and not complete.

    A vehicle that cannot start them yet, because it is not elite, does not pass. "Incomplete
    research" shows those vehicles.
    """
    return _progression_incomplete(vehicle, skill_tree=False)


def _progression_incomplete(vehicle, skill_tree):
    progression = vehicle.postProgression
    if bool(progression.isVehSkillTree()) != skill_tree:
        return False
    # The client's own check of whether the player can buy a step. It is false for a vehicle
    # with no tree, a rental, and a vehicle that is not elite.
    if not vehicle.postProgressionAvailability(unlockOnly=True):
        return False
    completion = progression.getCompletion()
    return getattr(completion, 'value', completion) != _COMPLETION_FULL


def incomplete_elite_rewards(vehicle, env):
    """Tier XI: the vehicle has an elite level, and it did not get each of its elite rewards.

    Only tier XI vehicles have elite rewards. The rule is the one of the client's rewards view:
    the player has a reward when the elite level of the vehicle is at the level of the reward, and
    the reward is in the list of rewards that the account got. A vehicle with no elite level yet
    has all its rewards blocked. "Incomplete Upgrades" shows those vehicles.
    """
    milestones = env.milestones(vehicle.intCD)
    if not milestones:
        return False
    level, blocked = env.elite_level(vehicle.intCD)
    if blocked:
        return False
    received = env.received_milestones(vehicle.intCD)
    for milestone in milestones:
        if level < milestone or milestone not in received:
            return True
    return False


def more_credits(vehicle, env):
    """A premium vehicle that earns more credits.

    The vehicle hub shows its "credits" benefit for the same vehicles.
    """
    return bool(vehicle.isPremium and not vehicle.isSpecial and not vehicle.isOnlyForEpicBattles)


def preferential_matchmaking(vehicle, env):
    return vehicle.name in PREFERENTIAL_VEHICLES


def locked_customization(vehicle, env):
    """The customization of the vehicle is locked to a style that the player cannot change."""
    return bool(vehicle.isOutfitLocked)


def rental(vehicle, env):
    """A rental vehicle, as the client's own "Rental vehicles" filter sees it.

    A vehicle of a WoT Plus subscription is a rental for the client too, but the client's filter
    never hides it, so this filter leaves it out.
    """
    return bool(vehicle.isRented and not vehicle.isWotPlus)


PREDICATES = {
    RESEARCH: incomplete_research,
    UPGRADES: incomplete_upgrades,
    FIELD_MODS: incomplete_field_mods,
    ELITE_REWARDS: incomplete_elite_rewards,
    MORE_CREDITS: more_credits,
    PREFERENTIAL: preferential_matchmaking,
    LOCKED_CUSTOMIZATION: locked_customization,
    RENTAL: rental,
}


def matches(vehicle, keys, env):
    """True when the vehicle passes the filters in `keys`.

    The vehicle must pass one of the "Incomplete" filters in `keys`, if there are any, and each
    other filter in `keys`.
    """
    incomplete = [key for key in keys if key in _INCOMPLETE]
    if incomplete and not any(PREDICATES[key](vehicle, env) for key in incomplete):
        return False
    for key in keys:
        if key not in _INCOMPLETE and not PREDICATES[key](vehicle, env):
            return False
    return True


class ClientEnv(object):
    """Reads the account data of the predicates from the running client.

    Each client import is inside a method, so this module loads outside the game.
    """

    def unlocks(self):
        from helpers import dependency
        from skeletons.gui.shared import IItemsCache
        return dependency.instance(IItemsCache).items.stats.unlocks

    def milestones(self, int_cd):
        from gui.prestige.prestige_helpers import getMilestones
        return getMilestones(int_cd)

    def elite_level(self, int_cd):
        """(the elite level, True when the vehicle has no elite level yet)."""
        from gui.prestige.prestige_helpers import DEFAULT_PRESTIGE, getVehiclePrestige
        prestige = getVehiclePrestige(int_cd)
        return prestige.currentLevel, prestige == DEFAULT_PRESTIGE

    def received_milestones(self, int_cd):
        from gui.prestige.prestige_helpers import getVehicleAchievedMilestones
        return getVehicleAchievedMilestones(int_cd)
