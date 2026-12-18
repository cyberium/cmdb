# SpellCategory (game client file)

`SpellCategory.dbc` is a file of the game client, not of the database. It lists the groups of spells and items that share a cooldown: when one of them is used, the others of its group wait too. The database only stores the number of a group.

**Used by:** [`spell.category` and `spell.start_recovery_category`](../tables/spell.md#casting-time-and-cooldowns), [`item_spell.category`](../tables/item_template.md#item_spell). 0 = none.

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| Flags | 0 for almost every group. 2: the cooldown of the group stops every spell of the caster, like a global cooldown (row 351). 4: the cooldown starts only when the player leaves combat (row 4, potions, in WotLK). 1 (rows 170 and 1193): not used by the servers. |

The file has no names: a group is only a number that spells and items share. The length of the shared cooldown is not in this file but in the database: `spell.category_recovery_time`, `item_spell.category_cooldown_ms`.

## The rows

| | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|
| Rows | 166 | 210 | 262 |
| Highest ID | 1161 | 1203 | 1253 |

Each client keeps the rows of the one before, with two exceptions: row 872 exists only in Vanilla, and row 4 gets the flag 4 in WotLK.

Field names: [WoWDBDefs, SpellCategory](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/SpellCategory.dbd).
