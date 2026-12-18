# SpellRadius (game client file)

`SpellRadius.dbc` is a file of the game client, not of the database. It lists the sizes of the areas that spell effects reach: a fire on the ground, an explosion around the caster. The database only stores the number of a row.

**Used by:** [`spell_effect.radius_index`](../tables/spell.md#kind-and-targets). 0 = none.

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| Radius | Radius of the area, in yards. The servers read only this field. |
| RadiusPerLevel | Yards added for each level. 0 in every row. |
| RadiusMax | Largest radius, in yards. The same as Radius in every row but 46. |

## The radii

In yards.

| ID | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|
| 7 | 2 | 2 | 2 |
| 8 | 5 | 5 | 5 |
| 9 | 20 | 20 | 20 |
| 10 | 30 | 30 | 30 |
| 11 | 45 | 45 | 45 |
| 12 | 100 | 100 | 100 |
| 13 | 10 | 10 | 10 |
| 14 | 8 | 8 | 8 |
| 15 | 3 | 3 | 3 |
| 16 | 1 | 1 | 1 |
| 17 | 13 | 13 | 13 |
| 18 | 15 | 15 | 15 |
| 19 | 18 | 18 | 18 |
| 20 | 25 | 25 | 25 |
| 21 | 35 | 35 | 35 |
| 22 | 200 | 200 | 200 |
| 23 | 40 | 40 | 40 |
| 24 | 65 | 65 | 65 |
| 25 | 70 | 70 | 70 |
| 26 | 4 | 4 | 4 |
| 27 | 50 | 50 | 50 |
| 28 | 50000 | 50000 | 50000 |
| 29 | 6 | 6 | 6 |
| 30 | — | 500 | 500 |
| 31 | 80 | 80 | 80 |
| 32 | — | 12 | 12 |
| 33 | — | 99 | 99 |
| 35 | — | 55 | 55 |
| 36 | — | 0 | 0 |
| 37 | — | 7 | 7 |
| 38 | — | 21 | 21 |
| 39 | — | 34 | 34 |
| 40 | — | 9 | 9 |
| 41 | — | 150 | 150 |
| 42 | — | 11 | 11 |
| 43 | — | 16 | 16 |
| 44 | — | 0.5 | 0.5 |
| 45 | — | 10 | 10 |
| 46 | — | 5 (max 10) | 5 (max 10) |
| 47 | — | 15 | 15 |
| 48 | — | 60 | 60 |
| 49 | — | — | 90 |
| 50 | — | — | 15 |
| 51 | — | — | 60 |
| 52 | — | — | 5 |
| 53 | — | — | 60 |
| 54 | — | — | 50000 |
| 55 | — | — | 130 |
| 56 | — | — | 38 |
| 57 | — | — | 45 |
| 58 | — | — | 50000 |
| 59 | — | — | 32 |
| 60 | — | — | 44 |
| 61 | — | — | 14 |
| 62 | — | — | 47 |
| 63 | — | — | 23 |
| 64 | — | — | 3.5 |
| 65 | — | — | 80 |

Field names: [WoWDBDefs, SpellRadius](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/SpellRadius.dbd).
