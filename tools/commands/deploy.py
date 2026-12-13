"""
Development/test deployment helper for WoT mods.

What it does:
1. Reads WOT_GAME_DIR from .env in repo root.
2. Resolves the pinned WoT client version and verifies it matches <WOT_GAME_DIR>/version.xml.
3. Deploys each .wotmod from dist/ to <WOT_GAME_DIR>/mods/<version>/.
4. Deploys the companion .wotmod files that these mods need, one time each. Skips a companion
   when mods/<version>/ already holds it with the sha256 from the companion manifest.

Translations ride inside the .wotmod (res/mods/<id>/text/*.yml), so there are no loose
i18n files to deploy separately.

Usage:
    zwm deploy --all
    zwm deploy research-progress-bar
    zwm deploy mod-a mod-b
    zwm deploy --no-companion-bundle research-progress-bar
    zwm deploy --verbose research-progress-bar
    python -m tools.commands.deploy research-progress-bar

Note:
    Deployment copies pre-built artifacts from dist/ — run zwm build first.
    Each build empties dist/, so build every mod you deploy in one zwm build run.
    Close WoT before deploying (no automatic running-process check; in-use files are skipped).
"""

from __future__ import annotations

import os
import shutil
import sys

from ..core.companion_artifacts import (
    CompanionArtifactError,
    load_manifest,
    resolve_bundle_artifacts_if_defined,
    should_include_companion_bundle,
    verify_artifact_file,
)
from ..core.console import detail, section, success, warning
from ..core.env import load_env
from ..core.mod_cli import (
    ensure_mod_dirs_exist,
    parse_companion_targeting_args,
    require_game_dir,
    resolve_mod_targets,
    run_entrypoint,
)
from ..core.mod_meta import read_meta
from ..core.paths import DIST_DIR
from ..core.wot_version import resolve_target_wot_version


def deploy_mod(game_dir, mod_name, target_wot_version, verbose=False):
    meta = read_meta(mod_name)
    mod_id = meta["id"]
    version = meta["version"]

    if not mod_id:
        raise RuntimeError("meta.xml for {} is missing id".format(mod_name))

    archive_name = "{}_{}.wotmod".format(mod_id, version)
    bundle_name = "{}_{}".format(mod_id, version)
    src_archive = os.path.join(DIST_DIR, bundle_name, "mods", target_wot_version, archive_name)
    if not os.path.isfile(src_archive):
        raise RuntimeError(
            "Built archive not found: {}. Each build empties dist/. Build {} before you deploy it.".format(
                src_archive, mod_name
            )
        )

    dst_mods_dir = os.path.join(game_dir, "mods", target_wot_version)
    os.makedirs(dst_mods_dir, exist_ok=True)
    dst_archive = os.path.join(dst_mods_dir, archive_name)
    try:
        shutil.copy2(src_archive, dst_archive)
        success("Package deployed to mods/{}".format(target_wot_version))
        detail("Path: {}".format(dst_archive), verbose=verbose)
    except PermissionError:
        warning("SKIP package (in use): {}".format(dst_archive))


def collect_companions(mod_names, include_companion_bundle=None):
    """Return the cached companions of these mods, each companion one time.

    Most mods use the same companions, for example Mod Menu and OpenWG Gameface. Thus a deploy
    of many mods checks and copies each companion one time, not one time for each mod.
    """
    manifest = load_manifest()
    companions = {}
    for mod_name in mod_names:
        if not should_include_companion_bundle(mod_name, include_companion_bundle):
            continue
        for item in resolve_bundle_artifacts_if_defined(mod_name, manifest=manifest):
            companions.setdefault(item["artifactId"], item)
    return list(companions.values())


def _companion_in_place(path, artifact):
    """Return True when path holds the companion with the sha256 from the companion manifest."""
    if not os.path.isfile(path):
        return False
    try:
        verify_artifact_file(path, artifact)
    except CompanionArtifactError:
        return False
    except OSError:
        # The deploy cannot read the file, for example because the game locks it. Then the copy
        # tries to write the file and reports the failure.
        return False
    return True


def deploy_companions(game_dir, target_wot_version, companions, verbose=False):
    dst_mods_dir = os.path.join(game_dir, "mods", target_wot_version)
    os.makedirs(dst_mods_dir, exist_ok=True)
    deployed = 0
    in_place = 0
    for item in companions:
        dst_path = os.path.join(dst_mods_dir, item["artifact"]["filename"])
        if _companion_in_place(dst_path, item["artifact"]):
            in_place += 1
            detail("Companion already in place: {}".format(dst_path), verbose=verbose)
            continue
        try:
            # Copy only the bytes. shutil.copy2 also sets the timestamps, and only the owner of a
            # file can do that. Another installer (for example Aslain's) can own the file in the
            # game folder. Then copy2 writes the bytes but raises PermissionError, and the file
            # looks "in use" when it is not.
            shutil.copyfile(item["path"], dst_path)
            deployed += 1
            detail("Companion deployed: {}".format(dst_path), verbose=verbose)
        except PermissionError:
            warning("SKIP companion (in use): {}".format(dst_path))
    if deployed:
        success("Companions deployed: {}".format(deployed))
    if in_place:
        success("Companions already in place: {}".format(in_place))


def _main():
    include_companion_bundle, run_all, verbose, requested_mods = parse_companion_targeting_args(sys.argv[1:])
    mod_names = resolve_mod_targets(run_all, requested_mods, "deploy")
    if mod_names is None:
        return

    env = load_env()
    game_dir = require_game_dir(env)
    target_wot_version = resolve_target_wot_version(env, require_game_dir=True)

    # Validate requested mod directories before deploying.
    ensure_mod_dirs_exist(mod_names)
    # Collect the companions before the first copy. Thus a companion that is not in the cache
    # stops the deploy before the deploy changes the game folder.
    companions = collect_companions(mod_names, include_companion_bundle)

    section("Preparing deployment")
    success("Target WoT mods version: {}".format(target_wot_version))

    for mod_name in mod_names:
        section("Deploying {}".format(mod_name))
        detail("Target version: {}".format(target_wot_version), verbose=verbose)
        deploy_mod(game_dir, mod_name, target_wot_version, verbose=verbose)

    if companions:
        section("Deploying companions")
        deploy_companions(game_dir, target_wot_version, companions, verbose=verbose)

    section("Deployment complete")
    success("Development deployment finished for {} mod(s)".format(len(mod_names)))
    success("Next step: launch WoT to load the updated mod package")


def main():
    return run_entrypoint(_main)


if __name__ == "__main__":
    main()
