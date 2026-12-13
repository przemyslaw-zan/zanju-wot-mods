// Tests for the boxes of the shell panel, run by `node --test`.
//
// shells.js does nothing on import, so importing it here has no side effects. A minimal DOM stands in for the renderer: only the
// calls that shells.js makes are implemented.

import assert from 'node:assert/strict';
import test from 'node:test';

class FakeNode {
    constructor(tag) {
        this.tagName = tag;
        this.className = '';
        this.children = [];
        this.style = {
            setProperty(name, value) {
                this[name] = value;
            },
        };
        this._text = '';
        this._rect = null;
    }

    get firstChild() {
        return this.children[0] || null;
    }

    get textContent() {
        return this._text || this.children.map((child) => child.textContent).join('');
    }

    set textContent(value) {
        this._text = value;
        this.children = [];
    }

    appendChild(child) {
        this.children.push(child);
        return child;
    }

    removeChild(child) {
        this.children = this.children.filter((node) => node !== child);
    }

    getBoundingClientRect() {
        return this._rect || { left: 0, top: 0, right: 0, bottom: 0, width: 0, height: 0 };
    }
}

globalThis.document = {
    createElement(tag) {
        return new FakeNode(tag);
    },
};

const { boxClass, fitWidths, labelsOf, marginTopRem, panelSize, renderShells, sameLabels, setClass, startMeasure } =
    await import('../res/gui/gameface/mods/zanju_shellindicator/shells.js');

function payload(rows) {
    return { shells: rows.map(([label, state]) => ({ label: label, state: state })) };
}

function classes(node) {
    return node.className.split(' ').filter(Boolean);
}

test('one box for each shell, in the order of the payload, with its name', () => {
    const node = new FakeNode('div');
    const rebuilt = renderShells(node, payload([['AP', 'current'], ['APCR', 'next'], ['HE', 'other']]), null);
    assert.equal(rebuilt, true);
    assert.deepEqual(node.children.map((box) => box.textContent), ['AP', 'APCR', 'HE']);
    assert.deepEqual(classes(node.children[0]), ['zanju-si-box', 'zanju-si-current']);
    assert.deepEqual(classes(node.children[1]), ['zanju-si-box', 'zanju-si-next', 'zanju-si-after']);
    assert.deepEqual(classes(node.children[2]), ['zanju-si-box', 'zanju-si-other', 'zanju-si-after']);
});

test('two shells with the same name keep a box each', () => {
    const node = new FakeNode('div');
    renderShells(node, payload([['HE', 'current'], ['HE', 'other'], ['AP', 'other']]), null);
    assert.deepEqual(node.children.map((box) => box.textContent), ['HE', 'HE', 'AP']);
});

test('a new current shell changes the states in place, so the measured boxes stay', () => {
    const node = new FakeNode('div');
    const first = payload([['AP', 'current'], ['HEAT', 'other']]);
    renderShells(node, first, null);
    const boxes = node.children.slice();
    const rebuilt = renderShells(node, payload([['AP', 'other'], ['HEAT', 'current']]), labelsOf(first));
    assert.equal(rebuilt, false);
    assert.equal(node.children[0], boxes[0]);
    assert.equal(node.children[1], boxes[1]);
    assert.deepEqual(classes(node.children[0]), ['zanju-si-box', 'zanju-si-other']);
    assert.deepEqual(classes(node.children[1]), ['zanju-si-box', 'zanju-si-current', 'zanju-si-after']);
});

test('other shell types build the boxes again', () => {
    const node = new FakeNode('div');
    const first = payload([['AP', 'current'], ['HE', 'other']]);
    renderShells(node, first, null);
    const rebuilt = renderShells(node, payload([['AP', 'current'], ['HE', 'other'], ['HEAT', 'other']]),
        labelsOf(first));
    assert.equal(rebuilt, true);
    assert.equal(node.children.length, 3);
});

test('an unknown state draws a neutral box', () => {
    assert.equal(boxClass('loading', 0), 'zanju-si-box zanju-si-other');
    assert.equal(boxClass(undefined, 2), 'zanju-si-box zanju-si-other zanju-si-after');
});

test('a payload with no shells draws no box and has no size', () => {
    const node = new FakeNode('div');
    renderShells(node, payload([['AP', 'current']]), null);
    renderShells(node, {}, ['AP']);
    assert.equal(node.children.length, 0);
    assert.equal(panelSize(node), null);
});

test('labels compare by value and length', () => {
    assert.equal(sameLabels(['AP', 'HE'], ['AP', 'HE']), true);
    assert.equal(sameLabels(['AP', 'HE'], ['HE', 'AP']), false);
    assert.equal(sameLabels(['AP'], ['AP', 'HE']), false);
    assert.equal(sameLabels(['AP'], null), false);
});

test('every box takes the width of the widest one, and the measurement ends', () => {
    const node = new FakeNode('div');
    renderShells(node, payload([['AP', 'current'], ['APCR', 'other']]), null);
    startMeasure(node);
    assert.ok(classes(node).includes('zanju-si-measuring'));
    node.children[0]._rect = { width: 35 };
    node.children[1]._rect = { width: 44.2 };
    assert.equal(fitWidths(node), 45);
    assert.equal(node.style['--zanju-si-box-width'], '45px');
    assert.ok(!classes(node).includes('zanju-si-measuring'));
});

test('the size is the boxes with the margin of the panel on each side, wherever the panel is', () => {
    const node = new FakeNode('div');
    renderShells(node, payload([['AP', 'current'], ['HE', 'other'], ['HEAT', 'next']]), null);
    // The panel as the renderer lays it out before the script sets its width: as wide as the
    // document, with its top left corner at the crosshair.
    node._rect = { left: 960, top: 260, right: 1920, bottom: 292 };
    node.children[0]._rect = { left: 965, top: 265, right: 1010, bottom: 287 };
    node.children[1]._rect = { left: 1027, top: 265, right: 1072, bottom: 287 };
    node.children[2]._rect = { left: 1089, top: 265, right: 1134.4, bottom: 287 };
    assert.deepEqual(panelSize(node), { width: 180, height: 32 });
});

test('the top margin puts the centre of the panel at the offset from the crosshair centre', () => {
    // The panel is 32rem high, so its centre is 16rem below its top.
    assert.equal(marginTopRem(-80), -96);
    assert.equal(marginTopRem(160), 144);
    assert.equal(marginTopRem(0), -16);
});

test('with no offset yet, the panel stands at the arcade default', () => {
    assert.equal(marginTopRem(undefined), -91);
    assert.equal(marginTopRem(null), -91);
    assert.equal(marginTopRem(NaN), -91);
});

test('setClass adds and removes one class and keeps the others', () => {
    const node = new FakeNode('div');
    node.className = 'zanju-si-panel';
    setClass(node, 'zanju-si-shown', true);
    setClass(node, 'zanju-si-shown', true);
    assert.deepEqual(classes(node), ['zanju-si-panel', 'zanju-si-shown']);
    setClass(node, 'zanju-si-shown', false);
    assert.deepEqual(classes(node), ['zanju-si-panel']);
});
