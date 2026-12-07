Changelog
=========

## 1.1.1 (7 December 2026)

- While the window is faded, a click on "Show unowned" also does nothing, and the directives do not show their names on hover.
- Fixed a click on a directive that you do not own opening the game's purchase window at the moment the vehicle setup locks.

## 1.1.0 (7 December 2026)

- The window now fades when you cannot change the vehicle setup, for example after you click Ready in a platoon. A click on a directive or on the auto-resupply box then does nothing.
- Fixed a click on a directive buying a copy without confirmation when the window showed a copy that was gone. The mod now opens the game's purchase window instead.

## 1.0.9 (5 December 2026)

- Fixed the window going under the garage's top bar while the Holiday Ops event is in the game.
- Updated for World of Tanks 2.4.2.1.

## 1.0.8 (25 October 2026)

- The window no longer takes one of the game's own garage views, so it can no longer block another mod, or be blocked by one.
- Settings moved to `%APPDATA%\Wargaming.net\WorldOfTanks\mods\Zanju\directives-helper\`. On its first start, the mod copies them from the old folder, `%APPDATA%\zanju_wot_mods_cache\directives-helper\`, so nothing is lost.

## 1.0.7 (14 October 2026)

- Updated for World of Tanks 2.4.1.0.

## 1.0.6 (13 October 2026)

- Fixed the window getting stuck where the player could not grab it, such as under the garage's top bar. A window that is already stuck moves back by itself.

## 1.0.5 (21 September 2026)

- New Simplified Chinese translation. Thank you [@becausemadoka](https://github.com/becausemadoka)!

## 1.0.4 (2 September 2026)

- Fixed the window not appearing in non-default garages.
- Fixed the window emptying its directives while the account is still loading. It keeps what it has, and fills in once the data arrives.
- Fixed the numbers on a directive icon being drawn outside of the icon.
- Updated for World of Tanks 2.4.

## 1.0.3 (25 August 2026)

- The mod now finds and repairs tanks that its earlier versions left unable to enter battle. Only a tank with no directives slot could reach that state, which in practice means tier IV and below. [[#18](https://github.com/przemyslaw-zan/zanju-wot-mods/issues/18)]
- Fixed the window not appearing when another mod that uses the same garage hook is installed. The mod claimed every free hangar sub-view instead of one, so whichever mod loaded first left the others with nothing.

## 1.0.2 (24 August 2026)

- Fixed the window showing for tanks that have no directives slot, such as low-tier ones. Fitting a directive to such a tank left it unable to enter battle until it was sold and bought back. [[#18](https://github.com/przemyslaw-zan/zanju-wot-mods/issues/18)]

## 1.0.1 (8 August 2026)

- New Russian translation. Thank you [@AVPromo](https://github.com/AVPromo)!

## 1.0.0 (7 August 2026)

- Initial release of the mod.
