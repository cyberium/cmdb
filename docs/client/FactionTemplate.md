# FactionTemplate (game client file)

`FactionTemplate.dbc` is a file of the game client, not of the database. Each row names a faction (a row of [Faction](Faction.md)) and says who it is friendly or hostile to. Creatures, game objects and players carry a row of this file, not a faction. The database only stores the number of a row.

**Used by:** [`creature_template.faction`](../tables/creature_template.md#level-and-faction), [`creature_spawn_template_version.faction`](../tables/creature_spawn_template.md#creature_spawn_template_version), [`gameobject_template.faction`](../tables/gameobject_template.md#use) (0 = none).

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| Faction | The faction: a row of [Faction](Faction.md). |
| Flags | How the creature behaves. The servers read: 0x1 it answers when an ally nearby calls for help; 0x400 it runs away instead; 0x800 it is flagged for PvP, except in a sanctuary; 0x1000 it attacks players who took part in PvP fights in contested lands (the guards of neutral towns such as Booty Bay); 0x2000 it is hostile to everyone who is not a friend (WotLK). |
| FactionGroup | Groups it belongs to, as bits: 1 players, 2 Alliance, 4 Horde, 8 monsters. 0 = none. |
| FriendGroup | Groups it is friendly to, same bits. |
| EnemyGroup | Groups it is hostile to, same bits. |
| Enemies (4 fields) | Factions it is hostile to: rows of [Faction](Faction.md). 0 = empty place. |
| Friend (4 fields) | Factions it is friendly to. 0 = empty place. |

## How the game decides

How a unit with this row reacts to another one:

1. Toward a player, when the faction has a reputation: the player's rank with that faction decides.
2. Otherwise, the two rows are compared in this order: hostile if the other belongs to one of the EnemyGroup groups or its faction is among the Enemies; friendly if the other belongs to one of the FriendGroup groups or its faction is among the Friend factions, or if the other row counts this one as a friend in the same way; neutral in every other case (in WotLK, hostile with the flag 0x2000).

## The rows

| | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|
| Rows | 314 | 605 | 841 |
| Highest ID | 1,677 | 2,074 | 2,236 |

Some rows, the same in the three expansions:

| ID | Faction | FactionGroup | FriendGroup | EnemyGroup | Friend | What it gives |
|---|---|---|---|---|---|---|
| 1 | 1 PLAYER, Human | 3 (players, Alliance) | 2 (Alliance) | 12 (Horde, monsters) | — | The human player. |
| 2 | 2 PLAYER, Orc | 5 (players, Horde) | 4 (Horde) | 10 (Alliance, monsters) | — | The orc player. |
| 7 | 7 Creature | 0 | 0 | 0 | — | Neutral to everyone. |
| 11 | 72 Stormwind | 3 (players, Alliance) | 2 (Alliance) | 12 (Horde, monsters) | — | Stormwind, flags 0x821: the Stormwind City Guard (creature 68 of the database) has it. |
| 14 | 14 Monster | 8 (monsters) | 0 | 1 (players) | — | Hostile to every player. |
| 29 | 76 Orgrimmar | 4 (Horde) | 4 (Horde) | 2 (Alliance) | — | Orgrimmar. |
| 35 | 31 Friendly | 0 | 1 (players) | 0 | 31 Friendly | Friendly to every player. |

Field names: [WoWDBDefs, FactionTemplate](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/FactionTemplate.dbd).
