"""Frozen override bits of the Pattern A tables (finding F1 of the second critical review, D50): one stable number per overridable column.

BITS[table][column] = (mask_word, bit_index): word 1 = override_mask, word 2 = override_mask_2, bits 0..62 each, so at most
126 overridable columns per table. The DDL (schema/dsl.override_table), the contract rows of meta_override_column and the
override CHECKs are generated from this file, never from the order of the columns: inserting, moving or dropping a column of
the model changes no bit.

Append-only:
  * a new overridable column gets the next free bit of its table (word 1 first, then word 2); schema/build.py fails on a
    candidate column absent from BITS and prints the line to add;
  * a dropped column moves to RETIRED with its bit, which is never given again;
  * a bit used twice, a bit outside 0..62, a word other than 1 / 2 (more than 126 columns), or a BITS column that is not a
    candidate of the model makes schema/build.py fail.
Frozen on 16/12/2026 from the positional assignment in force (no bit changed).
"""

BITS = {
    'creature': {
        'creature_id': (1, 0), 'map_id': (1, 1), 'spawn_mask': (1, 2), 'phase_mask': (1, 3), 'pos_x': (1, 4),
        'pos_y': (1, 5), 'pos_z': (1, 6), 'orientation': (1, 7), 'respawn_min_sec': (1, 8), 'respawn_max_sec': (1, 9),
    },
    'creature_template': {
        'name': (1, 0), 'subname': (1, 1), 'icon_name': (1, 2), 'min_level': (1, 3), 'max_level': (1, 4),
        'faction': (1, 5), 'scale': (1, 6), 'family': (1, 7), 'creature_type': (1, 8), 'inhabit_flags': (1, 9),
        'regen_flags': (1, 10), 'racial_leader': (1, 11), 'npc_flags': (1, 12), 'unit_flags': (1, 13),
        'unit_flags_2': (1, 14), 'dynamic_flags': (1, 15), 'creature_flags': (1, 16), 'creature_type_flags': (1, 17),
        'static_flags_1': (1, 18), 'static_flags_2': (1, 19), 'static_flags_3': (1, 20), 'static_flags_4': (1, 21),
        'immunity_flags': (1, 22), 'speed_walk': (1, 23), 'speed_run': (1, 24), 'hover_height': (1, 25),
        'detection_range': (1, 26), 'call_for_help_range': (1, 27), 'pursuit_ms': (1, 28), 'leash_range': (1, 29),
        'unit_class': (1, 30), 'creature_rank': (1, 31), 'expansion': (1, 32), 'health_multiplier': (1, 33),
        'power_multiplier': (1, 34), 'damage_multiplier': (1, 35), 'damage_variance': (1, 36),
        'armor_multiplier': (1, 37), 'experience_multiplier': (1, 38), 'strength_multiplier': (1, 39),
        'agility_multiplier': (1, 40), 'stamina_multiplier': (1, 41), 'intellect_multiplier': (1, 42),
        'spirit_multiplier': (1, 43), 'melee_attack_time_ms': (1, 44), 'ranged_attack_time_ms': (1, 45),
        'damage_school': (1, 46), 'min_loot_gold': (1, 47), 'max_loot_gold': (1, 48), 'loot_id': (1, 49),
        'pickpocket_loot_id': (1, 50), 'skinning_loot_id': (1, 51), 'kill_credit_1': (1, 52),
        'kill_credit_2': (1, 53), 'mechanic_immune_mask': (1, 54), 'school_immune_mask': (1, 55),
        'pet_spell_data_id': (1, 56), 'trainer_type': (1, 57), 'trainer_spell_id': (1, 58), 'trainer_class': (1, 59),
        'trainer_race': (1, 60), 'gossip_menu_id': (1, 61), 'interaction_pause_ms': (1, 62),
        'corpse_decay_sec': (2, 0), 'string_id_1': (2, 1), 'string_id_2': (2, 2), 'equipment_id': (2, 3),
        'movement_info_id': (2, 4), 'vehicle_id': (2, 5), 'mount_display_id': (2, 6), 'stand_state': (2, 7),
        'sheath_state': (2, 8), 'emote_id': (2, 9), 'move_flags': (2, 10), 'pvp_flags': (2, 11), 'has_addon': (2, 12),
    },
    'gameobject': {
        'gameobject_id': (1, 0), 'map_id': (1, 1), 'spawn_mask': (1, 2), 'phase_mask': (1, 3), 'pos_x': (1, 4),
        'pos_y': (1, 5), 'pos_z': (1, 6), 'orientation': (1, 7), 'rotation_0': (1, 8), 'rotation_1': (1, 9),
        'rotation_2': (1, 10), 'rotation_3': (1, 11), 'respawn_min_sec': (1, 12), 'respawn_max_sec': (1, 13),
    },
    'gameobject_template': {
        'go_type': (1, 0), 'display_id': (1, 1), 'name': (1, 2), 'icon_name': (1, 3), 'opening_text': (1, 4),
        'closing_text': (1, 5), 'faction': (1, 6), 'go_flags': (1, 7), 'go_extra_flags': (1, 8), 'size': (1, 9),
        'min_money_loot': (1, 10), 'max_money_loot': (1, 11), 'lock_id': (1, 12), 'loot_id': (1, 13),
        'linked_trap_id': (1, 14), 'page_text_id': (1, 15), 'gossip_menu_id': (1, 16), 'custom_data_1': (1, 17),
        'string_id': (1, 18), 'auto_close_ms': (1, 19),
    },
    'item_template': {
        'item_class': (1, 0), 'item_subclass': (1, 1), 'sound_override_subclass': (1, 2), 'name': (1, 3),
        'display_id': (1, 4), 'quality': (1, 5), 'item_flags': (1, 6), 'item_flags_2': (1, 7),
        'item_extra_flags': (1, 8), 'buy_count': (1, 9), 'buy_price': (1, 10), 'sell_price': (1, 11),
        'inventory_type': (1, 12), 'class_mask': (1, 13), 'race_mask': (1, 14), 'item_level': (1, 15),
        'required_level': (1, 16), 'required_skill': (1, 17), 'required_skill_rank': (1, 18),
        'required_spell_id': (1, 19), 'required_honor_rank': (1, 20), 'required_city_rank': (1, 21),
        'required_reputation_faction': (1, 22), 'required_reputation_rank': (1, 23), 'max_count': (1, 24),
        'stackable': (1, 25), 'container_slots': (1, 26), 'stats_count': (1, 27),
        'scaling_stat_distribution': (1, 28), 'scaling_stat_value': (1, 29), 'armor': (1, 30), 'delay_ms': (1, 31),
        'ammo_type': (1, 32), 'ranged_mod_range': (1, 33), 'bonding': (1, 34), 'description': (1, 35),
        'page_text_id': (1, 36), 'language_id': (1, 37), 'page_material': (1, 38), 'start_quest_id': (1, 39),
        'lock_id': (1, 40), 'material': (1, 41), 'sheath': (1, 42), 'random_property': (1, 43),
        'random_suffix': (1, 44), 'block': (1, 45), 'item_set': (1, 46), 'max_durability': (1, 47),
        'area_id': (1, 48), 'map_id': (1, 49), 'bag_family': (1, 50), 'totem_category': (1, 51),
        'socket_bonus': (1, 52), 'gem_properties': (1, 53), 'required_disenchant_skill': (1, 54),
        'armor_damage_modifier': (1, 55), 'duration': (1, 56), 'item_limit_category': (1, 57), 'holiday_id': (1, 58),
        'disenchant_loot_id': (1, 59), 'food_type': (1, 60), 'min_money_loot': (1, 61), 'max_money_loot': (1, 62),
    },
    'quest_template': {
        'method': (1, 0), 'zone_or_sort': (1, 1), 'min_level': (1, 2), 'max_level': (1, 3), 'quest_level': (1, 4),
        'quest_type': (1, 5), 'class_mask': (1, 6), 'race_mask': (1, 7), 'required_skill': (1, 8),
        'required_skill_value': (1, 9), 'required_condition_id': (1, 10), 'rep_objective_faction': (1, 11),
        'rep_objective_value': (1, 12), 'required_min_rep_faction': (1, 13), 'required_min_rep_value': (1, 14),
        'required_max_rep_faction': (1, 15), 'required_max_rep_value': (1, 16), 'suggested_players': (1, 17),
        'limit_time_sec': (1, 18), 'quest_flags': (1, 19), 'quest_special_flags': (1, 20), 'prev_quest_id': (1, 21),
        'prev_quest_active': (1, 22), 'next_quest_id': (1, 23), 'next_quest_active': (1, 24),
        'exclusive_group': (1, 25), 'breadcrumb_for_quest_id': (1, 26), 'next_quest_in_chain': (1, 27),
        'src_item_id': (1, 28), 'src_item_count': (1, 29), 'src_spell_id': (1, 30), 'title': (1, 31),
        'details': (1, 32), 'objectives': (1, 33), 'offer_reward_text': (1, 34), 'request_items_text': (1, 35),
        'end_text': (1, 36), 'completed_text': (1, 37), 'char_title_id': (1, 38), 'players_slain': (1, 39),
        'bonus_talents': (1, 40), 'reward_xp_id': (1, 41), 'reward_or_required_money': (1, 42),
        'reward_money_max_level': (1, 43), 'reward_spell_id': (1, 44), 'reward_spell_cast_id': (1, 45),
        'reward_mail_template_id': (1, 46), 'reward_mail_delay_sec': (1, 47), 'reward_honor_addition': (1, 48),
        'reward_honor_multiplier': (1, 49), 'reward_honorable_kills': (1, 50), 'point_map_id': (1, 51),
        'point_x': (1, 52), 'point_y': (1, 53), 'point_opt': (1, 54),
    },
    'spell': {
        'school_mask': (1, 0), 'category': (1, 1), 'dispel': (1, 2), 'mechanic': (1, 3), 'attributes': (1, 4),
        'attributes_ex_1': (1, 5), 'attributes_ex_2': (1, 6), 'attributes_ex_3': (1, 7), 'attributes_ex_4': (1, 8),
        'attributes_ex_5': (1, 9), 'attributes_ex_6': (1, 10), 'attributes_ex_7': (1, 11),
        'attributes_server': (1, 12), 'stances': (1, 13), 'stances_not': (1, 14), 'targets': (1, 15),
        'target_creature_type': (1, 16), 'requires_spell_focus': (1, 17), 'facing_caster_flags': (1, 18),
        'caster_aura_state': (1, 19), 'target_aura_state': (1, 20), 'caster_aura_state_not': (1, 21),
        'target_aura_state_not': (1, 22), 'caster_aura_spell': (1, 23), 'target_aura_spell': (1, 24),
        'exclude_caster_aura_spell': (1, 25), 'exclude_target_aura_spell': (1, 26), 'casting_time_index': (1, 27),
        'recovery_time': (1, 28), 'category_recovery_time': (1, 29), 'interrupt_flags': (1, 30),
        'aura_interrupt_flags': (1, 31), 'channel_interrupt_flags': (1, 32), 'proc_flags': (1, 33),
        'proc_chance': (1, 34), 'proc_charges': (1, 35), 'max_level': (1, 36), 'base_level': (1, 37),
        'spell_level': (1, 38), 'duration_index': (1, 39), 'power_type': (1, 40), 'mana_cost': (1, 41),
        'mana_cost_per_level': (1, 42), 'mana_per_second': (1, 43), 'mana_cost_percentage': (1, 44),
        'rune_cost_id': (1, 45), 'range_index': (1, 46), 'speed': (1, 47), 'stack_amount': (1, 48),
        'totem_1': (1, 49), 'totem_2': (1, 50), 'totem_category_1': (1, 51), 'totem_category_2': (1, 52),
        'equipped_item_class': (1, 53), 'equipped_item_subclass_mask': (1, 54),
        'equipped_item_inventory_type_mask': (1, 55), 'spell_visual_1': (1, 56), 'spell_visual_2': (1, 57),
        'spell_icon_id': (1, 58), 'spell_priority': (1, 59), 'name': (1, 60), 'rank_text': (1, 61),
        'start_recovery_category': (1, 62), 'start_recovery_time': (2, 0), 'max_target_level': (2, 1),
        'spell_family_name': (2, 2), 'spell_family_flags_0': (2, 3), 'spell_family_flags_1': (2, 4),
        'spell_family_flags_2': (2, 5), 'max_affected_targets': (2, 6), 'dmg_class': (2, 7),
        'prevention_type': (2, 8), 'area_id': (2, 9), 'spell_difficulty_id': (2, 10), 'cone_degrees': (2, 11),
        'elixir_mask': (2, 12), 'threat_value': (2, 13), 'threat_multiplier': (2, 14), 'threat_ap_bonus': (2, 15),
        'threat_inverse_effect_mask': (2, 16), 'mana_per_second_per_level': (2, 17),
    },
}

# table -> {column: (mask_word, bit_index)} of dropped columns: their bits are never given again
RETIRED: dict = {}
