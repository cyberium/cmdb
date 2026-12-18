# ScalingStatDistribution (game client file)

`ScalingStatDistribution.dbc` is a file of the game client, not of the database. It lists the statistics of the items whose bonuses grow with the level of the player who wears them (the heirlooms): which statistics, and how the item's budget is shared between them. The database only stores the number of a row.

**Exists in:** WotLK 3.3.5a only.

**Used by:** [`item_template.scaling_stat_distribution`](../tables/item_template.md#equipment). 0 = none. The item's [`scaling_stat_value`](../tables/item_template.md#equipment) chooses the budget, in [ScalingStatValues](ScalingStatValues.md).

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| StatID (10 fields) | The statistics, in the numbers of [`item_stat.stat_type`](../tables/item_template.md#item_stat). −1 = empty. |
| Bonus (10 fields) | Share of the budget given to each statistic, in hundredths of a percent. |
| Maxlevel | The item stops growing at this level. Below 80, a player above it cannot equip the item. |

The WotLK server computes each statistic as budget × Bonus / 10000 (rounded down), where the budget is the column of [ScalingStatValues](ScalingStatValues.md) chosen by the item's `scaling_stat_value`, in the row of the player's level (or of Maxlevel, when the player is above it). These statistics replace the item's own statistics.

Example: the *Bloodied Arcanite Reaper* uses row 1 and the primary budget. At level 80 the budget is 131: strength 131 × 5259 / 10000 = 68, stamina 103, critical strike rating 68. At level 1 the budget is 3: strength 1, stamina 2, critical strike rating 1.

## The rows

Each statistic is given with its Bonus.

| ID | Statistics | Maxlevel |
|---|---|---|
| 1 | strength 5259, stamina 7888, critical strike rating 5259 | 80 |
| 2 | attack power 14532, agility 4106, hit rating 3193 | 80 |
| 3 | attack power 10518, stamina 7888, critical strike rating 5259 | 80 |
| 4 | attack power 13332, critical strike rating 4767, hit rating 3900 | 80 |
| 5 | stamina 7150, intellect 5850, critical strike rating 4766 | 80 |
| 6 | stamina 5067, intellect 7601, mana regeneration 1350 | 80 |
| 7 | strength 6666, stamina 6666, critical strike rating 4445 | 80 |
| 8 | attack power 10518, agility 5258, stamina 5641, intellect 3076 | 80 |
| 9 | spell power 5201, stamina 6666, intellect 4444, mana regeneration 1778 | 80 |
| 10 | attack power 14532, hit rating 4106, stamina 4789 | 80 |
| 11 | spell power 6153, stamina 3996, intellect 3997, spirit 5258 | 80 |
| 12 | mana 5000, intellect 5000 | 10 |
| 13 | spell damage done 10000 | 10 |
| 14 | attack power 6500, ranged attack power 6500, feral attack power 10000, healing done 10000, spell damage done 10000, mana regeneration 10000 | 15 |
| 15 | feral attack power 4200, healing done 5200, spell damage done 6200 | 10 |
| 16 | spell power 6153, stamina 3996, intellect 3997, spirit 5258 | 80 |
| 21 | defense rating 5000, dodge rating 6000, parry rating 7000, block rating 8000, melee hit rating 9000 | 10 |
| 41 | agility 10000, strength 10000, intellect 10000, spirit 10000, stamina 10000, defense rating 10000, dodge rating 10000, parry rating 10000, block rating 10000, melee hit rating 10000 | 10 |
| 42 | ranged hit rating 10000, spell hit rating 10000, melee critical strike rating 10000, ranged critical strike rating 10000, spell critical strike rating 10000, melee hit taken rating 10000, ranged hit taken rating 10000, spell hit taken rating 10000, melee critical strike taken rating 10000, ranged critical strike taken rating 10000 | 10 |
| 43 | spell critical strike taken rating 10000, melee haste rating 10000, ranged haste rating 10000, spell haste rating 10000, hit rating 10000, critical strike rating 10000, hit taken rating 10000, critical strike taken rating 10000, resilience rating 10000, haste rating 10000 | 10 |
| 102 | armor penetration rating 10000 | 15 |
| 103 | agility 10000 | 0 |
| 104 | critical strike rating 10000 | 80 |
| 105 | dodge rating 10000 | 0 |
| 221 | strength 4844, stamina 7266, critical strike rating 4106, haste rating 3193 | 80 |
| 222 | agility 5259, armor penetration rating 3506, stamina 5259 | 80 |
| 223 | stamina 4859, intellect 5732, critical strike rating 2519 | 80 |
| 224 | attack power 9688, agility 4844, hit rating 3193, stamina 6159 | 80 |
| 241 | spell power 10000 | 80 |
| 251 | haste rating 6666 | 80 |
| 271 | spell power 7800 | 80 |
| 291 | attack power 23252 | 0 |
| 292 | attack power 10518, stamina 7888, resilience rating 5258 | 80 |
| 293 | strength 7266, stamina 4789, resilience rating 4106 | 80 |
| 294 | attack power 8212, critical strike rating 7266, resilience rating 3193 | 80 |
| 295 | stamina 6666, resilience rating 6666, mana regeneration 1777 | 80 |
| 296 | stamina 7888, hit rating 5259, resilience rating 5258 | 80 |
| 297 | resilience rating 5259 | 80 |
| 298 | resilience rating 6667 | 80 |
| 299 | resilience rating 6667 | 80 |
| 300 | strength 5259, stamina 7888, resilience rating 5258 | 80 |
| 301 | spell power 5200, stamina 6666, mana regeneration 1776, resilience rating 4444 | 80 |
| 302 | attack power 8888, agility 4444, stamina 6668, resilience rating 4444 | 80 |
| 303 | spell power 6153, stamina 5259, intellect 3506, resilience rating 5258 | 80 |
| 304 | attack power 8888, agility 3899, stamina 6666, resilience rating 4767 | 80 |
| 305 | spell power 6153, stamina 5259, spirit 3506, resilience rating 5258 | 80 |
| 306 | spell power 6153, stamina 5259, critical strike rating 3506, resilience rating 5258 | 80 |
| 311 | — | 0 |
| 331 | attack power 10518, agility 5258, stamina 5259, intellect 3506 | 80 |
| 332 | spell power 6153, stamina 3997, intellect 3997, mana regeneration 2629 | 80 |
| 333 | strength 5996, stamina 5996, critical strike rating 5258 | 80 |
| 334 | spell power 6153, stamina 3997, intellect 3997, spirit 5259 | 80 |
| 335 | attack power 10518, stamina 7888, hit rating 5259 | 80 |
| 336 | spell power 6153, stamina 3997, intellect 3997, spirit 5259 | 80 |
| 351 | agility 5259, attack power 7012, stamina 7889, critical strike rating 3506 | 80 |
| 352 | agility 5259, armor penetration rating 3506, stamina 7889, attack power 7012 | 80 |
| 371 | critical strike rating 7266, hit rating 4106, stamina 4789 | 80 |

Field names: [WoWDBDefs, ScalingStatDistribution](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/ScalingStatDistribution.dbd).
