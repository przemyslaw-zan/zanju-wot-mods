# -*- coding: utf-8 -*-
"""
zanju_an.main

A notification window with tabs, in the place of the native list. The bell in the garage footer opens
it, and with Ctrl down the bell opens the native list as before (bell.py). The client itself draws
the cards in the window (flash_list.py). The window has tabs of its own (categories.py). While it is
open, the native pop-ups stay hidden, as for the native list (popups.py). The tab "battles" can show
only the battles that can take the manageable XP multiplier now. When the hooks of the bell fail, for
example after an update of the client, the bell opens the native list.

A notification is unread until the player reads it: the mouse stays over its card for a moment,
the player presses a button of the card or leaves its tab, or a pop-up shows it (popups.py). The
count of a tab is the number of the red dots in it, and the bell shows the sum of all tabs.

The log gets one line for each new kind of notification in a session (`Inventory:`), for the rules of
the tabs. Each notification also knows who sent it: a function of the client, or a mod (see
origins). The log also gets the outline of the data of the first server message of each kind
(`Server data of`), the unread counts of the mod and of the client (`Unread:`), and the battles for
the manageable XP multiplier.

BigWorld scripting uses Python 2.7.
"""
from __future__ import absolute_import

import logging
import sys
import time

from . import bell, categories, flash_list, origins, popups, samples, snapshot, text
from .constants import LOGGER_NAME, MOD_ID, MOD_VERSION
from .sources import Sources

_logger = logging.getLogger(LOGGER_NAME)

_REFRESH_SECONDS = 0.1
# The account data that holds the battles that can take the manageable XP multiplier
# (StatsRequester.additionalXPCache). The battle results window of the client listens to it too.
_XP_CACHE_PATH = 'account._additionalXPCache'
_COPY_LOG_LIMIT = 60
_NAMES_LOG_LIMIT = 160
# The tooltip of the bell, under the name of the window.
_BELL_TEXT = u'View notifications. Hold Ctrl and click to open the native Notification Center.'

_patches = []
_subscriptions = []
_reported = set()
_type_names = {}
_sources = Sources()
# The tab and the filter of the window stay for the session, also when the window closes.
_state = {'tab': categories.BATTLES, 'xpOnly': False, 'native': False, 'refreshId': None, 'xpLogged': None,
          'copied': False, 'tabs': [], 'counts': None}
# The keys of the read notifications: the player read them in the window (_on_read and _read_tab), or
# the client showed them as a pop-up or as an alert (popups.py). They stay for the session, because
# the client keeps the key of a notification after a battle.
_seen = set()
_bell_count = bell.Count()
_inventory = set()
_server_data_logged = set()
_mods = origins.ModIndex(_logger)
# The sender of the client message that the client makes now, and the translation key of the
# pushI18nMessage call that makes it. The client makes a message inside the push call
# (ServiceChannelManager.__addClientMessage), so the stacks are empty between two calls.
_origin_stack = []
_key_stack = []
# The raw server message that the client got last. The client fires onChatMessageReceived with it
# just before it formats it (ServiceChannelManager.__addServerMessage).
_last_raw = [None]


def _guard(what, function, *args):
    try:
        return function(*args)
    except Exception:
        if what not in _reported:
            _reported.add(what)
            _logger.exception('%s failed (reported once)', what)
    return None


def _patch(owner, name, make_wrapper):
    original = getattr(owner, name)
    # None when the class inherits the method: fini then deletes the wrapper.
    own = owner.__dict__.get(name)
    setattr(owner, name, make_wrapper(original))
    _patches.append((owner, name, own))


def _on_action(type_id, entity_id, action):
    """A button or a link of the window: the same handler as the native list."""
    from notification import NotificationMVC
    type_id = int(type_id)
    entity_id = long(entity_id)
    _logger.info('Action %r on %s:%s from the notification window', action, type_id, entity_id)
    _on_read(u'%s:%s' % (type_id, entity_id))
    if action == samples.ACTION:
        return
    NotificationMVC.g_instance.handleAction(type_id, entity_id, action)


def _on_copy(selected):
    """The right mouse button copies the selected text of a card."""
    import BigWorld
    selected = text.to_unicode(selected)
    if not selected:
        return
    BigWorld.wg_copyToClipboard(selected)
    if not _state['copied']:
        _state['copied'] = True
        _logger.info('Copied %d characters: %r', len(selected), selected[:_COPY_LOG_LIMIT])


def _on_read(key):
    """The player read one notification: its counts change."""
    if key not in _seen:
        _seen.add(key)
        _schedule_refresh()


def _read_tab(tab):
    """The player leaves a tab: it has no unread notification now."""
    _seen.update(key for key, item_tab in _state['tabs'] if item_tab == tab)


def _show_alert(notification):
    """Show an alert while the window holds the list state, as the native list does."""
    from notification import NotificationMVC
    NotificationMVC.g_instance.getAlertController().showAlertMessage(notification)
    if popups.read_after_alert(notification):
        _on_read(snapshot.key_of(notification))


_holder = popups.Holder(_logger, _guard, lambda: _state['native'], _show_alert)


def _on_open_changed(is_open):
    if is_open:
        _guard('pop-up hold', _holder.open, _model())
    else:
        _read_tab(_state['tab'])
        _schedule_refresh()
        _guard('pop-up hold', _holder.close, _model())


def _on_bell():
    """A press on the bell: open the window, or close it. Ctrl with Shift adds or removes the
    samples. True when the press is for the mod. With Ctrl alone it is for the native list."""
    if _key_is_down('CONTROL'):
        if not _key_is_down('SHIFT'):
            return False
        _toggle_samples()
    elif _flash.is_open():
        _logger.info('Bell: the window closes')
        _flash.close()
    elif not _flash.just_closed():
        # A press on the bell closes the window first, and its release must not open it again.
        _logger.info('Bell: the window opens')
        return _flash.open()
    return True


def _key_is_down(name):
    """Whether one of the two keys CONTROL or SHIFT is down."""
    import BigWorld
    import Keys
    return any(BigWorld.isKeyDown(getattr(Keys, 'KEY_%s%s' % (side, name))) for side in 'LR')


def _toggle_samples():
    """Add a sample of each custom card of the client, or remove them (samples.py). Then the window
    shows them."""
    model = _model()
    if model is None:
        return
    if samples.present(model):
        _logger.info('Samples: %d removed', samples.remove(model))
        if _state['tab'] == samples.TAB:
            _state['tab'] = categories.BATTLES
    else:
        added = samples.add(model, time.time(), _sources.on_item, _on_sample_error)
        _logger.info('Samples: %d added', added)
        _state['tab'] = samples.TAB
        _flash.open()
    _schedule_refresh()


def _on_sample_error(template):
    _logger.exception('Samples: %s failed', template)


def _push_flash():
    """Send the tabs, the filter and the cards of the active tab to the window (flash_list.py)."""
    model = _model()
    if model is None or not _flash.is_open():
        return
    items = _collect(model)
    eligible = set(_guard('XP multiplier cache', _xp_battles) or [])
    _guard('XP multiplier log', _log_xp, eligible, items)
    by_key = dict((item['k'], item) for item in items)
    unread = set(_unread_keys(items))
    tab = _state['tab']
    option = None
    if tab == categories.BATTLES:
        count = sum(1 for item in items if item['c'] == tab and item.get('au') in eligible)
        option = {'label': flash_list.XP_LABEL % count, 'checked': _state['xpOnly']}
    cards = []
    for native in snapshot.visible_items(model):
        item = by_key.get(snapshot.key_of(native))
        if item is None or item['c'] != tab:
            continue
        if option is None or not option['checked'] or item.get('au') in eligible:
            cards.append((item['k'], native, item['tm']))
    _flash.show(flash_list.tabs_of(_state['tabs'], unread, tab), option, cards, unread)


def _on_tab(tab):
    if tab in categories.TABS or tab == samples.TAB:
        if tab != _state['tab']:
            _read_tab(_state['tab'])
        _state['tab'] = tab
        _push_flash()


def _on_xp_option():
    _state['xpOnly'] = not _state['xpOnly']
    _push_flash()


_flash = flash_list.FlashList(_logger, _guard, flash_list.Handlers(
    ready=_push_flash, tab=_on_tab, option=_on_xp_option, action=_on_action, read=_on_read, copy=_on_copy,
    open=_on_open_changed))


# ---------------------------------------------------------------------------------------------
# The notifications.

def _model():
    from notification import NotificationMVC
    return NotificationMVC.g_instance.getModel()


def _on_item_error(item):
    # snapshot.build calls this from its except block, so the traceback is still available.
    key = 'the data of one %s' % item.__class__.__name__
    if key not in _reported:
        _reported.add(key)
        _logger.exception('%s failed (reported once)', key)


def _collect(model):
    """What the mod knows about each notification now (snapshot.build). It also updates the tabs and
    the unread count, and writes the new kinds to the log."""
    items = snapshot.build(model, _sources, _type_names, time.time(), _on_item_error)
    for item in items:
        if samples.is_sample(item['k']):
            item['c'] = samples.TAB
    _log_inventory(items)
    _state['tabs'] = [(item['k'], item['c']) for item in items]
    _show_unread(len(_unread_keys(items)))
    return items


def _unread_keys(items):
    return [item['k'] for item in items if not item.get('q') and item['k'] not in _seen]


def _update_unread():
    # The count on the bell while the window is closed, with the rule of _unread_keys.
    model = _model()
    if model is None:
        return
    count = 0
    for item in snapshot.visible_items(model):
        if snapshot.key_of(item) in _seen:
            continue
        template, source, _, _ = _sources.describe(item, item.getType() == snapshot.MESSAGE_TYPE, None)
        if not snapshot.never_unread(item, source, template):
            count += 1
    _show_unread(count)


def _show_unread(count):
    """Put the unread count on the bell. The log gets each new pair of this count and the count of
    the client, for the comparison."""
    _bell_count.set(count)
    native = _guard('native count', _native_counts)
    pair = (count, native)
    if native is None or pair == _state['counts']:
        return
    _state['counts'] = pair
    _logger.info('Unread: mod %d, client %d (info %d, invitations %d, offers %d)', count, sum(native), *native)


def _native_counts():
    model = _model()
    if model is None:
        return None
    return tuple(model.getNotifiedMessagesCount(group) for group in ('info', 'invite', 'offer'))


def _xp_battles():
    """The IDs of the battles that can take the manageable XP multiplier now, as strings. The
    server keeps them in the stats of the account: battle ID -> vehicle, bonus type and extra XP
    (StatsRequester.additionalXPCache). The client asks nothing else to offer the multiplier."""
    from helpers import dependency
    from skeletons.gui.shared import IItemsCache
    cache = dependency.instance(IItemsCache).items.stats.additionalXPCache or {}
    return sorted(unicode(battle) for battle in cache)


def _log_xp(eligible, items):
    # One line each time the battles change, to check the filter in the game.
    listed = set(item.get('au') for item in items if item.get('au'))
    key = (tuple(sorted(eligible)), tuple(sorted(listed)))
    if key == _state['xpLogged']:
        return
    _state['xpLogged'] = key
    _logger.info('Manageable XP multiplier: %d battles can take it %s; the list has %d battles, %d of them can take it',
                 len(eligible), sorted(eligible), len(listed), len(listed.intersection(eligible)))


def _on_xp_cache(*args):
    _guard('refresh schedule', _schedule_refresh)


def _log_inventory(items):
    # One line for each kind of notification: its type, source, template, renderer, layout, sender,
    # mod and translations (snapshot `cl`), its native group, its style, its tab and the rule of the
    # tab, with the start of its text. The rule `words` marks a kind that known_kinds.py does not have.
    for item in items:
        key = tuple(item['cl']) + (item['g'], item['st'], item['c'])
        if key in _inventory:
            continue
        _inventory.add(key)
        type_name, source, template, renderer, layout, sent_by, mod, names = item['cl']
        _logger.info('Inventory: type=%s source=%s template=%s renderer=%s layout=%s by=%s mod=%s names=%s group=%s '
                     'style=%s tab=%s rule=%s text=%r', type_name, source or '-', template or '-', renderer,
                     layout or '-', sent_by or '-', mod or '-', names[:_NAMES_LOG_LIMIT] or '-', item['g'],
                     item['st'] or '-', item['c'], item['ru'], item['tx'][:90])


def _log_server_data(client_id, raw):
    # The outline of the data of the first server message of each kind (source and template) in a
    # session: the fields that the tabs and the filters can read. `raw` is the raw message that
    # Sources.on_message paired with this message.
    if raw is None:
        return
    info = _sources.messages.get(client_id) or {}
    key = (info.get('source'), info.get('template'))
    if key in _server_data_logged:
        return
    _server_data_logged.add(key)
    _logger.info('Server data of %s (%s): %s', key[0] or '-', key[1] or '-',
                 snapshot.summary(snapshot.outline(getattr(raw, 'data', None)), snapshot.SERVER_DATA_LOG_LIMIT))


def _capture_origin(kind=None):
    """The sender on the call stack now (origins.sender), with the translation key of the
    pushI18nMessage call around it, and the client type of the message (`kind`)."""
    found = origins.sender(sys._getframe(), _mods)
    if found is None:
        found = {'by': None, 'mod': None}
    if _key_stack:
        found['key'] = _key_stack[-1]
    if kind:
        found['kind'] = kind
    return found


def _message_kind(method, args, kwargs):
    """The name of the client type of a push: an SM_TYPE for pushClientSysMessage, and an
    SCH_CLIENT_MSG_TYPE for pushClientMessage."""
    value = args[1] if len(args) > 1 else kwargs.get('msgType')
    if value is None:
        return None
    if method == 'pushClientSysMessage':
        return text.to_unicode(value.name())
    from messenger.m_constants import SCH_CLIENT_MSG_TYPE
    for name, number in SCH_CLIENT_MSG_TYPE.__dict__.items():
        if not name.startswith('_') and number == value:
            return text.to_unicode(name)
    return u'type %s' % (value,)


def _refresh_now():
    _state['refreshId'] = None
    if _flash.is_open():
        _guard('window cards', _push_flash)
    else:
        _guard('unread count', _update_unread)


def _schedule_refresh():
    # Also while the window is closed: the bell shows the unread count.
    if _state['refreshId'] is not None:
        return
    import BigWorld
    _state['refreshId'] = BigWorld.callback(_REFRESH_SECONDS, lambda: _guard('refresh', _refresh_now))


def _cancel_refresh():
    refresh_id, _state['refreshId'] = _state['refreshId'], None
    if refresh_id is not None:
        try:
            import BigWorld
            BigWorld.cancelCallback(refresh_id)
        except Exception:
            pass


# ---------------------------------------------------------------------------------------------
# Hooks.

def _hook_sources():
    from messenger.doc_loaders.html_templates import MessageTemplates
    from messenger.formatters.service_channel import ClientSysMessageFormatter, ServiceChannelFormatter
    from messenger.proto.bw.wrappers import ServiceChannelMessage
    from messenger.proto.events import g_messengerEvents

    def wrap_format(original):
        def format(self, key, *args, **kwargs):
            result = original(self, key, *args, **kwargs)
            _guard('template record', _sources.on_template, result, key)
            return result
        return format

    def wrap_server_settings(original):
        def _getGuiSettings(self, data, *args, **kwargs):
            result = original(self, data, *args, **kwargs)
            raw = data if isinstance(data, ServiceChannelMessage) else None
            _guard('server settings record', _sources.on_server_settings, result, raw)
            return result
        return _getGuiSettings

    def client_type(data):
        if isinstance(data, tuple) and data and data[0]:
            return data[0][0]
        return None

    def wrap_client_settings(original):
        def _getGuiSettings(self, data, *args, **kwargs):
            result = original(self, data, *args, **kwargs)
            _guard('client settings record', lambda: _sources.on_client_settings(result, client_type(data)))
            return result
        return _getGuiSettings

    _patch(MessageTemplates, 'format', wrap_format)
    _patch(ServiceChannelFormatter, '_getGuiSettings', wrap_server_settings)
    _patch(ClientSysMessageFormatter, '_getGuiSettings', wrap_client_settings)

    def on_chat(sequence_id, raw):
        _last_raw[0] = raw

    def on_server_message(client_id, formatted, settings):
        raw = _guard('message record', _sources.on_message, client_id, formatted, settings, _last_raw[0])
        _guard('server data log', _log_server_data, client_id, raw)

    def on_client_message(client_id, formatted, settings):
        _guard('message record', _sources.on_message, client_id, formatted, settings)
        if _origin_stack and _origin_stack[-1]:
            _guard('origin record', _sources.on_origin, ('m', client_id), _origin_stack[-1])

    channel = g_messengerEvents.serviceChannel
    for event, handler in ((channel.onChatMessageReceived, on_chat),
                           (channel.onServerMessageReceived, on_server_message),
                           (channel.onClientMessageReceived, on_client_message)):
        event += handler
        _subscriptions.append((event, handler))


def _hook_model():
    from notification.NotificationsCollection import NotificationsCollection
    from notification.NotificationsModel import NotificationsModel
    from notification.settings import NOTIFICATION_TYPE

    for name, value in NOTIFICATION_TYPE.__dict__.items():
        if not name.startswith('_') and isinstance(value, int):
            _type_names[value] = name

    def note_item(item):
        if item.getType() != 1:
            _sources.on_item(item.getType(), item.getID())
        key = ('n', item.getType(), item.getID())
        if key not in _sources.origins:
            found = _capture_origin()
            if not origins.is_relay(found):
                _sources.on_origin(key, found)

    def wrap_add(original):
        def addItem(self, item):
            result = original(self, item)
            _guard('item record', note_item, item)
            _guard('refresh schedule', _schedule_refresh)
            return result
        return addItem

    def wrap_refreshing(original):
        def refreshing(self, *args, **kwargs):
            result = original(self, *args, **kwargs)
            _guard('refresh schedule', _schedule_refresh)
            return result
        return refreshing

    def wrap_cleanup(original):
        def cleanUp(self):
            # The garage goes away, for a battle or a logout. The window goes with it.
            _guard('window close', _flash.close)
            _cancel_refresh()
            _state['native'] = False
            return original(self)
        return cleanUp

    _patch(NotificationsCollection, 'addItem', wrap_add)
    for name in ('removeItem', 'updateItem', 'removeItemsByType'):
        _patch(NotificationsCollection, name, wrap_refreshing)
    for name in ('incrementNotifiedMessagesCount', 'decrementNotifiedMessagesCount', 'resetNotifiedMessagesCount',
                 'setup'):
        _patch(NotificationsModel, name, wrap_refreshing)
    _patch(NotificationsModel, 'cleanUp', wrap_cleanup)


def _hook_native_list():
    from notification.NotificationListView import NotificationListView

    def on_open():
        _state['native'] = True
        _logger.info('Native list opened')

    def wrap_populate(original):
        def _populate(self):
            result = original(self)
            _guard('native list open', on_open)
            return result
        return _populate

    def on_close():
        _state['native'] = False
        _logger.info('Native list closed')
        _schedule_refresh()

    def wrap_dispose(original):
        def _dispose(self):
            _guard('native list close', on_close)
            result = original(self)
            # The native list put the model in the pop-up state. An open window takes it back.
            _guard('pop-up hold', _holder.native_closed, _model())
            return result
        return _dispose

    _patch(NotificationListView, '_populate', wrap_populate)
    _patch(NotificationListView, '_dispose', wrap_dispose)


def _find_events():
    """The packages of the events, for the rules of the tabs (categories.py)."""
    _sources.events = origins.event_packages()
    _logger.info('Event packages of the client: %s', ', '.join(sorted(_sources.events)) or 'none')


def _hook_origins():
    """The client makes each client message inside one of the two push calls of the service
    channel, so a wrapper there sees its sender on the stack (origins)."""
    from gui.Scaleform.SystemMessagesInterface import SystemMessagesInterface
    from messenger.proto.bw.ServiceChannelManager import ServiceChannelManager

    def wrap_push(original):
        method = original.__name__

        def push(self, *args, **kwargs):
            kind = _guard('message kind', _message_kind, method, args, kwargs)
            _origin_stack.append(_guard('origin capture', _capture_origin, kind))
            try:
                return original(self, *args, **kwargs)
            finally:
                _origin_stack.pop()
        return push

    def wrap_i18n(original):
        def pushI18nMessage(self, key, *args, **kwargs):
            _key_stack.append(key)
            try:
                return original(self, key, *args, **kwargs)
            finally:
                _key_stack.pop()
        return pushI18nMessage

    _patch(ServiceChannelManager, 'pushClientSysMessage', wrap_push)
    _patch(ServiceChannelManager, 'pushClientMessage', wrap_push)
    _patch(SystemMessagesInterface, 'pushI18nMessage', wrap_i18n)


def _hook_popups():
    """A pop-up or an alert of the info group makes its notification read, as for the bell
    (popups.py). The two methods are private methods of the viewer, under their mangled names."""
    from notification.NotificationPopUpViewer import NotificationPopUpViewer

    def wrap(original, read):
        def show(self, notification):
            result = original(self, notification)
            if _guard('pop-up read rule', read, notification):
                _guard('pop-up read', _on_read, snapshot.key_of(notification))
            return result
        return show

    _patch(NotificationPopUpViewer, '_NotificationPopUpViewer__sendMessageForDisplay',
           lambda original: wrap(original, popups.read_after_popup))
    _patch(NotificationPopUpViewer, '_NotificationPopUpViewer__showAlertMessage',
           lambda original: wrap(original, popups.read_after_alert))


def _hook_bell():
    """The press, the tooltip and the count of the bell in the garage footer (bell.py)."""
    from gui.impl.lobby.page.lobby_footer import LobbyFooter
    from gui.impl.lobby.page.notifications_center_presenter import NotificationsCenterPresenter

    def wrap_popover(original):
        def createPopOver(self, event):
            if _guard('bell press', bell.is_press, event) and _guard('bell', _on_bell):
                # The client writes a warning to the log about a request without a window.
                return None
            return original(self, event)
        return createPopOver

    def wrap_tooltip(original):
        def createToolTip(self, event):
            own = _guard('bell tooltip', bell.own_tooltip, event, flash_list.TITLE, _BELL_TEXT)
            return original(self, own or event)
        return createToolTip

    def wrap_count(original):
        def update(self):
            if not _guard('bell count', _bell_count.attach, self):
                original(self)
        return update

    _patch(NotificationsCenterPresenter, '_NotificationsCenterPresenter__updateNotifiedMessagesCount', wrap_count)
    # A request without a target goes to the view of the document, which is the footer.
    _patch(LobbyFooter, 'createPopOver', wrap_popover)
    _patch(LobbyFooter, 'createToolTip', wrap_tooltip)


def _hook_disconnect():
    """A logout ends the session of the notifications: the next one can give their keys again."""
    from helpers import dependency
    from skeletons.connection_mgr import IConnectionManager

    def on_disconnected(*args):
        _seen.clear()
        _state['counts'] = None
        _bell_count.set(0)

    event = dependency.instance(IConnectionManager).onDisconnected
    event += on_disconnected
    _subscriptions.append((event, on_disconnected))


def _hook_xp_cache():
    """The battles that can take the manageable XP multiplier change without a notification, for
    example when the player uses the multiplier in the battle results window."""
    from gui.ClientUpdateManager import g_clientUpdateManager
    g_clientUpdateManager.addCallback(_XP_CACHE_PATH, _on_xp_cache)
    _xp_listeners.append(g_clientUpdateManager)


_xp_listeners = []


# ---------------------------------------------------------------------------------------------
# Lifecycle.

def init():
    _logger.info('%s %s initializing', MOD_ID, MOD_VERSION)
    try:
        for step in (_hook_sources, _hook_model, _hook_native_list, _hook_popups,
                     _hook_origins, _find_events, _hook_xp_cache, _hook_bell, _hook_disconnect):
            try:
                step()
            except Exception:
                _logger.exception('Step %s failed', step.__name__)
        _logger.info('%s initialized, %d hooks, %d subscriptions', MOD_ID, len(_patches), len(_subscriptions))
    except Exception:
        _logger.exception('%s failed to initialize', MOD_ID)


def fini():
    try:
        _cancel_refresh()
        _flash.uninstall()
        while _subscriptions:
            event, handler = _subscriptions.pop()
            event -= handler
        while _xp_listeners:
            _xp_listeners.pop().removeCallback(_XP_CACHE_PATH, _on_xp_cache)
        while _patches:
            owner, name, own = _patches.pop()
            if own is None:
                delattr(owner, name)
            else:
                setattr(owner, name, own)
    except Exception:
        _logger.exception('%s error in fini', MOD_ID)
