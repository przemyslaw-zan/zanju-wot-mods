// Zanju Premium Time: the end time of day in the WoT Plus tooltip of the lobby header.
//
// net.openwg.gameface loads this script into the tooltips document, from a child view that
// src/zanju_pt/gameface/wot_plus_tooltip.py adds to the WoT Plus tooltip. The game's line
// "Extends on <date>" or "Expires on <date>" has no time of day. This script adds a line with
// the time, such as "22:19:03 UTC+1", directly below it, with the class of that line, so that
// the two lines look the same.
//
// A line with the date and the time does not fit. The width of the window comes from the game's
// layout, and the window cuts off a long line at its right edge. The height is not a problem: on
// client 2.4.2.1, this script ran before the window got its size, so the window grew to fit the
// line. If the window already has a size when the line goes in, the script writes a log line,
// because the window can then cut off its last line.

import { createLog, unwrap } from './helpers.js';

const log = createLog('zanju.premiumtime');
const DATA_PROPERTY = 'zanjuPtWotPlusTooltip';
const LINE_CLASS = 'zanju-pt-wotplus-time';
// The game's line with the date. Its class is `Header_extendsOn_<hash>`, for both texts.
const ANCHOR_SELECTOR = '[class*="extendsOn"]';
const WAIT_STEP_MS = 50;
const WAIT_LIMIT_MS = 2000;

function findData() {
    const views = window.subViews;
    const ids = views.ids();
    for (let i = 0; i < ids.length; i += 1) {
        const view = views.get(ids[i]);
        if (view && view.model && view.model[DATA_PROPERTY]) {
            return view.model[DATA_PROPERTY];
        }
    }
    return null;
}

function windowWidth() {
    try {
        return viewEnv.getViewSizePx().width;
    } catch (e) {
        return 0;
    }
}

// Put the time line below the game's date line. Returns the line, or null when the tooltip has
// no date line. A second call writes the text into the line that is already there.
function addLine(doc, text) {
    const anchor = doc.querySelector(ANCHOR_SELECTOR);
    if (!anchor || !anchor.parentNode) {
        return null;
    }
    let line = doc.querySelector('.' + LINE_CLASS);
    if (!line) {
        line = doc.createElement('div');
        line.className = LINE_CLASS + ' ' + anchor.className;
        anchor.parentNode.insertBefore(line, anchor.nextSibling);
    }
    line.textContent = text;
    return line;
}

function run(text) {
    const sized = windowWidth() > 0;
    if (!addLine(document, text)) {
        return;
    }
    if (sized) {
        log('WoT Plus tooltip: the window had its size before the end time line went in, '
            + 'so the window can cut off its last line');
    }
}

// React can render the tooltip after this script starts, so wait for the date line.
function waitForAnchor(text, waited) {
    if (document.querySelector(ANCHOR_SELECTOR) || waited >= WAIT_LIMIT_MS) {
        run(text);
        return;
    }
    setTimeout(function () { waitForAnchor(text, waited + WAIT_STEP_MS); }, WAIT_STEP_MS);
}

function start() {
    const data = findData();
    const text = data ? String(unwrap(data.endTime) || '') : '';
    if (text) {
        waitForAnchor(text, 0);
    }
}

// Auto-start only inside the game document, so that the tests can import this module.
if (typeof window !== 'undefined' && window.subViews) {
    start();
}

export { addLine, findData, LINE_CLASS };
