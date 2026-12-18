# creature_onkill_reputation

Reputation a player earns or loses by killing a creature, with up to two factions.

- **Key:** `creature_id`, `expansion_mask`.
- **Expansions:** each row counts for the expansions of its `expansion_mask`: see [Tables with versions](../concepts.md#tables-with-versions).

| Column | Type | Meaning |
|---|---|---|
| `creature_id` | integer | The creature killed: a row of [`creature_template`](creature_template.md). |
| `expansion_mask` | integer | Expansions of this version. |
| `faction_id_1` | integer, optional | First faction: a row of [Faction](../client/Faction.md). Empty = none. |
| `value_1` | integer | Reputation points earned with it; negative = lost. The rates of the server, the level difference and the player's bonuses change the amount. |
| `max_standing_1` | integer | Highest rank at which the player still earns or loses these points: 0 hated, 1 hostile, 2 unfriendly, 3 neutral, 4 friendly, 5 honored, 6 revered, 7 exalted. |
| `is_team_award_1` | integer | 1 = the parent faction (for example the Alliance as a whole) also gets half of the points. |
| `faction_id_2`, `value_2`, `max_standing_2`, `is_team_award_2` | as above | The same for the second faction. |
| `team_dependent` | integer | 1 = the first faction counts only for Alliance players, the second only for Horde players. 0 = both count for every player. |

## Related tables

| Table | What it holds |
|---|---|
| [`creature_template`](creature_template.md) | The creature. |
