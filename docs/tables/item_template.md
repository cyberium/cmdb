# item_template

One row per kind of item: weapons, armor, bags, potions, recipes, quest items… Its statistics, damage, spells and sockets are in small tables of their own, on this page.

- **Key:** `entry`.
- **Expansions:** `expansion_mask` says in which expansions the item exists (1 = Vanilla, 2 = TBC, 4 = WotLK, added together). The values below are the ones the most recent of these expansions uses. When an older expansion uses other values, they are in [`item_template_override`](#item_template_override): see [Values per expansion](../concepts.md#values-per-expansion).
- **Tables of an item:** [`item_stat`](#item_stat), [`item_resistance`](#item_resistance), [`item_damage`](#item_damage), [`item_spell`](#item_spell), [`item_socket`](#item_socket) and the others below keep one row per version: a row counts for the expansions of its `expansion_mask` (see [Tables with versions](../concepts.md#tables-with-versions)).
- **Flags:** a *flags* column holds named bits. A bit means the same thing in every expansion. The names are listed in [Flags](../FLAGS.md).

A column marked *TBC, WotLK* or *WotLK* does not exist in the older expansions.

## Identity

| Column | Type | Meaning |
|---|---|---|
| `entry` | integer | Identifier of the item. |
| `expansion_mask` | integer | Expansions where the item exists (see above). |
| `name` | text | Name shown in game, in English. Other languages: [`item_template_locale`](../tables/translations.md). |
| `description` | text, optional | Yellow text shown at the bottom of the tooltip. Empty = none. |
| `item_class` | integer | Kind of item: 0 consumable, 1 container, 2 weapon, 3 gem, 4 armor, 5 reagent, 6 projectile, 7 trade goods, 9 recipe, 11 quiver, 12 quest, 13 key, 15 miscellaneous, 16 glyph (WotLK)…: a row of [ItemClass](../client/ItemClass.md). |
| `item_subclass` | integer | Kind within its class (axe or sword, cloth or plate…): a row of [ItemSubClass](../client/ItemSubClass.md). |
| `quality` | integer | Color of the name: 0 poor (grey), 1 common (white), 2 uncommon (green), 3 rare (blue), 4 epic (purple), 5 legendary (orange), 6 artifact, 7 heirloom (WotLK). |
| `item_level` | integer | Level of the item: how strong it is, not the level needed to use it. |

## Look and sound

| Column | Type | Meaning |
|---|---|---|
| `display_id` | integer | Its icon and 3D model: a row of [ItemDisplayInfo](../client/ItemDisplayInfo.md). |
| `material` | integer | Material, for the sounds it makes: a row of [Material](../client/Material.md). −1 = consumables. |
| `sheath` | integer | Where the weapon is carried when sheathed: 0 not shown, 1 main hand, 2 off hand, 3 large weapon on the back (left), 4 large weapon on the back (right), 5 at the hip (left), 6 at the hip (right), 7 shield. |
| `sound_override_subclass` | integer | Subclass whose sounds the game client plays for it. −1 = the sounds of its own subclass. *TBC, WotLK* |

## Price and stacks

| Column | Type | Meaning |
|---|---|---|
| `buy_price` | integer | Price at a vendor, in copper (1 gold = 10,000 copper), for `buy_count` items. |
| `buy_count` | integer | Number of items a player gets in one purchase. |
| `sell_price` | integer | What a vendor pays for it, in copper. 0 = vendors do not buy it. |
| `stackable` | integer | Largest stack. 1 = it does not stack; 0 is read as 1. Vanilla and TBC allow at most 255. −1 = no limit, kept in the currency tab (WotLK). |
| `max_count` | integer | Most copies a player can own. 0 or less = no limit. |
| `item_limit_category` | integer | Group of items with a shared limit on how many a player can carry or equip: a row of [ItemLimitCategory](../client/ItemLimitCategory.md). 0 = none. *WotLK* |

## Who can use it

| Column | Type | Meaning |
|---|---|---|
| `required_level` | integer | Level a player needs to use it. |
| `required_skill` | integer | Skill a player needs: a row of [SkillLine](../client/SkillLine.md). 0 = none. |
| `required_skill_rank` | integer | Value of that skill the player needs. |
| `required_spell_id` | integer | Spell the player must know: a row of [`spell`](spell.md). 0 = none. |
| `required_reputation_faction` | integer | Faction whose reputation is needed: a row of [Faction](../client/Faction.md). 0 = none. |
| `required_reputation_rank` | integer | Reputation needed with that faction: 0 hated, 1 hostile, 2 unfriendly, 3 neutral, 4 friendly, 5 honored, 6 revered, 7 exalted. |
| `required_honor_rank` | integer | PvP rank needed (the honor ranks of Vanilla). 0 = none. TBC and WotLK servers only send it to the game client. |
| `required_city_rank` | integer | Citizen rank needed. The servers only send it to the game client. 0 = none. |
| `class_mask` | flags, optional | Classes that can use it. Empty = every class; 0 = none. |
| `race_mask` | flags, optional | Races that can use it. Empty = every race; 0 = none. |
| `area_id` | integer | Zone the item belongs to: it is destroyed when its owner leaves the zone. A row of [AreaTable](../client/AreaTable.md). 0 = none. |
| `map_id` | integer | Map the item belongs to: it is destroyed when its owner leaves the map. A row of [Map](../client/Map.md). 0 = none. |
| `holiday_id` | integer | Holiday outside of which it cannot be used: a row of [Holidays](../client/Holidays.md). 0 = none. *WotLK* |

## Equipment

| Column | Type | Meaning |
|---|---|---|
| `inventory_type` | integer | Where it is worn: 1 head, 2 neck, 3 shoulders, 5 chest, 13 one-hand weapon, 14 shield, 16 back, 17 two-hand weapon, 18 bag, 28 relic… (the game's numbers). 0 = it cannot be equipped. |
| `armor` | integer | Armor it gives. |
| `block` | integer | Block value of a shield. |
| `delay_ms` | integer | Weapon speed: time between two hits, in milliseconds. Its damage is in [`item_damage`](#item_damage). |
| `ammo_type` | integer | Ammunition a ranged weapon uses: 2 arrows, 3 bullets. 0 = none. |
| `ranged_mod_range` | real | Range of a ranged weapon, in percent of the range of the shooting spell. |
| `max_durability` | integer | Durability when new. 0 = it never breaks. |
| `armor_damage_modifier` | real | Bonus armor that the game client shows on the item. The servers do not add it. *TBC, WotLK* |
| `item_set` | integer | Set the item belongs to: a row of [ItemSet](../client/ItemSet.md). 0 = none. |
| `stats_count` | integer | Number of statistics: only the first `stats_count` positions of [`item_stat`](#item_stat) count, on the server and in the game client. *WotLK* |
| `scaling_stat_distribution` | integer | Statistics that grow with the level of the player (heirlooms): a row of [ScalingStatDistribution](../client/ScalingStatDistribution.md). 0 = none. *WotLK* |
| `scaling_stat_value` | integer | Mask that chooses which values of [ScalingStatValues](../client/ScalingStatValues.md) an heirloom uses. *WotLK* |
| `random_property` | integer | Group of random enchantments (*of the Eagle*…): the `group_id` of [`item_random_enchantment`](#item_random_enchantment). 0 = none. |
| `random_suffix` | integer | Group of random suffixes, also in [`item_random_enchantment`](#item_random_enchantment). 0 = none. *TBC, WotLK* |
| `socket_bonus` | integer | Bonus when every socket holds a gem of its color: a row of [SpellItemEnchantment](../client/SpellItemEnchantment.md). 0 = none. *TBC, WotLK* |
| `gem_properties` | integer | What the item does as a gem: a row of [GemProperties](../client/GemProperties.md). 0 = not a gem. *TBC, WotLK* |

Its statistics, resistances, spells and sockets are in the tables below.

## Use

| Column | Type | Meaning |
|---|---|---|
| `bonding` | integer | When it becomes soulbound: 0 never, 1 when picked up, 2 when equipped, 3 when used, 4 quest item, 5 quest item (second kind). |
| `start_quest_id` | integer, optional | Quest the item starts when used: a row of [`quest_template`](../tables/quest_template.md). Empty = none. |
| `page_text_id` | integer, optional | First page of its text (letters, books): a row of [`page_text`](../tables/page_text.md#page_text). Empty = none. |
| `page_material` | integer | Background of its text pages: a row of [PageTextMaterial](../client/PageTextMaterial.md). |
| `language_id` | integer | Language its text is written in: a row of [Languages](../client/Languages.md). 0 = understood by everyone. |
| `lock_id` | integer | Lock to open it (lockboxes): a row of [Lock](../client/Lock.md). 0 = none. |
| `duration` | integer | Life of the item, in seconds: when it runs out, the item disappears, or becomes another item (see [`item_conversion`](#item_conversion)). 0 = unlimited. It counts while the player is in game, or in real time when `item_extra_flags` says so. |
| `totem_category` | integer | Kind of tool the item counts as (mining pick, blacksmith hammer…): a row of [TotemCategory](../client/TotemCategory.md). 0 = none. *TBC, WotLK* |
| `food_type` | integer | Kind of pet food: 1 meat, 2 fish, 3 cheese, 4 bread, 5 fungus, 6 fruit, 7 raw meat, 8 raw fish: a row of [ItemPetFood](../client/ItemPetFood.md). 0 = not food. |
| `container_slots` | integer | Number of slots of a bag. |
| `bag_family` | flags | Kinds of special bags that can hold the item: quivers, herb bags, gem bags, the keyring… |

## Loot

| Column | Type | Meaning |
|---|---|---|
| `min_money_loot` | integer | Smallest amount of money inside, when a player opens it, in copper. |
| `max_money_loot` | integer | Largest amount of money inside, in copper. |
| `disenchant_loot_id` | integer, optional | What disenchanting gives: the rows of [`loot_item`](loot_item.md) with `loot_type = 'disenchant'` and this id. Empty = it cannot be disenchanted. |
| `required_disenchant_skill` | integer | Enchanting skill needed to disenchant it. −1 = it cannot be disenchanted. *TBC, WotLK* |

The items found inside an item that can be opened are the rows of [`loot_item`](../tables/loot_item.md) with `loot_type = 'item'` and the `entry` of the item.

## Flags

| Column | Meaning |
|---|---|
| `item_flags` | General properties: conjured, contains loot, unique when equipped, bound to the account… |
| `item_flags_2` | More properties: Horde or Alliance only, can only be rolled *greed*… *WotLK* |
| `item_extra_flags` | Behaviour on the server: its duration counts in real time, it drops whatever the quest status… |

## item_template_override

The values of the older expansions, when they differ from the base row: see [Tables with an override table](../concepts.md#tables-with-an-override-table).

| Column | Type | Meaning |
|---|---|---|
| `entry` | integer | The item (`item_template.entry`). |
| `expansion_mask` | integer | Expansions this row counts for. |
| `override_mask` | integer | Which columns of this row replace the base values: one bit per column, given by `meta_override_column`. |
| every other column | | Same name and meaning as in `item_template`. Read only when its bit is set in `override_mask`. |

## item_stat

Statistics the item adds (strength, stamina, ratings…).

- **Key:** `item_id`, `slot`, `expansion_mask`.

| Column | Type | Meaning |
|---|---|---|
| `item_id` | integer | The item (`item_template.entry`). |
| `slot` | integer | Position of the statistic, 1 to 10. The game client shows them in this order. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `stat_type` | integer | Statistic, in the game's numbers of the expansion: 0 mana, 1 health, 3 agility, 4 strength, 5 intellect, 6 spirit, 7 stamina. TBC and WotLK add ratings from 12 (defense, dodge, hit, critical strike…); WotLK adds more from 38 (attack power, spell power…). |
| `stat_value` | integer | Amount added. It may be negative. |

## item_resistance

Magic resistances the item adds, one row per school.

- **Key:** `item_id`, `school`, `expansion_mask`.

| Column | Type | Meaning |
|---|---|---|
| `item_id` | integer | The item (`item_template.entry`). |
| `school` | integer | 1 holy, 2 fire, 3 nature, 4 frost, 5 shadow, 6 arcane. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `resistance` | integer | Amount added. |

## item_damage

Damage of a weapon. A weapon can deal damage of several schools: one row each.

- **Key:** `item_id`, `slot`, `expansion_mask`.

| Column | Type | Meaning |
|---|---|---|
| `item_id` | integer | The item (`item_template.entry`). |
| `slot` | integer | Position of the damage line, 1 to 5 (WotLK: 1 or 2). |
| `expansion_mask` | integer | Expansions this row counts for. |
| `damage_min` | real | Smallest damage of one hit. |
| `damage_max` | real | Largest damage of one hit. |
| `damage_school` | integer | Kind of damage: 0 physical, 1 holy, 2 fire, 3 nature, 4 frost, 5 shadow, 6 arcane. |

## item_spell

Spells the item casts or gives: when used, when equipped, by chance on a hit…

- **Key:** `item_id`, `slot`, `expansion_mask`.

| Column | Type | Meaning |
|---|---|---|
| `item_id` | integer | The item (`item_template.entry`). |
| `slot` | integer | Position of the spell, 1 to 5. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `spell_id` | integer | The spell: a row of [`spell`](spell.md). 0 = no spell in this slot. |
| `trigger_type` | integer | When the spell happens: 0 when used, 1 when equipped, 2 by chance on a hit, 4 soulstone, 5 Vanilla: when used, without the delay after equipping; TBC, WotLK: while the item is in the bags, 6 the spell taught by the spell of slot 1 (TBC, WotLK). |
| `charges` | integer | Number of uses. 0 = unlimited. Negative = the item disappears after the last one. |
| `ppm_rate` | real | For a chance on hit: average number of times per minute. |
| `cooldown_ms` | integer | Cooldown of this spell when cast from the item, in milliseconds. Negative = the spell's own cooldown. |
| `category` | integer | Group of spells and items that share a cooldown: a row of [SpellCategory](../client/SpellCategory.md). 0 = none. |
| `category_cooldown_ms` | integer | Cooldown of that group, in milliseconds. Negative = the spell's own. |

## item_socket

Sockets of the item, for gems. *TBC, WotLK*

- **Key:** `item_id`, `slot`, `expansion_mask`.

| Column | Type | Meaning |
|---|---|---|
| `item_id` | integer | The item (`item_template.entry`). |
| `slot` | integer | Position of the socket, 1 to 3. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `socket_color` | integer | Color of the socket, added together: 1 meta, 2 red, 4 yellow, 8 blue. |

## item_random_enchantment

Random enchantments: when an item of a group drops, it gets one of the group's enchantments, drawn by chance. `item_template.random_property` and `random_suffix` give the group.

- **Key:** `group_id`, `enchant_id`, `expansion_mask`.

| Column | Type | Meaning |
|---|---|---|
| `group_id` | integer | The group. |
| `enchant_id` | integer | The enchantment: a row of [ItemRandomProperties](../client/ItemRandomProperties.md) for a group named by `random_property`, of [ItemRandomSuffix](../client/ItemRandomSuffix.md) for a group named by `random_suffix`. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `chance` | real | Chance of this enchantment, in percent. The chances of a group add up to 100. |

## item_conversion

Items that become another item. Only the WotLK server reads this table.

- **Key:** `item_id`, `conversion_kind`, `expansion_mask`.

| Column | Type | Meaning |
|---|---|---|
| `item_id` | integer | The item that changes (`item_template.entry`). |
| `conversion_kind` | text | [`faction`](../tables/faction.md): a vendor sells `target_item_id` instead, to players whose race can use it (items bound to the account, with a reputation requirement). `expire`: when its `duration` runs out, the item becomes `target_item_id` instead of disappearing. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `target_item_id` | integer | The item it becomes (`item_template.entry`). |

## item_required_target

Creatures an item can be used on. An item listed here works only on them.

- **Key:** `item_id`, `target_type`, `target_entry`.

| Column | Type | Meaning |
|---|---|---|
| `item_id` | integer | The item (`item_template.entry`). |
| `target_type` | integer | 1 a living creature, 2 a dead creature. |
| `target_entry` | integer | The creature: a row of [`creature_template`](../tables/creature_template.md). |
| `expansion_mask` | integer | Expansions this row counts for. |

## Related tables

| Table | What it holds |
|---|---|
| `item_template_locale` | Name and description in other languages. |
| [`loot_item`](loot_item.md) | Where it drops, and what it contains. |
| [`vendor_list_item`](vendor_list.md#vendor_list_item) | Vendors that sell it. |
| [`skill_discovery`, `skill_extra_item`](skill_discovery.md) | Recipes discovered by crafting, extra items made by specialists. |
| [`creature_equipment`](../tables/creature_equipment.md) | Creatures that hold it as a weapon. |
| [`quest_req_item`](../tables/quest_template.md#quest_req_item), [`quest_reward_item`](../tables/quest_template.md#quest_reward_item) | Quests that ask for it or give it. |
| [`player_create_item`](../tables/player_create_info.md#player_create_item) | Items of a new character. |
