# Faction (game client file)

`Faction.dbc` is a file of the game client, not of the database. It lists the factions of the world: the cities, peoples and organisations a player has a reputation with (Stormwind, the Argent Dawn…), and the factions of the creatures (murlocs, Defias…). A creature does not point to a faction directly but to a row of [FactionTemplate](FactionTemplate.md), which names its faction. The database only stores the number of a faction.

**Used by:**

- [`quest_template.required_min_rep_faction`, `required_max_rep_faction`](../tables/quest_template.md#who-can-take-it), [`rep_objective_faction`](../tables/quest_template.md#objectives), [`quest_reward_reputation.faction_id`](../tables/quest_template.md#quest_reward_reputation).
- [`item_template.required_reputation_faction`](../tables/item_template.md#who-can-use-it).
- [`creature_onkill_reputation.faction_id_1`, `faction_id_2`](../tables/creature_onkill_reputation.md).
- [`reputation_reward_rate.faction_id`](../tables/faction.md#reputation_reward_rate), [`reputation_spillover.faction_id`, `target_faction_id`](../tables/faction.md#reputation_spillover).
- [`conditions`](../tables/conditions.md#types) of type 5.

The Vanilla and WotLK servers read this file. The TBC server reads a copy of the TBC file from the database instead, the table [`faction`](../tables/faction.md), which adds how reputation is shared.

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| ReputationIndex | Place of the faction in a player's list of reputations. −1 = players have no reputation with it. |
| ReputationRaceMask, ReputationClassMask, ReputationBase, ReputationFlags (4 fields each) | Up to four lines of starting reputation. The first line whose races (bit = race number − 1; 0 = all races) and classes (bit = class number − 1; 0 = all classes) match the player gives the starting reputation, in points, and the starting state of the faction in the list (shown, at war, hidden…). |
| ParentFactionID | Parent faction, with which this one shares reputation: another row of this file (Alliance, Horde, Steamwheedle Cartel…). 0 = none. |
| ParentFactionMod (2 fields), ParentFactionCap (2 fields) | How reputation passes between the faction and its parent: the share this faction receives, the share of its own gains it passes on, and the rank above which it no longer receives a share. The second cap has no known use. *WotLK* |
| Name | Name of the faction. |
| Description | Text shown in the reputation window. |

For example, Stormwind (72) in Vanilla 1.12.1: dwarves, night elves and gnomes start at 3,100 points, orcs, undead, tauren and trolls at −42,000 (hated), humans at 4,000. TBC 2.4.3 adds the draenei to the first line and the blood elves to the second.

## The factions with a reputation

The file has 190 rows in Vanilla 1.12.1, 322 in TBC 2.4.3, 401 in WotLK 3.3.5a, most of them factions of creatures. Below, the factions that have a reputation (ReputationIndex not −1) in at least one expansion, those the columns above are about.

| ID | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|
| 21 | Booty Bay | Booty Bay | Booty Bay |
| 46 | Blacksmithing - Armorsmithing | Blacksmithing - Armorsmithing | Blacksmithing - Armorsmithing |
| 47 | Ironforge | Ironforge | Ironforge |
| 54 | Gnomeregan Exiles | Gnomeregan Exiles | Gnomeregan Exiles |
| 59 | Thorium Brotherhood | Thorium Brotherhood | Thorium Brotherhood |
| 67 | Horde | Horde | Horde |
| 68 | Undercity | Undercity | Undercity |
| 69 | Darnassus | Darnassus | Darnassus |
| 70 | Syndicate | Syndicate | Syndicate |
| 72 | Stormwind | Stormwind | Stormwind |
| 76 | Orgrimmar | Orgrimmar | Orgrimmar |
| 81 | Thunder Bluff | Thunder Bluff | Thunder Bluff |
| 83 | Leatherworking - Elemental | Leatherworking - Elemental | Leatherworking - Elemental |
| 86 | Leatherworking - Dragonscale | Leatherworking - Dragonscale | Leatherworking - Dragonscale |
| 87 | Bloodsail Buccaneers | Bloodsail Buccaneers | Bloodsail Buccaneers |
| 92 | Gelkis Clan Centaur | Gelkis Clan Centaur | Gelkis Clan Centaur |
| 93 | Magram Clan Centaur | Magram Clan Centaur | Magram Clan Centaur |
| 169 | Steamwheedle Cartel | Steamwheedle Cartel | Steamwheedle Cartel |
| 270 | Zandalar Tribe | Zandalar Tribe | Zandalar Tribe |
| 289 | Blacksmithing - Weaponsmithing | Blacksmithing - Weaponsmithing | Blacksmithing - Weaponsmithing |
| 349 | Ravenholdt | Ravenholdt | Ravenholdt |
| 369 | Gadgetzan | Gadgetzan | Gadgetzan |
| 469 | Alliance | Alliance | Alliance |
| 470 | Ratchet | Ratchet | Ratchet |
| 471 | Wildhammer Clan | Wildhammer Clan | Wildhammer Clan |
| 509 | The League of Arathor | The League of Arathor | The League of Arathor |
| 510 | The Defilers | The Defilers | The Defilers |
| 529 | Argent Dawn | Argent Dawn | Argent Dawn |
| 530 | Darkspear Trolls | Darkspear Trolls | Darkspear Trolls |
| 549 | Leatherworking - Tribal | Leatherworking - Tribal | Leatherworking - Tribal |
| 550 | Engineering - Goblin | Engineering - Goblin | Engineering - Goblin |
| 551 | Engineering - Gnome | Engineering - Gnome | Engineering - Gnome |
| 569 | Blacksmithing - Hammersmithing | Blacksmithing - Hammersmithing | Blacksmithing - Hammersmithing |
| 570 | Blacksmithing - Axesmithing | Blacksmithing - Axesmithing | Blacksmithing - Axesmithing |
| 571 | Blacksmithing - Swordsmithing | Blacksmithing - Swordsmithing | Blacksmithing - Swordsmithing |
| 574 | Caer Darrow | Caer Darrow | Caer Darrow |
| 576 | Timbermaw Hold | Timbermaw Hold | Timbermaw Hold |
| 577 | Everlook | Everlook | Everlook |
| 589 | Wintersaber Trainers | Wintersaber Trainers | Wintersaber Trainers |
| 609 | Cenarion Circle | Cenarion Circle | Cenarion Circle |
| 629 | Shatterspear Trolls | Shatterspear Trolls (no reputation) | Shatterspear Trolls (no reputation) |
| 630 | Ravasaur Trainers | Ravasaur Trainers (no reputation) | Ravasaur Trainers (no reputation) |
| 709 | Battleground Neutral | Battleground Neutral (no reputation) | Battleground Neutral (no reputation) |
| 729 | Frostwolf Clan | Frostwolf Clan | Frostwolf Clan |
| 730 | Stormpike Guard | Stormpike Guard | Stormpike Guard |
| 749 | Hydraxian Waterlords | Hydraxian Waterlords | Hydraxian Waterlords |
| 789 | Moro'gai | Moro'gai (no reputation) | Moro'gai (no reputation) |
| 809 | Shen'dralar | Shen'dralar | Shen'dralar |
| 889 | Warsong Outriders | Warsong Outriders | Warsong Outriders |
| 890 | Silverwing Sentinels | Silverwing Sentinels | Silverwing Sentinels |
| 891 | Alliance Forces | Alliance Forces | Alliance Forces |
| 892 | Horde Forces | Horde Forces | Horde Forces |
| 909 | Darkmoon Faire | Darkmoon Faire | Darkmoon Faire |
| 910 | Brood of Nozdormu | Brood of Nozdormu | Brood of Nozdormu |
| 911 | — | Silvermoon City | Silvermoon City |
| 922 | — | Tranquillien | Tranquillien |
| 930 | — | Exodar | Exodar |
| 932 | — | The Aldor | The Aldor |
| 933 | — | The Consortium | The Consortium |
| 934 | — | The Scryers | The Scryers |
| 935 | — | The Sha'tar | The Sha'tar |
| 936 | — | Shattrath City | Shattrath City |
| 941 | — | The Mag'har | The Mag'har |
| 942 | — | Cenarion Expedition | Cenarion Expedition |
| 946 | — | Honor Hold | Honor Hold |
| 947 | — | Thrallmar | Thrallmar |
| 948 | — | Test Faction 2 (no reputation) | Test Faction 2 |
| 949 | — | Test Faction 1 (no reputation) | Test Faction 1 |
| 952 | — | Test Faction 3 (no reputation) | Test Faction 3 |
| 967 | — | The Violet Eye | The Violet Eye |
| 970 | — | Sporeggar | Sporeggar |
| 978 | — | Kurenai | Kurenai |
| 980 | — | Outland | The Burning Crusade |
| 989 | — | Keepers of Time | Keepers of Time |
| 990 | — | The Scale of the Sands | The Scale of the Sands |
| 1005 | — | Friendly, Hidden | Friendly, Hidden |
| 1011 | — | Lower City | Lower City |
| 1012 | — | Ashtongue Deathsworn | Ashtongue Deathsworn |
| 1015 | — | Netherwing | Netherwing |
| 1031 | — | Sha'tari Skyguard | Sha'tari Skyguard |
| 1037 | — | REUSE (no reputation) | Alliance Vanguard |
| 1038 | — | Ogri'la | Ogri'la |
| 1050 | — | — | Valiance Expedition |
| 1052 | — | — | Horde Expedition |
| 1064 | — | — | The Taunka |
| 1067 | — | — | The Hand of Vengeance |
| 1068 | — | — | Explorers' League |
| 1073 | — | — | The Kalu'ak |
| 1077 | — | Shattered Sun Offensive | Shattered Sun Offensive |
| 1082 | — | — | REUSE |
| 1085 | — | — | Warsong Offensive |
| 1090 | — | — | Kirin Tor |
| 1091 | — | — | The Wyrmrest Accord |
| 1094 | — | — | The Silver Covenant |
| 1097 | — | — | Wrath of the Lich King |
| 1098 | — | — | Knights of the Ebon Blade |
| 1104 | — | — | Frenzyheart Tribe |
| 1105 | — | — | The Oracles |
| 1106 | — | — | Argent Crusade |
| 1117 | — | — | Sholazar Basin |
| 1118 | — | — | Classic |
| 1119 | — | — | The Sons of Hodir |
| 1124 | — | — | The Sunreavers |
| 1126 | — | — | The Frostborn |
| 1136 | — | — | Tranquillien Conversion |
| 1137 | — | — | Wintersaber Conversion |
| 1154 | — | — | Silver Covenant Conversion |
| 1155 | — | — | Sunreavers Conversion |
| 1156 | — | — | The Ashen Verdict |

Field names: [WoWDBDefs, Faction](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/Faction.dbd).
