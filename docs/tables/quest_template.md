# quest_template

One row per quest: who can take it, what the player must do, what they get, and the texts of the quest. Its objectives, rewards and emotes are in the child tables described further down, and the creatures and game objects that give it are in `creature_quest` and `gameobject_quest`.

- **Key:** `entry`.
- **Expansions:** `expansion_mask` says in which expansions the quest exists (1 = Vanilla, 2 = TBC, 4 = WotLK, added together). The values below are the ones the most recent of these expansions uses. When an older expansion uses other values, they are in [`quest_template_override`](#quest_template_override): see [Values per expansion](../concepts.md#values-per-expansion). The child tables keep one row per version: see [Tables with versions](../concepts.md#tables-with-versions).
- **Flags:** a *flags* column holds named bits. A bit means the same thing in every expansion. The names are listed in [Flags](../FLAGS.md).
- **Texts** are in English; the other languages are in [`quest_template_locale`](../tables/translations.md) and [`quest_req_goal_locale`](../tables/translations.md): see [Translations](../concepts.md#translations). They use the codes of the game, such as `$B` for a new line and `$N` for the name of the player.
- **Reputation** is counted in reputation points, as explained in [faction](faction.md).

A column marked *TBC, WotLK*, *TBC* or *WotLK* does not exist in the other expansions.

## Identity

| Column | Type | Meaning |
|---|---|---|
| `entry` | integer | Identifier of the quest: the game's number. |
| `expansion_mask` | integer | Expansions where the quest exists (see above). |
| `title` | text | Title of the quest. |
| `method` | integer | 0 = the quest has no objectives: it is done as soon as it is taken, its details are skipped. 1 or 2 = a normal quest (the value is sent to the game client as it is). |
| `quest_type` | integer | Type shown in the quest log: a row of [QuestInfo](../client/QuestInfo.md), for example 1 elite, 41 PvP, 62 raid, 81 dungeon. 0 = normal. Only raid quests can be done in a raid group, unless the server is set otherwise. |
| `zone_or_sort` | integer | Heading of the quest log under which the quest is listed. Above 0: a zone, a row of [AreaTable](../client/AreaTable.md). Below 0: minus a row of [QuestSort](../client/QuestSort.md) (a class, a profession, a holiday…). |
| `suggested_players` | integer | Number of players the quest log suggests. |

## Who can take it

| Column | Type | Meaning |
|---|---|---|
| `min_level` | integer | Lowest level to take the quest. |
| `max_level` | integer | Highest level to take the quest. |
| `quest_level` | integer | Level of the quest: it sets its color in the quest log and the experience and reputation it gives. −1 = the level of the player (TBC and WotLK only). |
| `class_mask` | flags, optional | Classes that can take the quest: bit = class number − 1, a row of [ChrClasses](../client/ChrClasses.md). Empty = all classes. |
| `race_mask` | flags, optional | Races that can take the quest: bit = race number − 1, a row of [ChrRaces](../client/ChrRaces.md). Empty = all races. |
| `required_skill` | integer | Skill the player must have: a row of [SkillLine](../client/SkillLine.md). 0 = none. |
| `required_skill_value` | integer | Lowest value of that skill. |
| `required_min_rep_faction` | integer | Faction with which the player needs at least `required_min_rep_value`: a row of [Faction](../client/Faction.md). 0 = none. |
| `required_min_rep_value` | integer | That reputation, in reputation points. |
| `required_max_rep_faction` | integer | Faction with which the player's reputation must stay below `required_max_rep_value`: a row of [Faction](../client/Faction.md). 0 = none. |
| `required_max_rep_value` | integer | That limit, in reputation points. |
| `required_condition_id` | integer, optional | Another requirement: a row of [`conditions`](conditions.md), with the player as target. Empty = none. |

## Quest chains

A quest can have several prerequisites: its own `prev_quest_id`, and every quest whose `next_quest_id` names it. One of them is enough, except for the quests of a negative `exclusive_group`, which must all be done.

| Column | Type | Meaning |
|---|---|---|
| `prev_quest_id` | integer, optional | A quest the player must have done before taking this one. Empty = none. |
| `prev_quest_active` | integer | 0 = `prev_quest_id` must be turned in. 1 = it must be in the quest log instead. |
| `next_quest_id` | integer, optional | A quest that this one opens: the same as naming this quest in the `prev_quest_id` of that quest. Empty = none. |
| `next_quest_active` | integer | 0 = this quest must be turned in before `next_quest_id` can be taken. 1 = it must be in the quest log instead. |
| `exclusive_group` | integer | Quests with the same number form a group. Above 0: only one quest of the group can be done; once one is in the quest log or done, the others cannot be taken (for daily and weekly quests, also when one was done in the current day or week). Below 0: all the quests of the group must be done before the quest they open. 0 = no group. |
| `breadcrumb_for_quest_id` | integer, optional | Makes this quest a lead to another quest: it can be taken only while the other quest can be taken, and the other quest cannot be taken while this one is in the quest log. Empty = none. |
| `next_quest_in_chain` | integer, optional | Quest offered right after this one is turned in, when the same quest giver gives it. While this quest is in the quest log, that quest cannot be taken; once that quest is taken or done, this one cannot be taken any more. Empty = none. |

## Objectives

The creatures to kill, the game objects to use and the spells to cast are in [`quest_req_goal`](#quest_req_goal), the items to bring back in [`quest_req_item`](#quest_req_item). A place to explore is an area trigger in [`areatrigger_quest`](areatrigger_teleport.md#areatrigger_quest).

| Column | Type | Meaning |
|---|---|---|
| `rep_objective_faction` | integer | Faction with which the player must reach `rep_objective_value`: a row of [Faction](../client/Faction.md). 0 = none. |
| `rep_objective_value` | integer | That reputation, in reputation points. |
| `players_slain` | integer | Number of enemy players to kill in the zone of the quest (`zone_or_sort`). 0 = none. *WotLK* |
| `limit_time_sec` | integer | Time to complete the quest after taking it, in seconds. 0 = no limit. |
| `src_item_id` | integer, optional | Item given to the player who takes the quest (unless they already have enough of it), taken back if they abandon the quest. Empty = none. |
| `src_item_count` | integer | How many of that item. 0 = one. |
| `src_spell_id` | integer | Spell the player casts on themselves when they take the quest: a row of [`spell`](../tables/spell.md). 0 = none. |

## Rewards

The items are in [`quest_reward_item`](#quest_reward_item), the reputation in [`quest_reward_reputation`](#quest_reward_reputation).

| Column | Type | Meaning |
|---|---|---|
| `reward_or_required_money` | integer | Above 0: money given when the quest is turned in. Below 0: money the player must pay to turn it in. In copper. |
| `reward_money_max_level` | integer | Money given instead of experience to a player at the maximum level, in copper. In Vanilla and TBC, the experience the quest gives is also computed from this value and the quest level. |
| `reward_xp_id` | integer | Experience given: the column of [QuestXP](../client/QuestXP.md) to read, in the row of the quest level. *WotLK* |
| `reward_spell_id` | integer | Spell shown as the reward. When `reward_spell_cast_id` is 0, this spell is cast on the player when the quest is turned in. 0 = none. |
| `reward_spell_cast_id` | integer | Spell cast on the player when the quest is turned in. 0 = none. |
| `reward_mail_template_id` | integer | Mail sent by the quest giver after the quest is turned in: a row of [MailTemplate](../client/MailTemplate.md). 0 = none. |
| `reward_mail_delay_sec` | integer | Delay before that mail arrives, in seconds. |
| `char_title_id` | integer | Title given to the player: a row of [CharTitles](../client/CharTitles.md). 0 = none. *TBC, WotLK* |
| `bonus_talents` | integer | Extra talent points given. *WotLK* |
| `reward_honorable_kills` | integer | Honor given: as much as this number of honorable kills at the level of the player. *TBC* |
| `reward_honor_addition` | integer | Honor points given. *WotLK* |
| `reward_honor_multiplier` | real | More honor, which grows with the level of the player: this value × a tenth of the base honor of that level. *WotLK* |

## Texts

| Column | Type | Meaning |
|---|---|---|
| `details` | text, optional | Text of the quest when it is offered. |
| `objectives` | text, optional | Short text of the objectives, in the quest log. |
| `request_items_text` | text, optional | Text when the player comes back before the end, or must hand in items. Empty: when the quest is complete and has no items to hand in, the reward window opens at once. |
| `offer_reward_text` | text, optional | Text when the player turns the quest in. |
| `end_text` | text, optional | Line shown among the objectives for an objective done by exploring a place or by a scripted event, for example *Scout through the Fargodeep Mine*. |
| `completed_text` | text, optional | Text shown in the quest log once all the objectives are done, for example *Return to Deputy Willem*. *WotLK* |

## Point of the quest

A point sent to the game client with the data of the quest.

| Column | Type | Meaning |
|---|---|---|
| `point_map_id` | integer | Map of the point: a row of [Map](../client/Map.md). |
| `point_x`, `point_y` | real | Position of the point, in yards. |
| `point_opt` | integer | Sent with the point; its meaning is not known. |

## Flags

| Column | Meaning |
|---|---|
| `quest_flags` | What the game client knows of the quest: it can be shared, it is daily or weekly, a raid quest, failed on death, rewarded without being turned in… |
| `quest_special_flags` | Behaviour on the server: repeatable, completed by an area trigger or a script event, monthly, dungeon finder quest… The server adds some bits itself from the objectives. |

## quest_template_override

The values of the older expansions, when they differ from those of `quest_template`. How to read them: [Tables with an override table](../concepts.md#tables-with-an-override-table).

- **Key:** `entry`, `expansion_mask`.

| Column | Type | Meaning |
|---|---|---|
| `entry` | integer | The quest. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `override_mask` | integer | Which of the columns below replace those of `quest_template`: one bit per column, given by `meta_override_column`. |
| every other column | optional | Same meaning as in `quest_template`. |

## quest_req_item

The items of the quest's objectives.

- **Key:** `quest_id`, `item_kind`, `slot`, `expansion_mask`.

| Column | Type | Meaning |
|---|---|---|
| `quest_id` | integer | The quest. |
| `item_kind` | text | `required`: items to bring back; they are taken from the player when the quest is turned in. `source`: items the player needs while doing the quest, for example a tool; those bound to the quest are taken back when the quest ends or is abandoned. |
| `slot` | integer | Rank in its list: 1 to 4 (`required`: 1 to 6 in WotLK). |
| `expansion_mask` | integer | Expansions this row counts for. |
| `item_id` | integer, optional | The item: a row of [`item_template`](../tables/item_template.md). Empty = no item (the count is then ignored). |
| `item_count` | integer | `required`: how many to bring back. `source`: how many the player can hold; while the quest is in progress, the item drops for the player until they have this many (0 = a full stack). |

## quest_req_goal

The creatures, game objects and spells of the quest's objectives: up to four.

- **Key:** `quest_id`, `slot`, `expansion_mask`.

| Column | Type | Meaning |
|---|---|---|
| `quest_id` | integer | The quest. |
| `slot` | integer | Number of the objective, 1 to 4. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `creature_id` | integer, optional | Creature to kill: a row of [`creature_template`](../tables/creature_template.md). Scripts can also give the credit, for example after a talk. |
| `gameobject_id` | integer, optional | Game object to use: a row of [`gameobject_template`](../tables/gameobject_template.md). Only one of `creature_id` and `gameobject_id` is set. |
| `target_count` | integer | How many times. |
| `spell_cast_id` | integer, optional | Spell the player must cast on the creature or game object: the casts count instead of the kills. Without a creature or game object, a spell that completes the quest or sends a script event. Empty = none. |
| `objective_text` | text, optional | Text of the objective in the quest log. Empty = the text the game client writes itself. |

## quest_reward_item

The items given when the quest is turned in.

- **Key:** `quest_id`, `reward_kind`, `slot`, `expansion_mask`.

| Column | Type | Meaning |
|---|---|---|
| `quest_id` | integer | The quest. |
| `reward_kind` | text | `fixed`: given in any case (up to 4). `choice`: the player picks one of them (up to 6). |
| `slot` | integer | Rank in its list, from 1. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `item_id` | integer, optional | The item: a row of `item_template`. Empty = no item. |
| `item_count` | integer | How many. |

## quest_reward_reputation

The reputation given (or taken) when the quest is turned in. The server then applies the rates of [`reputation_reward_rate`](faction.md#reputation_reward_rate), lowers the gain of quests far below the player's level, and passes a share to other factions ([`reputation_spillover`](faction.md#reputation_spillover)).

- **Key:** `quest_id`, `slot`, `expansion_mask`.

| Column | Type | Meaning |
|---|---|---|
| `quest_id` | integer | The quest. |
| `slot` | integer | Rank, 1 to 5. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `faction_id` | integer | The faction: a row of [Faction](../client/Faction.md). |
| `value` | integer | Reputation given (taken when below 0), in hundredths of a point, in every expansion: 2500 = 25 points. In WotLK, 0 = use `value_id`. |
| `value_id` | integer | Reputation given, read from the game client when `value` is 0: the column (the absolute value) of [QuestFactionReward](../client/QuestFactionReward.md), in its first row when 0 or above, in its second row when below 0. *WotLK* |
| `max_value` | integer | The quest gives no reputation beyond this value: the gain stops there. In reputation points; 42,999, the top of Exalted, sets no limit. *TBC, WotLK* |

## quest_emote

The animations of the quest giver during the dialogue of the quest.

- **Key:** `quest_id`, `phase`, `slot`, `expansion_mask`.

| Column | Type | Meaning |
|---|---|---|
| `quest_id` | integer | The quest. |
| `phase` | text | When it is played: `details` (the quest is offered, up to 4), `offer_reward` (the player turns it in, up to 4), `incomplete` (the player comes back before the end), `complete` (the player comes back with the objectives done). |
| `slot` | integer | Order in that phase, from 1. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `emote_id` | integer | The animation: a row of [Emotes](../client/Emotes.md). |
| `delay_ms` | integer | Delay before the animation, in milliseconds. |

## creature_quest

The creatures that give a quest and the creatures that take it back.

- **Key:** `creature_id`, `quest_id`, `role`.

| Column | Type | Meaning |
|---|---|---|
| `creature_id` | integer | The creature: a row of `creature_template`. |
| `quest_id` | integer | The quest. |
| `role` | text | `start`: the creature gives the quest. `end`: the player turns the quest in to it. |
| `expansion_mask` | integer | Expansions this row counts for. |

## gameobject_quest

The same for game objects.

- **Key:** `gameobject_id`, `quest_id`, `role`.

| Column | Type | Meaning |
|---|---|---|
| `gameobject_id` | integer | The game object: a row of `gameobject_template`. |
| `quest_id` | integer | The quest. |
| `role` | text | `start`: the game object gives the quest. `end`: the player turns the quest in to it. |
| `expansion_mask` | integer | Expansions this row counts for. |

## Related tables

| Table | What it holds |
|---|---|
| `quest_template_locale`, `quest_req_goal_locale` | Title, texts and objectives in other languages. |
| [`areatrigger_quest`](areatrigger_teleport.md#areatrigger_quest) | Places to explore. |
| [`quest_poi`](quest_poi.md) | Areas of the objectives on the map (WotLK). |
| [`game_event_quest`](game_event.md#game_event_quest) | Quests available only during a game event. |
| [`conditions`](conditions.md) | The requirement of `required_condition_id`. |
| [`spell_area`](../tables/spell_area.md), [`npc_spellclick_spell`](npc_spellclick_spell.md) | Auras and clicks that depend on a quest. |
| [`instance_access`](instance_template.md#instance_access), [`lfg_dungeon_reward`](lfg_dungeon_template.md#lfg_dungeon_reward) | Quests that open a dungeon, quests given by the dungeon finder. |
