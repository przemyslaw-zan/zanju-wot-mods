# -*- coding: utf-8 -*-
"""The battle side: one session for each battle page, which feeds the panel.

The session reads three client sources:

* The ammo controller (`sessionProvider.shared.ammo`), the source of the ammo bar. The order of
  the boxes is `getOrderedShellsLayout()`, the order in which the ammo bar adds its slots. The
  current shell and the next shell come from `getCurrentShellCD()` and `getNextShellCD()`, which
  the ammo bar also follows.
* The crosshair controller (`sessionProvider.shared.crosshair`): the view. The panel shows in the
  arcade and sniper views only, at the place that the settings give for that view (see config).
* The event bus of the battle: the events that hide the crosshair (`GUI_VISIBILITY` and the
  `CROSSHAIR_VISIBILITY` toggle, as `EventBusPlugin` in crosshair/plugins.py handles them), and
  the screens of statistics that cover the battle.

The short name of each shell type is the client's own localized text,
`R.strings.item_types.shell.kindsAbbreviation.<kind>`, which its SPG panel shows too. The session
writes what it reads to `hud.Feed`, and the panel in the battle HUD draws it (see hud.py).

Every client import stays inside a function, so this module is importable outside the game.
"""
from __future__ import absolute_import, print_function, unicode_literals

from . import config, shells
from .hud import Feed

_state = {'installed': False, 'logger': None, 'session': None}
_patched = []

# The screens of statistics that cover the battle while their key is down, by the names of
# `GameEvent` in gui/shared/events.py. A name that a client does not have is skipped.
_STATS_EVENTS = ('FULL_STATS', 'FULL_STATS_QUEST_PROGRESS', 'FULL_STATS_PERSONAL_RESERVES', 'EVENT_STATS')


class _Session(object):
    """The panel of one battle page, and the subscriptions that feed it."""

    def __init__(self, logger, provider, feed=None):
        self.logger = logger
        self.provider = provider
        self.panel = feed if feed is not None else Feed(logger)
        self.subscriptions = []
        self.listeners = []
        self.labels = {}
        self.crosshair_off = False
        self.logged_labels = None
        self.view_id = None

    def start(self):
        ammo = self.provider.shared.ammo
        crosshair = self.provider.shared.crosshair
        if ammo is None or crosshair is None:
            self.logger.info('Shell panel: no ammo or crosshair controller in this battle')
            return False
        # Also every update of a count, which costs one comparison when nothing changed: a new
        # setup of the vehicle can clear the next shell with no event of its own
        # (`resetShellsSettings` in ammo_ctrl.py).
        for event in (ammo.onShellsAdded, ammo.onShellsUpdated, ammo.onShellsCleared,
                      ammo.onCurrentShellChanged, ammo.onCurrentShellReset, ammo.onNextShellChanged):
            self._subscribe(event, self.refresh)
        self._subscribe(crosshair.onCrosshairViewChanged, self._on_view)
        self._bind_events()
        self._on_view(crosshair.getViewID())
        self.apply_settings()
        self.refresh()
        return True

    def apply_settings(self):
        """Take the settings: the master switch of the menu, and the place of the panel. Mod Menu
        opens only in the garage, so the settings do not change during a battle."""
        self.panel.set_hidden('off', not config.enabled())
        self._place()

    def stop(self):
        while self.subscriptions:
            event, handler = self.subscriptions.pop()
            try:
                event -= handler
            except Exception:
                self.logger.exception('Failed to unsubscribe from a battle event')
        self._unbind_events()
        self.panel.close()

    def _subscribe(self, event, handler):
        def guarded(*args, **kwargs):
            self.panel.guard('battle event', handler)
        event += guarded
        self.subscriptions.append((event, guarded))

    # -- content ------------------------------------------------------------------------------

    def refresh(self):
        ammo = self.provider.shared.ammo
        if ammo is None:
            return
        order = [(item[0], getattr(item[1], 'kind', '')) for item in ammo.getOrderedShellsLayout()]
        rows = shells.shell_rows(order, ammo.getCurrentShellCD(), ammo.getNextShellCD(), self._label)
        labels = [row['label'] for row in rows]
        if labels != self.logged_labels:
            # Only when the shell types change, so a change of the current shell writes no line.
            self.logged_labels = labels
            self.logger.info('Shell panel: %s', ', '.join(labels) or 'no shells')
        self.panel.set_rows(rows)

    def _label(self, kind):
        label = self.labels.get(kind)
        if label is None:
            label = _client_label(kind) or kind
            self.labels[kind] = label
        return label

    # -- crosshair ----------------------------------------------------------------------------

    def _on_view(self, view_id=None):
        from gui.battle_control.battle_constants import CROSSHAIR_VIEW_ID
        if view_id is None:
            view_id = self.provider.shared.crosshair.getViewID()
        if view_id != self.view_id:
            self.view_id = view_id
            names = [name for name in dir(CROSSHAIR_VIEW_ID) if getattr(CROSSHAIR_VIEW_ID, name) == view_id]
            self.logger.debug('Shell panel: crosshair view %s', names[0] if names else view_id)
        shown = [getattr(CROSSHAIR_VIEW_ID, name) for name in shells.SHOWN_VIEWS]
        self.panel.set_hidden('view', view_id not in shown)
        self._place()

    def _place(self):
        """Put the panel at the place that the settings give for the view. In the strategic view
        and after a death the panel hides, and it keeps the last place."""
        from gui.battle_control.battle_constants import CROSSHAIR_VIEW_ID
        if self.view_id == CROSSHAIR_VIEW_ID.SNIPER:
            self.panel.set_offset(config.offset(config.SNIPER))
        elif self.view_id == CROSSHAIR_VIEW_ID.ARCADE:
            self.panel.set_offset(config.offset(config.ARCADE))

    # -- events -------------------------------------------------------------------------------

    def _bind_events(self):
        from gui.shared import EVENT_BUS_SCOPE, g_eventBus
        from gui.shared.events import GameEvent
        listen = [(GameEvent.GUI_VISIBILITY, self._on_gui_visibility),
                  (GameEvent.CROSSHAIR_VISIBILITY, self._on_crosshair_visibility)]
        for name in _STATS_EVENTS:
            event_type = getattr(GameEvent, name, None)
            if event_type is not None:
                listen.append((event_type, self._on_stats))
        for event_type, handler in listen:
            g_eventBus.addListener(event_type, handler, scope=EVENT_BUS_SCOPE.BATTLE)
            self.listeners.append((event_type, handler))

    def _unbind_events(self):
        if not self.listeners:
            return
        from gui.shared import EVENT_BUS_SCOPE, g_eventBus
        while self.listeners:
            event_type, handler = self.listeners.pop()
            try:
                g_eventBus.removeListener(event_type, handler, scope=EVENT_BUS_SCOPE.BATTLE)
            except Exception:
                self.logger.exception('Failed to remove the %s listener', event_type)

    def _on_gui_visibility(self, event):
        self.panel.guard('interface visibility event', self.panel.set_hidden, 'gui',
                         not (event.ctx or {}).get('visible', True))

    def _on_crosshair_visibility(self, _event):
        # A toggle with no state in it, as the crosshair itself reads it.
        self.crosshair_off = not self.crosshair_off
        self.panel.guard('crosshair visibility event', self.panel.set_hidden, 'crosshair', self.crosshair_off)

    def _on_stats(self, event):
        self.panel.guard('statistics event', self.panel.set_hidden, 'stats:%s' % event.eventType,
                         bool((event.ctx or {}).get('isDown')))


def _client_label(kind):
    """The client's short name of a shell kind, such as "AP" or "HEAT", or '' if it has none."""
    if not kind:
        return ''
    try:
        from gui.impl import backport
        from gui.impl.gen import R
        resource = R.strings.item_types.shell.kindsAbbreviation.dyn(kind)
        # A kind with no short name gives an accessor that is false, as the SPG panel of the
        # client reads it (SPGShotResultIndicatorPlugin in crosshair/plugins.py).
        if not resource:
            return ''
        return backport.text(resource())
    except Exception:
        return ''


def _start(logger):
    from helpers import dependency
    from skeletons.gui.battle_session import IBattleSessionProvider
    session = _Session(logger, dependency.instance(IBattleSessionProvider))
    if not session.start():
        session.stop()
        return None
    return session


def _on_page_populated():
    _end()
    logger = _state['logger']
    try:
        _state['session'] = _start(logger)
    except Exception:
        logger.exception('Failed to open the shell panel')


def _end():
    session = _state['session']
    _state['session'] = None
    if session is not None:
        try:
            session.stop()
        except Exception:
            _state['logger'].exception('Failed to close the shell panel')


def install(logger):
    """Feed the panel from each battle page, and stop with the page."""
    if _state['installed']:
        return
    from gui.Scaleform.daapi.view.battle.shared.page import SharedPage
    from PlayerEvents import g_playerEvents
    _state['logger'] = logger
    original_populate = SharedPage._populate
    original_dispose = SharedPage._dispose

    def _populate(self, *args, **kwargs):
        result = original_populate(self, *args, **kwargs)
        _on_page_populated()
        return result

    def _dispose(self, *args, **kwargs):
        _end()
        return original_dispose(self, *args, **kwargs)

    SharedPage._populate = _populate
    SharedPage._dispose = _dispose
    _patched.append((SharedPage, '_populate', original_populate))
    _patched.append((SharedPage, '_dispose', original_dispose))
    g_playerEvents.onAvatarBecomeNonPlayer += _on_avatar_left
    _state['installed'] = True


def _on_avatar_left(*args):
    # The battle ended without a dispose of the page, such as on a disconnect.
    _end()


def uninstall(logger):
    if not _state['installed']:
        return
    _end()
    try:
        from PlayerEvents import g_playerEvents
        g_playerEvents.onAvatarBecomeNonPlayer -= _on_avatar_left
    except Exception:
        logger.exception('Failed to unsubscribe from onAvatarBecomeNonPlayer')
    while _patched:
        owner, name, original = _patched.pop()
        setattr(owner, name, original)
    _state['installed'] = False
