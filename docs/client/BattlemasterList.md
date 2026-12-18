# BattlemasterList (game client file)

`BattlemasterList.dbc` is a file of the game client, not of the database. It lists the kinds of battlegrounds and arenas that a battlemaster offers, with their maps and levels. Its numbers are the kinds of battleground of the database.

**Used by:** [`battleground_template.id`](../tables/battleground_template.md).

TBC and WotLK only: the Vanilla 1.12.1 client has no such file.

## What a row holds

| Field | Meaning |
|---|---|
| ID | The kind of battleground: the number stored in the database. |
| MapID (8 fields) | Maps of the kind: a row of [Map](Map.md) each. One map for a battleground or an arena; several for "All Arenas" and "Random Battleground". Unused fields hold 0 in TBC, −1 in WotLK. |
| InstanceType | 3 battleground, 4 arena. |
| MinLevel, MaxLevel | Levels of the players it is open to. The TBC server uses them when the row of `battleground_template_version` leaves the levels at 0. In WotLK, the levels of each bracket come from [PvPDifficulty](PvPDifficulty.md). |
| GroupsAllowed | 1 = a group can join together. 1 on every row. |
| Name | Name of the battleground. |
| MaxGroupSize | Largest group that can join together. *WotLK* |
| HolidayWorldState | World state that the WotLK server sets during the weekend of this battleground. 0 = none. *WotLK* |

In TBC 2.4.3, two fields that WoWDBDefs leaves unnamed (just after MaxLevel) hold the most players in a team, which the TBC server uses when `battleground_template_version` leaves the numbers of players at 0, and the number of levels in each bracket: the brackets start at MinLevel, and the game client shows their level ranges from this number.

## The kinds

| ID | TBC 2.4.3 | WotLK 3.3.5a | Kind | Maps | Levels (TBC) | Levels (WotLK) | Players per team (TBC) | Levels per bracket (TBC) |
|---|---|---|---|---|---|---|---|---|
| 1 | Alterac Valley | Alterac Valley | battleground | 30 | 51–70 | 51–80 | 40 | 10 |
| 2 | Warsong Gulch | Warsong Gulch | battleground | 489 | 10–70 | 10–80 | 10 | 10 |
| 3 | Arathi Basin | Arathi Basin | battleground | 529 | 20–70 | 20–80 | 15 | 10 |
| 4 | Nagrand Arena | Nagrand Arena | arena | 559 | 10–70 | 10–80 | 5 | 5 |
| 5 | Blade's Edge Arena | Blade's Edge Arena | arena | 562 | 10–70 | 10–80 | 5 | 5 |
| 6 | All Arenas | All Arenas | arena | 559, 562, 572; WotLK adds 617, 618 | 10–70 | 10–80 | 5 | 5 |
| 7 | Eye of the Storm | Eye of the Storm | battleground | 566 | 61–70 | 61–80 | 15 | 9 |
| 8 | Ruins of Lordaeron | Ruins of Lordaeron | arena | 572 | 10–70 | 10–80 | 5 | 5 |
| 9 | — | Strand of the Ancients | battleground | 607 | — | 71–80 | — | — |
| 10 | — | Dalaran Sewers | arena | 617 | — | 10–80 | — | — |
| 11 | — | The Ring of Valor | arena | 618 | — | 10–80 | — | — |
| 30 | — | Isle of Conquest | battleground | 628 | — | 71–80 | — | — |
| 32 | — | Random Battleground | battleground | 30, 489, 529, 566, 607, 628 | — | 0–0 | — | — |

The file gives the Random Battleground levels 0 to 0: the WotLK server replaces them with 10 to 80 when it loads the file.

Field names: [WoWDBDefs, BattlemasterList](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/BattlemasterList.dbd).
