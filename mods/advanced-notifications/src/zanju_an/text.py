# -*- coding: utf-8 -*-
"""The plain text of the HTML that the client gives to its notifications, for the rules of the tabs
and for the log. The client itself draws the HTML (flash_list.py)."""
from __future__ import absolute_import

import re

_TAG_RE = re.compile(r'<[^>]*>')
_BREAK_RE = re.compile(r'(?i)<br\s*/?>|</?p\b[^>]*>|[\r\n]+')
_ENTITIES = ((u'&nbsp;', u' '), (u'&lt;', u'<'), (u'&gt;', u'>'), (u'&quot;', u'"'), (u'&apos;', u"'"),
             (u'&amp;', u'&'))


def to_unicode(text):
    if text is None:
        return u''
    if isinstance(text, unicode):
        return text
    if isinstance(text, str):
        return text.decode('utf-8', 'replace')
    return unicode(text)


def plain(html):
    """The text of an HTML string without its tags, as one line."""
    text = _TAG_RE.sub(u' ', to_unicode(html))
    for entity, char in _ENTITIES:
        text = text.replace(entity, char)
    return u' '.join(text.split())


def lines(html):
    """The lines of an HTML text that hold words, without their tags."""
    found = (plain(part) for part in _BREAK_RE.split(to_unicode(html)))
    return [line for line in found if line]
