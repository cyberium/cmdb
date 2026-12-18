# pet_levelstats

The base values of the pets, for each pet and level: health, mana, armor and attributes. A hunter's tamed pet uses the rows of creature 1, whatever beast it is; a summoned pet (a warlock's demon, for example) uses the rows of its own creature. The other tables of this page give the names of the summoned pets and the first spells of the pets.

- **Key:** `creature_id`, `level`, `expansion_mask`.
- **Expansions:** one row per version, in every table of this page: see [Tables with versions](../concepts.md#tables-with-versions).

| Column | Type | Meaning |
|---|---|---|
| `creature_id` | integer | The pet: a row of [`creature_template`](../tables/creature_template.md). 1 = every hunter pet. |
| `level` | integer | Level. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `health` | integer | Base health. |
| `mana` | integer | Base mana. Not used for hunter pets. |
| `armor` | integer | Base armor. |
| `strength`, `agility`, `stamina`, `intellect`, `spirit` | integer | Base attributes. |

## pet_name_generation

Parts of names for the summoned pets: the server builds a name from a random first half and a random second half of the same creature. A creature without both halves takes the name of its family, or its own name.

- **Key:** `id`, `expansion_mask`.

| Column | Type | Meaning |
|---|---|---|
| `id` | integer | Identifier of the row. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `word` | text | The part of name. |
| `creature_id` | integer | The pet it is for: a row of `creature_template`. |
| `half` | integer | 0 = first half of the name, 1 = second half. |

## pet_create_spell

Spells a pet knows when it is created (tamed or summoned), up to four. A creature whose `creature_template.pet_spell_data_id` is set takes its spells from the game client instead, and its rows here are ignored.

- **Key:** `creature_id`, `slot`, `expansion_mask`.
- **Expansions:** Vanilla and TBC: the WotLK server does not read this table.

| Column | Type | Meaning |
|---|---|---|
| `creature_id` | integer | The pet: a row of `creature_template`. |
| `slot` | integer | Rank of the spell, 1 to 4. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `spell_id` | integer | The spell: a row of [`spell`](../tables/spell.md). A spell that teaches a pet spell gives that spell. |

## Related tables

| Table | What it holds |
|---|---|
| [`pet_autocast_spell`](../tables/creature_action_spell.md#pet_autocast_spell) | Spells a pet casts by itself. |
| [`player_levelstats`](player_levelstats.md) | The same values for players. |
