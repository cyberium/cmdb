# ScalingStatValues (game client file)

`ScalingStatValues.dbc` is a file of the game client, not of the database. It gives, for each level of the player from 1 to 80, the values of the items that grow with the player's level (the heirlooms): budgets of statistics, armor, weapon damage, spell power. The database stores a mask that chooses which of these values an item uses.

**Exists in:** WotLK 3.3.5a only.

**Used by:** [`item_template.scaling_stat_value`](../tables/item_template.md#equipment), a mask of the bits below. Its statistics come from [ScalingStatDistribution](ScalingStatDistribution.md).

## What a row holds

| Field | Meaning |
|---|---|
| ID | Number of the row. The server does not use it: it looks rows up by Charlevel. |
| Charlevel | The level of the player, 1 to 80. One row per level. |
| ShoulderBudget, TrinketBudget, WeaponBudget1H, RangedBudget, PrimaryBudget, TertiaryBudget | Budgets of statistics, shared out by [ScalingStatDistribution](ScalingStatDistribution.md). |
| ClothShoulderArmor … PlateShoulderArmor, ClothCloakArmor, ClothChestArmor … PlateChestArmor | Armor, for each kind of armor and slot. |
| WeaponDPS1H, WeaponDPS2H, SpellcasterDPS1H, SpellcasterDPS2H, RangedDPS, WandDPS | Damage per second of a weapon. |
| SpellPower | Spell power. |

## The bits of `scaling_stat_value`

The WotLK server reads these bits. In each group it takes the first bit set, in the order of this table.

| Bit | Field | Gives |
|---|---|---|
| 0x1 | ShoulderBudget | budget of statistics |
| 0x2 | TrinketBudget | budget of statistics |
| 0x4 | WeaponBudget1H | budget of statistics |
| 0x8 | PrimaryBudget | budget of statistics |
| 0x10 | RangedBudget | budget of statistics |
| 0x40000 | TertiaryBudget | budget of statistics |
| 0x20, 0x40, 0x80, 0x100 | ClothShoulderArmor, LeatherShoulderArmor, MailShoulderArmor, PlateShoulderArmor | armor |
| 0x100000, 0x200000, 0x400000, 0x800000 | ClothChestArmor, LeatherChestArmor, MailChestArmor, PlateChestArmor | armor |
| 0x200, 0x400 | WeaponDPS1H, WeaponDPS2H | damage per second of a weapon |
| 0x800, 0x1000 | SpellcasterDPS1H, SpellcasterDPS2H | damage per second of a weapon |
| 0x2000 | RangedDPS | damage per second of a weapon |
| 0x4000 | WandDPS | damage per second of a weapon |
| 0x8000 | SpellPower | spell power |

- A budget is shared between the statistics of the item's row of [ScalingStatDistribution](ScalingStatDistribution.md).
- An armor replaces the armor of the item.
- A damage per second replaces the first damage of the weapon: the average hit is the damage per second × the weapon's delay in seconds, and the damage goes from 20 % below to 20 % above it for two-handed weapons (0x400, 0x1000), 30 % for the others.
- The spell power is added to the player's spell power.

The server takes the row of the player's level, or of the `Maxlevel` of the item's ScalingStatDistribution when the player is above it.

## Some levels

The file has 80 rows, one per level. A few values:

| Field | Level 1 | Level 10 | Level 20 | Level 40 | Level 60 | Level 70 | Level 80 |
|---|---|---|---|---|---|---|---|
| PrimaryBudget | 3 | 8 | 14 | 26 | 49 | 90 | 131 |
| TertiaryBudget | 1 | 4 | 8 | 14 | 28 | 50 | 73 |
| ShoulderBudget | 2 | 6 | 10 | 19 | 37 | 67 | 97 |
| TrinketBudget | 2 | 6 | 10 | 19 | 37 | 67 | 97 |
| WeaponBudget1H | 1 | 3 | 6 | 11 | 21 | 39 | 56 |
| RangedBudget | 1 | 2 | 4 | 8 | 16 | 28 | 41 |
| PlateChestArmor | 85 | 159 | 201 | 480 | 873 | 1656 | 2093 |
| WeaponDPS1H | 6 | 10 | 16 | 30 | 53 | 95 | 120 |
| WeaponDPS2H | 8 | 13 | 21 | 39 | 68 | 124 | 156 |
| SpellPower | 1 | 8 | 16 | 32 | 57 | 238 | 343 |

Field names: [WoWDBDefs, ScalingStatValues](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/ScalingStatValues.dbd).
