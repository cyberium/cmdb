# QuestInfo (game client file)

`QuestInfo.dbc` is a file of the game client, not of the database. It lists the types of quests that the quest log shows next to the quest name: group, PvP, raid, dungeon… The database only stores the number of a type.

**Used by:** [`quest_template.quest_type`](../tables/quest_template.md#identity). 0 = a normal quest, with no row.

The servers do not read this file.

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| InfoName | Name of the type, as the quest log shows it. |

## The types

| ID | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|
| 1 | Elite | Group | Group |
| 21 | Life | Life | Life |
| 41 | PvP | PvP | PvP |
| 62 | Raid | Raid | Raid |
| 81 | Dungeon | Dungeon | Dungeon |
| 82 | World Event | World Event | World Event |
| 83 | Legendary | Legendary | Legendary |
| 84 | — | Escort | Escort |
| 85 | — | Heroic | Heroic |
| 88 | — | — | Raid (10) |
| 89 | — | — | Raid (25) |

Type 1 is named *Elite* in Vanilla, *Group* from TBC on.

Field names: [WoWDBDefs, QuestInfo](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/QuestInfo.dbd).
