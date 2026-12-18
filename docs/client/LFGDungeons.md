# LFGDungeons (game client file)

`LFGDungeons.dbc` is a file of the game client, not of the database. In WotLK it lists what the dungeon finder offers: the dungeons, heroic dungeons and raids, the random dungeons, and the zones. Vanilla and TBC have the file too, for the older Looking For Group tool, but the database only uses it for the WotLK dungeon finder. The database only stores the number of a row.

**Used by:** [`lfg_dungeon_template.dungeon_id`](../tables/lfg_dungeon_template.md), [`lfg_dungeon_reward.dungeon_id`](../tables/lfg_dungeon_template.md#lfg_dungeon_reward), [`instance_encounter_version.last_encounter_dungeon`](../tables/instance_template.md#instance_encounter_version).

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| Name | Name of the dungeon, raid or zone. |
| MinLevel, MaxLevel | Levels of the players it is offered to. |
| TypeID | 1 dungeon, 2 raid, 4 zone, 5 heroic dungeon (in Vanilla: battleground), 6 random dungeon (WotLK). |
| Faction | Team it is offered to: 0 Horde, 1 Alliance, −1 both. |
| Target_level, Target_level_min, Target_level_max | Level the dungeon is made for, and its range. *WotLK* |
| MapID | The map: a row of [Map](Map.md). −1 for most zones, 0 for a random dungeon. *WotLK* |
| Difficulty | 0 normal, 1 heroic (or 25 players for a raid); 2 and 3 for the heroic modes of Trial of the Crusader. *WotLK* |
| Flags | Bits; 0x4 = a dungeon of a holiday (seasonal). *WotLK* |
| ExpansionLevel | Expansion of the dungeon: 0 the original game, 1 TBC, 2 WotLK. *TBC, WotLK* |
| Group_ID | Heading under which the finder lists it, a row of the client file `LFGDungeonGroup`: Classic Dungeons, Burning Crusade Heroic, World Events… 0 = none. *WotLK* |

## The rows

| | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|
| Rows | 67 | 123 | 195 |

In WotLK 3.3.5a: 64 dungeons, 32 heroic dungeons, 35 raids, 59 zones, 5 random dungeons. Rows 1 and 2 have the same numbers in the three files, but most dungeons have another number in Vanilla: Ragefire Chasm is 3 in Vanilla, 4 in TBC and WotLK; Deadmines is 5, then 6.

The random and seasonal dungeons, those of [`lfg_dungeon_reward`](../tables/lfg_dungeon_template.md#lfg_dungeon_reward) (WotLK 3.3.5a):

| ID | Name | Type | Levels |
|---|---|---|---|
| 258 | Random Classic Dungeon | random | 15–58 |
| 259 | Random Burning Crusade Dungeon | random | 59–68 |
| 260 | Random Burning Crusade Heroic | random | 70–73 |
| 261 | Random Lich King Dungeon | random | 69–80 |
| 262 | Random Lich King Heroic | random | 80–83 |
| 285 | The Headless Horseman | dungeon of a holiday | 78–82 |
| 286 | The Frost Lord Ahune | dungeon of a holiday | 78–82 |
| 287 | Coren Direbrew | dungeon of a holiday | 78–82 |
| 288 | The Crown Chemical Co. | dungeon of a holiday | 78–82 |

Some dungeons (WotLK 3.3.5a): 4 Ragefire Chasm (map 389, Horde only), 202 Utgarde Keep (map 574) and 242 its heroic mode, 279 and 280 Icecrown Citadel (map 631, 10 and 25 players).

Field names: [WoWDBDefs, LFGDungeons](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/LFGDungeons.dbd).
