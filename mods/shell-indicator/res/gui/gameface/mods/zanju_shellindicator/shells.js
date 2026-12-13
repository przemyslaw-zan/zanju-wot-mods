// Draws the boxes of the shell panel and measures them. panel.js starts the panel. This module
// does nothing on import, so the tests can drive it with a fake DOM.

import { el } from './helpers.js';

const STATES = ['current', 'next', 'other'];
// Half the height of the panel, in rem: a box of 22, and the margin of 5 above and below it.
const HALF_HEIGHT_REM = 16;
// The place of the centre of the panel before the first payload: the arcade default of config.py.
const DEFAULT_OFFSET_REM = -75;
const WIDTH_PROPERTY = '--zanju-si-box-width';
const MEASURING_CLASS = 'zanju-si-measuring';

function rowsOf(payload) {
    const rows = payload && payload.shells;
    return Array.isArray(rows) ? rows : [];
}

function labelsOf(payload) {
    return rowsOf(payload).map(function (row) { return String((row && row.label) || ''); });
}

function sameLabels(a, b) {
    if (!a || !b || a.length !== b.length) {
        return false;
    }
    for (let i = 0; i < a.length; i += 1) {
        if (a[i] !== b[i]) {
            return false;
        }
    }
    return true;
}

// Adds or removes one class and keeps every other class of the node.
function setClass(node, name, on) {
    const classes = String(node.className || '').split(' ').filter(function (item) {
        return item && item !== name;
    });
    if (on) {
        classes.push(name);
    }
    node.className = classes.join(' ');
}

// The class of one box. An unknown state draws as a neutral box. Each box after the first has
// the gap to its left.
function boxClass(state, index) {
    const known = STATES.indexOf(state) >= 0 ? state : 'other';
    return 'zanju-si-box zanju-si-' + known + (index > 0 ? ' zanju-si-after' : '');
}

// Draws the payload. With the same names as before, only the states change, in place, so the
// boxes keep their measured width and nothing moves. With other names, the boxes are built again.
// Returns true when they were built again, and the panel then has to be measured again.
function renderShells(node, payload, previousLabels) {
    const rows = rowsOf(payload);
    const labels = labelsOf(payload);
    if (sameLabels(labels, previousLabels) && node.children.length === rows.length) {
        for (let i = 0; i < rows.length; i += 1) {
            node.children[i].className = boxClass(rows[i] && rows[i].state, i);
        }
        return false;
    }
    while (node.firstChild) {
        node.removeChild(node.firstChild);
    }
    for (let i = 0; i < rows.length; i += 1) {
        const box = el('div', boxClass(rows[i] && rows[i].state, i));
        box.appendChild(el('div', 'zanju-si-label', labels[i]));
        node.appendChild(box);
    }
    return true;
}

// The top margin of the panel, in rem, that puts its centre `offset` rem from the centre of the
// crosshair: negative above it, positive below it. The top of the panel starts at the centre.
function marginTopRem(offset) {
    const value = typeof offset === 'number' && isFinite(offset) ? offset : DEFAULT_OFFSET_REM;
    return value - HALF_HEIGHT_REM;
}

// Lets each box take the width of its name in the bold face. Call it, wait for a layout, then
// call fitWidths.
function startMeasure(node) {
    setClass(node, MEASURING_CLASS, true);
}

// Gives every box the width of the widest one, as the client's panel does, and ends the
// measurement. Returns that width in pixels, or 0 with no boxes.
function fitWidths(node) {
    let widest = 0;
    for (let i = 0; i < node.children.length; i += 1) {
        widest = Math.max(widest, Math.ceil(node.children[i].getBoundingClientRect().width));
    }
    if (widest > 0) {
        node.style.setProperty(WIDTH_PROPERTY, widest + 'px');
    }
    setClass(node, MEASURING_CLASS, false);
    return widest;
}

// The size of the panel in pixels: the boxes, with the margin of the panel on each side. The
// renderer cannot size a box from its content, so the boxes decide, measured from the panel's
// own top left corner.
function panelSize(node) {
    const count = node.children.length;
    if (!count) {
        return null;
    }
    const origin = node.getBoundingClientRect();
    const first = node.children[0].getBoundingClientRect();
    const last = node.children[count - 1].getBoundingClientRect();
    const marginX = first.left - origin.left;
    const marginY = first.top - origin.top;
    const width = Math.ceil(last.right - origin.left + marginX);
    const height = Math.ceil(first.bottom - origin.top + marginY);
    if (!(width > 0 && height > 0)) {
        return null;
    }
    return { width: width, height: height };
}

export { boxClass, fitWidths, labelsOf, marginTopRem, panelSize, renderShells, sameLabels, setClass, startMeasure };
