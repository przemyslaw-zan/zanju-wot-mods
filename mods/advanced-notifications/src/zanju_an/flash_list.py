# -*- coding: utf-8 -*-
"""The notification window with the cards of the client itself (18 December 2026). A click on the
button in the footer opens it.

The native list is a Flash view. Its cards are classes of the client: ServiceMessageItemRenderer of
lobby.swf draws the standard cards, the 16 custom layouts and the Gameface views. The client loads
the SWF of a mod into the same application domain (LoaderManager), so the Flash view of the mod
(ui/ZanjuNotificationList.as) makes the list of the client by its name. Python gives it the data of
the native list, NotificationDecorator.getListVO. Thus the mod draws no card, and a new card of a
later version of the client needs no work.

The mod draws the frame, the tabs, the filter and the time over each card. The client hides the time
on some custom cards, and a Gameface view has none, so the mod leaves the native time empty and draws
its own over every card.

Python reads the mouse in each frame while the window is open: a press on an edge resizes the window,
and a press outside closes it, as the native list closes. The client sends no focus event for a
Flash view (measured on 18 December 2026).

Every client import stays inside a function, so the tests can import this module outside the game.
"""
from __future__ import absolute_import

import collections
import time

from . import frame, samples

ALIAS = 'ZanjuNotificationList'
SWF_FILE = 'zanju-notification-list.swf'
# The name of the mod without the brand, as in the header of Directives Helper.
TITLE = u'Advanced Notifications'
TAB_LABELS = ((u'battles', u'Battles'), (u'earnings', u'Earnings'), (u'expenses', u'Expenses'),
              (u'special', u'Special'), (u'system', u'System'), (u'other', u'Other'))
EMPTY_TEXT = u'No notifications in this tab.'
XP_LABEL = u'Manageable XP multiplier eligible: %d'
# The mouse takes an edge this near to it, and the corner at this distance from both edges.
GRIP = 5
CORNER = 14
# The press on the bell closes the window, and the release then asks for a toggle.
CLOSE_CLICK_SECONDS = 0.5
LOAD_SECONDS = 2.0


# The functions of main.py that the window calls: ready() asks for the content, tab(tab), option() and
# action(type_id, entity_id, action) hear the player, read(key) hears that the player read a
# notification, copy(text) takes the selected text, and open(is_open) hears about the window.
Handlers = collections.namedtuple('Handlers', 'ready tab option action read copy open')


def card_vo(vo):
    """The data of one card: a copy of the data of the native list without its time. The client
    computes the text of the time only when `timestamp` is set."""
    result = dict(vo or {})
    message = dict(result.get('message') or {})
    message['timestamp'] = -1
    message['timestampStr'] = u''
    result['message'] = message
    return result


def tabs_of(items, unread, active):
    """The tabs for the view. `items` is a list of (key, tab), and `unread` holds the keys of the
    unread notifications. The samples have a tab while they are in the list."""
    labels = TAB_LABELS
    if any(tab == samples.TAB for _, tab in items):
        labels += ((samples.TAB, samples.LABEL),)
    counts = dict((tab, [0, 0]) for tab, _ in labels)
    for key, tab in items:
        if tab in counts:
            counts[tab][0] += 1
            counts[tab][1] += 1 if key in unread else 0
    return [{'id': tab, 'label': label, 'count': counts[tab][0], 'unread': counts[tab][1], 'active': tab == active}
            for tab, label in labels]


def edge_at(point, rect):
    """The edge of the frame under the mouse: 'left', 'top', 'corner' or None. The right and the
    bottom edge stay where they are."""
    x, y, width, height = rect
    across, down = point[0] - x, point[1] - y
    if not (-GRIP <= across <= width and -GRIP <= down <= height):
        return None
    if across <= CORNER and down <= CORNER and (across <= GRIP or down <= GRIP):
        return 'corner'
    if across <= GRIP:
        return 'left'
    if down <= GRIP:
        return 'top'
    return None


def inside(point, rect):
    x, y, width, height = rect
    return x <= point[0] <= x + width and y <= point[1] <= y + height


class FlashList(object):
    """Opens the Flash view and keeps its content, its frame and the mouse. `guard(what, function,
    *args)` runs a function and stops each exception, and `handlers` is a Handlers."""

    def __init__(self, logger, guard, handlers):
        self.logger = logger
        self.guard = guard
        self.handlers = handlers
        self.view = None
        self.registered = False
        self.loading_at = 0.0
        self.closed_at = 0.0
        # The IDs of the cards in Flash: a Flash number cannot hold the ID of a web notification.
        self.ids = {}
        self.keys = {}
        self.signature = None
        # The size of the window, for the session, and its rectangle in pixels of the application.
        self.size = frame.DEFAULT_FRAME
        self.stage = (0, 0)
        self.rect = None
        self.gesture = None
        self.edge = None
        self.was_down = True
        self.poll_id = None

    # -- life ---------------------------------------------------------------------------------

    def is_open(self):
        return self.view is not None

    def just_closed(self, now=None):
        """True shortly after a press outside closed the window."""
        now = time.time() if now is None else now
        return 0 <= now - self.closed_at < CLOSE_CLICK_SECONDS

    def open(self):
        """Load the view. False when the lobby application is not there."""
        from gui.Scaleform.framework.managers.loaders import SFViewLoadParams
        from helpers import dependency
        from skeletons.gui.app_loader import IAppLoader
        if self.view is not None or 0 <= time.time() - self.loading_at < LOAD_SECONDS:
            return True
        app = dependency.instance(IAppLoader).getDefLobbyApp()
        if app is None:
            self.logger.warning('The lobby application is not there; no notification window')
            return False
        self._register()
        self.loading_at = time.time()
        app.loadView(SFViewLoadParams(ALIAS))
        return True

    def close(self):
        if self.view is not None:
            self.view.destroy()

    def _register(self):
        if self.registered:
            return
        from frameworks.wulf import WindowLayer
        from gui.Scaleform.framework import ScopeTemplates, ViewSettings
        from helpers import dependency
        from skeletons.gui.impl import IGuiLoader
        dependency.instance(IGuiLoader).entitiesFactory.addSettings(
            ViewSettings(ALIAS, _view_class(self), SWF_FILE, WindowLayer.WINDOW, None, ScopeTemplates.DEFAULT_SCOPE))
        self.registered = True

    def uninstall(self):
        self.close()
        if not self.registered:
            return
        from helpers import dependency
        from skeletons.gui.impl import IGuiLoader
        self.registered = False
        dependency.instance(IGuiLoader).entitiesFactory.removeSettings(ALIAS)

    def view_opened(self, view):
        self.view = view
        self.loading_at = 0.0
        self.signature = None
        self.gesture = self.edge = None
        # The press that opened the window is not a press outside it.
        self.was_down = True
        self.guard('window title', view.send, 'as_setTitle', TITLE)
        self.guard('window place', self._place)
        self.guard('window state', self.handlers.open, True)
        self.guard('window cards', self.handlers.ready)
        self._schedule_poll()

    def view_closed(self, view):
        if self.view is not view:
            return
        self.view = None
        self.gesture = None
        self.guard('window state', self.handlers.open, False)

    # -- content ------------------------------------------------------------------------------

    def flash_id(self, key):
        if key not in self.ids:
            self.ids[key] = len(self.ids) + 1
            self.keys[self.ids[key]] = key
        return self.ids[key]

    def show(self, tabs, option, cards, unread):
        """Send the tabs, the filter, and the times and the dots of the cards. Send the cards only
        when they changed, because a new list scrolls to its end. `cards` holds (key, notification,
        time) for each notification of the tab, oldest first, and `unread` the keys with a dot."""
        if self.view is None:
            return
        messages = [card_vo(item.getListVO(self.flash_id(key))) for key, item, _ in cards]
        infos = [{'id': self.flash_id(key), 'time': time_text, 'marked': key in unread}
                 for key, _, time_text in cards]
        self.view.send('as_setTabs', tabs)
        self.view.send('as_setOption', option)
        active = [tab['id'] for tab in tabs if tab['active']]
        signature = (active, [info['id'] for info in infos], [repr(message.get('message')) for message in messages])
        if signature == self.signature:
            self.view.send('as_setInfos', infos)
            return
        self.signature = signature
        data = {'messages': messages, 'emptyListText': u'', 'btnBarSelectedIdx': 0}
        self.view.send('as_setList', data, infos, EMPTY_TEXT)
        self.logger.info('Cards: %d in the tab %s', len(messages), ''.join(active))
        import BigWorld
        BigWorld.callback(1.0, lambda: self.guard('card log', self._log_cards))

    def _log_cards(self):
        if self.view is not None:
            self.logger.info('Cards: %s', self.view.as_measureS())

    def card_read(self, flash_id):
        """The mouse stayed over an unread card."""
        key = self.keys.get(int(flash_id))
        if key is not None:
            self.handlers.read(key)

    def card_action(self, flash_id, action):
        key = self.keys.get(int(flash_id))
        if key is None:
            self.logger.warning('Cards: no notification for the card %s', flash_id)
            return
        type_id, entity_id = key.split(u':', 1)
        self.handlers.action(type_id, entity_id, action)

    # -- frame and mouse ----------------------------------------------------------------------

    def _place(self):
        self.stage = tuple(float(part) for part in self.view.as_getStageS().split(','))
        self._set_rect(frame.first_rect(self.size, self.stage))

    def _set_rect(self, rect):
        self.rect = rect
        self.view.send('as_setFrame', *[float(part) for part in rect])

    def _schedule_poll(self):
        import BigWorld
        if self.poll_id is None and self.view is not None:
            self.poll_id = BigWorld.callback(0.0, lambda: self.guard('window mouse', self._poll))

    def _poll(self):
        self.poll_id = None
        if self.view is None:
            return
        try:
            import BigWorld
            import GUI
            import Keys
            cursor = GUI.mcursor()
            point = frame.to_parent(cursor.position, GUI.screenResolution(), self.stage)
            self.on_mouse(point, BigWorld.isKeyDown(Keys.KEY_LEFTMOUSE), cursor.visible)
        finally:
            self._schedule_poll()

    def on_mouse(self, point, down, visible):
        """The mouse of one frame: the cursor in pixels of the application, the left button, and
        whether the client shows the cursor."""
        pressed = down and not self.was_down
        self.was_down = down
        if self.rect is None:
            return
        if self.gesture is not None:
            if not down or not visible:
                self.gesture = None
                self.size = (self.rect[2], self.rect[3])
                self.logger.info('Window resized to %dx%d', self.size[0], self.size[1])
                return
            edge, start, grab = self.gesture
            self._set_rect(frame.resize_rect(edge, start, point, grab))
            return
        edge = edge_at(point, self.rect) if visible else None
        if edge != self.edge:
            self.edge = edge
            self.view.send('as_setEdge', edge or u'')
        if not pressed or not visible:
            return
        if edge is not None:
            start = self.rect
            self.gesture = (edge, start, (point[0] - start[0], point[1] - start[1]))
        elif not inside(point, self.rect):
            self.logger.info('Window closes: a press outside')
            self.closed_at = time.time()
            self.close()


def _view_class(controller):
    from gui.Scaleform.framework.entities.View import View

    class NotificationListFlashView(View):
        """The Python half of ZanjuNotificationList.as. GFx gives each method below to the Flash
        variable with the same name."""

        def onTab(self, tab):
            controller.guard('window tab', controller.handlers.tab, tab)

        def onOption(self):
            controller.guard('window filter', controller.handlers.option)

        def onCloseClick(self):
            self.destroy()

        def onClickAction(self, typeID, entityID, action):
            controller.guard('window action', controller.card_action, entityID, action)

        def onRead(self, cardID):
            controller.guard('window read', controller.card_read, cardID)

        def onCopy(self, text):
            controller.guard('window copy', controller.handlers.copy, text)

        def registerGFNotification(self, component, alias, gfViewName, isPopUp, linkageData):
            controller.guard('client view', self._register_view, component, alias, gfViewName, isPopUp, linkageData)

        def onReport(self, text):
            controller.logger.warning('The Flash view reports %s', text)

        def send(self, name, *args):
            """Call a function of the Flash view, while the view is there."""
            if self._isDAAPIInited():
                getattr(self.flashObject, name)(*args)

        def as_getStageS(self):
            return self.flashObject.as_getStage()

        def as_measureS(self):
            return self.flashObject.as_measure() if self._isDAAPIInited() else u''

        def _register_view(self, component, alias, gfViewName, isPopUp, linkageData):
            # As NotificationListView.registerGFNotification does for the native list.
            from notification.utils import dynamicNotificationRegister
            dynamicNotificationRegister(self, component, alias, gfViewName, isPopUp, linkageData,
                                        self._onRegisterFlashComponent)

        def _populate(self):
            super(NotificationListFlashView, self)._populate()
            controller.view_opened(self)

        def _dispose(self):
            controller.view_closed(self)
            super(NotificationListFlashView, self)._dispose()

    return NotificationListFlashView
