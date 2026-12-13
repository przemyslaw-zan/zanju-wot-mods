# -*- coding: utf-8 -*-
"""What the panel shows. Pure functions, with no client import.

The panel copies the shell panel that the client shows above the crosshair in the strategic view
of an SPG, `ArtyShotIndicatorsPanel` in battleCrosshairsApp.swf. It keeps the boxes and the short
names of the shell types, and drops the two things that belong to artillery: the check whether a
shell can reach the aim point, and the flight time. Instead, it shows which shell is current and
which is next, as the ammo bar does.
"""
from __future__ import absolute_import, print_function, unicode_literals

CURRENT = 'current'
NEXT = 'next'
OTHER = 'other'

# The crosshair views that show the panel, by the names of `CROSSHAIR_VIEW_ID` in
# gui/battle_control/battle_constants.py. The client maps the dual-gun and twin-gun control modes
# to the sniper view. The strategic view of an SPG keeps the client's own panel.
SHOWN_VIEWS = ('ARCADE', 'SNIPER')


def shell_rows(order, current, next_shell, label_of):
    """The boxes of the panel, left to right: one dict with `label` and `state` for each shell.

    `order` holds (compact descriptor, shell kind) pairs in the order of the ammo bar.
    `current` is the shell in the gun or in loading, and `next_shell` is the shell that the
    player selected for the next load. The client keeps the next shell equal to the current one
    when the player selected no other shell, and then no box is yellow. A shell with no rounds
    left keeps its box, as it keeps its slot in the ammo bar.
    """
    rows = []
    for int_cd, kind in order:
        if int_cd == current:
            state = CURRENT
        elif next_shell is not None and int_cd == next_shell:
            state = NEXT
        else:
            state = OTHER
        rows.append({'label': label_of(kind), 'state': state})
    return rows
