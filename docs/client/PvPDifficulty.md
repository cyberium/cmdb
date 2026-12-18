# PvPDifficulty (game client file)

`PvpDifficulty.dbc` is a file of the game client, not of the database. It lists the level brackets of each battleground and arena: players are matched with others of their bracket. The WotLK server finds here the bracket of a player, and the levels of each battle it starts.

**Used by:** [`battleground_template_version.min_level` and `max_level`](../tables/battleground_template.md#battleground_template_version): these columns exist in Vanilla and TBC only; in WotLK the levels come from this file, and the lowest and highest levels of a kind of battleground from [BattlemasterList](BattlemasterList.md).

WotLK only: the Vanilla 1.12.1 and TBC 2.4.3 clients have no such file.

## What a row holds

| Field | Meaning |
|---|---|
| ID | Number of the row. |
| MapID | The battleground or arena map: a row of [Map](Map.md). |
| RangeIndex | Number of the bracket in this map, from 0. |
| MinLevel, MaxLevel | Levels of the bracket. |
| Difficulty | A number per bracket: 0 on most maps; 0 to 3 for Alterac Valley, 0 to 2 for Strand of the Ancients and Isle of Conquest. |

## The brackets

The file has 108 rows (WotLK 3.3.5a):

| Map | Name | Brackets (RangeIndex 0, 1, 2…) |
|---|---|---|
| 30 | Alterac Valley | 51–60, 61–70, 71–79, 80–85 |
| 489 | Warsong Gulch | 10–19, 20–29, 30–39, 40–49, 50–59, 60–69, 70–79, 80–85 |
| 529 | Arathi Basin | 20–29, 30–39, 40–49, 50–59, 60–69, 70–79, 80–85 |
| 566 | Eye of the Storm | 61–69, 70–79, 80–85 |
| 607 | Strand of the Ancients | 71–79, 80–84, 85–85 |
| 628 | Isle of Conquest | 71–79, 80–84, 85–89 |
| 559, 562, 572, 617, 618 | The five arenas | 16 brackets of 5 levels each: 10–14, 15–19… 80–84, 85–89 |

Field names: [WoWDBDefs, PVPDifficulty](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/PVPDifficulty.dbd).
