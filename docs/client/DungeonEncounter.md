# DungeonEncounter (game client file)

`DungeonEncounter.dbc` is a file of the game client, not of the database. It lists the boss encounters of the dungeons and raids, one row per encounter and difficulty. No server reads it: the three servers read the encounters from [`instance_encounter`](../tables/instance_template.md#instance_encounter), which keeps the numbers of this file.

**Used by:** [`instance_encounter.id`](../tables/instance_template.md#instance_encounter).

WotLK only: the Vanilla 1.12.1 and TBC 2.4.3 clients have no such file.

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number of the encounter. |
| MapID | Map of the encounter: a row of [Map](Map.md). |
| Difficulty | Difficulty in which the encounter counts, numbered as in [MapDifficulty](MapDifficulty.md): for a dungeon 0 normal, 1 heroic; for a raid 0 10 players (or its only size, like the 40 players of Molten Core), 1 25 players, 2 10 players heroic, 3 25 players heroic. An encounter fought in two difficulties has two rows. |
| OrderIndex | Order of the encounter in the instance. |
| Bit | Bit of the encounter, 0 to 31, among the encounters done in the instance. |
| Name | Name of the encounter. |
| SpellIconID | Icon of the encounter. 0 on every row of 3.3.5a. |

## The rows

The file has 612 rows: 428 of difficulty 0, 174 of difficulty 1, 5 of difficulty 2, 5 of difficulty 3. Some of them:

| ID | Map | Difficulty | OrderIndex | Bit | Name |
|---|---|---|---|---|---|
| 161 | 36 Deadmines | 0 | 0 | 0 | Rhahk'zor |
| 167 | 36 Deadmines | 0 | 1000 | 6 | Edwin VanCleef |
| 663 | 409 Molten Core | 0 | 0 | 0 | Lucifron |
| 672 | 409 Molten Core | 0 | 9000 | 9 | Ragnaros |
| 845 | 631 Icecrown Citadel | 0 | 0 | 0 | Lord Marrowgar |
| 857 | 631 Icecrown Citadel | 1 | 0 | 0 | Lord Marrowgar |

Field names: [WoWDBDefs, DungeonEncounter](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/DungeonEncounter.dbd).
