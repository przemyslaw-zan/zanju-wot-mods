# -*- coding: utf-8 -*-
"""Who sent a notification: a function of the client, or a mod.

Facts from the client code (2.4.2.1, read on 16 December 2026):

* Every client message goes through `ServiceChannelManager.pushClientSysMessage` or
  `pushClientMessage`. Both format the message and fire `onClientMessageReceived` before they
  return. Thus a wrapper on them sees the sender on the call stack, and it gives that sender to
  exactly the messages that the call makes.
* 413 places in the client send client messages. 157 of them use a generic type (Information,
  Warning, Error and the like), and they are in 138 different functions. Thus the function that
  sends a message tells nearly all of them apart. `pushI18nMessage` also gives a translation key.
* Mods send messages in the same way (`SystemMessages.pushMessage`), from their own modules. The
  mods folder (the `*.wotmod` path of paths.xml, read recursively) holds a package for each mod.
  The scripts in a package give the mod of each module. A loose script in res_mods has no package,
  but its module name (`gui.mods.mod_...`) still marks it as a mod.

The sender is the first frame outside the plumbing: the message functions of the client, the async
helpers, and this mod. Thus a mod counts only when its own code sends the message. A mod that only
starts client code, for example a button that it changed, does not count.

A free text tells nothing about itself, but the function that sends it names the translations that it
uses: `R.strings.grinch_progression.notification.board.rewardClaim.header()` (18 December 2026). These
names are English in every language of the game, so the rules of the tabs read them.

Every client import stays inside a function, so the tests can import this module outside the game.
"""
from __future__ import absolute_import

import io
import os
import re
import sys
import zipfile
from opcode import HAVE_ARGUMENT, opmap

# This package: its frames are plumbing too.
_OWN_PACKAGE = __name__.rsplit('.', 1)[0]
# SystemMessagesInterface is not here: its push methods pass messages on (_PASSING), but it also
# sends messages of its own, for example the greeting of the server.
_PLUMBING = (_OWN_PACKAGE, 'gui.SystemMessages',
             'messenger.proto.bw.ServiceChannelManager', 'notification.NotificationsCollection',
             'notification.NotificationsModel', 'adisp', 'wg_async', 'Event', 'BWUtil', 'functools',
             'gui.shared.utils.decorators', 'gui.shared.event_bus')
# A function with one of these names only passes a message on, also when a mod wraps it.
_PASSING = ('pushMessage', 'pushI18nMessage', 'pushClientMessage', 'pushClientSysMessage', 'pushMessagesFromResult')
# The client code that puts each service channel message into the notification model. It is the
# sender of no message: a server message comes from the server, and a client message has the
# sender of its push.
_RELAYS = ('notification.listeners.ServiceChannelListener.',)
_MAX_DEPTH = 40
_WOTMOD_PATH = re.compile(r'<Path[^>]*\*\.wotmod[^>]*>\s*([^<]+?)\s*</Path>')
_META_FIELD = re.compile(r'<(id|name)>\s*([^<]*?)\s*</\1>')
_SCRIPT_EXTENSIONS = ('.pyc', '.pyo', '.py')
_LOAD_ATTR = opmap['LOAD_ATTR']


def is_plumbing(module, function):
    """True for a frame that only passes a message on."""
    for prefix in _PLUMBING:
        if module == prefix or module.startswith(prefix + '.'):
            return True
    return any(name in function for name in _PASSING)


def is_relay(found):
    """True for a sender (see sender) that only puts a message into the model."""
    by = (found or {}).get('by') or ''
    return any(by.startswith(prefix) for prefix in _RELAYS)


def event_packages():
    """The packages of the events and of the special modes in this client, such as holiday_ops and
    comp7. The client keeps each of them in a package of its own, and the modules of that package
    start with its name."""
    from ExtensionsManager import g_extensionsManager
    return frozenset(extension.dirName for extension in g_extensionsManager.activeExtensions)


def translation_names(code):
    """The names of the translations in the code of a function: `R.strings.a.b()` gives a.b, and the
    constant '#menu:a/b' gives menu:a/b. The bytecode of Python 2.7 has one byte for each
    instruction, and two more bytes for its argument."""
    found, chain, index = [], None, 0
    raw = bytearray(code.co_code)
    while index < len(raw):
        name = None
        if raw[index] >= HAVE_ARGUMENT:
            if raw[index] == _LOAD_ATTR:
                name = code.co_names[raw[index + 1] | raw[index + 2] << 8]
            index += 3
        else:
            index += 1
        if chain is not None and name is not None:
            chain.append(name)
            continue
        if chain:
            found.append('.'.join(chain))
        chain = [] if name == 'strings' else None
    found.extend(value[1:] for value in code.co_consts
                 if isinstance(value, basestring) and value.startswith('#') and ':' in value)
    return found


def module_keys(module):
    """The script paths of a module name, as the packages hold them, in lower case."""
    path = 'scripts/client/' + module.replace('.', '/').lower()
    return path, path + '/__init__'


def file_key(path):
    """The script path of a file name, without its extension, in lower case. None when the file is
    not under a scripts folder."""
    path = (path or '').replace('\\', '/').lower()
    index = path.find('scripts/')
    if index < 0:
        return None
    path = path[index:]
    for extension in _SCRIPT_EXTENSIONS:
        if path.endswith(extension):
            return path[:-len(extension)]
    return path


def read_meta(data):
    """The id and the name of a mod from the bytes of its meta.xml."""
    text = data.decode('utf-8', 'replace') if isinstance(data, bytes) else data
    return dict((field, value) for field, value in _META_FIELD.findall(text) if value)


def find_mods_folder(roots):
    """The folder of the .wotmod packages, from the paths.xml in the first root that has one."""
    for root in roots:
        paths = os.path.join(root, 'paths.xml')
        if not os.path.isfile(paths):
            continue
        with io.open(paths, encoding='utf-8', errors='replace') as handle:
            match = _WOTMOD_PATH.search(handle.read())
        if match:
            folder = os.path.normpath(os.path.join(root, match.group(1)))
            if os.path.isdir(folder):
                return folder
    return None


def game_roots():
    """The folders where the game root can be. The client runs with the game root as its working
    folder, but this is not measured."""
    roots = [os.getcwd(), os.path.dirname(os.getcwd())]
    executable = getattr(sys, 'executable', None)
    if executable:
        roots.append(os.path.dirname(os.path.dirname(os.path.abspath(executable))))
    return roots


class ModIndex(object):
    """The mod of each script, from the packages in the mods folder. It reads the packages at the
    first question."""

    def __init__(self, logger, roots=None):
        self.logger = logger
        self._roots = roots
        self._scripts = None
        self.folder = None
        self.packages = 0

    def mod_of(self, module, module_file=None):
        """{'id': ..., 'name': ...} of the mod that holds a module, or None for the client."""
        if self._scripts is None:
            self._scripts = {}
            self._scan()
        for key in module_keys(module) + (file_key(module_file),):
            if key and key in self._scripts:
                return self._scripts[key]
        if module.startswith('gui.mods.'):
            # A loose script in res_mods: no package, so its module names the mod.
            name = module.split('.')[2]
            return {'id': name, 'name': name}
        return None

    def _scan(self):
        try:
            self.folder = find_mods_folder(self._roots if self._roots is not None else game_roots())
        except Exception:
            self.logger.exception('Mod index: paths.xml could not be read')
            return
        if self.folder is None:
            self.logger.warning('Mod index: no mods folder found; messages of mods count as messages of the client')
            return
        for root, _, files in os.walk(self.folder):
            for name in sorted(files):
                if name.lower().endswith('.wotmod'):
                    self._read_package(os.path.join(root, name))
        self.logger.info('Mod index: %d packages with %d scripts in %s', self.packages, len(self._scripts), self.folder)

    def _read_package(self, path):
        try:
            archive = zipfile.ZipFile(path)
        except Exception:
            self.logger.warning('Mod index: %s is not a package', path)
            return
        try:
            names = archive.namelist()
            package = os.path.basename(path)
            info = {'id': package, 'name': package}
            if 'meta.xml' in names:
                info.update(read_meta(archive.read('meta.xml')))
            for name in names:
                if name.startswith('res/scripts/') and name.endswith(_SCRIPT_EXTENSIONS):
                    self._scripts.setdefault(file_key(name), info)
            self.packages += 1
        finally:
            archive.close()


def sender(frame, index):
    """The sender of a message, from the call stack that starts at `frame`: a dict with 'by' (module,
    class and function of the first frame outside the plumbing), 'mod' (the mod that holds that
    frame, or None) and 'names' (translation_names of its function). None when no such frame is
    there."""
    depth = 0
    while frame is not None and depth < _MAX_DEPTH:
        module = frame.f_globals.get('__name__') or ''
        function = frame.f_code.co_name
        if not is_plumbing(module, function):
            owner = frame.f_locals.get('self') if 'self' in frame.f_code.co_varnames else None
            parts = [module, owner.__class__.__name__ if owner is not None else None, function]
            mod = index.mod_of(module, frame.f_globals.get('__file__')) if index is not None else None
            return {'by': u'.'.join(part for part in parts if part), 'mod': mod,
                    'names': translation_names(frame.f_code)}
        frame = frame.f_back
        depth += 1
    return None
