# -*- coding: utf-8 -*-
"""Samples of the custom cards of the client, to compare the lists without a wait for each event
(18 December 2026). Two standard cards are there too, because their background must fit the width of
the window. Ctrl, Shift and a click on the button in the footer add them, and the same again removes
them.

Each sample goes through the template of the client, with the data that the client gives to that
card (messenger/formatters/service_channel.py, and notification/decorators.py and listeners.py). So
the native list, the window and the prototype get the same card. The samples are only on this
computer: nothing goes to the server, and the client forgets them when the garage closes for a
battle. They never count as unread, and their priority is low, so no pop-up shows. Their buttons do
nothing, because a button of a real card can claim a reward.

Every client import stays inside a function, so the tests can import this module outside the game.
"""
from __future__ import absolute_import

TAB = u'samples'
LABEL = u'Test'
ACTION = 'zanjuSample'
MESSAGE_TYPE = 1
# The IDs of the messages of the client start at 1 in each session.
FIRST_ID = 900001
_ACHIEVEMENTS = '../maps/icons/achievements/messenger/'
_BIG = 'img://gui/maps/icons/quests/bonuses/big/'
_LABEL = "<font face='$FieldFont' size='14' color='#E9E2BF'>%s</font>"


def _directive(name):
    """A reward of the attendance card, as the client gave it on 18 December 2026."""
    return {'align': 'right', 'imgSource': _BIG + name + '.png', 'label': _LABEL % 'x3',
            'highlightIcon': '../maps/icons/quests/bonuses/big/battleBooster_highlight.png',
            'highlightType': 'battleBoosterBig', 'overlayType': 'battleBoosterBig',
            'overlayIcon': '../maps/icons/quests/bonuses/big/battleBooster_overlay.png'}


def samples_of(now):
    """[(template, ctx, data, background)] for each custom layout, then the standard cards.
    `background` picks the picture of a template that has more than one."""
    directives = [_directive(name) for name in ('aimingStabilizer', 'rammer', 'improvedVentilation')]
    end_text = '<p align="center"><font color=\'#E9E2BF\' size="14">%s</font></p>'
    mission = {'allVehs': 3, 'category': 'sniper', 'mission': 'Ambush', 'missionNumber': 5, 'awards': [],
               'isCompleted': False, 'vehicles': [
                   {'isPrem': False, 'level': 10, 'levelRoman': 'X', 'type': 'AT-SPG', 'userName': 'Strv 103B'},
                   {'isPrem': True, 'level': 10, 'levelRoman': 'X', 'type': 'AT-SPG', 'userName': 'DBV-152'}],
               'status': '<font color="#c7c5bb">Completed: 2<font color="#807e79"> / 3</font></font>'}
    return [
        ('achievementRating', {'title': 'Rating increased', 'text': 'Your rating is now Gold II.'},
         {'icon': _ACHIEVEMENTS + 'rating/rating_3_2.png', 'type': 'rating'}, None),
        ('achievementEditing', {}, {'icon': _ACHIEVEMENTS + 'editing.png', 'type': 'editing'}, None),
        ('achievementFirstEntry', {}, None, None),
        ('achievementFirstEntryWithOutWTR', {}, None, None),
        ('IntegratedAuctionStageStart', {'title': 'Bidding for the New Lot Has Begun!',
                                         'text': 'Hurry up and make your bid. Items are limited.'}, None, None),
        ('IntegratedAuctionStageFinish', {'title': 'Hurry Up and Make Your Bid!',
                                          'text': 'Bidding is about to close.'}, None, None),
        ('BattleMattersTaskReminder', {}, {'questIndex': 7}, None),
        ('BondEquipmentChoosingMessage', {'title': 'Choose your bond equipment'}, None, None),
        ('CollectionsEntrySysMessage', {'title': 'New collection', 'text': 'Open the collection of the season.'},
         None, None),
        ('CollectionRenewSysMessage', {'title': 'The collection grew', 'text': 'It has new items now.'}, None, None),
        ('ExchangeRatePersonalDiscount', {}, {'type': 'gold_exchange', 'format': 'integer', 'endTime': -1,
                                              'discountPercent': 25}, None),
        ('ExchangeRatePersonalDiscount', {}, {'type': 'experience_translation', 'format': 'temporary',
                                              'endTime': int(now) + 90000, 'discountPercent': 25}, None),
        # The post-progression of a crew, with a crew book as its reward.
        ('PostProgressionUnlocked', {'header': 'Post-Progression',
                                     'text': 'You have gained access to a special reward.'},
         {'canClaimReward': False}, None),
        ('PostProgressionCompleted', {'header': 'Post-Progression Complete!'}, {'canClaimReward': True}, None),
        ('Customization2DProgressionMessage', {'title': 'Style Winter Wolf', 'itemsList': 'Camouflage, level II'},
         None, None),
        ('PrestigeFirstEntryMessage', {'title': 'Elite levels', 'text': 'Earn elite levels with your vehicles.'},
         {'type': 'bronze', 'grade': 1, 'lvl': None}, None),
        ('PrestigeLevelUpMessage', {'title': 'Elite level', 'text': 'STB-1'}, {'type': 'gold', 'grade': 3, 'lvl': 87},
         None),
        ('WotPlusAttendanceRewardsSmall', {'rewards': 'Credits: 10,000'}, None, 'step2'),
        ('WotPlusAttendanceRewardsBigLvl1', {'startText': 'Special Attendance Reward Received!'},
         {'rewards': directives[:2], 'endText': end_text % 'Continue logging in to the game!'}, 'step1'),
        ('WotPlusAttendanceRewardsBig', {'startText': 'Special Attendance Reward Received!'},
         {'rewards': directives, 'endText': end_text % 'Continue logging in to the game to get more rewards!'},
         'step5'),
        ('PersonalMission3Quest', {'header': 'Mission progress'}, mission, None),
        ('PersonalMission3Quest15', {'header': 'Mission completed'},
         dict(mission, isCompleted=True, missionNumber=15, vehicles=[], awards=[]), None),
        ('FunRandomLootBoxesAutoOpenMessage', {'header': 'Reward received', 'rewardText': 'From your boxes'},
         {'mainReward': {'imgSource': _BIG + 'rammer.png', 'align': 'center', 'label': ''},
          'rewards': [{'imgSource': '../maps/icons/quests/bonuses/small/credits.png', 'align': 'center',
                       'label': _LABEL % '10,000'}], 'bgIcon': ''}, None),
        # A pattern behind the text, and a picture that fills the width of the window.
        ('actionBegin', {'text': 'Discounts on equipment.'}, None, None),
        ('BattlePassRewardWithProgressionButtonMessage',
         {'header': 'Congratulations!', 'description': 'You completed Battle Pass Progression Stage 4',
          'text': 'Reward received:', 'additionalText': 'Credits: 10,000'}, None, None),
    ]


def is_sample(key):
    """True for the key of a sample (snapshot.key_of)."""
    type_id, _, entity_id = key.partition(u':')
    return type_id == str(MESSAGE_TYPE) and entity_id.isdigit() and int(entity_id) >= FIRST_ID


def present(model):
    return model.getNotification(MESSAGE_TYPE, FIRST_ID) is not None


def add(model, now, on_item, on_error):
    """Add each sample to the model of the client, and return how many went in. `on_item(type, id)`
    hears about a sample before the model, and `on_error(template)` about one that failed."""
    from gui.shared.notifications import NotificationGroup, NotificationGuiSettings, NotificationPriorityLevel
    from messenger import g_settings
    from notification.decorators import MessageDecorator
    count = 0
    for template, ctx, data, background in samples_of(now):
        try:
            formatted = g_settings.msgTemplates.format(template, ctx=ctx, data={'linkageData': data},
                                                       bgIconSource=background)
            formatted['buttonsLayout'] = [dict(button, action=ACTION)
                                          for button in formatted.get('buttonsLayout') or []]
            settings = NotificationGuiSettings(isNotify=False, priorityLevel=NotificationPriorityLevel.LOW,
                                               groupID=NotificationGroup.INFO)
            entity_id = FIRST_ID + count
            on_item(MESSAGE_TYPE, entity_id)
            model.addNotification(MessageDecorator(entity_id, formatted, settings, model))
            count += 1
        except Exception:
            on_error(template)
    return count


def remove(model):
    entity_id = FIRST_ID
    while model.getNotification(MESSAGE_TYPE, entity_id) is not None:
        model.removeNotification(MESSAGE_TYPE, entity_id)
        entity_id += 1
    return entity_id - FIRST_ID
