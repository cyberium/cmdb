# creature_immunity

Sets of immunities of a creature. Set 0 is applied when the creature appears. A script can switch the creature to another set, which then replaces the first one.

- **Key:** `creature_id`, `set_id`, `immunity_type`, `immunity_value`.
- **Expansions:** `expansion_mask` says in which expansions the row exists: see [Tables with versions](../concepts.md#tables-with-versions).

| Column | Type | Meaning |
|---|---|---|
| `creature_id` | integer | The creature: a row of [`creature_template`](creature_template.md). |
| `set_id` | integer | Number of the set. 0 = the set applied when the creature appears. |
| `immunity_type` | integer | Kind of immunity: 0 a spell effect, 1 an aura type, 2 every spell of some magic schools, 3 the damage of some magic schools, 4 a dispel type, 5 a mechanic (stun, fear…). |
| `immunity_value` | integer | What the creature is immune to, depending on `immunity_type`: the number of a spell effect, of an aura type, of a dispel type or of a mechanic; for 2 and 3, a mask of magic schools (bit *n* = school *n* of [`creature_template.damage_school`](../tables/creature_template.md)). The numbers are those the game uses in the expansions of the row. |
| `expansion_mask` | integer | Expansions where the row exists. |

## Related tables

| Table | What it holds |
|---|---|
| [`creature_template`](creature_template.md) | Fixed immunities: `mechanic_immune_mask`, `school_immune_mask`, `immunity_flags`. |
| [`creature_resistance`](creature_resistance.md) | Magic resistances. |
