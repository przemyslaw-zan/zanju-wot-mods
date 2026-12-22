# -*- coding: utf-8 -*-
"""Tests of categories and known_kinds: the tab of each notification, for the kinds seen from 14 to 20 December
2026, and for names that the tables do not have."""
from __future__ import unicode_literals

import io
import re
import unittest

from zanju_an import categories, flash_list, known_kinds
from zanju_an.categories import (BATTLES, BY_FLAG, BY_NAME, BY_WORDS, EARNINGS, EXPENSES, OTHER, SPECIAL, SYSTEM,
                                 classify, decide)

ACTIONS = 'gui.shared.gui_items.items_actions.actions.'


class OrderTest(unittest.TestCase):
    """The strongest signal decides: a flag of the client, then an exact name, then words."""

    def test_the_type_of_a_message_decides_before_its_template(self):
        for tab, source, template in (
                (EARNINGS, 'premiumExtended', 'premiumChanged'), (SYSTEM, 'premiumExpired', 'premiumExpired'),
                (EXPENSES, 'autoMaintenance', 'ErrorSysMessage'),
                (EARNINGS, 'customizationProgress', 'notificationsCenterMessage_1'),
                (EARNINGS, 'client:LootBoxes', 'LootBoxesSysMessage'),
                (SPECIAL, 'client:GRINCH_EVENT_STATE', 'GrinchEventEndedMessage'),
                # These names say something else than they do.
                (SPECIAL, 'client:INTEGRATED_AUCTION_LOST_RATE', 'IntegratedAuctionLostErrorSysMessage'),
                (EARNINGS, 'client:Pause', 'PauseSysMessage'),
                (EARNINGS, 'client:ChallengesActivation', 'ChallengesActivationSysMessage'),
                # A new template of a known type.
                (EARNINGS, 'piggyBankSmashed', 'ReserveTwoErrorMessage')):
            self.assertEqual((tab, BY_FLAG), decide('MESSAGE', source, template), source)

    def test_the_template_decides_for_a_type_with_several_messages(self):
        for tab, source, template in (
                (BATTLES, 'battleResults', 'battleVictoryResult'), (EARNINGS, 'battleResults', 'specialReward'),
                (EARNINGS, 'client:GF_SM_TYPE', 'HOChallengeRewards'),
                (SYSTEM, 'invoiceReceived', 'DestroyAllPairsModifications')):
            self.assertEqual((tab, BY_NAME), decide('MESSAGE', source, template), template)

    def test_the_type_of_a_mission_reward_decides_also_for_a_new_event(self):
        for source in ('tokenQuests', 'hangarQuests', 'potapovQuestBonus', 'royaleQuests'):
            self.assertEqual((EARNINGS, BY_FLAG), decide('MESSAGE', source, 'SpringFairMessage', facts={'event': True}))

    def test_a_type_that_the_mod_inferred_does_not_decide(self):
        # The type of the last raw message stands in for some rewards of token quests.
        self.assertEqual((EARNINGS, BY_NAME), decide('MESSAGE', 'prestigeLevelChanged',
                                                     'WotPlusAttendanceRewardsSmall', facts={'inferred': True}))
        self.assertEqual((EARNINGS, BY_FLAG), decide('MESSAGE', 'prestigeLevelChanged', 'PrestigeLevelUpMessage'))

    def test_the_sign_of_an_amount_decides_between_earnings_and_expenses(self):
        # A credit and a charge of gold have one type and one template.
        for tab, sign in ((EARNINGS, 1), (EXPENSES, -1), (EARNINGS, 0)):
            self.assertEqual(tab, classify('MESSAGE', 'invoiceReceived', 'goldInvoiceReceived', facts={'sign': sign}))
        for tab, sign in ((EARNINGS, 1), (EXPENSES, -1)):
            self.assertEqual(tab, classify('MESSAGE', 'recertificationFinancial', 'RecertificationFinancialSysMessage',
                                           facts={'sign': sign}))
        # The other message of an invoice is about no money.
        self.assertEqual(SYSTEM, classify('MESSAGE', 'invoiceReceived', 'DestroyAllPairsModifications',
                                          facts={'sign': 1}))

    def test_a_name_that_no_table_has_is_a_guess(self):
        self.assertEqual((EARNINGS, BY_WORDS), decide('MESSAGE', 'client:SpringFair', 'SpringFairRewardMessage'))
        self.assertEqual((SYSTEM, BY_WORDS), decide('MESSAGE', 'client:Information', 'InformationSysMessage',
                                                    'gui.new.Thing.run'))


class TablesTest(unittest.TestCase):

    def test_each_name_is_in_one_tab(self):
        path = re.sub(r'\.py[co]$', '.py', known_kinds.__file__)
        with io.open(path, encoding='utf-8') as handle:
            tables = re.findall(r'(?ms)^([A-Z]+) = _\w+\(\{\n(.*?)^\}\)', handle.read())
        self.assertEqual(['TYPES', 'MESSAGES', 'TEMPLATES', 'SENDERS', 'PAUSES'], [name for name, _ in tables])
        for name, text in tables:
            if name in ('SENDERS', 'PAUSES'):
                # The functions stand under their modules, so one module can be in several tabs.
                continue
            lines = [line.strip() for line in text.splitlines()]
            names = [line for line in lines if line and not line.startswith('#') and "'" not in line]
            self.assertEqual([], sorted(set(line for line in names if names.count(line) > 1)), name)

    def test_the_tables_hold_only_tabs(self):
        for table in (known_kinds.TYPES, known_kinds.MESSAGES, known_kinds.TEMPLATES, known_kinds.SENDERS,
                      known_kinds.PAUSES):
            self.assertEqual(set(), set(table.values()) - set(categories.TABS))

    def test_a_kind_is_in_one_table(self):
        # The template of a system message is its type with SysMessage, so the type is enough. The template
        # tokenQuests has the name of a type, and battleResults brings it too.
        twice = [name for name in known_kinds.TEMPLATES
                 if 'client:' + name.replace('SysMessage', '') in known_kinds.MESSAGES or name in known_kinds.MESSAGES]
        self.assertEqual(['tokenQuests'], twice)


class BattleTest(unittest.TestCase):

    def test_the_results_of_every_mode_are_battles(self):
        self.assertEqual(BATTLES, classify('MESSAGE', 'battleResults', 'battleVictoryResult'))
        self.assertEqual(BATTLES, classify('MESSAGE', 'battleResults', 'battleDefeatResult'))
        # Winter Raid, 16 December 2026: a server type and a template of its own.
        self.assertEqual(BATTLES, classify('MESSAGE', 'grinchBattleResults', 'GrinchBattleResults'))
        # A mode that the rules do not name yet, by its server type.
        self.assertEqual(BATTLES, classify('MESSAGE', 'lastStandBattleResults', 'LastStandResultMessage'))

    def test_the_rewards_that_come_with_a_battle_are_earnings(self):
        for template in ('tokenQuests', 'specialReward', 'celebrityReward'):
            self.assertEqual(EARNINGS, classify('MESSAGE', 'battleResults', template), template)


class WordsTest(unittest.TestCase):
    """The general rules: they sort a name by its words, also a name that no table has."""

    def test_the_names_of_a_new_event_get_a_tab(self):
        # Invented names in the style of the client.
        cases = [
            (BATTLES, 'SpringFairBattleVictoryResult'), (EARNINGS, 'SpringFairMissionRewardMessage'),
            (EARNINGS, 'springCoinAccruedInvoiceReceived'), (EXPENSES, 'springCoinDebitedInvoiceReceived'),
            (EXPENSES, 'PurchaseForSpringCoinSysMessage'), (EXPENSES, 'SpringFairBuyTokenMessage'),
            (EARNINGS, 'SpringFairLevelUpMessage'), (EARNINGS, 'SpringFairStageCompletedMessage'),
            (SPECIAL, 'SpringFairStartMessage'), (SPECIAL, 'SpringFairSuspendedMessage'),
            (SPECIAL, 'SpringFairShopReminder'), (SPECIAL, 'SpringFairMessage'),
        ]
        for tab, template in cases:
            self.assertEqual(tab, classify('MESSAGE', '', template, facts={'event': True}), template)

    def test_the_names_of_a_new_feature_get_a_tab(self):
        cases = [
            (SYSTEM, 'GarageAssistantDisabledMessage'), (SYSTEM, 'GarageAssistantStartMessage'),
            (SYSTEM, 'VehicleLoanExpiredMessage'), (SYSTEM, 'NotEnoughTokensErrorSysMessage'),
            (EARNINGS, 'tokenReceivedAsGift'), (EXPENSES, 'UpgradeForCrystalSysMessage'),
            (EARNINGS, 'SellingForCrystalSysMessage'), (EARNINGS, 'WeeklyMissionCompletedMessage'),
            # A name that tells nothing is for the player to sort.
            (OTHER, 'GarageAssistantMessage'),
        ]
        for tab, template in cases:
            self.assertEqual(tab, classify('MESSAGE', '', template), template)

    def test_the_server_type_counts_when_the_template_tells_nothing(self):
        self.assertEqual(EARNINGS, classify('MESSAGE', 'weeklyMissionProgress', 'WeeklyMessage'))
        # The level of a decal, in the template for the news (CustomizationProgressFormatter).
        self.assertEqual(EARNINGS, classify('MESSAGE', 'customizationProgress', 'notificationsCenterMessage_1'))
        self.assertEqual(SYSTEM, classify('MESSAGE', 'notificationsCenter', 'notificationsCenterMessage_1'))

    def test_the_order_of_the_rules(self):
        cases = [
            # A reminder of a reward is no reward, and the end of a mission without one earns nothing.
            (SPECIAL, 'WinbackSelectableRewardReminder'), (SPECIAL, 'MapboxEndedNoRewardsMessage'),
            (EARNINGS, 'adventCalendarProgressionFinishedReward'),
            # A subscription is no step forward.
            (SYSTEM, 'WotPlusUnlockMessage'), (SYSTEM, 'WotPlusBattlePassEnabledMessage'),
            (EARNINGS, 'WotPlusAttendanceRewardsSmall'),
            (EARNINGS, 'PersonalMissionFailedMessage'), (EARNINGS, 'rankedRankQuest'),
            (SPECIAL, 'BlueprintsConvertSaleRestoreMessage'), (SYSTEM, 'CrewBooksConversionMessage'),
            (SYSTEM, 'IntegratedAuctionRateErrorSysMessage'), (SPECIAL, 'ChallengesStartNotification'),
        ]
        for tab, template in cases:
            self.assertEqual(tab, classify('MESSAGE', '', template), template)


class TemplateTest(unittest.TestCase):

    def test_kinds_with_one_purpose(self):
        cases = [
            (EARNINGS, 'prestigeLevelChanged', 'PrestigeLevelUpMessage'),
            (EARNINGS, 'personalMission4Quest', 'PersonalMission3Quest'),
            (EARNINGS, 'client:PowerLevel', 'PowerLevelSysMessage'),
            (EARNINGS, 'client:None', 'achievementEarningSingle'),
            (EARNINGS, 'customizationProgress', 'ProgressiveItemUpdatedMessage'),
            (EARNINGS, 'client:ResearchVehiclePostProgressionSteps', 'ResearchVehiclePostProgressionStepsSysMessage'),
            (EARNINGS, 'invoiceReceived', 'purchaseInvoiceReceived'),
            (EARNINGS, 'tokenQuests', 'adventCalendarQuestReward'),
            (EARNINGS, '', 'WotPlusAttendanceRewardsSmall'),
            (EARNINGS, 'client:LootBoxRewards', 'LootBoxRewardsSysMessage'),
            (EARNINGS, '', 'resourceCollectingMessage'),
            (EARNINGS, '', 'GrinchProgressionMissionRewardMessage'),
            (EARNINGS, 'client:None', 'HOSackOwnerMissionCompleted'),
            (EARNINGS, 'client:Selling', 'SellingSysMessage'),
            (EARNINGS, 'piggyBankSmashed', 'CurrencyReservesOpenedMessage'),
            (EARNINGS, 'client:Deconstructing', 'DeconstructingSysMessage'),
            # "WoT Premium Account extended.", and its end.
            (EARNINGS, 'premiumExtended', 'premiumChanged'),
            (SYSTEM, 'premiumExpired', 'premiumExpired'),
            (EXPENSES, 'autoMaintenance', 'RepairSysMessage'),
            (EXPENSES, 'autoMaintenance', 'PurchaseForCreditsSysMessage'),
            (EXPENSES, 'client:PurchaseForCredits', 'PurchaseForCreditsSysMessage'),
            (EXPENSES, 'client:PurchaseForCrystal', 'PurchaseForCrystalSysMessage'),
            (EXPENSES, 'client:FinancialTransactionWithCredits', 'FinancialTransactionWithCreditsSysMessage'),
            (EXPENSES, 'client:BuyPostProgressionModForCredits', 'BuyPostProgressionModForCreditsSysMessage'),
            (SYSTEM, 'client:DismantlingForFreeWotPlus', 'DismantlingForFreeWotPlusSysMessage'),
            (SYSTEM, 'fortEvent', 'fortReserveActivatedMessage'),
            (SYSTEM, 'fortEvent', 'fortMessageWarning'),
            (SYSTEM, 'goodieRemoved', 'boosterEnded'),
        ]
        for tab, source, template in cases:
            self.assertEqual(tab, classify('MESSAGE', source, template), template)

    def test_a_family_of_templates_by_its_name(self):
        self.assertEqual(EARNINGS, classify('MESSAGE', 'invoiceReceived', 'goldAccruedInvoiceReceived'))
        self.assertEqual(EXPENSES, classify('MESSAGE', 'invoiceReceived', 'goldDebitedInvoiceReceived'))
        self.assertEqual(EXPENSES, classify('MESSAGE', 'client:PurchaseForGold', 'PurchaseForGoldSysMessage'))
        self.assertEqual(EARNINGS, classify('MESSAGE', 'client:Selling', 'MultipleSellingSysMessage'))
        self.assertEqual(EXPENSES, classify('MESSAGE', 'client:DismantlingForGold', 'DismantlingForGoldSysMessage'))

    def test_a_currency_update_goes_by_the_sign_of_its_amount(self):
        self.assertEqual(EARNINGS, classify('MESSAGE', 'currencyUpdate', 'currencyUpdate', facts={'sign': 1}))
        self.assertEqual(EXPENSES, classify('MESSAGE', 'currencyUpdate', 'currencyUpdate', facts={'sign': -1}))
        self.assertEqual(OTHER, classify('MESSAGE', 'currencyUpdate', 'currencyUpdate'))

    def test_automatic_repair_and_resupply_are_expenses_also_when_they_fail(self):
        for template in ('RepairSysMessage', 'PurchaseForCreditsSysMessage', 'ErrorSysMessage', 'WarningSysMessage'):
            self.assertEqual(EXPENSES, classify('MESSAGE', 'autoMaintenance', template), template)


class EventTest(unittest.TestCase):
    """The Battle Pass and the loot boxes: announcements, rewards and purchases."""

    def test_the_families_of_the_battle_pass_and_the_loot_boxes(self):
        cases = [
            (SPECIAL, 'BattlePassDefaultSysMessage'), (SPECIAL, 'BattlePassExtraStartSysMessage'),
            (SPECIAL, 'BattlePassSeasonEndMessage'), (SPECIAL, 'BattlePassSwitchChapterReminder'),
            (SPECIAL, 'LootBoxSystemStartSysMessage'), (SPECIAL, 'LootBoxSystemFinishSysMessage'),
            (EARNINGS, 'BattlePassRewardSysMessage'), (EARNINGS, 'BattlePassDefaultRewardMessage'),
            (EARNINGS, 'BattlePassRewardWithProgressionButtonMessage'), (EARNINGS, 'BattlePassStyleReceivedMessage'),
            (EARNINGS, 'LootBoxSystemRewardsSysMessage'), (EARNINGS, 'LootBoxSystemAutoOpenMessage'),
            (EARNINGS, 'LootBoxesSysMessage'), (EARNINGS, 'WtEventLootBoxesAutoOpenMessage'),
            (EXPENSES, 'BattlePassBuySysMessage'), (EXPENSES, 'BattlePassBuyMultipleMessage'),
            (EXPENSES, 'LootBoxGoldTransactionSysMessage'), (EARNINGS, 'BattlePassReachedCapMessage'),
            (SYSTEM, 'WotPlusBattlePassEnabledMessage'),
        ]
        for tab, template in cases:
            source = 'client:' + template.replace('SysMessage', '')
            self.assertEqual(tab, classify('MESSAGE', source, template), template)
        # Holiday Ops: the challenge, its rewards, its shop and its announcements.
        for tab, template in ((EARNINGS, 'HOChallengeRewards'), (EARNINGS, 'HOSackRareLoot'),
                              (EXPENSES, 'NyBuyToyGoldSysMessage'), (SPECIAL, 'marketplaceAvailable'),
                              (SPECIAL, 'resourcesConvertedMessage')):
            self.assertEqual(tab, classify('MESSAGE', 'client:None', template, facts={'event': True}), template)
        # The start of the loot box event of 18 December 2026 has a type of its own.
        self.assertEqual(SPECIAL, classify('LOOTBOX_SYSTEM_START', '', 'LootBoxSystemStartSysMessage'))
        self.assertEqual(SPECIAL, classify('LOOTBOX_SYSTEM_START', '', ''))


class SenderTest(unittest.TestCase):

    def test_a_class_that_inherits_a_function_sends_under_its_own_name(self):
        # All actions on a vehicle share _showResult. "Second slot category assignment is now available" is a step
        # of the field modifications, and "The Firepower category ... successfully assigned" is an action.
        for expected, sender in (
                ((EARNINGS, BY_NAME), ACTIONS + 'PurchasePostProgressionSteps._showResult'),
                ((SYSTEM, BY_NAME), ACTIONS + 'SetEquipmentSlotType._showResult'),
                # The two classes differ, so a new one is a guess.
                ((SYSTEM, BY_WORDS), ACTIONS + 'PolishVehicleAction._showResult'),
                # All known classes with this function are system, so a new one is too.
                ((SYSTEM, BY_NAME), 'gui.prb_control.entities.base.squad.actions_handler.BalancedSquadActionsHandler.'
                 '_showInviteSentMessage')):
            found = decide('MESSAGE', 'client:InformationHeader', 'InformationHeaderSysMessage', sender)
            self.assertEqual(expected, found, sender)

    def test_the_title_of_a_receipt_counts_before_the_sender(self):
        # The crew books for retired crew members come with the title "Receipt".
        sender = ACTIONS + 'ConvertJunkTankmenAction.doAction'
        self.assertEqual(SYSTEM, classify('MESSAGE', 'client:Information', 'InformationSysMessage', sender))
        self.assertEqual(EARNINGS, classify('MESSAGE', 'client:Information', 'InformationSysMessage', sender,
                                            facts={'receipt': 1}))

    def test_a_catch_all_message_goes_by_its_sender(self):
        cases = [
            (SYSTEM, 'client:Warning', 'WarningSysMessage', 'gui.login.Manager.Manager._showSecurityMessage'),
            (SYSTEM, 'client:GameGreeting', 'GameGreetingSysMessage',
             'gui.Scaleform.SystemMessagesInterface.SystemMessagesInterface.__onConnected'),
            (EARNINGS, 'client:InformationHeader', 'InformationHeaderSysMessage',
             'gui.shared.gui_items.items_actions.actions.PurchasePostProgressionSteps._showResult'),
            (EARNINGS, 'client:InformationHeader', 'InformationHeaderSysMessage',
             'notification.listeners.VehiclePostProgressionUnlockListener.__onVehicleBecomeElite'),
            (SYSTEM, 'client:Information', 'InformationSysMessage',
             'gui.shared.gui_items.items_actions.actions._pushGroupedMessages'),
            (SYSTEM, 'client:Information', 'InformationSysMessage',
             'gui.shared.gui_items.items_actions.actions.ActivateBoosterAction.doAction'),
            # The actions on a crew (18 December 2026).
            (SYSTEM, 'client:Information', 'InformationSysMessage',
             'gui.shared.gui_items.items_actions.actions.TankmanDismissAction.doAction'),
            (SYSTEM, 'client:Information', 'InformationSysMessage',
             'gui.shared.gui_items.items_actions.actions.TmanAddSkillsAction.doAction'),
            (SYSTEM, 'client:Information', 'InformationSysMessage',
             'gui.shared.gui_items.items_actions.actions.FillAllTankmenSkillsAction.doAction'),
            (SYSTEM, 'client:Information', 'InformationSysMessage',
             'gui.shared.gui_items.items_actions.actions.UseCrewBookAction.doAction'),
            (SYSTEM, 'client:MediumInfo', 'MediumInfoSysMessage', 'gui.shared.gui_items.processors.'
             'veh_post_progression.SwitchPrebattleAmmoPanelAvailability._successHandler'),
            (EARNINGS, 'client:InformationHeader', 'InformationHeaderSysMessage',
             'holiday_ops.gui.game_control.friend_service_controller.FriendServiceController.collectFriendResources'),
        ]
        for tab, source, template, sender in cases:
            self.assertEqual(tab, classify('MESSAGE', source, template, sender), sender)

    def test_the_actions_on_a_vehicle_and_its_crew_are_system(self):
        # The list of .tmp/other.txt (18 December 2026): the purchase of a vehicle with a new crew.
        cases = [
            (SYSTEM, 'holiday_ops.gui.impl.lobby.popovers.select_vehicle_for_discount_popover.'
             'SelectVehicleForDiscountPopover.__onSelectVehicle'),
            (EARNINGS, 'gui.shared.gui_items.processors.vehicle.showVehicleReceivedResultMessages'),
            (SYSTEM, 'gui.impl.lobby.crew.dialogs.recruit_window.recruit_dialog.'
             'TokenRecruitDialog._unpackTokenRecruit'),
            (SYSTEM, 'gui.impl.lobby.crew.dialogs.recruit_window.recruit_dialog.TokenRecruitDialog._equipTankman'),
            (SYSTEM, 'gui.impl.lobby.crew.dialogs.perks_reset_dialog.PerksResetDialog.__processReset'),
            (SYSTEM, 'gui.shared.gui_items.items_actions.actions.'
             'BuyAndInstallWithOptionalSellItemAction.buyAndInstallItem'),
            (SYSTEM, 'gui.shared.gui_items.processors.vehicle.tryToLoadDefaultShellsLayout'),
        ]
        for tab, sender in cases:
            self.assertEqual(tab, classify('MESSAGE', 'client:Information', 'InformationSysMessage', sender), sender)

    def test_the_translations_of_the_sender_sort_a_free_text(self):
        # "Reward claimed. Bonds added: 250" of Winter Raid landed in other on 18 December 2026.
        sender = 'grinch_progression.gui.shared.gui_items.processors.processors.OpenStepForChapter._successHandler'
        facts = {'event': True, 'names': ['grinch_progression.notification.board.rewardClaim.header']}
        self.assertEqual(EARNINGS, classify('MESSAGE', 'client:InformationHeader', 'InformationHeaderSysMessage',
                                            sender, facts=facts))
        cases = [
            (EARNINGS, 'holiday_ops.gui.impl.lobby.glade.ho_glade_view.HOGladeView.__onLevelUp',
             ['system_messages.holidayOps.objectLevelUp.header']),
            (SPECIAL, 'holiday_ops.gui.impl.lobby.hangar_name.hangar_name_view.HangarNameView.__applyName',
             ['holiday_ops.notification.cityNameChanged.header']),
            (SPECIAL, 'holiday_ops.gui.game_control.ho_controller.HolidayOpsController.hangToy', []),
        ]
        for tab, sender, names in cases:
            facts = {'event': True, 'names': names}
            self.assertEqual(tab, classify('MESSAGE', 'client:Information', 'InformationSysMessage', sender,
                                           facts=facts), sender)

    def test_the_personal_missions_are_earnings_also_when_the_player_pauses_one(self):
        view = 'gui.Scaleform.daapi.view.lobby.missions.'
        details = view + 'personal.personal_missions_details_container_view.PersonalMissionDetailsContainerView.'
        for sender in (details + '_selectMission', details + '_pauseMission', view + 'missions_helper.switchCampaign',
                       view + 'missions_helper.processOperation',
                       'gui.impl.lobby.personal_missions_30.main_view.MainView.__switchCampaign'):
            self.assertEqual(EARNINGS, classify('MESSAGE', 'client:Information', 'InformationSysMessage', sender),
                             sender)

    def test_the_pause_of_an_event_is_special_although_the_client_sends_it_as_an_error(self):
        listeners = 'notification.listeners.BattlePassListener.'
        for tab, template, sender, names in (
                # "Battle Pass is temporarily unavailable due to maintenance.", and then "is available again".
                (SPECIAL, 'ErrorSimpleSysMessage', listeners + '__pushPause',
                 ['system_messages.battlePass.switch_pause.body']),
                (SPECIAL, 'WarningSysMessage', listeners + '__pushEnabled',
                 ['system_messages.battlePass.switch_enabled.body']),
                (SYSTEM, 'ErrorSimpleSysMessage', 'gui.somewhere.Maps.__onSwitch',
                 ['system_messages.maps_black_list.switch_off.body']),
                (SYSTEM, 'ErrorSysMessage', 'gui.battle_pass.View._select',
                 ['system_messages.battlePass.switchChapter.error']),
                # A failed action is no pause.
                (SYSTEM, 'ErrorSysMessage',
                 'gui.game_control.challenges_controller.ChallengesController.activateChallenge', [])):
            self.assertEqual(tab, classify('MESSAGE', 'client:ErrorSimple', template, sender, facts={'names': names}),
                             sender)

    def test_a_free_text_of_the_main_client_is_system(self):
        cases = ['gui.Scaleform.daapi.view.lobby.LobbyView.LobbyView.__handleScreenShotMade',
                 'gui.somewhere.new.function',
                 # A purchase has a template of its own, so this is about something else.
                 'gui.shared.gui_items.items_actions.actions.BuyBoosterAction.doAction',
                 # These names tell only what the client got.
                 'messenger.gui.Scaleform.lobby_entry.LobbyEntry.__me_onRewardReceived',
                 'Avatar.PlayerAvatar.receiveEmptyBattleResults']
        for sender in cases:
            self.assertEqual(SYSTEM, classify('MESSAGE', 'client:Warning', 'WarningSysMessage', sender), sender)
        # Without a sender nothing tells what it is.
        self.assertEqual(OTHER, classify('MESSAGE', 'client:Information', 'InformationSysMessage'))

    def test_an_error_is_system_also_for_an_event(self):
        facts = {'event': True, 'names': ['grinch_progression.notification.reward.error']}
        for template in ('ErrorSysMessage', 'ErrorSimpleSysMessage', 'ErrorHeaderSysMessage', 'BoxErrorSysMessage'):
            self.assertEqual(SYSTEM, classify('MESSAGE', 'client:Error', template,
                                              'grinch_progression.x.Y._errorHandler', facts=facts), template)


class ReceiptTest(unittest.TestCase):

    def test_a_receipt_is_earnings_also_from_a_web_notification(self):
        # "Receipt Date: ... Points of Duty added: 25 Industrial Resource added: 100", 17 December 2026.
        self.assertEqual(EARNINGS, classify('WGNC_POP_UP', 'wgnc:clan_supply', 'wgncNotification_v2',
                                            facts={'receipt': 1}))
        self.assertEqual(SYSTEM, classify('WGNC_POP_UP', 'wgnc:tour', 'wgncNotification_v2'))
        # A catch-all message of the client with the title of a receipt.
        self.assertEqual(EARNINGS, classify('MESSAGE', 'client:InformationHeader', 'InformationHeaderSysMessage',
                                            'gui.somewhere.new', facts={'receipt': 1}))
        # A rule of its own wins over the title.
        self.assertEqual(EXPENSES, classify('MESSAGE', 'invoiceReceived', 'goldDebitedInvoiceReceived',
                                            facts={'receipt': 1}))

    def test_the_gifts_of_the_pet_are_earnings(self):
        # A gift that the player claimed in the window of the pet event.
        self.assertEqual(EARNINGS, classify('MESSAGE', 'client:PET_SYSYEM_EVENT_ITEMS_AWARD',
                                            'PetSystemEventsItemsReceived',
                                            'gui.impl.lobby.pet_system.event_view.EventView.__pushItemNotification'))
        self.assertEqual(EARNINGS, classify('MESSAGE', '', 'PetSystemEventsCreditsReceived'))


class TypeTest(unittest.TestCase):

    def test_invitations_reminders_and_offers_are_system(self):
        for type_name, template in (('INVITE', 'invite'), ('RECRUIT_REMINDER', 'RecruitReminder'),
                                    ('WGNC_POP_UP', 'wgncNotification_v2'), ('FRIENDSHIP_RQ', ''),
                                    ('EXCHANGE_RATE_GOLD_DISCOUNT', '')):
            self.assertEqual(SYSTEM, classify(type_name, '', template), type_name)

    def test_the_cards_of_the_limited_events_are_special(self):
        # The player asked on 17 December 2026 for a tab of their own, with the exchange of the
        # tokens for years of service.
        for type_name, template in (('SENIORITY_AWARDS_TOKENS', 'SeniorityAwardsTokens'),
                                    ('SENIORITY_AWARDS_VEHICLE_SELECTION', ''),
                                    ('HO_RESOURCE_REMINDER', 'HOResourcesReminder'),
                                    ('HO_FRIEND_RESOURCE_REMINDER', 'HOResourcesReminder'),
                                    ('ADVENT_CALENDAR_DOORS_AVAILABLE', 'AdventCalendarHODoorsAvailable'),
                                    ('CHALLENGES_REMINDER', ''), ('OPEN_BUNDLE_ENTRY', '')):
            self.assertEqual(SPECIAL, classify(type_name, '', template), type_name)
        # The battles and the rewards of an event stay in their tabs.
        self.assertEqual(BATTLES, classify('MESSAGE', 'grinchBattleResults', 'GrinchBattleResults'))
        self.assertEqual(EARNINGS, classify('MESSAGE', 'tokenQuests', 'adventCalendarQuestReward'))

    def test_a_perk_to_choose_is_earnings_and_an_unknown_type_is_other(self):
        self.assertEqual(EARNINGS, classify('VEH_SKILL_TREE_PERK_AVAILABLE', '', 'SkillTreePerkAvailableNotification'))
        self.assertEqual(OTHER, classify('type 77', '', ''))

    def test_a_new_type_goes_by_the_words_of_its_name(self):
        self.assertEqual(SYSTEM, classify('SERVICE_RECORD_REMINDER', '', ''))
        self.assertEqual(SPECIAL, classify('SPRING_FAIR_SHOP_AVAILABLE', '', '',
                                           'spring_fair.notification.listeners.X.add', facts={'event': True}))
        self.assertEqual(EARNINGS, classify('VEHICLE_OBTAINED', '', ''))


class ModTest(unittest.TestCase):

    def test_the_messages_of_a_mod_are_system_unless_they_add_something(self):
        self.assertEqual(SYSTEM, classify('MESSAGE', 'client:GameGreeting', 'GameGreetingSysMessage',
                                          'gui.maneuverspro.notifications.__notify', 'maneuverspro'))
        self.assertEqual(SYSTEM, classify('MESSAGE', 'client:Information', 'InformationSysMessage',
                                          'gui.mods.mod_auto_pet_claim._kickoff', 'pet.auto.claim'))
        # "Pet synergy activated automatically." has the look of a completed personal mission, which is earnings
        # when the game sends it.
        self.assertEqual(EARNINGS, classify('MESSAGE', 'client:PmActionCompleted', 'PmActionCompletedSysMessage'))
        self.assertEqual(SYSTEM, classify('MESSAGE', 'client:PmActionCompleted', 'PmActionCompletedSysMessage',
                                          'gui.mods.mod_auto_pet_claim._pushSystemMessage', 'pet.auto.claim'))
        # "Pet gift claimed" has the look of a step of the pet.
        self.assertEqual(EARNINGS, classify('MESSAGE', 'client:PetAutoClaimGift', 'PetSystemSynergyLevelUpMessage',
                                            'gui.mods.mod_auto_pet_claim._pushSystemMessage', 'pet.auto.claim'))
        # A mod with the template of a sale, of a purchase, or with the title of a receipt.
        for tab, template, facts in ((EARNINGS, 'SellingSysMessage', {}), (EXPENSES, 'PurchaseForGoldSysMessage', {}),
                                     (EARNINGS, 'InformationSysMessage', {'receipt': 1})):
            source = 'client:' + template.replace('SysMessage', '')
            self.assertEqual(tab, classify('MESSAGE', source, template, '', 'some.mod', facts), template)
        # "Clan Supply rewards claimed automatically.": the receipt of the claim is a notification of
        # its own (17 December 2026).
        self.assertEqual(SYSTEM, classify('MESSAGE', 'client:Information', 'InformationSysMessage',
                                          'gui.mods.mod_clanrewardsautoclaim.ClanRewardsAutoClaim._claimRewards',
                                          'Aslain.ClanRewardsAutoClaim'))


class TabsTest(unittest.TestCase):

    def test_the_tabs_are_in_the_order_of_the_player(self):
        self.assertEqual(('battles', 'earnings', 'expenses', 'special', 'system', 'other'), categories.TABS)
        self.assertEqual(categories.TABS, tuple(tab for tab, _ in flash_list.TAB_LABELS))


if __name__ == '__main__':
    unittest.main()
