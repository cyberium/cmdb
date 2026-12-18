# Map (game client file)

`Map.dbc` is a file of the game client, not of the database. It lists the maps of the world: the continents, the instances (dungeons, raids, battlegrounds, arenas), the ships and zeppelins, and some test maps. Every position of the database is on one of these maps. The database only stores the number of a map.

**Used by:**

- [`creature.map_id`](../tables/creature.md#creature), [`gameobject.map_id`](../tables/gameobject.md#gameobject): where a creature or a game object appears.
- [`instance_template.map_id`, `parent_map_id`](../tables/instance_template.md); `instance_template.reset_delay_days` = 0 makes the TBC server use the reset time of this file (see below).
- [`instance_ghost_entrance.map_id`, `ghost_map_id`](../tables/instance_template.md#instance_ghost_entrance), [`instance_access.map_id`](../tables/instance_template.md#instance_access), [`instance_encounter_version.map_id`](../tables/instance_template.md#instance_encounter_version).
- [`areatrigger_teleport_version.target_map_id`](../tables/areatrigger_teleport.md#destination).
- [`battleground_event.map_id`](../tables/battleground_template.md#battleground_event).
- [`game_tele.map_id`](../tables/command.md#game_tele).
- [`item_template.map_id`](../tables/item_template.md#who-can-use-it).
- [`player_create_info.map_id`](../tables/player_create_info.md).
- [`quest_poi.map_id`](../tables/quest_poi.md), [`quest_template.point_map_id`](../tables/quest_template.md#point-of-the-quest).
- [`spell_target_position.map_id`](../tables/spell_implicit_target.md#spell_target_position).
- [`world_safe_loc_version.map_id`](../tables/world_safe_loc.md#world_safe_loc_version), and [`graveyard_zone.ghost_zone_id`](../tables/world_safe_loc.md#graveyard_zone) when `link_kind` is 1.
- [`achievement_criteria_requirement`](../tables/achievement_reward.md#achievement_criteria_requirement) of type 24.

0 is a map too: Eastern Kingdoms.

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| Directory | Folder of the map's terrain in the game data. |
| InstanceType | Kind of map: 0 the open world (continents, ships and zeppelins, test maps), 1 dungeon, 2 raid, 3 battleground, 4 arena. |
| PVP | 1 on the battleground maps and on Azshara Crater. |
| MapName | Name of the map. |
| AreaTableID | Main zone of the map: a row of [AreaTable](AreaTable.md). 0 for the continents. |
| MapDescription0, MapDescription1 | Two descriptions of the map, filled for the battlegrounds. |
| LoadingScreenID | Loading screen shown when entering the map. |
| CorpseMapID, Corpse (2 fields) | Where the ghost of a player who died in the instance goes: the map (−1 = none) and the x and y of the entrance. The TBC and WotLK servers read it here; the Vanilla server reads [`instance_ghost_entrance`](../tables/instance_template.md#instance_ghost_entrance). *TBC, WotLK* |
| ExpansionID | Expansion the player's account needs to enter the map: 0 the original game, 1 TBC, 2 WotLK. *TBC, WotLK* |
| Flags | 0x100: the difficulty of the raid can be changed from inside (Icecrown Citadel, The Ruby Sanctum). *WotLK* |

In TBC 2.4.3, two fields that WoWDBDefs leaves unnamed (just after Corpse) hold the reset times of the instance, in seconds: the first for a raid (604,800 = 7 days for most raids, 259,200 = 3 days for Zul'Gurub, Ruins of Ahn'Qiraj and Zul'Aman, 432,000 = 5 days for Onyxia's Lair), the second for the heroic mode of a dungeon (86,400 = 1 day). The TBC server uses them when `instance_template.reset_delay_days` is 0. WotLK 3.3.5a holds these times in [MapDifficulty](MapDifficulty.md).

In 1.12.1, WoWDBDefs names two fields otherwise: `MapType` is PVP, `ParentMapID` is AreaTableID.

## The maps

Names are those of the files. The expansion needed is the same in TBC and WotLK unless both are given.

| ID | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a | Kind | Expansion needed (TBC, WotLK) |
|---|---|---|---|---|---|
| 0 | Eastern Kingdoms | Eastern Kingdoms | Eastern Kingdoms | world | 0 |
| 1 | Kalimdor | Kalimdor | Kalimdor | world | 0 |
| 13 | Testing | Testing | Testing | world | 0 |
| 25 | Scott Test | Scott Test | Scott Test | world | 0 |
| 29 | CashTest | CashTest | — | dungeon | 0 |
| 30 | Alterac Valley | Alterac Valley | Alterac Valley | battleground | 0 |
| 33 | Shadowfang Keep | Shadowfang Keep | Shadowfang Keep | dungeon | 0 |
| 34 | Stormwind Stockade | Stormwind Stockade | Stormwind Stockade | dungeon | 0 |
| 35 | &lt;unused&gt;StormwindPrison | &lt;unused&gt;StormwindPrison | &lt;unused&gt;StormwindPrison | world | 0 |
| 36 | Deadmines | Deadmines | Deadmines | dungeon | 0 |
| 37 | Azshara Crater | Azshara Crater | Azshara Crater | world | 0 |
| 42 | Collin's Test | Collin's Test | Collin's Test | world | 0 |
| 43 | Wailing Caverns | Wailing Caverns | Wailing Caverns | dungeon | 0 |
| 44 | &lt;unused&gt; Monastery | &lt;unused&gt; Monastery | &lt;unused&gt; Monastery | dungeon | 0 |
| 47 | Razorfen Kraul | Razorfen Kraul | Razorfen Kraul | dungeon | 0 |
| 48 | Blackfathom Deeps | Blackfathom Deeps | Blackfathom Deeps | dungeon | 0 |
| 70 | Uldaman | Uldaman | Uldaman | dungeon | 0 |
| 90 | Gnomeregan | Gnomeregan | Gnomeregan | dungeon | 0 |
| 109 | Sunken Temple | Sunken Temple | Sunken Temple | dungeon | 0 |
| 129 | Razorfen Downs | Razorfen Downs | Razorfen Downs | dungeon | 0 |
| 169 | Emerald Dream | Emerald Dream | Emerald Dream | raid | 0 |
| 189 | Scarlet Monastery | Scarlet Monastery | Scarlet Monastery | dungeon | 0 |
| 209 | Zul'Farrak | Zul'Farrak | Zul'Farrak | dungeon | 0 |
| 229 | Blackrock Spire | Blackrock Spire | Blackrock Spire | dungeon | 0 |
| 230 | Blackrock Depths | Blackrock Depths | Blackrock Depths | dungeon | 0 |
| 249 | Onyxia's Lair | Onyxia's Lair | Onyxia's Lair | raid | 0 |
| 269 | Caverns of Time | Opening of the Dark Portal | Opening of the Dark Portal | dungeon | 1 |
| 289 | Scholomance | Scholomance | Scholomance | dungeon | 0 |
| 309 | Zul'Gurub | Zul'Gurub | Zul'Gurub | raid | 0 |
| 329 | Stratholme | Stratholme | Stratholme | dungeon | 0 |
| 349 | Maraudon | Maraudon | Maraudon | dungeon | 0 |
| 369 | Deeprun Tram | Deeprun Tram | Deeprun Tram | world | 0 |
| 389 | Ragefire Chasm | Ragefire Chasm | Ragefire Chasm | dungeon | 0 |
| 409 | Molten Core | Molten Core | Molten Core | raid | 0 |
| 429 | Dire Maul | Dire Maul | Dire Maul | dungeon | 0 |
| 449 | Alliance PVP Barracks | Alliance PVP Barracks | Alliance PVP Barracks | world | 0 |
| 450 | Horde PVP Barracks | Horde PVP Barracks | Horde PVP Barracks | world | 0 |
| 451 | Development Land | Development Land | Development Land | world | 0 in TBC, 2 in WotLK |
| 469 | Blackwing Lair | Blackwing Lair | Blackwing Lair | raid | 0 |
| 489 | Warsong Gulch | Warsong Gulch | Warsong Gulch | battleground | 0 |
| 509 | Ruins of Ahn'Qiraj | Ruins of Ahn'Qiraj | Ruins of Ahn'Qiraj | raid | 0 |
| 529 | Arathi Basin | Arathi Basin | Arathi Basin | battleground | 0 |
| 530 | — | Outland | Outland | world | 1 |
| 531 | Ahn'Qiraj Temple | Ahn'Qiraj Temple | Ahn'Qiraj Temple | raid | 0 |
| 532 | — | Karazhan | Karazhan | raid | 1 |
| 533 | Naxxramas | Naxxramas | Naxxramas | raid | 0 in TBC, 2 in WotLK |
| 534 | — | The Battle for Mount Hyjal | The Battle for Mount Hyjal | raid | 1 |
| 540 | — | Hellfire Citadel: The Shattered Halls | Hellfire Citadel: The Shattered Halls | dungeon | 1 |
| 542 | — | Hellfire Citadel: The Blood Furnace | Hellfire Citadel: The Blood Furnace | dungeon | 1 |
| 543 | — | Hellfire Citadel: Ramparts | Hellfire Citadel: Ramparts | dungeon | 1 |
| 544 | — | Magtheridon's Lair | Magtheridon's Lair | raid | 1 |
| 545 | — | Coilfang: The Steamvault | Coilfang: The Steamvault | dungeon | 1 |
| 546 | — | Coilfang: The Underbog | Coilfang: The Underbog | dungeon | 1 |
| 547 | — | Coilfang: The Slave Pens | Coilfang: The Slave Pens | dungeon | 1 |
| 548 | — | Coilfang: Serpentshrine Cavern | Coilfang: Serpentshrine Cavern | raid | 1 |
| 550 | — | Tempest Keep | Tempest Keep | raid | 1 |
| 552 | — | Tempest Keep: The Arcatraz | Tempest Keep: The Arcatraz | dungeon | 1 |
| 553 | — | Tempest Keep: The Botanica | Tempest Keep: The Botanica | dungeon | 1 |
| 554 | — | Tempest Keep: The Mechanar | Tempest Keep: The Mechanar | dungeon | 1 |
| 555 | — | Auchindoun: Shadow Labyrinth | Auchindoun: Shadow Labyrinth | dungeon | 1 |
| 556 | — | Auchindoun: Sethekk Halls | Auchindoun: Sethekk Halls | dungeon | 1 |
| 557 | — | Auchindoun: Mana-Tombs | Auchindoun: Mana-Tombs | dungeon | 1 |
| 558 | — | Auchindoun: Auchenai Crypts | Auchindoun: Auchenai Crypts | dungeon | 1 |
| 559 | — | Nagrand Arena | Nagrand Arena | arena | 0 |
| 560 | — | The Escape From Durnholde | The Escape From Durnholde | dungeon | 1 |
| 562 | — | Blade's Edge Arena | Blade's Edge Arena | arena | 0 |
| 564 | — | Black Temple | Black Temple | raid | 1 |
| 565 | — | Gruul's Lair | Gruul's Lair | raid | 1 |
| 566 | — | Eye of the Storm | Eye of the Storm | battleground | 1 |
| 568 | — | Zul'Aman | Zul'Aman | raid | 1 |
| 571 | — | — | Northrend | world | 2 |
| 572 | — | Ruins of Lordaeron | Ruins of Lordaeron | arena | 0 |
| 573 | — | — | ExteriorTest | world | 2 |
| 574 | — | — | Utgarde Keep | dungeon | 2 |
| 575 | — | — | Utgarde Pinnacle | dungeon | 2 |
| 576 | — | — | The Nexus | dungeon | 2 |
| 578 | — | — | The Oculus | dungeon | 2 |
| 580 | — | The Sunwell | The Sunwell | raid | 1 |
| 582 | — | Transport: Rut'theran to Auberdine | Transport: Rut'theran to Auberdine | world | 0 |
| 584 | — | Transport: Menethil to Theramore | Transport: Menethil to Theramore | world | 0 |
| 585 | — | Magister's Terrace | Magister's Terrace | dungeon | 1 |
| 586 | — | Transport: Exodar to Auberdine | Transport: Exodar to Auberdine | world | 0 |
| 587 | — | Transport: Feathermoon Ferry | Transport: Feathermoon Ferry | world | 0 |
| 588 | — | Transport: Menethil to Auberdine | Transport: Menethil to Auberdine | world | 0 |
| 589 | — | Transport: Orgrimmar to Grom'Gol | Transport: Orgrimmar to Grom'Gol | world | 0 |
| 590 | — | Transport: Grom'Gol to Undercity | Transport: Grom'Gol to Undercity | world | 0 |
| 591 | — | Transport: Undercity to Orgrimmar | Transport: Undercity to Orgrimmar | world | 0 |
| 592 | — | — | Transport: Borean Tundra Test | world | 0 |
| 593 | — | Transport: Booty Bay to Ratchet | Transport: Booty Bay to Ratchet | world | 0 |
| 594 | — | — | Transport: Howling Fjord Sister Mercy (Quest) | world | 2 |
| 595 | — | — | The Culling of Stratholme | dungeon | 2 |
| 596 | — | — | Transport: Naglfar | world | 2 |
| 597 | — | — | Craig Test | world | 0 |
| 598 | — | Sunwell Fix (Unused) | Sunwell Fix (Unused) | dungeon | 1 |
| 599 | — | — | Halls of Stone | dungeon | 2 |
| 600 | — | — | Drak'Tharon Keep | dungeon | 2 |
| 601 | — | — | Azjol-Nerub | dungeon | 2 |
| 602 | — | — | Halls of Lightning | dungeon | 2 |
| 603 | — | — | Ulduar | raid | 2 |
| 604 | — | — | Gundrak | dungeon | 2 |
| 605 | — | — | Development Land (non-weighted textures) | world | 0 |
| 606 | — | — | QA and DVD | world | 2 |
| 607 | — | — | Strand of the Ancients | battleground | 2 |
| 608 | — | — | Violet Hold | dungeon | 2 |
| 609 | — | — | Ebon Hold | world | 2 |
| 610 | — | — | Transport: Tirisfal to Vengeance Landing | world | 0 |
| 612 | — | — | Transport: Menethil to Valgarde | world | 0 |
| 613 | — | — | Transport: Orgrimmar to Warsong Hold | world | 0 |
| 614 | — | — | Transport: Stormwind to Valiance Keep | world | 0 |
| 615 | — | — | The Obsidian Sanctum | raid | 2 |
| 616 | — | — | The Eye of Eternity | raid | 2 |
| 617 | — | — | Dalaran Sewers | arena | 0 |
| 618 | — | — | The Ring of Valor | arena | 0 |
| 619 | — | — | Ahn'kahet: The Old Kingdom | dungeon | 2 |
| 620 | — | — | Transport: Moa'ki to Unu'pe | world | 2 |
| 621 | — | — | Transport: Moa'ki to Kamagua | world | 2 |
| 622 | — | — | Transport: Orgrim's Hammer | world | 2 |
| 623 | — | — | Transport: The Skybreaker | world | 2 |
| 624 | — | — | Vault of Archavon | raid | 2 |
| 628 | — | — | Isle of Conquest | battleground | 2 |
| 631 | — | — | Icecrown Citadel | raid | 2 |
| 632 | — | — | The Forge of Souls | dungeon | 2 |
| 641 | — | — | Transport: Alliance Airship BG | world | 2 |
| 642 | — | — | Transport: HordeAirshipBG | world | 2 |
| 647 | — | — | Transport: Orgrimmar to Thunder Bluff | world | 2 |
| 649 | — | — | Trial of the Crusader | raid | 2 |
| 650 | — | — | Trial of the Champion | dungeon | 2 |
| 658 | — | — | Pit of Saron | dungeon | 2 |
| 668 | — | — | Halls of Reflection | dungeon | 2 |
| 672 | — | — | Transport: The Skybreaker (Icecrown Citadel Raid) | world | 2 |
| 673 | — | — | Transport: Orgrim's Hammer (Icecrown Citadel Raid) | world | 2 |
| 712 | — | — | Transport: The Skybreaker (IC Dungeon) | world | 2 |
| 713 | — | — | Transport: Orgrim's Hammer (IC Dungeon) | world | 2 |
| 718 | — | — | Trasnport: The Mighty Wind (Icecrown Citadel Raid) | world | 2 |
| 723 | — | — | Stormwind | world | 0 |
| 724 | — | — | The Ruby Sanctum | raid | 2 |

Field names: [WoWDBDefs, Map](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/Map.dbd).
