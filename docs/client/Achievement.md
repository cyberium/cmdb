# Achievement (game client file)

`Achievement.dbc` is a file of the WotLK game client, not of the database. It lists the achievements, and the statistics of the character window. What an achievement asks is in [Achievement_Criteria](Achievement_Criteria.md); what it gives, besides its points, is in the database. The database only stores the number of an achievement.

**Used by:** [`achievement_reward.achievement_id`](../tables/achievement_reward.md), [`instance_access.completed_achievement_id`](../tables/instance_template.md#instance_access), and condition type 20 of [`conditions`](../tables/conditions.md#types).

**Expansions:** WotLK only. The Vanilla and TBC clients have no achievements.

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| Faction | Who can earn it: −1 both sides, 0 Horde, 1 Alliance. |
| Instance_ID | Map the achievement belongs to: a row of [Map](Map.md). −1 = none. |
| Supercedes | The achievement that comes before it in a series (*Level 70* before *Level 80*). 0 = none. |
| Title, Description | Name and text shown in the achievement window. |
| Category | Tab and heading of the window: a row of the client file `Achievement_Category`. |
| Points | Achievement points. 0 for the realm firsts. |
| Flags | 1: a statistic, counted but never completed. 256, 512: a realm first, earned only once on the realm (with 512, by the whole group). |
| IconID | Its icon: a row of [SpellIcon](SpellIcon.md). |
| Reward | Text of the reward shown in the window (`Reward: Tabard of the Explorer`). The reward itself is given by [`achievement_reward`](../tables/achievement_reward.md). |
| Minimum_criteria | Number of criteria to complete. 0 = all of them. |
| Shares_criteria | Another achievement whose criteria this one counts. 0 = none. |

## The rows

The WotLK file has 1817 rows, numbered up to 4824. Examples:

| ID | Title | Points | Notes |
|---|---|---|---|
| 6 | Level 10 | 10 | One criterion: reach level 10. |
| 45 | Explore Northrend | 25 | Reward text: *Tabard of the Explorer*. |
| 457 | Realm First! Level 80 | 0 | Realm first (flag 256). |
| 763, 764 | The Burning Crusader | 20 | The Horde (0) and the Alliance (1) version. |
| 1283 | Classic Dungeonmaster | 10 | Its criteria are other achievements. |
| 1402 | Realm First! Conqueror of Naxxramas | 0 | Realm first for the group (flags 256 and 512), on map 533. |

Field names: [WoWDBDefs, Achievement](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/Achievement.dbd).
