# -*- coding: utf-8 -*-
"""In-game settings through Aslain's Mod Menu, for a mod whose config file is the source of truth.

The mod keeps its settings in its own `config.json` in AppData. The menu is a mirror of it:

- `setModTemplate` gets a template built from the factory defaults, so the per-mod Reset of the
  menu restores the real defaults.
- `setModDefaults` declares the same defaults where the menu has it (Mod Menu 1.7.0 and later).
  From 1.7.0 the menu no longer derives the defaults again when only a default changes.
- `updateModSettings` then pushes the values in the config. The menu calls the change callback
  for that push too, so a guard drops that echo.
- A mod with buttons beside its controls also passes a button handler. The menu calls it with the
  linkage, the `varName` of the control, the value that the window holds, and the `name` of the
  button.

Never set `settingsVersion`. See docs/reference/in-game-settings.md for both points.

The menu is optional. Without it the mod works from its config file alone.

Every client import stays inside a function, so this module is importable outside the game.
"""
from __future__ import absolute_import, print_function, unicode_literals

try:
    _TEXT_TYPE = unicode  # noqa: F821
except NameError:
    _TEXT_TYPE = str

try:
    _STRING_TYPES = (basestring,)  # noqa: F821
except NameError:
    _STRING_TYPES = (str,)

# The linkages whose values this mod is pushing right now. A change callback for one of them is
# the echo of the push, not a change by the player.
_syncing = set()


def register(mod_id, template, defaults, values, on_change, logger, on_button=None):
    """Show the mod in the menu. Returns True when the menu took the template.

    `on_change(settings)` gets the menu's values as a plain dict whenever the player changes one.
    `on_button(var_name, name)`, when given, gets each click on a button of the mod's controls:
    the `varName` of the control and the `name` of the button, or None from a menu that sends no
    name.
    """
    api = _api()
    if api is None:
        logger.info('Mod Menu (gui.aslainMenu) not found; the settings are in config.json only')
        return False
    linkage = native_key(mod_id)

    def _on_settings_changed(changed_linkage, new_settings):
        if native_key(changed_linkage) != linkage or linkage in _syncing:
            return
        if not isinstance(new_settings, dict):
            return
        try:
            on_change(dict(new_settings))
        except Exception:
            logger.exception('Failed to apply a change from Mod Menu')

    def _on_button_clicked(clicked_linkage, var_name, value=None, name=None):
        if native_key(clicked_linkage) != linkage:
            return
        try:
            on_button(var_name, name)
        except Exception:
            logger.exception('Failed to handle a button of Mod Menu')

    try:
        if on_button is None:
            api.setModTemplate(linkage, native(template), _on_settings_changed)
        else:
            api.setModTemplate(linkage, native(template), _on_settings_changed, _on_button_clicked)
    except Exception:
        logger.exception('Failed to register with Mod Menu')
        return False
    declare = getattr(api, 'setModDefaults', None)
    if callable(declare):
        try:
            declare(linkage, native(defaults))
        except Exception:
            # The Reset target is a convenience. It must never stop the menu from working.
            logger.exception('Failed to declare the defaults to Mod Menu')
    push(mod_id, values, logger)
    logger.info('Registered with Mod Menu')
    return True


def push(mod_id, values, logger):
    """Show these values in the menu, without hearing them back as a change."""
    api = _api()
    if api is None:
        return
    linkage = native_key(mod_id)
    _syncing.add(linkage)
    try:
        api.updateModSettings(linkage, native(values))
    except Exception:
        logger.exception('Failed to push the settings to Mod Menu')
    finally:
        _syncing.discard(linkage)


def set_control_value(mod_id, var_name, value):
    """Set one control in the open window, as if the player picked the value. The player then keeps
    the change or cancels it, as with any other change in the window.

    Returns False when the menu cannot do it: the window is closed, the value does not fit the
    control, or the menu is older than 2.1.06.
    """
    api = _api()
    setter = getattr(api, 'setControlValue', None) if api is not None else None
    if not callable(setter):
        return False
    try:
        return bool(setter(native_key(mod_id), native_key(var_name), native(value)))
    except Exception:
        return False


def _api():
    try:
        from gui.aslainMenu import g_modsSettingsApi
        return g_modsSettingsApi
    except Exception:
        return None


def native(value):
    """The value with each text as UTF-8 bytes on Python 2, which is what the menu stores."""
    if isinstance(value, _TEXT_TYPE) and _TEXT_TYPE is not str:
        return value.encode('utf-8')
    if isinstance(value, list):
        return [native(item) for item in value]
    if isinstance(value, tuple):
        return tuple(native(item) for item in value)
    if isinstance(value, dict):
        return dict((native(key), native(item)) for key, item in value.items())
    return value


def native_key(value):
    converted = native(value)
    if isinstance(converted, _STRING_TYPES):
        return converted
    return '{0}'.format(converted)
