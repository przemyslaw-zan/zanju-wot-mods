# WoT Plus Subscriptions

Reference notes on the renewable subscription (WoT Plus / WoT Plus Pro). They cover its data model and how the client decides that a subscription is active or cancelled. They also cover how the client builds the lobby-header button and its hover tooltip, and what `premium-time` changes in them.

The data model comes from the decompiled scripts of WoT client **2.3.0.1 / 2.3.1.0**. The notes on the header button and the tooltip come from the client code of **2.4.2.1**, and from measurements in game on that version.

`premium-time` covered WoT Plus first, and then removed it, because its tooltip line needed a copy of a game file. See [Cost of the tooltip integration](#cost-of-the-tooltip-integration). The mod now covers WoT Plus again with a child view in the tooltip, which needs no copy.

## Data model

Per-account state arrives in the account sync diff under the top-level key `renewableSub`
and is replace-synced into `Account.renewableSubscription`; the change event is
`g_playerEvents.onRenewableSubscriptionStatusChanged`. Keys come from
`renewable_subscription_common/settings_constants.py`:

| Key | Meaning |
| --- | --- |
| `expiry` | Unix timestamp when the entitlement ends (`IWotPlusController.getExpiryTime()`, 0 when none) |
| `tier` | `WotPlusTier`: 0 NONE, 1 CORE, 2 PRO |
| `badges`, `serviceRecordBackground`, `serviceRecordRibbon` | Cosmetic extras |

The matching entitlement names are `premium_subs` (Core) and `premium_pro_subs` (Pro).

`IWotPlusController.getStartTime()` is **derived, not delivered**: it returns
`expiry - SUBSCRIPTION_DURATION_LENGTH` where that constant is a fixed 30 days.

## Active vs cancelled is derived client-side

There is no "cancelled" flag in the account data. `WotPlusController` works it out in two
steps:

1. Immediately on a state change: `state = ACTIVE if tier != NONE else INACTIVE`.
2. Then asynchronously (only when a subscription exists; results cached 5 minutes) it
   fetches the player's subscription products from the platform. If **no** matching product
   has status `ACTIVE` but at least one is in `SUBSCRIPTION_CANCEL_STATUSES`
   (`INACTIVE`, `GDPR_SUSPENDED`, `NEXT_PAYMENT_UNAVAILABLE`), the state becomes
   `CANCELLED`.

Each product (`UserSubscription`) carries `subscription_id`, `product_code`, `status`,
`billing_period.value` (days), `next_billing_time` (ISO), and `platform`
(`wg_platform` / `steam`).

So: **Cancelled** means paid through `expiry`, after which service simply ends.
**Active** means a live billing agreement that renews at `next_billing_time`
(`getNextBillingTime()`, which only returns it for `ACTIVE` products).

### Billing periods

Core bills every 30 days; Pro bills every 180 or 360 days. This is why
`BILLING_PERIOD_DAYS_MAP` only maps `{180: P6MONTHS, 360: P12MONTHS}` — periodicity is a
Pro-only concept and Core's 30 deliberately falls through to `None`. `PRO_THRESHOLD_DAYS`
(270) is what dialogs and service-channel messages use to tell a 6-month Pro subscription
from a 12-month one.

Unverified: whether an Active Pro subscription's `expiry` covers the whole paid period or
rolls forward in 30-day chunks. The 30-day `SUBSCRIPTION_DURATION_LENGTH` hints at the
latter.

## Header button

`UserAccountPresenter.__updateWotPlusInfo()` fills
`UserAccountModel.subscriptions.wotPlus` (`WotPlusSubscriptionModel`):

| Property | Values |
| --- | --- |
| `type` | `None` / `Core` / `Pro` |
| `state` | `Inactive` / `Active` / `Cancelled` |
| `periodicity` | 6 or 12 (Pro only; defaults to 6) |
| `expiryTime` | unix timestamp |
| `isWotPlusEnabled` | whether the feature is visible at all |

The hangar header JS bundle (`mono/hangar/header/bundle.js`) renders the button as `div[data-test-id="wotPlus"]` with these children:

| Child | Class | Content |
| --- | --- | --- |
| Icon | `Premiums_wotPlusImg_<hash>`, plus `Premiums_wotPlusImg__disabled_<hash>` unless the state is `Active`, plus `Premiums_wotPlusImg__pro_<hash>` for an `Active` Pro subscription | A background image |
| Label | `Premiums_text_<hash>` | Bare text: "Manage" for `Active` and `Cancelled`, "Activate" for `Inactive` |
| Alert icon | `Premiums_alertIcon_<hash>` | Only for `Cancelled` |

The label is a bare text child, but the Premium Account button nests its label in a `<span>`. Code that rewrites a label must write into the node that React owns the text of, or React's later updates land on a detached node. See the note in `header_patch.js`.

The icon is lit only for `Active`: the bundle computes `const N = state === Active`, and adds the grey class when `N` is false. Thus a `Cancelled` subscription with time left shows the grey icon of no subscription, with "Manage" and the alert icon. The code does not say why the client does this.

The images come from the header's `header.css`, in three sizes: `wot_plus_32x32` by default, `wot_plus_48x48` under `.mediaLargeWidth`, and `wot_plus_96x96` under `.media-upscale`. The grey class and the Pro class swap in the `_disabled` and `wot_plus_pro_` images of the same sizes.

### What `premium-time` changes

- **Label.** For `Active` and `Cancelled`, the mod hides the label and shows a countdown to `expiryTime`. The state machine is the one of the Premium Account button: at zero, the counter holds `0s` until the client reports the subscription as not running. The countdown goes directly after the label, before the alert icon.
- **Icon.** For `Cancelled` with `expiryTime` ahead, the mod removes the grey class and adds `zanju-pt-wotplus-lit`. For Pro, it adds `zanju-pt-wotplus-pro` too, because the Pro class of the client has a build hash. The mod's own `header.css` gives that class the Pro images, at the same breakpoints.
- **Alert icon.** Under the same condition, the mod hides the alert icon with an inline `display: none`. The tooltip still shows "Canceled". The client's `Image` component sets the image and the size of the alert icon as inline style, but never `display`, and React changes only the style properties that it sets. Thus the inline `display` stays until React removes the icon. At zero, the mod shows the alert icon again.
- **Giving the icon back.** React writes the class of the icon only when its own value changes. From `Cancelled` to `Active`, the value changes, and React's write removes the classes of the mod. From `Cancelled` to `Inactive`, the value stays the grey one, so React writes nothing. The mod then puts the grey class back itself.

## Hover tooltip

The WoT Plus button opens a **param tooltip**: `useParamTooltip` raises a wulf view event that `createParamTooltipWindow` turns into a `ParamTooltipView`. The view hosts the Gameface tooltips document (`mono/hangar/tooltips`), which renders the `wot_plus_header_widget` template from JSON params. The params are the `wotPlus` model of the button, plus the bonus lists. `ParamTooltipModel` exposes `type`, `params` and `resId`. The template is fixed, so extra content must go into the DOM on the JS side.

The header column of the template shows the title and the state ("Active" or "Canceled"). For a subscription with an `expiryTime` and a type other than `None`, it also shows the line `Header_extendsOn_<hash>`. That line reads "Extends on {date}" for `Active` and "Expires on {date}" for `Cancelled`, with the date in the `ShortDate` format and no time of day.

### A child view in the tooltip

The tooltip's own view is the document root (`window.model`), and OpenWG scans only `window.subViews`. But `ParamTooltipView` takes a child view like any other view: `premium-time` patches `_onLoading`, and for the type `wot_plus_header_widget` it calls `setChildView(posId, child)`. The child carries the inject model and a data model with the end time, so OpenWG loads `wotplus_tooltip.js` into the tooltips document. The script adds a line with the time of day, such as "22:19:03 UTC+1", directly below the date line. The new line takes the class of the date line, so the two lines look the same.

A probe build measured this route on client 2.4.2.1, over 21 openings of the tooltip in all states:

- The tooltip took the child at `_onLoading` every time.
- The script started about 170 ms after `_onLoading`. The content of the tooltip was already rendered then.
- The window was 0×0 when the script started, in all 21 runs. The client gave the window its size after the line went in, so the height of the window included the line. The margin was small, about 16 ms.
- The width of the window comes from the content of the client: 470 px for Core, 442 px for Pro, and 406 px with no subscription, at the resolution of the test. The text column starts at x = 146 px, so a line of the mod has 324 px. A longer line does not wrap: the window cuts it off at its right edge. Thus the mod shows only the time, and the client's line shows the date.
- React left the line in place. It was still attached 2 s later.

### Cost of the tooltip integration

The first version of the tooltip line used another route. A mod's `res/` file overrides the same path inside the game's `gui-partN.pkg`, so the mod shipped a copy of the document shell, `res/gui/gameface/_dist/production/mono/hangar/tooltips/tooltips.html`, with one extra `<script type="module">` tag. Because `ParamTooltipModel` backs every param tooltip, the data went on all of them, by a wrapper of `_initialize`, and the script waited for the type `wot_plus_header_widget`.

The copy had to be compared with the game file again on **every client update**. This was not theoretical: 2.3.1.0 replaced the hangar `common.css` stylesheet with `perk.css` in that shell. The stale copy would have loaded a stylesheet that no longer exists and dropped the live one. Thus unrelated hangar tooltips would have had no style. The mod removed the line for that reason.

The child view needs no copy of a game file. It depends on these client details:

- `ParamTooltipView._onLoading` and its `_tooltipType` attribute.
- The `extendsOn` part of the class name of the date line.
- The order of events: the script must run before the window gets its size. If a client update changes that order, the window can cut off its last line. The script writes a log line when the window already has a size as the line goes in.

## Testing without a subscription

`WotPlusController.setWotPlusStateDev(state)` is purely client-side: it sets `_state`,
resets the platform fetch cache and fires the change events. Combined with poking
`_cache['tier']` / `_cache['expiry']` and firing `onDataChanged`, any tier/state
combination can be driven through the real presenter pipeline on an account that has never
bought the subscription. The other `*Dev` helpers on the controller issue account commands
that a retail server rejects.
