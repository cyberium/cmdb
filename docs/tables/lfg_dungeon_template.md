# lfg_dungeon_template

The dungeons of the dungeon finder: where the group arrives when the finder teleports it into the dungeon. The dungeons themselves come from the game client's [LFGDungeons](../client/LFGDungeons.md); [`lfg_dungeon_reward`](#lfg_dungeon_reward) gives the rewards of the random and seasonal dungeons.

- **Key:** `dungeon_id`, `expansion_mask`.
- **Expansions:** WotLK only. Each row counts for the expansions of its `expansion_mask`: see [Tables with versions](../concepts.md#tables-with-versions).

| Column | Type | Meaning |
|---|---|---|
| `dungeon_id` | integer | The dungeon: a row of [LFGDungeons](../client/LFGDungeons.md). |
| `expansion_mask` | integer | Expansions this row counts for. |
| `name` | text, optional | Name, for humans. |
| `pos_x`, `pos_y`, `pos_z` | real | Arrival point, in yards. |
| `orientation` | real | Direction faced on arrival, in radians. |

## lfg_dungeon_reward

The rewards of the random and seasonal dungeons of the finder, by level. They are quests that the server completes for the player at the end of the dungeon, so that the player gets their rewards.

- **Key:** `dungeon_id`, `max_level`, `expansion_mask`. For a player, the server takes the row with the lowest `max_level` that is not below the player's level.

| Column | Type | Meaning |
|---|---|---|
| `dungeon_id` | integer | The random or seasonal dungeon the player queued for: a row of [LFGDungeons](../client/LFGDungeons.md). |
| `max_level` | integer | Highest level of the players this row is for. 0 = the highest level of the server. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `first_quest_id` | integer | Quest completed for the first run, as long as the player can still do it (once a day for a daily quest): a row of [`quest_template`](quest_template.md). |
| `other_quest_id` | integer, optional | Quest completed for the next runs. Empty = no reward for them. |

## Related tables

| Table | What it holds |
|---|---|
| [`instance_access`](instance_template.md#instance_access) | What a player needs before the finder offers a dungeon. |
| [`instance_encounter_version`](instance_template.md#instance_encounter_version) | `last_encounter_dungeon`: the encounter that ends a dungeon of the finder. |
