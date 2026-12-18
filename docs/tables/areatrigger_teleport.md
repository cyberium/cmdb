# areatrigger_teleport

An area trigger is a place of the world defined by the game client, a row of [AreaTrigger](../client/AreaTrigger.md): the client tells the server when a player walks into it. These tables say what such a place does. `areatrigger_teleport` sends the player to another place, usually through the portal of an instance; [`areatrigger_tavern`](#areatrigger_tavern) marks an inn; [`areatrigger_quest`](#areatrigger_quest) completes a quest objective.

- **Key:** `id`.
- **Expansions:** `areatrigger_teleport` holds the identifier only; the destination and the requirements are in [`areatrigger_teleport_version`](#areatrigger_teleport_version), one row per version: see [Tables with versions](../concepts.md#tables-with-versions).

| Column | Type | Meaning |
|---|---|---|
| `id` | integer | The area trigger: a row of [AreaTrigger](../client/AreaTrigger.md). |

## areatrigger_teleport_version

Where the trigger sends the player, and what the player needs. Besides these columns, a raid instance asks for a raid group, and the harder difficulties ask for the maximum level of the expansion of the map (unless the server is set otherwise). A game master passes these checks and those of the level, the items and the quests, but not the condition.

- **Key:** `areatrigger_teleport_id`, `expansion_mask`.

A column marked *TBC, WotLK* or *Vanilla, TBC* does not exist in the other expansions.

| Column | Type | Meaning |
|---|---|---|
| `areatrigger_teleport_id` | integer | The trigger. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `name` | text, optional | Name, for humans. |

### Destination

| Column | Type | Meaning |
|---|---|---|
| `target_map_id` | integer | Map of the destination: a row of [Map](../client/Map.md). |
| `target_x`, `target_y`, `target_z` | real | Position of the destination, in yards. |
| `target_orientation` | real | Direction the player faces on arrival, in radians. |

### Requirements

| Column | Type | Meaning |
|---|---|---|
| `required_level` | integer | Lowest level. 0 = none. |
| `required_item_id` | integer, optional | Item the player must carry, for example a key: a row of [`item_template`](../tables/item_template.md). Empty = none. |
| `required_item_2_id` | integer, optional | Another item accepted instead of `required_item_id`. Empty = none. |
| `required_quest_id` | integer, optional | Quest the player must have turned in: a row of [`quest_template`](quest_template.md). In TBC and WotLK, for the normal difficulty only. Empty = none. |
| `heroic_key_id` | integer, optional | Item the player must carry to enter in a harder difficulty: the heroic dungeons, and in WotLK also the raids of 25 players or heroic. Empty = none. *TBC, WotLK* |
| `heroic_key_2_id` | integer, optional | Another item accepted instead of `heroic_key_id`. Empty = none. *TBC, WotLK* |
| `required_quest_heroic_id` | integer, optional | Quest the player must have turned in to enter in a harder difficulty. Empty = none. *TBC, WotLK* |
| `condition_id` | integer, optional | Another requirement: a row of [`conditions`](conditions.md), with the player as target. Empty = none. |
| `failed_text` | text, optional | Message shown to a player who does not meet the requirements (level, item, quest, raid group, condition). It may hold a number marker, filled with the level, item or quest asked. Other languages: [`areatrigger_teleport_locale`](../tables/translations.md). Empty = the server's default message. *Vanilla, TBC* |

## areatrigger_tavern

The triggers of the inns: a player inside is resting, and gains rested experience.

- **Key:** `areatrigger_id`, `expansion_mask`: one row per version.

| Column | Type | Meaning |
|---|---|---|
| `areatrigger_id` | integer | The area trigger: a row of [AreaTrigger](../client/AreaTrigger.md). |
| `expansion_mask` | integer | Expansions this row counts for. |
| `name` | text, optional | Name, for humans. |

## areatrigger_quest

The triggers that complete the exploration objective of a quest: the objective is done when a player who has the quest in progress walks into the trigger.

- **Key:** `areatrigger_id`, `expansion_mask`: one row per version. A trigger completes one quest.

| Column | Type | Meaning |
|---|---|---|
| `areatrigger_id` | integer | The area trigger: a row of [AreaTrigger](../client/AreaTrigger.md). |
| `expansion_mask` | integer | Expansions this row counts for. |
| `quest_id` | integer | The quest: a row of [`quest_template`](quest_template.md). |

## Related tables

| Table | What it holds |
|---|---|
| `areatrigger_teleport_locale` | `failed_text` in other languages. |
| [`instance_template`](instance_template.md) | The instances the portals lead to. |
| [`quest_template`](quest_template.md) | The quests; `end_text` is the line of an exploration objective. |
| [`conditions`](conditions.md) | The requirement of `condition_id`. |
