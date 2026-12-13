// The shell panel, inside the client's own battle HUD document, `mono/battle_hud/main`.
//
// net.openwg.gameface loads this module from a ModInjectModel on a child view of the mod's own
// (see hud.py). The module puts the panel into `#crosshair`, the element that the HUD's own CSS
// keeps at the crosshair centre, so the panel moves with the crosshair. It reads its boxes from
// the data model `zanjuSiShells` through model_bridge.js.
//
// The script compares the state once in each animation frame, so a new shell shows in the next
// frame. The push of the model is not enough in this document. On 12 December 2026 Python wrote
// each change at once, and the panel drew it only at the next tick of the poll, up to 2 s later.
// The push most probably came while the model on this side still had the old state. The push
// subscription stays, and a slow poll stays as a backstop. With the frame check, the player saw
// each change at once.
//
// The panel measures itself after layout, never in the frame that changed the DOM: a measurement
// in that frame reports the layout from before the change. So it waits two frames, and measures
// once more a frame later, to catch a late settle such as a font that loads. The renderer cannot
// size a box from its content, so the script gives the panel its measured width, and centres it
// on the crosshair with a negative margin of half that width.

import { createLog, el, parseJson, unwrap } from './helpers.js';
import { createBridge } from './model_bridge.js';
import { fitWidths, labelsOf, marginTopRem, panelSize, renderShells, setClass, startMeasure } from './shells.js';

const DATA_PROPERTY = 'zanjuSiShells';
const FLAG_PREFIX = 'zanjuSi';
const PANEL_ID = 'zanju-si-panel';
const ANCHOR_ID = 'crosshair';
const SHOWN_CLASS = 'zanju-si-shown';
const HIDDEN_CLASS = 'zanju-si-hidden';
const log = createLog('zanju.shellindicator');

const view = {
    bridge: null,
    raw: null,
    labels: null,
    // Bumped for each measurement, so an older measurement cannot place over a newer one.
    generation: 0,
    lastSize: '',
    missingLogged: false,
};

function nextFrame() {
    return new Promise(function (resolve) { requestAnimationFrame(resolve); });
}

// The panel, added to `#crosshair` the first time. Null while the HUD has no such element.
function panelNode() {
    const existing = document.getElementById(PANEL_ID);
    if (existing) {
        return existing;
    }
    const anchor = document.getElementById(ANCHOR_ID);
    if (!anchor) {
        if (!view.missingLogged) {
            view.missingLogged = true;
            log('the HUD has no #' + ANCHOR_ID + ' element, so there is no panel');
        }
        return null;
    }
    const node = el('div', 'zanju-si-panel');
    node.setAttribute('id', PANEL_ID);
    anchor.appendChild(node);
    // A new panel has no boxes yet, so the next payload builds them.
    view.labels = null;
    log('panel added to #' + ANCHOR_ID);
    return node;
}

function refresh() {
    const model = view.bridge.find();
    if (!model) {
        return;
    }
    view.bridge.follow();
    const raw = String(unwrap(model.state) || '');
    if (raw === view.raw && document.getElementById(PANEL_ID)) {
        return;
    }
    const node = panelNode();
    if (!node) {
        return;
    }
    view.raw = raw;
    const payload = parseJson(raw, 'panel state', log) || {};
    const rebuilt = renderShells(node, payload, view.labels);
    view.labels = labelsOf(payload);
    // The place that the settings give for the view: the centre of the panel above or below the
    // centre of the crosshair.
    node.style.marginTop = marginTopRem(payload.offset) + 'rem';
    setClass(node, HIDDEN_CLASS, Boolean(payload.hidden) || view.labels.length === 0);
    if (rebuilt) {
        measure(node);
    }
}

function safeRefresh() {
    try {
        refresh();
    } catch (error) {
        log('refresh failed: ' + error);
    }
}

// Compares the state in every animation frame. One read of a string and one comparison.
function watchFrames() {
    function tick() {
        safeRefresh();
        requestAnimationFrame(tick);
    }
    requestAnimationFrame(tick);
}

function measure(node) {
    view.generation += 1;
    const mine = view.generation;
    setClass(node, SHOWN_CLASS, false);
    node.style.width = '';
    startMeasure(node);
    nextFrame()
        .then(nextFrame)
        .then(function () {
            if (mine !== view.generation) {
                return null;
            }
            fitWidths(node);
            return nextFrame();
        })
        .then(function () {
            if (mine === view.generation) {
                place(node);
            }
            return nextFrame();
        })
        .then(function () {
            if (mine === view.generation) {
                place(node);
            }
        })
        .catch(function (error) { log('panel measurement failed: ' + error); });
}

// Centres the panel on the crosshair, then shows it.
function place(node) {
    const size = panelSize(node);
    if (!size) {
        return;
    }
    node.style.width = size.width + 'px';
    node.style.marginLeft = -Math.round(size.width / 2) + 'px';
    setClass(node, SHOWN_CLASS, true);
    const key = size.width + 'x' + size.height;
    if (key === view.lastSize) {
        return;
    }
    // One line for each new size. With the place of the crosshair, it shows where the panel is.
    view.lastSize = key;
    const panel = node.getBoundingClientRect();
    const anchor = node.parentNode ? node.parentNode.getBoundingClientRect() : null;
    log('panel placed: ' + key + ' at ' + Math.round(panel.left) + ',' + Math.round(panel.top) +
        (anchor ? ', #' + ANCHOR_ID + ' at ' + Math.round(anchor.left) + ',' + Math.round(anchor.top) +
            ' size ' + Math.round(anchor.width) + 'x' + Math.round(anchor.height) : '') +
        ', document ' + window.innerWidth + 'x' + window.innerHeight);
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
    view.bridge = createBridge({ dataProperty: DATA_PROPERTY, flagPrefix: FLAG_PREFIX, onChange: safeRefresh, log: log });
    // A backstop only: the frame check finds each change first.
    view.bridge.setPollRate(1000);
    watchFrames();
    if (typeof engine !== 'undefined') {
        // Every size here is in `rem`, so a new interface scale needs a new measurement.
        engine.on('self.onScaleUpdated', function () {
            const node = document.getElementById(PANEL_ID);
            if (node) {
                measure(node);
            }
        });
    }
    log('module started');
    safeRefresh();
}

if (typeof window !== 'undefined' && window.subViews && typeof document !== 'undefined') {
    start();
}
