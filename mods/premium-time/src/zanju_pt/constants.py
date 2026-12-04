"""Stable constants for the premium time mod."""
from __future__ import print_function, unicode_literals

# MOD_ID / MOD_NAME / MOD_VERSION come from meta.xml via the build-generated _mod_meta module
# (see tools/commands/build.py). meta.xml is the single authored source of these values.
# MOD_AUTHOR / MOD_URL come from tools/core/mod_meta.py, because meta.xml has no field for them.
from ._mod_meta import MOD_AUTHOR, MOD_ID, MOD_NAME, MOD_URL, MOD_VERSION  # noqa: F401

# The folder of config.json in AppData (see storage).
MOD_CONFIG_DIR_NAME = 'premium-time'
