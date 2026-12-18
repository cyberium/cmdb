"""Spell flag domains (module spells/, D18): attributes, interrupts, procs, targets, facing, school.

Spell.dbc fields are retail client data: the bit positions are stable across 1.12 / 2.4.3 / 3.3.5a and
the three cores name them alike (the few naming differences are aliases, listed in the rows). A bit
the server reads is ``mapped``; a bit no core reads is ``client_only``: the client applies it from its
own Spell.dbc, cmdb keeps the server copy exact. A bit is ``-`` in an expansion whose core names
nothing there and whose data never sets it (e.g. AttributesEx4 bits 12..31 in 1.12).
The rows below were generated once from the cores and are static data since; tests check them.
"""
from .model import Field, domain

VTW = "vtw"
ST = "spell.spell_template"

_ATTRIBUTES = """
0   proc_failure_burns_charge                      0   0   0  mapped
1   uses_ranged_slot                               1   1   1  mapped
2   on_next_swing_no_damage                        2   2   2  mapped
3   do_not_log_immune_misses                       3   3   3  mapped       {v:NEED_EXOTIC_AMMO}
4   is_ability                                     4   4   4  mapped
5   is_tradeskill                                  5   5   5  mapped
6   passive                                        6   6   6  mapped
7   do_not_display                                 7   7   7  mapped
8   do_not_log                                     8   8   8  mapped
9   held_item_only                                 9   9   9  mapped
10  on_next_swing                                 10  10  10  mapped
11  wearer_casts_proc_trigger                     11  11  11  client_only
12  daytime_only                                  12  12  12  client_only
13  night_only                                    13  13  13  client_only
14  only_indoors                                  14  14  14  mapped
15  only_outdoors                                 15  15  15  mapped
16  not_shapeshift                                16  16  16  mapped
17  only_stealthed                                17  17  17  mapped
18  do_not_sheath                                 18  18  18  mapped
19  scales_with_creature_level                    19  19  19  mapped
20  cancels_auto_attack_combat                    20  20  20  mapped
21  no_active_defense                             21  21  21  mapped
22  track_target_in_cast_player_only              22  22  22  client_only
23  allow_cast_while_dead                         23  23  23  mapped
24  allow_while_mounted                           24  24  24  mapped
25  cooldown_on_event                             25  25  25  mapped
26  aura_is_debuff                                26  26  26  mapped
27  allow_while_sitting                           27  27  27  mapped
28  not_in_combat_only_peaceful                   28  28  28  mapped
29  no_immunities                                 29  29  29  mapped
30  heartbeat_resist                              30  30  30  mapped
31  no_aura_cancel                                31  31  31  mapped
"""
_ATTRIBUTESEX = """
0   dismiss_pet_first                              0   0   0  mapped
1   use_all_mana                                   1   1   1  mapped
2   is_channeled                                   2   2   2  mapped
3   no_redirection                                 3   3   3  mapped
4   no_skill_increase                              4   4   4  client_only
5   allow_while_stealthed                          5   5   5  mapped
6   is_self_channeled                              6   6   6  mapped
7   no_reflection                                  7   7   7  mapped
8   only_peaceful_targets                          8   8   8  mapped
9   initiates_combat_enables_auto_attack           9   9   9  mapped
10  no_threat                                     10  10  10  mapped
11  aura_unique                                   11  11  11  mapped
12  failure_breaks_stealth                        12  12  12  mapped
13  toggle_farsight                               13  13  13  mapped
14  track_target_in_channel                       14  14  14  mapped
15  immunity_purges_effect                        15  15  15  mapped
16  immunity_to_hostile_and_friendly_effects      16  16  16  mapped
17  no_autocast_ai                                17  17  17  mapped
18  prevents_anim                                 18  18  18  mapped
19  exclude_caster                                19  19  19  mapped
20  finishing_move_damage                         20  20  20  mapped
21  threat_only_on_miss                           21  21  21  mapped
22  finishing_move_duration                       22  22  22  mapped
23  ignore_owners_death                           23  23  23  mapped       {v:UNK23}
24  special_skillup                               24  24  24  client_only
25  aura_stays_after_combat                       25  25  25  mapped
26  require_all_targets                           26  26  26  mapped
27  discount_power_on_miss                        27  27  27  mapped
28  no_aura_icon                                  28  28  28  mapped
29  name_in_channel_bar                           29  29  29  client_only
30  combo_on_block                                30  30  30  client_only
31  cast_when_learned                             31  31  31  mapped
"""
_ATTRIBUTESEX2 = """
0   allow_dead_target                              0   0   0  mapped
1   no_shapeshift_ui                               1   1   1  client_only
2   ignore_line_of_sight                           2   2   2  mapped
3   allow_low_level_buff                           3   3   3  mapped
4   use_shapeshift_bar                             4   4   4  mapped
5   auto_repeat                                    5   5   5  mapped
6   cannot_cast_on_tapped                          6   6   6  mapped
7   do_not_report_spell_failure                    7   7   7  mapped
8   include_in_advanced_combat_log                 8   8   8  client_only
9   always_cast_as_unit                            9   9   9  client_only
10  special_taming_flag                           10  10  10  mapped
11  no_target_per_second_costs                    11  11  11  mapped
12  chain_from_caster                             12  12  12  mapped
13  enchant_own_item_only                         13  13  13  mapped
14  allow_while_invisible                         14  14  14  mapped
15  unk15                                         15  15  15  client_only
16  no_active_pets                                16  16  16  mapped
17  do_not_reset_combat_timers                    17  17  17  mapped
18  req_dead_pet                                  18  18  18  client_only
19  allow_while_not_shapeshifted                  19  19  19  mapped
20  initiate_combat_post_cast                     20  20  20  mapped
21  fail_on_all_targets_immune                    21  21  21  mapped
22  no_initial_threat                             22  22  22  mapped
23  proc_cooldown_on_failure                      23  23  23  mapped
24  item_cast_with_owner_skill                    24  24  24  client_only
25  dont_block_mana_regen                         25  25  25  mapped
26  no_school_immunities                          26  26  26  mapped
27  ignore_weaponskill                            27  27  27  client_only
28  not_an_action                                 28  28  28  mapped
29  cant_crit                                     29  29  29  mapped
30  active_threat                                 30  30  30  client_only
31  retain_item_cast                              31  31  31  mapped
"""
_ATTRIBUTESEX3 = """
0   pvp_enabling                                   0   0   0  mapped
1   no_proc_equip_requirement                      1   1   1  mapped
2   no_casting_bar_text                            2   2   2  client_only
3   completely_blocked                             3   3   3  mapped
4   no_res_timer                                   4   4   4  mapped
5   no_durability_loss                             5   5   5  mapped
6   no_avoidance                                   6   6   6  mapped
7   dot_stacking_rule                              7   7   7  mapped
8   only_on_player                                 8   8   8  mapped
9   not_a_proc                                     9   9   9  mapped
10  requires_main_hand_weapon                     10  10  10  mapped
11  only_battlegrounds                            11  11  11  mapped
12  only_on_ghosts                                12  12  12  mapped
13  hide_channel_bar                              13  13  13  client_only
14  hide_in_raid_filter                           14  14  14  client_only
15  normal_ranged_attack                          15  15  15  mapped
16  suppress_caster_procs                         16  16  16  mapped
17  suppress_target_procs                         17  17  17  mapped
18  always_hit                                    18  18  18  mapped
19  instant_target_procs                          19  19  19  client_only
20  allow_aura_while_dead                         20  20  20  mapped
21  only_proc_outdoors                            21  21  21  mapped
22  casting_cancels_autorepeat                    22  22  22  mapped
23  no_damage_history                             23  23  23  client_only
24  requires_offhand_weapon                       24  24  24  mapped
25  treat_as_periodic                             25  25  25  mapped
26  can_proc_from_procs                           26  26  26  mapped
27  only_proc_on_caster                           27  27  27  mapped
28  ignore_caster_and_target_restrictions         28  28  28  mapped
29  ignore_caster_modifiers                       29  29  29  mapped
30  do_not_display_range                          30  30  30  client_only
31  not_on_aoe_immune                             31  31  31  mapped
"""
_ATTRIBUTESEX4 = """
0   no_cast_log                                    0   0   0  client_only
1   class_trigger_only_on_target                   1   1   1  mapped
2   aura_expires_offline                           2   2   2  mapped
3   no_helpful_threat                              3   3   3  mapped
4   no_harmful_threat                              4   4   4  mapped
5   allow_client_targeting                         5   5   5  client_only
6   cannot_be_stolen                               6   6   6  mapped
7   allow_cast_while_casting                       7   7   7  mapped
8   ignore_damage_taken_modifiers                  8   8   8  mapped
9   combat_feedback_when_usable                    9   9   9  client_only
10  weapon_speed_cost_scaling                     10  10  10  mapped
11  no_partial_immunity                           11  11  11  mapped
12  aura_is_buff                                   -  12  12  mapped
13  do_not_log_caster                              -  13  13  client_only
14  reactive_damage_proc                           -  14  14  mapped
15  not_in_spellbook                               -  15  15  client_only
16  not_in_arena                                   -  16  16  mapped
17  ignore_default_arena_restrictions              -  17  17  mapped
18  bouncy_chain_missiles                          -  18  18  mapped
19  allow_proc_while_sitting                       -  19  19  mapped
20  aura_never_bounces                             -  20  20  mapped
21  allow_entering_arena                           -  21  21  mapped
22  proc_suppress_swing_anim                       -  22  22  client_only
23  suppress_weapon_procs                          -  23  23  mapped
24  auto_ranged_combat                             -  24  24  client_only
25  owner_power_scaling                            -  25  25  mapped
26  only_flying_areas                              -  26  26  mapped
27  force_display_castbar                          -  27  27  client_only
28  ignore_combat_timer                            -  28  28  client_only
29  unk29                                          -  29  29  client_only
30  unk30                                          -  30  30  client_only
31  unk31                                          -  31  31  client_only
"""
_ATTRIBUTESEX5 = """
0   allow_actions_during_channel                   -   0   0  mapped
1   no_reagent_cost_with_aura                      -   1   1  mapped
2   remove_entering_arena                          -   2   2  mapped
3   allow_while_stunned                            -   3   3  mapped
4   triggers_channeling                            -   4   4  client_only
5   limit_n                                        -   5   5  mapped
6   ignore_area_effect_pvp_check                   -   6   6  mapped
7   not_on_player                                  -   7   7  mapped
8   not_on_player_controlled_npc                   -   8   8  mapped
9   extra_initial_period                           -   9   9  mapped
10  do_not_display_duration                        -  10  10  mapped
11  implied_targeting                              -  11  11  mapped
12  melee_chain_targeting                          -  12  12  mapped
13  spell_haste_affects_periodic                   -  13  13  mapped
14  not_available_while_charmed                    -  14  14  mapped
15  treat_as_area_effect                           -  15  15  mapped
16  aura_affects_not_just_req_equipped_item        -  16  16  mapped
17  allow_while_fleeing                            -  17  17  mapped
18  allow_while_confused                           -  18  18  mapped
19  ai_doesnt_face_target                          -  19  19  mapped
20  do_not_attempt_a_pet_resummon_when_dismounting   -  20  20  client_only
21  ignore_target_requirements                     -  21  21  mapped
22  not_on_trivial                                 -  22  22  mapped
23  no_partial_resists                             -  23  23  mapped
24  ignore_caster_requirements                     -  24  24  mapped
25  always_line_of_sight                           -  25  25  mapped
26  always_aoe_line_of_sight                       -  26  26  client_only
27  no_caster_aura_icon                            -  27  27  client_only
28  no_target_aura_icon                            -  28  28  client_only
29  aura_unique_per_caster                         -  29  29  mapped
30  always_show_ground_texture                     -  30  30  client_only
31  add_melee_hit_rating                           -  31  31  mapped
"""
_ATTRIBUTESEX6 = """
0   no_cooldown_on_tooltip                         -   0   0  client_only
1   do_not_reset_cooldown_in_arena                 -   1   1  client_only
2   not_an_attack                                  -   2   2  mapped
3   can_assist_immune_pc                           -   3   3  mapped
4   ignore_for_mod_time_rate                       -   4   4  client_only  {t:IGNORE_FOR_MOD_TIME_RATE w:UNK4}
5   do_not_consume_resources                       -   5   5  mapped
6   floating_combat_text_on_cast                   -   6   6  client_only
7   aura_is_weapon_proc                            -   7   7  mapped
8   do_not_chain_to_crowd_controlled_targets       -   8   8  mapped
9   allow_on_charmed_targets                       -   9   9  client_only
10  no_aura_log                                    -  10  10  client_only
11  not_in_raid_instances                          -  11  11  mapped
12  allow_while_riding_vehicle                     -  12  12  mapped
13  ignore_phase_shift                             -  13  13  mapped
14  ai_primary_ranged_attack                       -  14  14  client_only
15  no_pushback                                    -  15  15  mapped
16  no_jump_pathing                                -  16  16  mapped
17  allow_equip_while_casting                      -  17  17  mapped
18  originate_from_controller                      -   -  18  mapped
19  delay_combat_timer_during_cast                 -   -  19  mapped
20  aura_icon_only_for_caster_limit_10             -   -  20  client_only
21  show_mechanic_as_combat_text                   -   -  21  client_only
22  absorb_cannot_be_ignore                        -   -  22  mapped
23  taps_immediately                               -   -  23  mapped
24  can_target_untargetable                        -   -  24  mapped
25  doesnt_reset_swing_timer_if_instant            -   -  25  mapped
26  vehicle_immunity_category                      -   -  26  client_only
27  ignore_healing_modifiers                       -   -  27  mapped
28  do_not_auto_select_target_which_initiates_combat   -   -  28  client_only
29  ignore_caster_damage_modifiers                 -   -  29  mapped
30  disable_tied_effect_points                     -   -  30  client_only
31  no_category_cooldown_mods                      -   -  31  mapped
"""
_ATTRIBUTESEX7 = """
0   unk0                                           -   -   0  client_only
1   no_target_duration_mods                        -   -   1  client_only
2   disable_aura_while_dead                        -   -   2  client_only
3   debug_spell                                    -   -   3  mapped
4   unk4                                           -   -   4  client_only
5   can_be_multicast                               -   -   5  mapped
6   dont_cause_spell_pushback                      -   -   6  mapped
7   prepare_for_vehicle_control_end                -   -   7  client_only
8   horde_specific_spell                           -   -   8  client_only
9   alliance_specific_spell                        -   -   9  client_only
10  dispel_removes_charges                         -   -  10  mapped
11  can_cause_interrupt                            -   -  11  mapped
12  can_cause_silence                              -   -  12  client_only
13  no_ui_non_interruptible                        -   -  13  client_only
14  recast_on_resummon                             -   -  14  mapped
15  reset_swing_timer_at_spell_start               -   -  15  mapped
16  only_in_spellbook_until_learned                -   -  16  client_only
17  do_not_log_pvp_kill                            -   -  17  mapped
18  attack_on_charge_to_unit                       -   -  18  mapped
19  report_spell_failure_to_unit_target            -   -  19  mapped
20  no_client_fail_while_stunned_fleeing_confused   -   -  20  client_only
21  retain_cooldown_through_load                   -   -  21  client_only
22  ignores_cold_weather_flying_requirement        -   -  22  mapped
23  no_attack_dodge                                -   -  23  mapped
24  no_attack_parry                                -   -  24  mapped
25  no_attack_miss                                 -   -  25  mapped
26  treat_as_npc_aoe                               -   -  26  mapped
27  bypass_no_resurrect_aura                       -   -  27  client_only
28  do_not_count_for_pvp_scoreboard                -   -  28  mapped
29  reflection_only_defends                        -   -  29  mapped
30  can_proc_from_suppressed_target_procs          -   -  30  mapped
31  always_cast_log                                -   -  31  mapped
"""
_ATTRIBUTESSERVERSIDE = """
0   prevent_invis                                  0   0   0  mapped
1   aoe_cap                                        1   1   1  mapped
2   ignore_evade                                   2   2   2  mapped
3   facing_back                                    3   3   3  mapped
"""
_INTERRUPTFLAGS = """
0   movement                                       0   0   0  mapped
1   damage_pushback                                1   1   1  mapped
2   stun                                           2   2   2  client_only
3   combat                                         3   3   3  mapped
4   damage_cancels                                 4   4   4  mapped
5   melee_combat                                   -   -   5  client_only
"""
_AURAINTERRUPTFLAGS = """
0   hostile_action                                 0   0   0  mapped
1   damage                                         1   1   1  mapped
2   action                                         2   2   2  mapped
3   moving                                         3   3   3  mapped
4   turning                                        4   4   4  mapped
5   anim_cancels                                   5   5   5  mapped
6   dismount                                       6   6   6  mapped
7   underwater_cancels                             7   7   7  mapped
8   abovewater_cancels                             8   8   8  mapped
9   sheathing_cancels                              9   9   9  client_only
10  interacting                                   10  10  10  mapped
11  looting                                       11  11  11  mapped
12  attacking                                     12  12  12  mapped
13  item_use                                      13  13  13  mapped
14  damage_channel_duration                       14  14  14  mapped
15  shapeshifting                                 15  15  15  mapped
16  action_late                                   16  16  16  mapped
17  mounting                                      17  17  17  mapped
18  standing_cancels                              18  18  18  mapped
19  leave_world                                   19  19  19  mapped
20  stealth_invis_cancels                         20  20  20  mapped
21  invulnerability_buff_cancels                  21  21  21  mapped
22  enter_world                                   22  22  22  mapped
23  pvp_active_cancels                            23  23  23  mapped
24  non_periodic_damage                           24  24  24  mapped
25  landing_cancels                                -   -  25  mapped
26  release_cancels                                -   -  26  mapped
27  damage_cancels_script                          -   -  27  client_only
28  entering_combat_cancels                        -   -  28  mapped
29  login_cancels                                  -   -  29  mapped
30  summon_cancels                                 -   -  30  mapped
31  leaving_combat_cancels                         -   -  31  mapped
"""
_PROCFLAGS = """
0   heartbeat                                      0   0   0  mapped
1   kill                                           1   1   1  mapped
2   deal_melee_swing                               2   2   2  mapped
3   take_melee_swing                               3   3   3  mapped
4   deal_melee_ability                             4   4   4  mapped
5   take_melee_ability                             5   5   5  mapped
6   deal_ranged_attack                             6   6   6  mapped
7   take_ranged_attack                             7   7   7  mapped
8   deal_ranged_ability                            8   8   8  mapped
9   take_ranged_ability                            9   9   9  mapped
10  deal_helpful_ability                          10  10  10  mapped
11  take_helpful_ability                          11  11  11  mapped
12  deal_harmful_ability                          12  12  12  mapped
13  take_harmful_ability                          13  13  13  mapped
14  deal_helpful_spell                            14  14  14  mapped
15  take_helpful_spell                            15  15  15  mapped
16  deal_harmful_spell                            16  16  16  mapped
17  take_harmful_spell                            17  17  17  mapped
18  deal_harmful_periodic                         18  18  18  mapped
19  take_harmful_periodic                         19  19  19  mapped
20  take_any_damage                               20  20  20  mapped
21  on_trap_activation                            21  21  21  mapped
22  main_hand_weapon_swing                        22  22  22  mapped
23  off_hand_weapon_swing                         23  23  23  mapped
24  death                                          -  24  24  mapped
"""
_TARGETS = """
0   unused1                                        0   0   0  client_only  Spell.dbc bit 0x1 (TARGET_FLAG_UNUSED1, "can be set dynamically"): no spell sets it, no core reads it from the DBC; kept exact
1   unit                                           1   1   1  mapped
2   unit_raid                                      2   2   2  client_only
3   unit_party                                     3   3   3  client_only
4   item                                           4   4   4  mapped
5   source_location                                5   5   5  mapped
6   dest_location                                  6   6   6  mapped
7   unit_enemy                                     7   7   7  mapped
8   unit_ally                                      8   8   8  mapped
9   corpse_enemy                                   9   9   9  mapped
10  unit_dead                                     10  10  10  mapped
11  gameobject                                    11  11  11  mapped
12  trade_item                                    12  12  12  mapped
13  string                                        13  13  13  mapped
14  locked                                        14  14  14  mapped
15  corpse_ally                                   15  15  15  mapped
16  unit_minipet                                  16  16  16  mapped
17  glyph                                          -   -  17  client_only
18  unk3                                           -   -  18  client_only
19  visual_chain                                   -   -  19  mapped
"""
_PROCEX = """
0   normal_hit                                     0   0   0  mapped
1   critical_hit                                   1   1   1  mapped
2   miss                                           2   2   2  mapped
3   resist                                         3   3   3  mapped
4   dodge                                          4   4   4  mapped
5   parry                                          5   5   5  mapped
6   block                                          6   6   6  mapped
7   evade                                          7   7   7  mapped
8   immune                                         8   8   8  mapped
9   deflect                                        9   9   9  mapped
10  absorb                                        10  10  10  mapped
11  reflect                                       11  11  11  mapped
12  interrupt                                     12  12  12  client_only
13  full_block                                     -   -  13  mapped       Full block (WotLK core enumerator, not read yet; makes procEx non-zero)
32  reserved1                                     13  13   -  mapped       Reserved in the 1.12 / 2.4.3 cores (WotLK full_block): no meaning, but makes procEx non-zero (see notes)
14  reserved2                                     14  14  14  mapped       Reserved: no meaning, but makes procEx non-zero (see notes)
15  reserved3                                     15  15  15  mapped       Reserved: no meaning, but makes procEx non-zero (see notes)
16  ex_trigger_on_no_damage                       16  16  16  mapped
17  ex_one_time_trigger                           17  17  17  client_only
18  periodic_positive                             18  18  18  mapped
19  cast_end                                      19  19  19  mapped
20  magnet                                        20  20  20  mapped
25  internal_hot                                  25  25  25  mapped
"""


def _attr(column: str, enum: str, prefix: str, rows: str, exps: str = VTW, name: str | None = None):
    return domain(name or f"spell.{column}", fields={e: [Field(ST, LEGACY[column])] for e in exps},
                  enums={e: (enum,) for e in exps}, prefix=prefix,
                  client="Spell.dbc field: not sent, the client reads its own DBC; server copy = DBC + cmangos_fixes",
                  rows=rows)


LEGACY = {"attributes": "Attributes", "attributes_ex_1": "AttributesEx", "attributes_ex_2": "AttributesEx2",
          "attributes_ex_3": "AttributesEx3", "attributes_ex_4": "AttributesEx4", "attributes_ex_5": "AttributesEx5",
          "attributes_ex_6": "AttributesEx6", "attributes_ex_7": "AttributesEx7"}
ATTRIBUTES = [
    _attr("attributes", "SpellAttributes", "SPELL_ATTR_", _ATTRIBUTES),
    _attr("attributes_ex_1", "SpellAttributesEx", "SPELL_ATTR_EX_", _ATTRIBUTESEX),
    _attr("attributes_ex_2", "SpellAttributesEx2", "SPELL_ATTR_EX2_", _ATTRIBUTESEX2),
    _attr("attributes_ex_3", "SpellAttributesEx3", "SPELL_ATTR_EX3_", _ATTRIBUTESEX3),
    _attr("attributes_ex_4", "SpellAttributesEx4", "SPELL_ATTR_EX4_", _ATTRIBUTESEX4),
    _attr("attributes_ex_5", "SpellAttributesEx5", "SPELL_ATTR_EX5_", _ATTRIBUTESEX5, exps="tw"),
    _attr("attributes_ex_6", "SpellAttributesEx6", "SPELL_ATTR_EX6_", _ATTRIBUTESEX6, exps="tw"),
    _attr("attributes_ex_7", "SpellAttributesEx7", "SPELL_ATTR_EX7_", _ATTRIBUTESEX7, exps="w"),
]
ATTRIBUTES_SERVER = domain("spell.attributes_server", fields={e: [Field(ST, "AttributesServerside")] for e in VTW},
                           enums={e: ("SpellAttributesServerside",) for e in VTW}, prefix="SPELL_ATTR_SS_",
                           client="server only (cmangos AttributesServerside, from cmangos_fixes)", rows=_ATTRIBUTESSERVERSIDE)
INTERRUPT_FLAGS = domain("spell.interrupt_flags", fields={e: [Field(ST, "InterruptFlags")] for e in VTW},
                         enums={e: ("SpellInterruptFlags",) for e in VTW}, prefix="SPELL_INTERRUPT_FLAG_",
                         client="Spell.dbc field (client reads its own DBC)", rows=_INTERRUPTFLAGS)
AURA_INTERRUPT_FLAGS = domain("spell.aura_interrupt_flags", fields={e: [Field(ST, "AuraInterruptFlags")] for e in VTW},
                              enums={e: ("SpellAuraInterruptFlags",) for e in VTW}, prefix="AURA_INTERRUPT_FLAG_",
                              client="Spell.dbc field (client reads its own DBC)", rows=_AURAINTERRUPTFLAGS)
CHANNEL_INTERRUPT_FLAGS = domain("spell.channel_interrupt_flags", fields={e: [Field(ST, "ChannelInterruptFlags")] for e in VTW},
                                 enums={e: ("SpellAuraInterruptFlags",) for e in VTW}, prefix="AURA_INTERRUPT_FLAG_",
                                 client="Spell.dbc field (client reads its own DBC); same enum as aura_interrupt_flags",
                                 rows=_AURAINTERRUPTFLAGS)
PROC_FLAGS = domain("spell.proc_flags", fields={e: [Field(ST, "ProcFlags")] for e in VTW},
                    enums={e: ("ProcFlags",) for e in VTW}, prefix="PROC_FLAG_",
                    client="Spell.dbc field; the 1.12 values follow the cmangos convention shared with 2.x (same enum)",
                    rows=_PROCFLAGS)
SPELL_PROC_FLAGS = domain("spell_proc.proc_flags", fields={e: [Field("spell_proc_event", "procFlags")] for e in VTW},
                          enums={e: ("ProcFlags",) for e in VTW}, prefix="PROC_FLAG_",
                          client="server only (spell_proc_event overrides the DBC proc flags; 0 everywhere in the data)",
                          rows=_PROCFLAGS)
PROC_EX = domain("spell_proc.proc_ex", fields={e: [Field("spell_proc_event", "procEx")] for e in VTW},
                 enums={e: ("ProcFlagsEx",) for e in VTW}, prefix="PROC_EX_", client="server only (cmangos ProcFlagsEx)",
                 notes="Every bit is stored: SpellMgr::IsSpellProcEventCanTriggeredBy tests the whole value "
                       "(`procEvent_procEx == PROC_EX_NONE`: default normal / critical hit), so a value holding only a "
                       "reserved or unnamed bit behaves differently from 0 (explicit branch, that bit matches no event).",
                 rows=_PROCEX + "\n".join(f"{b}  unnamed_{b}  {b}  {b}  {b}  mapped  Bit {1 << b:#x}: no enumerator in any core; "
                                          f"makes procEx non-zero (see notes) {{-}}" for b in (*range(21, 25), *range(26, 32))))
TARGETS = domain("spell.targets", fields={e: [Field(ST, "Targets")] for e in VTW},
                 enums={e: ("SpellCastTargetFlags",) for e in VTW}, prefix="TARGET_FLAG_",
                 client="Spell.dbc field (client reads its own DBC); same bits as the SpellCastTargets packet flags",
                 rows=_TARGETS)
# FacingCasterFlags: Spell.dbc from 2.0 on; 1.12 has no such field, cmangos-classic reads table spell_facing.
FACING_CASTER_FLAGS = domain(
    "spell.facing_caster_flags",
    fields={"v": [Field("spell_facing", "facingcasterflag")], "t": [Field(ST, "FacingCasterFlags")],
            "w": [Field(ST, "FacingCasterFlags")]},
    enums={e: ("SpellFacingFlags",) for e in VTW}, prefix="SPELL_FACING_FLAG_",
    client="t/w: Spell.dbc field; v: cmangos table spell_facing (values copied from the 2.x DBC)", rows="""
0  infront  0  0  0  mapped       Caster must face the target
1  bit_1    1  1  1  client_only  Unknown DBC bit, read by no core {-}
2  bit_2    2  2  2  client_only  Unknown DBC bit, read by no core {-}
3  bit_3    3  3  3  client_only  Unknown DBC bit, read by no core {-}
""")
# SchoolMask: 1.12 Spell.dbc has School (one id, 0 = physical); 2.x+ SchoolMask (bit = school id).
_SCHOOLS = "physical holy fire nature frost shadow arcane".split()
SCHOOL_MASK = domain(
    "spell.school_mask",
    fields={"v": [Field(ST, "School", kind="enum0")], "t": [Field(ST, "SchoolMask")], "w": [Field(ST, "SchoolMask")]},
    enums={"v": ("SpellSchools",), "t": ("SpellSchoolMask",), "w": ("SpellSchoolMask",)}, prefix="SPELL_SCHOOL_MASK_",
    client="Spell.dbc: v School id (R-SCHOOL: 1 << School), t/w SchoolMask",
    rows="\n".join(f"{b} {n} {b} {b} {b} mapped School {n} "
                   f"{{v:SPELL_SCHOOL_{'NORMAL' if b == 0 else n.upper()} tw:{'NORMAL' if b == 0 else n.upper()}}}"
                   for b, n in enumerate(_SCHOOLS)))
SPELL_PROC_SCHOOL_MASK = domain(
    "spell_proc.school_mask", fields={e: [Field("spell_proc_event", "SchoolMask")] for e in VTW},
    enums={e: ("SpellSchoolMask",) for e in VTW}, prefix="SPELL_SCHOOL_MASK_", client="server only",
    rows="\n".join(f"{b} {n} {b} {b} {b} mapped School {n} {{{'NORMAL' if b == 0 else n.upper()}}}" for b, n in enumerate(_SCHOOLS)))

DOMAINS = [*ATTRIBUTES, ATTRIBUTES_SERVER, INTERRUPT_FLAGS, AURA_INTERRUPT_FLAGS, CHANNEL_INTERRUPT_FLAGS, PROC_FLAGS,
           SPELL_PROC_FLAGS, PROC_EX, TARGETS, FACING_CASTER_FLAGS, SCHOOL_MASK, SPELL_PROC_SCHOOL_MASK]
