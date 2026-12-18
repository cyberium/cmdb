# creature_equipment

Weapons a creature holds: one row per set of up to three items, in the main hand, the off hand and the ranged slot. A creature template points to a set with [`creature_template.equipment_id`](../tables/creature_template.md); a spawn template ([`creature_spawn_template_version`](creature_spawn_template.md#creature_spawn_template_version)) or a game event can give another one.

- **Key:** `id`. Numbers from 9,000,000 are made by cmdb: see [Identifiers](../concepts.md#identifiers).
- **Expansions:** no `expansion_mask`. A set is shared by every expansion; the rows that use it carry the mask: see [Shared tables](../concepts.md#shared-tables).

A column marked *TBC* exists only in TBC.

## Items

| Column | Type | Meaning |
|---|---|---|
| `id` | integer | Identifier of the set. |
| `main_hand_item_id` | integer, optional | Item in the main hand: a row of [`item_template`](../tables/item_template.md). Empty = nothing. |
| `off_hand_item_id` | integer, optional | Item in the off hand, a weapon or a shield. Empty = nothing. |
| `ranged_item_id` | integer, optional | Ranged weapon. Empty = nothing. |

## What the game client draws

Instead of items, a set can give directly what the game client draws in each of the three places. Such a set has its three item columns empty.

| Column | Type | Meaning |
|---|---|---|
| `raw_display_id_1`, `raw_display_id_2`, `raw_display_id_3` | integer, optional | Model drawn in the main hand, the off hand and the ranged slot: a row of [ItemDisplayInfo](../client/ItemDisplayInfo.md). Empty = nothing. *TBC* |
| `raw_info_1`, `raw_info_2`, `raw_info_3` | integer, optional | Class, subclass and material of the item drawn, one byte each (bytes 0, 1 and 3), as the game client expects them. *TBC* |
| `raw_slot_1`, `raw_slot_2`, `raw_slot_3` | integer, optional | Inventory type of the item drawn (byte 0) and how it is sheathed (byte 1), as the game client expects them. *TBC* |

## Related tables

| Table | What it holds |
|---|---|
| [`creature_template`](creature_template.md) | The creatures and their usual set. |
| [`creature_spawn_template`](creature_spawn_template.md) | Spawn templates, which can give another set. |
| [`game_event_creature_data`](../tables/game_event.md#game_event_creature_data) | Sets given during a game event. |
