from dsl import *
from model_a import I, B, R, X, V, LOC_CHECK

# ================================================================= 10. players
domain('10. Players, pets, reputations, vehicles, achievements, LFG')
T('player_level_xp', 'version', [
    C('level', I, check='level BETWEEN -128 AND 255', src=['player_xp_for_level.lvl', 'exploration_basexp.level'],
      note='exploration_basexp.level is signed 8-bit in the source (D34)'),
    C('xp_for_next_level', I, null=True, src='player_xp_for_level.xp_for_next_level'),
    C('exploration_base_xp', I, null=True, src='exploration_basexp.basexp'),
], pk=['level'], checks=['xp_for_next_level IS NOT NULL OR exploration_base_xp IS NOT NULL'],
  src='player_xp_for_level + exploration_basexp (D9 ; level 0 exists in exploration_basexp, B2.6)')
T('player_classlevelstats', 'version', [
    C('unit_class', I, src='player_classlevelstats.class'), C('level', I, src='player_classlevelstats.level'),
    C('base_health', I, src='player_classlevelstats.basehp'), C('base_mana', I, src='player_classlevelstats.basemana'),
], pk=['unit_class', 'level'], src='player_classlevelstats')
T('player_levelstats', 'version', [
    C('race', I, src='player_levelstats.race'), C('unit_class', I, src='player_levelstats.class'),
    C('level', I, src='player_levelstats.level'),
    C('strength', I, src='player_levelstats.str'), C('agility', I, src='player_levelstats.agi'),
    C('stamina', I, src='player_levelstats.sta'), C('intellect', I, src='player_levelstats.inte'),
    C('spirit', I, src='player_levelstats.spi'),
], pk=['race', 'unit_class', 'level'], src='player_levelstats')
T('player_create_info', 'version', [
    C('race', I, src='playercreateinfo.race'), C('unit_class', I, src='playercreateinfo.class'),
    C('map_id', I, src='playercreateinfo.map'), C('zone_id', I, src='playercreateinfo.zone'),
    C('pos_x', R, src='playercreateinfo.position_x'), C('pos_y', R, src='playercreateinfo.position_y'),
    C('pos_z', R, src='playercreateinfo.position_z'), C('orientation', R, src='playercreateinfo.orientation'),
], pk=['race', 'unit_class'], src='playercreateinfo')
T('player_create_action', 'version', [
    C('race', I, src='playercreateinfo_action.race'), C('unit_class', I, src='playercreateinfo_action.class'),
    C('button', I, src='playercreateinfo_action.button'),
    C('action', I, src='playercreateinfo_action.action'), C('action_type', I, src='playercreateinfo_action.type'),
], pk=['race', 'unit_class', 'button'], src='playercreateinfo_action')
T('player_create_skill', 'version', [
    C('race_mask', B, src='playercreateinfo_skills.raceMask', note='semantic flags: bit = race id - 1, absent races dropped (D31 Q8); key column'),
    C('class_mask', B, src='playercreateinfo_skills.classMask', note='semantic flags: bit = class id - 1, absent classes dropped (D31 Q8); key column'),
    C('skill_id', I, src='playercreateinfo_skills.skill'),
    C('step', I, src='playercreateinfo_skills.step'), C('note', X, null=True, src='playercreateinfo_skills.note'),
], pk=['race_mask', 'class_mask', 'skill_id'], src='playercreateinfo_skills')
T('player_create_spell', 'version', [
    C('race', I, src='playercreateinfo_spell.race'), C('unit_class', I, src='playercreateinfo_spell.class'),
    C('spell_id', I, fk='spell(id)', src='playercreateinfo_spell.Spell'),
    C('note', X, null=True, src='playercreateinfo_spell.Note'),
], pk=['race', 'unit_class', 'spell_id'], src='playercreateinfo_spell')
T('pet_levelstats', 'version', [
    C('creature_id', I, fk='creature_template(entry)', src='pet_levelstats.creature_entry'),
    C('level', I, src='pet_levelstats.level'),
    C('health', I, src='pet_levelstats.hp'), C('mana', I, src='pet_levelstats.mana'), C('armor', I, src='pet_levelstats.armor'),
    C('strength', I, src='pet_levelstats.str'), C('agility', I, src='pet_levelstats.agi'), C('stamina', I, src='pet_levelstats.sta'),
    C('intellect', I, src='pet_levelstats.inte'), C('spirit', I, src='pet_levelstats.spi'),
], pk=['creature_id', 'level'], src='pet_levelstats', doc='creature_id 1 = generic hunter pet row (no creature_template 1 FK issue: auditor).')
T('pet_name_generation', 'version', [
    C('id', I, src='pet_name_generation.id'), C('word', V(255), src='pet_name_generation.word'),
    C('creature_id', I, src='pet_name_generation.entry'), C('half', I, check='half IN (0, 1)', src='pet_name_generation.half'),
], pk=['id'], src='pet_name_generation')
T('pet_create_spell', 'set', [
    C('creature_id', I, fk='creature_template(entry)', src='petcreateinfo_spell.entry'),
    C('slot', I, check='slot BETWEEN 1 AND 4'),
    C('spell_id', I, fk='spell(id)', src=r('petcreateinfo_spell.Spell{}', 1, 4)),
], pk=['creature_id', 'slot', 'expansion_mask'], mask_after='slot', src='petcreateinfo_spell (v/t)')
T('reputation_reward_rate', 'version', [
    C('faction_id', I, src='reputation_reward_rate.faction'),
    C('quest_rate', R, src='reputation_reward_rate.quest_rate'), C('creature_rate', R, src='reputation_reward_rate.creature_rate'),
    C('spell_rate', R, src='reputation_reward_rate.spell_rate'),
], pk=['faction_id'], src='reputation_reward_rate')
T('reputation_spillover', 'set', [
    C('faction_id', I, src='reputation_spillover_template.faction'),
    C('slot', I, check='slot BETWEEN 1 AND 4'),
    C('target_faction_id', I, src=r('reputation_spillover_template.faction{}', 1, 4)),
    C('rate', R, src=r('reputation_spillover_template.rate_{}', 1, 4)),
    C('max_rank', I, src=r('reputation_spillover_template.rank_{}', 1, 4)),
], pk=['faction_id', 'slot', 'expansion_mask'], mask_after='slot', src='reputation_spillover_template (D9)')
T('mail_level_reward', 'version', [
    C('level', I, src='mail_level_reward.level'),
    C('race_mask', B, src='mail_level_reward.raceMask', note='semantic flags: bit = race id - 1, absent races dropped (D31 Q8); key column'),
    C('mail_template_id', I, src='mail_level_reward.mailTemplateId'),
    C('sender_creature_id', I, fk='creature_template(entry)', src='mail_level_reward.senderEntry'),
], pk=['level', 'race_mask'], src='mail_level_reward')
T('npc_spellclick_spell', 'meta', [
    C('id', I, note='technical key (generator, sorted by natural tuple); natural uniqueness: auditor'),
    C('expansion_mask', I, check=MASK_CHECK),
    C('creature_id', I, fk='creature_template(entry)', src='npc_spellclick_spells.npc_entry'),
    C('spell_id', I, null=True, fk='spell(id)', src='npc_spellclick_spells.spell_id',
      note='NULL = legacy 0: no spell, the click only runs the creature script (spell can be 0 for special or custom cases)'),
    C('quest_start_id', I, null=True, fk='quest_template(entry)', src='npc_spellclick_spells.quest_start'),
    C('quest_start_active', I, check='quest_start_active IN (0, 1)', src='npc_spellclick_spells.quest_start_active'),
    C('quest_end_id', I, null=True, fk='quest_template(entry)', src='npc_spellclick_spells.quest_end'),
    C('cast_flags', B, src='npc_spellclick_spells.cast_flags', note='semantic flags'),
    C('condition_id', I, null=True, fk='conditions(id)', src='npc_spellclick_spells.condition_id'),
], pk=['id'], indexes=[['creature_id', 'spell_id']], src='npc_spellclick_spells (w; v rows not read: R-UNREAD)',
  doc='Same (creature, spell, cast_flags) twice for Alliance/Horde quests (B2.3): technical key, natural tuple unique (auditor).')
T('vehicle_accessory', 'version', [
    C('vehicle_creature_id', I, fk='creature_template(entry)', src='vehicle_accessory.vehicle_entry'),
    C('seat_id', I, src='vehicle_accessory.seat'),
    C('accessory_creature_id', I, fk='creature_template(entry)', src='vehicle_accessory.accessory_entry'),
    C('ride_spell_id', I, null=True, fk='spell(id)', src='vehicle_accessory.RideSpellId'),
    C('comment', X, null=True, src='vehicle_accessory.comment'),
], pk=['vehicle_creature_id', 'seat_id'], src='vehicle_accessory (w; v rows not read: R-UNREAD)')
T('vehicle_seat_addon', 'version', [
    C('seat_id', I, src='vehicle_seat_addon.SeatEntry', note='VehicleSeat.dbc'),
    C('seat_orientation', R, src='vehicle_seat_addon.SeatOrientation'),
    C('exit_x', R, src='vehicle_seat_addon.ExitParamX'), C('exit_y', R, src='vehicle_seat_addon.ExitParamY'),
    C('exit_z', R, src='vehicle_seat_addon.ExitParamZ'), C('exit_orientation', R, src='vehicle_seat_addon.ExitParamO'),
    C('exit_param_value', I, src='vehicle_seat_addon.ExitParamValue'),
], pk=['seat_id'], src='vehicle_seat_addon (w)')
T('achievement_criteria_requirement', 'version', [
    C('criteria_id', I, src='achievement_criteria_requirement.criteria_id'),
    C('requirement_type', I, src='achievement_criteria_requirement.type'),
    C('value_1', I, src='achievement_criteria_requirement.value1'), C('value_2', I, src='achievement_criteria_requirement.value2'),
], pk=['criteria_id', 'requirement_type'], src='achievement_criteria_requirement (w)',
  drops=[('achievement_criteria_requirement.ScriptName', 'D4 : script legacy')])
T('achievement_reward', 'version', [
    C('achievement_id', I, src='achievement_reward.entry'), C('gender', I, src='achievement_reward.gender'),
    C('title_alliance_id', I, src='achievement_reward.title_A'), C('title_horde_id', I, src='achievement_reward.title_H'),
    C('item_id', I, null=True, fk='item_template(entry)', src='achievement_reward.item'),
    C('sender_creature_id', I, null=True, fk='creature_template(entry)', src='achievement_reward.sender'),
    C('subject', X, null=True, src='achievement_reward.subject'), C('text', X, null=True, src='achievement_reward.text'),
], pk=['achievement_id', 'gender'], src='achievement_reward (w)')
T('lfg_dungeon_template', 'version', [
    C('dungeon_id', I, src='lfg_dungeon_template.dungeonId', note='LFGDungeons.dbc'),
    C('name', X, null=True, src='lfg_dungeon_template.name'),
    C('pos_x', R, src='lfg_dungeon_template.position_x'), C('pos_y', R, src='lfg_dungeon_template.position_y'),
    C('pos_z', R, src='lfg_dungeon_template.position_z'), C('orientation', R, src='lfg_dungeon_template.orientation'),
], pk=['dungeon_id'], src='lfg_dungeon_template (w)')
T('lfg_dungeon_reward', 'version', [
    C('dungeon_id', I, src='lfg_dungeon_rewards.dungeonId', note='LFGDungeons.dbc, no FK to lfg_dungeon_template (B2.1)'),
    C('max_level', I, src='lfg_dungeon_rewards.maxLevel'),
    C('first_quest_id', I, fk='quest_template(entry)', src='lfg_dungeon_rewards.firstQuestId'),
    C('other_quest_id', I, null=True, fk='quest_template(entry)', src='lfg_dungeon_rewards.otherQuestId'),
], pk=['dungeon_id', 'max_level'], src='lfg_dungeon_rewards (w)')

# ================================================================= 11. spells
# ---- tables the cores read from the world DB, restored by the capability check (D34)
T('faction', 'version', [
    C('id', I, src='faction_store.Entry'),
    C('reputation_list_id', I, src='faction_store.ReputationListID', note='-1 = no reputation'),
    *[C(f'base_rep_race_mask_{i}', I, src=f'faction_store.BaseRepRaceMask{i}', note='raw Faction.dbc mask, bit = race id - 1') for i in range(1, 5)],
    *[C(f'base_rep_class_mask_{i}', I, src=f'faction_store.BaseRepClassMask{i}', note='raw Faction.dbc mask, bit = class id - 1') for i in range(1, 5)],
    *[C(f'base_rep_value_{i}', I, src=f'faction_store.BaseRepValue{i}') for i in range(1, 5)],
    *[C(f'reputation_flags_{i}', I, src=f'faction_store.ReputationFlags{i}', note='raw FactionFlags') for i in range(1, 5)],
    C('team_id', I, src='faction_store.Team', note='parent faction (Faction.dbc)'),
    C('spillover_rate_in', R, src='faction_store.SpilloverRateIn'), C('spillover_rate_out', R, src='faction_store.SpilloverRateOut'),
    C('spillover_max_rank_in', I, src='faction_store.SpilloverMaxRankIn'), C('spillover_rank_unk', I, src='faction_store.SpilloverRank_unk'),
    C('name', X, src='faction_store.FactionName1'),
], pk=['id'], src='faction_store (t: the 2.4.3 core loads Faction.dbc from this table, SQLStorage sFactionStore)',
  doc='Faction.dbc of 2.4.3 as the tbc core reads it from the world DB (its DBC load is commented out); v / w read the DBC file.',
  drops=[*[(f'faction_store.FactionName{i}', 'locale index >= MAX_LOCALE (9): never read (ChatHandler, name[loc])') for i in range(10, 17)]])
T('player_create_item', 'set', [
    C('race', I, src='playercreateinfo_item.race'), C('class', I, src='playercreateinfo_item.class'),
    C('item_id', I, fk='item_template(entry)', src='playercreateinfo_item.itemid'),
    C('amount', I, src='playercreateinfo_item.amount'),
], pk=['race', 'class', 'item_id', 'expansion_mask'], src='playercreateinfo_item (0 row in the 3 bases; read by the 3 cores)')
T('spam_record', 'version', [
    C('id', I, src='spam_records.id'), C('record', X, src='spam_records.record', note='regular expression of the chat spam filter'),
], pk=['id'], src='spam_records (0 row; read from the world DB by the 3 cores, World::LoadSpamRecords)')

domain('11. spells/ module (same database, spell_* prefix, D18)')
sp = 'spell_template'
T('spell', 'A', [
    C('id', I, src=f'{sp}.Id'),
    C('school_mask', B, src=[f'{sp}.SchoolMask', f'{sp}.School'], note='semantic flags (v: 1 << School, R-SCHOOL)'),
    C('category', I, src=f'{sp}.Category'), C('dispel', I, src=f'{sp}.Dispel'), C('mechanic', I, src=f'{sp}.Mechanic'),
    C('attributes', B, src=f'{sp}.Attributes', note='semantic flags'),
    *[C(f'attributes_ex_{i}', B, src=f'{sp}.AttributesEx' + ('' if i == 1 else str(i)),
        note='semantic flags' + {5: ' (t/w; inert in v, D31 Q1)', 6: ' (t/w; inert in v, D31 Q1)', 7: ' (w; inert in v/t, D31 Q1)'}.get(i, ''))
      for i in range(1, 8)],
    C('attributes_server', B, src=f'{sp}.AttributesServerside', note='semantic flags (cmangos)'),
    C('stances', B, src=f'{sp}.Stances', note='semantic flags: bit = form id - 1'), C('stances_not', B, src=f'{sp}.StancesNot', note='semantic flags: bit = form id - 1'),
    C('targets', B, src=f'{sp}.Targets', note='semantic flags'), C('target_creature_type', B, src=f'{sp}.TargetCreatureType', note='semantic flags: bit = creature type id - 1'),
    C('requires_spell_focus', I, src=f'{sp}.RequiresSpellFocus'),
    C('facing_caster_flags', B, src=[f'{sp}.FacingCasterFlags', 'spell_facing.facingcasterflag'], note='semantic flags (v: spell_facing)'),
    C('caster_aura_state', I, src=f'{sp}.CasterAuraState'), C('target_aura_state', I, src=f'{sp}.TargetAuraState'),
    C('caster_aura_state_not', I, src=f'{sp}.CasterAuraStateNot'), C('target_aura_state_not', I, src=f'{sp}.TargetAuraStateNot'),
    C('caster_aura_spell', I, src=f'{sp}.CasterAuraSpell'), C('target_aura_spell', I, src=f'{sp}.TargetAuraSpell'),
    C('exclude_caster_aura_spell', I, src=f'{sp}.ExcludeCasterAuraSpell'), C('exclude_target_aura_spell', I, src=f'{sp}.ExcludeTargetAuraSpell'),
    C('casting_time_index', I, src=f'{sp}.CastingTimeIndex'),
    C('recovery_time', I, src=f'{sp}.RecoveryTime'), C('category_recovery_time', I, src=f'{sp}.CategoryRecoveryTime'),
    C('interrupt_flags', B, src=f'{sp}.InterruptFlags', note='semantic flags'), C('aura_interrupt_flags', B, src=f'{sp}.AuraInterruptFlags', note='semantic flags'),
    C('channel_interrupt_flags', B, src=f'{sp}.ChannelInterruptFlags', note='semantic flags'),
    C('proc_flags', B, src=f'{sp}.ProcFlags', note='semantic flags'), C('proc_chance', I, src=f'{sp}.ProcChance'), C('proc_charges', I, src=f'{sp}.ProcCharges'),
    C('max_level', I, src=f'{sp}.MaxLevel'), C('base_level', I, src=f'{sp}.BaseLevel'), C('spell_level', I, src=f'{sp}.SpellLevel'),
    C('duration_index', I, src=f'{sp}.DurationIndex'),
    C('power_type', B, src=f'{sp}.PowerType'), C('mana_cost', I, src=f'{sp}.ManaCost'),
    C('mana_cost_per_level', I, src=f'{sp}.ManaCostPerlevel'), C('mana_per_second', I, src=f'{sp}.ManaPerSecond'),
    C('mana_cost_percentage', I, src=f'{sp}.ManaCostPercentage'), C('rune_cost_id', I, src=f'{sp}.RuneCostID'),
    C('range_index', I, src=f'{sp}.RangeIndex'), C('speed', R, src=f'{sp}.Speed'), C('stack_amount', I, src=f'{sp}.StackAmount'),
    C('totem_1', I, src=f'{sp}.Totem1'), C('totem_2', I, src=f'{sp}.Totem2'),
    C('totem_category_1', I, src=f'{sp}.TotemCategory1'), C('totem_category_2', I, src=f'{sp}.TotemCategory2'),
    C('equipped_item_class', I, src=f'{sp}.EquippedItemClass'),
    C('equipped_item_subclass_mask', B, src=f'{sp}.EquippedItemSubClassMask'),
    C('equipped_item_inventory_type_mask', B, src=f'{sp}.EquippedItemInventoryTypeMask'),
    C('spell_visual_1', I, src=f'{sp}.SpellVisual'), C('spell_visual_2', I, src=f'{sp}.SpellVisual2'),
    C('spell_icon_id', I, src=f'{sp}.SpellIconID'), C('spell_priority', I, src=f'{sp}.SpellPriority'),
    C('name', X, src=f'{sp}.SpellName'), C('rank_text', X, null=True, src=f'{sp}.Rank1'),
    C('start_recovery_category', I, src=f'{sp}.StartRecoveryCategory'), C('start_recovery_time', I, src=f'{sp}.StartRecoveryTime'),
    C('max_target_level', I, src=f'{sp}.MaxTargetLevel'),
    C('spell_family_name', I, src=f'{sp}.SpellFamilyName'),
    C('spell_family_flags_0', B, src=f'{sp}.SpellFamilyFlags', note='bits 0..31 of the 64-bit legacy mask'),
    C('spell_family_flags_1', B, src=f'{sp}.SpellFamilyFlags', note='bits 32..63'),
    C('spell_family_flags_2', B, src=f'{sp}.SpellFamilyFlags2', note='w'),
    C('max_affected_targets', I, src=f'{sp}.MaxAffectedTargets'),
    C('dmg_class', I, src=f'{sp}.DmgClass'), C('prevention_type', I, src=f'{sp}.PreventionType'),
    C('area_id', B, src=f'{sp}.AreaId', note='AreaGroup id in w'),
    C('spell_difficulty_id', I, src=f'{sp}.SpellDifficultyId'),
    C('cone_degrees', R, null=True, src='spell_cone.ConeDegrees', note='NULL = no spell_cone row'),
    C('elixir_mask', B, null=True, src='spell_elixir.mask', note='semantic flags; NULL = no spell_elixir row'),
    C('threat_value', I, null=True, src='spell_threat.Threat', note='NULL = no spell_threat row'),
    C('threat_multiplier', R, null=True, src='spell_threat.multiplier'),
    C('threat_ap_bonus', R, null=True, src='spell_threat.ap_bonus'),
    C('threat_inverse_effect_mask', I, null=True, src='spell_threat.inverseEffectMask'),
    C('mana_per_second_per_level', I, src=f'{sp}.ManaPerSecondPerLevel',
      note='added per target level to mana_per_second (Aura::PeriodicTick / channel cost, the 3 cores, D34)'),
], pk=['id'], src='spell DB (Spell.dbc + cmangos_fixes) + spell_cone, spell_elixir, spell_threat, spell_facing (v)',
  checks=['(threat_value IS NULL) = (threat_multiplier IS NULL)'], drops=[
    *[(f'{sp}.{c}', '0 C++ read (DBC member never read)') for c in ['CastUI', 'IsServerSide', 'MinFactionId', 'MinReputation', 'RequiredAuraVision', 'StanceBarOrder', 'ActiveIconID', 'PowerDisplayId', 'SpellDescriptionVariableID', 'SpellMissileID']],
    *[(f'{sp}.{c}', 'constant 0, 0 C++ read') for c in ['ModalNextSpell']],
    *[(f'{sp}.{c}', 'high word of the 64-bit form mask: Stances[1] / StancesNot[1] never read (forms <= 32)') for c in ['Stances2', 'StancesNot2']],
    *[(f'{sp}.SpellName{i}', '-> spell_locale (0 non-empty values)') for i in range(2, 17)],
    *[(f'{sp}.Rank{i}', '-> spell_locale (0 non-empty values)') for i in range(2, 17)],
    *[(f'{sp}.{c}{i}', '-> spell_reagent') for c in ('Reagent', 'ReagentCount') for i in range(1, 9)],
    ('spell_cone.Id', '= spell.id'), ('spell_elixir.entry', '= spell.id'), ('spell_threat.entry', '= spell.id'),
    ('spell_facing.entry', '= spell.id'),
])
EFF = [('effect', 'Effect'), ('die_sides', 'EffectDieSides'), ('base_dice', 'EffectBaseDice'),
       ('real_points_per_level', 'EffectRealPointsPerLevel'), ('base_points', 'EffectBasePoints'),
       ('mechanic', 'EffectMechanic'), ('implicit_target_a', 'EffectImplicitTargetA'), ('implicit_target_b', 'EffectImplicitTargetB'),
       ('radius_index', 'EffectRadiusIndex'), ('apply_aura_name', 'EffectApplyAuraName'), ('amplitude', 'EffectAmplitude'),
       ('multiple_value', 'EffectMultipleValue'), ('chain_target', 'EffectChainTarget'), ('item_type', 'EffectItemType'),
       ('misc_value', 'EffectMiscValue'), ('misc_value_b', 'EffectMiscValueB'), ('trigger_spell', 'EffectTriggerSpell'),
       ('points_per_combo_point', 'EffectPointsPerComboPoint'), ('dmg_multiplier', 'DmgMultiplier'),
       ('bonus_coefficient', 'EffectBonusCoefficient'), ('bonus_coefficient_from_ap', 'EffectBonusCoefficientFromAP'),
       ('misc_serverside', 'EffectMiscServerside'), ('dice_per_level', 'EffectDicePerLevel')]
EFF_BIG = {'trigger_spell', 'item_type'}
EFF_REAL = {'dice_per_level', 'real_points_per_level', 'multiple_value', 'points_per_combo_point', 'dmg_multiplier', 'bonus_coefficient', 'bonus_coefficient_from_ap'}
T('spell_effect', 'set', [
    C('spell_id', I, fk='spell(id)', src=f'{sp}.Id'),
    C('effect_index', I, check='effect_index BETWEEN 0 AND 2', note='DBC index, never compacted (A3)'),
    *[C(n, R if n in EFF_REAL else B if n in EFF_BIG else I, src=r(f'{sp}.{s}' + '{}', 1, 3)) for n, s in EFF],
    *[C(f'spell_class_mask_{k}', B, src=[f'{sp}.EffectSpellClassMask{i}_{k + 1}' for i in range(1, 4)]) for k in range(3)],
], pk=['spell_id', 'effect_index', 'expansion_mask'], mask_after='effect_index', src='spell DB Effect*1..3',
  doc='One row per non-empty effect slot; a whole effect is versioned as one row (no Pattern A on children).')
T('spell_reagent', 'set', [
    C('spell_id', I, fk='spell(id)', src=f'{sp}.Id'),
    C('slot', I, check='slot BETWEEN 1 AND 8'),
    C('item_id', I, src=r(f'{sp}.Reagent' + '{}', 1, 8)),
    C('item_count', B, src=r(f'{sp}.ReagentCount' + '{}', 1, 8)),
], pk=['spell_id', 'slot', 'expansion_mask'], mask_after='slot', src='spell DB Reagent1..8')
T('spell_proc', 'version', [
    C('spell_id', I, fk='spell(id)', src='spell_proc_event.entry'),
    C('school_mask', B, src='spell_proc_event.SchoolMask', note='semantic flags'),
    C('spell_family_name', I, src='spell_proc_event.SpellFamilyName'),
    # effect e (a, b, c), 32-bit word k; v/t SpellFamilyMask<effect> is 64-bit, w SpellFamilyMask<word letter><effect>
    *[C(f'family_mask_{e}_{k}', B, src=([f'spell_proc_event.SpellFamilyMask{"abc".index(e)}'] if k < 2 else []) + [f'spell_proc_event.SpellFamilyMask{"ABC"[k]}{"abc".index(e)}'],
        note=('v/t 64-bit mask split in words 0/1' if k < 2 else None)) for e in 'abc' for k in range(3)],
    C('proc_flags', B, src='spell_proc_event.procFlags', note='semantic flags'), C('proc_ex', B, src='spell_proc_event.procEx', note='semantic flags'),
    C('ppm_rate', R, src='spell_proc_event.ppmRate'), C('custom_chance', R, src='spell_proc_event.CustomChance'),
    C('cooldown', I, src='spell_proc_event.Cooldown'),
], pk=['spell_id'], src='spell_proc_event (masks unified: effect a/b/c x 32-bit words 0..2)')
T('spell_proc_item_enchant', 'version', [
    C('spell_id', I, fk='spell(id)', src='spell_proc_item_enchant.entry', note='spell cast by the enchantment, first rank'),
    C('ppm_rate', R, src='spell_proc_item_enchant.ppmRate'),
], pk=['spell_id'], src='spell_proc_item_enchant')
T('spell_area', 'meta', [
    C('id', I, note='technical key (generator); natural uniqueness: auditor'),
    C('expansion_mask', I, check=MASK_CHECK),
    C('spell_id', I, fk='spell(id)', src='spell_area.spell'), C('area_id', I, src='spell_area.area'),
    C('quest_start_id', I, null=True, fk='quest_template(entry)', src='spell_area.quest_start'),
    C('quest_start_active', I, check='quest_start_active IN (0, 1)', src='spell_area.quest_start_active'),
    C('quest_end_id', I, null=True, fk='quest_template(entry)', src='spell_area.quest_end'),
    C('condition_id', I, null=True, fk='conditions(id)', src='spell_area.condition_id'),
    C('aura_spell_id', I, src='spell_area.aura_spell', note='signed: < 0 = aura must be absent'),
    C('race_mask', B, null=True, src='spell_area.racemask', note='semantic flags: bit = race id - 1; NULL = no restriction (legacy 0 or every playable race, R-MASK-ALL), D31 Q8'),
    C('gender', I, src='spell_area.gender'),
    C('autocast', I, check='autocast IN (0, 1)', src='spell_area.autocast'),
], pk=['id'], indexes=[['spell_id', 'area_id']], src='spell_area')
T('spell_chain', 'version', [
    C('spell_id', I, fk='spell(id)', src='spell_chain.spell_id'),
    C('prev_spell_id', I, null=True, fk='spell(id)', src='spell_chain.prev_spell'),
    C('first_spell_id', I, fk='spell(id)', src='spell_chain.first_spell'),
    C('chain_rank', I, src='spell_chain.rank'),
    C('required_spell_id', I, null=True, fk='spell(id)', src='spell_chain.req_spell'),
], pk=['spell_id'], src='spell_chain')
T('spell_group', 'identity', [C('id', I, src='spell_group.Id')], pk=['id'], src='spell_group')
T('spell_group_version', 'version', [
    C('spell_group_id', I, fk='spell_group(id)', src='spell_group.Id'),
    C('stack_rule', I, src='spell_group.Rule'), C('name', X, null=True, src='spell_group.Name'),
], pk=['spell_group_id'], src='spell_group')
T('spell_group_spell', 'set', [
    C('spell_group_id', I, fk='spell_group(id)', src='spell_group_spell.Id'),
    C('spell_id', I, fk='spell(id)', src='spell_group_spell.SpellId'),
], pk=['spell_group_id', 'spell_id'], src='spell_group_spell')
T('spell_learn_spell', 'version', [
    C('spell_id', I, fk='spell(id)', src='spell_learn_spell.entry'),
    C('learned_spell_id', I, fk='spell(id)', src='spell_learn_spell.SpellID'),
    C('active', I, check='active IN (0, 1)', src='spell_learn_spell.Active'),
], pk=['spell_id', 'learned_spell_id'], src='spell_learn_spell')
T('spell_pet_aura', 'version', [
    C('spell_id', I, fk='spell(id)', src='spell_pet_auras.spell'),
    C('effect_index', I, check='effect_index BETWEEN 0 AND 2', src='spell_pet_auras.effectId', note='v/t: index of the APPLY_PET_AURA effect (A6)'),
    C('pet_creature_id', I, src='spell_pet_auras.pet', note='0 = any pet'),
    C('aura_spell_id', I, fk='spell(id)', src='spell_pet_auras.aura'),
], pk=['spell_id', 'effect_index', 'pet_creature_id'], src='spell_pet_auras')
T('spell_target_position', 'version', [
    C('spell_id', I, fk='spell(id)', src='spell_target_position.id'),
    C('map_id', I, src='spell_target_position.target_map'),
    C('pos_x', R, src='spell_target_position.target_position_x'), C('pos_y', R, src='spell_target_position.target_position_y'),
    C('pos_z', R, src='spell_target_position.target_position_z'), C('orientation', R, src='spell_target_position.target_orientation'),
], pk=['spell_id'], src='spell_target_position')
T('spell_implicit_target', 'set', [
    C('spell_id', I, fk='spell(id)', src='spell_script_target.entry'),
    C('target_type', I, src='spell_script_target.type', note='3/4 = creature/gameobject guid (no remap: guids are kept)'),
    C('target_entry', I, src='spell_script_target.targetEntry'),
    C('inverse_effect_mask', I, src='spell_script_target.inverseEffectMask'),
], pk=['spell_id', 'target_type', 'target_entry', 'expansion_mask'], mask_after='target_entry',
  src='spell_script_target (renamed, D13)')

# ================================================================= 12. locales
T('area_group', 'version', [
    C('id', I, src='area_group_template.Id'),
    *[C(f'area_id_{i}', I, src=f'area_group_template.AreaId{i}', note='AreaTable.dbc') for i in range(1, 7)],
    C('next_group_id', I, src='area_group_template.NextGroup', note='0 = none; chained group'),
], pk=['id'], src='area_group_template (w: SQLStorage sAreaGroupStore, AreaGroup.dbc read from the world DB)')
T('spell_affect', 'set', [
    C('spell_id', I, fk='spell(id)', src='spell_affect.entry'), C('effect_index', I, src='spell_affect.effectId'),
    C('spell_family_mask', B, src='spell_affect.SpellFamilyMask', note='64-bit family mask (two\'s complement >= 2^63)'),
], pk=['spell_id', 'effect_index', 'expansion_mask'], src='spell_affect (v/t, 0 row; read by SpellMgr::LoadSpellAffects)')

domain('12. Translations (D12: English text in the main table, *_locale = other languages only)')
L = lambda s=None: C('locale', V(4), check=LOC_CHECK.replace('CHECK ', ''), src=s, note='koKR=1 frFR=2 deDE=3 zhCN=4 zhTW=5 esES=6 esMX=7 ruRU=8 (legacy _locN); ptBR: no legacy column, read by no core (D56)')


def loc(name, parent_cols, text_cols, src_, lsrc=None, drops=()):
    T(name, 'set', parent_cols + [L(lsrc)] + text_cols, pk=[c.name for c in parent_cols] + ['locale', 'expansion_mask'],
      mask_after='locale', src=src_, drops=drops)


loc('broadcast_text_locale', [C('broadcast_text_id', I, fk='broadcast_text(id)', src='broadcast_text_locale.Id')],
    [C('text_male', X, null=True, src='broadcast_text_locale.Text_lang'), C('text_female', X, null=True, src='broadcast_text_locale.Text1_lang')],
    'broadcast_text_locale (locales/BroadcastTextLocales.sql of the 3 repositories)', lsrc='broadcast_text_locale.Locale',
    drops=[('broadcast_text_locale.VerifiedBuild', 'sniff metadata, 0 C++ read')])
loc('creature_template_locale', [C('creature_id', I, fk='creature_template(entry)', src='locales_creature.entry')],
    [C('name', X, null=True, src='locales_creature.name_loc1..8'), C('subname', X, null=True, src='locales_creature.subname_loc1..8')],
    'locales_creature (tbc locales/OtherLocales.sql; locales/{German,Russian,Chinese}/ of the 3 repositories (generator/load_locales.py))')
loc('gameobject_template_locale', [C('gameobject_id', I, fk='gameobject_template(entry)', src='locales_gameobject.entry')],
    [C('name', X, null=True, src='locales_gameobject.name_loc1..8'), C('opening_text', X, null=True, src='locales_gameobject.opening_text_loc1..8'),
     C('closing_text', X, null=True, src='locales_gameobject.closing_text_loc1..8')], 'locales_gameobject (tbc locales/OtherLocales.sql; locales/{German,Russian,Chinese}/ of the 3 repositories (generator/load_locales.py))')
loc('item_template_locale', [C('item_id', I, fk='item_template(entry)', src='locales_item.entry')],
    [C('name', X, null=True, src='locales_item.name_loc1..8'), C('description', X, null=True, src='locales_item.description_loc1..8')],
    'locales_item (tbc locales/OtherLocales.sql; locales/{German,Russian,Chinese}/ of the 3 repositories (generator/load_locales.py))')
loc('quest_template_locale', [C('quest_id', I, fk='quest_template(entry)', src='locales_quest.entry')],
    [C(c, X, null=True, src=f'locales_quest.{s}_loc1..8') for c, s in [
        ('title', 'Title'), ('details', 'Details'), ('objectives', 'Objectives'), ('offer_reward_text', 'OfferRewardText'),
        ('request_items_text', 'RequestItemsText'), ('end_text', 'EndText'), ('completed_text', 'CompletedText')]],
    'locales_quest (tbc locales/OtherLocales.sql; locales/{German,Russian,Chinese}/ of the 3 repositories (generator/load_locales.py))')
loc('quest_req_goal_locale', [C('quest_id', I, fk='quest_template(entry)', src='locales_quest.entry'), C('slot', I, check='slot BETWEEN 1 AND 4')],
    [C('objective_text', X, src='locales_quest.ObjectiveText*_loc*')], 'locales_quest.ObjectiveText* (tbc locales/OtherLocales.sql; locales/{German,Russian,Chinese}/ of the 3 repositories (generator/load_locales.py))')
loc('gossip_menu_option_locale', [C('gossip_menu_id', I, fk='gossip_menu(id)', src='locales_gossip_menu_option.menu_id'),
                                  C('option_index', I, src='locales_gossip_menu_option.id')],
    [C('option_text', X, null=True, src='locales_gossip_menu_option.option_text_loc1..8'),
     C('box_text', X, null=True, src='locales_gossip_menu_option.box_text_loc1..8')], 'locales_gossip_menu_option (0 rows)')
loc('page_text_locale', [C('page_text_id', I, fk='page_text(id)', src='locales_page_text.entry')],
    [C('text', X, src='locales_page_text.Text_loc1..8')], 'locales_page_text (tbc locales/OtherLocales.sql; locales/{German,Russian,Chinese}/ of the 3 repositories (generator/load_locales.py))')
loc('point_of_interest_locale', [C('point_of_interest_id', I, fk='point_of_interest(id)', src='locales_points_of_interest.entry')],
    [C('icon_name', X, src='locales_points_of_interest.icon_name_loc1..8')], 'locales_points_of_interest (tbc locales/OtherLocales.sql)')
loc('creature_quest_greeting_locale', [C('creature_id', I, fk='creature_template(entry)', src='locales_questgiver_greeting.Entry')],
    [C('text', X, src='locales_questgiver_greeting.Text_loc1..8')], 'locales_questgiver_greeting Type 0 (tbc locales/OtherLocales.sql, 1 row in t and in w)')
loc('gameobject_quest_greeting_locale', [C('gameobject_id', I, fk='gameobject_template(entry)', src='locales_questgiver_greeting.Entry')],
    [C('text', X, src='locales_questgiver_greeting.Text_loc1..8')], 'locales_questgiver_greeting (Type 1)',
    drops=[('locales_questgiver_greeting.Type', 'scission creature/gameobject (D17)')])
loc('trainer_greeting_locale', [C('creature_id', I, fk='creature_template(entry)', src='locales_trainer_greeting.Entry')],
    [C('text', X, src='locales_trainer_greeting.Text_loc1..8')], 'locales_trainer_greeting (locales/German/ of classic-db and tbc-db)')
loc('areatrigger_teleport_locale', [C('areatrigger_teleport_id', I, fk='areatrigger_teleport(id)', src='locales_areatrigger_teleport.Entry')],
    [C('failed_text', X, src='locales_areatrigger_teleport.Text_loc1..8')], 'locales_areatrigger_teleport (0 rows)')
loc('instance_encounter_locale', [C('instance_encounter_id', I, fk='instance_encounter(id)', src='instance_dungeon_encounters.Id')],
    [C('name', X, src='instance_dungeon_encounters.EncounterName2..16')], 'instance_dungeon_encounters.EncounterName2..16 (0 values)')
loc('achievement_reward_locale', [C('achievement_id', I, src='locales_achievement_reward.entry'), C('gender', I, src='locales_achievement_reward.gender')],
    [C('subject', X, null=True, src='locales_achievement_reward.subject_loc1..8'), C('text', X, null=True, src='locales_achievement_reward.text_loc1..8')],
    'locales_achievement_reward (0 rows)')
loc('server_string_locale', [C('server_string_id', I, fk='server_string(id)', src='mangos_string.entry')],
    [C('content', X, src='mangos_string.content_loc1..8')], 'mangos_string.content_loc1..8')
loc('spell_locale', [C('spell_id', I, fk='spell(id)', src='spell_template.Id')],
    [C('name', X, null=True, src='spell_template.SpellName2..16'), C('rank_text', X, null=True, src='spell_template.Rank2..16')],
    'spell_template.SpellName2..16, Rank2..16 (0 non-empty values)')

loc('faction_locale', [C('faction_id', I, src='faction_store.Entry', note='faction.id (versioned table, no identity table)')],
    [C('name', X, null=True, src='faction_store.FactionName2..9')], 'faction_store.FactionName2..9 (0 non-empty values)')

# D59: archive of the translated texts written in no *_locale table (R-LOC-ORPHAN, and R-LOC-PRIORITY in every expansion
# of their English text), never read by a core (prefix legacy_), no FK into it nor out of it (an orphan has no entity).
# One row per source carrying the text; expansion_mask = the expansions that source claims (D54).
T('legacy_locale_text', 'version', [
    C('locale_table', V(40), note='cmdb *_locale table the text was read for'),
    C('field_name', V(40), note='its text column'),
    C('entity_id', I, note='first key column of locale_table'),
    C('sub_id', I, note='second key column (quest goal slot, gossip option index, achievement gender), 0 if none'),
    C('locale', V(4), check=LOC_CHECK.replace('CHECK ', '')),
    C('source_version', V(12), note='first level: snapshot commit of the DB repository; sub-folder: sha256 prefix of the file'),
    C('source', V(64), note="'first level' or the sub-folder file (locales/<Language>/<file>.sql)"),
    C('source_date', V(10), note='ISO date of that commit (first level) or of the commit that produced the file version'),
    C('source_column', V(64), note='origin table.column (locales_quest.ObjectiveText1_loc6, broadcast_text_locale.Text_lang)'),
    C('reason', V(16), note='R-LOC-ORPHAN or R-LOC-PRIORITY'),
    C('detail', V(96), note='what is missing (orphan) or the D55 criterion that beat the text, per expansion if they differ'),
    C('text', X),
], pk=['locale_table', 'field_name', 'entity_id', 'sub_id', 'locale', 'source_version'],
  src='texts of the translation sources (first level, sub-folders) written in no *_locale table (D57, D59)',
  doc='ARCHIVE (D59), never read by a core: every translated text of the sources that no *_locale table carries (orphan,\n'
      'or beaten by D55 in every expansion of its English text), one row per source carrying it.')

# Integer columns whose source domain (int unsigned, bigint read as 32 bits...) exceeds a signed 32-bit INTEGER:
# BIGINT in every dialect (D34, found by tools/capability_check.py section [2]); FK columns follow their key (dsl.finalize).
wide('''
    area_group.area_id_1 area_group.area_id_2 area_group.area_id_3 area_group.area_id_4 area_group.area_id_5 area_group.area_id_6
    area_group.id area_group.next_group_id faction.base_rep_class_mask_1 faction.base_rep_class_mask_2 faction.base_rep_class_mask_3
    faction.base_rep_class_mask_4 faction.base_rep_race_mask_1 faction.base_rep_race_mask_2 faction.base_rep_race_mask_3
    faction.base_rep_race_mask_4 faction.id faction.reputation_flags_1 faction.reputation_flags_2 faction.reputation_flags_3
    faction.reputation_flags_4 faction.spillover_max_rank_in faction.spillover_rank_unk faction.team_id spell.mana_per_second_per_level
    faction_locale.faction_id
    creature.guid creature.respawn_max_sec creature.respawn_min_sec creature_action_spell.set_id creature_immunity.immunity_value
    creature_immunity.set_id creature_quest_greeting.emote_delay_ms creature_quest_greeting.emote_id creature_spawn_addon.emote_id
    creature_spawn_template.id creature_spawn_template_version.cur_health creature_spawn_template_version.cur_mana
    creature_spawn_template_version.faction creature_template.corpse_decay_sec creature_template.melee_attack_time_ms
    creature_template.movement_info_id creature_template.pursuit_ms creature_template.ranged_attack_time_ms
    game_event_version.length_min game_event_version.occurrence_min gameobject.guid gameobject_quest_greeting.emote_delay_ms
    gameobject_quest_greeting.emote_id gameobject_template.custom_data_1 gossip_menu_option.box_money instance_encounter.id
    instance_encounter_version.complete_worldstate_id instance_encounter_version.credit_entry instance_encounter_version.difficulty
    instance_encounter_version.encounter_index instance_encounter_version.map_id instance_encounter_version.spell_icon_id
    instance_template.reset_delay_days item_template.buy_price item_template.duration item_template.holiday_id
    item_template.max_money_loot item_template.min_money_loot item_template.scaling_stat_value item_template.sell_price
    lfg_dungeon_reward.dungeon_id lfg_dungeon_template.dungeon_id loot_reference.id pet_levelstats.armor player_create_action.action
    player_level_xp.level player_level_xp.xp_for_next_level quest_emote.delay_ms quest_poi.map_id quest_poi.unk_3
    quest_poi.unk_4 quest_template.limit_time_sec quest_template.reward_honor_addition quest_template.reward_honorable_kills
    quest_template.reward_mail_delay_sec quest_template.reward_money_max_level spawn_group_spawn.chance spawn_group_version.respawn_override_max_sec
    spawn_group_version.respawn_override_min_sec spell.base_level spell.caster_aura_spell spell.caster_aura_state
    spell.caster_aura_state_not spell.casting_time_index spell.category spell.category_recovery_time spell.dispel
    spell.dmg_class spell.duration_index spell.exclude_caster_aura_spell spell.exclude_target_aura_spell spell.id
    spell.mana_cost spell.mana_cost_per_level spell.mana_cost_percentage spell.mana_per_second spell.max_affected_targets
    spell.max_level spell.max_target_level spell.mechanic spell.prevention_type spell.proc_chance spell.proc_charges
    spell.range_index spell.recovery_time spell.requires_spell_focus spell.rune_cost_id spell.spell_difficulty_id
    spell.spell_family_name spell.spell_icon_id spell.spell_level spell.spell_priority spell.spell_visual_1
    spell.spell_visual_2 spell.stack_amount spell.start_recovery_category spell.start_recovery_time spell.target_aura_spell
    spell.target_aura_state spell.target_aura_state_not spell.threat_inverse_effect_mask spell.totem_1 spell.totem_2
    spell.totem_category_1 spell.totem_category_2 spell_effect.amplitude spell_effect.apply_aura_name spell_effect.base_dice
    spell_effect.chain_target spell_effect.effect spell_effect.implicit_target_a spell_effect.implicit_target_b
    spell_effect.mechanic spell_effect.misc_serverside spell_effect.radius_index spell_proc.cooldown string_id.id
    taxi_shortcut.landing_node taxi_shortcut.path_id taxi_shortcut.takeoff_node trainer_list_spell.required_ability_1
    trainer_list_spell.required_ability_2 trainer_list_spell.required_ability_3 trainer_list_spell.spell_cost
    vehicle_seat_addon.seat_id vendor_list_item.restock_sec world_safe_loc.id world_safe_loc_version.map_id
''')
finalize()
