// Tests for the end time line in the WoT Plus tooltip.
//
// Run via `zwm test premium-time`. The module starts only when a Gameface view registry is
// present, so importing it here has no side effects.

import { test, describe, afterEach } from 'node:test';
import assert from 'node:assert/strict';

import { addLine, findData, LINE_CLASS } from '../res/gui/gameface/mods/zanju_premiumtime/wotplus_tooltip.js';

// The class of the game's date line on client 2.4.2.1.
const ANCHOR_CLASS = 'Header_extendsOn_f208a15b';

class FakeNode {
    constructor(className = '') {
        this.className = className;
        this.children = [];
        this.parentNode = null;
        this.textContent = '';
    }

    appendChild(child) {
        this.children.push(child);
        child.parentNode = this;
        return child;
    }

    insertBefore(child, reference) {
        const index = reference ? this.children.indexOf(reference) : -1;
        if (index === -1) {
            return this.appendChild(child);
        }
        this.children.splice(index, 0, child);
        child.parentNode = this;
        return child;
    }

    get nextSibling() {
        const siblings = this.parentNode ? this.parentNode.children : [];
        return siblings[siblings.indexOf(this) + 1] || null;
    }

    all() {
        return this.children.reduce((found, child) => found.concat([child], child.all()), []);
    }
}

// A tooltip column with the state line, the date line if `withDate`, and the bonus list.
function makeDocument(withDate) {
    const column = new FakeNode('Header_base_column_e43fe643');
    column.appendChild(new FakeNode('Header_state_4717d7c'));
    if (withDate) {
        const date = column.appendChild(new FakeNode(ANCHOR_CLASS));
        date.textContent = 'Expires on 06/12/2026';
    }
    column.appendChild(new FakeNode('Bonuslist_30606a62'));
    return {
        column,
        createElement: () => new FakeNode(),
        querySelector(selector) {
            const part = /\[class\*="([^"]+)"\]/.exec(selector);
            const wanted = part ? part[1] : selector.replace(/^\./, '');
            return column.all().find((node) => node.className.includes(wanted)) || null;
        },
    };
}

describe('addLine', () => {
    test('puts the time directly below the date line, with its class', () => {
        const doc = makeDocument(true);
        const line = addLine(doc, '22:19:03 UTC+1');
        const classes = doc.column.children.map((child) => child.className);
        assert.equal(classes[1], ANCHOR_CLASS);
        assert.equal(classes[2], LINE_CLASS + ' ' + ANCHOR_CLASS);
        assert.equal(line.textContent, '22:19:03 UTC+1');
        assert.equal(classes[3], 'Bonuslist_30606a62');
    });

    test('adds nothing to a tooltip with no date line', () => {
        const doc = makeDocument(false);
        assert.equal(addLine(doc, '22:19:03 UTC+1'), null);
        assert.equal(doc.column.children.length, 2);
    });

    test('writes into the line that is already there', () => {
        const doc = makeDocument(true);
        addLine(doc, '22:19:03 UTC+1');
        addLine(doc, '22:19:04 UTC+1');
        const lines = doc.column.all().filter((node) => node.className.includes(LINE_CLASS));
        assert.equal(lines.length, 1);
        assert.equal(lines[0].textContent, '22:19:04 UTC+1');
    });
});

describe('findData', () => {
    afterEach(() => {
        delete globalThis.window;
    });

    test('finds the data on the child view of the mod', () => {
        const views = { 1: { model: { type: 'wot_plus_header_widget' } }, 2: { model: { zanjuPtWotPlusTooltip: { endTime: 'x' } } } };
        globalThis.window = { subViews: { ids: () => [1, 2], get: (id) => views[id] } };
        assert.deepEqual(findData(), { endTime: 'x' });
    });

    test('returns null when the child view is missing', () => {
        globalThis.window = { subViews: { ids: () => [1], get: () => ({ model: {} }) } };
        assert.equal(findData(), null);
    });
});
