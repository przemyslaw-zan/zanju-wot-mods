# -*- coding: utf-8 -*-
"""The data that the client does not keep on a notification: its template, source and times.

The two probe sessions of 14 December 2026 (client 2.4.2.1) showed what is missing:

* The template key is the label of each notification, but the client drops it after it formats
  the message. This module reads it where the client makes each message dict, in
  `MessageTemplates.format(key, ...)`.
* The server type and the creation time stay on the raw message. The formatters get the raw
  message in `_getGuiSettings(raw, key)` and make the settings object of the notification. Thus
  the settings object links the notification back to the raw message.
* A notification has no time of arrival. For each message that arrived while the garage loaded,
  the order time is the moment that the garage became ready. The first service channel event of a
  message is its real arrival, so this module records the time there.

The stores keep the objects themselves, so the client cannot give the same id to a new object
while an entry exists.
"""
from __future__ import absolute_import

import calendar
import collections
import re
import time
import weakref

_LINK_LIMIT = 3000


class _Store(object):
    """A map with a size limit, from the identity of an object to some data about that object."""

    def __init__(self, limit=_LINK_LIMIT):
        self._items = collections.OrderedDict()
        self._limit = limit

    def put(self, obj, info):
        key = id(obj)
        self._items.pop(key, None)
        self._items[key] = (obj, info)
        while len(self._items) > self._limit:
            self._items.popitem(last=False)

    def get(self, obj):
        if obj is None:
            return None
        entry = self._items.get(id(obj))
        if entry is not None and entry[0] is obj:
            return entry[1]
        return None


class Sources(object):
    """The labels and times of the notifications of one client session."""

    def __init__(self, clock=time.time):
        self._clock = clock
        self.templates = _Store()
        self.settings = _Store()
        # For each service channel message (by client ID): the first time the mod saw it, its
        # template key, its source label and its creation time.
        self.messages = {}
        # For each other notification (by type ID and entity ID): the first time the mod saw it.
        self.others = {}
        # The sender of each notification (origins.sender), by ('m', client ID) for a service
        # channel message, and by ('n', type ID, entity ID) for a notification that the model got.
        self.origins = {}
        # The packages of the events of the client (origins.event_packages).
        self.events = frozenset()

    # -- recording ----------------------------------------------------------------------------

    def on_template(self, formatted, key):
        if isinstance(formatted, dict):
            self.templates.put(formatted, key)

    def on_server_settings(self, settings, raw):
        """`raw` is the raw service channel message, or None. The settings keep a weak reference to
        it, so that on_message reads the data of this message and not of the last one."""
        if settings is None:
            return
        info = {}
        if raw is not None:
            info['source'] = sys_type_name(getattr(raw, 'type', None))
            info['created'] = utc_to_epoch(getattr(raw, 'createdAt', None))
            info['raw'] = _reference(raw)
        self.settings.put(settings, info)

    def on_client_settings(self, settings, sm_type):
        if settings is None:
            return
        self.settings.put(settings, {'source': u'client:%s' % (sm_type,)})

    def on_message(self, client_id, formatted, settings, raw=None):
        """A service channel event. Only the first event of a message counts: when the garage
        loads, the client sends the event again for each unread message. Returns the raw message
        of this message, when the mod knows it, or None.

        The raw message comes from the settings, when the formatter made them from it. Otherwise
        `raw` stands in: the raw server message that the client got last (`onChatMessageReceived`),
        if its type is the type of this message. A formatter that waits for the items, such as the
        one for automatic maintenance, can let the next raw message in before it finishes. In the
        session of 17 December 2026 a repair thus showed the data of a resupply. The subformatters
        of token quests make the settings from other data, so only `raw` can serve for them.
        """
        if client_id in self.messages:
            return None
        linked = self.settings.get(settings) or {}
        info = dict((name, value) for name, value in linked.items() if name != 'raw')
        reference = linked.get('raw')
        trusted = reference() if reference is not None else None
        if trusted is None and raw is not None:
            raw_source = sys_type_name(getattr(raw, 'type', None))
            if 'source' not in info:
                # A type that stands in is right in all sessions so far, but nothing proves it.
                info['source'] = raw_source
                info['inferred'] = True
                info['created'] = utc_to_epoch(getattr(raw, 'createdAt', None))
            if info.get('source') == raw_source:
                trusted = raw
        if trusted is not None:
            facts = facts_of(info.get('source'), getattr(trusted, 'data', None))
            if facts:
                info['facts'] = facts
        info['arrived'] = self._clock()
        key = self.templates.get(formatted)
        if key is not None:
            info['template'] = key
        self.messages[client_id] = info
        return trusted

    def on_item(self, type_id, entity_id):
        key = (type_id, entity_id)
        if key not in self.others:
            self.others[key] = self._clock()

    def on_origin(self, key, origin):
        """The first sender of a notification stays. The client adds its history again after a
        battle, from code that did not send it."""
        if origin and key not in self.origins:
            self.origins[key] = origin

    # -- reading ------------------------------------------------------------------------------

    def describe(self, item, is_message, message_dict):
        """(template key, source label, arrival time, creation time) of one notification."""
        type_id, entity_id = item.getType(), item.getID()
        template = source = created = None
        arrived = None
        if is_message:
            info = self.messages.get(entity_id) or {}
            template = info.get('template')
            source = info.get('source')
            arrived = info.get('arrived')
            created = info.get('created')
            if source is None:
                linked = self.settings.get(getattr(item, '_settings', None)) or {}
                source = linked.get('source')
                created = created or linked.get('created')
        if template is None:
            template = (self.templates.get(getattr(item, '_entity', None))
                        or self.templates.get(message_dict))
        if arrived is None:
            arrived = self.others.get((type_id, entity_id))
        return template, source, arrived, created

    def is_inferred(self, item, is_message):
        """True when the type of a message is the type of the last raw message (on_message)."""
        return is_message and bool((self.messages.get(item.getID()) or {}).get('inferred'))

    def facts_of_item(self, item, is_message):
        """What facts_of read from the raw server message of a notification, or an empty dict."""
        if not is_message:
            return {}
        return (self.messages.get(item.getID()) or {}).get('facts') or {}

    def origin_of(self, item, is_message):
        """The sender of a notification, or None. A message has the sender of its push. Any other
        notification, and a message that a mod added to the model itself, has the sender of its add."""
        if is_message:
            origin = self.origins.get(('m', item.getID()))
            if origin is not None:
                return origin
        return self.origins.get(('n', item.getType(), item.getID()))


def _reference(obj):
    """A weak reference to `obj`, or a strong one for an object without weak references."""
    try:
        return weakref.ref(obj)
    except TypeError:
        return lambda: obj


def link_path(url):
    """The host and the path of a link, for the log. A long number can be the ID of the account, so
    it becomes #, and the query can hold a key, so it is cut."""
    link = re.sub(r'^[a-z]+://', '', str(url or '').split('?')[0].split('#')[0])
    return re.sub(r'\d{5,}', '#', link).rstrip('/')


def web_link(item):
    """Where the first button of a web notification leads: the kind of its action, with the host and
    the path of its page, or the names of its actions. The name of a web notification is only a counter (`pop-up-1`,
    gui/wgnc/gui_items.py), and it has no kind, so the link is the best label it has."""
    entity = item.getEntity()
    buttons = entity.getButtons() if entity is not None else []
    names = [name.strip() for name in str(buttons[0].action or '').split(',')] if buttons else []
    from gui.wgnc import g_wgncProvider
    notification = getattr(g_wgncProvider, '_WGNCProvider__nots', {}).get(item.getID())
    actions = getattr(notification, 'actions', None)
    for name in names:
        action = actions.getAction(name) if actions is not None else None
        url = action.getURL() if hasattr(action, 'getURL') else None
        if url:
            # The kind tells more than the page for some, such as OpenStrongholdBrowser of a clan.
            return '%s %s' % (action.__class__.__name__, link_path(url))
    return ','.join(names)


def facts_of(source, data):
    """The few values of a raw server message that the tabs and the filters need (categories.py).

    * The sign of an amount, because a credit and a charge share one template: a currency update
      (`amount_delta`, CurrencyUpdateFormatter), an invoice (`amount`, InvoiceReceivedFormatter), and
      the Retraining Orders that the player buys or sells (`operationType`,
      RecertificationFinancialFormatter).
    * The results of a battle: the ID of the battle, whether the player won, and the mode
      (`arenaUniqueID`, `isWinner`, `guiType` and `bonusType`, as BattleResultsFormatter reads them).
    """
    if not isinstance(data, dict) or not source:
        return {}
    if source == u'currencyUpdate':
        return {'sign': _sign(data.get('amount_delta'))}
    if source in (u'invoiceReceived', u'lsInvoiceReceived'):
        return {'sign': _sign(data.get('amount'))}
    if source == u'recertificationFinancial':
        return {'sign': {'sell': 1, 'buy': -1}.get(data.get('operationType'), 0)}
    if source.lower().endswith(u'battleresults'):
        facts = {}
        for key, name in (('arenaUniqueID', 'au'), ('isWinner', 'win'), ('guiType', 'gui'), ('bonusType', 'bonus')):
            value = data.get(key)
            if isinstance(value, (int, long)):
                facts[name] = int(value) if isinstance(value, bool) else value
        return facts
    return {}


def _sign(value):
    try:
        amount = float(value)
    except (TypeError, ValueError):
        return 0
    return 1 if amount > 0 else -1 if amount < 0 else 0


def sys_type_name(index):
    if index is None:
        return None
    try:
        from chat_shared import SYS_MESSAGE_TYPE
        item = SYS_MESSAGE_TYPE[index]
        return item.name() if item is not None else u'type %s' % (index,)
    except Exception:
        return u'type %s' % (index,)


def utc_to_epoch(value):
    """The raw message has naive UTC datetimes. The client reads them in the same way."""
    if value is None:
        return None
    try:
        return float(calendar.timegm(value.timetuple()))
    except Exception:
        return None


def format_time(epoch, now=None):
    """'18:22:05' for today, '13.12 18:22:05' for another day, and '' for no time. The native list
    shows no seconds, but the player asked for them (15 December 2026)."""
    try:
        epoch = float(epoch)
    except (TypeError, ValueError):
        return u''
    if epoch <= 0:
        return u''
    now = time.time() if now is None else now
    stamp = time.localtime(epoch)
    if stamp[:3] == time.localtime(now)[:3]:
        return unicode(time.strftime('%H:%M:%S', stamp))
    return unicode(time.strftime('%d.%m %H:%M:%S', stamp))
