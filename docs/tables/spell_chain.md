# spell_chain

The ranks of spells: *Fireball* rank 1, rank 2… Each rank is a spell of its own; this table links them into a chain. Learning spells together is in [`spell_learn_spell`](#spell_learn_spell).

- **Key:** `spell_id`, `expansion_mask`.
- **Expansions:** a row counts for the expansions of its `expansion_mask`: see [Tables with versions](../concepts.md#tables-with-versions). The same is true of `spell_learn_spell`.
- The servers also find some chains in the files of the game client (the ranks of talents, for example); this table holds the others.

Several tables give a value only for the first rank of a chain and the servers use it for the higher ranks too: [`spell_proc` and `spell_proc_item_enchant`](spell_proc.md), [`spell_affect`](spell.md#spell_affect), and `cone_degrees` and the threat columns of [`spell`](spell.md).

| Column | Type | Meaning |
|---|---|---|
| `spell_id` | integer | The spell of this rank: a row of [`spell`](spell.md). |
| `expansion_mask` | integer | Expansions this row counts for. |
| `prev_spell_id` | integer, optional | The rank just below. Empty = this is the first rank. |
| `first_spell_id` | integer | The first rank of the chain. |
| `chain_rank` | integer | Number of the rank, from 1. |
| `required_spell_id` | integer, optional | A spell of another chain that a player must know to learn this rank. Empty = none. |

## spell_learn_spell

Spells a player learns at the same time as another spell. Spells whose effect teaches another spell are already known to the servers; this table adds the others.

- **Key:** `spell_id`, `learned_spell_id`, `expansion_mask`.

| Column | Type | Meaning |
|---|---|---|
| `spell_id` | integer | The spell learned first: a row of [`spell`](spell.md). |
| `learned_spell_id` | integer | The spell learned with it: a row of [`spell`](spell.md). |
| `expansion_mask` | integer | Expansions this row counts for. |
| `active` | integer | 1 = shown in the spellbook. 0 = learned, but hidden. |

## Related tables

| Table | What it holds |
|---|---|
| [`spell`](spell.md) | The spells. |
| [`trainer_list_spell`](trainer_list.md#trainer_list_spell) | Where the ranks are taught. |
