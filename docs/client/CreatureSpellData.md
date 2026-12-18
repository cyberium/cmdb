# CreatureSpellData (game client file)

`CreatureSpellData.dbc` is a file of the game client, not of the database. Each row is a list of up to four spells: the spells a creature has when a player controls it as a pet. The database only stores the number of a list.

**Used by:** [`creature_template.pet_spell_data_id`](../tables/creature_template.md#roles-and-interaction). 0 = none.

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| Spells (4 fields) | The spells of the pet: rows of [`spell`](../tables/spell.md). 0 = empty place. |
| Availability (4 fields) | One number per spell, 100 or 0. The servers do not read it. |

## The rows

| | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|
| Rows | 315 | 418 | 802 |
| Highest ID | 9,477 | 12,993 | 15,226 |

The same number may hold other spells in another expansion. Some rows (the creatures come from the database):

| ID | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a | Used by |
|---|---|---|---|---|
| 5880 | Bite (17253) | Bite (17253) | Bite (17253), Web (4167) | Forest Spider (creature 30). |
| 9081 | Charge (7371) | Charge (7371) | Bite (17253), Gore (35290) | Stonetusk Boar (creature 113). |
| 13060 | — | — | Bite (17253), Furious Howl (24604) | Diseased Timber Wolf (creature 69). |

Field names: [WoWDBDefs, CreatureSpellData](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/CreatureSpellData.dbd).
