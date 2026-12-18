# achievement_reward

What a player gets for an achievement: a title, and a mail that can carry an item. The achievements themselves come from the game client's [Achievement](../client/Achievement.md); [`achievement_criteria_requirement`](#achievement_criteria_requirement) adds checks that the game client does not give.

- **Key:** `achievement_id`, `gender`, `expansion_mask`.
- **Expansions:** WotLK only. Each row counts for the expansions of its `expansion_mask`: see [Tables with versions](../concepts.md#tables-with-versions).

| Column | Type | Meaning |
|---|---|---|
| `achievement_id` | integer | The achievement: a row of [Achievement](../client/Achievement.md). |
| `gender` | integer | Players who get this reward: 0 male, 1 female, 2 all. An achievement has either one row for all, or rows by gender. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `title_alliance_id` | integer | Title given to an Alliance player: a row of [CharTitles](../client/CharTitles.md). 0 = none. |
| `title_horde_id` | integer | Title given to a Horde player: a row of [CharTitles](../client/CharTitles.md). 0 = none. Set both titles, or neither. |
| `sender_creature_id` | integer, optional | Creature that sends the mail: a row of [`creature_template`](../tables/creature_template.md). Empty = no mail. |
| `item_id` | integer, optional | Item attached to the mail: a row of [`item_template`](../tables/item_template.md). Empty = none. Without a sender there is no mail, so no item either. |
| `subject` | text, optional | Subject of the mail, in English. Other languages: [`achievement_reward_locale`](../tables/translations.md). |
| `text` | text, optional | Body of the mail, in English. |

## achievement_criteria_requirement

Checks the server makes before a criterion of an achievement counts. A criterion can have several checks, of different types: all must pass.

- **Key:** `criteria_id`, `requirement_type`, `expansion_mask`.

| Column | Type | Meaning |
|---|---|---|
| `criteria_id` | integer | The criterion: a row of [Achievement_Criteria](../client/Achievement_Criteria.md). |
| `requirement_type` | integer | What is checked: see the list below. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `value_1`, `value_2` | integer | Parameters of the check, as the type says. Unused = 0. |

In this list, the *player* is the one who would get the credit, and the *target* is the creature or player the criterion is about (the one killed, healed, emoted at…).

| Type | Passes when |
|---|---|
| 0 | Always. |
| 1 | The target is creature `value_1` (`creature_template`). |
| 2 | The target is a player of class `value_1` and race `value_2` (0 = any). |
| 3 | The target is a player with at most `value_1` percent of their health. |
| 4 | The target is a dead player who has not released their spirit yet: of the player's team when `value_1` is not 0, of the other team when it is 0. |
| 5 | The player has the aura of spell `value_1`, effect `value_2`. |
| 6 | The player is in zone or area `value_1` ([AreaTable](../client/AreaTable.md)). |
| 7 | The target has the aura of spell `value_1`, effect `value_2`. |
| 8 | The amount counted by the criterion is at least `value_1`. |
| 9 | The target is at least level `value_1`. |
| 10 | The target's gender is `value_1`: 0 male, 1 female. |
| 11 | A script of the server decides. |
| 12 | The map is in difficulty `value_1`, numbered as [`instance_access.difficulty`](instance_template.md#instance_access). |
| 13 | At most `value_1` players (game masters aside) are on the map. |
| 14 | The target is a player of team `value_1`: 469 Alliance, 67 Horde. |
| 15 | The player is at least this drunk: `value_1` 0 sober, 1 tipsy, 2 drunk, 3 smashed. |
| 16 | Holiday `value_1` ([Holidays](../client/Holidays.md)) is active. |
| 18 | The script of the instance decides. |
| 19 | The equipped item checked by the criterion has an item level of at least `value_1` and a quality of at least `value_2`. |
| 20 | Today is the `value_1`-th birthday of the game, as set on the server. |
| 21 | The player has title `value_1` ([CharTitles](../client/CharTitles.md)). |
| 22 | The script of the battleground or of the outdoor PvP zone decides. |
| 23 | The creature killed is of type `value_1` ([CreatureType](../client/CreatureType.md)). With `value_2` 1: any kill counts; 2: any kill that gives experience. |
| 24 | The player is on map `value_1` ([Map](../client/Map.md)). |
| 25 | Condition `value_1` is true: a row of [`conditions`](conditions.md), tested on the map, with no player. |
| 26 | World state expression `value_1` is true: a row of [`worldstate_expression`](worldstate_name.md#worldstate_expression). |
| 27 | Never: the criterion is turned off. |

## Related tables

| Table | What it holds |
|---|---|
| `achievement_reward_locale` | Subjects and bodies of the mails in other languages. |
| [`instance_access`](instance_template.md#instance_access) | Achievements that open an instance in the dungeon finder. |
| [`conditions`](conditions.md) | Types 20 and 21 test achievements. |
