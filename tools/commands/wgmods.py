"""Sync the mods with wgmods.net, the official WoT mod portal.

For each mod, the command does these steps:

1. Pull. It writes the state of the mod on the site to .tmp/wgmods/:

       <mod>.md     the versions with their status, and the new moderator comments
       <mod>.json   the raw API data, with all of the comments

2. Plan. It compares the site with the repository, and writes the changes to .tmp/wgmods/<mod>.plan.json:

   - A new version, if the version in meta.xml is not on the site. The command uploads the zip file that
     `zwm build` writes to dist/, for the WoT version in tools/wot_version_manifest.json. A new version goes to
     review.
   - The mod name, description, installation text, and changelogs of the mod page. tools/core/wgmods_content.py
     makes them from the repository. The changelogs stop at the newest version that is published or in review.
     A change to the mod page does not go to review.

3. Send. The command sends the changes, then pulls again.

<mod>.md shows the full text of the new moderator comments only. After an agent or the developer processes them,
`--mark-read` marks the comments of the last pull as read. This option does not connect to the site. The command
keeps the time of the newest read comment of each mod in .tmp/wgmods/comments-read.json.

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
    --mark-read      Mark the comments of the last pull as read. Send nothing.
    --relogin        Ignore the saved session and ask for a new sessionid cookie.
    --verbose        Also list the mods on the site, and show the old and new mod names.
"""

from __future__ import annotations

import datetime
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

COMMENTS_READ_PATH = os.path.join(OUTPUT_DIR, "comments-read.json")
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


def _parse_time(value):
    try:
        return datetime.datetime.fromisoformat(value or "")
    except ValueError:
        return None


def _load_read_marks():
    """Return {mod folder name: the creation time of the newest comment that is read}."""
    if not os.path.isfile(COMMENTS_READ_PATH):
        return {}
    with open(COMMENTS_READ_PATH, encoding="utf-8") as fh:
        return json.load(fh)


def _is_new(comment, read_until):
    """Return True if a comment is newer than the newest read comment. A comment without a valid time is new."""
    created, read = _parse_time(comment.get("created_at")), _parse_time(read_until)
    return created is None or read is None or created > read


def _render_markdown(mod_name, mod_id, pull, read_until):
    details, comments = pull["details"], pull["comments"]
    state = details.get("state")
    lines = [
        "# {}".format(read_meta(mod_name)["name"]),
        "",
        "- wgmods.net mod ID: {}".format(mod_id),
        "- Mod state: {}".format(MOD_STATES.get(state, state)),
        "- Pulled at: {}".format(pull.get("pulled_at") or "-"),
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

    lines += ["", "## Moderator comments", ""]
    new = [comment for comment in comments if _is_new(comment, read_until)]
    if not comments:
        lines.append("No comments.")
    else:
        lines.append("{} new, {} read.".format(len(new), len(comments) - len(new)))
        if len(new) < len(comments):
            lines.append("The full text of the read comments is in {}.json.".format(mod_name))
        if new:
            lines.append("After you process the new comments, run `zwm wgmods {} --mark-read`.".format(mod_name))
        lines.append("")
    # The site shows the comments in the order that the API sends them.
    for comment in new:
        version_data = comment.get("mod_version_data") or {}
        heading = [comment.get("author_name") or "Moderator"]
        if version_data.get("version"):
            heading.append("{} for WoT {}".format(version_data["version"], _game_version(comment.get("game_version"))))
        if comment.get("status") in _COMMENT_STATUSES:
            heading.append(_COMMENT_STATUSES[comment["status"]])
        heading.append(format_timestamp(comment.get("created_at")))
        lines += ["### " + " | ".join(part for part in heading if part), ""]
        lines += ["> " + line if line.strip() else ">" for line in (comment.get("content") or "").splitlines()]
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _write(path, text):
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


def _relative(path):
    return os.path.relpath(path, REPO_ROOT)


def _write_markdown(mod_name, mod_id, pull):
    """Write <mod>.md from the pulled data, and print a summary of it."""
    read_until = _load_read_marks().get(mod_name)
    path = os.path.join(OUTPUT_DIR, mod_name + ".md")
    _write(path, _render_markdown(mod_name, mod_id, pull, read_until))
    new = sum(1 for comment in pull["comments"] if _is_new(comment, read_until))
    state = pull["details"].get("state")
    print(
        "{}, comments: {} new, {} read -> {}".format(
            MOD_STATES.get(state, state), new, len(pull["comments"]) - new, _relative(path)
        )
    )


def _pull(client, mod_name, mod_id):
    """Get the state of the mod on the site, write it to .tmp/wgmods/, and return (details, comments)."""
    pull = {
        "pulled_at": time.strftime("%Y-%m-%d %H:%M %Z"),
        "details": client.mod_details(mod_id),
        "comments": client.comments(mod_id),
    }
    _write(os.path.join(OUTPUT_DIR, mod_name + ".json"), json.dumps(pull, indent=2, ensure_ascii=False) + "\n")
    _write_markdown(mod_name, mod_id, pull)
    return pull["details"], pull["comments"]


def _mark_read(mod_names):
    """Mark the comments of the last pull of each mod as read, and write <mod>.md again. Send nothing to the site."""
    marks = _load_read_marks()
    manifest = load_manifest()
    for mod_name in mod_names:
        section("wgmods.net: {}".format(read_meta(mod_name)["name"]))
        path = os.path.join(OUTPUT_DIR, mod_name + ".json")
        if not os.path.isfile(path):
            warning("The mod has no pull in .tmp/wgmods/. Run: zwm wgmods {}".format(mod_name))
            continue
        with open(path, encoding="utf-8") as fh:
            pull = json.load(fh)
        times = [comment.get("created_at") for comment in pull.get("comments") or []]
        times = [value for value in times if _parse_time(value)]
        if times:
            newest = max(times, key=_parse_time)
            # A pull that is older than the mark does not move the mark back.
            if not _parse_time(marks.get(mod_name)) or _parse_time(newest) > _parse_time(marks[mod_name]):
                marks[mod_name] = newest
        os.makedirs(OUTPUT_DIR, exist_ok=True)
        _write(COMMENTS_READ_PATH, json.dumps(dict(sorted(marks.items())), indent=2) + "\n")
        _write_markdown(mod_name, manifest.get(mod_name) or pull["details"].get("id"), pull)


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


def _entries(count):
    return "1 entry" if count == 1 else "{} entries".format(count)


def _english(details):
    for localization in details.get("localizations") or []:
        if (localization.get("lang") or {}).get("code") == "en":
            return localization
    raise WgmodsError("The mod has no English description on the site.")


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
    entries = [
        item for item in changelog_entries(mod_name) if newest and version_key(item["version"]) <= version_key(newest)
    ]
    change_log = [{"body": item["body"], "date": "", "version": item["version"]} for item in entries]
    site_change_log = [
        {"body": item.get("body") or "", "date": item.get("date") or "", "version": item.get("version") or ""}
        for item in details.get("change_log") or []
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
                _entries(len(site_change_log)), _entries(len(change_log)), newest or "-"
            )
        )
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
    # If the upload then fails, the next run removes the changelog of the missing version again.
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
    details, _ = _pull(client, mod_name, mod_id)
    upload = _plan_version(client, mod_name, mod_id, details, flags["comment"])
    page = _plan_page(mod_name, details, upload and upload["payload"]["version"], flags["verbose"])

    plan_path = os.path.join(OUTPUT_DIR, mod_name + ".plan.json")
    if not upload and not page:
        if os.path.isfile(plan_path):
            os.remove(plan_path)
        return
    plan = {"upload": upload and {"file": _relative(upload["file"]), "payload": upload["payload"]}, "save": page}
    _write(plan_path, json.dumps(plan, indent=2, ensure_ascii=False) + "\n")
    detail("Plan: {}".format(_relative(plan_path)), True)

    _apply(client, mod_id, details, upload, page)
    _pull(client, mod_name, mod_id)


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
