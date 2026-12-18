# QuestFactionReward (game client file)

`QuestFactionReward.dbc` is a file of the WotLK game client, not of the database. It gives the amounts of reputation that a quest can reward: the database stores which one to read, not an amount.

**Used by:** [`quest_reward_reputation.value_id`](../tables/quest_template.md#quest_reward_reputation), when `value` is 0.

**Expansions:** WotLK only. The Vanilla and TBC clients have no such file.

## What a row holds

| Field | Meaning |
|---|---|
| ID | 1 for gains (a `value_id` of 0 or above), 2 for losses (below 0). |
| Difficulty (10 fields, 0 to 9) | Reputation, in points, one field per column. |

## The amounts

| Column | Row 1 (gain) | Row 2 (loss) |
|---|---|---|
| 0 | 0 | 0 |
| 1 | 10 | −10 |
| 2 | 25 | −25 |
| 3 | 75 | −75 |
| 4 | 150 | −150 |
| 5 | 250 | −250 |
| 6 | 350 | −350 |
| 7 | 500 | −500 |
| 8 | 1000 | −1000 |
| 9 | 5 | −5 |

Column 0 gives nothing.

Field names: [WoWDBDefs, QuestFactionReward](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/QuestFactionReward.dbd).
