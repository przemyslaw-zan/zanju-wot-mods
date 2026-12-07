# -*- coding: utf-8 -*-
"""Follows the garage's loadout panel: is it on screen, does it offer directives, is it locked.

The loadout panel is the bar along the bottom of the garage holding shells, consumables,
optional devices and directives. It answers two of the three questions that decide whether the
window shows.
The third one -- whether the tank in the garage has a directives slot at all -- is
`slot_gate`'s, and the panel cannot answer it: the sections it lists are the same for every
tank in the mode, and it is the game's own slot count that differs.

* **On screen** — the panel's presenter is loaded exactly while the panel is being shown, so
  its lifecycle is the visibility signal. Leaving the garage for another lobby screen tears it
  down; coming back builds a new one.
* **Offers directives** — the panel is built from `GroupData(groupID, sections)` records, and
  the directives slot exists precisely when `battleBoosters` is one of those sections. Each
  mode ships its own presenter and, in three cases, its own groups controller, so the answer
  really does differ per mode. Fun Random is the one that can say no: its controller builds the
  section list from the active sub-mode's configuration, and `battleBoosters` appears only when
  `config.common.regularBoosters` is set. Last Stand builds from the player's panel preset, and
  Frontline from a controller of its own. Asking the panel is therefore the only thing keeping
  this answer right; reproducing it would mean reproducing five controllers.

The alternative — matching the lobby's route against a list of known garage routes — cannot
do this. Routes are mode-prefixed (`subScope/subLayer/comp7Light/hangar/{root}` rather than
`subScope/subLayer/hangar/{root}`), so every mode needs its own entry, and a route says
nothing about whether that mode's panel actually carries directives.

The panel also says whether the window is locked:

* **Locked** — the panel greys out while the game does not let the vehicle setup change, for
  example after the player clicks Ready in a platoon. The client sets `isDisabled` on the
  panel's view model from `not canChangeVehicle() or not isInHangar() or isLocked() or
  isBroken()`. It writes the flag in `__updateModel` and in four event handlers, so the mod
  reads it in the one place where they all write it: the `setIsDisabled` setter of the model.

Every client import stays inside `install()` so this module is importable outside the game.
"""
from __future__ import print_function, unicode_literals

import weakref

# `TankSetupConstants.BATTLE_BOOSTERS`. Compared as a plain string because the panel's own
# section lists hold strings; the constant is imported in install() only to check it still
# matches, so a rename in a future client is reported rather than silently ignored.
BATTLE_BOOSTERS_SECTION = 'battleBoosters'

_PRESENTER_MODULE = 'gui.impl.lobby.hangar.presenters.loadout_presenter'
_PRESENTER_CLASS = 'LoadoutPresenter'
# Patched on `LoadoutPresenter` itself. Onslaught, Onslaught light, Frontline, Last Stand and Fun
# Random each subclass it from their own extension package, and none of them overrides these
# three, so one patch covers all five. Battle Royale does not subclass it at all -- its panel is a
# plain ViewComponent -- so these hooks never fire there and the window stays hidden in that
# garage, which is the outcome we want.
_HOOKS = ('_onLoading', '_updateAmmunitionGroupsController', '_finalize')
# The view model of the panel. The mode subclasses of the presenter use it too.
_MODEL_MODULE = 'gui.impl.gen.view_models.views.lobby.loadout.panel.ammunition.ammunition_panel_model'
_MODEL_CLASS = 'AmmunitionPanelModel'
_DISABLED_SETTER = 'setIsDisabled'

_patched = []
# Live panels -> whether that panel offers directives. Weak so a panel that somehow skipped
# its teardown hook still drops out when the client collects it, rather than pinning the
# window open forever.
_panels = weakref.WeakKeyDictionary()
# Panel view models -> the last `isDisabled` value that the client set. The client sets it
# while the presenter loads, before `_track` adds the presenter, so the value is kept by model.
# A model that never had a value is not disabled, which is also the default of the model.
_disabled = weakref.WeakKeyDictionary()
_callback = None
_update_callback = None
_lock_callback = None
_reported = None
_reported_lock = None


def install(logger, on_change, on_update=None, on_lock=None):
    """Start following the loadout panel.

    `on_change(visible)` fires when the answer to "should the window be shown" flips.
    `on_update()` fires whenever the panel re-reads the vehicle, which is the client telling
    us the loadout it is describing has changed -- a different tank, a different setup, an
    item installed. It is worth listening to because it belongs to the panel's own lifetime:
    unlike a subscription on `g_currentVehicle`, whose event manager the client clears on
    every lobby teardown, this hook cannot go stale while the panel exists.
    `on_lock(locked)` fires when the answer to "is the vehicle setup locked" flips.
    """
    global _callback, _update_callback, _lock_callback
    _callback = on_change
    _update_callback = on_update
    _lock_callback = on_lock

    if _patched:
        return True

    presenter_class = _import_presenter(logger)
    if presenter_class is None:
        return False

    _check_section_name(logger)

    for name in _HOOKS:
        _patch(presenter_class, name, logger)
    logger.info('Following the loadout panel for directives availability')

    model_class = _import_model(logger)
    if model_class is not None:
        _patch_disabled(model_class, logger)
        logger.info('Following the loadout panel for a locked vehicle setup')
    return True


def uninstall(logger):
    global _callback, _update_callback, _lock_callback, _reported, _reported_lock
    while _patched:
        owner, name, original = _patched.pop()
        try:
            setattr(owner, name, original)
        except Exception:
            logger.exception('Failed to restore %s.%s', getattr(owner, '__name__', owner), name)
    _panels.clear()
    _disabled.clear()
    _callback = None
    _update_callback = None
    _lock_callback = None
    _reported = None
    _reported_lock = None


def is_visible():
    """True while a loadout panel offering directives is on screen.

    Degrades to True when the panel could not be followed at all: a window that shows in the
    wrong place is a nuisance, one that never shows is a broken mod.
    """
    if not _patched:
        return True
    return any(_panels.values())


def is_locked():
    """True while a loadout panel on screen is disabled: the game does not let the vehicle setup
    change.

    Degrades to False when the panel could not be followed. The window then works as it did
    before it knew about the lock, and the client's own processors refuse what they must.
    """
    for presenter in list(_panels.keys()):
        try:
            if _disabled.get(presenter.getViewModel()):
                return True
        except Exception:
            # No view model, or one that cannot be held weakly: no value is known for it.
            continue
    return False


def offers_directives(presenter, logger):
    """Whether this panel carries the directives slot.

    Reads the panel's own group definitions rather than reproducing the decision. Each mode
    answers differently and some answer differently over time, so the only reliable source is
    the object that just built the panel.
    """
    try:
        controller = presenter._getGroupController
        if controller is None:
            # No vehicle in the garage yet: the panel exists but has nothing to describe.
            return False
        for group in controller._getGroups():
            if BATTLE_BOOSTERS_SECTION in tuple(group.sections):
                return True
        return False
    except Exception:
        logger.exception('Failed to read the loadout panel sections')
        return False


def _track(presenter, logger):
    _panels[presenter] = offers_directives(presenter, logger)
    _notify(logger)
    _notify_lock(logger)
    if _update_callback is not None:
        try:
            _update_callback()
        except Exception:
            logger.exception('Failed to refresh from the loadout panel')


def _forget(presenter, logger):
    try:
        del _panels[presenter]
    except KeyError:
        pass
    _notify(logger)
    _notify_lock(logger)


def _record_disabled(model, value, logger):
    _disabled[model] = bool(value)
    _notify_lock(logger)


def _notify_lock(logger):
    global _reported_lock
    locked = is_locked()
    if locked == _reported_lock:
        return
    _reported_lock = locked
    logger.info('Vehicle setup locked: %s', locked)
    if _lock_callback is not None:
        try:
            _lock_callback(locked)
        except Exception:
            logger.exception('Failed to apply the vehicle setup lock')


def _notify(logger):
    global _reported
    visible = is_visible()
    if visible == _reported:
        return
    _reported = visible
    logger.info('Loadout panel offers directives: %s (%d panel(s) on screen)',
                visible, len(_panels))
    if _callback is not None:
        try:
            _callback(visible)
        except Exception:
            logger.exception('Failed to apply the loadout panel visibility')


def _patch(presenter_class, name, logger):
    original = getattr(presenter_class, name)
    teardown = name == '_finalize'

    def hooked(self, *args, **kwargs):
        if teardown:
            # Read the panel before the client tears it down; afterwards it has no controller.
            _forget(self, logger)
            return original(self, *args, **kwargs)
        result = original(self, *args, **kwargs)
        try:
            _track(self, logger)
        except Exception:
            logger.exception('Failed to follow the loadout panel')
        return result

    setattr(presenter_class, name, hooked)
    _patched.append((presenter_class, name, original))


def _patch_disabled(model_class, logger):
    """Record each value that the client sets as `isDisabled` on a panel's view model."""
    original = getattr(model_class, _DISABLED_SETTER)

    def hooked(self, value):
        original(self, value)
        try:
            _record_disabled(self, value, logger)
        except Exception:
            logger.exception('Failed to follow the vehicle setup lock')

    setattr(model_class, _DISABLED_SETTER, hooked)
    _patched.append((model_class, _DISABLED_SETTER, original))


def _import_model(logger):
    try:
        module = __import__(_MODEL_MODULE, globals(), locals(), [str(_MODEL_CLASS)])
        return getattr(module, _MODEL_CLASS)
    except Exception:
        logger.exception(
            'Cannot read the lock of the loadout panel. The window does not show the lock.')
        return None


def _import_presenter(logger):
    try:
        module = __import__(_PRESENTER_MODULE, globals(), locals(), [str(_PRESENTER_CLASS)])
        return getattr(module, _PRESENTER_CLASS)
    except Exception:
        logger.exception(
            'Could not follow the garage loadout panel; the window will always be visible')
        return None


def _check_section_name(logger):
    """Report a renamed section constant instead of silently never matching it."""
    try:
        from gui.impl.gen.view_models.views.lobby.tank_setup.tank_setup_constants import (
            TankSetupConstants)
        actual = TankSetupConstants.BATTLE_BOOSTERS
    except Exception:
        return
    if actual != BATTLE_BOOSTERS_SECTION:
        logger.warning(
            'The directives section is now named %r, not %r; the window will stay hidden',
            actual, BATTLE_BOOSTERS_SECTION)
