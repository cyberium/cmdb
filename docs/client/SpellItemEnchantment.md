# SpellItemEnchantment (game client file)

`SpellItemEnchantment.dbc` is a file of the game client, not of the database. It lists the enchantments that an item can carry: the enchantments of enchanters, weapon oils and poisons, the bonuses of gems and of sockets. The database only stores the number of a row.

**Used by:** [`item_template.socket_bonus`](../tables/item_template.md#equipment). The bonus of a gem is a row of this file too, given by [GemProperties](GemProperties.md).

## What a row holds

The main fields; see WoWDBDefs for the others.

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| Effect (3 fields) | What the enchantment does: up to three effects, see below. 0 = no effect. |
| EffectPointsMin (3 fields) | Amount of each effect. |
| EffectArg (3 fields) | Argument of each effect: a spell, a statistic or a school, see below. |
| Name | Text shown on the item: `+15 Agility`, `Crusader`. |
| ItemVisual | Visual effect shown on the item: a row of the client file `ItemVisuals`. 0 = none. |
| Src_itemID | The gem that gives this bonus. *TBC, WotLK* |
| Condition_ID | Condition of a meta gem (for example a count of gems of a color): a row of the client file `SpellItemEnchantmentCondition`. 0 = none. *TBC, WotLK* |
| RequiredSkillID, RequiredSkillRank | Profession and level the player needs: Enchanting 350 for the ring enchantments of enchanters. *WotLK* |

The effects:

| Effect | What it does | EffectPointsMin | EffectArg |
|---|---|---|---|
| 1 | Casts a spell, by chance, when the weapon hits. | Chance in percent; 0 = the servers' default chance. [`spell_proc_item_enchant`](../tables/spell_proc.md#spell_proc_item_enchant) can give a rate instead. | The spell. |
| 2 | More weapon damage. | The damage. | |
| 3 | Gives a spell while the item is worn. | | The spell. |
| 4 | Resistance or armor. | The amount. | The school: 0 armor, 1 holy, 2 fire, 3 nature, 4 frost, 5 shadow, 6 arcane. |
| 5 | A statistic. *TBC, WotLK* | The amount. | The statistic, numbered as [`item_stat.stat_type`](../tables/item_template.md#item_stat). |
| 6 | More weapon damage for a shaman, by second of weapon speed (*Rockbiter Weapon*). *TBC, WotLK* | The damage. | |
| 7 | A spell the player can use from the item. *WotLK* | | The spell. |
| 8 | An extra socket. *WotLK* | | |

## The rows

| | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|
| Rows | 1460 | 2043 | 2656 |
| Highest ID | 2721 | 3340 | 3883 |

The numbers are kept from one client to the next, but the content of a row can change. Row 2564 is *Agility +15* in Vanilla, a spell given while worn (effect 3, spell 23794); it is *+15 Agility* in WotLK, a statistic (effect 5, statistic 3, amount 15). Row 1, *Rockbiter 3*, is a spell while worn in Vanilla and effect 6 from TBC on.

Examples, as in the WotLK client:

| ID | Name | Effect |
|---|---|---|
| 1900 | Crusader | Effect 1: spell 20007 by chance on a hit. The same in the three clients. |
| 2868 | +6 Stamina | Effect 5: statistic 7 (stamina), 6. A socket bonus, the same in TBC. |
| 2874 | +4 Critical Strike Rating | Effect 5: statistic 32 (critical strike rating), 4. A socket bonus, the same in TBC. |
| 2686 | +8 Strength | Effect 5: statistic 4 (strength), 8. The bonus of the gem 23233. In TBC, effect 3: spell 9103 while worn. |
| 2704 | +12 Strength if 4 blue gems equipped | Effect 5: statistic 4 (strength), 12. The bonus of the meta gem 23366, with a condition. |

Field names: [WoWDBDefs, SpellItemEnchantment](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/SpellItemEnchantment.dbd).
