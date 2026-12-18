# spell_implicit_target

The creatures and game objects a spell can hit when the target of one of its effects (`implicit_target_a` or `implicit_target_b` of [`spell_effect`](spell.md#spell_effect)) is *a creature or object from a list*, for example the nearest creature of a kind. A spell can have several rows: any of them can be hit.

This page also holds two other tables that complete the effects of a spell: where a teleport leads ([`spell_target_position`](#spell_target_position)), and which aura a pet gets from a spell of its master ([`spell_pet_aura`](#spell_pet_aura)).

- **Key:** `spell_id`, `target_type`, `target_entry`, `expansion_mask`.
- **Expansions:** a row counts for the expansions of its `expansion_mask`: see [Tables with versions](../concepts.md#tables-with-versions). The same is true of the other tables of this page.

A column marked *TBC, WotLK* or *WotLK* does not exist in the older expansions.

| Column | Type | Meaning |
|---|---|---|
| `spell_id` | integer | The spell: a row of [`spell`](spell.md). |
| `target_type` | integer | What `target_entry` is: 0 a kind of game object, 1 a kind of living creature, 2 a kind of dead creature, 3 one placed creature, 4 one placed game object, 5 a tag. Prefer 5 to 3 and 4. |
| `target_entry` | integer | The target. Type 0: a row of [`gameobject_template`](gameobject_template.md). Types 1 and 2: a row of [`creature_template`](../tables/creature_template.md). Type 3: the `guid` of a row of [`creature`](../tables/creature.md#creature). Type 4: the `guid` of a row of [`gameobject`](../tables/gameobject.md#gameobject). Type 5: a row of [`string_id`](../tables/string_id.md). |
| `expansion_mask` | integer | Expansions this row counts for. |
| `inverse_effect_mask` | integer | Effects of the spell for which this target does not count: bit *n* = effect *n*. 0 = it counts for every effect. |

## spell_target_position

Where a teleport spell leads, when its effect targets *a place given by the database*.

- **Key:** `spell_id`, `expansion_mask`.

| Column | Type | Meaning |
|---|---|---|
| `spell_id` | integer | The spell: a row of [`spell`](spell.md). |
| `expansion_mask` | integer | Expansions this row counts for. |
| `map_id` | integer | The map: a row of [Map](../client/Map.md). |
| `pos_x` | real | X coordinate, in yards. |
| `pos_y` | real | Y coordinate, in yards. |
| `pos_z` | real | Z coordinate (height), in yards. |
| `orientation` | real | Direction faced on arrival, in radians. |

## spell_pet_aura

Auras a pet gets while its master has a spell.

- **Key:** `spell_id`, `effect_index`, `pet_creature_id`, `expansion_mask`.

| Column | Type | Meaning |
|---|---|---|
| `spell_id` | integer | The spell of the master: a row of [`spell`](spell.md). |
| `effect_index` | integer | The effect of that spell that gives the aura, 0 to 2. *WotLK* |
| `pet_creature_id` | integer | The pet: a row of `creature_template`. 0 = any pet that has no row of its own. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `aura_spell_id` | integer | The aura the pet gets: a row of [`spell`](spell.md). |

## Related tables

| Table | What it holds |
|---|---|
| [`spell`](spell.md) | The spells and their effects. |
| `creature_template`, [`gameobject_template`](gameobject_template.md) | The kinds of targets. |
| `creature`, `gameobject`, `string_id` | The placed targets and their tags. |
