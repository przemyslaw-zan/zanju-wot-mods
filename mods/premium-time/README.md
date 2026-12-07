# Zanju's Premium Time

![Mod showcase image](./images/mod.png)

### This mod shows precisely how much premium time you have left.

The game's own Premium Account header button only shows a day count — `1 d` tells you nothing, it could be 23 hours or 15 minutes. The WoT Plus button shows no time at all. This mod improves the existing UI:

- **Header counter** — the Premium Account and WoT Plus buttons show a timer that gets more precise as time runs out: it keeps the two largest units, so `3d 05h` with days left and `5m 12s` in the final hour. When a subscription is not running, its button keeps the game's default label.
- **Tooltip end time** — the buttons' hover tooltips gain the exact end time, to the second, with the UTC offset.
- **Configurable** — in the game's settings window, you can turn the Premium Account part and the WoT Plus part on or off.

## Translations

Reference language `en` defines 9 strings, 4 of them in the [shared strings](../../mods-common/i18n/). Translations are community-maintained and may lag behind; see [Translating](../../docs/translating.md) to add or update one, then regenerate this table with `zwm lint i18n`.

| Language | Coverage | Missing |
| --- | --- | --- |
| `pl` | 100% (9/9) | 0 |
| `ru` | 100% (9/9) | 0 |
| `zh_cn` | 56% (5/9) | 4 |

## Install And Use

If you already have the prepared mod zip file, follow the general install path in
[Installing Mods](../../docs/installing-mods.md).

## Build From Source

For the general build/toolchain workflow, see
[Building From Source](../../docs/building-from-source.md).

## Develop

For the wider repository workflow, see:

- [Developing Mods](../../docs/developing-mods.md)
- [Architecture](../../docs/architecture.md)
- [Technical Reference](../../docs/reference/README.md)
