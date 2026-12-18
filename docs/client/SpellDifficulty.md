# SpellDifficulty (game client file)

`SpellDifficulty.dbc` is a file of the WotLK game client, not of the database. Each row ties together the versions of one spell for the difficulties of dungeons and raids: normal and heroic, 10 and 25 players. The database only stores the number of a row.

**Used by:** [`spell.spell_difficulty_id`](../tables/spell.md#identity). 0 = none.

**Expansions:** WotLK only. The Vanilla and TBC clients have no such file.

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| DifficultySpellID (4 fields, 0 to 3) | The spell used in each difficulty: 0 a normal dungeon or a 10-player raid, 1 a heroic dungeon or a 25-player raid, 2 a 10-player heroic raid, 3 a 25-player heroic raid. 0 = no spell of its own for that difficulty. |

When a spell with a row is cast in a dungeon or a raid, the servers cast the spell of the map's difficulty instead. A field at 0 falls back to an easier difficulty: 25-player heroic to 25-player normal, 10-player heroic to 10-player normal, 25 players to 10 players, heroic dungeon to normal dungeon.

## The rows

The WotLK file has 581 rows. About half of them fill only the first two fields. Two examples:

| ID | Spell 0 | Spell 1 | Spell 2 | Spell 3 |
|---|---|---|---|---|
| 241 | 66532 *Fel Fireball* | 66963 | 66964 | 66965 |
| 361 | 62382 *Brittle* | 67114 | 0 | 0 |

Field names: [WoWDBDefs, SpellDifficulty](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/SpellDifficulty.dbd).
