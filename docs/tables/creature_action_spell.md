# creature_action_spell

The spells a player gets on the action bar when controlling a creature (mind control, possession, vehicle), and the spells a pet casts by itself.

- **Key:** `creature_id`, `bar_kind`, `set_id`, `slot`, `expansion_mask`.
- **Expansions:** each row counts for the expansions of its `expansion_mask`: see [Tables with versions](../concepts.md#tables-with-versions).

## creature_action_spell

The buttons of a creature's bar. A creature has two kinds of bars: its own spells (`template`), in sets, and a bar that replaces them while a player controls it (`charmed`). A creature without a `charmed` bar shows its current `template` set. Passive spells of the bar are cast on the creature instead of being shown.

| Column | Type | Meaning |
|---|---|---|
| `creature_id` | integer | The creature: a row of [`creature_template`](creature_template.md). |
| `bar_kind` | text | `template`: the creature's spells; `charmed`: the bar it gets while a player controls it. |
| `set_id` | integer | Set of a `template` bar: 0 = the set it has when it appears; a script can switch it to another set. Always 0 for `charmed`. |
| `slot` | integer | Place of the button. `template`: 1 to 10, 1 = first button. `charmed`: 0 = first button. |
| `expansion_mask` | integer | Expansions of this version. |
| `action_type` | text | [`spell`](../tables/spell.md): a spell button; `attack`: the melee attack button. |
| `spell_id` | integer, optional | The spell: a row of `spell`. Empty for an `attack` button. |

## pet_autocast_spell

Spells a pet casts by itself, without an order from its master (for example the imp's Blood Pact).

- **Key:** `creature_id`, `spell_id`, `expansion_mask`.

| Column | Type | Meaning |
|---|---|---|
| `creature_id` | integer | The pet: a row of [`creature_template`](creature_template.md). |
| `spell_id` | integer | The spell: a row of `spell`. |
| `expansion_mask` | integer | Expansions of this version. |
| `target_id` | integer | Target of the spell: 0 none given, 1 the pet's current target, 2 the pet itself. Other numbers point to targeting rules of the servers' scripts, which are not in this database. |
| `comment` | text, optional | Free note for contributors. |

## Related tables

| Table | What it holds |
|---|---|
| [`creature_template`](creature_template.md) | The creature; `pet_spell_data_id` gives the spells of a pet from the game client. |
