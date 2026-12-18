# CreatureType (game client file)

`CreatureType.dbc` is a file of the game client, not of the database. It lists the kinds of creatures: beast, dragonkin, demon, undead, humanoid… The database only stores the number of a kind.

**Used by:** [`creature_template.creature_type`](../tables/creature_template.md#look) (0 = none), and [`achievement_criteria_requirement`](../tables/achievement_reward.md#achievement_criteria_requirement) of type 23.

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| Name | Name of the kind. |
| Flags | 1 on Critter, Non-combat Pet and Gas Cloud, 0 on the others. |

## The kinds

| ID | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a | Flags |
|---|---|---|---|---|
| 1 | Beast | Beast | Beast | 0 |
| 2 | Dragonkin | Dragonkin | Dragonkin | 0 |
| 3 | Demon | Demon | Demon | 0 |
| 4 | Elemental | Elemental | Elemental | 0 |
| 5 | Giant | Giant | Giant | 0 |
| 6 | Undead | Undead | Undead | 0 |
| 7 | Humanoid | Humanoid | Humanoid | 0 |
| 8 | Critter | Critter | Critter | 1 |
| 9 | Mechanical | Mechanical | Mechanical | 0 |
| 10 | Not specified | Not specified | Not specified | 0 |
| 11 | Totem | Totem | Totem | 0 |
| 12 | — | Non-combat Pet | Non-combat Pet | 1 |
| 13 | — | Gas Cloud | Gas Cloud | 1 |

Field names: [WoWDBDefs, CreatureType](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/CreatureType.dbd).
