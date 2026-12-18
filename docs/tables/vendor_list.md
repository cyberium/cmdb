# vendor_list

Lists of items sold by vendors. A list is either shared by several vendors or made for a single creature; [`creature_vendor_list`](#creature_vendor_list) says which lists each vendor sells.

- **Key:** `id`.
- **Numbers:** a list made for a single creature is numbered 1,000,000 + the creature's `entry`; the lower numbers are shared lists. See [Identifiers](../concepts.md#identifiers).
- **Expansions:** the rows of `vendor_list_item` and `creature_vendor_list` count for the expansions of their `expansion_mask`: see [Tables with versions](../concepts.md#tables-with-versions).

A column marked *TBC, WotLK* or *WotLK* does not exist in the older expansions.

| Column | Type | Meaning |
|---|---|---|
| `id` | integer | Identifier of the list. |

## vendor_list_item

The items of a list.

- **Key:** `vendor_list_id`, `item_id`, `extended_cost`, `expansion_mask`. The same item can be sold twice in one list, for two different costs.

| Column | Type | Meaning |
|---|---|---|
| `vendor_list_id` | integer | The list (`vendor_list.id`). |
| `item_id` | integer | The item sold: a row of [`item_template`](item_template.md). Its price is [`item_template.buy_price`](../tables/item_template.md). |
| `extended_cost` | integer | Other cost of the item (honor, arena points, tokens…): a row of [ItemExtendedCost](../client/ItemExtendedCost.md). 0 = money only. *TBC, WotLK* |
| `expansion_mask` | integer | Expansions this row counts for. |
| `max_count` | integer | Number in stock. 0 = unlimited. |
| `restock_sec` | integer | For a limited stock: every `restock_sec` seconds, one purchase (`buy_count` items) comes back, up to `max_count`. |
| `slot` | integer | Position in the vendor window: the items are shown in this order. |
| `condition_id` | integer, optional | Condition for the item to be offered: a row of [`conditions`](../tables/conditions.md). Empty = always. |
| `comment` | text, optional | Free comment for humans. |

## creature_vendor_list

The lists each vendor sells. A vendor can sell two lists: its own and a shared one. The game shows its own list first.

- **Key:** `creature_id`, `vendor_list_id`.

| Column | Type | Meaning |
|---|---|---|
| `creature_id` | integer | The vendor: a row of [`creature_template`](../tables/creature_template.md). It needs the vendor bit of `npc_flags`. |
| `vendor_list_id` | integer | The list it sells (`vendor_list.id`). |
| `expansion_mask` | integer | Expansions this row counts for. |

## Related tables

| Table | What it holds |
|---|---|
| `creature_template` | The vendors (`npc_flags`). |
| [`item_template`](item_template.md) | The items and their prices. |
| [`game_event_creature_data`](../tables/game_event.md#game_event_creature_data) | A list a creature sells during a game event (`vendor_list_id`, TBC). |
| `conditions` | Conditions of the items. |
