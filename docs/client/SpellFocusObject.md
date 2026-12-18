# SpellFocusObject (game client file)

`SpellFocusObject.dbc` is a file of the game client, not of the database. It lists the kinds of objects that some spells need near the caster: an anvil, a forge, a cooking fire, a moonwell for a quest… The database only stores the number of a row.

**Used by:** [`spell.requires_spell_focus`](../tables/spell.md#requirements). 0 = none.

A game object of type 8, *spell focus* (see [`gameobject_template`](../tables/gameobject_template.md#types)), gives the number of its row in its data field 0: such an object near the caster lets the spell be cast.

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| Name | Name of the object. |

## The rows

| | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|
| Rows | 138 | 246 | 379 |
| Highest ID | 1366 | 1501 | 1650 |

The first rows are the objects of professions: 1 *Anvil*, 2 *Loom*, 3 *Forge*, 4 *Cooking Fire*. The others name one place or one object: 11 *Shadowglen Moonwell*, 15 *Venture Co. Airport*, 1636 *Forgemaster's Anvil* (WotLK)…

Each client keeps the rows of the one before. WotLK renames two of them: 223 *Ruins of Stardust Fountain* becomes *Wrathscale Fountain*, 1420 *Eco-Dome Suthron Generator* becomes *Eco-Dome Sutheron Generator*.

Field names: [WoWDBDefs, SpellFocusObject](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/SpellFocusObject.dbd).
