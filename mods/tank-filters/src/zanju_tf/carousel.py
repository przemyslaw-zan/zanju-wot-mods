# -*- coding: utf-8 -*-
"""Applies the filters of the mod to the vehicles of the carousel in the random garage.

The client filters the carousel in two places. The Gameface script of the garage applies the
filters of the popup, the client's own "Special" filters included, to the vehicles that it gets.
Before that, the Python side gives the script only the vehicles that pass the criteria of
`RandomHangar.__randomInvVehicleFilter`, a `VehiclesFilterComponent`. The script skips a filter
key that it does not know, and it treats it as false for every vehicle. Thus the mod adds its
condition to the Python criteria. The carousel and the vehicle statistics both read them.

The state of the filters stays for the game session. It is not saved.

Three rules join the mod to the popup of the client:

- The reset button of the popup turns off the filters of the mod too. The Gameface script sends
  the reset, because the script of the client does not tell Python about it.
- "Rental vehicles only" needs the client's own "Rental vehicles" filter, because without it the
  script of the client hides each rental. When the player turns ours on, the Gameface script
  turns that filter on. When the player turns that filter off, `_on_native_save` turns ours off.
- A garage that opens with "Rental vehicles" off turns ours off too.

The playlist editor builds its list of vehicles from the same data as the carousel, but the client
keeps the filters of the editor apart from the filters of the carousel. Thus the filters of the
mod pause while the editor is open, and they come back when it closes.

Each client import is inside a function, so this module loads outside the game. Checked against
the code of WoT 2.4.2.1.
"""
from __future__ import absolute_import, print_function, unicode_literals

import json

from . import filters

# The attribute names of the private members of the client classes, after name mangling.
_INVENTORY_FILTER_ATTR = '_RandomHangar__randomInvVehicleFilter'
_CAROUSEL_FILTER_ATTR = '_RandomHangar__carouselFilter'
_PROVIDER_FILTER_ATTR = '_VehicleFiltersDataProvider__filter'
_PROVIDER_SAVE_ATTR = '_VehicleFiltersDataProvider__onSaveFilter'
_PROVIDER_RESET_ATTR = '_VehicleFiltersDataProvider__onResetFilter'
# The key of the client's own rental filter, in the carousel filter and in the "specials" section.
_NATIVE_RENTED = 'rented'

_state = {
    # The keys of the filters that are on, in the order of filters.ORDER.
    'active': [],
    # Functions to call after each change of `active`.
    'listeners': [],
    # The garage that is open now: its inventory filter, the criteria of that filter before the
    # mod changed them, and its carousel filter.
    'inventory': None,
    'base': None,
    'carousel': None,
    # The vehicles that passed the criteria the last time that the mod applied them.
    'members': None,
    # True while the playlist editor is open. The filters keep their state, but the inventory
    # filter gets the criteria of the client.
    'paused': False,
    # While the filters narrow the vehicles: (the vehicles that pass, all the vehicles of the
    # garage). The filter button of the client counts only the vehicles that it gets, so the
    # Gameface script shows these numbers on it. None when the filters do not narrow anything.
    'counts': None,
    'patches': [],
    'installed': False,
    'logger': None,
    'error_logged': False,
}
_env = filters.ClientEnv()


def active_keys():
    return list(_state['active'])


def is_paused():
    return _state['paused']


def counts():
    """{'shown': n, 'total': n} while the filters narrow the vehicles, else None."""
    if _state['counts'] is None:
        return None
    shown, total = _state['counts']
    return {'shown': shown, 'total': total}


def is_active(key):
    return key in _state['active']


def add_listener(listener):
    if listener not in _state['listeners']:
        _state['listeners'].append(listener)


def remove_listener(listener):
    if listener in _state['listeners']:
        _state['listeners'].remove(listener)


def toggle(key):
    set_active(key, not is_active(key))


def set_active(key, on):
    """Turn one filter on or off. A key that the mod does not have is ignored."""
    if key not in filters.ORDER or is_active(key) == bool(on):
        return
    keys = set(_state['active'])
    if on:
        keys.add(key)
    else:
        keys.discard(key)
    _state['active'] = [name for name in filters.ORDER if name in keys]
    _changed()


def clear():
    if not _state['active']:
        return
    _state['active'] = []
    _changed()


def set_paused(paused):
    """Pause the filters, or apply them again. The state of the buttons does not change."""
    if _state['paused'] == bool(paused):
        return
    _state['paused'] = bool(paused)
    _changed()


def install(logger):
    """Patch the random garage and the popup of the client. Returns True on success."""
    if _state['installed']:
        return True
    _state['logger'] = logger
    try:
        from gui.impl.lobby.hangar.random.random_hangar import RandomHangar
        from gui.impl.lobby.hangar.presenters.vehicle_filters_presenter import VehicleFiltersDataProvider
    except Exception:
        logger.exception('The client has no random garage that the mod knows; the filters are disabled')
        return False
    _patch(RandomHangar, '_onLoading', _after_on_loading)
    _patch(RandomHangar, '_finalize', _before_finalize)
    # The provider binds these handlers when it subscribes, after this patch. Each garage build
    # thus gets the patched methods.
    _patch(VehicleFiltersDataProvider, _PROVIDER_SAVE_ATTR, _after_native_save)
    _patch(VehicleFiltersDataProvider, _PROVIDER_RESET_ATTR, _after_native_reset)
    _patch_playlist_editor(logger)
    try:
        from helpers import dependency
        from skeletons.gui.shared import IItemsCache
        dependency.instance(IItemsCache).onSyncCompleted += _on_sync_completed
    except Exception:
        logger.exception('Failed to subscribe to the items cache; the carousel can lag behind research')
    _state['installed'] = True
    logger.info('Carousel filters installed')
    return True


def uninstall(logger):
    try:
        from helpers import dependency
        from skeletons.gui.shared import IItemsCache
        dependency.instance(IItemsCache).onSyncCompleted -= _on_sync_completed
    except Exception:
        pass
    while _state['patches']:
        owner, name, original, defined_here = _state['patches'].pop()
        try:
            if defined_here:
                setattr(owner, name, original)
            else:
                delattr(owner, name)
        except Exception:
            logger.exception('Failed to restore %s.%s', owner.__name__, name)
    _untrack()
    _state['paused'] = False
    _state['installed'] = False
    del _state['listeners'][:]


def _patch_playlist_editor(logger):
    """Pause the filters while the lobby state of the playlist editor is active."""
    try:
        from gui.impl.lobby.hangar.playlists_states import EditVehiclePlaylistsState
    except Exception:
        logger.info('The client has no playlist editor that the mod knows; the filters stay on in it')
        return
    _patch(EditVehiclePlaylistsState, '_onEntered', _pause_before)
    _patch(EditVehiclePlaylistsState, '_onExited', _resume_after)


def _patch(owner, name, wrapper):
    defined_here = name in owner.__dict__
    original = getattr(owner, name)
    setattr(owner, name, wrapper(original))
    _state['patches'].append((owner, name, original, defined_here))


def _log():
    return _state['logger']


def _after_on_loading(original):
    def _on_loading(self, *args, **kwargs):
        original(self, *args, **kwargs)
        try:
            _track(self)
        except Exception:
            _log().exception('Failed to attach the filters to the garage carousel')
    return _on_loading


def _before_finalize(original):
    def _finalize(self, *args, **kwargs):
        try:
            if _state['inventory'] is not None and getattr(self, _INVENTORY_FILTER_ATTR, None) is _state['inventory']:
                _untrack()
        except Exception:
            _log().exception('Failed to detach the filters from the garage carousel')
        return original(self, *args, **kwargs)
    return _finalize


def _after_native_save(original):
    def _on_save_filter(self, *args, **kwargs):
        result = original(self, *args, **kwargs)
        try:
            _on_native_save(self, args[0] if args else None)
        except Exception:
            _log().exception('Failed to read the filters that the popup saved')
        return result
    return _on_save_filter


def _pause_before(original):
    def _on_entered(self, *args, **kwargs):
        # Before the original, so that the editor builds its list from all the vehicles.
        try:
            set_paused(True)
        except Exception:
            _log().exception('Failed to pause the filters for the playlist editor')
        return original(self, *args, **kwargs)
    return _on_entered


def _resume_after(original):
    def _on_exited(self, *args, **kwargs):
        result = original(self, *args, **kwargs)
        try:
            set_paused(False)
        except Exception:
            _log().exception('Failed to apply the filters again after the playlist editor')
        return result
    return _on_exited


def _after_native_reset(original):
    def _on_reset_filter(self, *args, **kwargs):
        result = original(self, *args, **kwargs)
        if _is_our_provider(self):
            clear()
        return result
    return _on_reset_filter


def _track(hangar):
    """Take the inventory filter of a random garage that finished its load."""
    from gui.impl.lobby.hangar.random.random_hangar import RandomHangar
    if type(hangar) is not RandomHangar:
        # A mode garage that extends the random one. The mod does not show its buttons there.
        return
    inventory = getattr(hangar, _INVENTORY_FILTER_ATTR, None)
    if inventory is None:
        _log().warning('The garage has no inventory filter; the filters are disabled')
        return
    _state['inventory'] = inventory
    _state['base'] = inventory.criteria
    _state['carousel'] = getattr(hangar, _CAROUSEL_FILTER_ATTR, None)
    _state['members'] = None
    if is_active(filters.RENTAL) and _native_rented() is False:
        # Calls _changed.
        set_active(filters.RENTAL, False)
    else:
        # The garage built the data model before this, with no counts yet. _changed sends them.
        _changed()


def _untrack():
    _state['inventory'] = None
    _state['base'] = None
    _state['carousel'] = None
    _state['members'] = None
    _state['counts'] = None


def _native_rented():
    """The state of the client's own rental filter: True, False, or None when not known."""
    carousel = _state['carousel']
    if carousel is None:
        return None
    try:
        value = carousel.getFilters().get(_NATIVE_RENTED)
    except Exception:
        return None
    return None if value is None else bool(value)


def _is_our_provider(provider):
    carousel = _state['carousel']
    return carousel is not None and getattr(provider, _PROVIDER_FILTER_ATTR, None) is carousel


def _on_native_save(provider, args):
    if not is_active(filters.RENTAL) or not _is_our_provider(provider) or args is None:
        return
    raw = args.get('filters')
    sections = json.loads(raw) if raw else {}
    if _NATIVE_RENTED not in (sections.get('specials') or []):
        set_active(filters.RENTAL, False)


def _changed():
    _apply()
    _notify()


def _notify():
    for listener in list(_state['listeners']):
        try:
            listener()
        except Exception:
            _log().exception('A listener of the filters failed')


def _passes(vehicle):
    try:
        return filters.matches(vehicle, _state['active'], _env)
    except Exception:
        # Show the vehicle. A filter that fails must not empty the carousel.
        if not _state['error_logged']:
            _state['error_logged'] = True
            _log().exception('A filter failed on %s; the vehicles it fails on stay in the carousel',
                             getattr(vehicle, 'name', vehicle))
        return True


def _filtering():
    """True when the filters of the mod must narrow the vehicles now."""
    return bool(_state['active']) and not _state['paused']


def _criteria():
    base = _state['base']
    if not _filtering():
        return base
    from gui.shared.utils.requesters import REQ_CRITERIA
    return base | REQ_CRITERIA.CUSTOM(_passes)


def _apply():
    """Give the criteria of the active filters to the inventory filter of the open garage.

    `_setCriteria` gets the vehicles again, and it tells the carousel which vehicles came in or
    went out.
    """
    inventory = _state['inventory']
    if inventory is None:
        return
    if not _filtering() and inventory.criteria is _state['base']:
        # No filter narrows the vehicles, and the criteria are still the ones of the client.
        _state['members'] = None
        _state['counts'] = None
        return
    try:
        inventory._setCriteria(_criteria())
        _state['members'] = set(inventory.vehicles)
        _state['counts'] = _count(inventory) if _filtering() else None
    except Exception:
        _log().exception('Failed to apply the filters to the garage carousel')


def _count(inventory):
    """(the vehicles that pass the filters, all the vehicles that the client would show)."""
    total = len(inventory._itemsCache.items.getVehicles(_state['base']))
    return len(inventory.vehicles), total


def _on_sync_completed(reason, diff):
    try:
        _resync()
    except Exception:
        _log().exception('Failed to update the filtered carousel')


def _resync():
    """Get the filtered vehicles again after a sync, and report each change the client missed.

    A filter of the mod reads data that a sync can change with no change to the vehicle: the
    research of a module, a step of the field modifications, an elite reward. The client gets
    the vehicles again only for a sync that names a vehicle, and it reports only the vehicles
    that the sync names. Thus a vehicle can stay in the carousel after it stops to pass, or stay
    out after it starts to pass.
    """
    inventory = _state['inventory']
    if inventory is None or not _filtering():
        return
    before = _state['members']
    current = set(inventory.vehicles)
    inventory._setCriteria(inventory.criteria)
    after = set(inventory.vehicles)
    _state['members'] = after
    if before is not None:
        # `_setCriteria` reported current ^ after. Report the rest.
        missed = (before ^ after) - (current ^ after)
        if missed:
            inventory.onDiff(missed)
    # A sync can also change the number of vehicles in the garage: a purchase or a sale.
    counted = _count(inventory)
    if counted != _state['counts']:
        _state['counts'] = counted
        _notify()
