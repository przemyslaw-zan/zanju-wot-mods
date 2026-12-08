"""Make the wgmods.net page content of a mod from the files in the repository.

The repository is the source of these fields on the mod page:

- Mod name: the <name> in meta.xml.
- Mod description: the part of the mod README before its first `##` heading, as HTML, then links to GitHub. The H1
  and the images are not part of it. The editor of the site has one heading level, so each `###` heading becomes an
  `<h2>`.
- Installation: the numbered steps of one section of docs/installing-mods.md, as HTML, the same for each mod.
- Changelogs: one entry for each version in CHANGELOG.md, as plain text. The site shows a changelog without line
  breaks or other formatting, so the bullets of a version become one line.

A link in the Markdown goes to its file on GitHub, because the site has no copy of the repository.
"""

from __future__ import annotations

import html
import os
import posixpath
import re

from .paths import REPO_ROOT

REPO_URL = "https://github.com/przemyslaw-zan/zanju-wot-mods"
# The installation text comes from this section of this guide.
INSTALL_GUIDE = "docs/installing-mods.md"
INSTALL_SECTION = "Install A Mod"
# The editor of the site refuses a longer installation text, and then you cannot save the mod page by hand.
INSTALLATION_LIMIT = 1000

_CODE_SPAN = re.compile(r"`([^`]+)`")
_ISSUE_LINK = re.compile(r"\[\[(#\d+)\]\([^)]*\)\]")
_LINK = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
_BOLD = re.compile(r"\*\*(.+?)\*\*")
# An underscore inside a word, such as in a folder name, is not emphasis.
_ITALIC = re.compile(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?!\*)|(?<!\w)_(?!\s)(.+?)(?<!\s)_(?!\w)")
_IMAGE_LINE = re.compile(r"^\s*!\[[^\]]*\]\([^)]*\)\s*$")
_HEADING = re.compile(r"^(#{2,6})\s+(.*)$")
_LIST_ITEM = re.compile(r"^(\s*)([-*]|\d+\.)\s+(.*)$")


def _read(source):
    """Return the text of a file. source is its path in the repository, with "/" between the folders."""
    with open(os.path.join(REPO_ROOT, *source.split("/")), encoding="utf-8") as fh:
        return fh.read()


def _readme(mod_name):
    return "mods/{}/README.md".format(mod_name)


def _absolute_url(source, url):
    """Return the URL on GitHub of a link in the Markdown file at source, a path in the repository.

    A relative link starts at the folder of that file. A link to a heading of the same file goes to that file on GitHub.
    """
    if re.match(r"^[a-z][a-z0-9+.-]*:", url, re.I):
        return url
    if url.startswith("#"):
        return "{}/blob/master/{}{}".format(REPO_URL, source, url)
    path = posixpath.normpath(posixpath.join(posixpath.dirname(source), url))
    return "{}/blob/master/{}".format(REPO_URL, path)


def _protect_code_spans(text):
    """Replace code spans with markers, so that the other inline rules do not touch their content."""
    spans = []

    def keep(match):
        spans.append(match.group(1))
        return "\x00{}\x00".format(len(spans) - 1)

    return _CODE_SPAN.sub(keep, text), spans


def _restore_code_spans(text, spans):
    return re.sub(r"\x00(\d+)\x00", lambda match: spans[int(match.group(1))], text)


def inline_html(source, text):
    """Convert the inline Markdown of one block to HTML. Code spans become plain text: the editor has no code style.

    source is the path in the repository of the Markdown file, for its relative links.
    """
    text, spans = _protect_code_spans(text)
    spans = [html.escape(span, quote=False) for span in spans]
    text = html.escape(text, quote=False)
    text = _LINK.sub(
        lambda m: '<a href="{}">{}</a>'.format(html.escape(_absolute_url(source, m.group(2))), m.group(1)), text
    )
    text = _BOLD.sub(r"<strong>\1</strong>", text)
    text = _ITALIC.sub(lambda m: "<i>{}</i>".format(m.group(1) or m.group(2)), text)
    return _restore_code_spans(text, spans)


def plain_text(text):
    """Remove the inline Markdown of one line, and keep only the text that a reader sees."""
    text, spans = _protect_code_spans(text)
    text = _ISSUE_LINK.sub(r"(\1)", text)
    text = _LINK.sub(r"\1", text)
    text = _BOLD.sub(r"\1", text)
    text = _ITALIC.sub(lambda m: m.group(1) or m.group(2), text)
    return _restore_code_spans(text, spans)


def _list_html(source, items):
    """Return the HTML of a list. Each item is (indent, marker, text). A deeper indent starts a nested list."""
    out = []
    index = 0

    def render(level_indent):
        nonlocal index
        tag = "ol" if items[index][1][0].isdigit() else "ul"
        out.append("<{}>".format(tag))
        while index < len(items) and items[index][0] >= level_indent:
            indent, _, text = items[index]
            if indent > level_indent:
                render(indent)
                continue
            out.append("<li>" + inline_html(source, text))
            index += 1
            if index < len(items) and items[index][0] > level_indent:
                render(items[index][0])
            out.append("</li>")
        out.append("</{}>".format(tag))

    while index < len(items):
        render(items[index][0])
    return "".join(out)


def _blocks_html(source, lines):
    """Convert Markdown lines to compact HTML, as the editor of the site writes it.

    The editor has one heading level, so each heading becomes an `<h2>`. source is the path in the repository of the
    Markdown file, for its relative links.
    """
    blocks = []
    paragraph = []
    items = []

    def flush():
        if paragraph:
            blocks.append("<p>{}</p>".format(inline_html(source, " ".join(paragraph))))
            paragraph.clear()
        if items:
            blocks.append(_list_html(source, list(items)))
            items.clear()

    for line in lines:
        heading = _HEADING.match(line)
        item = _LIST_ITEM.match(line)
        if not line.strip():
            flush()
        elif heading:
            flush()
            blocks.append("<h2>{}</h2>".format(inline_html(source, heading.group(2).strip())))
        elif item:
            if paragraph:
                flush()
            items.append((len(item.group(1).expandtabs(4)), item.group(2), item.group(3).strip()))
        elif items:
            # A line under a list item, without its own marker, continues that item.
            indent, marker, text = items[-1]
            items[-1] = (indent, marker, text + " " + line.strip())
        else:
            paragraph.append(line.strip())
    flush()
    return "".join(blocks)


def _links_html():
    """Return the links to GitHub at the end of the description. The other fields of the page have no such links."""
    links = [
        (REPO_URL, "Source code"),
        ("{}/issues/new/choose".format(REPO_URL), "Report a bug or ask for a feature"),
    ]
    items = "".join('<li><a href="{}">{}</a></li>'.format(html.escape(url), text) for url, text in links)
    return "<h2>Links</h2><ul>{}</ul>".format(items)


def description_html(mod_name):
    """Return the mod description for the site: the README part before its first `##` heading, then links to GitHub.

    The H1 and the images of the README are not part of it.
    """
    section = re.split(r"^## ", _read(_readme(mod_name)), maxsplit=1, flags=re.M)[0]
    lines = [line for line in section.splitlines() if not line.startswith("# ") and not _IMAGE_LINE.match(line)]
    return _blocks_html(_readme(mod_name), lines) + _links_html()


def installation_html():
    """Return the installation text for the site, the same for each mod.

    It is the first block of INSTALL_SECTION in INSTALL_GUIDE, the numbered steps, as HTML. Then it links to the full
    guide for the other cases, because the site editor allows only INSTALLATION_LIMIT characters here.
    """
    sections = re.split(r"^## ", _read(INSTALL_GUIDE), flags=re.M)[1:]
    for section in sections:
        heading, _, text = section.partition("\n")
        if heading.strip() == INSTALL_SECTION:
            steps = next((block for block in re.split(r"\n\s*\n", text) if block.strip()), "")
            more = '<p>For more details, refer to the <a href="{}/blob/master/{}">full installation guide</a>.</p>'
            return _blocks_html(INSTALL_GUIDE, steps.splitlines()) + more.format(REPO_URL, INSTALL_GUIDE)
    raise RuntimeError(
        '{} has no "## {}" section. Change INSTALL_SECTION in {}.'.format(
            INSTALL_GUIDE, INSTALL_SECTION, os.path.relpath(__file__, REPO_ROOT)
        )
    )


def visible_text_length(html_text):
    """Return the length of the text that a reader sees. The editor of the site counts this for its limit."""
    return len(html.unescape(re.sub(r"<[^>]+>", "", html_text)))


def version_key(version):
    """Return a version string as a tuple of numbers that sorts correctly: "1.4.10" is after "1.4.9"."""
    return tuple(int(part) for part in re.findall(r"\d+", version or ""))


def changelog_entries(mod_name):
    """Return the versions of CHANGELOG.md, newest first, as dicts with version and body.

    The body is one line of plain text, with "•" before each bullet and "◦" before each nested bullet. The editor of
    the site refuses an entry that is longer than 1000 characters, but the API accepts it. Thus the body is complete.

    A section with no version number, for example "## Unreleased", is not in the result: the site cannot show notes
    for a version that does not exist yet.
    """
    entries = []
    for section in re.split(r"^## ", _read("mods/{}/CHANGELOG.md".format(mod_name)), flags=re.M)[1:]:
        heading, _, text = section.partition("\n")
        if not re.match(r"\d", heading):
            continue
        parts = []
        for line in text.splitlines():
            item = _LIST_ITEM.match(line)
            if item:
                marker = "◦" if item.group(1) else "•"
                parts.append("{} {}".format(marker, plain_text(item.group(3).strip())))
            elif line.strip() and parts:
                parts[-1] += " " + plain_text(line.strip())
        entries.append({"version": heading.split()[0], "body": " ".join(parts)})
    return entries
