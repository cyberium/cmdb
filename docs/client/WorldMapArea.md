# WorldMapArea (game client file)

`WorldMapArea.dbc` is a file of the game client, not of the database. It lists the maps drawn in the world map window: one per continent, one per zone, and in WotLK one per dungeon or raid that has a map. A row says which part of the world the drawing covers. The database only stores the number of a row.

**Used by:** [`quest_poi.area_id`](../tables/quest_poi.md): the map on which the area of a quest is drawn.

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| MapID | The map: a row of [Map](Map.md). |
| AreaID | The zone drawn: a row of [AreaTable](AreaTable.md). 0 = the whole continent. |
| AreaName | Name of the drawing, for humans. |
| LocLeft, LocRight, LocTop, LocBottom | Edges of the drawing, in world coordinates (yards): LocLeft and LocRight are y values, LocTop and LocBottom are x values. |
| DisplayMapID | Continent on whose map the zone is shown, when it is not its own map: the starting zones of the blood elves and the draenei are on map 530 but shown with Eastern Kingdoms (0) or Kalimdor (1). −1 = its own map. *TBC, WotLK* |

## The drawings

The file has 51 rows in Vanilla 1.12.1, 68 in TBC 2.4.3, 108 in WotLK 3.3.5a. Names are those of the file; a row keeps its number, map and zone in every expansion that has it.

| ID | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a | Map | Zone |
|---|---|---|---|---|---|
| 4 | Durotar | Durotar | Durotar | 1 | 14 Durotar |
| 9 | Mulgore | Mulgore | Mulgore | 1 | 215 Mulgore |
| 11 | Barrens | Barrens | Barrens | 1 | 17 The Barrens |
| 13 | Kalimdor | Kalimdor | Kalimdor | 1 | — (the whole continent) |
| 14 | Azeroth | Azeroth | Azeroth | 0 | — (the whole continent) |
| 15 | Alterac | Alterac | Alterac | 0 | 36 Alterac Mountains |
| 16 | Arathi | Arathi | Arathi | 0 | 45 Arathi Highlands |
| 17 | Badlands | Badlands | Badlands | 0 | 3 Badlands |
| 19 | BlastedLands | BlastedLands | BlastedLands | 0 | 4 Blasted Lands |
| 20 | Tirisfal | Tirisfal | Tirisfal | 0 | 85 Tirisfal Glades |
| 21 | Silverpine | Silverpine | Silverpine | 0 | 130 Silverpine Forest |
| 22 | WesternPlaguelands | WesternPlaguelands | WesternPlaguelands | 0 | 28 Western Plaguelands |
| 23 | EasternPlaguelands | EasternPlaguelands | EasternPlaguelands | 0 | 139 Eastern Plaguelands |
| 24 | Hilsbrad | Hilsbrad | Hilsbrad | 0 | 267 Hillsbrad Foothills |
| 26 | Hinterlands | Hinterlands | Hinterlands | 0 | 47 The Hinterlands |
| 27 | DunMorogh | DunMorogh | DunMorogh | 0 | 1 Dun Morogh |
| 28 | SearingGorge | SearingGorge | SearingGorge | 0 | 51 Searing Gorge |
| 29 | BurningSteppes | BurningSteppes | BurningSteppes | 0 | 46 Burning Steppes |
| 30 | Elwynn | Elwynn | Elwynn | 0 | 12 Elwynn Forest |
| 32 | DeadwindPass | DeadwindPass | DeadwindPass | 0 | 41 Deadwind Pass |
| 34 | Duskwood | Duskwood | Duskwood | 0 | 10 Duskwood |
| 35 | LochModan | LochModan | LochModan | 0 | 38 Loch Modan |
| 36 | Redridge | Redridge | Redridge | 0 | 44 Redridge Mountains |
| 37 | Stranglethorn | Stranglethorn | Stranglethorn | 0 | 33 Stranglethorn Vale |
| 38 | SwampOfSorrows | SwampOfSorrows | SwampOfSorrows | 0 | 8 Swamp of Sorrows |
| 39 | Westfall | Westfall | Westfall | 0 | 40 Westfall |
| 40 | Wetlands | Wetlands | Wetlands | 0 | 11 Wetlands |
| 41 | Teldrassil | Teldrassil | Teldrassil | 1 | 141 Teldrassil |
| 42 | Darkshore | Darkshore | Darkshore | 1 | 148 Darkshore |
| 43 | Ashenvale | Ashenvale | Ashenvale | 1 | 331 Ashenvale |
| 61 | ThousandNeedles | ThousandNeedles | ThousandNeedles | 1 | 400 Thousand Needles |
| 81 | StonetalonMountains | StonetalonMountains | StonetalonMountains | 1 | 406 Stonetalon Mountains |
| 101 | Desolace | Desolace | Desolace | 1 | 405 Desolace |
| 121 | Feralas | Feralas | Feralas | 1 | 357 Feralas |
| 141 | Dustwallow | Dustwallow | Dustwallow | 1 | 15 Dustwallow Marsh |
| 161 | Tanaris | Tanaris | Tanaris | 1 | 440 Tanaris |
| 181 | Aszhara | Aszhara | Aszhara | 1 | 16 Azshara |
| 182 | Felwood | Felwood | Felwood | 1 | 361 Felwood |
| 201 | UngoroCrater | UngoroCrater | UngoroCrater | 1 | 490 Un'Goro Crater |
| 241 | Moonglade | Moonglade | Moonglade | 1 | 493 Moonglade |
| 261 | Silithus | Silithus | Silithus | 1 | 1377 Silithus |
| 281 | Winterspring | Winterspring | Winterspring | 1 | 618 Winterspring |
| 301 | Stormwind | Stormwind | Stormwind | 0 | 1519 Stormwind City |
| 321 | Ogrimmar | Ogrimmar | Ogrimmar | 1 | 1637 Orgrimmar |
| 341 | Ironforge | Ironforge | Ironforge | 0 | 1537 Ironforge |
| 362 | ThunderBluff | ThunderBluff | ThunderBluff | 1 | 1638 Thunder Bluff |
| 381 | Darnassis | Darnassis | Darnassis | 1 | 1657 Darnassus |
| 382 | Undercity | Undercity | Undercity | 0 | 1497 Undercity |
| 401 | AlteracValley | AlteracValley | AlteracValley | 30 | 2597 Alterac Valley |
| 443 | WarsongGulch | WarsongGulch | WarsongGulch | 489 | 3277 Warsong Gulch |
| 461 | ArathiBasin | ArathiBasin | ArathiBasin | 529 | 3358 Arathi Basin |
| 462 | — | EversongWoods | EversongWoods | 530 | 3430 Eversong Woods |
| 463 | — | Ghostlands | Ghostlands | 530 | 3433 Ghostlands |
| 464 | — | AzuremystIsle | AzuremystIsle | 530 | 3524 Azuremyst Isle |
| 465 | — | Hellfire | Hellfire | 530 | 3483 Hellfire Peninsula |
| 466 | — | Expansion01 | Expansion01 | 530 | — (the whole continent) |
| 467 | — | Zangarmarsh | Zangarmarsh | 530 | 3521 Zangarmarsh |
| 471 | — | TheExodar | TheExodar | 530 | 3557 The Exodar |
| 473 | — | ShadowmoonValley | ShadowmoonValley | 530 | 3520 Shadowmoon Valley |
| 475 | — | BladesEdgeMountains | BladesEdgeMountains | 530 | 3522 Blade's Edge Mountains |
| 476 | — | BloodmystIsle | BloodmystIsle | 530 | 3525 Bloodmyst Isle |
| 477 | — | Nagrand | Nagrand | 530 | 3518 Nagrand |
| 478 | — | TerokkarForest | TerokkarForest | 530 | 3519 Terokkar Forest |
| 479 | — | Netherstorm | Netherstorm | 530 | 3523 Netherstorm |
| 480 | — | SilvermoonCity | SilvermoonCity | 530 | 3487 Silvermoon City |
| 481 | — | ShattrathCity | ShattrathCity | 530 | 3703 Shattrath City |
| 482 | — | NetherstormArena | NetherstormArena | 566 | 3820 Eye of the Storm |
| 485 | — | — | Northrend | 571 | — (the whole continent) |
| 486 | — | — | BoreanTundra | 571 | 3537 Borean Tundra |
| 488 | — | — | Dragonblight | 571 | 65 Dragonblight |
| 490 | — | — | GrizzlyHills | 571 | 394 Grizzly Hills |
| 491 | — | — | HowlingFjord | 571 | 495 Howling Fjord |
| 492 | — | — | IcecrownGlacier | 571 | 210 Icecrown |
| 493 | — | — | SholazarBasin | 571 | 3711 Sholazar Basin |
| 495 | — | — | TheStormPeaks | 571 | 67 The Storm Peaks |
| 496 | — | — | ZulDrak | 571 | 66 Zul'Drak |
| 499 | — | Sunwell | Sunwell | 530 | 4080 Isle of Quel'Danas |
| 501 | — | — | LakeWintergrasp | 571 | 4197 Wintergrasp |
| 502 | — | — | ScarletEnclave | 609 | 4298 Plaguelands: The Scarlet Enclave |
| 504 | — | — | Dalaran | 571 | 4395 Dalaran |
| 510 | — | — | CrystalsongForest | 571 | 2817 Crystalsong Forest |
| 512 | — | — | StrandoftheAncients | 607 | 4384 Strand of the Ancients |
| 520 | — | — | TheNexus | 576 | 4265 The Nexus |
| 521 | — | — | CoTStratholme | 595 | 4100 The Culling of Stratholme |
| 522 | — | — | Ahnkahet | 619 | 4494 Ahn'kahet: The Old Kingdom |
| 523 | — | — | UtgardeKeep | 574 | 206 Utgarde Keep |
| 524 | — | — | UtgardePinnacle | 575 | 1196 Utgarde Pinnacle |
| 525 | — | — | HallsofLightning | 602 | 4272 Halls of Lightning |
| 526 | — | — | Ulduar77 | 599 | 4264 Halls of Stone |
| 527 | — | — | TheEyeofEternity | 616 | 4500 The Eye of Eternity |
| 528 | — | — | Nexus80 | 578 | 4228 The Oculus |
| 529 | — | — | Ulduar | 603 | 4273 Ulduar |
| 530 | — | — | Gundrak | 604 | 4416 Gundrak |
| 531 | — | — | TheObsidianSanctum | 615 | 4493 The Obsidian Sanctum |
| 532 | — | — | VaultofArchavon | 624 | 4603 Vault of Archavon |
| 533 | — | — | AzjolNerub | 601 | 4277 Azjol-Nerub |
| 534 | — | — | DrakTharonKeep | 600 | 4196 Drak'Tharon Keep |
| 535 | — | — | Naxxramas | 533 | 3456 Naxxramas |
| 536 | — | — | VioletHold | 608 | 4415 The Violet Hold |
| 540 | — | — | IsleofConquest | 628 | 4710 Isle of Conquest |
| 541 | — | — | HrothgarsLanding | 571 | 4742 Hrothgar's Landing |
| 542 | — | — | TheArgentColiseum | 650 | 4723 Trial of the Champion |
| 543 | — | — | TheArgentColiseum | 649 | 4722 Trial of the Crusader |
| 601 | — | — | TheForgeofSouls | 632 | 4809 The Forge of Souls |
| 602 | — | — | PitofSaron | 658 | 4813 Pit of Saron |
| 603 | — | — | HallsofReflection | 668 | 4820 Halls of Reflection |
| 604 | — | — | IcecrownCitadel | 631 | 4812 Icecrown Citadel |
| 609 | — | — | TheRubySanctum | 724 | 4987 The Ruby Sanctum |

Field names: [WoWDBDefs, WorldMapArea](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/WorldMapArea.dbd).
