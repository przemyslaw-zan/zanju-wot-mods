// Tests for the filter buttons script, run by `node --test`.
//
// The script starts only when a Gameface view registry is present, so importing it here has no
// side effects. A minimal DOM stands in for the renderer: only the calls of the tested helpers
// are implemented.

import assert from 'node:assert/strict';
import { describe, test } from 'node:test';

import {
    ACTIVE_FALLBACK,
    KEY_ATTR,
    findImageNode,
    findMainTrigger,
    findSpecialRow,
    grownHeight,
    heightInRem,
    iconStyle,
    isActiveToggle,
    layoutOf,
    pickActiveClasses,
    rentalClick,
    triggerPlan,
} from '../res/gui/gameface/mods/zanju_tankfilters/filters.js';

class FakeNode {
    constructor(className, image) {
        this.className = className || '';
        this.children = [];
        this.parentElement = null;
        this.style = { backgroundImage: image ? 'url(' + image + ')' : '' };
        this.attributes = {};
    }

    append(...children) {
        children.forEach((child) => {
            child.parentElement = this;
            this.children.push(child);
        });
        return this;
    }

    getAttribute(name) {
        return name in this.attributes ? this.attributes[name] : null;
    }

    // Only the `[class*="..."]` and `[name="..."]` forms, the ones the script uses.
    querySelectorAll(selector) {
        const byClass = /^\[class\*="([^"]+)"\]$/.exec(selector);
        const byAttribute = /^\[([a-z-]+)="([^"]+)"\]$/.exec(selector);
        const matches = (child) => {
            if (byClass) {
                return child.className.indexOf(byClass[1]) !== -1;
            }
            return Boolean(byAttribute) && child.getAttribute(byAttribute[1]) === byAttribute[2];
        };
        const found = [];
        const walk = (node) => {
            node.children.forEach((child) => {
                if (matches(child)) {
                    found.push(child);
                }
                walk(child);
            });
        };
        walk(this);
        return found;
    }
}

const ICONS = 'img://gui/maps/icons/hangar/filter/special/';

// A toggle of the client: the root, the inner divs, and the icon in the content div.
function toggle(icon, extraClass) {
    const content = new FakeNode('Toggle_content_17eff4d2').append(new FakeNode('FilterPopover_specialsIcons_5a3d8e7', icon));
    return new FakeNode('Toggle_cdf77db0 FilterPopover_toggle_747f4b53' + (extraClass ? ' ' + extraClass : '')).append(
        new FakeNode('Toggle_border_3d0d0d39'),
        content,
    );
}

function popover(outerClass, rowIcons) {
    const types = new FakeNode('FilterPopover_toggleContainer_c7079ba8 FilterPopover_toggleContainer__type_38a25c90').append(
        toggle('img://gui/maps/icons/vehicleTypes/lightTank.png'),
    );
    const specials = new FakeNode('FilterPopover_toggleContainer_c7079ba8').append(...rowIcons.map((name) => toggle(ICONS + name + '.png')));
    const content = new FakeNode('VerticalScroll_content_aa').append(types, specials);
    return { root: new FakeNode(outerClass).append(new FakeNode('FilterPopover_scroll_bce24275').append(content)), specials: specials };
}

describe('findSpecialRow', () => {
    test('finds the row of "Special" buttons in the main popup', () => {
        const main = popover('FilterPopover_popover_accae82b', ['bonus', 'premium', 'rented']);
        const doc = new FakeNode('').append(main.root);
        assert.equal(findSpecialRow(doc), main.specials);
    });

    test('skips the popup of the playlist editor', () => {
        const playlist = popover('Filter_popover_1f6b0cd2', ['bonus', 'premium']);
        const doc = new FakeNode('').append(playlist.root);
        assert.equal(findSpecialRow(doc), null);
    });

    test('takes the main popup when both are open', () => {
        const playlist = popover('Filter_popover_1f6b0cd2', ['bonus']);
        const main = popover('FilterPopover_popover_accae82b', ['favorite']);
        const doc = new FakeNode('').append(playlist.root, main.root);
        assert.equal(findSpecialRow(doc), main.specials);
    });

    test('does not take a button of the mod as a button of the client', () => {
        const ours = toggle('img://gui/maps/icons/library/currency/credits_24x24.png');
        ours.attributes[KEY_ATTR] = 'moreCredits';
        const row = new FakeNode('FilterPopover_toggleContainer_c7079ba8').append(ours);
        const doc = new FakeNode('').append(new FakeNode('FilterPopover_popover_accae82b').append(row));
        assert.equal(findSpecialRow(doc), null);
    });
});

describe('findImageNode', () => {
    test('finds the icon inside the content of a toggle', () => {
        const node = toggle(ICONS + 'rented.png');
        assert.equal(findImageNode(node).className, 'FilterPopover_specialsIcons_5a3d8e7');
    });

    test('gives null for a node with no image', () => {
        assert.equal(findImageNode(new FakeNode('x')), null);
    });
});

describe('pickActiveClasses', () => {
    test('reads the class names of a button that is on', () => {
        const tokens = [['Toggle_cdf77db0', 'Toggle_base__activated_11aa22bb', 'FilterPopover_toggle__activated_33cc44dd']];
        assert.deepEqual(pickActiveClasses(tokens), ['Toggle_base__activated_11aa22bb', 'FilterPopover_toggle__activated_33cc44dd']);
    });

    test('takes each name from any button', () => {
        const tokens = [['Toggle_base__activated_11aa22bb'], ['FilterPopover_toggle__activated_33cc44dd']];
        assert.deepEqual(pickActiveClasses(tokens), ['Toggle_base__activated_11aa22bb', 'FilterPopover_toggle__activated_33cc44dd']);
    });

    test('falls back to the names of client 2.4.2.1 when no button is on', () => {
        assert.deepEqual(pickActiveClasses([['Toggle_cdf77db0']]), ACTIVE_FALLBACK);
    });
});

describe('iconStyle', () => {
    const cropped = {
        normal: { url: 'img://a/small.png', size: [42.5, 42.5], pos: [-8.87, -9.63] },
        upscale: { url: 'img://a/upscale.png', size: [39.67, 39.67], pos: [-8, -8.3] },
    };
    const plain = { normal: { url: 'img://b/24.png' }, upscale: { url: 'img://b/48.png' } };

    test('crops an icon with a crop', () => {
        assert.deepEqual(iconStyle(cropped, false), {
            image: 'url(img://a/small.png)',
            size: '42.5rem 42.5rem',
            position: '-8.87rem -9.63rem',
        });
    });

    test('takes the upscale image when the client uses its upscale icons', () => {
        assert.equal(iconStyle(cropped, true).image, 'url(img://a/upscale.png)');
        assert.equal(iconStyle(cropped, true).position, '-8rem -8.3rem');
    });

    test('fits an icon with no crop into the box', () => {
        assert.deepEqual(iconStyle(plain, true), { image: 'url(img://b/48.png)', size: 'contain', position: 'center center' });
    });
});

describe('rentalClick', () => {
    const rental = { key: 'rental', rental: true, active: false };
    const off = new FakeNode('Toggle_cdf77db0 FilterPopover_toggle_747f4b53');
    const on = new FakeNode('Toggle_cdf77db0 Toggle_base__activated_d584e080 FilterPopover_toggle_747f4b53');

    test('turns the client rental filter on when ours turns on', () => {
        assert.equal(rentalClick(rental, off), 'turn-on-native');
    });

    test('leaves the client rental filter on when it is on', () => {
        assert.equal(isActiveToggle(on), true);
        assert.equal(rentalClick(rental, on), 'none');
    });

    test('does not touch it when ours turns off', () => {
        assert.equal(rentalClick({ key: 'rental', rental: true, active: true }, off), 'none');
    });

    test('does not touch it for another filter', () => {
        assert.equal(rentalClick({ key: 'moreCredits', rental: false, active: false }, off), 'none');
    });

    test('does nothing when the client shows no rental button', () => {
        assert.equal(rentalClick(rental, null), 'none');
    });
});

describe('findMainTrigger', () => {
    function trigger() {
        const node = new FakeNode('Toggle_cdf77db0 FilterPopover_filterTrigger_bec0927e');
        node.attributes['data-test-id'] = 'vehiclesFilter';
        return node;
    }

    test('finds the filter button of the carousel', () => {
        const main = trigger();
        const doc = new FakeNode('').append(new FakeNode('Footer_x').append(main));
        assert.equal(findMainTrigger(doc), main);
    });

    test('skips the filter button of the playlist editor', () => {
        const editor = trigger();
        const main = trigger();
        const doc = new FakeNode('').append(new FakeNode('Filter_trigger_7e59b07e').append(editor), main);
        assert.equal(findMainTrigger(doc), main);
    });

    test('gives null when only the playlist editor has one', () => {
        const doc = new FakeNode('').append(new FakeNode('Filter_trigger_7e59b07e').append(trigger()));
        assert.equal(findMainTrigger(doc), null);
    });
});

describe('triggerPlan', () => {
    const counts = { shown: 12, total: 159 };
    const on = [{ key: 'research', active: true }, { key: 'rental', active: false }];
    const off = [{ key: 'research', active: false }];

    test('shows a counter of its own when only filters of the mod are on', () => {
        assert.deepEqual(triggerPlan({ filters: on, counts: counts, paused: false }, false), {
            lit: true,
            counter: 'own',
            counts: counts,
        });
    });

    test('corrects the total of the client counter when filters of the client are on too', () => {
        assert.equal(triggerPlan({ filters: on, counts: counts, paused: false }, true).counter, 'fix-total');
    });

    test('leaves the button to the client when no filter of the mod is on', () => {
        assert.deepEqual(triggerPlan({ filters: off, counts: null, paused: false }, true), { lit: false, counter: 'none', counts: null });
    });

    test('leaves the button to the client during a pause', () => {
        assert.equal(triggerPlan({ filters: on, counts: counts, paused: true }, false).lit, false);
    });

    test('waits for the counts', () => {
        assert.equal(triggerPlan({ filters: on, counts: null, paused: false }, false).lit, false);
        assert.equal(triggerPlan(null, false).lit, false);
    });
});

describe('heightInRem', () => {
    test('reads a height in rem', () => {
        assert.equal(heightInRem('367rem', 2), 367);
    });

    test('converts a height in px with the scale', () => {
        assert.equal(heightInRem('734px', 2), 367);
    });

    test('gives null for a height that is not a number', () => {
        assert.equal(heightInRem('auto', 1), null);
    });
});

describe('grownHeight', () => {
    test('grows the scroll area by the height that it cannot show', () => {
        assert.equal(grownHeight(367, 63.2, 1), 431);
    });

    test('converts the missing px to rem with the scale', () => {
        assert.equal(grownHeight(367, 128, 2), 431);
    });

    test('keeps the height when all sections fit', () => {
        assert.equal(grownHeight(367, 0, 1), null);
        assert.equal(grownHeight(367, 0.3, 1), null);
        assert.equal(grownHeight(367, -12, 1), null);
    });

    test('keeps the height when the current height is not known', () => {
        assert.equal(grownHeight(null, 40, 1), null);
    });
});

describe('layoutOf', () => {
    test('puts the divider first and a break before each new group', () => {
        const entries = [
            { key: 'research', group: 'incomplete' },
            { key: 'upgrades', group: 'incomplete' },
            { key: 'moreCredits', group: 'other' },
            { key: 'rental', group: 'other' },
        ];
        const shape = layoutOf(entries).map((item) => (item.kind === 'button' ? item.entry.key : item.kind + (item.group ? ':' + item.group : '')));
        assert.deepEqual(shape, ['divider', 'research', 'upgrades', 'break:other', 'moreCredits', 'rental']);
    });
});
