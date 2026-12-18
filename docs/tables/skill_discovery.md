# skill_discovery, skill_extra_item, skill_fishing_base_level

Three small tables about professions: recipes a player can discover while crafting, extra items made by specialists, and the fishing skill each zone asks for.

- **Expansions:** a row counts for the expansions of its `expansion_mask`: see [Tables with versions](../concepts.md#tables-with-versions).

A column marked *TBC, WotLK* or *WotLK* does not exist in the older expansions.

## skill_discovery

Recipes a player can discover. Only the TBC and WotLK servers read this table.

- **Key:** `spell_id`, `required_spell_id`, `expansion_mask`.

| Column | Type | Meaning |
|---|---|---|
| `spell_id` | integer | The recipe discovered: a row of [`spell`](spell.md). |
| `required_spell_id` | integer | Spell whose use can discover the recipe (a research spell): a row of [`spell`](spell.md). 0 = any recipe of the same profession can discover it. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `required_skill_value` | integer | Profession skill the player needs. *WotLK* |
| `chance` | real | Chance to discover it, in percent. Above 0. |

## skill_extra_item

Extra items made by a player who knows a specialization (for example an alchemy specialization). Only the TBC and WotLK servers read this table.

- **Key:** `spell_id`, `expansion_mask`.

| Column | Type | Meaning |
|---|---|---|
| `spell_id` | integer | The crafting spell: a row of [`spell`](spell.md). |
| `expansion_mask` | integer | Expansions this row counts for. |
| `required_specialization` | integer | Spell of the specialization the player must know: a row of [`spell`](spell.md). |
| `additional_chance` | real | Chance, in percent, to make one more item. It is tried again after each success. |
| `additional_max_num` | integer | Largest number of extra items. |

## skill_fishing_base_level

How hard it is to fish in a zone.

- **Key:** `area_id`, `expansion_mask`.

| Column | Type | Meaning |
|---|---|---|
| `area_id` | integer | The area or zone: a row of [AreaTable](../client/AreaTable.md). The servers look for the area first, then for its zone. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `skill_level` | integer | Base fishing level of the zone. A player catches something with a chance, in percent, of: fishing skill of the player − this value + 5. It may be negative. |

## Related tables

| Table | What it holds |
|---|---|
| [`spell`](spell.md) | The recipes and crafting spells. |
| [`loot_item`](loot_item.md) | What fishing gives in each zone (`loot_type = 'fishing'`). |
