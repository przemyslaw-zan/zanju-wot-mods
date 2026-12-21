# -*- coding: utf-8 -*-
"""The tab of each notification in the window.

The player chose the tabs on 17 December 2026. On 20 December 2026 the player merged progress and
income into earnings, because a completed mission with a reward belonged to both.

* battles: the results of a battle in every mode, the random battles and the special ones.
* earnings: the steps forward, such as research, elite levels, achievements and missions, and
  everything that adds something to the account, such as rewards, deliveries, sales, the Currency
  Reserve, receipts and the gifts that a mod claims. All research goes here, also the research of
  the field modifications, which spends combat experience (17 December 2026).
* expenses: repairs, resupply and the money that the player spends.
* special: the cards, the reminders and the announcements of the limited events and of the special
  modes, such as Holiday Ops, the Advent Calendar, the Battle Pass and the exchange of the tokens
  for years of service (17 and 18 December 2026). The battles and the rewards of an event stay in
  battles and earnings.
* system: most of the rest, with the messages of mods, invitations, offers, reminders, errors and
  the actions on a vehicle or on a crew.
* other: the kinds that these rules do not know, so that the player can sort them later.

`decide` reads the signals of a notification from the strongest to the weakest, as the player asked
on 20 December 2026. The first signal that gives a tab decides:

1. The mod that sent it: system, unless it tells about money or a gift.
2. The notification type.
3. The type of the message, if all messages of that type go to one tab. A type counts only when the
   mod read it from the message itself (`inferred` in sources.py).
4. The template, for a type with several messages.
5. For a free text: the title "Receipt" of the client, and then the function that sent it. An error
   goes to system.
6. The words of the names: the template, the type, the sender and the translations that it uses.

The signals 2 to 5 are the tables of known_kinds.py. They are exact. Between earnings and expenses
the server data also counts: the name of an invoice is the same for a credit and for a charge, so
the sign of the amount decides.

The words are a guess for a kind that the tables do not have, for example from a new event. The
client names its things by what they do, in English, in every language of the game, such as
itemReceivedAsGift. The log shows the rule of each tab (`rule=`), so a new kind is easy to find.

The module has no client imports, so the tests run it outside the game.
"""
from __future__ import absolute_import

import re

from . import known_kinds

BATTLES = u'battles'
EARNINGS = u'earnings'
EXPENSES = u'expenses'
SPECIAL = u'special'
SYSTEM = u'system'
OTHER = u'other'
TABS = (BATTLES, EARNINGS, EXPENSES, SPECIAL, SYSTEM, OTHER)
# The rule that gave a tab: a flag of the client, an exact name, or a guess from words.
BY_FLAG = u'flag'
BY_NAME = u'name'
BY_WORDS = u'words'

# In _RULES: special for something about an event, and system for everything else.
_BY_EVENT = u'by event'


def _whole(words):
    return re.compile(r'\b(?:%s)\b' % words)


# The words for something that the account got: itemReceivedAsGift, rewardClaim, but not
# MapboxEndedNoRewardsMessage.
_GOT_WORDS = (r'(?<!no )(?<!without )(?:rewards?|awards?)|received?|gifts?|accrued|selling|sold|added|acquired'
              r'|obtained|rented|claim(?:ed)?|collect(?:ing)?|auto open')
_GOT = _whole(_GOT_WORDS)
# The order counts: RewardReminder is a reminder, and goldDebitedInvoiceReceived is a charge.
_RULES = tuple((_whole(words), tab) for words, tab in (
    # battleVictoryResult, grinchBattleResults.
    (r'(?:battle|victory|defeat|draw) .*results?|prebattle (?:arena finish|destruction)', BATTLES),
    # goldDebitedInvoiceReceived, and then goldAccruedInvoiceReceived.
    (r'debited', EXPENSES),
    (r'invoice received|compensation', EARNINGS),
    # The state of something: LootBoxSystemDisabled, boosterExpired, RecruitReminder.
    (r'(?:en|dis)abled?|(?:un)?available|suspend(?:ed)?|resumed|paused?|reminder|expir\w+|timed out|removed?'
     r'|full(?! name)|changed|kick\w*|lock(?:ed)?|invites?|switch\w*|reboot|(?:de)?activat\w+', _BY_EVENT),
    (r'personal missions?|pm|achievements?|dog tags?', EARNINGS),
    # PurchaseForGoldSysMessage and UpgradeForCreditsSysMessage, but not SellingForGoldSysMessage.
    (r'purchased?|buy|bought|transaction|financial|paid|repair|dismantling'
     r'|(?<!selling )for (?:credits|gold|crystal|money|equip|event|bpcoin|demount)', EXPENSES),
    (_GOT_WORDS, EARNINGS),
    # GrinchEventStartMessage, boosterEnded.
    (r'start(?:ed)?|finish(?:ed)?|end(?:ed)?', _BY_EVENT),
    # The subscriptions, the clan, the crew and the account. WotPlusUnlockMessage turns a
    # subscription on, so it is no step forward.
    (r'wot plus|passive xp|rotation group|clans?|club|fort|wgsh|friendship|premium|account|admin'
     r'|notifications center|payment|telecom|crew|mentor|recertification|reserves?|enhancements?'
     r'|convert\w*|conversion|decals|fairplay|aogas', _BY_EVENT),
    (r'level|progress\w*|research(?:ed)?|unlock(?:ed)?|completed|milestones?|prestige|elite|rank(?:s|ed)?'
     r'|stage|missions?|quests?|challenges?|perks?|points|reached|congratulations', EARNINGS),
))
# The events in the main code of the client. Any other event has a package of its own (origins.py).
_EVENTS = _whole(r'(?<!wot plus )battle pass|loot ?box system|challenges|collections?|mapbox|seniority|auction'
                 r'|epic|resource well|periodic battles|prime time|winback|convert sale'
                 r'|action (?:begin|end|discount)|season|(?<!clan )(?<!fort )(?<!wgsh )event(?! coin)')
_WORD = re.compile(r'[A-Z]+(?![a-z])|[A-Z]?[a-z]+')
_ERROR = _whole(r'errors?')
_FROM_SERVER = re.compile(r'(?:^|_)on[A-Z]|[Rr]eceive')

# A mod uses this template of the client for the gifts of the pet that it claims.
_MOD_GIFTS = u'PetSystemSynergyLevelUpMessage'

_WEB_TYPE = u'WGNC_POP_UP'
# Web notifications with a kind that the player chose, by their text. The server writes the text in
# the language of the player, so these rules work in English only, until the log shows a link that
# tells the same (`wgnc:` in the Inventory lines).
_WEB_TEXTS = (
    # "You have completed a Tour mission. Claim your reward now." (18 December 2026)
    (re.compile(r'\bTour mission\b'), EARNINGS),
)

# The templates for a free text, and for an error: their names tell nothing about the message.
_FREE_TEXT = re.compile(r'^(?:(?:Information|Warning)(?:Header)?|MediumInfo|MessageHeader|GameGreeting)SysMessage$'
                        r'|^notificationsCenterMessage_\d+$')
_ERROR_TEXTS = (u'ErrorSysMessage', u'ErrorHeaderSysMessage', u'ErrorSimpleSysMessage')
# The code of one subject, for a sender that the tables do not have.
_SUBJECTS = (
    (re.compile(r'^gui\.impl\.lobby\.crew\.'), SYSTEM),
    (re.compile(r'\.(?:missions_helper|personal_missions\w*)\.'), EARNINGS),
)


def classify(type_name, source, template, sender=u'', mod=u'', facts=None):
    """The tab of one notification: one of TABS (see `decide`)."""
    return decide(type_name, source, template, sender, mod, facts)[0]


def decide(type_name, source, template, sender=u'', mod=u'', facts=None):
    """(the tab of one notification, the rule that gave it).

    `type_name` is the name of its notification type, `source` its server type or `client:` and a
    client type, `template` its template key, `sender` the function that sent it, and `mod` the ID
    of the mod that sent it. `facts` is what else the mod knows (snapshot.py): the `sign` of an
    amount, `inferred` for a source that the mod did not read from the message, `receipt` for the
    title of a receipt, the `text` of a web notification, the `names` of the translations that the
    sender uses, and `event` for a sender in the package of an event.
    """
    facts = facts or {}
    source, template = source or u'', template or u''
    if mod:
        return _of_mod(source, template, facts), BY_FLAG
    if type_name == _WEB_TYPE:
        return _of_web(facts)
    flag = u'' if facts.get('inferred') else source
    if u'currencyUpdate' in (flag, template):
        sign = facts.get('sign') or 0
        return EARNINGS if sign > 0 else EXPENSES if sign < 0 else OTHER, BY_FLAG
    for table, name, rule in ((known_kinds.TYPES, type_name, BY_FLAG), (known_kinds.MESSAGES, flag, BY_FLAG),
                              (known_kinds.TEMPLATES, template, BY_NAME)):
        if name in table:
            return _with_sign(table[name], facts), rule
    return _of_free_text(template, sender, facts) or (_of_words(type_name, source, template, sender, facts), BY_WORDS)


def _of_mod(source, template, facts):
    """A mod uses the types and the templates of the client for their look, for example the one of a
    completed mission. Thus only one for money or gifts counts."""
    words = _words(template)
    tab = known_kinds.MESSAGES.get(source) or known_kinds.TEMPLATES.get(template) or _tab_of_words(words)
    if tab == EXPENSES:
        return EXPENSES
    got = tab == EARNINGS and _GOT.search(words)
    return EARNINGS if got or template == _MOD_GIFTS or facts.get('receipt') else SYSTEM


def _of_web(facts):
    """All web notifications have one type, so the title and the text decide."""
    if facts.get('receipt'):
        return EARNINGS, BY_NAME
    tab = _first(_WEB_TEXTS, facts.get('text') or u'')
    return (tab, BY_WORDS) if tab else (SYSTEM, BY_FLAG)


def _with_sign(tab, facts):
    """A credit and a charge can share a name, such as goldInvoiceReceived. Then the sign of the
    amount decides."""
    sign = facts.get('sign') or 0
    if sign and tab in (EARNINGS, EXPENSES):
        return EARNINGS if sign > 0 else EXPENSES
    return tab


def _of_free_text(template, sender, facts):
    """(the tab, the rule) of a free text or of an error. None for another template, and for a free
    text whose sender is in no table."""
    if template in _ERROR_TEXTS:
        if known_kinds.of_sender(known_kinds.PAUSES, sender):
            return SPECIAL, BY_NAME
        return (SPECIAL, BY_WORDS) if _tells_a_pause(facts) else (SYSTEM, BY_FLAG)
    if _FREE_TEXT.search(template) is None:
        return None
    if facts.get('receipt'):
        return EARNINGS, BY_NAME
    tab = known_kinds.of_sender(known_kinds.SENDERS, sender)
    return (tab, BY_NAME) if tab is not None else None


def _tells_a_pause(facts):
    """True for an error that is the pause of an event: "Battle Pass is temporarily unavailable due
    to maintenance." Only the translations tell it. The name of a function such as activateChallenge
    is also there when the action fails."""
    said = _around(u'', facts.get('names'))
    return not _ERROR.search(said) and _tab_of_words(said, bool(facts.get('event')), around=True) == SPECIAL


def _of_words(type_name, source, template, sender, facts):
    """The tab by the words of the names, for a kind that no table has."""
    if _ERROR.search(_words(template)):
        return SPECIAL if _tells_a_pause(facts) else SYSTEM
    event = bool(facts.get('event'))
    around = _around(sender, facts.get('names'))
    is_free = _FREE_TEXT.search(template) is not None
    names = [u'' if is_free else template, source, u'' if type_name == u'MESSAGE' else type_name]
    names = [_words(name) for name in names]
    tab = _tab_of_words(names[0], event) or _tab_of_words(names[1], event) or _tab_of_words(names[2], event)
    if facts.get('receipt') and tab != EXPENSES:
        return EARNINGS
    if tab is None:
        tab = _first(_SUBJECTS, sender or u'') or _tab_of_words(around, event, around=True)
    if tab is None and (event or any(_EVENTS.search(name) for name in names + [around])):
        tab = SPECIAL
    # A free text of the main client is a notice or the result of an action.
    return tab or (SYSTEM if sender and is_free else OTHER)


def _words(name):
    """'SellingForGoldSysMessage' -> 'selling for gold sys message'. The award in the name of the
    years of service (SeniorityAwards) is no reward."""
    words = u' '.join(word.lower() for word in _WORD.findall(name or u''))
    return words.replace(u'seniority awards', u'seniority')


def _tab_of_words(words, event=False, around=False):
    """The tab that the words of a name give, or None. `event` is True for a name from an event.

    `around` is True for the names around a message: its sender and the translations there. A
    purchase and the result of a battle have templates of their own. Thus a free text from a
    function that buys something tells something else, for example "Suspension mounted on vehicle."
    """
    for pattern, tab in _RULES:
        if pattern.search(words) and not (around and tab in (BATTLES, EXPENSES)):
            if tab == _BY_EVENT:
                return SPECIAL if event or _EVENTS.search(words) else SYSTEM
            return tab
    return None


def _first(rules, value):
    """The tab of the first rule whose pattern is in a value, or None."""
    for pattern, tab in rules:
        if pattern.search(value):
            return tab
    return None


def _around(sender, names):
    """The words around a message: the names of its sender, and the translations there."""
    return u' / '.join(_words(name) for name in _names_of(sender) + [_in_catalog(name) for name in names or ()])


def _in_catalog(name):
    """The name of a translation inside its catalog: `a.b.c` and `a:b/c` without the a. A catalog can
    have the name of an event, and grinch_progression is no step forward."""
    return name.partition(u':')[2] or name.partition(u'.')[2]


def _names_of(sender):
    """The class and the function in a sender such as `gui.x.Class.function`. A name such as
    __onErrorReceived or receiveEmptyBattleResults tells only what the client got from the server, so
    it does not count."""
    parts = (sender or u'').split(u'.')
    names = [parts[-2]] if len(parts) > 2 and parts[-2].lstrip(u'_')[:1].isupper() else []
    return names if _FROM_SERVER.search(parts[-1]) else names + [parts[-1]]
