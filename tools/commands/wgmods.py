"""Sync the mods with wgmods.net, the official WoT mod portal.

For each mod, the command does these steps:

1. Pull. It writes the state of the mod on the site to .tmp/wgmods/:

       <mod>.md     the versions with their status
       <mod>.json   the raw API data of the mod

   It writes each moderator comment to a file of its own in wgmods-comments/, which is not in git:

       new/<mod>/    the comments that nobody processed yet
       read/<mod>/   the comments that are processed

   A comment goes to new/ only if its file is not in read/.

2. Plan. It compares the site with the repository. It writes the changes, and the site data before them, to
   .tmp/wgmods/<mod>.plan.json:

   - A new version, if the version in meta.xml is not on the site. The command uploads the zip file that
     `zwm build` writes to dist/, for the WoT version in tools/wot_version_manifest.json. A new version goes to
     review.
   - The mod name, description, installation text, and changelogs of the mod page. tools/core/wgmods_content.py
     makes them from the repository. The changelogs stop at the newest version that is published or in review.
     The upload of a version adds the entry of that version, with a date. The command keeps the dates of the site,
     and sends the changelogs only if their text or their entries are different. A change to the mod page does not
     go to review.

3. Send. The command sends the changes, then pulls again.

After you process a comment, move its file from new/<mod>/ to read/<mod>/. `--mark-read` moves all new comments of
the mods. This option does not connect to the site. The command makes the two folders if they do not exist.

tools/wgmods_manifest.json gives the site ID of each mod. The developer uploads the first version of a new mod on the
site. If the manifest has no ID for a mod, the command looks for a mod of the account with the name in meta.xml. If
it finds exactly one, it adds that ID to the manifest. The command can then fill in the mod page, also while the
first version is in review. After that, the manifest is the link, so a change of the name is safe.

The site has no API keys, so the command asks for the sessionid cookie of a logged-in browser. It keeps the cookie in
.tmp/wgmods/session.txt until the site rejects it.

Usage:
    zwm wgmods --all
    zwm wgmods dh
    zwm wgmods dh --comment "The equip handler now makes sure that the directive is owned."
    zwm wgmods dh --mark-read
    zwm wgmods --relogin --all
    python -m tools.commands.wgmods --all

Options:
    --all            Use all mods under mods/.
    --comment TEXT   A note to the moderator for the new version, up to 1000 characters. Use it with one mod.
    --mark-read      Move the new comments to wgmods-comments/read/. Send nothing.
    --relogin        Ignore the saved session and ask for a new sessionid cookie.
    --verbose        Also list the mods on the site, and show the old and new mod names.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import os
import sys
import time

from ..core.console import detail, section, success, warning
from ..core.mod_cli import (
    UsageError,
    ensure_mod_dirs_exist,
    resolve_mod_targets,
    run_entrypoint,
    split_targeting_args,
)
from ..core.mod_meta import read_meta
from ..core.paths import DIST_DIR, REPO_ROOT
from ..core.wgmods import (
    MOD_STATES,
    OUTPUT_DIR,
    VERSION_STATUSES,
    SessionRejected,
    WgmodsError,
    connect,
    format_timestamp,
    load_manifest,
    mod_titles,
    save_manifest,
)
from ..core.wgmods_content import (
    INSTALL_GUIDE,
    INSTALL_SECTION,
    INSTALLATION_LIMIT,
    changelog_entries,
    description_html,
    installation_html,
    version_key,
    visible_text_length,
)
from ..core.wot_version import load_wot_version_manifest

# One file for each moderator comment. A comment is read if its file is in COMMENTS_READ_DIR.
COMMENTS_DIR = os.path.join(REPO_ROOT, "wgmods-comments")
COMMENTS_NEW_DIR = os.path.join(COMMENTS_DIR, "new")
COMMENTS_READ_DIR = os.path.join(COMMENTS_DIR, "read")
_COMMENTS_README = """\
# wgmods.net moderator comments

`zwm wgmods` writes each moderator comment to a file of its own in this folder. Git ignores this folder.

- `new/<mod>/`: the comments that nobody processed yet.
- `read/<mod>/`: the comments that are processed.

After you process a comment, move its file from `new/<mod>/` to `read/<mod>/`. To move all new comments of a mod, run `zwm wgmods <mod> --mark-read`. This command does not connect to wgmods.net.

The next run of `zwm wgmods` does not write a comment to `new/` again if its file is in `read/`. Do not rename the files, because the name identifies the comment.
"""
_COMMENT_STATUSES = {"approved": "Approved", "rejected": "Declined"}
# Values of the `state` and `status` fields, from the site's own constants.
_STATE_DRAFT, _STATE_DECLINED, _STATE_UPDATE_IN_REVIEW = 0, 2, 4
_VERSION_IN_REVIEW, _VERSION_PUBLISHED, _VERSION_DECLINED = 0, 1, 2
# Limits of the site editor.
_TITLE_LENGTH = (3, 255)
_DESCRIPTION_LIMIT = 3000
_COMMENT_LIMIT = 1000


def parse_args(argv):
    argv = list(argv)
    comment = None
    if "--comment" in argv:
        index = argv.index("--comment")
        if index + 1 >= len(argv):
            raise UsageError("--comment needs a text")
        comment = argv[index + 1].strip()
        del argv[index : index + 2]
    flags, targets = split_targeting_args(
        argv, {"--all": "run_all", "--mark-read": "mark_read", "--relogin": "relogin", "--verbose": "verbose"}
    )
    if comment is not None and flags["mark_read"]:
        raise UsageError("use --comment without --mark-read")
    if comment is not None and (flags["run_all"] or len(targets) != 1):
        raise UsageError("use --comment with exactly one mod")
    if comment is not None and len(comment) > _COMMENT_LIMIT:
        raise UsageError("the --comment text is longer than {} characters".format(_COMMENT_LIMIT))
    flags["comment"] = comment
    return flags, targets


# Pull --------------------------------------------------------------------------------------------------------------


def _cell(value):
    """Return a value that is safe in one cell of a Markdown table."""
    return " ".join("{}".format(value or "").split()).replace("|", "\\|")


def _game_version(value):
    # Mod versions give the game version as an object, and comments give it as a string.
    if isinstance(value, dict):
        return value.get("version", "")
    return value or ""


def _write(path, text):
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


def _relative(path):
    return os.path.relpath(path, REPO_ROOT)


def _plural(count, singular, plural):
    return "{} {}".format(count, singular if count == 1 else plural)


def _parse_time(value):
    try:
        return datetime.datetime.fromisoformat(value or "")
    except ValueError:
        return None


def _render_markdown(mod_name, mod_id, pull):
    details = pull["details"]
    state = details.get("state")
    lines = [
        "# {}".format(read_meta(mod_name)["name"]),
        "",
        "- wgmods.net mod ID: {}".format(mod_id),
        "- Mod state: {}".format(MOD_STATES.get(state, state)),
        "- Pulled at: {}".format(pull.get("pulled_at") or "-"),
        "- Moderator comments: {}/ (new) and {}/ (read)".format(
            _relative(os.path.join(COMMENTS_NEW_DIR, mod_name)), _relative(os.path.join(COMMENTS_READ_DIR, mod_name))
        ),
        "",
        "## Versions",
        "",
        "| Version | WoT | Status | Uploaded | Note to the moderator |",
        "| --- | --- | --- | --- | --- |",
    ]
    versions = sorted(details.get("versions") or [], key=lambda item: item.get("id") or 0, reverse=True)
    for version in versions:
        status = version.get("status")
        lines.append(
            "| {} | {} | {} | {} | {} |".format(
                _cell(version.get("version")),
                _cell(_game_version(version.get("game_version"))),
                _cell(VERSION_STATUSES.get(status, status)),
                _cell(format_timestamp(version.get("created_at"))),
                _cell(version.get("comment")),
            )
        )
    return "\n".join(lines).rstrip() + "\n"


def _comment_file_name(comment):
    """Return the file name of a comment, from its UTC time and its mod version. The name identifies the comment."""
    created = _parse_time(comment.get("created_at"))
    if created is None:
        # The API always sends a time. If it does not, the text of the comment gives the name.
        stamp = "no-time-" + hashlib.sha1((comment.get("content") or "").encode("utf-8")).hexdigest()[:10]
    else:
        stamp = created.astimezone(datetime.timezone.utc).strftime("%Y-%m-%d_%H%M%S")
    version = (comment.get("mod_version_data") or {}).get("version")
    return "{}_{}.md".format(stamp, version) if version else stamp + ".md"


def _comment_markdown(mod_name, mod_id, comment):
    version_data = comment.get("mod_version_data") or {}
    heading = [comment.get("author_name") or "Moderator"]
    if version_data.get("version"):
        heading.append("{} for WoT {}".format(version_data["version"], _game_version(comment.get("game_version"))))
    if comment.get("status") in _COMMENT_STATUSES:
        heading.append(_COMMENT_STATUSES[comment["status"]])
    heading.append(format_timestamp(comment.get("created_at")))
    lines = [
        "# " + " | ".join(part for part in heading if part),
        "",
        "Mod: {} ({}, wgmods.net ID {})".format(read_meta(mod_name)["name"], mod_name, mod_id),
        "",
    ]
    lines += (comment.get("content") or "").splitlines()
    return "\n".join(lines).rstrip() + "\n"


def _prepare_comment_dirs():
    """Make the two folders for the comments if they do not exist, and write the README that tells how to use them."""
    os.makedirs(COMMENTS_NEW_DIR, exist_ok=True)
    os.makedirs(COMMENTS_READ_DIR, exist_ok=True)
    _write(os.path.join(COMMENTS_DIR, "README.md"), _COMMENTS_README)


def _remove_if_empty(path):
    if os.path.isdir(path) and not os.listdir(path):
        os.rmdir(path)


def _write_comments(mod_name, mod_id, comments):
    """Write each comment that is not read to new/<mod>/. Return the counts of the new and the read comments."""
    new_dir = os.path.join(COMMENTS_NEW_DIR, mod_name)
    read_dir = os.path.join(COMMENTS_READ_DIR, mod_name)
    new = read = 0
    for comment in comments:
        name = _comment_file_name(comment)
        if os.path.isfile(os.path.join(read_dir, name)):
            read += 1
            # A copy in new/ is out of date, for example after a copy instead of a move.
            if os.path.isfile(os.path.join(new_dir, name)):
                os.remove(os.path.join(new_dir, name))
            continue
        os.makedirs(new_dir, exist_ok=True)
        _write(os.path.join(new_dir, name), _comment_markdown(mod_name, mod_id, comment))
        new += 1
    _remove_if_empty(new_dir)
    return new, read


def _pull(client, mod_name, mod_id, quiet=False):
    """Get the state of the mod on the site, write it to .tmp/wgmods/ and the comments to COMMENTS_DIR.

    Return the details of the mod. With quiet, print nothing: the pull after a save repeats the lines of the first pull.
    """
    pull = {"pulled_at": time.strftime("%Y-%m-%d %H:%M %Z"), "details": client.mod_details(mod_id)}
    comments = client.comments(mod_id)
    _write(os.path.join(OUTPUT_DIR, mod_name + ".json"), json.dumps(pull, indent=2, ensure_ascii=False) + "\n")
    markdown_path = os.path.join(OUTPUT_DIR, mod_name + ".md")
    _write(markdown_path, _render_markdown(mod_name, mod_id, pull))
    new, read = _write_comments(mod_name, mod_id, comments)
    if quiet:
        return pull["details"]

    state = pull["details"].get("state")
    print("{} -> {}".format(MOD_STATES.get(state, state), _relative(markdown_path)))
    if new:
        new_dir = _relative(os.path.join(COMMENTS_NEW_DIR, mod_name))
        warning("Comments: {} new, {} read -> {}/".format(new, read, new_dir))
    else:
        print("Comments: 0 new, {} read.".format(read))
    return pull["details"]


def _mark_read(mod_names):
    """Move the new comments of each mod from new/<mod>/ to read/<mod>/. Send nothing to the site."""
    for mod_name in mod_names:
        new_dir = os.path.join(COMMENTS_NEW_DIR, mod_name)
        read_dir = os.path.join(COMMENTS_READ_DIR, mod_name)
        names = sorted(os.listdir(new_dir)) if os.path.isdir(new_dir) else []
        names = [name for name in names if os.path.isfile(os.path.join(new_dir, name))]
        if names:
            os.makedirs(read_dir, exist_ok=True)
        for name in names:
            os.replace(os.path.join(new_dir, name), os.path.join(read_dir, name))
        _remove_if_empty(new_dir)
        print("{}: {} marked as read.".format(mod_name, _plural(len(names), "comment", "comments")))


# Plan --------------------------------------------------------------------------------------------------------------


def _plan_version(client, mod_name, mod_id, details, comment):
    """Return the upload plan for the version in meta.xml, or None if the site has it or cannot take it now."""
    meta = read_meta(mod_name)
    version = meta["version"]
    site_versions = details.get("versions") or []
    on_site = next((item for item in site_versions if item.get("version") == version), None)
    if on_site:
        status = on_site.get("status")
        print("Version {}: on the site, {}.".format(version, VERSION_STATUSES.get(status, status)))
        if status == _VERSION_DECLINED:
            warning("Version {} is declined. To send a fix, release a new version.".format(version))
        return None

    newest = max((item.get("version") or "" for item in site_versions), key=version_key, default="")
    if newest and version_key(version) < version_key(newest):
        raise WgmodsError("meta.xml has version {}, which is older than {} on the site.".format(version, newest))
    if details.get("state") == _STATE_UPDATE_IN_REVIEW:
        warning("Version {}: not sent, because version {} is still in review.".format(version, newest))
        return None

    file_name = "{}_{}".format(meta["id"], version)
    zip_path = os.path.join(DIST_DIR, file_name, file_name + ".zip")
    if not os.path.isfile(zip_path):
        raise WgmodsError("Version {} is not built. Run: zwm build {}".format(version, mod_name))
    wot_version = load_wot_version_manifest()["wotClientVersion"]
    payload = {
        "mod": mod_id,
        "game_version": client.game_version_id(wot_version),
        "version": version,
        # "Publish automatically after successful review", as the site form does by default.
        "is_visible": True,
    }
    entry = next((item for item in changelog_entries(mod_name) if item["version"] == version), None)
    if entry:
        payload["change_log"] = entry["body"]
    if comment:
        payload["comment"] = comment
    print("Version {}: upload {} for WoT {}.".format(version, _relative(zip_path), wot_version))
    return {"file": zip_path, "payload": payload}


def _english(details):
    for localization in details.get("localizations") or []:
        if (localization.get("lang") or {}).get("code") == "en":
            return localization
    raise WgmodsError("The mod has no English description on the site.")


def _changelog_differences(site, repo, verbose):
    """Return one line for each kind of difference between the changelogs of the site and of the repository.

    With verbose, the lines also show the two texts of each entry that is different.
    """
    repo_by_version = {item["version"]: item for item in repo}
    site_versions = [item["version"] for item in site]
    on_both = [version for version in dict.fromkeys(site_versions) if version in repo_by_version]
    text = [
        version
        for version in on_both
        if any(item["body"] != repo_by_version[version]["body"] for item in site if item["version"] == version)
    ]
    checks = [
        ("Only on the site", [version for version in dict.fromkeys(site_versions) if version not in repo_by_version]),
        ("Only in the repository", [version for version in repo_by_version if version not in site_versions]),
        ("More than once on the site", [version for version in on_both if site_versions.count(version) > 1]),
        ("Different text", text),
    ]
    lines = ["{}: {}".format(label, ", ".join(versions)) for label, versions in checks if versions]
    if verbose:
        for version in text:
            lines += ["Site, {}: {}".format(version, item["body"]) for item in site if item["version"] == version]
            lines.append("Repository, {}: {}".format(version, repo_by_version[version]["body"]))
    return lines or ["Different order."]


def _plan_page(mod_name, details, upload_version, verbose):
    """Return the PUT body that makes the mod page agree with the repository, or None if it agrees already."""
    if details.get("state") in (_STATE_DRAFT, _STATE_DECLINED):
        raise WgmodsError("The mod is a draft or declined. Edit it on the site.")
    english = _english(details)

    title = read_meta(mod_name)["name"]
    description = description_html(mod_name)
    installation = installation_html()
    if not _TITLE_LENGTH[0] <= len(title) <= _TITLE_LENGTH[1]:
        raise WgmodsError("The mod name must have {} to {} characters.".format(*_TITLE_LENGTH))
    if visible_text_length(description) > _DESCRIPTION_LIMIT:
        raise WgmodsError("The description is longer than {} characters.".format(_DESCRIPTION_LIMIT))
    if visible_text_length(installation) > INSTALLATION_LIMIT:
        raise WgmodsError(
            'The "{}" section of {} is longer than {} characters.'.format(
                INSTALL_SECTION, INSTALL_GUIDE, INSTALLATION_LIMIT
            )
        )

    # The changelogs stop at the newest version that is published or in review, so that the page shows no notes
    # for a version that it cannot download.
    listed = [
        item.get("version") or ""
        for item in details.get("versions") or []
        if item.get("status") in (_VERSION_IN_REVIEW, _VERSION_PUBLISHED)
    ]
    if upload_version:
        listed.append(upload_version)
    newest = max(listed, key=version_key, default="")
    # The upload of a version adds the entry of that version itself, from the changelog of the upload. Thus the page
    # does not send that entry: the site would then show the version two times.
    entries = [
        item
        for item in changelog_entries(mod_name)
        if newest and version_key(item["version"]) <= version_key(newest) and item["version"] != upload_version
    ]
    site_change_log = [
        {"body": item.get("body") or "", "date": item.get("date") or "", "version": item.get("version") or ""}
        for item in details.get("change_log") or []
    ]
    # The entry that an upload adds has a date, and a save without that date does not last: the site puts the dated
    # entry back. Thus an entry keeps the date that the site gives to its version, and a date is never a difference.
    site_dates = {}
    for item in site_change_log:
        if item["date"]:
            site_dates.setdefault(item["version"], item["date"])
    change_log = [
        {"body": item["body"], "date": site_dates.get(item["version"], ""), "version": item["version"]}
        for item in entries
    ]

    changed = False
    if english.get("title") != title:
        changed = True
        print("Mod name: different.")
        detail("Site: {}".format(english.get("title")), verbose)
        detail("Repository: {}".format(title), verbose)
    if english.get("description") != description:
        changed = True
        print("Description: different ({} characters).".format(visible_text_length(description)))
    if english.get("installation_guide") != installation:
        changed = True
        print("Installation: different ({} characters).".format(visible_text_length(installation)))
    if site_change_log != change_log:
        changed = True
        print(
            "Changelogs: different. Site: {}. Repository: {}, up to version {}.".format(
                _plural(len(site_change_log), "entry", "entries"),
                _plural(len(change_log), "entry", "entries"),
                newest or "-",
            )
        )
        for line in _changelog_differences(site_change_log, change_log, verbose):
            print("  " + line)
    if not changed:
        print("Mod page: same as the repository.")
        return None

    localizations = []
    for localization in details.get("localizations") or []:
        item = {
            "lang": localization["lang"]["id"],
            "title": localization.get("title"),
            "description": localization.get("description"),
            "installation_guide": localization.get("installation_guide"),
        }
        if localization is english:
            item.update(title=title, description=description, installation_guide=installation)
        localizations.append(item)
    screenshots = sorted(details.get("screenshots") or [], key=lambda item: item.get("position") or 0)
    # The same body as the "Save changes" button of the site sends for a published mod. The cover is not in it,
    # so the site keeps the cover.
    return {
        "status": details.get("status"),
        "change_log": change_log,
        "localizations": localizations,
        "screenshots": [
            {"screenshot": item["id"], "source": item.get("source"), "position": index}
            for index, item in enumerate(screenshots)
        ],
        "tags": details.get("tags") or [],
        "author_name": details.get("author_name") or None,
        "versions": [],
    }


# Apply -------------------------------------------------------------------------------------------------------------


def _check_saved(before, after, page):
    """Warn if the site did not keep what the PUT sent, or lost what the PUT did not change."""
    english = _english(after)
    sent = next(item for item in page["localizations"] if item["lang"] == english["lang"]["id"])
    problems = [field for field in ("title", "description", "installation_guide") if english.get(field) != sent[field]]
    if [item.get("version") for item in after.get("change_log") or []] != [
        item["version"] for item in page["change_log"]
    ]:
        problems.append("changelogs")
    for field in ("screenshots", "tags"):
        if len(after.get(field) or []) != len(before.get(field) or []):
            problems.append(field)
    if (after.get("cover") or "") != (before.get("cover") or ""):
        problems.append("cover")
    if problems:
        warning(
            "After the save, these fields are not as expected: {}. Examine the mod page.".format(", ".join(problems))
        )


def _apply(client, mod_id, details, upload, page):
    # The page goes first: the site accepts a save in the current state, but a new version puts the mod in review.
    # The page has no entry for the new version, so a failed upload leaves no changelog for a missing version.
    if page:
        client.save_mod(mod_id, page)
        _check_saved(details, client.mod_details(mod_id), page)
        success("Mod page: saved.")
    if upload:
        file_id, token = client.upload_mod_file(upload["file"])
        payload = dict(upload["payload"], temporary_version_file=file_id, temporary_version_file_access_token=token)
        client.add_version(payload)
        success("Version {}: sent to review.".format(payload["version"]))


def _sync_mod(client, mod_name, mod_id, flags):
    """Pull one mod, send the changes that it needs, and pull it again."""
    details = _pull(client, mod_name, mod_id)
    upload = _plan_version(client, mod_name, mod_id, details, flags["comment"])
    page = _plan_page(mod_name, details, upload and upload["payload"]["version"], flags["verbose"])

    plan_path = os.path.join(OUTPUT_DIR, mod_name + ".plan.json")
    if not upload and not page:
        if os.path.isfile(plan_path):
            os.remove(plan_path)
        return
    # The site data before the changes is part of the plan, because the next pull replaces <mod>.json.
    plan = {
        "upload": upload and {"file": _relative(upload["file"]), "payload": upload["payload"]},
        "save": page,
        "site_before": details,
    }
    _write(plan_path, json.dumps(plan, indent=2, ensure_ascii=False) + "\n")
    detail("Plan: {}".format(_relative(plan_path)), True)

    _apply(client, mod_id, details, upload, page)
    _pull(client, mod_name, mod_id, quiet=True)


def _match_by_name(mod_name, name, owner_mods, manifest):
    """Find the site ID of a mod that is not in the manifest, from its name. Add it to the manifest and return it.

    Return None if no mod of the account has the name, or if more than one has it. A mod that the manifest gives to
    a different folder is not a match.
    """
    claimed = set(manifest.values())
    matches = sorted(
        raw_mod.get("id")
        for raw_mod in owner_mods
        if raw_mod.get("id") not in claimed
        and name.strip().casefold() in {title.casefold() for title in mod_titles(raw_mod)}
    )
    if not matches:
        warning(
            'Not on wgmods.net. Upload the first version on the site with the name "{}". Then run this command '
            "again.".format(name)
        )
        return None
    if len(matches) > 1:
        warning(
            "More than one mod on wgmods.net has this name: IDs {}. Add the correct ID to "
            "tools/wgmods_manifest.json.".format(", ".join(str(mod_id) for mod_id in matches))
        )
        return None
    manifest[mod_name] = matches[0]
    save_manifest(manifest)
    success("Found on wgmods.net by its name: ID {}. Added the ID to tools/wgmods_manifest.json.".format(matches[0]))
    return matches[0]


def _main(argv=None):
    flags, targets = parse_args(sys.argv[1:] if argv is None else argv)
    mod_names = resolve_mod_targets(flags["run_all"], targets, "sync")
    if mod_names is None:
        return
    ensure_mod_dirs_exist(mod_names)
    _prepare_comment_dirs()
    if flags["mark_read"]:
        _mark_read(mod_names)
        return

    client, owner_mods = connect(flags["relogin"])
    for raw_mod in owner_mods:
        detail(
            "On the site: {} (ID {})".format(" / ".join(sorted(mod_titles(raw_mod))), raw_mod.get("id")),
            flags["verbose"],
        )
    owned_ids = {raw_mod.get("id") for raw_mod in owner_mods}
    manifest = load_manifest()
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    failed = []
    for mod_name in mod_names:
        name = read_meta(mod_name)["name"]
        section("wgmods.net: {}".format(name))
        mod_id = manifest.get(mod_name)
        if mod_id is None:
            mod_id = _match_by_name(mod_name, name, owner_mods, manifest)
            if mod_id is None:
                continue
        elif mod_id not in owned_ids:
            warning("The ID {} in tools/wgmods_manifest.json is not a mod of this account.".format(mod_id))
            continue
        try:
            _sync_mod(client, mod_name, mod_id, flags)
        except SessionRejected:
            raise
        except WgmodsError as exc:
            warning(str(exc))
            failed.append(mod_name)

    print()
    if failed:
        raise WgmodsError("These mods have problems: {}".format(", ".join(failed)))


def main(argv=None):
    return run_entrypoint(lambda: _main(argv))


if __name__ == "__main__":
    main()
