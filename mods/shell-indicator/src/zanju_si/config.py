# -*- coding: utf-8 -*-
"""The settings of the mod: where the panel stands, in the arcade view and in the sniper view.

The settings live in `config.json` in AppData, so a modpack reinstall does not reset them (see
storage). Mod Menu shows them in game. The file is the source of truth and the menu is a mirror
of it: see mod_menu and docs/reference/in-game-settings.md.

For each view, the player sets the distance in pixels from the centre of the crosshair to the
centre of the panel, from 50 to 500, and whether the panel stands above or below the crosshair.
A distance of 0 would put the two centres on each other. The pixels are those of interface scale
1, so the distance grows with the scale, as the panel does. A button beside each distance puts
both settings of its view back to their defaults.

Mod Menu opens only in the garage, so each battle reads the settings once, when it starts.
"""
from __future__ import absolute_import, print_function, unicode_literals

import io
import json
import os

from . import mod_menu
from .constants import MOD_AUTHOR, MOD_CONFIG_DIR_NAME, MOD_NAME, MOD_URL, MOD_VERSION
from .localization import get_text as _loc
from .localization import get_wg_text
from .localization import make_tooltip as _loc_tooltip
from .storage import atomic_write_text, resolve_mod_data_dir

_FILE_NAME = 'config.json'
_CONFIG_VERSION = 1

ARCADE = 'arcade'
SNIPER = 'sniper'
VIEWS = (ARCADE, SNIPER)

ABOVE = 'above'
BELOW = 'below'
# In the order of the options of the menu, which stores a radio group as an index.
_SIDES = (ABOVE, BELOW)

DISTANCE_MIN = 50
DISTANCE_MAX = 500
# The name of the button beside each distance.
RESET_BUTTON = 'reset'
# The title of each column: the client's own name of the view, from the tabs of its crosshair
# settings, and our own text for a client that lost the key. The key of the sniper view has the
# typo of the client.
_VIEW_TITLES = {
    ARCADE: ('#settings:cursor/ArcadeTitle', 'SETTING_ARCADE'),
    SNIPER: ('#settings:cursor/SnipperTitle', 'SETTING_SNIPER'),
}

DEFAULTS = {
    'enabled': True,
    'arcadeDistance': 75,
    'arcadeSide': ABOVE,
    'sniperDistance': 135,
    'sniperSide': ABOVE,
}

_state = dict(DEFAULTS)


def distance_key(view):
    return view + 'Distance'


def side_key(view):
    return view + 'Side'


def current():
    return dict(_state)


def enabled():
    return bool(_state['enabled'])


def offset(view):
    """Where the centre of the panel stands in this view: pixels from the centre of the crosshair,
    negative above it, positive below it."""
    distance = _state[distance_key(view)]
    return -distance if _state[side_key(view)] == ABOVE else distance


def _distance(value):
    """A distance in the valid range, or None when the value is not a number."""
    try:
        number = int(round(float(value)))
    except (TypeError, ValueError):
        return None
    return max(DISTANCE_MIN, min(DISTANCE_MAX, number))


def sanitize(values):
    """Keep only the known keys, each in its valid form. Anything else is dropped."""
    clean = {}
    if 'enabled' in values:
        clean['enabled'] = bool(values['enabled'])
    for view in VIEWS:
        distance = _distance(values.get(distance_key(view)))
        if distance is not None:
            clean[distance_key(view)] = distance
        if values.get(side_key(view)) in _SIDES:
            clean[side_key(view)] = values[side_key(view)]
    return clean


def apply(changes):
    """Take the valid changes into the state. Returns the names of the keys that changed."""
    changed = []
    for key, value in sorted(sanitize(changes).items()):
        if _state.get(key) != value:
            _state[key] = value
            changed.append(key)
    return changed


def load(logger):
    """Read config.json, with the defaults for anything missing or broken.

    A missing file is written with the defaults, so a player without Mod Menu finds a file to
    edit, as every mod of this repository does on its first start.
    """
    path = _path()
    if not path:
        return current()
    if not os.path.isfile(path):
        save(logger)
        return current()
    try:
        with io.open(path, 'r', encoding='utf-8') as handle:
            stored = json.loads(handle.read())
    except Exception:
        logger.exception('Failed to read %s; using the defaults', path)
        return current()
    if isinstance(stored, dict):
        apply(stored)
    return current()


def save(logger):
    path = _path()
    if not path:
        return False
    payload = dict(_state)
    payload['configVersion'] = _CONFIG_VERSION
    # json.dumps returns bytes on Python 2 while the writer opens the file in text mode, which
    # only accepts unicode. The default ensure_ascii makes the decode safe.
    text = json.dumps(payload, indent=4, sort_keys=True)
    if not isinstance(text, type(u'')):
        text = text.decode('ascii')
    return atomic_write_text(path, text, logger)


def _path():
    data_dir = resolve_mod_data_dir(MOD_CONFIG_DIR_NAME)
    if not data_dir:
        return None
    return os.path.join(data_dir, _FILE_NAME)


def menu_values(state=None):
    """The menu's form of the settings. The menu stores a radio group as an index."""
    state = _state if state is None else state
    values = {'enabled': bool(state['enabled'])}
    for view in VIEWS:
        values[distance_key(view)] = state[distance_key(view)]
        values[side_key(view)] = _SIDES.index(state[side_key(view)])
    return values


def from_menu(settings):
    """The config form of what the menu sent. Keys the menu did not send stay out."""
    changes = {}
    if 'enabled' in settings:
        changes['enabled'] = settings['enabled']
    for view in VIEWS:
        if distance_key(view) in settings:
            changes[distance_key(view)] = settings[distance_key(view)]
        if side_key(view) in settings:
            try:
                changes[side_key(view)] = _SIDES[int(settings[side_key(view)])]
            except (TypeError, ValueError, IndexError):
                pass
    return changes


def view_of_control(var_name):
    """The view whose distance control has this `varName`, or None."""
    for view in VIEWS:
        if var_name == distance_key(view):
            return view
    return None


def defaults_of(view):
    """The config values of one view at their defaults."""
    return {distance_key(view): DEFAULTS[distance_key(view)], side_key(view): DEFAULTS[side_key(view)]}


def _group(view, tooltip_key):
    values = menu_values(DEFAULTS)
    client_key, own_key = _VIEW_TITLES[view]
    return [
        {
            'type': 'Label',
            'text': get_wg_text(client_key) or _loc(own_key),
        },
        {
            'type': 'NumericStepper',
            'text': _loc('SETTING_DISTANCE'),
            'tooltip': _loc_tooltip('SETTING_DISTANCE', tooltip_key),
            'minimum': DISTANCE_MIN,
            'maximum': DISTANCE_MAX,
            'snapInterval': 1,
            'value': values[distance_key(view)],
            'varName': distance_key(view),
            'button': {
                'name': RESET_BUTTON,
                'text': _loc('SETTING_RESET'),
                'tooltip': _loc_tooltip('SETTING_RESET', 'TOOLTIP_RESET_BODY'),
            },
        },
        {
            'type': 'RadioButtonGroup',
            'text': _loc('SETTING_SIDE'),
            'options': [
                {'label': _loc('SETTING_SIDE_ABOVE')},
                {'label': _loc('SETTING_SIDE_BELOW')},
            ],
            'value': values[side_key(view)],
            'varName': side_key(view),
        },
    ]


def menu_template():
    # Built from the defaults, never from the current values: the per-mod Reset of the menu
    # restores what the template says. The arcade view in the left column, the sniper view in
    # the right one.
    return {
        'modDisplayName': MOD_NAME,
        'modAuthor': MOD_AUTHOR,
        'modVersion': MOD_VERSION,
        'modUrl': MOD_URL,
        'enabled': DEFAULTS['enabled'],
        'column1': _group(ARCADE, 'TOOLTIP_DISTANCE_ARCADE_BODY'),
        'column2': _group(SNIPER, 'TOOLTIP_DISTANCE_SNIPER_BODY'),
    }


def register_menu(mod_id, logger):
    """Show the settings in Mod Menu, and save each change."""
    def _on_menu_change(settings):
        changed = apply(from_menu(settings))
        if not changed:
            return
        save(logger)
        logger.info('Settings changed in Mod Menu: %s', ', '.join(changed))

    def _on_button(var_name, name):
        view = view_of_control(var_name)
        if view is None or name not in (RESET_BUTTON, None):
            return
        reset_view(mod_id, view, logger)

    return mod_menu.register(mod_id, menu_template(), menu_values(DEFAULTS), menu_values(),
                             _on_menu_change, logger, on_button=_on_button)


def reset_view(mod_id, view, logger):
    """Put the settings of one view back to their defaults.

    In the open window, the controls take the defaults as if the player picked them. The menu's own
    "Default" item does the same, so the player keeps them or cancels them with the rest of the
    window. A menu that cannot do this gets the defaults saved and pushed at once.
    """
    defaults = defaults_of(view)
    merged = dict(_state)
    merged.update(defaults)
    shown = menu_values(merged)
    if all(mod_menu.set_control_value(mod_id, key, shown[key]) for key in sorted(defaults)):
        logger.info('Reset of the %s view to its defaults in the menu window', view)
        return
    changed = apply(defaults)
    mod_menu.push(mod_id, menu_values(), logger)
    if changed:
        save(logger)
        logger.info('Reset of the %s view to its defaults: %s', view, ', '.join(changed))
