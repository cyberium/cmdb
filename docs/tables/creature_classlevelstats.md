# creature_classlevelstats

Base statistics of creatures for each class and level: health, mana, damage, attack power, armor and attributes. A creature takes the row of its `unit_class` and level, then the multipliers of its template (`health_multiplier`, `damage_multiplier`… in [`creature_template`](creature_template.md#base-statistics)) adjust the values. The other tables of this page give fixed values for a single creature, and keep older statistics for reference.

- **Key:** `unit_class`, `level`, `expansion_mask`.
- **Expansions:** each row counts for the expansions of its `expansion_mask`: see [Tables with versions](../concepts.md#tables-with-versions). The values can differ between expansions.

A column marked *TBC, WotLK* or *WotLK* does not exist in the older expansions.

## creature_classlevelstats

Health and damage exist three times. A creature uses the column of its [`creature_template.expansion`](../tables/creature_template.md): `_exp0` for 0, `_exp1` for 1, `_exp2` for 2. The Vanilla servers always use `_exp0`.

| Column | Type | Meaning |
|---|---|---|
| `unit_class` | integer | 1 warrior, 2 paladin, 4 rogue, 8 mage. |
| `level` | integer | Level of the creature. |
| `expansion_mask` | integer | Expansions of this version. |
| `base_health_exp0` | integer | Base health, for a creature whose `expansion` is 0. |
| `base_health_exp1` | integer | Base health, for `expansion` 1. *TBC, WotLK* |
| `base_health_exp2` | integer | Base health, for `expansion` 2. *WotLK* |
| `base_mana` | integer | Base mana. |
| `base_damage_exp0` | real | Base damage of one hit, melee or ranged, before attack power and multipliers, for `expansion` 0. |
| `base_damage_exp1` | real | Same, for `expansion` 1. *TBC, WotLK* |
| `base_damage_exp2` | real | Same, for `expansion` 2. *WotLK* |
| `base_melee_ap` | real | Melee attack power. |
| `base_ranged_ap` | real | Ranged attack power. |
| `base_armor` | integer | Armor. |
| `strength`, `agility`, `stamina`, `intellect`, `spirit` | integer | Attributes. |

A row is used only if its health (or its stamina) is above 0 and its damage above 0.1. A creature that gets no usable row, or whose `expansion` is −1, takes its values from [`creature_cls_override`](#creature_cls_override).

## creature_cls_override

Final values of one creature for some expansions, used instead of those computed from `creature_classlevelstats` and the multipliers. A column that is not empty replaces the computed value; an empty column keeps it. The values are before auras and before the rates of the server.

| Column | Type | Meaning |
|---|---|---|
| `creature_id` | integer | The creature: a row of [`creature_template`](creature_template.md). |
| `expansion_mask` | integer | Expansions of this version. |
| `health_min` | integer, optional | Health at level `min_level`. Between `min_level` and `max_level`, the health grows in a straight line up to `health_max`. |
| `health_max` | integer, optional | Health at level `max_level`. |
| `mana_min`, `mana_max` | integer, optional | Mana at `min_level` and at `max_level`, the same way. |
| `armor` | integer, optional | Armor, agility included, at every level. |
| `melee_damage_min`, `melee_damage_max` | real, optional | Smallest and largest damage of a main-hand melee hit, attack power and multipliers included, at every level. The off hand deals half. |
| `ranged_damage_min`, `ranged_damage_max` | real, optional | Smallest and largest damage of a ranged hit, the same way. |
| `melee_attack_power` | integer, optional | Melee attack power, at every level. |
| `ranged_attack_power` | integer, optional | Ranged attack power, at every level. |

## legacy_creature_stats

Archive: the fixed statistics of each creature from before base values per class and level were used. No server reads it ([Tables of the format](../concepts.md#tables-of-the-format)).

| Column | Type | Meaning |
|---|---|---|
| `creature_id` | integer | The creature: a row of [`creature_template`](creature_template.md). |
| `expansion_mask` | integer | Expansions of these values. |
| `min_level_health`, `max_level_health` | integer | Health at the lowest and at the highest level of the creature. |
| `min_level_mana`, `max_level_mana` | integer | Mana at the lowest and at the highest level. |
| `min_melee_dmg`, `max_melee_dmg` | real | Smallest and largest melee damage. |
| `min_ranged_dmg`, `max_ranged_dmg` | real | Smallest and largest ranged damage. |
| `armor` | integer | Armor. |
| `melee_attack_power`, `ranged_attack_power` | integer | Melee and ranged attack power. |
| `damage_multiplier_old`, `damage_variance_old` | real | Damage multiplier and damage spread of the former damage formula. |

## legacy_classlevelstats

Archive: the base damage of each class and level in the former damage formula. No server reads it.

| Column | Type | Meaning |
|---|---|---|
| `unit_class` | integer | 1 warrior, 2 paladin, 4 rogue, 8 mage. |
| `level` | integer | Level of the creature. |
| `expansion_mask` | integer | Expansions of these values. |
| `base_damage_exp0_old` | real | Former base damage, for `expansion` 0. |
| `base_damage_exp1_old` | real | Former base damage, for `expansion` 1. *TBC, WotLK* |
| `base_damage_exp2_old` | real | Former base damage, for `expansion` 2. *WotLK* |

## Related tables

| Table | What it holds |
|---|---|
| [`creature_template`](creature_template.md) | Class, levels, `expansion` and multipliers of each creature. |
