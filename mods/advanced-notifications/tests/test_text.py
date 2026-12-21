# -*- coding: utf-8 -*-
"""Tests of text: the plain text of the HTML of the client."""
from __future__ import unicode_literals

import unittest

from zanju_an import text


class TextTest(unittest.TestCase):

    def test_plain_text_has_no_tags_and_single_spaces(self):
        html = '<font face="$TitleFont">Victory!</font>\n  <b>Abbey</b>&nbsp;&amp; more'
        self.assertEqual('Victory! Abbey & more', text.plain(html))
        self.assertEqual('', text.plain(None))

    def test_the_lines_of_a_message(self):
        html = ('<font size="15">Receipt</font><br/>Date: 17/12/2026<br>\n<p align="center">Credits</p>'
                '<p>&nbsp;</p><font>Gold</font>')
        self.assertEqual(['Receipt', 'Date: 17/12/2026', 'Credits', 'Gold'], text.lines(html))

    def test_bytes_of_the_client_are_utf_8(self):
        self.assertEqual('Škoda T 25', text.to_unicode('Škoda T 25'.encode('utf-8')))
        self.assertEqual('7', text.to_unicode(7))
