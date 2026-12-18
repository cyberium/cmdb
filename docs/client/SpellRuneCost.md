# SpellRuneCost (game client file)

`SpellRuneCost.dbc` is a file of the WotLK game client, not of the database. It lists what the spells of a death knight cost in runes, and the runic power they give. The database only stores the number of a row.

**Used by:** [`spell.rune_cost_id`](../tables/spell.md#cost). 0 = none.

**Expansions:** WotLK only. The Vanilla and TBC clients have no such file.

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| Blood, Unholy, Frost | Runes of each kind the spell uses. A death rune can stand in for any of them. |
| RunicPower | Runic power the spell gives when it uses its runes, in tenths of a point: 100 = 10 runic power. |

The servers read this file for death knights only.

## The rows

The WotLK file has 475 rows, numbered from 2 to 2513. Examples:

| ID | Blood | Unholy | Frost | RunicPower | Used by the spell |
|---|---|---|---|---|---|
| 241 | 0 | 0 | 1 | 100 | *Icy Touch* (45477) |
| 301 | 1 | 0 | 0 | 100 | *Blood Strike* (45902) |
| 587 | 0 | 1 | 1 | 150 | *Obliterate* (49020) |

Field names: [WoWDBDefs, SpellRuneCost](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/SpellRuneCost.dbd).
