# spell_group

Groups of spells whose auras do not stack together on one target, for example the blessings of a paladin or the different kinds of armor of a mage. Each group has a rule, which can change with the expansion.

- **Key:** `id`.
- **Expansions:** the rows of `spell_group_version` and `spell_group_spell` count for the expansions of their `expansion_mask`: see [Tables with versions](../concepts.md#tables-with-versions).

| Column | Type | Meaning |
|---|---|---|
| `id` | integer | Identifier of the group, 1 to 64. The servers use groups 3 (food that makes a player *well fed*) and 8 (auras) in their own code. |

## spell_group_version

The rule of a group, for each expansion.

- **Key:** `spell_group_id`, `expansion_mask`.

| Column | Type | Meaning |
|---|---|---|
| `spell_group_id` | integer | The group (`spell_group.id`). |
| `expansion_mask` | integer | Expansions this rule counts for. |
| `stack_rule` | integer | 1 = a target can have only one spell of the group. 2 = a target can have one spell of the group from each caster. |
| `name` | text, optional | Name of the group, for humans. |

## spell_group_spell

The spells of a group.

- **Key:** `spell_group_id`, `spell_id`.

| Column | Type | Meaning |
|---|---|---|
| `spell_group_id` | integer | The group (`spell_group.id`). |
| `spell_id` | integer | A spell of the group: a row of [`spell`](spell.md). |
| `expansion_mask` | integer | Expansions this row counts for. |

## Related tables

| Table | What it holds |
|---|---|
| [`spell`](spell.md) | The spells, and `elixir_mask` for the elixirs. |
