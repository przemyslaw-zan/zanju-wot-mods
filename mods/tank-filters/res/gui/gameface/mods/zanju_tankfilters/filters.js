// Puts the buttons of Zanju's Tank Filters into the "Special" section of the carousel filter popup.
//
// The popup belongs to the garage's own React tree. The script adds a divider and one button for
// each filter at the end of the row of "Special" buttons, and it adds them again each time the
// popup opens. Each button is a copy of a button of the client, so it gets the client's own
// structure and class names. The class names change when WG builds the UI again, so the script
// reads them from the page and never writes them itself.
//
// Python owns the state. The script shows the state that it gets in the data model
// `zanjuTfFilters`, and it sends each click back as a command. See widget.py and carousel.py.
//
// Two rules for "Rental vehicles only" live here, because only the page has the client's own
// "Rental vehicles" button: a click on ours turns that button on first, and ours hides when the
// client does not show that button.
//
// The script also corrects the filter button of the carousel and the counter at the top of the
// popup. The client lights the button, and shows "shown / total" on it, only for its own filters.
// It also counts only the vehicles that it gets, which are the ones that pass the filters of the
// mod. Thus while a filter of the mod is on, the script lights the button, writes the real total
// from Python, and shows a counter of its own when the client shows none.

import { createLog, parseJson, unwrap } from './helpers.js';
import { createBridge, invokeCommand } from './model_bridge.js';

const TAG = 'zanju.tankfilters';
const DATA_PROPERTY = 'zanjuTfFilters';
const FLAG_PREFIX = 'zanjuTf';
const KEY_ATTR = 'data-ztf-key';
const BREAK_ATTR = 'data-ztf-break';
const DIVIDER_CLASS = 'ztf-divider';
const BREAK_CLASS = 'ztf-break';

// Class name prefixes of the client. Each one is followed by a hash that changes between builds.
const MAIN_POPOVER = 'FilterPopover_popover_';
const TOGGLE = 'FilterPopover_toggle_';
const RESET_ICON = 'FilterPopover_resetIcon_';
const SCROLL = 'FilterPopover_scroll_';
const SCROLL_CONTENT = 'VerticalScroll_content_';
// The URL of each icon of the "Special" row has this part. The URL of an upscale icon ends in
// "_upscale".
const SPECIAL_ICON = '/filter/special/';
const RENTED_ICON = '/filter/special/rented';
// The two class names that the client adds to a button that is on. The script reads them from a
// button that is on. These names of client 2.4.2.1 are the fallback for a page with no such button.
const ACTIVE_PATTERNS = [/^Toggle_base__activated_\w+$/, /^FilterPopover_toggle__activated_\w+$/];
const ACTIVE_FALLBACK = ['Toggle_base__activated_d584e080', 'FilterPopover_toggle__activated_19a04a6d'];

// The filter button of the carousel. The playlist editor has a filter button with the same test ID,
// inside a wrapper with this class prefix.
const TRIGGER_TEST_ID = 'vehiclesFilter';
const EDITOR_TRIGGER = 'Filter_trigger_';
const TRIGGER_CONTENT = 'FilterPopover_triggerContent_';
// The number of shown vehicles in the counter at the top of the popup. The total is the text node
// after it.
const CURRENT_VALUE = 'FilterPopover_currentValue_';
// The parts of the counter on the filter button: the prefix of each class name, and its name on
// client 2.4.2.1 as the fallback. The script reads the name from the page when the client shows its
// own counter.
const COUNTER_CLASSES = {
    lit: ['FilterPopover_filterTrigger__activeFilter_', 'FilterPopover_filterTrigger__activeFilter_b08c0419'],
    counter: ['FilterPopover_activeFilterContent_', 'FilterPopover_activeFilterContent_3dc1bcaa'],
    slash: ['FilterPopover_slash_', 'FilterPopover_slash_5ea5aa2b'],
    total: ['FilterPopover_total_', 'FilterPopover_total_edd4808d'],
    reset: [RESET_ICON, 'FilterPopover_resetIcon_20987c04'],
};
// The image of the client's own reset button on the filter button.
const RESET_IMAGE = 'img://gui/maps/icons/ui_kit/close_button/icon_small.png';
const COUNTER_ATTR = 'data-ztf-counter';
const LIT_ATTR = 'data-ztf-lit';
const HIDDEN_ATTR = 'data-ztf-hidden';

const log = createLog(TAG);

// ---------------------------------------------------------------------------------------------
// Helpers without state. The tests import these.
// ---------------------------------------------------------------------------------------------

function classTokens(node) {
    const name = node && typeof node.className === 'string' ? node.className : '';
    return name.split(/\s+/).filter(Boolean);
}

function hasClassPrefix(node, prefix) {
    return classTokens(node).some((token) => token.indexOf(prefix) === 0);
}

function closestWithPrefix(node, prefix) {
    let current = node;
    while (current) {
        if (hasClassPrefix(current, prefix)) {
            return current;
        }
        current = current.parentElement || null;
    }
    return null;
}

function childrenOf(node) {
    return node && node.children ? Array.prototype.slice.call(node.children) : [];
}

// The first node in the tree of `node` that has a background image, or null.
function findImageNode(node) {
    if (!node) {
        return null;
    }
    const image = node.style && node.style.backgroundImage;
    if (image && image.indexOf('url') !== -1) {
        return node;
    }
    const kids = childrenOf(node);
    for (let i = 0; i < kids.length; i += 1) {
        const found = findImageNode(kids[i]);
        if (found) {
            return found;
        }
    }
    return null;
}

function imageUrl(node) {
    const image = findImageNode(node);
    return image ? String(image.style.backgroundImage) : '';
}

function isOurs(node) {
    return Boolean(node && node.getAttribute && node.getAttribute(KEY_ATTR));
}

function isActiveToggle(node) {
    return classTokens(node).some((token) => token.indexOf('__activated') !== -1);
}

// The class names that turn a button on: one for each pattern, from the token lists of buttons
// that are on, or else from the fallback.
function pickActiveClasses(tokenLists) {
    return ACTIVE_PATTERNS.map((pattern, index) => {
        for (let i = 0; i < tokenLists.length; i += 1) {
            const match = tokenLists[i].find((token) => pattern.test(token));
            if (match) {
                return match;
            }
        }
        return ACTIVE_FALLBACK[index];
    });
}

// The background style of an icon of the mod: the upscale image when the client uses its upscale
// icons, and the crop of the image when it has one.
function iconStyle(icon, upscale) {
    const spec = (upscale && icon.upscale) || icon.normal;
    if (spec.size && spec.pos) {
        return {
            image: 'url(' + spec.url + ')',
            size: spec.size[0] + 'rem ' + spec.size[1] + 'rem',
            position: spec.pos[0] + 'rem ' + spec.pos[1] + 'rem',
        };
    }
    return { image: 'url(' + spec.url + ')', size: 'contain', position: 'center center' };
}

// The client's own buttons in the "Special" row of the main filter popup, or null. The filter
// popup of the playlist editor has a "Special" row too, but its outer class is different.
function findSpecialRow(doc) {
    const popovers = doc.querySelectorAll('[class*="' + MAIN_POPOVER + '"]');
    for (let p = 0; p < popovers.length; p += 1) {
        if (!hasClassPrefix(popovers[p], MAIN_POPOVER)) {
            continue;
        }
        const toggles = popovers[p].querySelectorAll('[class*="' + TOGGLE + '"]');
        for (let t = 0; t < toggles.length; t += 1) {
            if (!isOurs(toggles[t]) && imageUrl(toggles[t]).indexOf(SPECIAL_ICON) !== -1) {
                return toggles[t].parentElement || null;
            }
        }
    }
    return null;
}

function nativeToggles(row) {
    return childrenOf(row).filter((node) => !isOurs(node) && hasClassPrefix(node, TOGGLE));
}

// What a click on a button of the mod does to the client's own "Rental vehicles" button.
function rentalClick(entry, nativeRented) {
    if (!entry.rental || entry.active || !nativeRented) {
        return 'none';
    }
    return isActiveToggle(nativeRented) ? 'none' : 'turn-on-native';
}

// The filter button of the carousel, or null. The one of the playlist editor is skipped.
function findMainTrigger(doc) {
    const nodes = doc.querySelectorAll('[data-test-id="' + TRIGGER_TEST_ID + '"]');
    for (let i = 0; i < nodes.length; i += 1) {
        if (!closestWithPrefix(nodes[i].parentElement, EDITOR_TRIGGER)) {
            return nodes[i];
        }
    }
    return null;
}

// What the script does to the filter button. `nativeCounter` is true when the client shows its
// own "shown / total" on the button, which it does only for its own filters.
function triggerPlan(state, nativeCounter) {
    const counts = state && state.counts;
    const ours = Boolean(counts && !state.paused && (state.filters || []).some((entry) => entry.active));
    if (!ours) {
        return { lit: false, counter: 'none', counts: null };
    }
    return { lit: true, counter: nativeCounter ? 'fix-total' : 'own', counts: counts };
}

// The CSS height of a node in rem, from its computed value. Gameface can give a computed size in
// rem or in px. `scale` is the number of px in one rem.
function heightInRem(value, scale) {
    const number = parseFloat(value);
    if (!(number >= 0) || !(scale > 0)) {
        return null;
    }
    return /px$/.test(String(value).trim()) ? number / scale : number;
}

// The new height in rem of the scroll area of the popup, or null for no change. `missingPx` is
// the height of the sections that the area cannot show.
function grownHeight(currentRem, missingPx, scale) {
    if (currentRem === null || !(missingPx > 0.5) || !(scale > 0)) {
        return null;
    }
    return Math.ceil(currentRem + missingPx / scale);
}

// The nodes that the script puts at the end of the row, in order: the divider, then the buttons.
// A group that is not the first starts with a break, which puts it on a new line.
function layoutOf(entries) {
    const items = [{ kind: 'divider' }];
    let group = null;
    entries.forEach((entry) => {
        if (group !== null && entry.group !== group) {
            items.push({ kind: 'break', group: entry.group });
        }
        group = entry.group;
        items.push({ kind: 'button', entry: entry });
    });
    return items;
}

// ---------------------------------------------------------------------------------------------
// The page.
// ---------------------------------------------------------------------------------------------

const view = {
    bridge: null,
    raw: null,
    state: null,
    hovered: null,
    scheduled: false,
    // The key of the rental filter that the script asked Python to turn off. One request for each
    // change of the state is enough.
    dropSent: null,
    // The class names of the parts of the counter, read from the client's own counter.
    classes: {},
    // True while the filter button or the counter at the top of the popup has a change of ours.
    touched: false,
};

function dataModel() {
    return view.bridge ? view.bridge.find() : null;
}

function readState() {
    const model = dataModel();
    if (!model) {
        return;
    }
    view.bridge.follow();
    const raw = unwrap(model.state);
    if (raw === view.raw) {
        return;
    }
    view.raw = raw;
    view.dropSent = null;
    view.state = parseJson(raw, 'filter state', log);
}

function entryFor(key) {
    const filters = view.state && view.state.filters;
    return (filters || []).find((entry) => entry.key === key) || null;
}

function playSound(name) {
    try {
        const promise = engine.call('PlaySound', name);
        if (promise && typeof promise.catch === 'function') {
            promise.catch(() => {});
        }
    } catch (e) {
        // A missing sound is no fault.
    }
}

// The client's simple tooltip, the same view event that the client's own buttons send.
function sendTooltip(on, header, body) {
    try {
        const tooltips = R.views.common.tooltip_window;
        const event = {
            __Type: 'GFViewEventProxy',
            type: 1,
            contentID: tooltips.simple_tooltip_content.SimpleTooltipContent('resId'),
            decoratorID: tooltips.tooltip_window.TooltipWindow('resId'),
            targetID: 0,
            on: on,
        };
        if (on) {
            event.isMouseEvent = true;
            event.arguments = [
                { __Type: 'GFValueProxy', name: 'header', string: header || '' },
                { __Type: 'GFValueProxy', name: 'body', string: body || '' },
            ];
        }
        viewEnv.handleViewEvent(event);
    } catch (e) {
        log('could not show the tooltip (' + e + ')');
    }
}

function clickNative(node) {
    try {
        node.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true }));
        return;
    } catch (e) {
        log('could not send a click event, trying click() (' + e + ')');
    }
    try {
        node.click();
    } catch (e) {
        log('could not click the Rental vehicles button (' + e + ')');
    }
}

function onButtonClick(button) {
    const key = button.getAttribute(KEY_ATTR);
    const entry = entryFor(key);
    if (!entry) {
        return;
    }
    playSound('play');
    const row = button.parentElement;
    const rented = row ? nativeToggles(row).find((node) => imageUrl(node).indexOf(RENTED_ICON) !== -1) : null;
    if (rentalClick(entry, rented) === 'turn-on-native') {
        // Before the command: the client then saves its filters with "Rental vehicles" on, and
        // Python does not turn ours off again.
        clickNative(rented);
    }
    invokeCommand(dataModel(), 'onToggle', { key: key }, log);
}

function onButtonEnter(button) {
    const entry = entryFor(button.getAttribute(KEY_ATTR));
    if (!entry) {
        return;
    }
    view.hovered = button;
    playSound('highlight');
    sendTooltip(true, entry.title, entry.body);
}

function onButtonLeave() {
    view.hovered = null;
    sendTooltip(false);
}

function setClass(node, name, on) {
    const tokens = classTokens(node);
    const has = tokens.indexOf(name) !== -1;
    if (on && !has) {
        node.className = tokens.concat([name]).join(' ');
    } else if (!on && has) {
        node.className = tokens.filter((token) => token !== name).join(' ');
    }
}

function makeButton(doc, template, entry) {
    const button = template.cloneNode(true);
    button.className = classTokens(button).filter((token) => token.indexOf('__activated') === -1).join(' ');
    button.removeAttribute('data-test-id');
    button.setAttribute(KEY_ATTR, entry.key);
    button.addEventListener('click', () => onButtonClick(button));
    button.addEventListener('mouseenter', () => onButtonEnter(button));
    button.addEventListener('mouseleave', () => onButtonLeave());
    return button;
}

function updateButton(button, entry, activeClasses, upscale, visible) {
    activeClasses.forEach((name) => setClass(button, name, entry.active));
    const hidden = visible ? '' : 'none';
    if (button.style.display !== hidden) {
        button.style.display = hidden;
    }
    const image = findImageNode(button);
    if (!image) {
        return;
    }
    const style = iconStyle(entry.icon, upscale);
    if (image.style.backgroundImage !== style.image) {
        image.style.backgroundImage = style.image;
    }
    if (image.style.backgroundSize !== style.size) {
        image.style.backgroundSize = style.size;
    }
    if (image.style.backgroundPosition !== style.position) {
        image.style.backgroundPosition = style.position;
    }
    if (image.style.backgroundRepeat !== 'no-repeat') {
        image.style.backgroundRepeat = 'no-repeat';
    }
}

function findOrMakeBreak(doc, row, group) {
    const existing = childrenOf(row).find((node) => node.getAttribute && node.getAttribute(BREAK_ATTR) === group);
    if (existing) {
        return existing;
    }
    const node = doc.createElement('div');
    node.className = BREAK_CLASS;
    node.setAttribute(BREAK_ATTR, group);
    return node;
}

function ensureOrder(row, nodes) {
    const tail = childrenOf(row).slice(-nodes.length);
    const inPlace = tail.length === nodes.length && nodes.every((node, index) => tail[index] === node);
    if (!inPlace) {
        // appendChild moves a node that is already in the row. React adds a late button of its
        // own, such as the one of the Battle Pass, at the end, so this puts ours after it again.
        nodes.forEach((node) => row.appendChild(node));
    }
}

function remScale() {
    try {
        const scale = viewEnv.remToPx(1);
        return scale > 0 ? scale : 1;
    } catch (e) {
        return 1;
    }
}

// The scroll component of the client has an outer node with the fixed height of the area. The
// content node inside it has `height: 100%` and hides what does not fit. Thus the box of the
// content node is only as high as the area, and its scrollHeight is the height of all sections.
// The script makes the outer node higher by the difference. The component watches the size of
// its area, so it then hides its scrollbar.
function growScroll(row) {
    const scroll = closestWithPrefix(row, SCROLL);
    const content = closestWithPrefix(row, SCROLL_CONTENT);
    if (!scroll || !content || content === scroll || typeof window.getComputedStyle !== 'function') {
        return;
    }
    const scale = remScale();
    const current = heightInRem(window.getComputedStyle(scroll).height, scale);
    const height = grownHeight(current, content.scrollHeight - content.offsetHeight, scale);
    if (height !== null) {
        scroll.style.height = height + 'rem';
    }
}

// True for the filter button that the script lit, and for each part of the counter of the script.
// The client's own counter inside a button that the script lit is not ours.
function isOurNode(node) {
    if (node && node.getAttribute && node.getAttribute(LIT_ATTR) !== null) {
        return true;
    }
    let current = node;
    while (current) {
        if (current.getAttribute && current.getAttribute(COUNTER_ATTR) !== null) {
            return true;
        }
        current = current.parentElement || null;
    }
    return false;
}

// The class name of one part of the counter: from a part of the client's own counter, or else the
// fallback. Only a name that the client wrote is kept, because the fallback can be out of date.
function counterClass(doc, part) {
    if (view.classes[part]) {
        return view.classes[part];
    }
    const prefix = COUNTER_CLASSES[part][0];
    const nodes = doc.querySelectorAll('[class*="' + prefix + '"]');
    for (let i = 0; i < nodes.length; i += 1) {
        if (isOurNode(nodes[i])) {
            continue;
        }
        const token = classTokens(nodes[i]).find((name) => name.indexOf(prefix) === 0);
        if (token) {
            view.classes[part] = token;
            return token;
        }
    }
    return COUNTER_CLASSES[part][1];
}

// Sets the text of a node. A text node of React keeps its identity, so that React can write its
// own value again later.
function setText(node, text) {
    if (!node) {
        return;
    }
    const first = node.firstChild;
    if (first && first.nodeType === 3) {
        if (first.nodeValue !== text) {
            first.nodeValue = text;
        }
    } else if (node.textContent !== text) {
        node.textContent = text;
    }
}

function makeCounter(doc) {
    const counter = doc.createElement('div');
    counter.className = counterClass(doc, 'counter');
    counter.setAttribute(COUNTER_ATTR, '1');
    const slash = doc.createElement('span');
    slash.className = counterClass(doc, 'slash');
    slash.textContent = '/';
    const total = doc.createElement('span');
    total.className = counterClass(doc, 'total');
    const reset = doc.createElement('div');
    reset.className = counterClass(doc, 'reset');
    reset.style.backgroundImage = 'url(' + RESET_IMAGE + ')';
    reset.style.backgroundSize = 'contain';
    reset.style.backgroundRepeat = 'no-repeat';
    reset.addEventListener('click', (event) => {
        // onDocumentClick saw this click first and sent the reset. The click must not reach the
        // button below, because a click on the button opens the popup.
        playSound('play');
        event.stopPropagation();
    });
    [doc.createElement('span'), slash, total, reset].forEach((node) => counter.appendChild(node));
    return counter;
}

function showHidden(content) {
    childrenOf(content).forEach((node) => {
        const display = node.getAttribute ? node.getAttribute(HIDDEN_ATTR) : null;
        if (display !== null) {
            node.style.display = display;
            node.removeAttribute(HIDDEN_ATTR);
        }
    });
}

function updateTrigger(doc) {
    if (!view.touched && !triggerPlan(view.state, false).lit) {
        // Nothing of ours is on the button, and nothing must be. The page changes often, so this
        // skips the search for the button.
        return;
    }
    const trigger = findMainTrigger(doc);
    const content = trigger ? childrenOf(trigger).find((node) => hasClassPrefix(node, TRIGGER_CONTENT)) : null;
    if (!content) {
        return;
    }
    let own = childrenOf(content).find((node) => node.getAttribute && node.getAttribute(COUNTER_ATTR) !== null);
    const native = childrenOf(content).find((node) => node !== own && hasClassPrefix(node, COUNTER_CLASSES.counter[0]));
    const plan = triggerPlan(view.state, Boolean(native));
    view.touched = plan.lit;

    const lit = counterClass(doc, 'lit');
    if (plan.lit) {
        setClass(trigger, lit, true);
        if (trigger.getAttribute(LIT_ATTR) === null) {
            trigger.setAttribute(LIT_ATTR, '1');
        }
    } else if (trigger.getAttribute(LIT_ATTR) !== null) {
        trigger.removeAttribute(LIT_ATTR);
        if (!native) {
            // The client lights the button itself while it shows its own counter.
            setClass(trigger, lit, false);
        }
    }

    if (plan.counter === 'own') {
        if (!own) {
            own = makeCounter(doc);
            content.appendChild(own);
        }
        const parts = childrenOf(own);
        setText(parts[0], String(plan.counts.shown));
        setText(parts[2], String(plan.counts.total));
        childrenOf(content).forEach((node) => {
            if (node !== own && node.getAttribute && node.getAttribute(HIDDEN_ATTR) === null) {
                // The filter icon of the client, which it shows when its own filters are off.
                node.setAttribute(HIDDEN_ATTR, node.style.display || '');
                node.style.display = 'none';
            }
        });
        return;
    }
    if (own) {
        content.removeChild(own);
    }
    showHidden(content);
    if (plan.counter === 'fix-total') {
        setText(childrenOf(native).find((node) => hasClassPrefix(node, COUNTER_CLASSES.total[0])), String(plan.counts.total));
    }
}

// The counter at the top of the popup: "Displayed vehicles: shown / total".
function updateHeader(doc) {
    const plan = triggerPlan(view.state, true);
    if (!plan.lit) {
        return;
    }
    const popovers = doc.querySelectorAll('[class*="' + MAIN_POPOVER + '"]');
    for (let p = 0; p < popovers.length; p += 1) {
        if (!hasClassPrefix(popovers[p], MAIN_POPOVER)) {
            continue;
        }
        const current = popovers[p].querySelectorAll('[class*="' + CURRENT_VALUE + '"]')[0];
        const total = current && current.parentElement ? current.parentElement.lastChild : null;
        if (total && total.nodeType === 3 && total.nodeValue !== String(plan.counts.total)) {
            total.nodeValue = String(plan.counts.total);
        }
    }
}

function render(doc) {
    const filters = view.state && view.state.filters;
    if (!filters || !filters.length) {
        return;
    }
    const row = findSpecialRow(doc);
    if (!row) {
        return;
    }
    const natives = nativeToggles(row);
    const template = natives.find((node) => findImageNode(node));
    if (!template) {
        return;
    }
    const upscale = imageUrl(template).indexOf('_upscale') !== -1;
    const rented = natives.find((node) => imageUrl(node).indexOf(RENTED_ICON) !== -1) || null;
    const activeNodes = doc.querySelectorAll('[class*="__activated_"]');
    const activeClasses = pickActiveClasses(Array.prototype.map.call(activeNodes, classTokens));

    let divider = childrenOf(row).find((node) => hasClassPrefix(node, DIVIDER_CLASS));
    if (!divider) {
        divider = doc.createElement('div');
        divider.className = DIVIDER_CLASS;
    }
    const margin = typeof window.getComputedStyle === 'function' ? window.getComputedStyle(template).marginLeft : '';
    if (margin && divider.style.marginLeft !== margin) {
        divider.style.marginLeft = margin;
    }
    const nodes = layoutOf(filters).map((item) => {
        if (item.kind === 'divider') {
            return divider;
        }
        if (item.kind === 'break') {
            return findOrMakeBreak(doc, row, item.group);
        }
        const entry = item.entry;
        const existing = childrenOf(row).find((node) => node.getAttribute && node.getAttribute(KEY_ATTR) === entry.key);
        const button = existing || makeButton(doc, template, entry);
        updateButton(button, entry, activeClasses, upscale, !entry.rental || Boolean(rented));
        return button;
    });
    ensureOrder(row, nodes);
    growScroll(row);

    const rental = filters.find((entry) => entry.rental);
    if (rental && rental.active && !rented && view.dropSent !== view.raw) {
        // A rental filter with no rental vehicles left would empty the carousel.
        view.dropSent = view.raw;
        invokeCommand(dataModel(), 'onToggle', { key: rental.key }, log);
    }
}

function refresh() {
    view.scheduled = false;
    try {
        readState();
        render(document);
        updateTrigger(document);
        updateHeader(document);
        if (view.hovered && !document.body.contains(view.hovered)) {
            // The popup closed under the pointer.
            onButtonLeave();
        }
        if (view.bridge) {
            view.bridge.setPollRate(view.bridge.pushSeen() ? 2000 : 250);
        }
    } catch (e) {
        log('refresh failed (' + e + ')');
    }
}

// The garage changes its page often. One refresh for each burst of changes is enough, and a
// short delay lets React finish the popup before the script reads it.
const REFRESH_DELAY_MS = 50;

function schedule() {
    if (!view.scheduled) {
        view.scheduled = true;
        setTimeout(refresh, REFRESH_DELAY_MS);
    }
}

// The filter button and the counter at the top of the popup follow each change at once, with no
// delay. React draws its own icon or counter on the button in the same frame as the change of its
// filters, and the observer runs after React writes the page but before the frame shows. With the
// delay of a refresh, the frame between would show the wrong icon or counter.
function onPageChange() {
    try {
        readState();
        updateTrigger(document);
        updateHeader(document);
    } catch (e) {
        log('counter update failed (' + e + ')');
    }
    schedule();
}

function onDocumentClick(event) {
    // The reset button of the filter button. The client resets its own filters in the page and
    // does not tell Python, so the script tells Python to reset the filters of the mod.
    if (!closestWithPrefix(event.target, RESET_ICON)) {
        return;
    }
    const filters = (view.state && view.state.filters) || [];
    if (filters.some((entry) => entry.active)) {
        invokeCommand(dataModel(), 'onReset', {}, log);
    }
}

function start() {
    const flag = FLAG_PREFIX + 'Started';
    if (document[flag]) {
        return;
    }
    if (!document.body) {
        // The module can load before the page has a body.
        setTimeout(start, 100);
        return;
    }
    document[flag] = true;
    view.bridge = createBridge({ dataProperty: DATA_PROPERTY, flagPrefix: FLAG_PREFIX, onChange: onPageChange, log: log });
    view.bridge.setPollRate(250);
    // The popup opens and closes with no event that the script gets, so it watches the page. The
    // text changes too, because React writes a new number into a text node of its counter.
    new MutationObserver(onPageChange).observe(document.body, { childList: true, subtree: true, characterData: true });
    document.addEventListener('click', onDocumentClick, true);
    refresh();
}

if (typeof window !== 'undefined' && window.subViews && typeof document !== 'undefined') {
    start();
}

export {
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
};
