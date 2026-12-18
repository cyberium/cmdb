# MapDifficulty (game client file)

`MapDifficulty.dbc` is a file of the game client, not of the database. It lists the difficulties of each instance map (normal and heroic dungeons, raids of 10 and 25 players), with the most players inside, the time between two resets, and the message shown when a player may not enter.

**Used by:** [`instance_template.max_players` and `reset_delay_days`](../tables/instance_template.md): these columns exist in Vanilla and TBC only; the WotLK server reads the same values from this file. The difficulties of [`instance_access`](../tables/instance_template.md#instance_access) and [`instance_encounter_version`](../tables/instance_template.md#instance_encounter_version) are numbered as here.

WotLK only: the Vanilla 1.12.1 and TBC 2.4.3 clients have no such file.

## What a row holds

| Field | Meaning |
|---|---|
| ID | Number of the row. |
| MapID | The map: a row of [Map](Map.md). |
| Difficulty | For a dungeon: 0 normal, 1 heroic. For a raid: 0 10 players (or its only size, like the 40 players of Molten Core), 1 25 players, 2 10 players heroic, 3 25 players heroic. |
| Message | Text shown when a player may not enter: "You must be level 80 and in a raid group", "Heroic Difficulty requires the Key of Time."… Empty = none. |
| RaidDuration | Time between two resets of the instance, the same for all players, in seconds (604,800 = 7 days). 0 = no fixed reset. |
| MaxPlayers | Most players inside at the same time. 0 = not given (some heroic modes, and the maps that are not dungeons or raids). |
| Difficultystring | Name of the difficulty for the game client's interface: `DUNGEON_DIFFICULTY_5PLAYER_HEROIC`, `RAID_DIFFICULTY_25PLAYER`… |

## The rows

The file has 187 rows, for 134 maps. The continents, battlegrounds and arenas have rows too, with 0 players and no reset. The dungeons and raids, by difficulty (most players, then the time between two resets):

| Map | Name | 0 | 1 | 2 | 3 |
|---|---|---|---|---|---|
| 33 | Shadowfang Keep (dungeon) | 5 | — | — | — |
| 34 | Stormwind Stockade (dungeon) | 5 | — | — | — |
| 36 | Deadmines (dungeon) | 5 | — | — | — |
| 43 | Wailing Caverns (dungeon) | 5 | — | — | — |
| 44 | &lt;unused&gt; Monastery (dungeon) | 10 | — | — | — |
| 47 | Razorfen Kraul (dungeon) | 5 | — | — | — |
| 48 | Blackfathom Deeps (dungeon) | 5 | — | — | — |
| 70 | Uldaman (dungeon) | 5 | — | — | — |
| 90 | Gnomeregan (dungeon) | 5 | — | — | — |
| 109 | Sunken Temple (dungeon) | 5 | — | — | — |
| 129 | Razorfen Downs (dungeon) | 5 | — | — | — |
| 169 | Emerald Dream (raid) | 40 | — | — | — |
| 189 | Scarlet Monastery (dungeon) | 5 | — | — | — |
| 209 | Zul'Farrak (dungeon) | 5 | — | — | — |
| 229 | Blackrock Spire (dungeon) | 15 | — | — | — |
| 230 | Blackrock Depths (dungeon) | 5 | — | — | — |
| 249 | Onyxia's Lair (raid) | 10, 7 days | 25, 7 days | — | — |
| 269 | Opening of the Dark Portal (dungeon) | 5 | 5, 1 day | — | — |
| 289 | Scholomance (dungeon) | 5 | — | — | — |
| 309 | Zul'Gurub (raid) | 20, 3 days | — | — | — |
| 329 | Stratholme (dungeon) | 5 | — | — | — |
| 349 | Maraudon (dungeon) | 5 | — | — | — |
| 389 | Ragefire Chasm (dungeon) | 5 | — | — | — |
| 409 | Molten Core (raid) | 40, 7 days | — | — | — |
| 429 | Dire Maul (dungeon) | 5 | — | — | — |
| 469 | Blackwing Lair (raid) | 40, 7 days | — | — | — |
| 509 | Ruins of Ahn'Qiraj (raid) | 20, 3 days | — | — | — |
| 531 | Ahn'Qiraj Temple (raid) | 40, 7 days | — | — | — |
| 532 | Karazhan (raid) | 10, 7 days | — | — | — |
| 533 | Naxxramas (raid) | 10, 7 days | 25, 7 days | — | — |
| 534 | The Battle for Mount Hyjal (raid) | 25, 7 days | — | — | — |
| 540 | Hellfire Citadel: The Shattered Halls (dungeon) | 5 | 5, 1 day | — | — |
| 542 | Hellfire Citadel: The Blood Furnace (dungeon) | 5 | 5, 1 day | — | — |
| 543 | Hellfire Citadel: Ramparts (dungeon) | 5 | 5, 1 day | — | — |
| 544 | Magtheridon's Lair (raid) | 25, 7 days | — | — | — |
| 545 | Coilfang: The Steamvault (dungeon) | 5 | 5, 1 day | — | — |
| 546 | Coilfang: The Underbog (dungeon) | 5 | 5, 1 day | — | — |
| 547 | Coilfang: The Slave Pens (dungeon) | 5 | 5, 1 day | — | — |
| 548 | Coilfang: Serpentshrine Cavern (raid) | 25, 7 days | — | — | — |
| 550 | Tempest Keep (raid) | 25, 7 days | — | — | — |
| 552 | Tempest Keep: The Arcatraz (dungeon) | 5 | 5, 1 day | — | — |
| 553 | Tempest Keep: The Botanica (dungeon) | 5 | 0, 1 day | — | — |
| 554 | Tempest Keep: The Mechanar (dungeon) | 5 | 0, 1 day | — | — |
| 555 | Auchindoun: Shadow Labyrinth (dungeon) | 5 | 5, 1 day | — | — |
| 556 | Auchindoun: Sethekk Halls (dungeon) | 5 | 5, 1 day | — | — |
| 557 | Auchindoun: Mana-Tombs (dungeon) | 5 | 5, 1 day | — | — |
| 558 | Auchindoun: Auchenai Crypts (dungeon) | 5 | 5, 1 day | — | — |
| 560 | The Escape From Durnholde (dungeon) | 5 | 5, 1 day | — | — |
| 564 | Black Temple (raid) | 25, 7 days | — | — | — |
| 565 | Gruul's Lair (raid) | 25, 7 days | — | — | — |
| 568 | Zul'Aman (raid) | 10, 3 days | — | — | — |
| 574 | Utgarde Keep (dungeon) | 5 | 5, 1 day | — | — |
| 575 | Utgarde Pinnacle (dungeon) | 5 | 5, 1 day | — | — |
| 576 | The Nexus (dungeon) | 5 | 5, 1 day | — | — |
| 578 | The Oculus (dungeon) | 5 | 5, 1 day | — | — |
| 580 | The Sunwell (raid) | 25, 7 days | — | — | — |
| 585 | Magister's Terrace (dungeon) | 5 | 5, 1 day | — | — |
| 595 | The Culling of Stratholme (dungeon) | 5 | 5, 1 day | — | — |
| 598 | Sunwell Fix (Unused) (dungeon) | 5 | 0, 1 day | — | — |
| 599 | Halls of Stone (dungeon) | 5 | 5, 1 day | — | — |
| 600 | Drak'Tharon Keep (dungeon) | 5 | 5, 1 day | — | — |
| 601 | Azjol-Nerub (dungeon) | 5 | 5, 1 day | — | — |
| 602 | Halls of Lightning (dungeon) | 5 | 5, 1 day | — | — |
| 603 | Ulduar (raid) | 10, 7 days | 25, 7 days | — | — |
| 604 | Gundrak (dungeon) | 5 | 5, 1 day | — | — |
| 608 | Violet Hold (dungeon) | 5 | 5, 1 day | — | — |
| 615 | The Obsidian Sanctum (raid) | 10, 7 days | 25, 7 days | — | — |
| 616 | The Eye of Eternity (raid) | 10, 7 days | 25, 7 days | — | — |
| 619 | Ahn'kahet: The Old Kingdom (dungeon) | 5 | 5, 1 day | — | — |
| 624 | Vault of Archavon (raid) | 10, 7 days | 25, 7 days | — | — |
| 631 | Icecrown Citadel (raid) | 10, 7 days | 25, 7 days | 10, 7 days | 25, 7 days |
| 632 | The Forge of Souls (dungeon) | 5 | 5, 1 day | — | — |
| 649 | Trial of the Crusader (raid) | 10, 7 days | 25, 7 days | 10, 7 days | 25, 7 days |
| 650 | Trial of the Champion (dungeon) | 5 | 5, 1 day | — | — |
| 658 | Pit of Saron (dungeon) | 5 | 5, 1 day | — | — |
| 668 | Halls of Reflection (dungeon) | 5 | 5, 1 day | — | — |
| 724 | The Ruby Sanctum (raid) | 10, 7 days | 25, 7 days | 10, 7 days | 25, 7 days |

Field names: [WoWDBDefs, MapDifficulty](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/MapDifficulty.dbd).
