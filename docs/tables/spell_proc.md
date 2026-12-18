# spell_proc

More conditions for an aura that triggers (a *proc*): which spells can set it off, how often, and on which results. The game data of the spell gives the base: `proc_flags`, `proc_chance` and `proc_charges` of [`spell`](spell.md#auras-and-procs). A row here refines it.

- **Key:** `spell_id`, `expansion_mask`.
- **Expansions:** a row counts for the expansions of its `expansion_mask`: see [Tables with versions](../concepts.md#tables-with-versions). The same is true of `spell_proc_item_enchant`.
- **Ranks:** a row given for the first rank of a spell also counts for its higher ranks that have no row of their own (see [`spell_chain`](spell_chain.md)).
- **Flags:** a *flags* column holds named bits. A bit means the same thing in every expansion. The names are listed in [Flags](../FLAGS.md).

A column marked *TBC, WotLK* or *WotLK* does not exist in the older expansions.

## Which spells set it off

| Column | Type | Meaning |
|---|---|---|
| `spell_id` | integer | The aura that triggers: a row of [`spell`](spell.md). |
| `expansion_mask` | integer | Expansions this row counts for. |
| `school_mask` | flags | Schools the spell that sets it off must have: physical, holy, fire… 0 = any. |
| `spell_family_name` | integer | Family the spell that sets it off must belong to, as in [`spell.spell_family_name`](../tables/spell.md). 0 = any. |
| `family_mask_a_0` | integer | For effect 0 of the aura: bits 0 to 31 of the family mask (`spell_family_flags_0`) of the spells that can set it off. |
| `family_mask_a_1` | integer | For effect 0: bits 32 to 63 of the same mask. |
| `family_mask_a_2` | integer | For effect 0: bits 64 to 95 of the same mask. *WotLK* |
| `family_mask_b_0`, `family_mask_b_1` | integer | The same for effect 1. |
| `family_mask_b_2` | integer | The same for effect 1. *WotLK* |
| `family_mask_c_0`, `family_mask_c_1` | integer | The same for effect 2. |
| `family_mask_c_2` | integer | The same for effect 2. *WotLK* |

A family mask of 0 for an effect = this row sets no limit for that effect: the family mask in the game data of the aura still applies, unless `school_mask` is set. The masks use the bits of each expansion.

## When and how often

| Column | Type | Meaning |
|---|---|---|
| `proc_flags` | flags | Events that make it trigger: dealing a melee hit, being hit by a spell, killing… They replace those of the spell. 0 = the spell's own. |
| `proc_ex` | flags | Results that make it trigger: a critical hit, a dodge, a parry, a block, an absorb… 0 = a normal hit, a critical hit or the end of a cast. |
| `ppm_rate` | real | Average number of triggers per minute: the chance then depends on the speed of the weapon. Used only by the attacker. 0 = the chance below. |
| `custom_chance` | real | Chance to trigger, in percent, instead of `spell.proc_chance`. 0 = the spell's own. |
| `cooldown` | integer | Shortest time between two triggers, in milliseconds. 0 = none. |

## spell_proc_item_enchant

How often the enchantment of a weapon triggers. The row is named by the spell the enchantment casts when it triggers, given for its first rank; it also counts for the higher ranks.

- **Key:** `enchant_id`, `expansion_mask`.

| Column | Type | Meaning |
|---|---|---|
| `enchant_id` | integer | The spell cast by the enchantment (for example *Holy Strength* for Crusader): a row of [`spell`](spell.md), its first rank. Despite the name, it is not the number of the enchantment. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `ppm_rate` | real | Average number of triggers per minute: the chance of each hit depends on the speed of the weapon. |

## Related tables

| Table | What it holds |
|---|---|
| [`spell`](spell.md) | The auras, their base events, chance and charges. |
| [`spell_chain`](spell_chain.md) | The ranks of the spells. |
