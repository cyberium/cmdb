# creature_resistance

Magic resistances of a creature: one row per school where it has a resistance. A school without a row has no resistance. Armor, the resistance to physical damage, comes from its base statistics ([`creature_classlevelstats`](creature_classlevelstats.md)).

- **Key:** `creature_id`, `school`, `expansion_mask`.
- **Expansions:** each row counts for the expansions of its `expansion_mask`: see [Tables with versions](../concepts.md#tables-with-versions).

| Column | Type | Meaning |
|---|---|---|
| `creature_id` | integer | The creature: a row of [`creature_template`](creature_template.md). |
| `school` | integer | 1 holy, 2 fire, 3 nature, 4 frost, 5 shadow, 6 arcane. |
| `expansion_mask` | integer | Expansions of this version. |
| `resistance` | integer | Resistance to this school. A negative value makes the creature weaker against it. |

## Related tables

| Table | What it holds |
|---|---|
| [`creature_template`](creature_template.md) | The creature, with its immunities to schools (`school_immune_mask`). |
| [`creature_immunity`](creature_immunity.md) | Sets of immunities. |
