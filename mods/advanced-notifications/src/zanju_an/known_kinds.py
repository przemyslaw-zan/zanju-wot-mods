# -*- coding: utf-8 -*-
"""The tab of each kind of notification, read from the code of client 2.4.2.2.

Each kind is in one table, by the strongest signal that decides it alone (categories.py reads them in this
order). To move a kind to another tab, move its line. To move one message of a type with several
messages, remove the type and add the templates of all its messages to TEMPLATES.

* TYPES: the notification types other than a message (notification/settings.py).
* MESSAGES: the types of a message: a type of the server (SYS_MESSAGE_TYPE), or `client:` and a
  type of the client. A type is here only if all its messages go to one tab.
* TEMPLATES: the templates of the other messages (messenger.xml). For example battleResults brings
  the result of a battle, and also the rewards of missions.
* SENDERS: the functions that send a free text, under their modules. A free text has a type and a
  template that tell nothing, such as Information. A class that inherits a function sends under its
  own name, so the class counts when two classes of a module differ.
* PAUSES: the functions that tell the pause of an event. The client sends that as an error, and any
  other error goes to system.

The player chose these tabs from 16 to 20 December 2026: research, missions, their rewards and the
Currency Reserve in earnings, the tokens for years of service and the starts of the Battle Pass and
of the box events in special, and the crew, the Personal Reserves, the free demounting and the
invitations in system. The other tabs follow these choices.
"""
from __future__ import absolute_import


def _lines(text):
    """The lines of a table with their indents. A line with # is a heading."""
    lines = [line.rstrip() for line in text.splitlines()]
    return [(len(line) - len(line.lstrip()), line.strip())
            for line in lines if line and not line.lstrip().startswith(u'#')]


def _names(groups):
    """{tab: lines} -> {name: tab}."""
    return dict((name, tab) for tab, text in groups.items() for _, name in _lines(text))


def _place_of(sender):
    """(module, function) of a sender such as `gui.x.Class.function`."""
    parts = sender.split(u'.')
    has_class = len(parts) > 2 and parts[-2].lstrip(u'_')[:1].isupper()
    return u'.'.join(parts[:-2 if has_class else -1]), parts[-1]


def _senders(groups):
    """{tab: modules, each with its functions in the lines below} -> {sender: tab}. The key (module,
    function) stands for all classes of a module, if they have one tab."""
    senders, places = {}, {}
    for tab, text in groups.items():
        lines = _lines(text)
        margin, module = lines[0][0], u''
        for indent, name in lines:
            if indent == margin:
                module = name
                continue
            sender = u'%s.%s' % (module, name)
            senders[sender] = tab
            places.setdefault(_place_of(sender), set()).add(tab)
    senders.update((place, tabs.pop()) for place, tabs in places.items() if len(tabs) == 1)
    return senders


def of_sender(table, sender):
    """The tab of a sender in SENDERS or PAUSES, or None."""
    sender = sender or u''
    return table.get(sender) or table.get(_place_of(sender))


TYPES = _names({
    u'earnings': u'''
        FREE_XP_VEHICLE_OBTAINED
        VEH_SKILL_TREE_PERK_AVAILABLE
    ''',
    u'special': u'''
        ADVENT_CALENDAR_DOORS_AVAILABLE
        AUCTION_STAGE_FINISH
        AUCTION_STAGE_START
        BATTLE_PASS_SWITCH_CHAPTER_REMINDER
        CHALLENGES_REMINDER
        CHALLENGES_START
        HO_FRIEND_RESOURCE_COLLECTING_AVAILABLE
        HO_FRIEND_RESOURCE_REMINDER
        HO_MARKETPLACE_AVAILABLE
        HO_NO_FRIENDS_REMINDER
        HO_RESOURCE_REMINDER
        HO_SACK_OWNER_REMINDER
        LOOTBOX_SYSTEM_START
        OPEN_BUNDLE_ENTRY
        OTG_REWARD_AVAILABLE
        RESOURCE_WELL_START
        SENIORITY_AWARDS_QUEST
        SENIORITY_AWARDS_TOKENS
        SENIORITY_AWARDS_VEHICLE_SELECTION
    ''',
    u'system': u'''
        BATTLE_MATTERS_TASK_REMINDER
        CLAN_APP
        CLAN_APP_ACTION
        CLAN_APPS
        CLAN_INVITE
        CLAN_INVITE_ACTION
        CLAN_INVITES
        COLLECTIONS_ENTRY
        COLLECTIONS_RENEW
        COMP7_OFFER_TOKENS
        EMAIL_CONFIRMATION_REMINDER
        EXCHANGE_RATE_GOLD_DISCOUNT
        EXCHANGE_RATE_XP_DISCOUNT
        FRIENDSHIP_RQ
        INVITE
        MISSING_EVENTS
        PRESTIGE_FIRST_ENTRY
        PROGRESSIVE_REWARD
        RECRUIT_REMINDER
        WGNC_POP_UP
        WINBACK_SELECTABLE_REWARD_AVAILABLE
    ''',
})

MESSAGES = _names({
    u'battles': u'''
        # Server types
        prbArenaFinish
        prbDestruction
    ''',
    u'earnings': u'''
        # Server types
        achievementReceived
        battlePassReachedCap
        battlePassReward
        battlePassStyleRecieved
        battlePassUseNonChapterPoints
        BRProgressionNotification
        collectibleVehiclesUnlocked
        collectionsItems
        collectionsReward
        crewBooksConversion
        customization2dProgressionChanged
        customizationProgress
        customizationProgressionChanged
        dedicationReward
        dogTagsGradingChange
        dogTagsUnlockComponent
        epicLevelUp
        giftReceived
        hangarQuests
        lootBoxesAutoOpenReward
        lsProgressPointsMessage
        personalMission3Quest
        personalMission4Quest
        personalMissionFailed
        petAdded
        petSynergyMax
        petSynergyUp
        piggyBankSmashed
        postProgressionCompleted
        postProgressionUnlocked
        potapovQuestBonus
        premiumBought
        premiumChanged
        premiumExtended
        prestigeLevelChanged
        prestigeMilestoneReward
        progressiveReward
        rankedQuests
        resourceWellReward
        royaleQuests
        serverDowntimeCompensation
        skillsCrewBoostersConversion
        tokenQuests
        vehicleRented
        # System messages of the client (SM_TYPE)
        client:BattlePassReward
        client:ChallengesActivation
        client:ChallengesFreeRestart
        client:ChallengesKingReward
        client:CollectionItems
        client:CollectionRewards
        client:Deconstructing
        client:LootBoxes
        client:LootBoxRewards
        client:LootBoxSystemRewards
        client:lsDifficultyOpenMessage
        client:MultipleSelling
        client:OfferGiftBonuses
        client:OpenBundleRewards
        client:Pause
        client:PmActionCompleted
        client:PmActionCompletedHonor
        client:PmActiveOperation
        client:PowerLevel
        client:RecruitGift
        client:ResearchVehiclePostProgressionSteps
        client:Selling
        client:SellingForGold
        client:SimpleGift
        client:SkinCompensation
        client:tokenWithMarkAcquired
        client:VehicleSkillTreePerksResearched
        # Other messages of the client (SCH_CLIENT_MSG_TYPE)
        client:ACHIEVEMENTS20_EARNING_SM_TYPE
        client:ACHIEVEMENTS20_SM_TYPE
        client:BATTLE_MATTERS_BATTLE_AWARD
        client:BATTLE_MATTERS_TOKEN_AWARD
        client:COLLECTOR20_REWARD_RECEIVED
        client:COMP7_LIGHT_PROGRESSION_NOTIFICATIONS
        client:FUN_RANDOM_PROGRESSION
        client:GRINCH_CONGRATULATIONS_MESSAGE
        client:GRINCH_EVENT_PROGRESSION
        client:HO_COLLECTING_MESSAGE
        client:HO_COLLECTION_REWARD_MESSAGE
        client:HO_GUEST_QUEST_COMPLETED_MESSAGE
        client:MAPBOX_PROGRESSION_REWARD
        client:OTG_ADDITIONAL_REWARDS_RECEIVED
        client:OTG_COLLECTOR_REWARDS_RECEIVED
        client:OTG_VEHICLES_RECEIVED
        client:OTG_WDR_COMPENSATION_RECEIVED
        client:PET_SYSTEM_EVENT_CREDITS_AWARD
        client:PET_SYSYEM_EVENT_ITEMS_AWARD
        client:SACK_BUNDLE_REWARDS_MESSAGE
        client:WINBACK_BATTLERESULTS_REWARD
        client:WINBACK_SELECTABLE_REWARD
    ''',
    u'expenses': u'''
        # Server types
        autoMaintenance
        battlePassBought
        lsAutoMaintenance
        petBuy
        recertificationFinancial
        # System messages of the client (SM_TYPE)
        client:BattlePassBuy
        client:BuyPostProgressionModForCredits
        client:ChallengesPaidRestart
        client:ChangeSlotCategory
        client:CustomizationForCredits
        client:CustomizationForGold
        client:DismantlingForBpcoin
        client:DismantlingForCredits
        client:DismantlingForCrystal
        client:DismantlingForDemountKit
        client:DismantlingForEquipCoin
        client:DismantlingForGold
        client:FinancialTransactionWithCredits
        client:FinancialTransactionWithGold
        client:FinancialTransactionWithGoldHeader
        client:LootBoxCreditsTransaction
        client:LootBoxCrystalTransaction
        client:LootBoxGoldTransaction
        client:lsPurchaseBundleForGold
        client:NyBuyToyCredits
        client:NyBuyToyGold
        client:PurchaseForBpcoin
        client:PurchaseForCredits
        client:PurchaseForCrystal
        client:PurchaseForEventCoin
        client:PurchaseForGold
        client:PurchaseForGoldAndCredits
        client:PurchaseForMoney
        client:RecertificationFinancial
        client:RentOfStyleIsAlmostExpiredAutoprolongationOFF
        client:RentOfStyleIsAlmostExpiredAutoprolongationON
        client:RentOfStyleIsExpired
        client:Repair
        client:Restore
        client:UpgradeForCredits
        client:UpgradeForEquipCoins
        # Other messages of the client (SCH_CLIENT_MSG_TYPE)
        client:HO_CURRENCY_FINANCIAL_OPERATION_MESSAGE
        client:HO_SACK_BOUGHT_MESSAGE
        client:MASTERY_PURCHASED_MESSAGE
    ''',
    u'special': u'''
        # Server types
        battlePassPostProgressionActivated
        battlePassPostProgressionPaused
        battlePassSeasonEnd
        epicSeasonEnd
        resourceWellNoVehicles
        resourceWellOperation
        # System messages of the client (SM_TYPE)
        client:BattlePassActivateChapter
        client:BattlePassDefault
        client:BattlePassExtraFinish
        client:BattlePassExtraStart
        client:BattlePassExtraWillEndSoon
        client:BattlePassGameModeEnabled
        client:BattlePassSwitchChapter
        client:ChallengesReminder
        client:CollectionsDisabled
        client:CollectionsEnabled
        client:CollectionStart
        client:Comp7ShopItemsAvailableForRank
        client:IntegratedAuctionBelowCompetitiveRate
        client:IntegratedAuctionLostError
        client:IntegratedAuctionOperation
        client:LootBoxSystemDisabled
        client:LootBoxSystemEnabled
        client:LootBoxSystemFinish
        client:LootBoxSystemStart
        client:NewYearGiftMachineAvailable
        client:OpenBundleFinish
        client:OpenBundleReminder
        client:OpenEventBoards
        client:PeriodicBattlesAvailable
        client:PeriodicBattlesNotSet
        client:PrimeTime
        client:ResourceWellEnd
        client:ResourceWellStart
        # Other messages of the client (SCH_CLIENT_MSG_TYPE)
        client:ACTION_NOTIFY_TYPE
        client:BLUEPRINTS_CONVERT_SALE
        client:FUN_RANDOM_NOTIFICATIONS
        client:GRINCH_EVENT_STATE
        client:HO_RESOURCES_CONVERTED_MESSAGE
        client:INTEGRATED_AUCTION_LOST_RATE
        client:MAPBOX_EVENT_ENDED
        client:MAPBOX_EVENT_STARTED
        client:MAPBOX_SURVEY_AVAILABLE
        client:TECH_TREE_ACTION_DISCOUNT
    ''',
    u'system': u'''
        # Server types
        accountTypeChanged
        adminTextMessage
        blackMapRemoved
        bonusExcludedMap
        clanEvent
        customizationChanged
        enhancementRemoved
        enhancementsWiped
        enhancementsWipedOnVehicles
        externalVehicleRentExpired
        externalVehicleRentStarted
        fairplay
        fortEvent
        goldReserveIsFull
        goodieDisabled
        goodieEnabled
        goodieRemoved
        goodiesExpired
        hoErrorNotification
        mentorAssignmentUsed
        notificationsCenter
        passiveXPActivated
        passiveXPDeactivated
        passiveXPDeactivateDueToPostProgression
        passiveXPIncompatibleCrew
        passiveXPIncompatibleCrewNewDay
        passiveXPNoTank
        passiveXPSwitched
        piggyBankCreditsFull
        piggyBankFreeXpFull
        prbKick
        prbVehicleKick
        prbVehicleKickFilter
        prbVehicleKickFromSquad
        prbWrongEnqueueDataKick
        premiumExpired
        prestigeMilestoneRewardError
        recertificationAvailability
        recertificationReset
        recertificationResetUsed
        rentalsExpired
        serverReboot
        serverRebootCancelled
        telecomMergeResults
        telecomOrderUpdated
        vehicleCamouflageTimedOut
        vehicleGroupLocked
        vehicleGroupUnlocked
        vehiclePlayerEmblemTimedOut
        vehiclePlayerInscriptionTimedOut
        vehTypeLockExpired
        wotPlusExcludedVehicleEnabled
        wotPlusExcludedVehicleExpired
        wotPlusExpired
        wotPlusProBoostActivated
        wotPlusProBoostDeactivated
        wotPlusProBoostDisabled
        wotPlusProBoostEnabled
        wotPlusProBoostSwitch
        wotPlusRenewed
        wotPlusUpgrade
        # System messages of the client (SM_TYPE)
        client:BoxError
        client:CollectionRenew
        client:CollectionsEntry
        client:DismantlingForFreeWotPlus
        client:FairplayViolation
        client:FeatureSwitcherOff
        client:FeatureSwitcherOn
        client:FortificationStartUp
        client:FreeXpReserveDisabledMessage
        client:FreeXpReserveEnabledMessage
        client:GameGreeting
        client:IntegratedAuctionRateError
        client:MentorAssignment
        client:NotEnoughBerthError
        client:PaymentMethodLink
        client:PaymentMethodLinkWgnc
        client:PaymentMethodUnlink
        client:PaymentMethodUnlinkWgnc
        client:RecertificationAvailabilityOff
        client:RecertificationAvailabilityOn
        client:RecertificationInformation
        client:RecertificationResetUsed
        client:Remove
        # Other messages of the client (SCH_CLIENT_MSG_TYPE)
        client:AOGAS_NOTIFY_TYPE
        client:FREE_XP_RESERVE_SWITCH
        client:KOREA_PARENTAL_CONTROL_TYPE
        client:PERSONAL_RESERVES_FIRST_LOGIN
        client:PERSONAL_RESERVES_SOON_EXPIRATION
        client:PREMIUM_ACCOUNT_EXPIRY_MSG
        client:WOTPLUS_FEATURE_DISABLED
        client:WOTPLUS_SUBSCRIPTION_UNLOCKED
        client:WOTPLUS_SWITCH
    ''',
})

TEMPLATES = _names({
    u'battles': u'''
        # The main game
        battleDefeatResult
        battleDrawGameResult
        battleVictoryResult
        mapsTrainingDefeatResult
        mapsTrainingVictoryResult
        # Frontline
        FLBattleDefeatResult
        FLBattleDrawGameResult
        FLBattleVictoryResult
        # Last Stand
        LSBattleDefeatResult
        LSBattleVictoryResult
        # Onslaught
        comp7QualificationBattleDefeatResult
        comp7QualificationBattleDrawGameResult
        comp7QualificationBattleVictoryResult
        comp7SeasonBattleDefeatResult
        comp7SeasonBattleDrawGameResult
        comp7SeasonBattleVictoryResult
        # Onslaught Light
        comp7LightBattleDefeatResult
        comp7LightBattleDrawResult
        comp7LightBattleVictoryResult
        # Steel Hunter
        battleRoyaleDefeatResult
        battleRoyaleVictoryResult
        stPatrickDefeatResult
        stPatrickVictoryResult
        # Stories
        storyModeOnboardingBattleDefeatResult
        storyModeOnboardingBattleVictoryResult
        storyModeRegularBattleDefeatResult
        storyModeRegularBattleVictoryResult
        # Winter Raid
        GrinchBattleResults
    ''',
    u'earnings': u'''
        # The main game
        BattleMattersAwardsQuest
        BattleMattersTokenQuest
        BattlePassDefaultRewardMessage
        bpcoinInvoiceReceived
        ChallengesChallengeCompletedNotification
        ChallengesFailNotification
        ChallengesMissionCompletedNotification
        ChallengesShieldUsedNotification
        ConverterBlueprintsNotify
        creditsInvoiceReceived
        crystalInvoiceReceived
        dataInvoiceReceived
        eventCoinInvoiceReceived
        freeXpInvoiceReceived
        goldDataInvoiceReceived
        goldInvoiceReceived
        LootBoxesAutoOpenMessage
        LootBoxSystemAutoOpenMessage
        LunarBoxesAutoOpenMessage
        PersonalMission3Completion
        personalMissions
        personalMissionsCustom
        pmAdvancedCompletionHonor
        pmAdvancedOperationCompletion
        PostProgressionModifiedSysMessage
        premiumInvoiceReceived
        purchaseInvoiceReceived
        RankedFinalYearAwardQuest
        RankedFinalYearWithoutAwardQuest
        rankedLeaderNegativeQuest
        rankedLeaderPositiveQuest
        rankedSeasonQuest
        rentCompensation
        royaleVehiclesInvoiceReceived
        SeniorityAwardsQuest
        SeniorityAwardsQuestWithSelection
        specialReward
        SteamEmailCompletionAward
        telecomVehicleReceived
        tokenQuests
        WinbackQuestAward
        WinbackSelectableTokenAward
        WinbackSimpleAward
        WotPlusAttendanceRewardsBig
        WotPlusAttendanceRewardsBigLvl1
        WotPlusAttendanceRewardsSmall
        WtEventLootBoxesAutoOpenMessage
        # Advent Calendar
        adventCalendarProgressionFinishedReward
        adventCalendarProgressionQuestReward
        adventCalendarQuestReward
        # Arcade Cabinet
        FunRandomLootBoxesAutoOpenMessage
        FunRandomProgressionStage
        # Holiday Ops
        celebrityReward
        HOAttached3DRewards
        HOChallengeRewards
        HOMasteryRewards
        HONewRewardKit
        HOPiggyBankMultipleRewards
        HOPiggyBankSingleReward
        HOQuestRewards
        HOReceivingAwards
        HOSackOwnerMissionCompleted
        HOSackRareLoot
        levelUpRewardsReceived
        NyFinalCollectingMessage
        # Last Stand
        lsBattlePassPointsMessage
        # Onslaught
        comp7PeriodicRewardMessage
        comp7QualificationRewardMessage
        comp7RegularRewardMessage
        # Open bundles
        SpecialRewardsNotification
        # Stories
        storyModeAwardMessage
    ''',
    u'system': u'''
        # The main game
        AdditionalXpDisabledMessage
        AdditionalXpEnabledMessage
        BadgeDisabledMessage
        BadgeEnabledMessage
        BattleBonusesDisabledMessage
        BattleBonusesEnabledMessage
        BonusExcludedMapUnavailable
        clubApps
        clubInvite
        ConverterNotify
        CrewAssistantDisabledMessage
        CrewAssistantEnabledMessage
        CustomizationChanged
        DailyAttendancesDisabledMessage
        DailyAttendancesEnabledMessage
        DestroyAllPairsModifications
        fortBattleInvite
        GoldReserveDisabledMessage
        GoldReserveEnabledMessage
        OptionalDevicesAssistantDisabledMessage
        OptionalDevicesAssistantEnabledMessage
        PassiveXpDisabledMessage
        PassiveXpEnabledMessage
        ProjectionDecalsDemountedSysMessage
        ServiceRecordCustomizationDisabledMessage
        ServiceRecordCustomizationEnabledMessage
        telecomVehicleRemoved
        WotPlusBattlePassDisabledMessage
        WotPlusBattlePassEnabledMessage
        WotPlusCoreUnlockMessage
        WotPlusFreeDemountExpireMessage
        WotPlusFreeDemountUnlockMessage
        WotPlusProUnlockMessage
    ''',
})

SENDERS = _senders({
    u'earnings': u'''
        # The main game
        gui.Scaleform.daapi.view.lobby.missions.missions_helper
            processOperation
            switchCampaign
        gui.Scaleform.daapi.view.lobby.missions.personal.personal_missions_awards_view
            PersonalMissionsAwardsView.buyMissionsByVehicleType
        gui.Scaleform.daapi.view.lobby.missions.personal.personal_missions_details_container_view
            PersonalMissionDetailsContainerView._discardMission
            PersonalMissionDetailsContainerView._pauseMission
            PersonalMissionDetailsContainerView._pawnMission
            PersonalMissionDetailsContainerView._selectMission
        gui.Scaleform.daapi.view.lobby.missions.personal.personal_missions_page
            PersonalMissionsPage.__pawnMission
        gui.Scaleform.daapi.view.lobby.missions.personal.personal_missions_quest_award_screen
            PersonalMissionsQuestAwardScreen._processMission
        gui.game_control.challenges_controller
            ChallengesController.surrenderChallenge
        gui.impl.lobby.crew.crew_post_progression_view
            CrewPostProgressionView.__onClaim
        gui.impl.lobby.personal_missions_30.main_view
            MainView.__switchCampaign
        gui.impl.lobby.user_missions.hub.tabs.basic.daily_section.presenters.daily_missions_block_presenter
            DailyMissionsBlockPresenter.__onReRoll
        gui.impl.lobby.user_missions.hub.tabs.basic.weekly_missions
            WeeklyMissions.__onReRoll
        gui.shared.gui_items.items_actions.actions
            PurchasePostProgressionSteps._showResult
            PurchaseVehSkillTreeSteps._showResult
        gui.shared.gui_items.processors.vehicle
            showVehicleReceivedResultMessages
        gui.veh_post_progression.messages
            showWelcomeUnlockMsg
        notification.listeners
            PrestigeListener.__onVehicleBecomeElite
            VehiclePostProgressionUnlockListener.__onVehicleBecomeElite
        # Holiday Ops
        holiday_ops.gui.game_control.friend_service_controller
            FriendServiceController.collectFriendResources
        holiday_ops.gui.impl.lobby.challenge.challenge_guest
            ChallengeGuest.__buyCelebrityQuest
        holiday_ops.gui.impl.lobby.glade.ho_glade_view
            HOGladeView.__onLevelUp
        # Winter Raid
        grinch_progression.gui.shared.gui_items.processors.processors
            OpenStepForChapter._successHandler
    ''',
    u'special': u'''
        # The main game
        gui.impl.lobby.seniority_awards.seniority_awards_helper
            showVehicleSelectionTimeoutError
        notification.listeners
            __pushBattleRoyaleEnableChange
            __pushComp7LightModeChanged
            __pushComp7ModeChanged
            __pushEnableChangeRanked
            __pushEpicBattleModeChanged
            __pushPauseFinished
            BattlePassListener.__pushEnabled
        # Advent Calendar
        advent_calendar.gui.game_control.advent_calendar_controller
            AdventCalendarController.__isEnableChanged
        # Arcade Cabinet
        fun_random.gui.prb_control.entities.squad.scheduler
            FunRandomSquadScheduler.notifySubModeSwitching
        # Assembly Shop
        resource_well.notification.listeners
            ResourceWellListener.__pushEnabled
        # Holiday Ops
        holiday_ops.gui.game_control.friend_service_controller
            FriendServiceController.__showSwitchOffSystemMessage
        holiday_ops.gui.game_control.ho_controller
            HolidayOpsController.__showSystemMessage
            HolidayOpsController.showStateMessage
        holiday_ops.gui.impl.lobby.hangar_name.hangar_name_view
            HangarNameView.__applyName
        holiday_ops.helpers.ho_notifications_helpers
            checkAndNotifyAllDecorationReceived
        # Steel Hunter
        battle_royale.gui.game_control.battle_royale_tournament_controller
            BattleRoyaleTournamentController.__pushErrorSystemMessage
    ''',
    u'system': u'''
        # The main game
        Avatar
            PlayerAvatar.receiveEmptyBattleResults
        account_helpers.CrewAccountController
            CrewAccountController.__returnCrew
        account_helpers.Stats
            Stats.completePremiumDaily
        gui.Scaleform.SystemMessagesInterface
            SystemMessagesInterface.__onMemoryCritical
        gui.Scaleform.daapi.view.lobby.LobbyView
            LobbyView.__handleScreenShotMade
            LobbyView.__onIgrTypeChanged
        gui.Scaleform.daapi.view.lobby.clans.invites.ClanSendInvitesWindow
            ClanSendInvitesWindow.sendInvites
        gui.Scaleform.daapi.view.lobby.clans.profile.ClanProfileBaseView
            ClanProfileBaseView._sendApplication
        gui.Scaleform.daapi.view.lobby.clans.search.ClanSearchInfo
            ClanSearchInfo.sendRequest
        gui.Scaleform.daapi.view.lobby.crewOperations.CrewOperationsPopOver
            CrewOperationsPopOver.__autoReturnToggleSwitch
            CrewOperationsPopOver.__processReturnCrew
        gui.Scaleform.daapi.view.lobby.customization.customization_inscription_controller
            CustomizationInscriptionController.__showProhibitedNumberSystemMsg
        gui.Scaleform.daapi.view.lobby.customization.main_view
            MainView.__onItemsBought
            MainView.__onServerSettingChanged
        gui.Scaleform.daapi.view.lobby.fortifications.StrongholdSendInvitesWindow
            StrongholdSendInvitesWindow.__sendInvitesCallback
        gui.Scaleform.daapi.view.lobby.fortifications.stronghold_battle_room_window
            StrongholdBattleRoomWindow.onUnitFlagsChanged
        gui.Scaleform.daapi.view.lobby.hangar.Hangar
            Hangar.__returnCrew
        gui.Scaleform.daapi.view.lobby.vehicle_obtain_windows
            VehicleRestoreWindow.__onRestoreChange
        gui.battle_results.pbs_helpers.common
            pushNoBattleResultsDataMessage
        gui.clans.clan_helpers
            showClanInviteSystemMsg
        gui.event_boards.event_boards_controller
            __complexWarningNotification
        gui.game_control.GameSessionController
            GameSessionController.__notifyParentControlChanged
            GameSessionController.__notifyTimeTillKick
        gui.game_control.anonymizer_controller
            __pushChangeUnavailableMessage
        gui.game_control.commendations_controller
            CommendationsController._notifyClient
        gui.game_control.restore_contoller
            RestoreController.__checkLimitedRestoreNotification
        gui.game_control.telecom_rentals_controller
            TelecomRentalsNotificationController._showNotification
        gui.game_control.trade_in
            TradeInController.__changeCachedState
        gui.game_control.wallet
            WalletController.__sendNotification
        gui.game_control.wot_plus_controller
            _onIdleCrewXPVehicleSelected
        gui.gift_system.hubs.dev
            _pushClientMessage
        gui.impl.lobby.crew.dialogs.perks_reset_dialog
            PerksResetDialog.__processReset
        gui.impl.lobby.crew.dialogs.recruit_new_tankman_dialog
            RecruitNewTankmanDialog._processBuy
            RecruitNewTankmanDialog._processBuyAndEquip
        gui.impl.lobby.crew.dialogs.recruit_window.recruit_dialog
            QuestRecruitDialog._equipTankman
            QuestRecruitDialog._unpackQuestRecruit
            TokenRecruitDialog._equipTankman
            TokenRecruitDialog._unloadOldTankman
            TokenRecruitDialog._unpackTokenRecruit
        gui.impl.lobby.crew.widget.crew_widget
            CrewWidget.__onAccelerateCrewTrainingConfirmed
        gui.impl.lobby.crew.widget.crew_widget_cm_handlers
            CrewContextMenuHandler.sendToToBarracks
        gui.impl.lobby.hangar.buy_vehicle_view
            BuyVehicleView.__onRestoreChange
        gui.impl.lobby.hangar.presenters.crew_presenter
            CrewPresenter.__onAccelerateCrewTrainingConfirmed
        gui.impl.lobby.hangar.presenters.vehicle_menu_entries.crew_auto_return_entry_sub_presenter
            CrewAutoReturnEntrySubPresenter.__handleAutoReturnToggleSwitch
        gui.impl.lobby.hangar.presenters.vehicle_menu_entries.crew_back_entry_sub_presenter
            CrewBackEntrySubPresenter.__handleCrewBack
        gui.impl.lobby.maps_blacklist.maps_blacklist_view
            MapsBlacklistView.__sendMapChangingRequest
        gui.impl.lobby.nation_change.nation_change_screen
            NationChangeScreen.__onSwitchBtnClick
        gui.limited_ui.lui_controller
            LimitedUIController.__changeSwitcherNotifier
        gui.lobby_ctx_notifiers
            SimpleSysMessageNotifier.__call__
        gui.login.Manager
            Manager._showSecurityMessage
        gui.offers.data_provider
            OffersDataProvider._checkAvailableOffersChanged
            OffersDataProvider._onServerSettingsChange
        gui.prb_control.dispatcher
            _PreBattleDispatcher.__leaveLogic
            _PreBattleDispatcher.__validateJoinOp
            _PreBattleDispatcher.gs_onTillBanNotification
            _PreBattleDispatcher.unitBrowser_onErrorReceived
            _PreBattleDispatcher.unitMgr_onUnitErrorReceived
            _PreBattleDispatcher.unitMgr_onUnitNotifyReceived
        gui.prb_control.entities.base.legacy.entity
            LegacyEntity.prb_onKickedFromQueue
        gui.prb_control.entities.base.pre_queue.entity
            PreQueueEntity.onKickedFromQueue
        gui.prb_control.entities.base.squad.actions_handler
            SquadActionsHandler._onKickedFromQueue
            SquadActionsHandler._showInviteSentMessage
        gui.prb_control.entities.battle_session.legacy.entity
            BattleSessionEntryPoint.join
        gui.prb_control.entities.e_sport.unit.actions_handler
            ESportActionsHandler.__onKickedFromQueue
        gui.prb_control.entities.stronghold.unit.entity
            StrongholdEntity.__checkBattleMode
            StrongholdEntity.__onCommanderChanged
            StrongholdEntity.__processResponseMessage
            StrongholdEntity.__unfreezeVehicleRequestCallback
            StrongholdEntity.onUnitErrorReceived
            StrongholdEntity.onUnitNotifyReceived
            StrongholdEntity.unit_onUnitPlayerRemoved
            StrongholdEntity.unit_onUnitPlayerRoleChanged
        gui.prb_control.entities.tournament.unit.entity
            TournamentEntity.__processResponseMessage
            TournamentEntity.unit_onUnitPlayerRoleChanged
        gui.prb_control.invites
            __onPrebattleInvitesStatus
        gui.shared.denunciator
            LobbyDenunciator._makeNotification
        gui.shared.event_dispatcher
            showBoosterActivateDialog
        gui.shared.gui_items.items_actions.actions
            _pushGroupedMessages
            ActivateBoosterAction.doAction
            AmmunitionBuyAndInstall._showResult
            BuyAndInstallBattleBoosters._showResult
            BuyAndInstallConsumables._showResult
            BuyAndInstallItemAction.buyAndInstallItem
            BuyAndInstallItemAction.doAction
            BuyAndInstallOptDevices._showResult
            BuyAndInstallShells._showResult
            BuyAndInstallWithOptionalSellItemAction.doAction
            BuyBattleAbilities._showResult
            ChangeSetupEquipmentsIndex._showResult
            ConvertJunkTankmenAction.doAction
            DiscardPostProgressionPairs._showResult
            FillAllTankmenSkillsAction.doAction
            FrontlineInstallReserves._showResult
            InstallBattleAbilities._showResult
            InstallItemAction.doAction
            InstallItemAction.installItem
            LSBuyAndInstallConsumables._showResult
            QuickServiceTankmanEquipAction.doAction
            RemoveOptionalDevice._showResult
            ResetAllTankmenSkillsAction.doAction
            SetEquipmentSlotType._showResult
            showMessage
            TankmanBuyAndEquipAction.doAction
            TankmanDismissAction.doAction
            TmanAddSkillsAction.doAction
            TransferTankmanXPAction.doAction
        gui.shared.gui_items.processors.common
            CustomizationsBuyer._successHandler
        gui.shared.gui_items.processors.plugins
            showWarning
        gui.shared.gui_items.processors.tankman
            TransferTankmanXP._successHandler
        gui.shared.gui_items.processors.veh_post_progression
            SwitchPrebattleAmmoPanelAvailability._successHandler
        gui.shared.gui_items.processors.vehicle
            tryToLoadDefaultShellsLayout
        gui.shared.personality
            onCenterIsLongDisconnected
            onShopResync
        gui.shared.utils.functions
            showSentInviteMessage
        helpers.server_settings
            ServerSettings.__updateBlueprints
        messenger.gui.Scaleform.data.search_data_providers
            SearchDataProvider.onSearchComplete
        messenger.gui.Scaleform.lobby_entry
            LobbyEntry.__me_onUserActionReceived
        notification.actions_handlers
            showMessage
        notification.listeners
            NDQSwitcherListener.__onServerSettingsChange
            PM3NotificationListener.__allCampaignsSwitcherNotify
            PM3NotificationListener.__campaignSwitcherNotify
            PM3NotificationListener.__missionSwitcherNotify
            PM3NotificationListener.__operationSwitcherNotify
            ProgressiveRewardListener.__onServerSettingsChange
            SwitcherListener.__addMessage
            TankPremiumListener.__onTankPremiumActiveChanged
            UpgradeTrophyDeviceListener.__onServerSettingsChange
        tutorial.gui.Scaleform.lobby.proxy
            SfLobbyProxy.showI18nMessage
            SfLobbyProxy.showMessage
        web.web_client_api.shop.telecom_rentals
            TelecomRentalsWebApiMixin.telecomRentDelayed
        # Holiday Ops
        holiday_ops.gui.impl.lobby.popovers.select_vehicle_for_discount_popover
            SelectVehicleForDiscountPopover.__onSelectVehicle
    ''',
})

PAUSES = _senders({
    u'special': u'''
        # The main game
        gui.impl.lobby.user_missions.hangar_widget.event_banners.seniority_awards_event_banner
            showEntryPointUnavailableError
        notification.listeners
            __pushPause
            BattlePassListener.__pushPause
        # Assembly Shop
        resource_well.notification.listeners
            ResourceWellListener.__pushPaused
        # Holiday Ops
        holiday_ops.gui.game_control.friend_service_controller
            __showFriendsUnavailableSystemMessage
        holiday_ops.notification.listeners
            LootBoxConfigListener.__processSettings
        # Last Stand
        last_stand.gui.game_control.ls_controller
            LSController.__updateStates
    ''',
})
