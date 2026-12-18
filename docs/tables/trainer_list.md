# trainer_list

Lists of spells taught by trainers. A list is either shared by several trainers or made for a single creature; [`creature_trainer_list`](#creature_trainer_list) says which lists each trainer teaches.

- **Key:** `id`.
- **Numbers:** a list made for a single creature is numbered 1,000,000 + the creature's `entry`; the lower numbers are shared lists. See [Identifiers](../concepts.md#identifiers).
- **Expansions:** the rows of `trainer_list_spell` and `creature_trainer_list` count for the expansions of their `expansion_mask`: see [Tables with versions](../concepts.md#tables-with-versions).

| Column | Type | Meaning |
|---|---|---|
| `id` | integer | Identifier of the list. |

## trainer_list_spell

The spells of a list.

- **Key:** `trainer_list_id`, `spell_id`, `expansion_mask`.

| Column | Type | Meaning |
|---|---|---|
| `trainer_list_id` | integer | The list (`trainer_list.id`). |
| `spell_id` | integer | The spell taught, or a spell whose effect teaches it: a row of [`spell`](spell.md). |
| `expansion_mask` | integer | Expansions this row counts for. |
| `spell_cost` | integer | Price of the lesson, in copper (1 gold = 10,000 copper). |
| `required_skill` | integer | Skill the player needs (professions, weapons, riding…): a row of [SkillLine](../client/SkillLine.md). 0 = none. |
| `required_skill_value` | integer | Value of that skill the player needs. |
| `required_level` | integer | Level the player needs. 0 = the level the spell taught asks for. |
| `required_ability_1` | integer, optional | A spell the player must already know: a row of [`spell`](spell.md). Empty = none. |
| `required_ability_2` | integer, optional | A second spell the player must know. Empty = none. |
| `required_ability_3` | integer, optional | A third spell the player must know. Empty = none. |
| `condition_id` | integer, optional | Condition for the spell to be offered: a row of [`conditions`](../tables/conditions.md). Empty = always. |

## creature_trainer_list

The lists each trainer teaches. A trainer can teach two lists: its own and a shared one.

- **Key:** `creature_id`, `trainer_list_id`.

| Column | Type | Meaning |
|---|---|---|
| `creature_id` | integer | The trainer: a row of [`creature_template`](../tables/creature_template.md). It needs the trainer bit of `npc_flags`. |
| `trainer_list_id` | integer | The list it teaches (`trainer_list.id`). |
| `expansion_mask` | integer | Expansions this row counts for. |

## Related tables

| Table | What it holds |
|---|---|
| `creature_template` | The trainers (`npc_flags`) and who they serve (`trainer_type`, `trainer_class`, `trainer_race`, `trainer_spell_id`). |
| [`trainer_greeting`](../tables/creature_quest_greeting.md#trainer_greeting) | Text a trainer says at the top of its list. |
| [`spell_chain`](spell_chain.md) | Ranks of the spells, and spells needed before a rank. |
| `conditions` | Conditions of the spells. |
