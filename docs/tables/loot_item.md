# loot_item

What a player can find when looting: one row per item that a loot can give, with its chance. The same table holds every kind of loot (creature corpses, chests, fishing, disenchanting…). A loot can also call a shared list of items, a *reference*, through [`loot_reference_link`](#loot_reference_link).

- **Key:** `loot_type`, `loot_id`, `item_id`, `expansion_mask`.
- **Expansions:** a row counts for the expansions of its `expansion_mask`: see [Tables with versions](../concepts.md#tables-with-versions). The same is true of every table on this page.

## Kinds of loot

A loot is named by two columns: `loot_type` and `loot_id`. What `loot_id` is depends on the kind:

| `loot_type` | `loot_id` is | Expansions |
|---|---|---|
| [`creature`](../tables/creature.md#creature) | [`creature_template.loot_id`](../tables/creature_template.md) | all |
| `pickpocketing` | `creature_template.pickpocket_loot_id` | all |
| `skinning` | `creature_template.skinning_loot_id` | all |
| [`gameobject`](../tables/gameobject.md#gameobject) | [`gameobject_template.loot_id`](gameobject_template.md#loot) | all |
| `item` | the `entry` of an item that can be opened | all |
| `disenchant` | [`item_template.disenchant_loot_id`](item_template.md#loot) | all |
| `prospecting` | the `entry` of the ore | TBC, WotLK |
| `milling` | the `entry` of the herb | WotLK |
| `fishing` | the area fished in, or else its zone: a row of [AreaTable](../client/AreaTable.md). 0 = junk caught when fishing fails, if the server allows it | all |
| `mail` | a mail template: [`quest_template.reward_mail_template_id`](../tables/quest_template.md), [`mail_level_reward.mail_template_id`](../tables/player_levelstats.md#mail_level_reward)… | all |
| [`spell`](../tables/spell.md) | a spell that creates a random item: a row of [`spell`](spell.md) | WotLK |
| `reference` | the `id` of a [`loot_reference`](#loot_reference): the items of that reference | all |

## How a loot is drawn

- A row with `group_id` 0 is drawn on its own, with its `chance`.
- The rows of a same group (same `loot_type`, `loot_id` and `group_id` other than 0) give at most one item together. Each row with a chance above 0 is chosen with its chance. With the chance left over, one of the rows with a chance of 0 is chosen, all equally likely. The chances of a group should not add up to more than 100.
- A row with `needs_quest` = 1 is seen only by the players whose quests need the item.
- A row with a `condition_id` is drawn only when its condition is met.

## Columns

| Column | Type | Meaning |
|---|---|---|
| `loot_type` | text | Kind of loot (see above). |
| `loot_id` | integer | Which loot of that kind (see above). |
| `item_id` | integer | The item: a row of [`item_template`](item_template.md). |
| `expansion_mask` | integer | Expansions this row counts for. |
| `chance` | real | Chance to get the item, in percent. 0 is allowed only inside a group (see above). |
| `needs_quest` | integer | 1 = a quest item, seen only by the players who need it. 0 = for everyone. |
| `group_id` | integer | Group of the row, 0 to 127. 0 = no group. |
| `min_count` | integer | Smallest number of copies given, at least 1. |
| `max_count` | integer | Largest number of copies given, at most 255. The number is drawn between `min_count` and `max_count`. |
| `condition_id` | integer, optional | Condition for the item to drop: a row of [`conditions`](../tables/conditions.md). Empty = always. |
| `comment` | text, optional | Free comment for humans. |

## loot_reference_link

A loot that calls a reference: the items of the reference are drawn as if they were in this loot.

- **Key:** `loot_type`, `loot_id`, `loot_reference_id`, `occurrence`, `expansion_mask`.

| Column | Type | Meaning |
|---|---|---|
| `loot_type` | text | Kind of the calling loot, as in `loot_item`. A reference can call another reference (`reference`). |
| `loot_id` | integer | Which loot calls it, as in `loot_item`. |
| `loot_reference_id` | integer | The reference called: a row of [`loot_reference`](#loot_reference). |
| `occurrence` | integer | 0 for the first call of this reference by this loot, 1 for the second… A loot can call the same reference more than once. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `chance` | real | Chance to call the reference, in percent, with the same group rules as `loot_item`. Outside a group it must be above 0. |
| `needs_quest` | integer | Keep 0: the servers skip a call marked 1. |
| `group_id` | integer | Group of the call, 0 to 127, as in `loot_item`. 0 = no group. |
| `max_count` | integer | Number of times the reference is drawn when it is called, at most 255. |
| `condition_id` | integer, optional | Condition for the call: a row of `conditions`. Empty = always. |
| `comment` | text, optional | Free comment for humans. |
| `placeholder_item_id` | integer, optional | Item number the servers give to a call inside a group: they compare it with the items already in the loot, and with the items players need for quests. Empty = the `loot_reference_id` itself. |

## loot_reference

The shared lists of items. The items of a reference are the rows of `loot_item` with `loot_type = 'reference'` and `loot_id` = its `id`; it can also call other references.

- **Key:** `id`.

| Column | Type | Meaning |
|---|---|---|
| `id` | integer | Identifier of the reference. |

## loot_reference_name

A name for a reference, for humans: the boss, or the levels of a world drop, it is made for.

- **Key:** `loot_reference_id`, `expansion_mask`.

| Column | Type | Meaning |
|---|---|---|
| `loot_reference_id` | integer | The reference (`loot_reference.id`). |
| `expansion_mask` | integer | Expansions this name counts for. |
| `name` | text | The name. |

## Related tables

| Table | What it holds |
|---|---|
| `creature_template` | Creature loot, pickpocketing and skinning (`loot_id`, `pickpocket_loot_id`, `skinning_loot_id`), and the money on a corpse. |
| [`gameobject_template`](gameobject_template.md) | Chest loot (`loot_id`) and the money inside. |
| [`item_template`](item_template.md) | The items, disenchanting (`disenchant_loot_id`) and the money inside an item. |
| `conditions` | Conditions of the rows. |
