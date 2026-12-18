# ChrRaces (game client file)

`ChrRaces.dbc` is a file of the game client, not of the database. It lists the races of characters: the playable races, and a few races that only the game uses (goblin, naga, vrykul…). The database only stores the number of a race, or a mask of races.

**Used by:**
- one race: [`player_create_info.race`](../tables/player_create_info.md), [`player_create_action.race`](../tables/player_create_info.md#player_create_action), [`player_create_spell.race`](../tables/player_create_info.md#player_create_spell), [`player_create_item.race`](../tables/player_create_info.md#player_create_item), [`player_levelstats.race`](../tables/player_levelstats.md);
- a mask of races: [`quest_template.race_mask`](../tables/quest_template.md#who-can-take-it), [`player_create_skill.race_mask`](../tables/player_create_info.md#player_create_skill), [`mail_level_reward.race_mask`](../tables/player_levelstats.md#mail_level_reward), [`game_event_mail.race_mask`](../tables/game_event.md#game_event_mail), [`faction.base_rep_race_mask_1` to `_4`](../tables/faction.md#starting-reputation).

**Masks:** in a mask, race N is the bit 1 << (N − 1). The value of a mask is the sum of the values of its races (last column below): 1 + 4 = 5 is human and dwarf. All the playable races: 255 in Vanilla (races 1 to 8), 1791 in TBC and WotLK (1 to 8, 10 and 11).

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| Name | Name of the race. From TBC on, the file also has a female and a male form, empty in English. |
| FactionID | Faction of the race's characters: a row of [FactionTemplate](FactionTemplate.md). |
| MaleDisplayID, FemaleDisplayID | Model of a male and of a female character: a row of [CreatureDisplayInfo](CreatureDisplayInfo.md). |
| BaseLanguage | Language of the race: a row of [Languages](Languages.md), 7 Common or 1 Orcish. The servers take the side of a playable race from it: 7 Alliance, 1 Horde. |
| StartingTaxiNodes | Flight points a new character knows, one bit per flight point (bit = number − 1). *Vanilla* |
| CinematicSequenceID | Film shown at the first login of a character. |
| Alliance | Side: 0 Alliance, 1 Horde, 2 none. *WotLK* |
| Required_expansion | Expansion the account needs: 1 for the blood elf and the draenei. *TBC, WotLK* |

## The races

| ID | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a | Side | Mask value |
|---|---|---|---|---|---|
| 1 | Human | Human | Human | Alliance | 1 |
| 2 | Orc | Orc | Orc | Horde | 2 |
| 3 | Dwarf | Dwarf | Dwarf | Alliance | 4 |
| 4 | Night Elf | Night Elf | Night Elf | Alliance | 8 |
| 5 | Undead | Undead | Undead | Horde | 16 |
| 6 | Tauren | Tauren | Tauren | Horde | 32 |
| 7 | Gnome | Gnome | Gnome | Alliance | 64 |
| 8 | Troll | Troll | Troll | Horde | 128 |
| 9 | Goblin | Goblin | Goblin | — | 256 |
| 10 | — | Blood Elf | Blood Elf | Horde | 512 |
| 11 | — | Draenei | Draenei | Alliance | 1024 |
| 12 | — | Fel Orc | Fel Orc | — | 2048 |
| 13 | — | Naga | Naga | — | 4096 |
| 14 | — | Broken | Broken | — | 8192 |
| 15 | — | Skeleton | Skeleton | — | 16384 |
| 16 | — | — | Vrykul | — | 32768 |
| 17 | — | — | Tuskarr | — | 65536 |
| 18 | — | Forest Troll | Forest Troll | — | 131072 |
| 19 | — | — | Taunka | — | 262144 |
| 20 | — | — | Northrend Skeleton | — | 524288 |
| 21 | — | — | Ice Troll | — | 1048576 |

Side is given for the playable races only. Races 12 and above, and 9 (goblin), cannot be chosen by a player.

Field names: [WoWDBDefs, ChrRaces](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/ChrRaces.dbd).
