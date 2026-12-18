# creature_template

One row per kind of creature: its name, level, faction, look, combat values and roles. Every creature placed in the world (table [`creature`](creature.md)) points to one of these templates.

- **Key:** `entry`.
- **Expansions:** `expansion_mask` says in which expansions the creature exists (1 = Vanilla, 2 = TBC, 4 = WotLK, added together). The values below are the ones the most recent of these expansions uses. When an older expansion uses other values, they are in [`creature_template_override`](#related-tables): see [Values per expansion](../concepts.md#values-per-expansion).
- **Flags:** a *flags* column holds named bits. A bit means the same thing in every expansion. The names are listed in [Flags](../FLAGS.md).

A column marked *TBC, WotLK* or *WotLK* does not exist in the older expansions.

## Identity

| Column | Type | Meaning |
|---|---|---|
| `entry` | integer | Identifier of the template. |
| `expansion_mask` | integer | Expansions where the creature exists (see above). |
| `name` | text | Name shown in game, in English. Other languages: [`creature_template_locale`](translations.md). |
| `subname` | text, optional | Line shown under the name, for example *Blacksmithing Trainer*. |
| `icon_name` | text, optional | Mouse cursor shown over the creature, for example `Speak` or `Repair`. *TBC, WotLK* |

## Level and faction

| Column | Type | Meaning |
|---|---|---|
| `min_level` | integer | Lowest level. Each creature placed in the world gets a level between `min_level` and `max_level`. |
| `max_level` | integer | Highest level. |
| [`faction`](../tables/faction.md) | integer | Who it is friendly or hostile to: a row of [FactionTemplate](../client/FactionTemplate.md). |
| `creature_rank` | integer | 0 normal, 1 elite, 2 rare elite, 3 boss, 4 rare. |
| `unit_class` | integer | 1 warrior, 2 paladin, 4 rogue, 8 mage. Sets its kind of power (rage, mana, energy) and its base statistics. |

## Look

| Column | Type | Meaning |
|---|---|---|
| `scale` | real | Size of the model. 1.0 = normal size. 0 = the size set by the model itself in [CreatureDisplayInfo](../client/CreatureDisplayInfo.md). |
| `family` | integer | Family of beasts and demons, used by hunter and warlock pets: a row of [CreatureFamily](../client/CreatureFamily.md). 0 = none. |
| `creature_type` | integer | Beast, dragonkin, demon, elemental, giant, undead, humanoid, critter, mechanical…: a row of [CreatureType](../client/CreatureType.md). 0 = none. |
| `mount_display_id` | integer | Mount shown under the creature: a model of [CreatureDisplayInfo](../client/CreatureDisplayInfo.md). 0 = none. |
| `equipment_id` | integer, optional | Weapons it holds: a row of [`creature_equipment`](creature_equipment.md). |
| `stand_state` | integer | Posture at rest: standing, sitting, lying, kneeling… |
| `sheath_state` | integer | 0 weapons sheathed, 1 melee weapons in hand, 2 ranged weapon in hand. |
| `emote_id` | integer | Animation played in a loop: a row of [Emotes](../client/Emotes.md). 0 = none. |
| `hover_height` | real | Height above the ground when it hovers, in yards. *WotLK* |

Its 3D models are in [`creature_model`](creature_model.md).

## Movement

| Column | Type | Meaning |
|---|---|---|
| `speed_walk` | real | Walking speed. 1.0 = normal speed. |
| `speed_run` | real | Running speed. 1.0 = normal speed. |
| `inhabit_flags` | flags | Where it can move: on the ground, in water, in the air. |
| `move_flags` | flags | Only one bit is used: `levitate`. |
| `movement_info_id` | integer | How fast it turns to face its target: a row of [CreatureMovementInfo](../client/CreatureMovementInfo.md). 0 = default. *WotLK* |
| `vehicle_id` | integer | Seats and controls when it is a vehicle: a row of [Vehicle](../client/Vehicle.md). 0 = not a vehicle. *WotLK* |

## Combat

| Column | Type | Meaning |
|---|---|---|
| `detection_range` | real | Distance at which it notices and attacks a player, in yards. |
| `call_for_help_range` | real | Distance at which it calls nearby allies, in yards. 0 = the server's default. |
| `leash_range` | real | How far it follows from where the fight started before going home, in yards. 0 = no limit. |
| `pursuit_ms` | integer | How long it chases without being hit before going home, in milliseconds. |
| `melee_attack_time_ms` | integer | Time between two melee attacks, in milliseconds. |
| `ranged_attack_time_ms` | integer | Time between two ranged attacks, in milliseconds. |
| `damage_school` | integer | Kind of its melee damage: 0 physical, 1 holy, 2 fire, 3 nature, 4 frost, 5 shadow, 6 arcane. |
| `damage_variance` | real | Spread of its damage around the base value: from base × (1 − v/2) to base × (1 + v/2). |
| `mechanic_immune_mask` | flags | Spell effects it is immune to: stun, fear, root… |
| `school_immune_mask` | flags | Kinds of magic it is immune to. Bit *n* = school *n* of `damage_school`. |
| `immunity_flags` | flags | Immunity to area and chain effects. |

## Base statistics

Health, mana, armor, damage and attributes come from [`creature_classlevelstats`](creature_classlevelstats.md), the base values for each class and level. These columns adjust them.

| Column | Type | Meaning |
|---|---|---|
| `expansion` | integer | Which expansion's base values to use: 0 Vanilla, 1 TBC, 2 WotLK. −1 = none: the values are set one by one in [`creature_cls_override`](creature_classlevelstats.md#creature_cls_override). *TBC, WotLK* |
| `health_multiplier` | real | Health = base health × this value. 0 = the base health as it is. Negative = the base health is not used. |
| `power_multiplier` | real | Same for mana: 0 = the base mana as it is, negative = not used. |
| `damage_multiplier` | real | Damage = base damage × this value (0 gives no damage). Negative = the base damage is not used. |
| `armor_multiplier` | real | Same for armor (0 gives no armor). |
| `strength_multiplier`, `agility_multiplier`, `stamina_multiplier`, `intellect_multiplier`, `spirit_multiplier` | real | Same for each attribute (0 gives 0). |
| `experience_multiplier` | real | Multiplies the experience a player gets for killing it. |

## Loot

| Column | Type | Meaning |
|---|---|---|
| `loot_id` | integer, optional | Items on its corpse: the rows of [`loot_item`](../tables/loot_item.md) with `loot_type = 'creature'` and this id. Empty = no item. |
| `pickpocket_loot_id` | integer, optional | Items stolen by pickpocketing (`loot_type = 'pickpocketing'`). Empty = it cannot be pickpocketed. |
| `skinning_loot_id` | integer, optional | Items from skinning (`loot_type = 'skinning'`). Empty = it cannot be skinned. |
| `min_loot_gold` | integer | Smallest amount of money on its corpse, in copper (1 gold = 10,000 copper). |
| `max_loot_gold` | integer | Largest amount of money, in copper. |
| `kill_credit_1`, `kill_credit_2` | integer, optional | Other creatures counted as killed when this one dies (for quests). |

## Roles and interaction

| Column | Type | Meaning |
|---|---|---|
| `npc_flags` | flags | What it does for players: vendor, trainer, quest giver, banker, flight master… |
| `gossip_menu_id` | integer, optional | Dialogue menu it opens: a row of [`gossip_menu`](gossip_menu.md). |
| `trainer_type` | integer | Kind of trainer: 0 class, 1 mounts, 2 professions, 3 pets. |
| `trainer_class` | integer | Class a class or pet trainer serves. 0 = none. |
| `trainer_race` | integer | Race a mount trainer serves. 0 = none. |
| `trainer_spell_id` | integer, optional | Spell a player must know to use this trainer (profession trainers). |
| `interaction_pause_ms` | integer | How long it stops walking while a player talks to it, in milliseconds. −1 = the server's default. |
| `pet_spell_data_id` | integer | Its spells when a player controls it as a pet: a row of [CreatureSpellData](../client/CreatureSpellData.md). 0 = none. |
| `racial_leader` | integer | 1 = leader of a race (counts for the honor and achievements of killing leaders). |

## Flags

| Column | Meaning |
|---|---|
| `unit_flags` | General state: cannot be attacked, pacified, immune to players or creatures, can swim… |
| `unit_flags_2` | More states. *WotLK* |
| `dynamic_flags` | What the player sees: trackable, looks dead, can be looted… |
| `creature_flags` | Behaviour on the server: always active, civilian, forced to fight with two weapons… |
| `creature_type_flags` | Type details sent to the game client: can be gathered by herbalism, by mining… |
| `static_flags_1` to `static_flags_4` | The fixed properties of the official servers. |
| `regen_flags` | What it regenerates: health, power, power during combat. |
| `pvp_flags` | Player-versus-player state. |

## Other

| Column | Type | Meaning |
|---|---|---|
| `corpse_decay_sec` | integer | How long its corpse stays, in seconds. 0 = the server's default for its rank. |
| `string_id_1`, `string_id_2` | integer, optional | Tags that scripts use to find this creature. |
| `has_addon` | integer | 1 = its posture, weapons and auras are set here, even when 0. 0 = the defaults are used, and its heroic or raid versions may take those of the normal version. |

## creature_template_override

The values of the older expansions, when they differ from the row of `creature_template`: see [Values per expansion](../concepts.md#values-per-expansion).

| Column | Type | Meaning |
|---|---|---|
| `entry` | integer | The creature. |
| `expansion_mask` | integer | The expansions these values are for. |
| `override_mask`, `override_mask_2` | integer | Which columns below replace the values of `creature_template` (one bit per column, given by `meta_override_column`). |
| *every column of `creature_template`* | | The value for these expansions, when its bit is set. |

## Related tables

| Table | What it holds |
|---|---|
| `creature_template_override` | Values of the older expansions, when they differ. |
| [`creature_template_locale`](translations.md) | Name and subname in other languages. |
| [`creature_model`](creature_model.md) | Its 3D models (up to 4), each with a chance to be chosen. |
| [`creature_template_aura`](creature_template_aura.md) | Auras it always has. |
| [`creature_resistance`](creature_resistance.md) | Its magic resistances. |
| [`creature_immunity`](creature_immunity.md) | Sets of immunities it can use. |
| [`creature_equipment`](creature_equipment.md) | Weapons (through `equipment_id`). |
| [`creature_difficulty`](creature_difficulty.md) | Creature used instead in heroic dungeons and 10 or 25-player raids. |
| [`creature_vendor_list`](../tables/vendor_list.md#creature_vendor_list), [`creature_trainer_list`](../tables/trainer_list.md#creature_trainer_list) | What it sells, what it teaches. |
| [`creature_quest`](../tables/quest_template.md#creature_quest) | Quests it gives and takes back. |
| [`creature_onkill_reputation`](creature_onkill_reputation.md) | Reputation earned by killing it. |
| [`creature_action_spell`](creature_action_spell.md) | Its action bar when a player controls it; spells a pet casts by itself. |
| [`creature_quest_item`](creature_quest_item.md) | Quest items it can drop, sent to the game client. *WotLK* |
| [`creature_quest_greeting`](creature_quest_greeting.md) | Greeting above its quests or its spells to learn. |
| [`creature`](creature.md) | Each creature placed in the world. |
