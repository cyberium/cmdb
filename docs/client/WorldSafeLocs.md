# WorldSafeLocs (game client file)

`WorldSafeLocs.dbc` is a file of the game client, not of the database. It lists the safe locations of the world: the graveyards where the ghost of a dead player appears, and the points where the teams enter or come back to life in the battlegrounds. No server reads it: the three servers read the table [`world_safe_loc`](../tables/world_safe_loc.md) instead, which keeps the numbers of this file.

**Used by:** [`world_safe_loc.id`](../tables/world_safe_loc.md).

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number of the location. |
| Continent | Map: a row of [Map](Map.md). |
| Loc (3 fields) | Position: x, y, z, in yards. |
| AreaName | Name of the location, for humans. |

## The rows

| | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|
| Rows | 122 | 491 | 685 |
| Highest ID | 927 | 1,298 | 1,720 |

Some rows. A location may move, change map or disappear from one expansion to the next:

| ID | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|
| 1 | Stormwind (map 0) | Stormwind (map 0) | Stormwind (map 0) |
| 4 | Westfall, Sentinel Hill (map 0) | Westfall, Sentinel Hill (map 0) | Westfall, Sentinel Hill (map 0) |
| 10 | The Barrens, The Crossroads (map 1) | The Barrens, The Crossroads (map 1) | The Barrens, The Crossroads (map 1) |
| 31 | Desolace, Ghost Walker Post (map 1) | Desolace, Ghost Walker Post (map 1) | Desolace, Ethel Rethor (map 1, another place) |
| 549 | Programmer Isle (map 0) | Programmer Isle (map 451) | Programmer Isle (map 451) |
| 632 | Burning Steppes, Flame Crest (map 0) | Burning Steppes, Flame Crest (map 0) | — |
| 769 | Warsong Gulch - Alliance Enter Loc (map 489) | Warsong Gulch - Alliance Enter Loc (map 489) | Warsong Gulch - Alliance Enter Loc (map 489) |
| 770 | Warsong Gulch - Horde Enter Loc (map 489) | Warsong Gulch - Horde Enter Loc (map 489) | Warsong Gulch - Horde Enter Loc (map 489) |

Field names: [WoWDBDefs, WorldSafeLocs](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/WorldSafeLocs.dbd).
