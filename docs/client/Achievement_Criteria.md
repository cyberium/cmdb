# Achievement_Criteria (game client file)

`Achievement_Criteria.dbc` is a file of the WotLK game client, not of the database. It lists the criteria of the achievements: what a player must do (kill a creature, finish a quest, reach a level…) and how many times. The database only stores the number of a criterion.

**Used by:** [`achievement_criteria_requirement.criteria_id`](../tables/achievement_reward.md#achievement_criteria_requirement): checks that the servers add to a criterion.

**Expansions:** WotLK only. The Vanilla and TBC clients have no achievements.

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| Achievement_ID | The achievement the criterion belongs to: a row of [Achievement](Achievement.md). |
| Type | What is counted: see below. |
| Asset_ID | The thing counted, as the type says: a creature, a map, a skill, an achievement, a quest, an item… 0 when the type needs none. |
| Quantity | How many: kills, items, the level to reach… |
| Start_event, Start_asset | What starts the counting. 0 = none. |
| Fail_event, Fail_asset | What makes the criterion fail, so that the counting starts again: 1 death, 3 leaving a battleground… 0 = nothing. |
| Description | Text of the criterion in the achievement window. |
| Timer_start_event, Timer_asset_ID, Timer_time | For a criterion in limited time: what starts the timer, and the time allowed, in seconds. |

Some types, with what Asset_ID and Quantity hold:

| Type | Criterion | Asset_ID | Quantity |
|---|---|---|---|
| 0 | Kill a creature. | The creature (`creature_template.entry`). | Number of kills. |
| 1 | Win a battleground. | Its map. | Number of wins. |
| 5 | Reach a level. | | The level. |
| 7 | Reach a skill level. | The skill. | The level. |
| 8 | Complete an achievement. | The achievement. | |
| 27 | Complete a quest. | The quest (`quest_template.entry`). | |
| 36 | Own an item. | The item (`item_template.entry`). | Number of items. |
| 41 | Use an item. | The item. | Number of uses. |
| 43 | Explore an area. | | |

## The rows

The WotLK file has 7655 rows, numbered up to 13470. Examples:

| ID | Achievement | Type | Asset_ID | Quantity | Description |
|---|---|---|---|---|---|
| 34 | 6, *Level 10* | 5 | 0 | 10 | Reach level 10 |
| 3939 | 1283, *Classic Dungeonmaster* | 8 | 628 | 0 | Deadmines |

Field names: [WoWDBDefs, Achievement_Criteria](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/Achievement_Criteria.dbd).
