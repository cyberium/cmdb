# battleground_template

One row per kind of battleground or arena: how many players per team, the levels, where each team starts. [`battlemaster`](#battlemaster) gives the creatures that offer them, and [`battleground_event`](#battleground_event) names the groups of creatures and game objects that a battleground shows or hides as the fight goes.

- **Key:** `id`.
- **Expansions:** `battleground_template` holds the identifier only; the values are in [`battleground_template_version`](#battleground_template_version), one row per version: see [Tables with versions](../concepts.md#tables-with-versions).

| Column | Type | Meaning |
|---|---|---|
| `id` | integer | Kind of battleground: 1 Alterac Valley, 2 Warsong Gulch, 3 Arathi Basin, 4 Nagrand Arena, 5 Blade's Edge Arena, 6 all arenas, 7 Eye of the Storm, 8 Ruins of Lordaeron, 9 Strand of the Ancients, 10 Dalaran Sewers, 11 Ring of Valor, 30 Isle of Conquest, 32 random battleground. The numbers of the game client's [BattlemasterList](../client/BattlemasterList.md) (TBC, WotLK). |

## battleground_template_version

- **Key:** `battleground_template_id`, `expansion_mask`.

A column marked *Vanilla, TBC* does not exist in WotLK.

| Column | Type | Meaning |
|---|---|---|
| `battleground_template_id` | integer | The battleground. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `min_players_per_team` | integer | Players needed in each team to start. |
| `max_players_per_team` | integer | Most players in each team. |
| `min_level` | integer | Lowest level. *Vanilla, TBC* (WotLK reads the levels from the game client's [PvPDifficulty](../client/PvPDifficulty.md)). |
| `max_level` | integer | Highest level. *Vanilla, TBC* |
| `alliance_start_loc_id` | integer, optional | Where the Alliance team starts: a location of [`world_safe_loc`](world_safe_loc.md). Empty = none (allowed for the arena and random kinds only). |
| `horde_start_loc_id` | integer, optional | Where the Horde team starts. Empty = none (same). |
| `start_max_dist` | real | Before the fight begins, a player farther than this from the starting point of the team is sent back to it, in yards. 0 = no limit. |
| `player_skin_loot_id` | integer, optional | Items found on the body of a dead enemy player when it is looted, for example the insignia in Alterac Valley: the rows of [`loot_item`](../tables/loot_item.md) with `loot_type = 'reference'` and this id. Empty = none. |

## battlemaster

The battlemasters: the creatures that put players in the queue of a battleground.

- **Key:** `creature_id`, `expansion_mask`: one row per version.

| Column | Type | Meaning |
|---|---|---|
| `creature_id` | integer | The creature: a row of [`creature_template`](../tables/creature_template.md). |
| `expansion_mask` | integer | Expansions this row counts for. |
| `battleground_template_id` | integer | The battleground it offers. |

## battleground_event

In a battleground, creatures and game objects ([`creature_battleground`](../tables/creature.md#creature_battleground), [`gameobject_battleground`](../tables/gameobject.md#gameobject_battleground)) belong to events: `event_1` names a thing of the battleground, for example a flag or a base, and `event_2` one of its states. For each `event_1`, one state at a time is shown; showing another one removes the previous one. This table names each pair.

- **Key:** `map_id`, `event_1`, `event_2`, `expansion_mask`: one row per version.

| Column | Type | Meaning |
|---|---|---|
| `map_id` | integer | Map of the battleground: a row of [Map](../client/Map.md). |
| `event_1` | integer | The thing. 254 = the doors, 253 = the arena buffs; 255 = none. |
| `event_2` | integer | Its state. 255 = none. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `description` | text, optional | Description, for humans. |

## Related tables

| Table | What it holds |
|---|---|
| `creature_battleground`, `gameobject_battleground` | The creatures and game objects of each event. |
| [`world_safe_loc`](world_safe_loc.md) | The starting points. |
| `loot_item` | The items of `player_skin_loot_id`. |
