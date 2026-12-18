# spell

One row per spell: the spells of players and creatures, but also the effects of items, auras, talents, and the spells scripts cast. A spell has up to three effects, in [`spell_effect`](#spell_effect), and its reagents are in [`spell_reagent`](#spell_reagent).

- **Key:** `id`.
- **Expansions:** `expansion_mask` says in which expansions the spell exists (1 = Vanilla, 2 = TBC, 4 = WotLK, added together). The values below are the ones the most recent of these expansions uses. When an older expansion uses other values, they are in [`spell_override`](#spell_override): see [Values per expansion](../concepts.md#values-per-expansion).
- **Flags:** a *flags* column holds named bits. A bit means the same thing in every expansion. The names are listed in [Flags](../FLAGS.md).
- **Game numbers:** some columns hold the game's own numbers, which are not the same in every expansion: `mechanic`, the aura states, the family masks, and in `spell_effect` the kinds of effect, of aura and of target. They are stored as each expansion uses them; a number can mean another thing in another expansion.

A column marked *TBC, WotLK* or *WotLK* does not exist in the older expansions; a column marked *Vanilla, TBC* does not exist in WotLK.

## Identity

| Column | Type | Meaning |
|---|---|---|
| `id` | integer | Identifier of the spell: the game's number. |
| `expansion_mask` | integer | Expansions where the spell exists (see above). |
| `name` | text | Name shown in game, in English. Other languages: [`spell_locale`](../tables/translations.md). |
| `rank_text` | text, optional | Text shown under the name, for example *Rank 3*. Empty = none. |
| `spell_icon_id` | integer | Its icon: a row of [SpellIcon](../client/SpellIcon.md). |
| `spell_visual_1` | integer | Its visual effect: a row of [SpellVisual](../client/SpellVisual.md). |
| `spell_visual_2` | integer | A second visual effect: a row of [SpellVisual](../client/SpellVisual.md). *WotLK* |
| `spell_difficulty_id` | integer | The versions of the spell used in heroic dungeons and in 10 or 25-player raids: a row of [SpellDifficulty](../client/SpellDifficulty.md). 0 = none. *WotLK* |

## Kind of spell

| Column | Type | Meaning |
|---|---|---|
| `school_mask` | flags | Schools of the spell: physical, holy, fire, nature, frost, shadow, arcane. |
| `dmg_class` | integer | How it hits: 0 none, 1 magic, 2 melee, 3 ranged. |
| `dispel` | integer | What can dispel its aura: 0 none, 1 magic, 2 curse, 3 disease, 4 poison, 5 stealth, 6 invisibility, 9 enrage…: a row of [SpellDispelType](../client/SpellDispelType.md). |
| `mechanic` | integer | Its mechanic (stun, fear, root, silence…), which immunities and resistances look at: a row of [SpellMechanic](../client/SpellMechanic.md), in the numbers of the expansion. 0 = none. |
| `prevention_type` | integer | What stops it from being cast: 0 nothing, 1 silence, 2 pacify. |
| `spell_family_name` | integer | Class the spell belongs to, so that talents and auras can modify it: 0 generic, 3 mage, 4 warrior, 5 warlock, 6 priest, 7 druid, 8 rogue, 9 hunter, 10 paladin, 11 shaman, 13 potion, 15 death knight, 17 pet… |
| `spell_family_flags_0` | integer | Bits 0 to 31 of the mask that tells this spell apart within its family. Talents and auras name the spells they modify with these bits. The bits are not the same in every expansion. |
| `spell_family_flags_1` | integer | Bits 32 to 63 of the same mask. |
| `spell_family_flags_2` | integer | Bits 64 to 95 of the same mask. *WotLK* |

## Level

The values of an effect can grow with the level of the caster: see `real_points_per_level` in [`spell_effect`](#spell_effect).

| Column | Type | Meaning |
|---|---|---|
| `spell_level` | integer | Level of the spell: the level at which a player can learn it. The growth with level counts from here. |
| `base_level` | integer | Lowest caster level counted for the growth with level, and for the cost per level. |
| `max_level` | integer | Caster level beyond which the values stop growing. 0 = no limit. |

## Cost

| Column | Type | Meaning |
|---|---|---|
| `power_type` | integer | Power the spell uses: 0 mana, 1 rage, 2 focus, 3 energy, 4 happiness, 5 runes (WotLK), 6 runic power (WotLK), 4294967294 health (the game's −2). |
| `mana_cost` | integer | Cost, in points of that power. |
| `mana_cost_per_level` | integer | Cost added for each level of the caster above `base_level`. |
| `mana_cost_percentage` | integer | Cost in percent: of the caster's base mana for mana, of its base health for health, of its largest power for the others. |
| `mana_per_second` | integer | Power paid every second while its aura lasts. |
| `mana_per_second_per_level` | integer | Added to `mana_per_second` for each level of the unit that has the aura. |
| `rune_cost_id` | integer | Runes a death knight pays: a row of [SpellRuneCost](../client/SpellRuneCost.md). 0 = none. *WotLK* |

Reagents are in [`spell_reagent`](#spell_reagent); the tools the caster must carry are in [Requirements](#requirements).

## Casting time and cooldowns

| Column | Type | Meaning |
|---|---|---|
| `casting_time_index` | integer | Casting time: a row of [SpellCastTimes](../client/SpellCastTimes.md). |
| `duration_index` | integer | Duration of its auras: a row of [SpellDuration](../client/SpellDuration.md). 0 = none. |
| `recovery_time` | integer | Cooldown of the spell, in milliseconds. |
| `category` | integer | Group of spells and items that share a cooldown: a row of [SpellCategory](../client/SpellCategory.md). 0 = none. |
| `category_recovery_time` | integer | Cooldown shared by its group, in milliseconds. |
| `start_recovery_category` | integer | Group of the global cooldown it starts: a row of [SpellCategory](../client/SpellCategory.md). 133 = the usual global cooldown. 0 = none. |
| `start_recovery_time` | integer | Global cooldown it starts, in milliseconds. |

## Range and targets

| Column | Type | Meaning |
|---|---|---|
| `range_index` | integer | Range: a row of [SpellRange](../client/SpellRange.md). |
| `speed` | real | Speed of its missile, in yards per second. 0 = it hits at once. |
| `targets` | flags | What a player can aim it at: a unit, an item, a place on the ground, a game object, a corpse… |
| `target_creature_type` | flags | Kinds of creature it can target: beast, dragonkin, demon, undead… 0 = any. |
| `max_target_level` | integer | Highest level of a target. 0 = no limit. |
| `max_affected_targets` | integer | Most targets it can hit. 0 = no limit. |
| `cone_degrees` | real, optional | Angle of a cone-shaped spell, in degrees. The servers use the value of the first rank of the spell (see [`spell_chain`](spell_chain.md)). Empty = 60 degrees. |
| `facing_caster_flags` | flags | Whether the caster must face its target. |

## Requirements

| Column | Type | Meaning |
|---|---|---|
| `stances` | flags | Shapeshift forms or stances the caster must be in (cat, bear, battle stance, stealth…). 0 = any. |
| `stances_not` | flags | Shapeshift forms or stances in which it cannot be cast. |
| `requires_spell_focus` | integer | Object that must be near the caster (forge, anvil, cooking fire…): a row of [SpellFocusObject](../client/SpellFocusObject.md). 0 = none. |
| `equipped_item_class` | integer | Class of item the caster must have equipped, as in [`item_template.item_class`](../tables/item_template.md). −1 = none. |
| `equipped_item_subclass_mask` | integer | Subclasses of that class that are accepted: bit *n* = subclass *n*. Read only when `equipped_item_class` is not −1. |
| `equipped_item_inventory_type_mask` | integer | Equipment slots that are accepted: bit *n* = `inventory_type` *n* of `item_template`. 0 = any. |
| `totem_1` | integer | Item the caster must carry (a mining pick, a blacksmith hammer…): a row of [`item_template`](item_template.md). 0 = none. |
| `totem_2` | integer | A second item the caster must carry. 0 = none. |
| `totem_category_1` | integer | Kind of tool the caster must carry, any item of that kind: a row of [TotemCategory](../client/TotemCategory.md). 0 = none. *TBC, WotLK* |
| `totem_category_2` | integer | A second kind of tool: a row of [TotemCategory](../client/TotemCategory.md). 0 = none. *TBC, WotLK* |
| `caster_aura_state` | integer | State the caster must be in (after a dodge, below 20% health…), in the game's numbers of the expansion. 0 = none. |
| `target_aura_state` | integer | State the target must be in, the same way. 0 = none. |
| `caster_aura_state_not` | integer | State the caster must not be in. 0 = none. *TBC, WotLK* |
| `target_aura_state_not` | integer | State the target must not be in. 0 = none. *TBC, WotLK* |
| `caster_aura_spell` | integer | Aura the caster must have: a row of [`spell`](#spell). 0 = none. *WotLK* |
| `target_aura_spell` | integer | Aura the target must have. 0 = none. *WotLK* |
| `exclude_caster_aura_spell` | integer | Aura the caster must not have. 0 = none. *WotLK* |
| `exclude_target_aura_spell` | integer | Aura the target must not have. 0 = none. *WotLK* |
| `area_id` | integer | Where it can be cast. TBC: a zone or area, a row of [AreaTable](../client/AreaTable.md). WotLK: a group of zones, a row of [`area_group`](spell_area.md#area_group). 0 = anywhere. *TBC, WotLK* |

[`spell_area`](spell_area.md) can also limit where a spell is cast.

## Interruption

| Column | Type | Meaning |
|---|---|---|
| `interrupt_flags` | flags | What interrupts the cast: moving, taking damage, being stunned… |
| `aura_interrupt_flags` | flags | What removes its aura: taking damage, moving, mounting, entering combat… |
| `channel_interrupt_flags` | flags | What stops its channeling, the same way. |

## Auras and procs

| Column | Type | Meaning |
|---|---|---|
| `stack_amount` | integer | How many times its aura can stack on a target. 0 = it does not stack. |
| `proc_flags` | flags | Events that make its aura trigger (a *proc*): dealing a melee hit, being hit by a spell, killing… |
| `proc_chance` | integer | Chance that such an event makes it trigger, in percent. |
| `proc_charges` | integer | Number of triggers before the aura goes away. 0 = unlimited. |
| `spell_priority` | integer | When several auras modify the same spell, the one with the higher value is applied first. |
| `elixir_mask` | flags, optional | Kind of elixir (battle, guardian; both = a flask): a player keeps one elixir of each kind. Empty = not an elixir. |

[`spell_proc`](spell_proc.md) gives more conditions to a proc.

## Threat

Threat is what makes creatures choose whom to attack. These columns change the threat the spell causes. Empty = the default threat. A higher rank with no value takes the one of the first rank of its chain (see [`spell_chain`](spell_chain.md)).

| Column | Type | Meaning |
|---|---|---|
| `threat_value` | integer, optional | Threat added to each target hit. |
| `threat_multiplier` | real, optional | Multiplies the threat of the damage or healing of the spell. |
| `threat_ap_bonus` | real, optional | Threat added to each target hit, as a share of the caster's attack power (0.5 = half). |
| `threat_inverse_effect_mask` | integer, optional | Effects that cause no added threat: bit *n* = effect *n*. A target hit only by these effects gets none. |

## Attributes

Each column holds properties of the spell, one bit each.

| Column | Meaning |
|---|---|
| `attributes` | Passive, hidden, ability or trade skill, only indoors or outdoors, can be cast while dead, mounted or sitting… |
| `attributes_ex_1` | Channeled, uses all power, cannot be reflected, causes no threat… |
| `attributes_ex_2` | Ignores line of sight, repeats automatically, cannot be a critical hit… |
| `attributes_ex_3` | More properties. |
| `attributes_ex_4` | More properties. |
| `attributes_ex_5` | More properties. *TBC, WotLK* |
| `attributes_ex_6` | More properties. *TBC, WotLK* |
| `attributes_ex_7` | More properties. *WotLK* |
| `attributes_server` | Properties the servers add, unknown to the game client: hit at most a set number of targets, ignore evading creatures… |

## spell_override

The values of the older expansions, when they differ from the base row: see [Tables with an override table](../concepts.md#tables-with-an-override-table). `spell` has more columns than one mask can hold, so a second mask holds the rest.

| Column | Type | Meaning |
|---|---|---|
| `id` | integer | The spell (`spell.id`). |
| `expansion_mask` | integer | Expansions this row counts for. |
| `override_mask` | integer | Which columns of this row replace the base values (first part): one bit per column, given by `meta_override_column` (word 1). |
| `override_mask_2` | integer | The same for the columns of word 2 of `meta_override_column`. |
| every other column | | Same name and meaning as in `spell`. Read only when its bit is set. |

## spell_effect

The effects of a spell: damage, healing, an aura, a teleport, a summon… A spell has up to three effects, numbered 0 to 2. An effect number without a row is empty.

- **Key:** `spell_id`, `effect_index`, `expansion_mask`.
- **Expansions:** a row counts for the expansions of its mask: see [Tables with versions](../concepts.md#tables-with-versions). An effect that changes between expansions has one row per version.

### Kind and targets

| Column | Type | Meaning |
|---|---|---|
| `spell_id` | integer | The spell (`spell.id`). |
| `effect_index` | integer | Number of the effect: 0, 1 or 2. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `effect` | integer | Kind of effect (damage, heal, apply an aura, teleport, summon, create an item…), in the game's numbers of the expansion. |
| `apply_aura_name` | integer | For an effect that applies an aura: kind of aura (damage over time, stun, modify a statistic…), in the game's numbers of the expansion. 0 = not an aura. |
| `implicit_target_a` | integer | Who or what the effect hits (the caster, the target, the enemies around…), in the game's numbers of the expansion. |
| `implicit_target_b` | integer | Second part of the targeting, the same way (for example the area around the place chosen by `implicit_target_a`). |
| `radius_index` | integer | Radius of an area effect: a row of [SpellRadius](../client/SpellRadius.md). 0 = none. |
| `chain_target` | integer | Number of targets of a chain effect (a lightning that jumps from target to target). |
| `mechanic` | integer | Mechanic of this effect alone, like `spell.mechanic`: a row of [SpellMechanic](../client/SpellMechanic.md). 0 = none. |

### Value

The value of the effect (the damage, the healing, the amount of the aura…) is computed this way:

- Vanilla, TBC: `base_points` + a random number from `base_dice` to `die_sides`. When `die_sides` is 0 or 1, `base_dice` is added.
- WotLK: `base_points` + a random number from 1 to `die_sides`. When `die_sides` is 0 or 1, 1 is added.
- Then `real_points_per_level` is added for each level of the caster above `spell_level` (WotLK: above `spell_level` or `base_level`, the higher). The caster's level counts at least `base_level` and at most `max_level`. In Vanilla and TBC, `dice_per_level` also widens the random part.
- A finishing move adds `points_per_combo_point` for each combo point.

| Column | Type | Meaning |
|---|---|---|
| `base_points` | integer | Base value of the effect (see above). |
| `die_sides` | integer | Largest random number added (see above). |
| `base_dice` | integer | Smallest random number added (see above). *Vanilla, TBC* |
| `dice_per_level` | real | Added to the largest random number for each level of the caster. *Vanilla, TBC* |
| `real_points_per_level` | real | Added to the value for each level of the caster. |
| `points_per_combo_point` | real | Added to the value for each combo point. |
| `multiple_value` | real | A multiplier whose use depends on the effect: for example, health gained for each point of mana drained. |
| `dmg_multiplier` | real | For a chain effect: the value is multiplied by this for each next target. |
| `bonus_coefficient` | real | Share of the caster's spell power added to the value (0.5 = half). 0 = none, except for a creature that is not a pet, which then adds all of its spell power. |
| `bonus_coefficient_from_ap` | real | Share of the caster's attack power added to the value. 0 = none. |
| `misc_serverside` | integer | For a summon effect, what `base_points` stands for: 0 guessed by the server, 1 health of the summoned creature, 2 number of creatures (at least 1), 3 seat of a vehicle, 4 spell to ride the vehicle, 5 level of the creature (3 to 5: WotLK). *TBC, WotLK* |

### Other values

| Column | Type | Meaning |
|---|---|---|
| `amplitude` | integer | For an aura that acts again and again (damage over time…): time between two ticks, in milliseconds. |
| `misc_value` | integer | A value whose meaning depends on the kind of effect or aura: a school, a statistic, a creature to summon, a faction… |
| `misc_value_b` | integer | A second value of the same kind. *TBC, WotLK* |
| `trigger_spell` | integer | Spell this effect casts or triggers: a row of [`spell`](#spell). 0 = none. |
| `item_type` | integer | For an effect that creates an item: the item, a row of [`item_template`](item_template.md). Vanilla, TBC: for an aura that modifies other spells, the family mask (`spell_family_flags`) of the spells it modifies. |
| `spell_class_mask_0` | integer | For an aura that modifies other spells: bits 0 to 31 of the family mask (`spell_family_flags_0`) of the spells it modifies. *WotLK* |
| `spell_class_mask_1` | integer | Bits 32 to 63 of the same mask. *WotLK* |
| `spell_class_mask_2` | integer | Bits 64 to 95 of the same mask. *WotLK* |

## spell_reagent

Items the caster uses up when casting the spell.

- **Key:** `spell_id`, `slot`, `expansion_mask`.
- **Expansions:** a row counts for the expansions of its mask: see [Tables with versions](../concepts.md#tables-with-versions).

| Column | Type | Meaning |
|---|---|---|
| `spell_id` | integer | The spell (`spell.id`). |
| `slot` | integer | Position of the reagent, 1 to 8. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `item_id` | integer | The item used up: a row of [`item_template`](item_template.md). 0 = none. |
| `item_count` | integer | How many are used up. |

## spell_affect

For an aura that modifies other spells: the family mask of the spells it modifies, when `item_type` of its effect does not give it. A row given for the first rank of a spell also counts for its higher ranks. *Vanilla, TBC*

- **Key:** `spell_id`, `effect_index`, `expansion_mask`.

| Column | Type | Meaning |
|---|---|---|
| `spell_id` | integer | The spell (`spell.id`), its first rank. |
| `effect_index` | integer | The effect, 0 to 2. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `spell_family_mask` | integer | The 64 bits of the family mask (`spell_family_flags_0` and `_1`) of the spells modified. |

## Related tables

| Table | What it holds |
|---|---|
| `spell_locale` | Name and rank text in other languages. |
| [`spell_chain`, `spell_learn_spell`](spell_chain.md) | Ranks of the spells, and spells learned together. |
| [`spell_proc`, `spell_proc_item_enchant`](spell_proc.md) | When auras and weapon enchantments trigger. |
| [`spell_group`](spell_group.md) | Spells that do not stack together. |
| [`spell_area`, `area_group`](spell_area.md) | Spells given or allowed in a zone. |
| [`spell_implicit_target`, [`spell_target_position`](../tables/spell_implicit_target.md#spell_target_position), `spell_pet_aura`](spell_implicit_target.md) | Targets and destinations of the effects, auras given to pets. |
| [`trainer_list_spell`](trainer_list.md#trainer_list_spell) | Trainers that teach it. |
| [`item_spell`](item_template.md#item_spell) | Items that cast it. |
| [`creature_template_aura`](../tables/creature_template_aura.md), [`creature_spawn_aura`](../tables/creature.md#creature_spawn_aura) | Creatures that always have its aura. |
