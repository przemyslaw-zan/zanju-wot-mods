# -*- coding: utf-8 -*-
"""What the mod knows about each notification of the native list: its key, its tab, its time, whether
it can be unread, and its labels for the log.

The window shows the cards of the client itself (flash_list.py), so nothing here draws a card. The
list is the native list. `collection.getListIterator()` gives the order of the native list: pinned
notifications last, then by order time and ID. The native list leaves out the notifications that
show only as a pop-up.
"""
from __future__ import absolute_import

import json

from . import categories, popups, text
from .sources import format_time, web_link

GAMEFACE_LINKAGE = 'GamefaceNotification'
# NOTIFICATION_TYPE of notification/settings.py: a message, and a web notification.
MESSAGE_TYPE = 1
_WGNC_TYPE = 4
# The title of a receipt: the client's own receipts, and the receipts that web notifications send,
# for example the rewards of a clan supply (17 December 2026).
_RECEIPT_TITLES = (('#messenger:serviceChannelMessages/invoiceReceived/invoice', u'Receipt'),
                   ('#messenger:serviceChannelMessages/petSystem/events/receipt', u'Receipt'))
_receipt_titles = []
# The longest outline of the data of a server message in the log (main.py).
SERVER_DATA_LOG_LIMIT = 6000
# How deep that outline goes, and how many keys of one dict it shows.
_OUTLINE_DEPTH = 3
_OUTLINE_KEYS = 40


def visible_items(model):
    """The notifications of the native list, in its order."""
    for item in model.collection.getListIterator():
        if not item.onlyPopUp():
            yield item


def key_of(item):
    """The key of a notification for the window and the read state."""
    return u'%s:%s' % (item.getType(), item.getID())


def never_unread(item, source, template):
    """True for a notification that is never unread (popups.py): the client does not count it,
    or it is a success of the automatic repair or resupply after a battle."""
    return not popups.counts(item) or popups.always_read(source, template)


def build(model, sources, type_names, now, on_error):
    """One dict for each notification. `on_error(item)` hears about one that failed, and the list
    leaves it out."""
    items = []
    for item in visible_items(model):
        try:
            items.append(_item(item, sources, type_names, now))
        except Exception:
            on_error(item)
    return items


def _item(item, sources, type_names, now):
    type_id = item.getType()
    message = (item.getListVO() or {}).get('message')
    message = message if isinstance(message, dict) else {}
    template, source, arrived, created = sources.describe(item, type_id == MESSAGE_TYPE, message)
    origin = sources.origin_of(item, type_id == MESSAGE_TYPE) or {}
    if origin.get('kind'):
        # The push call names the type of each client message. The settings of some formatters do
        # not have it: a trophy of 18 December 2026 had the type `client:None`.
        source = u'client:' + text.to_unicode(origin['kind'])
    if type_id == _WGNC_TYPE and not source:
        source = u'wgnc:' + _link_of(item)
    renderer, layout = renderer_of(message)
    lines = text.lines(message.get('message'))
    type_name = type_names.get(type_id, u'type %s' % type_id)
    by = text.to_unicode(origin.get('by') or u'')
    mod = text.to_unicode((origin.get('mod') or {}).get('id') or u'')
    names = [text.to_unicode(name) for name in [origin.get('key')] + list(origin.get('names') or ()) if name]
    facts = dict(sources.facts_of_item(item, type_id == MESSAGE_TYPE))
    if is_receipt(lines):
        facts['receipt'] = 1
    if type_id == _WGNC_TYPE:
        facts['text'] = u' '.join(lines)
    facts['names'] = names
    facts['event'] = by.split(u'.')[0] in sources.events
    facts['inferred'] = sources.is_inferred(item, type_id == MESSAGE_TYPE)
    tab, rule = categories.decide(type_name, source, template, by, mod, facts)
    result = {
        'k': key_of(item),
        'g': text.to_unicode(item.getGroup()),
        'st': text.to_unicode(message.get('type') or u''),
        'tm': format_time(time_of(message, created, arrived), now),
        'tx': u' '.join(lines),
        # What the notification is, for the rules and the log: its type, its source (a server type,
        # `client:` and a client type, `wgnc:` and the link of a web notification, or nothing), its
        # template, its renderer, its layout or view, the function that sent it, the ID of the mod
        # that sent it, and the translations that the function uses.
        'cl': [type_name, source or u'', template or u'', renderer, layout or u'', by, mod, u' '.join(names)],
        # The tab, and the rule that gave it: a flag of the client, an exact name, or words.
        'c': tab,
        'ru': rule,
    }
    if never_unread(item, source, template):
        result['q'] = 1
    if result['c'] == categories.BATTLES:
        battle = battle_id(message.get('savedData'), facts)
        if battle:
            result['au'] = battle
    return result


def renderer_of(message):
    """('standard' | 'flash' | 'gameface', the layout or view name)."""
    linkage = text.to_unicode(message.get('linkage') or u'')
    view = text.to_unicode(message.get('gfViewName') or u'')
    if linkage == GAMEFACE_LINKAGE or view:
        return u'gameface', view or linkage
    if linkage:
        return u'flash', linkage
    return u'standard', u''


def time_of(message, created, arrived):
    """The time over a card: when the mod got the notification, for every kind. The player asked for
    one rule (16 December 2026). Without a recorded arrival, it is the start of the battle of a
    battle result, and then the time when the server made the message."""
    if arrived:
        return arrived
    try:
        timestamp = float(message.get('timestamp') or 0)
    except (TypeError, ValueError):
        timestamp = 0.0
    return timestamp if timestamp > 0 else created or 0


def is_receipt(lines):
    """True when the first line of a text is the title of a receipt, in the language of the client."""
    if not _receipt_titles:
        _receipt_titles.extend(_localized(key, fallback).strip() for key, fallback in _RECEIPT_TITLES)
    return bool(lines) and lines[0] in _receipt_titles


def _localized(key, fallback):
    """A text of the client in the language of the game, or the English text outside the game."""
    try:
        from helpers import i18n
        found = text.to_unicode(i18n.makeString(key))
    except Exception:
        return fallback
    return found if found and found != key else fallback


def _link_of(item):
    try:
        return text.to_unicode(web_link(item) or u'')
    except Exception:
        return u''


def battle_id(saved, facts):
    """The ID of the battle of a battle result, as a string: the saved data of the notification
    (BattleResultsFormatter saves arenaUniqueID there), or the raw message. Empty when unknown."""
    for value in (saved, (facts or {}).get('au')):
        if isinstance(value, (int, long)) and not isinstance(value, bool) and value > 0:
            return unicode(value)
    return u''


def outline(value, depth=_OUTLINE_DEPTH):
    """The shape of the data of a server message, for the log: the values of the first levels, and
    for a deeper or longer part only its size."""
    if isinstance(value, dict):
        if depth <= 0:
            return u'{%d keys}' % len(value)
        keys = sorted(value, key=lambda key: text.to_unicode(repr(key)))
        shown = dict((text.to_unicode(key) if isinstance(key, basestring) else repr(key),
                      outline(value[key], depth - 1)) for key in keys[:_OUTLINE_KEYS])
        if len(keys) > _OUTLINE_KEYS:
            shown[u'...'] = u'%d more keys' % (len(keys) - _OUTLINE_KEYS)
        return shown
    if isinstance(value, (list, tuple, set, frozenset)):
        items = list(value)
        if depth <= 0 or not items:
            return u'[%d items]' % len(items)
        first = outline(items[0], depth - 1)
        return [first, u'%d items' % len(items)] if len(items) > 1 else [first]
    if isinstance(value, str):
        # A compact descriptor of the client is binary: the log shows its repr.
        try:
            value = value.decode('utf-8')
        except UnicodeDecodeError:
            return text.to_unicode(repr(value[:40]))
    if isinstance(value, unicode) and len(value) > 80:
        return value[:80] + u'...'
    return value


def summary(value, limit):
    """A JSON text of some data, for the log."""
    try:
        found = json.dumps(value, default=repr, sort_keys=True, ensure_ascii=False)
    except Exception:
        found = repr(value)
    found = text.to_unicode(found)
    return found if len(found) <= limit else found[:limit] + u'...'
