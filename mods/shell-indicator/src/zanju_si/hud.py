# -*- coding: utf-8 -*-
"""The panel inside the client's own battle HUD, a Gameface document that draws over the battle.

The client's battle HUD is a fullscreen window, `RandomHUDWindow`, with the document
`mono/battle_hud/main`. Almost every battle type builds its view: the random battle, ranked
battles, Frontline, Steel Hunter, strongholds and the modes that register through their
extensions. The document has a `#crosshair` element, which its own CSS keeps at the crosshair
centre, and it hides its body when the player hides the interface.

So `net.openwg.gameface` loads panel.js into that document from a `ModInjectModel` on a child view
of the mod's own, which hangar_child adds to `RandomHUDView`. The script puts the boxes into
`#crosshair`, and the client moves them with the crosshair. Python sends no position. See
docs/reference/choosing-a-ui-approach.md.

The data model (`zanjuSiShells`) carries one JSON string: the boxes, whether the panel hides, and
where it stands (`offset`, see config.offset). The battle session (battle.py) feeds it through
`Feed`. The document's own base styles select the
font for the language of the client, and the panel inherits it.

Every client import stays inside a function, so this module is importable outside the game.
"""
from __future__ import absolute_import, print_function, unicode_literals

import json

from . import hangar_child

_MODULE_URL = 'coui://gui/gameface/mods/zanju_shellindicator/panel.js'
_STYLE_URL = 'coui://gui/gameface/mods/zanju_shellindicator/panel.css'
_INJECT_NAME = 'zanju_si_panel'
_DATA_PROPERTY = 'zanjuSiShells'
# Where the mod's own child sits among the children of the HUD view: 'ZNSI' in ASCII. Each of our
# mods has its own ID, listed in docs/reference/gameface-mod-widgets.md.
_POS_ID = 0x5A4E5349
# The view of the client's battle HUD, as (module, class).
HUD_VIEWS = (('gui.impl.battle.random.hud', 'RandomHUDView'),)

# How many data models to keep, newest last. The client builds one HUD for each battle, so only
# the last one is on screen. The others cover a build that overlaps the end of the last one.
_MAX_LIVE_MODELS = 4
_models = []
_model_class = []
_installed = []
# The last payload, which a new data model starts with.
_last_payload = [None]


def payload(rows, hidden, offset=None):
    """The JSON that panel.js reads. `offset` is the place of the centre of the panel, in pixels
    from the centre of the crosshair at interface scale 1, negative above it."""
    return json.dumps({'shells': list(rows), 'hidden': bool(hidden), 'offset': offset}, sort_keys=True)


def _get_model_class():
    if _model_class:
        return _model_class[0]
    from frameworks.wulf import ViewModel

    class _ShellsModel(ViewModel):
        """The boxes of the panel, as one JSON string."""

        _STATE_INDEX = 0

        def __init__(self, text):
            self._payload = text
            super(_ShellsModel, self).__init__(properties=1, commands=0)

        def _initialize(self):
            super(_ShellsModel, self)._initialize()
            self._addStringProperty('state', self._payload)

        def setState(self, text):
            self._payload = text
            self._setString(self._STATE_INDEX, text)

    _model_class.append(_ShellsModel)
    return _ShellsModel


def _build_data_model():
    """The data model for one HUD build. hangar_child calls this from the child's model."""
    text = _last_payload[0] or payload([], True)
    model = _get_model_class()(text)
    _models.append(model)
    del _models[:-_MAX_LIVE_MODELS]
    return model


def _write_all(text):
    """Write the payload to each live data model, in a transaction.

    A transaction commits the write at once. On 12 December 2026 the panel wrote with no
    transaction, and the player saw it follow a change of the shell late.
    """
    if text == _last_payload[0]:
        return
    _last_payload[0] = text
    for model in list(_models):
        try:
            with model.transaction() as live:
                live.setState(text)
        except Exception:
            # A model of a HUD that is gone. The next HUD build drops it from the list.
            pass


def install(logger):
    """Give the battle HUD a child view that carries the panel. Returns True on success."""
    if _installed:
        return True
    factory = hangar_child.make_factory(logger, _INJECT_NAME, [_STYLE_URL], [_MODULE_URL], _DATA_PROPERTY,
                                        _build_data_model)
    if factory is None:
        return False
    if not hangar_child.attach(logger, HUD_VIEWS, _POS_ID, factory, 'Shell panel child view'):
        logger.warning('The client has no battle HUD view to attach to; the shell panel is disabled')
        return False
    _installed.append(True)
    return True


def uninstall(logger):
    del _installed[:]
    hangar_child.uninstall(logger)
    del _models[:]
    _last_payload[0] = None


class Feed(object):
    """What one battle session shows: the boxes, and the reasons to hide them.

    The panel hides while any reason holds, or while there are no boxes. The HUD document hides
    itself when the player hides the interface, so that reason needs no work here, but the
    session reports it too.
    """

    def __init__(self, logger):
        self.logger = logger
        self.rows = []
        self.hidden_by = set()
        self.shown = None
        self.offset = None

    def guard(self, what, function, *args):
        """Run a callback from the client. Nothing may leave it, or it breaks the client's own
        dispatch."""
        try:
            return function(*args)
        except Exception:
            self.logger.exception('Failed in the %s', what)
            return None

    def set_rows(self, rows):
        rows = list(rows)
        if rows == self.rows:
            return
        self.rows = rows
        self._write()

    def set_offset(self, offset):
        if offset == self.offset:
            return
        self.offset = offset
        self._write()

    def set_hidden(self, key, hidden):
        if hidden:
            self.hidden_by.add(key)
        else:
            self.hidden_by.discard(key)
        self._write()

    def close(self):
        """End the battle: the panel shows nothing until the next session writes."""
        self.rows = []
        self.hidden_by = set()
        _write_all(payload([], True))

    def _write(self):
        shown = bool(self.rows) and not self.hidden_by
        _write_all(payload(self.rows, not shown, self.offset))
        if shown != self.shown:
            # Each change, with what hides the panel. Tab, a death and a change of the view each
            # write a line, so it is a debug line.
            self.shown = shown
            if shown:
                self.logger.debug('Shell panel shown')
            else:
                reasons = sorted(self.hidden_by) + ([] if self.rows else ['no shells'])
                self.logger.debug('Shell panel hidden: %s', ', '.join(reasons))
