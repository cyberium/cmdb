# creature_quest_item

Quest items a creature can drop, sent to the WotLK game client with the description of the creature. The items it really drops come from its loot ([`loot_item`](../tables/loot_item.md)). Vanilla and TBC do not have this list.

- **Key:** `creature_id`, `slot`, `expansion_mask`.
- **Expansions:** each row counts for the expansions of its `expansion_mask`: see [Tables with versions](../concepts.md#tables-with-versions).

A column marked *WotLK* does not exist in the older expansions.

| Column | Type | Meaning |
|---|---|---|
| `creature_id` | integer | The creature: a row of [`creature_template`](creature_template.md). |
| `slot` | integer | Place in the list, 1 to 6. |
| `expansion_mask` | integer | Expansions of this version. |
| `item_id` | integer | The item: a row of [`item_template`](../tables/item_template.md). *WotLK* |

## Related tables

| Table | What it holds |
|---|---|
| [`creature_template`](creature_template.md) | The creature and its loot (`loot_id`). |
