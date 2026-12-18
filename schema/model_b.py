from dsl import *
from model_a import I, B, R, X, V, LOC_CHECK

# ================================================================= 5. items
domain('5. Items and professions')
it = 'item_template'
T('item_template', 'A', [
    C('entry', I, src=f'{it}.entry'),
    C('item_class', I, src=f'{it}.class'), C('item_subclass', I, src=f'{it}.subclass'),
    C('sound_override_subclass', I, src=f'{it}.unk0'),
    C('name', X, src=f'{it}.name'),
    C('display_id', I, src=f'{it}.displayid'),
    C('quality', I, src=f'{it}.Quality'),
    C('item_flags', B, src=f'{it}.Flags', note='semantic flags'),
    C('item_flags_2', B, src=f'{it}.Flags2', note='semantic flags (w only; inert in v/t, D31 Q1)'),
    C('item_extra_flags', B, src=f'{it}.ExtraFlags', note='semantic flags (server)'),
    C('buy_count', I, src=f'{it}.BuyCount'), C('buy_price', I, src=f'{it}.BuyPrice'), C('sell_price', I, src=f'{it}.SellPrice'),
    C('inventory_type', I, src=f'{it}.InventoryType'),
    C('class_mask', B, null=True, src=f'{it}.AllowableClass', note='semantic flags: bit = class id - 1; NULL = no restriction (legacy -1 or every playable class, R-MASK-ALL), 0 = nobody (D20, D31 Q8)'),
    C('race_mask', B, null=True, src=f'{it}.AllowableRace', note='semantic flags: bit = race id - 1; NULL = no restriction (legacy -1 or every playable race, R-MASK-ALL), 0 = nobody (D20, D31 Q8)'),
    C('item_level', I, src=f'{it}.ItemLevel'), C('required_level', I, src=f'{it}.RequiredLevel'),
    C('required_skill', I, src=f'{it}.RequiredSkill'), C('required_skill_rank', I, src=f'{it}.RequiredSkillRank'),
    C('required_spell_id', I, src=f'{it}.requiredspell'),
    C('required_honor_rank', I, src=f'{it}.requiredhonorrank'), C('required_city_rank', I, src=f'{it}.RequiredCityRank'),
    C('required_reputation_faction', I, src=f'{it}.RequiredReputationFaction'),
    C('required_reputation_rank', I, src=f'{it}.RequiredReputationRank'),
    C('max_count', I, src=f'{it}.maxcount'), C('stackable', I, src=f'{it}.stackable'),
    C('container_slots', I, src=f'{it}.ContainerSlots'),
    C('stats_count', I, src=f'{it}.StatsCount', note='sent as is (w), not derived'),
    C('scaling_stat_distribution', I, src=f'{it}.ScalingStatDistribution'), C('scaling_stat_value', I, src=f'{it}.ScalingStatValue'),
    C('armor', I, src=f'{it}.armor'), C('delay_ms', I, src=f'{it}.delay'), C('ammo_type', I, src=f'{it}.ammo_type'),
    C('ranged_mod_range', R, src=f'{it}.RangedModRange'),
    C('bonding', I, src=f'{it}.bonding'),
    C('description', X, null=True, src=f'{it}.description'),
    C('page_text_id', I, null=True, fk='page_text(id)', src=f'{it}.PageText'),
    C('language_id', I, src=f'{it}.LanguageID'), C('page_material', I, src=f'{it}.PageMaterial'),
    C('start_quest_id', I, null=True, src=f'{it}.startquest',
      note='quest id, kept even when the quest is absent from the expansion: sent as is to the client (D34, no FK)'),
    C('lock_id', I, src=f'{it}.lockid'), C('material', I, src=f'{it}.Material'), C('sheath', I, src=f'{it}.sheath'),
    C('random_property', I, src=f'{it}.RandomProperty'), C('random_suffix', I, src=f'{it}.RandomSuffix'),
    C('block', I, src=f'{it}.block'), C('item_set', I, src=f'{it}.itemset'), C('max_durability', I, src=f'{it}.MaxDurability'),
    C('area_id', I, src=f'{it}.area'), C('map_id', I, src=f'{it}.Map'), C('bag_family', B, src=f'{it}.BagFamily', note='semantic flags: bit = bag family id - 1 (v legacy: one id, t/w: a mask), D31'),
    C('totem_category', I, src=f'{it}.TotemCategory'),
    C('socket_bonus', I, src=f'{it}.socketBonus'), C('gem_properties', I, src=f'{it}.GemProperties'),
    C('required_disenchant_skill', I, src=f'{it}.RequiredDisenchantSkill'),
    C('armor_damage_modifier', R, src=f'{it}.ArmorDamageModifier'),
    C('duration', I, src=f'{it}.Duration'),
    C('item_limit_category', I, src=f'{it}.ItemLimitCategory'), C('holiday_id', I, src=f'{it}.HolidayId'),
    C('disenchant_loot_id', I, null=True, src=f'{it}.DisenchantID', note="loot_type 'disenchant'"),
    C('food_type', I, src=f'{it}.FoodType'),
    C('min_money_loot', I, src=f'{it}.minMoneyLoot'), C('max_money_loot', I, src=f'{it}.maxMoneyLoot'),
], pk=['entry'], src='item_template', drops=[
    (f'{it}.ScriptName', 'D4'),
    *[(f'{it}.{c}{i}', '-> item_stat') for c in ('stat_type', 'stat_value') for i in range(1, 11)],
    *[(f'{it}.{c}{i}', '-> item_damage') for c in ('dmg_min', 'dmg_max', 'dmg_type') for i in range(1, 6)],
    *[(f'{it}.{c}_res', '-> item_resistance') for c in ('holy', 'fire', 'nature', 'frost', 'shadow', 'arcane')],
    *[(f'{it}.{c}_{i}', '-> item_spell') for c in ('spellid', 'spelltrigger', 'spellcharges', 'spellppmRate', 'spellcooldown', 'spellcategory', 'spellcategorycooldown') for i in range(1, 6)],
    *[(f'{it}.socketColor_{i}', '-> item_socket') for i in range(1, 4)],
    *[(f'{it}.socketContent_{i}', 'constant 0 in t/w, 0 C++ read') for i in range(1, 4)],
])
T('item_stat', 'set', [
    C('item_id', I, fk='item_template(entry)', src=f'{it}.entry'),
    C('slot', I, check='slot BETWEEN 1 AND 10', note='kept: order and duplicates matter (A3)'),
    C('stat_type', I, src=r(it + '.stat_type{}', 1, 10)),
    C('stat_value', I, src=r(it + '.stat_value{}', 1, 10)),
], pk=['item_id', 'slot', 'expansion_mask'], mask_after='slot', src='item_template.stat_type1..10, stat_value1..10')
T('item_resistance', 'set', [
    C('item_id', I, fk='item_template(entry)', src=f'{it}.entry'),
    C('school', I, check='school BETWEEN 1 AND 6', note='1 holy .. 6 arcane'),
    C('resistance', I, src=[f'{it}.{c}_res' for c in ('holy', 'fire', 'nature', 'frost', 'shadow', 'arcane')]),
], pk=['item_id', 'school', 'expansion_mask'], mask_after='school', src='item_template.*_res')
T('item_damage', 'set', [
    C('item_id', I, fk='item_template(entry)', src=f'{it}.entry'),
    C('slot', I, check='slot BETWEEN 1 AND 5'),
    C('damage_min', R, src=r(it + '.dmg_min{}', 1, 5)), C('damage_max', R, src=r(it + '.dmg_max{}', 1, 5)),
    C('damage_school', I, src=r(it + '.dmg_type{}', 1, 5)),
], pk=['item_id', 'slot', 'expansion_mask'], mask_after='slot', src='item_template.dmg_*1..5')
T('item_spell', 'set', [
    C('item_id', I, fk='item_template(entry)', src=f'{it}.entry'),
    C('slot', I, check='slot BETWEEN 1 AND 5'),
    C('spell_id', I, src=r(it + '.spellid_{}', 1, 5), note='raw: 0 kept when the slot only carries other values'),
    C('trigger_type', I, src=r(it + '.spelltrigger_{}', 1, 5)),
    C('charges', I, src=r(it + '.spellcharges_{}', 1, 5)),
    C('ppm_rate', R, src=r(it + '.spellppmRate_{}', 1, 5)),
    C('cooldown_ms', I, src=r(it + '.spellcooldown_{}', 1, 5)),
    C('category', I, src=r(it + '.spellcategory_{}', 1, 5)),
    C('category_cooldown_ms', I, src=r(it + '.spellcategorycooldown_{}', 1, 5)),
], pk=['item_id', 'slot', 'expansion_mask'], mask_after='slot', src='item_template.spell*_1..5',
  doc='Row only for a slot different from the empty slot (0, 0, 0, 0, -1, 0, -1).')
T('item_socket', 'set', [
    C('item_id', I, fk='item_template(entry)', src=f'{it}.entry'),
    C('slot', I, check='slot BETWEEN 1 AND 3'),
    C('socket_color', I, src=r(it + '.socketColor_{}', 1, 3)),
], pk=['item_id', 'slot', 'expansion_mask'], mask_after='slot', src='item_template.socketColor_1..3')
T('item_conversion', 'version', [
    C('item_id', I, fk='item_template(entry)', src=['item_convert.entry', 'item_expire_convert.entry']),
    C('conversion_kind', V(8), check="conversion_kind IN ('faction', 'expire')"),
    C('target_item_id', I, fk='item_template(entry)', src=['item_convert.item', 'item_expire_convert.item']),
], pk=['item_id', 'conversion_kind'], src='item_convert + item_expire_convert (w; v rows not read by the v core: R-UNREAD)')
T('item_random_enchantment', 'version', [
    C('group_id', I, src='item_enchantment_template.entry', note='RandomProperty / RandomSuffix group'),
    C('enchant_id', I, src='item_enchantment_template.ench'),
    C('chance', R, src='item_enchantment_template.chance'),
], pk=['group_id', 'enchant_id'], src='item_enchantment_template')
T('item_required_target', 'set', [
    C('item_id', I, fk='item_template(entry)', src='item_required_target.entry'),
    C('target_type', I, src='item_required_target.type'),
    C('target_entry', I, src='item_required_target.targetEntry'),
], pk=['item_id', 'target_type', 'target_entry'], src='item_required_target')
T('skill_discovery', 'version', [
    C('spell_id', I, fk='spell(id)', src='skill_discovery_template.spellId'),
    C('required_spell_id', I, src='skill_discovery_template.reqSpell', note='0 = none, or a spell'),
    C('required_skill_value', I, src='skill_discovery_template.reqSkillValue'),
    C('chance', R, src='skill_discovery_template.chance'),
], pk=['spell_id', 'required_spell_id'], src='skill_discovery_template')
T('skill_extra_item', 'version', [
    C('spell_id', I, fk='spell(id)', src='skill_extra_item_template.spellId'),
    C('required_specialization', I, src='skill_extra_item_template.requiredSpecialization'),
    C('additional_chance', R, src='skill_extra_item_template.additionalCreateChance'),
    C('additional_max_num', I, src='skill_extra_item_template.additionalMaxNum'),
], pk=['spell_id'], src='skill_extra_item_template')
T('skill_fishing_base_level', 'version', [
    C('area_id', I, src='skill_fishing_base_level.entry'),
    C('skill_level', I, src='skill_fishing_base_level.skill'),
], pk=['area_id'], src='skill_fishing_base_level')

# ================================================================= 6. quests
domain('6. Quests')
qt = 'quest_template'
T('quest_template', 'A', [
    C('entry', I, src=f'{qt}.entry'),
    C('method', I, src=f'{qt}.Method'), C('zone_or_sort', I, src=f'{qt}.ZoneOrSort'),
    C('min_level', I, src=f'{qt}.MinLevel'), C('max_level', I, src=f'{qt}.MaxLevel'), C('quest_level', I, src=f'{qt}.QuestLevel'),
    C('quest_type', I, src=f'{qt}.Type'),
    C('class_mask', B, null=True, src=f'{qt}.RequiredClasses', note='semantic flags: bit = class id - 1; NULL = no restriction (legacy 0, every or no playable class, R-MASK-ALL), D31 Q8'),
    C('race_mask', B, null=True, src=f'{qt}.RequiredRaces', note='semantic flags: bit = race id - 1; NULL = no restriction (legacy 0, every or no playable race, R-MASK-ALL), D31 Q8'),
    C('required_skill', I, src=f'{qt}.RequiredSkill'), C('required_skill_value', I, src=f'{qt}.RequiredSkillValue'),
    C('required_condition_id', I, null=True, fk='conditions(id)', src=f'{qt}.RequiredCondition'),
    C('rep_objective_faction', I, src=f'{qt}.RepObjectiveFaction'), C('rep_objective_value', I, src=f'{qt}.RepObjectiveValue'),
    C('required_min_rep_faction', I, src=f'{qt}.RequiredMinRepFaction'), C('required_min_rep_value', I, src=f'{qt}.RequiredMinRepValue'),
    C('required_max_rep_faction', I, src=f'{qt}.RequiredMaxRepFaction'), C('required_max_rep_value', I, src=f'{qt}.RequiredMaxRepValue'),
    C('suggested_players', I, src=f'{qt}.SuggestedPlayers'), C('limit_time_sec', I, src=f'{qt}.LimitTime'),
    C('quest_flags', B, src=f'{qt}.QuestFlags', note='semantic flags'),
    C('quest_special_flags', B, src=f'{qt}.SpecialFlags', note='semantic flags'),
    C('prev_quest_id', I, null=True, fk='quest_template(entry)', src=f'{qt}.PrevQuestId', note='abs(legacy)'),
    C('prev_quest_active', I, check='prev_quest_active IN (0, 1)', src=f'{qt}.PrevQuestId', note='1 = legacy negative'),
    C('next_quest_id', I, null=True, fk='quest_template(entry)', src=f'{qt}.NextQuestId', note='abs(legacy)'),
    C('next_quest_active', I, check='next_quest_active IN (0, 1)', src=f'{qt}.NextQuestId', note='1 = legacy negative'),
    C('exclusive_group', I, src=f'{qt}.ExclusiveGroup'),
    C('breadcrumb_for_quest_id', I, null=True, fk='quest_template(entry)', src=f'{qt}.BreadcrumbForQuestId'),
    C('next_quest_in_chain', I, null=True, fk='quest_template(entry)', src=f'{qt}.NextQuestInChain'),
    C('src_item_id', I, null=True, fk='item_template(entry)', src=f'{qt}.SrcItemId'),
    C('src_item_count', I, src=f'{qt}.SrcItemCount'), C('src_spell_id', I, src=f'{qt}.SrcSpell'),
    C('title', X, src=f'{qt}.Title'), C('details', X, null=True, src=f'{qt}.Details'),
    C('objectives', X, null=True, src=f'{qt}.Objectives'), C('offer_reward_text', X, null=True, src=f'{qt}.OfferRewardText'),
    C('request_items_text', X, null=True, src=f'{qt}.RequestItemsText'), C('end_text', X, null=True, src=f'{qt}.EndText'),
    C('completed_text', X, null=True, src=f'{qt}.CompletedText'),
    C('char_title_id', I, src=f'{qt}.CharTitleId'), C('players_slain', I, src=f'{qt}.PlayersSlain'),
    C('bonus_talents', I, src=f'{qt}.BonusTalents'), C('reward_xp_id', I, src=f'{qt}.RewXPId'),
    C('reward_or_required_money', I, src=f'{qt}.RewOrReqMoney'), C('reward_money_max_level', I, src=f'{qt}.RewMoneyMaxLevel'),
    C('reward_spell_id', I, src=f'{qt}.RewSpell'), C('reward_spell_cast_id', I, src=f'{qt}.RewSpellCast'),
    C('reward_mail_template_id', I, src=f'{qt}.RewMailTemplateId'), C('reward_mail_delay_sec', I, src=f'{qt}.RewMailDelaySecs'),
    C('reward_honor_addition', I, src=f'{qt}.RewHonorAddition'), C('reward_honor_multiplier', R, src=f'{qt}.RewHonorMultiplier'),
    C('reward_honorable_kills', I, src=f'{qt}.RewHonorableKills'),
    C('point_map_id', I, src=f'{qt}.PointMapId'), C('point_x', R, src=f'{qt}.PointX'), C('point_y', R, src=f'{qt}.PointY'),
    C('point_opt', I, src=f'{qt}.PointOpt'),
], pk=['entry'], src='quest_template', drops=[
    (f'{qt}.StartScript', 'D4'), (f'{qt}.CompleteScript', 'D4'),
    (f'{qt}.RewFactionFlags', 'constant 0 (t/w)'), (f'{qt}.RewUnk', 'constant 8 (w)'), (f'{qt}.RewArenaPoints', 'constant 0 (w)'),
    *[(f'{qt}.{c}{i}', '-> quest_req_item') for c in ('ReqItemId', 'ReqItemCount') for i in range(1, 7)],
    *[(f'{qt}.{c}{i}', '-> quest_req_item') for c in ('ReqSourceId', 'ReqSourceCount') for i in range(1, 5)],
    *[(f'{qt}.{c}{i}', '-> quest_req_goal') for c in ('ReqCreatureOrGOId', 'ReqCreatureOrGOCount', 'ReqSpellCast', 'ObjectiveText') for i in range(1, 5)],
    *[(f'{qt}.{c}{i}', '-> quest_reward_item') for c in ('RewChoiceItemId', 'RewChoiceItemCount') for i in range(1, 7)],
    *[(f'{qt}.{c}{i}', '-> quest_reward_item') for c in ('RewItemId', 'RewItemCount') for i in range(1, 5)],
    *[(f'{qt}.{c}{i}', '-> quest_reward_reputation') for c in ('RewRepFaction', 'RewRepValue', 'RewRepValueId', 'RewMaxRepValue') for i in range(1, 6)],
    *[(f'{qt}.{c}{i}', '-> quest_emote') for c in ('DetailsEmote', 'DetailsEmoteDelay', 'OfferRewardEmote', 'OfferRewardEmoteDelay') for i in range(1, 5)],
    *[(f'{qt}.{c}', '-> quest_emote') for c in ('IncompleteEmote', 'IncompleteEmoteDelay', 'CompleteEmote', 'CompleteEmoteDelay')],
])
T('quest_req_item', 'set', [
    C('quest_id', I, fk='quest_template(entry)', src=f'{qt}.entry'),
    C('item_kind', V(8), check="item_kind IN ('required', 'source')"),
    C('slot', I, check='slot BETWEEN 1 AND 6'),
    C('item_id', I, null=True, fk='item_template(entry)', src=r(qt + '.ReqItemId{}', 1, 6) + r(qt + '.ReqSourceId{}', 1, 4)),
    C('item_count', I, src=r(qt + '.ReqItemCount{}', 1, 6) + r(qt + '.ReqSourceCount{}', 1, 4)),
], pk=['quest_id', 'item_kind', 'slot', 'expansion_mask'], mask_after='slot', src='quest_template.ReqItem*1..6, ReqSource*1..4 (B6)')
T('quest_req_goal', 'set', [
    C('quest_id', I, fk='quest_template(entry)', src=f'{qt}.entry'),
    C('slot', I, check='slot BETWEEN 1 AND 4'),
    C('creature_id', I, null=True, fk='creature_template(entry)', src=r(qt + '.ReqCreatureOrGOId{}', 1, 4), note='legacy > 0'),
    C('gameobject_id', I, null=True, fk='gameobject_template(entry)', src=r(qt + '.ReqCreatureOrGOId{}', 1, 4), note='legacy < 0'),
    C('target_count', I, src=r(qt + '.ReqCreatureOrGOCount{}', 1, 4)),
    C('spell_cast_id', I, null=True, src=r(qt + '.ReqSpellCast{}', 1, 4)),
    C('objective_text', X, null=True, src=r(qt + '.ObjectiveText{}', 1, 4)),
], pk=['quest_id', 'slot', 'expansion_mask'], mask_after='slot', checks=['creature_id IS NULL OR gameobject_id IS NULL'],
  src='quest_template.ReqCreatureOrGO*, ReqSpellCast*, ObjectiveText* (same index j, B6)')
T('quest_reward_item', 'set', [
    C('quest_id', I, fk='quest_template(entry)', src=f'{qt}.entry'),
    C('reward_kind', V(8), check="reward_kind IN ('fixed', 'choice')"),
    C('slot', I, check='slot BETWEEN 1 AND 6'),
    C('item_id', I, null=True, fk='item_template(entry)', src=r(qt + '.RewItemId{}', 1, 4) + r(qt + '.RewChoiceItemId{}', 1, 6)),
    C('item_count', I, src=r(qt + '.RewItemCount{}', 1, 4) + r(qt + '.RewChoiceItemCount{}', 1, 6)),
], pk=['quest_id', 'reward_kind', 'slot', 'expansion_mask'], mask_after='slot', src='quest_template.RewItem*, RewChoiceItem*')
T('quest_reward_reputation', 'set', [
    C('quest_id', I, fk='quest_template(entry)', src=f'{qt}.entry'),
    C('slot', I, check='slot BETWEEN 1 AND 5'),
    C('faction_id', I, src=r(qt + '.RewRepFaction{}', 1, 5)),
    C('value_id', I, src=r(qt + '.RewRepValueId{}', 1, 5)),
    C('value', I, src=r(qt + '.RewRepValue{}', 1, 5)),
    C('max_value', I, src=r(qt + '.RewMaxRepValue{}', 1, 5)),
], pk=['quest_id', 'slot', 'expansion_mask'], mask_after='slot', src='quest_template.RewRep*1..5')
T('quest_emote', 'set', [
    C('quest_id', I, fk='quest_template(entry)', src=f'{qt}.entry'),
    C('phase', V(16), check="phase IN ('details', 'offer_reward', 'incomplete', 'complete')"),
    C('slot', I, check='slot BETWEEN 1 AND 4'),
    C('emote_id', I, src=r(qt + '.DetailsEmote{}', 1, 4) + r(qt + '.OfferRewardEmote{}', 1, 4) + [f'{qt}.IncompleteEmote', f'{qt}.CompleteEmote']),
    C('delay_ms', I, src=r(qt + '.DetailsEmoteDelay{}', 1, 4) + r(qt + '.OfferRewardEmoteDelay{}', 1, 4) + [f'{qt}.IncompleteEmoteDelay', f'{qt}.CompleteEmoteDelay']),
], pk=['quest_id', 'phase', 'slot', 'expansion_mask'], mask_after='slot', src='quest_template.*Emote*')
T('creature_quest', 'set', [
    C('creature_id', I, fk='creature_template(entry)', src=['creature_questrelation.id', 'creature_involvedrelation.id']),
    C('quest_id', I, fk='quest_template(entry)', src=['creature_questrelation.quest', 'creature_involvedrelation.quest']),
    C('role', V(8), check="role IN ('start', 'end')"),
], pk=['creature_id', 'quest_id', 'role'], src='creature_questrelation (start) + creature_involvedrelation (end)')
T('gameobject_quest', 'set', [
    C('gameobject_id', I, fk='gameobject_template(entry)', src=['gameobject_questrelation.id', 'gameobject_involvedrelation.id']),
    C('quest_id', I, fk='quest_template(entry)', src=['gameobject_questrelation.quest', 'gameobject_involvedrelation.quest']),
    C('role', V(8), check="role IN ('start', 'end')"),
], pk=['gameobject_id', 'quest_id', 'role'], src='gameobject_questrelation (start) + gameobject_involvedrelation (end)')
T('areatrigger_quest', 'version', [
    C('areatrigger_id', I, src='areatrigger_involvedrelation.id', note='AreaTrigger.dbc'),
    C('quest_id', I, fk='quest_template(entry)', src='areatrigger_involvedrelation.quest'),
], pk=['areatrigger_id'], src='areatrigger_involvedrelation')
T('quest_poi', 'set', [
    C('quest_id', I, fk='quest_template(entry)', src='quest_poi.questId'),
    C('poi_id', I, src='quest_poi.poiId'),
    C('objective_index', I, src='quest_poi.objIndex'),
    C('map_id', I, src='quest_poi.mapId'), C('area_id', I, src='quest_poi.mapAreaId'), C('floor_id', I, src='quest_poi.floorId'),
    C('unk_3', I, src='quest_poi.unk3'), C('unk_4', I, src='quest_poi.unk4'),
], pk=['quest_id', 'poi_id', 'expansion_mask'], mask_after='poi_id', src='quest_poi (w; v rows not read: R-UNREAD)',
  doc='Header of an ordered list: a POI version = its attributes + its whole polygon (D25).')
T('quest_poi_point', 'set', [
    C('quest_id', I, src='quest_poi_points.questId'), C('poi_id', I, src='quest_poi_points.poiId'),
    C('point_index', I, check='point_index >= 0', note='legacy row order (the table has no key)'),
    C('x', I, src='quest_poi_points.x'), C('y', I, src='quest_poi_points.y'),
], pk=['quest_id', 'poi_id', 'expansion_mask', 'point_index'], mask_after='poi_id',
  fks=[(['quest_id', 'poi_id', 'expansion_mask'], 'quest_poi', ['quest_id', 'poi_id', 'expansion_mask'])],
  src='quest_poi_points')

# ================================================================= 7. loot
domain('7. Butin')
LOOT_TYPES = ['creature', 'disenchant', 'fishing', 'gameobject', 'item', 'mail', 'milling', 'pickpocketing',
              'prospecting', 'reference', 'skinning', 'spell']
LT = "loot_type IN (" + ', '.join(f"'{x}'" for x in LOOT_TYPES) + ")"
LSRC = [f'{x}_loot_template' for x in LOOT_TYPES]
T('loot_reference', 'identity', [C('id', I, src=['reference_loot_template.entry', 'reference_loot_template_names.entry'])],
  pk=['id'], src='reference_loot_template(_names) entries + every referenced id')
T('loot_reference_name', 'version', [
    C('loot_reference_id', I, fk='loot_reference(id)', src='reference_loot_template_names.entry'),
    C('name', X, src='reference_loot_template_names.name'),
], pk=['loot_reference_id'], src='reference_loot_template_names')
T('loot_item', 'set', [
    C('loot_type', V(16), check=LT, note="source table; 'reference' = content of a loot_reference"),
    C('loot_id', I, src=[f'{x}.entry' for x in LSRC]),
    C('item_id', I, fk='item_template(entry)', src=[f'{x}.item' for x in LSRC]),
    C('chance', R, check='chance >= 0', src=[f'{x}.ChanceOrQuestChance' for x in LSRC], note='abs(legacy)'),
    C('needs_quest', I, check='needs_quest IN (0, 1)', src=[f'{x}.ChanceOrQuestChance' for x in LSRC], note='1 = legacy negative chance'),
    C('group_id', I, src=[f'{x}.groupid' for x in LSRC]),
    C('min_count', I, src=[f'{x}.mincountOrRef' for x in LSRC], note='legacy mincountOrRef >= 0'),
    C('max_count', I, src=[f'{x}.maxcount' for x in LSRC]),
    C('condition_id', I, null=True, fk='conditions(id)', src=[f'{x}.condition_id' for x in LSRC]),
    C('comment', X, null=True, src=[f'{x}.comments' for x in LSRC if x not in ('milling_loot_template', 'spell_loot_template')]),
], pk=['loot_type', 'loot_id', 'item_id', 'expansion_mask'], src='12 *_loot_template, rows with mincountOrRef >= 0',
  doc='Unified loot (D9). Sum of chances per (loot, group) is checked per expansion by the auditor.')
T('loot_reference_link', 'set', [
    C('loot_type', V(16), check=LT),
    C('loot_id', I, src=[f'{x}.entry' for x in LSRC]),
    C('loot_reference_id', I, fk='loot_reference(id)', src=[f'{x}.mincountOrRef' for x in LSRC], note='-legacy mincountOrRef'),
    C('occurrence', I, check='occurrence >= 0', note='same reference twice in one loot: canonical order (A2)'),
    C('chance', R, check='chance >= 0', src=[f'{x}.ChanceOrQuestChance' for x in LSRC]),
    C('needs_quest', I, check='needs_quest IN (0, 1)'),
    C('group_id', I, src=[f'{x}.groupid' for x in LSRC]),
    C('max_count', I, src=[f'{x}.maxcount' for x in LSRC], note='number of rolls'),
    C('condition_id', I, null=True, fk='conditions(id)', src=[f'{x}.condition_id' for x in LSRC]),
    C('comment', X, null=True),
    C('placeholder_item_id', I, null=True, src=[f'{x}.item' for x in LSRC],
      note='item value of the legacy reference row, read by LootMgr for grouped references (IsItemAlreadyIn, HasQuestForItem); NULL = the reference id itself (R-LOOTREF)'),
], pk=['loot_type', 'loot_id', 'loot_reference_id', 'occurrence', 'expansion_mask'],
  src='12 *_loot_template, rows with mincountOrRef < 0', drops=[
    *[(f'{x}.item', "reference rows: arbitrary MySQL key value, ignored by LootMgr (R-LOOTREF)") for x in []]])

# ================================================================= 8. vendors & trainers
domain('8. Vendors and trainers')
T('vendor_list', 'identity', [C('id', I, src=['npc_vendor_template.entry', 'npc_vendor.entry'])], pk=['id'],
  src='npc_vendor_template.entry (shared lists, id kept) + npc_vendor.entry (personal lists, id = 1000000 + creature entry)')
T('vendor_list_item', 'version', [
    C('vendor_list_id', I, fk='vendor_list(id)', src=['npc_vendor.entry', 'npc_vendor_template.entry']),
    C('item_id', I, fk='item_template(entry)', src=['npc_vendor.item', 'npc_vendor_template.item']),
    C('extended_cost', I, src=['npc_vendor.ExtendedCost', 'npc_vendor_template.ExtendedCost'], note='0 in vanilla'),
    C('max_count', I, src=['npc_vendor.maxcount', 'npc_vendor_template.maxcount']),
    C('restock_sec', I, src=['npc_vendor.incrtime', 'npc_vendor_template.incrtime']),
    C('slot', I, src=['npc_vendor.slot', 'npc_vendor_template.slot']),
    C('condition_id', I, null=True, fk='conditions(id)', src=['npc_vendor.condition_id', 'npc_vendor_template.condition_id']),
    C('comment', X, null=True, src=['npc_vendor.comments', 'npc_vendor_template.comments']),
], pk=['vendor_list_id', 'item_id', 'extended_cost'], src='npc_vendor + npc_vendor_template')
T('creature_vendor_list', 'set', [
    C('creature_id', I, fk='creature_template(entry)', src=['creature_template.VendorTemplateId', 'npc_vendor.entry']),
    C('vendor_list_id', I, fk='vendor_list(id)', src=['creature_template.VendorTemplateId', 'npc_vendor.entry']),
], pk=['creature_id', 'vendor_list_id'], src='creature_template.VendorTemplateId + npc_vendor (D9a: a creature sells its own list AND a shared one)')
T('trainer_list', 'identity', [C('id', I, src=['npc_trainer_template.entry', 'npc_trainer.entry'])], pk=['id'],
  src='npc_trainer_template.entry (id kept) + npc_trainer.entry (id = 1000000 + creature entry)')
T('trainer_list_spell', 'version', [
    C('trainer_list_id', I, fk='trainer_list(id)', src=['npc_trainer.entry', 'npc_trainer_template.entry']),
    C('spell_id', I, fk='spell(id)', src=['npc_trainer.spell', 'npc_trainer_template.spell']),
    C('spell_cost', I, src=['npc_trainer.spellcost', 'npc_trainer_template.spellcost']),
    C('required_skill', I, src=['npc_trainer.reqskill', 'npc_trainer_template.reqskill']),
    C('required_skill_value', I, src=['npc_trainer.reqskillvalue', 'npc_trainer_template.reqskillvalue']),
    C('required_level', I, src=['npc_trainer.reqlevel', 'npc_trainer_template.reqlevel']),
    C('required_ability_1', I, null=True, src=['npc_trainer.ReqAbility1', 'npc_trainer_template.ReqAbility1']),
    C('required_ability_2', I, null=True, src=['npc_trainer.ReqAbility2', 'npc_trainer_template.ReqAbility2']),
    C('required_ability_3', I, null=True, src=['npc_trainer.ReqAbility3', 'npc_trainer_template.ReqAbility3']),
    C('condition_id', I, null=True, fk='conditions(id)', src=['npc_trainer.condition_id', 'npc_trainer_template.condition_id']),
], pk=['trainer_list_id', 'spell_id'], src='npc_trainer + npc_trainer_template')
T('creature_trainer_list', 'set', [
    C('creature_id', I, fk='creature_template(entry)', src=['creature_template.TrainerTemplateId', 'npc_trainer.entry']),
    C('trainer_list_id', I, fk='trainer_list(id)', src=['creature_template.TrainerTemplateId', 'npc_trainer.entry']),
], pk=['creature_id', 'trainer_list_id'], src='creature_template.TrainerTemplateId + npc_trainer (D9a)')

# ================================================================= 9. world
domain('9. World, instances, battlegrounds, events')
T('instance_template', 'version', [
    C('map_id', I, src='instance_template.map'),
    C('parent_map_id', I, src='instance_template.parent'),
    C('level_min', I, src='instance_template.levelMin'), C('level_max', I, src='instance_template.levelMax'),
    C('max_players', I, src='instance_template.maxPlayers'), C('reset_delay_days', I, src='instance_template.reset_delay'),
    C('mount_allowed', I, check='mount_allowed IN (0, 1)', src='instance_template.mountAllowed'),
], pk=['map_id'], src='instance_template', drops=[('instance_template.ScriptName', 'D4')])
T('instance_ghost_entrance', 'version', [
    C('map_id', I, src='instance_template.map'),
    C('ghost_map_id', I, src='instance_template.ghostEntranceMap', note='map of the corpse / ghost entrance (0 is a map id)'),
    C('pos_x', R, src='instance_template.ghostEntranceX'), C('pos_y', R, src='instance_template.ghostEntranceY'),
], pk=['map_id'], src='instance_template.ghostEntrance* (1.12 only)',
  doc='Ghost entrance of an instance: read by the 1.12 core (corpse query, graveyard choice); 2.4.3 / 3.3.5a read it '
      'from Map.dbc (m_corpseMapID), so their rows never exist here.')
T('instance_access', 'version', [
    C('map_id', I, src='access_requirement.mapId'), C('difficulty', I, src='access_requirement.difficulty'),
    C('level_min', I, src='access_requirement.level_min'), C('level_max', I, src='access_requirement.level_max'),
    C('item_level', I, src='access_requirement.item_level'),
    C('item_id', I, null=True, fk='item_template(entry)', src='access_requirement.item'),
    C('item_2_id', I, null=True, fk='item_template(entry)', src='access_requirement.item2'),
    C('quest_done_alliance_id', I, null=True, fk='quest_template(entry)', src='access_requirement.quest_done_A'),
    C('quest_done_horde_id', I, null=True, fk='quest_template(entry)', src='access_requirement.quest_done_H'),
    C('completed_achievement_id', I, null=True, src='access_requirement.completed_achievement'),
    C('quest_failed_text', X, null=True, src='access_requirement.quest_failed_text'),
    C('comment', X, null=True, src='access_requirement.comment'),
], pk=['map_id', 'difficulty'], src='access_requirement (w, LFGMgr only ; portal locks stay on areatrigger_teleport, D9c/B7)')
T('instance_encounter', 'identity', [C('id', I, src='instance_dungeon_encounters.Id')], pk=['id'], src='instance_dungeon_encounters')
T('instance_encounter_version', 'version', [
    C('instance_encounter_id', I, fk='instance_encounter(id)', src=['instance_dungeon_encounters.Id', 'instance_encounters.entry']),
    C('map_id', I, src='instance_dungeon_encounters.MapId'), C('difficulty', I, src='instance_dungeon_encounters.Difficulty'),
    C('encounter_data', B, src='instance_dungeon_encounters.EncounterData'),
    C('encounter_index', I, src='instance_dungeon_encounters.EncounterIndex'),
    C('complete_worldstate_id', I, src='instance_dungeon_encounters.CompleteWorldStateID'),
    C('name', X, src='instance_dungeon_encounters.EncounterName'),
    C('spell_icon_id', I, src='instance_dungeon_encounters.SpellIconID'),
    C('credit_type', I, null=True, src='instance_encounters.creditType', note='NULL = no instance_encounters row'),
    C('credit_entry', I, null=True, src='instance_encounters.creditEntry'),
    C('last_encounter_dungeon', I, null=True, src='instance_encounters.lastEncounterDungeon'),
], pk=['instance_encounter_id'], src='instance_dungeon_encounters (DungeonEncounter.dbc) + instance_encounters (D9)',
  checks=['(credit_type IS NULL) = (credit_entry IS NULL)'],
  drops=[*[(f'instance_dungeon_encounters.EncounterName{i}', '-> instance_encounter_locale (0 non-empty values)') for i in range(2, 17)],
         ('instance_dungeon_encounters.NameLangFlags', 'DBC language mask, 0 C++ read')])
T('areatrigger_teleport', 'identity', [C('id', I, src='areatrigger_teleport.id')], pk=['id'], src='areatrigger_teleport')
T('areatrigger_teleport_version', 'version', [
    C('areatrigger_teleport_id', I, fk='areatrigger_teleport(id)', src='areatrigger_teleport.id'),
    C('name', X, null=True, src='areatrigger_teleport.name'),
    C('required_level', I, src='areatrigger_teleport.required_level'),
    C('required_item_id', I, null=True, fk='item_template(entry)', src='areatrigger_teleport.required_item'),
    C('required_item_2_id', I, null=True, fk='item_template(entry)', src='areatrigger_teleport.required_item2'),
    C('heroic_key_id', I, null=True, fk='item_template(entry)', src='areatrigger_teleport.heroic_key'),
    C('heroic_key_2_id', I, null=True, fk='item_template(entry)', src='areatrigger_teleport.heroic_key2'),
    C('required_quest_id', I, null=True, fk='quest_template(entry)', src='areatrigger_teleport.required_quest_done'),
    C('required_quest_heroic_id', I, null=True, fk='quest_template(entry)', src='areatrigger_teleport.required_quest_done_heroic'),
    C('target_map_id', I, src='areatrigger_teleport.target_map'),
    C('target_x', R, src='areatrigger_teleport.target_position_x'), C('target_y', R, src='areatrigger_teleport.target_position_y'),
    C('target_z', R, src='areatrigger_teleport.target_position_z'), C('target_orientation', R, src='areatrigger_teleport.target_orientation'),
    C('condition_id', I, null=True, fk='conditions(id)', src='areatrigger_teleport.condition_id'),
    C('failed_text', X, null=True, src='areatrigger_teleport.status_failed_text'),
], pk=['areatrigger_teleport_id'], src='areatrigger_teleport', drops=[('areatrigger_teleport.status', 'constant 0 (t)')])
T('areatrigger_tavern', 'version', [
    C('areatrigger_id', I, src='areatrigger_tavern.id'), C('name', X, null=True, src='areatrigger_tavern.name'),
], pk=['areatrigger_id'], src='areatrigger_tavern')
T('world_safe_loc', 'identity', [C('id', I, src='world_safe_locs.id')], pk=['id'], src='world_safe_locs')
T('world_safe_loc_version', 'version', [
    C('world_safe_loc_id', I, fk='world_safe_loc(id)', src='world_safe_locs.id'),
    C('map_id', I, src='world_safe_locs.map'),
    C('pos_x', R, src='world_safe_locs.x'), C('pos_y', R, src='world_safe_locs.y'), C('pos_z', R, src='world_safe_locs.z'),
    C('orientation', R, src='world_safe_locs.o'), C('name', X, null=True, src='world_safe_locs.name'),
], pk=['world_safe_loc_id'], src='world_safe_locs')
T('graveyard_zone', 'set', [
    C('world_safe_loc_id', I, fk='world_safe_loc(id)', src='game_graveyard_zone.id'),
    C('ghost_zone_id', I, src='game_graveyard_zone.ghost_loc'),
    C('link_kind', I, src='game_graveyard_zone.link_kind'),
    C('faction', I, src='game_graveyard_zone.faction'),
], pk=['world_safe_loc_id', 'ghost_zone_id', 'link_kind', 'expansion_mask'], mask_after='link_kind', src='game_graveyard_zone')
T('battleground_template', 'identity', [C('id', I, src='battleground_template.id')], pk=['id'], src='battleground_template')
T('battleground_template_version', 'version', [
    C('battleground_template_id', I, fk='battleground_template(id)', src='battleground_template.id'),
    C('min_players_per_team', I, src='battleground_template.MinPlayersPerTeam'),
    C('max_players_per_team', I, src='battleground_template.MaxPlayersPerTeam'),
    C('min_level', I, src='battleground_template.MinLvl'), C('max_level', I, src='battleground_template.MaxLvl'),
    C('alliance_start_loc_id', I, null=True, fk='world_safe_loc(id)', src='battleground_template.AllianceStartLoc'),
    C('horde_start_loc_id', I, null=True, fk='world_safe_loc(id)', src='battleground_template.HordeStartLoc'),
    C('start_max_dist', R, src='battleground_template.StartMaxDist'),
    C('player_skin_loot_id', I, null=True, src='battleground_template.PlayerSkinReflootId', note='loot_reference id'),
], pk=['battleground_template_id'], src='battleground_template')
T('battlemaster', 'version', [
    C('creature_id', I, fk='creature_template(entry)', src='battlemaster_entry.entry'),
    C('battleground_template_id', I, fk='battleground_template(id)', src='battlemaster_entry.bg_template'),
], pk=['creature_id'], src='battlemaster_entry')
T('battleground_event', 'set', [
    C('map_id', I, src='battleground_events.map'),
    C('event_1', I, src='battleground_events.event1'), C('event_2', I, src='battleground_events.event2'),
    C('description', X, null=True, src='battleground_events.description'),
], pk=['map_id', 'event_1', 'event_2', 'expansion_mask'], mask_after='event_2', src='battleground_events')
T('game_tele', 'version', [
    C('id', I, src='game_tele.id'), C('name', V(100), src='game_tele.name'),
    C('map_id', I, src='game_tele.map'),
    C('pos_x', R, src='game_tele.position_x'), C('pos_y', R, src='game_tele.position_y'), C('pos_z', R, src='game_tele.position_z'),
    C('orientation', R, src='game_tele.orientation'),
], pk=['id'], src='game_tele', doc='Ids collide between expansions (266/438): one version per expansion, no remap (no FK points here).')
T('game_weather', 'version', [
    C('zone_id', I, src='game_weather.zone'),
    C('season', V(8), check="season IN ('spring', 'summer', 'fall', 'winter')"),
    C('rain_chance', I, src=[f'game_weather.{s}_rain_chance' for s in ('spring', 'summer', 'fall', 'winter')]),
    C('snow_chance', I, src=[f'game_weather.{s}_snow_chance' for s in ('spring', 'summer', 'fall', 'winter')]),
    C('storm_chance', I, src=[f'game_weather.{s}_storm_chance' for s in ('spring', 'summer', 'fall', 'winter')]),
], pk=['zone_id', 'season'], src='game_weather (normalised per season, D9)')
T('taxi_shortcut', 'version', [
    C('path_id', I, src='taxi_shortcuts.pathid'),
    C('takeoff_node', I, src='taxi_shortcuts.takeoff'), C('landing_node', I, src='taxi_shortcuts.landing'),
    C('comment', X, null=True, src='taxi_shortcuts.comments'),
], pk=['path_id'], src='taxi_shortcuts')
T('transport', 'version', [
    C('gameobject_id', I, fk='gameobject_template(entry)', src='transports.entry'),
    C('name', X, null=True, src='transports.name'),
    C('period_ms', I, src='transports.period'),
], pk=['gameobject_id'], src='transports')

T('game_event', 'identity', [C('id', I, src='game_event.entry')], pk=['id'], src='game_event')
T('game_event_version', 'version', [
    C('game_event_id', I, fk='game_event(id)', src=['game_event.entry', 'game_event_time.entry']),
    C('schedule_type', I, src='game_event.schedule_type'),
    C('occurrence_min', I, src='game_event.occurence'), C('length_min', I, src='game_event.length'),
    C('holiday_id', I, src='game_event.holiday'),
    C('linked_to', I, src='game_event.linkedTo'),
    C('event_group', I, src='game_event.EventGroup'),
    C('start_time', V(19), null=True, src='game_event_time.start_time', note="'YYYY-MM-DD hh:mm:ss', NULL = no game_event_time row"),
    C('end_time', V(19), null=True, src='game_event_time.end_time'),
    C('description', X, null=True, src='game_event.description'),
], pk=['game_event_id'], src='game_event + game_event_time (D9)')
T('game_event_creature', 'set', [
    C('guid', I, fk='creature(guid)', src='game_event_creature.guid'),
    C('game_event_id', I, fk='game_event(id)', src='game_event_creature.event', note='abs(legacy)'),
    C('despawn', I, check='despawn IN (0, 1)', src='game_event_creature.event', note='1 = legacy negative event (despawn during event)'),
], pk=['guid', 'game_event_id', 'despawn'], src='game_event_creature')
T('game_event_gameobject', 'set', [
    C('guid', I, fk='gameobject(guid)', src='game_event_gameobject.guid'),
    C('game_event_id', I, fk='game_event(id)', src='game_event_gameobject.event', note='abs(legacy)'),
    C('despawn', I, check='despawn IN (0, 1)', src='game_event_gameobject.event'),
], pk=['guid', 'game_event_id', 'despawn'], src='game_event_gameobject')
T('game_event_creature_data', 'version', [
    C('guid', I, fk='creature(guid)', src='game_event_creature_data.guid'),
    C('game_event_id', I, fk='game_event(id)', src='game_event_creature_data.event'),
    C('creature_id', I, null=True, fk='creature_template(entry)', src='game_event_creature_data.entry_id'),
    C('display_id', I, src='game_event_creature_data.modelid'),
    C('equipment_id', I, null=True, fk='creature_equipment(id)', src='game_event_creature_data.equipment_id'),
    C('spell_start_id', I, null=True, fk='spell(id)', src='game_event_creature_data.spell_start'),
    C('spell_end_id', I, null=True, fk='spell(id)', src='game_event_creature_data.spell_end'),
    C('vendor_list_id', I, null=True, fk='vendor_list(id)', src='game_event_creature_data.vendor_id'),
], pk=['guid', 'game_event_id'], src='game_event_creature_data')
T('game_event_quest', 'set', [
    C('quest_id', I, fk='quest_template(entry)', src='game_event_quest.quest'),
    C('game_event_id', I, fk='game_event(id)', src='game_event_quest.event'),
], pk=['quest_id', 'game_event_id'], src='game_event_quest')
T('game_event_mail', 'version', [
    C('game_event_id', I, fk='game_event(id)', src='game_event_mail.event'),
    C('race_mask', B, src='game_event_mail.raceMask', note='semantic flags: bit = race id - 1, absent races dropped (D31 Q8); key column'),
    C('quest_id', I, src='game_event_mail.quest', note='0 = none (key column)'),
    C('mail_template_id', I, src='game_event_mail.mailTemplateId'),
    C('sender_creature_id', I, fk='creature_template(entry)', src='game_event_mail.senderEntry'),
], pk=['game_event_id', 'race_mask', 'quest_id'], src='game_event_mail')
