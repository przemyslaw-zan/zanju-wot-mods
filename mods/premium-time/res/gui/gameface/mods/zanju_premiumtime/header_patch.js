// Zanju Premium Time — live remaining-time counters on the lobby header's subscription buttons.
//
// Injected into the lobby header's Gameface document by net.openwg.gameface, from a child
// view of the mod's own (see src/zanju_pt/gameface/header_inject.py). Two buttons get a
// countdown computed from the game's own view model (see countdown.js, shared with
// crucible-tracker, for the format):
//
// - Premium Account: the button normally shows a coarse "N d" while premium is running and
//   "Upgrade" when it is not.
// - WoT Plus: the button shows "Manage" while a subscription is Active or Cancelled, and
//   "Activate" with none. A Cancelled subscription still runs to its end time.
//
// The labels of a subscription that is not running stay as the game shows them. So do the
// buttons of a part of the mod that the settings turn off: `premiumEnabled` and `wotPlusEnabled`
// in the mod's data, which Python updates when the player changes them in Mod Menu.
//
// The game lights the WoT Plus icon only for an Active subscription, so a Cancelled one with
// time left shows the grey icon of no subscription, and a warning icon. While the time runs, we
// light the icon and hide the warning icon. The tooltip still shows the state. See
// docs/reference/wot-plus-subscriptions.md.
//
// React owns these nodes and rewrites them on its own re-renders, so we re-apply on a
// short interval and re-capture the original label whenever React has repainted it.
//
// Expiry handling: the client does not decide on its own that a subscription ended.
// `stats.isPremium` is derived from a server-pushed premium mask, so the view model can
// still report "Active" for a while after the expiry timestamp has passed. If we stop
// overriding the moment our own countdown reaches zero, we hand the button back while
// React's last render is still the running-subscription label ("1d"), which then sits
// there looking alive until the server push lands. Instead we hold a zeroed counter and
// only release once the game itself reports the subscription as no longer running.

import { formatRemaining } from './countdown.js';
import { createLog, unwrap } from './helpers.js';

const APPLY_INTERVAL_MS = 500;

// A ticking seconds digit changes width in a proportional font, so the label shimmies
// several times a second. Two tidier fixes do not work here: swapping in a monospace face
// looks foreign next to the rest of the header, and the font's own tabular-figure feature
// (PFDINMax does ship `tnum`) is ignored — Gameface implements neither
// `font-variant-numeric` nor `font-feature-settings`, and the game's own CSS never uses
// them.
//
// So the digits are monospaced by layout instead: each one goes in a fixed-width cell as
// wide as the widest digit, in a flex row. Flex is what the game's own Timer component
// uses for its label, so it is known to work in this renderer. The cell width is measured
// from the live element rather than guessed, so it follows the font and the interface
// scale; if measuring fails the label falls back to plain text and merely keeps jittering.
// Our countdown lives in its own element next to the game's label rather than inside it.
// Writing into React's own node is what caused two separate bugs: replacing its <span>
// left React updating a detached node, and injecting child elements left our markup behind
// when React repainted, so the stale countdown reappeared after the label had already
// switched to "Upgrade". React now owns its label untouched, and we simply hide it while
// ours is on screen.
const COUNTER_CLASS = 'zanju-pt-counter';
const DIGIT_CELL_CACHE_KEY = '__zanjuPtDigitCell';
const COUNTDOWN_STYLES = {
    display: 'flex',
    alignItems: 'center',
};
// The WoT Plus icon: the game's grey look, and our classes for a Cancelled subscription that
// still runs. We edit class names as strings, because this renderer has no classList.
const ICON_SELECTOR = 'div[class*="wotPlusImg"]';
const ICON_DISABLED_PART = 'wotPlusImg__disabled';
const ICON_LIT_CLASS = 'zanju-pt-wotplus-lit';
// header.css gives this class the Pro image, because the game's Pro class has a build hash.
const ICON_PRO_CLASS = 'zanju-pt-wotplus-pro';
// The warning icon that the game adds after the label of a Cancelled subscription.
const ALERT_SELECTOR = '[class*="Premiums_alertIcon"]';
const overrides = {
    premium: newState(),
    wotPlus: newState(),
};

function newState() {
    return {
        original: null,
        last: null,
        // Expiry passed but the game still reports the subscription as running.
        holding: false,
        // When the hold began, so releasing it can report how far behind the game was.
        holdStartedMs: 0,
        // Last state string seen in the view model, for transition logging.
        state: null,
        // The game's grey-icon classes that we removed from the WoT Plus icon, to put back.
        iconClasses: [],
    };
}

// OpenWG's own debug helper (mods/libs/debug.js) writes plain debug output the same way.
const log = createLog('zanju.premiumtime');

// The model of the first sub-view that passes `test`, or null.
function findModel(test) {
    const ids = window.subViews.ids();
    for (const id of ids) {
        const view = window.subViews.get(id);
        const model = view && view.model;
        if (model && test(model)) {
            return model;
        }
    }
    return null;
}

// Our data rides on a child view of the mod's own, and the subscriptions on the client's own
// UserAccountModel, so the two are two different sub-views. See header_inject.py.
function findConfig() {
    const model = findModel(function (candidate) { return Boolean(candidate.zanjuPtHeader); });
    return model ? model.zanjuPtHeader : null;
}

function findAccountModel() {
    return findModel(function (candidate) {
        return Boolean(candidate.subscriptions && candidate.subscriptions.premiumAccount);
    });
}

function buttonOf(testId) {
    return document.querySelector('[data-test-id="' + testId + '"]');
}

function gameLabelOf(button) {
    // Our own counter carries the same styling class, so skip it when looking for the
    // game's label.
    if (!button) {
        return null;
    }
    const candidates = button.querySelectorAll('div[class*="Premiums_text"]');
    for (let i = 0; i < candidates.length; i += 1) {
        if (String(candidates[i].className).indexOf(COUNTER_CLASS) === -1) {
            return candidates[i];
        }
    }
    return null;
}

function counterOf(button) {
    return button ? button.querySelector('.' + COUNTER_CLASS) : null;
}

function digitCellWidth(el) {
    // Widest of the ten digits, measured once per document off a hidden probe that inherits
    // the label's own font and size.
    if (typeof document === 'undefined') {
        return 0;
    }
    if (document[DIGIT_CELL_CACHE_KEY] !== undefined) {
        return document[DIGIT_CELL_CACHE_KEY];
    }
    let widest = 0;
    try {
        const probe = document.createElement('span');
        probe.style.position = 'absolute';
        probe.style.visibility = 'hidden';
        probe.style.whiteSpace = 'pre';
        el.appendChild(probe);
        for (let digit = 0; digit <= 9; digit += 1) {
            probe.textContent = String(digit);
            widest = Math.max(widest, probe.offsetWidth || 0);
        }
        el.removeChild(probe);
    } catch (e) {
        widest = 0;
    }
    document[DIGIT_CELL_CACHE_KEY] = widest;
    return widest;
}

function writeDigits(el, text) {
    const cell = digitCellWidth(el);
    if (!cell) {
        // No usable measurement: plain text still shows the right value.
        el.textContent = text;
        return;
    }

    el.textContent = '';

    let run = '';
    const flushRun = () => {
        if (!run) {
            return;
        }
        const span = document.createElement('span');
        span.textContent = run;
        // Unit letters and the separating space keep their natural width; only digits are
        // forced into cells, so the label still reads as normal text.
        span.style.whiteSpace = 'pre';
        el.appendChild(span);
        run = '';
    };

    for (const character of text) {
        if (character >= '0' && character <= '9') {
            flushRun();
            const span = document.createElement('span');
            span.textContent = character;
            span.style.width = cell + 'px';
            span.style.textAlign = 'center';
            span.style.flex = '0 0 auto';
            el.appendChild(span);
        } else {
            run += character;
        }
    }
    flushRun();
}

function showCountdown(key, text) {
    const button = buttonOf(key);
    const gameLabel = gameLabelOf(button);
    if (!gameLabel) {
        return;
    }

    let counter = counterOf(button);
    if (!counter) {
        counter = document.createElement('div');
        // Same class as the game's label, so the counter inherits its size, colour,
        // padding and text shadow without copying any of them.
        counter.className = gameLabel.className + ' ' + COUNTER_CLASS;
        for (const property of Object.keys(COUNTDOWN_STYLES)) {
            counter.style[property] = COUNTDOWN_STYLES[property];
        }
        // Directly after the game's label: the WoT Plus button has an alert icon after it.
        gameLabel.parentNode.insertBefore(counter, gameLabel.nextSibling);
    }

    if (gameLabel.style.display !== 'none') {
        gameLabel.style.display = 'none';
    }
    if (counter.textContent !== text) {
        writeDigits(counter, text);
    }
}

function hideCountdown(key) {
    const button = buttonOf(key);
    const counter = counterOf(button);
    if (counter && counter.parentNode) {
        counter.parentNode.removeChild(counter);
    }
    const gameLabel = gameLabelOf(button);
    if (gameLabel && gameLabel.style.display === 'none') {
        gameLabel.style.display = '';
    }
}

function updateSubscription(key, state, isRunningState, expiry, now, cfg) {
    const st = overrides[key];
    if (st.state !== state) {
        log(key + ': state ' + st.state + ' -> ' + state
            + ' (expiry=' + expiry + ' now=' + Math.floor(now) + ')');
        st.state = state;
    }

    const running = isRunningState && expiry > 0;
    const remaining = expiry - now;

    if (running && remaining > 0) {
        if (st.holding) {
            log(key + ': expiry moved into the future (renewed), resuming countdown');
            st.holding = false;
        }
        showCountdown(key, formatRemaining(remaining, cfg));
        return;
    }

    if (running) {
        // Expiry reached; the game has not caught up yet. Hold zero rather than handing
        // back a label that still advertises a live subscription.
        if (!st.holding) {
            st.holding = true;
            st.holdStartedMs = Date.now();
            log(key + ': expiry reached, holding zero until the game reports it inactive');
        }
        showCountdown(key, formatRemaining(0, cfg));
        return;
    }

    if (st.holding) {
        st.holding = false;
        log(key + ': game reports state=' + state + ' after '
            + Math.round((Date.now() - st.holdStartedMs) / 1000) + 's, releasing label');
        hideCountdown(key);
        return;
    }

    hideCountdown(key);
}

function wotPlusIcon() {
    const button = buttonOf('wotPlus');
    return button ? button.querySelector(ICON_SELECTOR) : null;
}

function classesOf(el) {
    return String(el.className || '').split(' ').filter(Boolean);
}

function setClasses(el, classes) {
    const value = classes.join(' ');
    if (el.className !== value) {
        el.className = value;
    }
}

// The icon of a running subscription on a Cancelled one: remove the game's grey class, and add
// the Pro image for Pro. React writes the class again only when its own value changes, so our
// edit stays until the state changes.
function lightIcon(isPro) {
    const icon = wotPlusIcon();
    if (!icon) {
        return;
    }
    const st = overrides.wotPlus;
    const classes = classesOf(icon);
    const grey = classes.filter(function (name) { return name.indexOf(ICON_DISABLED_PART) !== -1; });
    if (grey.length) {
        st.iconClasses = grey;
    }
    const kept = classes.filter(function (name) {
        return name.indexOf(ICON_DISABLED_PART) === -1 && name !== ICON_LIT_CLASS && name !== ICON_PRO_CLASS;
    });
    setClasses(icon, kept.concat(isPro ? [ICON_LIT_CLASS, ICON_PRO_CLASS] : [ICON_LIT_CLASS]));
}

// Give the icon back to the game. When our class is gone, React wrote the class of a new state,
// and that class is correct. When it is still there, React kept the grey class of the old state
// in its memory, so we put that class back.
function releaseIcon() {
    const icon = wotPlusIcon();
    const st = overrides.wotPlus;
    if (!icon || classesOf(icon).indexOf(ICON_LIT_CLASS) === -1) {
        st.iconClasses = [];
        return;
    }
    const kept = classesOf(icon).filter(function (name) {
        return name !== ICON_LIT_CLASS && name !== ICON_PRO_CLASS;
    });
    setClasses(icon, kept.concat(st.iconClasses));
    st.iconClasses = [];
}

// The game's Image component sets the image and the size of the warning icon as inline style,
// but never `display`. React changes only the style properties that it sets, so our `display`
// stays until React removes the icon, when the state is no longer Cancelled.
function setAlertHidden(hidden) {
    const button = buttonOf('wotPlus');
    const alert = button ? button.querySelector(ALERT_SELECTOR) : null;
    const display = hidden ? 'none' : '';
    if (alert && alert.style.display !== display) {
        alert.style.display = display;
    }
}

// Whether the settings turn a part of the mod on. A missing flag reads as on.
function partEnabled(cfg, name) {
    const value = unwrap(cfg[name]);
    return value === undefined || value === null ? true : Boolean(value);
}

// Give a button back to the game: our counter goes, and the game's label shows again.
function releaseSubscription(key) {
    overrides[key].holding = false;
    hideCountdown(key);
}

function releaseWotPlus() {
    releaseSubscription('wotPlus');
    releaseIcon();
    setAlertHidden(false);
}

function updateWotPlus(wotPlus, now, cfg) {
    const state = unwrap(wotPlus.state);
    const expiry = Number(unwrap(wotPlus.expiryTime)) || 0;
    updateSubscription('wotPlus', state, state === 'Active' || state === 'Cancelled', expiry, now, cfg);
    const running = state === 'Cancelled' && expiry > now;
    if (running) {
        lightIcon(unwrap(wotPlus.type) === 'Pro');
    } else {
        releaseIcon();
    }
    setAlertHidden(running);
}

function tick() {
    const cfg = findConfig();
    const account = cfg ? findAccountModel() : null;
    if (!account) {
        return;
    }
    const subs = account.subscriptions;
    if (!cfg || !subs || !subs.premiumAccount) {
        return;
    }
    const now = Date.now() / 1000 + (Number(unwrap(cfg.timeOffset)) || 0);

    if (partEnabled(cfg, 'premiumEnabled')) {
        const premiumState = unwrap(subs.premiumAccount.state);
        updateSubscription(
            'premium',
            premiumState,
            premiumState === 'Active',
            Number(unwrap(subs.premiumAccount.expiryTime)) || 0,
            now,
            cfg
        );
    } else {
        releaseSubscription('premium');
    }

    if (!subs.wotPlus) {
        return;
    }
    if (partEnabled(cfg, 'wotPlusEnabled')) {
        updateWotPlus(subs.wotPlus, now, cfg);
    } else {
        releaseWotPlus();
    }
}

function start() {
    // No load banner: this runs on every hangar document, and the Python side already logs
    // "Lobby header integration installed" once when the inject is attached.
    tick();
    setInterval(tick, APPLY_INTERVAL_MS);
}

// Auto-start only inside the game document. Under the test runner there is no
// Gameface view registry, so importing this module stays free of side effects and
// the tests drive tick()/formatRemaining() directly against fakes they control.
if (typeof window !== 'undefined' && window.subViews) {
    start();
}

export {
    formatRemaining,
    overrides,
    newState,
    tick,
    start,
    showCountdown,
    hideCountdown,
    updateSubscription,
    COUNTER_CLASS,
    ICON_LIT_CLASS,
    ICON_PRO_CLASS,
};
