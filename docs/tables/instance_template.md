# instance_template

One row per instance map (dungeon, raid, battleground or arena map): the values the server needs beyond those of the game client's [Map](../client/Map.md). The other tables of this page hold where the ghost of a dead player is sent (Vanilla), what the dungeon finder requires (WotLK), and the boss encounters of the instances.

- **Key:** `map_id`, `expansion_mask`.
- **Expansions:** one row per version: each row counts for the expansions of its `expansion_mask`. See [Tables with versions](../concepts.md#tables-with-versions).

A column marked *Vanilla, TBC* does not exist in WotLK.

| Column | Type | Meaning |
|---|---|---|
| `map_id` | integer | The instance map: a row of [Map](../client/Map.md). |
| `expansion_mask` | integer | Expansions this row counts for. |
| `parent_map_id` | integer | Instance in which this one has its entrance, when it is not on a continent: a row of [Map](../client/Map.md). 0 = none. |
| `level_min` | integer | Lowest level: a player under it cannot be summoned into the instance. |
| `level_max` | integer | Highest level: a player over it cannot be summoned into the instance. 0 = no limit. |
| `max_players` | integer | Most players inside at the same time: when it is full, no one else enters. *Vanilla, TBC* (WotLK reads it from the game client's [MapDifficulty](../client/MapDifficulty.md)). |
| `reset_delay_days` | integer | Days between two resets of the instance, the same for all the players. 0: in Vanilla, no such reset; in TBC, the reset time of the game client's [Map](../client/Map.md) is used. *Vanilla, TBC* (WotLK reads it from [MapDifficulty](../client/MapDifficulty.md)). |
| `mount_allowed` | integer | 1 = players can ride mounts inside. |

## instance_ghost_entrance

Where the ghost of a player who died in the instance is sent: the entrance outside. Only the Vanilla server reads it; the TBC and WotLK servers read it from the game client's [Map](../client/Map.md).

- **Key:** `map_id`, `expansion_mask`.
- **Expansions:** Vanilla only.

| Column | Type | Meaning |
|---|---|---|
| `map_id` | integer | The instance map: a row of [Map](../client/Map.md). |
| `expansion_mask` | integer | Expansions this row counts for. |
| `ghost_map_id` | integer | Map of the entrance: a row of [Map](../client/Map.md). 0 is a map too (Eastern Kingdoms). |
| `pos_x`, `pos_y` | real | Position of the entrance on that map, in yards. The height is taken from the ground. |

## instance_access

What a player needs to enter an instance in a given difficulty. The WotLK server reads it in the dungeon finder only, where it checks the item level, the achievement, the quests and the items; it takes the levels from the game client.

- **Key:** `map_id`, `difficulty`, `expansion_mask`.
- **Expansions:** WotLK only.

| Column | Type | Meaning |
|---|---|---|
| `map_id` | integer | The instance map: a row of [Map](../client/Map.md). |
| `difficulty` | integer | Difficulty. A dungeon: 0 normal, 1 heroic. A raid: 0 for 10 players, 1 for 25 players, 2 for 10 players heroic, 3 for 25 players heroic. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `level_min` | integer | Lowest level. |
| `level_max` | integer | Highest level. 0 = no limit. |
| `item_level` | integer | Lowest average item level of the player's equipment. 0 = none. |
| `item_id` | integer, optional | Item the player must carry: a row of [`item_template`](../tables/item_template.md). Empty = none. |
| `item_2_id` | integer, optional | Another item accepted instead of `item_id`. Empty = none. |
| `quest_done_alliance_id` | integer, optional | Quest an Alliance player must have turned in: a row of [`quest_template`](quest_template.md). Empty = none. |
| `quest_done_horde_id` | integer, optional | Quest a Horde player must have turned in. Empty = none. |
| `completed_achievement_id` | integer, optional | Achievement the player must have: a row of [Achievement](../client/Achievement.md). Empty = none. |
| `quest_failed_text` | text, optional | Message for a player who lacks the quest. Empty = none. |
| `comment` | text, optional | Comment for humans. |

## instance_encounter

The boss encounters of the instances. `instance_encounter` holds the identifier only; the values are in [`instance_encounter_version`](#instance_encounter_version), one row per version.

- **Key:** `id`.

| Column | Type | Meaning |
|---|---|---|
| `id` | integer | Identifier of the encounter: the game's number, as in the file [DungeonEncounter](../client/DungeonEncounter.md) of the WotLK game client. The three servers read the encounters from this table. |

## instance_encounter_version

An encounter, and what completes it. The server keeps, for each instance, which of its encounters are done; conditions of type 31 test it.

- **Key:** `instance_encounter_id`, `expansion_mask`.

| Column | Type | Meaning |
|---|---|---|
| `instance_encounter_id` | integer | The encounter. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `name` | text | Name of the encounter, in English. Other languages: [`instance_encounter_locale`](../tables/translations.md). |
| `map_id` | integer | Map of the encounter: a row of [Map](../client/Map.md). |
| `difficulty` | integer | Difficulty in which this encounter counts, numbered as `instance_access.difficulty`. |
| `encounter_data` | integer | Order of the encounter in the instance. |
| `encounter_index` | integer | Bit of the encounter, 0 to 31, among the encounters done in the instance. |
| `complete_worldstate_id` | integer | World state set to 1 when the encounter is done. 0 = none: the server sets a world state of its own. |
| `spell_icon_id` | integer | Icon of the encounter: a row of [SpellIcon](../client/SpellIcon.md). |
| `credit_type` | integer, optional | What completes the encounter: 0 killing the creature `credit_entry`, 1 casting the spell `credit_entry`, 2 the script of the instance. Empty = nothing completes it by itself. |
| `credit_entry` | integer, optional | The creature (a row of [`creature_template`](../tables/creature_template.md)) or the spell (a row of [`spell`](../tables/spell.md)) of `credit_type`; with a script, a number that the script uses. Empty when `credit_type` is empty. |
| `last_encounter_dungeon` | integer, optional | When this is the last encounter of a dungeon of the dungeon finder: that dungeon, a row of [LFGDungeons](../client/LFGDungeons.md); completing the encounter gives its rewards (WotLK). 0 = none. Empty when `credit_type` is empty. |

## Related tables

| Table | What it holds |
|---|---|
| `instance_encounter_locale` | Names of the encounters in other languages. |
| [`areatrigger_teleport_version`](areatrigger_teleport.md#areatrigger_teleport_version) | The portals into the instances, and what they require. |
| [`lfg_dungeon_template`](lfg_dungeon_template.md) | The dungeons of the dungeon finder (WotLK). |
| [`conditions`](conditions.md) | Type 31 tests the encounters done. |
