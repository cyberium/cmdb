# spell_area

Spells tied to a place: an aura given to players who enter a zone (often while a quest is in progress), or a spell that can be cast only there. When a spell has rows here, it can be cast only where one of its rows fits, and its aura goes away when none fits any more. The groups of zones used by [`spell.area_id`](../tables/spell.md) in WotLK are in [`area_group`](#area_group).

- **Key:** `id`, a number with no meaning of its own.
- **Expansions:** a row counts for the expansions of its `expansion_mask`: see [Tables with versions](../concepts.md#tables-with-versions).
- **Flags:** a *flags* column holds named bits. A bit means the same thing in every expansion. The names are listed in [Flags](../FLAGS.md).

## When a row fits

A row fits a player when all its requirements are met: the zone, the aura, and either its condition or, when it has none, the quests, the race and the gender. **When `condition_id` is set, the servers check only the condition: `quest_start_id`, `quest_start_active`, `quest_end_id`, `race_mask` and `gender` are then not read.**

| Column | Type | Meaning |
|---|---|---|
| `id` | integer | Identifier of the row. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `spell_id` | integer | The spell: a row of [`spell`](spell.md). |
| `area_id` | integer | The zone or area: a row of [AreaTable](../client/AreaTable.md). 0 = anywhere. |
| `quest_start_id` | integer, optional | Quest the player must have turned in (or have in progress, see below): a row of [`quest_template`](../tables/quest_template.md). Empty = none. |
| `quest_start_active` | integer | 1 = the quest of `quest_start_id` may also be in progress. 0 = it must be turned in. |
| `quest_end_id` | integer, optional | Quest the player must not have turned in yet: a row of `quest_template`. Empty = none. |
| `condition_id` | integer, optional | Condition the player must meet: a row of [`conditions`](../tables/conditions.md). Empty = none (the quests, race and gender are checked instead). |
| `aura_spell_id` | integer | Aura the player must have (a spell number) or must not have (minus a spell number). 0 = none. |
| `race_mask` | flags, optional | Races the row is for. Empty = every race. |
| `gender` | integer | Gender the row is for: 0 male, 1 female, 2 both. |
| `autocast` | integer | 1 = the server casts the spell on the player when the row fits. 0 = the server does not cast it: the row only allows it. |

## area_group

Groups of zones, used by `spell.area_id` in WotLK: the spell can be cast in any zone of the group, or of the groups chained after it. It is the file `AreaGroup.dbc` of the game client, which the WotLK server reads from the database. *WotLK*

- **Key:** `id`, `expansion_mask`.

| Column | Type | Meaning |
|---|---|---|
| `id` | integer | Identifier of the group, as in the game client. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `area_id_1` to `area_id_6` | integer | The zones or areas of the group: rows of [AreaTable](../client/AreaTable.md). 0 = empty place. |
| `next_group_id` | integer | Next group of the chain: another `id` of this table. 0 = end of the chain. |

## Related tables

| Table | What it holds |
|---|---|
| [`spell`](spell.md) | The spells, and `area_id`, another limit on where they are cast. |
| `quest_template` | The quests of the requirements. |
| `conditions` | The conditions of the rows. |
