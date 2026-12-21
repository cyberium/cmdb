"""Module spells/ (D8, D18): spell (Pattern A) from spell_template + its server satellites
(spell_cone, spell_elixir, spell_threat, spell_facing folded in), spell_effect, reagents,
procs, areas, chains, groups, learning, pet auras, target positions, implicit targets."""
from __future__ import annotations

from collections import defaultdict

from .. import merge_entities as entities
from .. import merge_sets as sets
from ..normalize import same
from ..reader import ABSENT, EXPS

SP_MAP = {"category": "Category", "dispel": "Dispel", "mechanic": "Mechanic", "stances": "Stances", "stances_not": "StancesNot",
          "targets": "Targets", "target_creature_type": "TargetCreatureType", "requires_spell_focus": "RequiresSpellFocus",
          "caster_aura_state": "CasterAuraState", "target_aura_state": "TargetAuraState", "caster_aura_state_not": "CasterAuraStateNot",
          "target_aura_state_not": "TargetAuraStateNot", "caster_aura_spell": "CasterAuraSpell", "target_aura_spell": "TargetAuraSpell",
          "exclude_caster_aura_spell": "ExcludeCasterAuraSpell", "exclude_target_aura_spell": "ExcludeTargetAuraSpell",
          "casting_time_index": "CastingTimeIndex", "recovery_time": "RecoveryTime", "category_recovery_time": "CategoryRecoveryTime",
          "interrupt_flags": "InterruptFlags", "aura_interrupt_flags": "AuraInterruptFlags", "channel_interrupt_flags": "ChannelInterruptFlags",
          "proc_flags": "ProcFlags", "proc_chance": "ProcChance", "proc_charges": "ProcCharges", "max_level": "MaxLevel", "base_level": "BaseLevel",
          "spell_level": "SpellLevel", "duration_index": "DurationIndex", "power_type": "PowerType", "mana_cost": "ManaCost",
          "mana_cost_per_level": "ManaCostPerlevel", "mana_per_second": "ManaPerSecond", "mana_per_second_per_level": "ManaPerSecondPerLevel", "mana_cost_percentage": "ManaCostPercentage",
          "rune_cost_id": "RuneCostID", "range_index": "RangeIndex", "speed": "Speed", "stack_amount": "StackAmount", "totem_1": "Totem1",
          "totem_2": "Totem2", "totem_category_1": "TotemCategory1", "totem_category_2": "TotemCategory2", "equipped_item_class": "EquippedItemClass",
          "equipped_item_subclass_mask": "EquippedItemSubClassMask", "equipped_item_inventory_type_mask": "EquippedItemInventoryTypeMask",
          "spell_visual_1": "SpellVisual", "spell_visual_2": "SpellVisual2", "spell_icon_id": "SpellIconID", "spell_priority": "SpellPriority",
          "name": "SpellName", "rank_text": "Rank1", "start_recovery_category": "StartRecoveryCategory", "start_recovery_time": "StartRecoveryTime",
          "max_target_level": "MaxTargetLevel", "spell_family_name": "SpellFamilyName", "spell_family_flags_2": "SpellFamilyFlags2",
          "max_affected_targets": "MaxAffectedTargets", "dmg_class": "DmgClass", "prevention_type": "PreventionType", "area_id": "AreaId",
          "spell_difficulty_id": "SpellDifficultyId", "facing_caster_flags": "FacingCasterFlags"}
# columns of SP_MAP that are semantic flags (registry domains spell.<column>), converted after the raw copy
SP_FLAGS = ("stances", "stances_not", "targets", "target_creature_type", "interrupt_flags", "aura_interrupt_flags",
            "channel_interrupt_flags", "proc_flags")
EFF = [("effect", "Effect"), ("die_sides", "EffectDieSides"), ("base_dice", "EffectBaseDice"), ("real_points_per_level", "EffectRealPointsPerLevel"),
       ("base_points", "EffectBasePoints"), ("mechanic", "EffectMechanic"), ("implicit_target_a", "EffectImplicitTargetA"),
       ("implicit_target_b", "EffectImplicitTargetB"), ("radius_index", "EffectRadiusIndex"), ("apply_aura_name", "EffectApplyAuraName"),
       ("amplitude", "EffectAmplitude"), ("multiple_value", "EffectMultipleValue"), ("chain_target", "EffectChainTarget"),
       ("item_type", "EffectItemType"), ("misc_value", "EffectMiscValue"), ("misc_value_b", "EffectMiscValueB"),
       ("trigger_spell", "EffectTriggerSpell"), ("points_per_combo_point", "EffectPointsPerComboPoint"), ("dmg_multiplier", "DmgMultiplier"),
       ("bonus_coefficient", "EffectBonusCoefficient"), ("bonus_coefficient_from_ap", "EffectBonusCoefficientFromAP"),
       ("misc_serverside", "EffectMiscServerside"), ("dice_per_level", "EffectDicePerLevel")]
U64 = 0xFFFFFFFFFFFFFFFF


def u64(ctx, v, e) -> int:
    if isinstance(v, float):
        ctx.rule("R-CLAMP", e, 1, "SpellFamilyFlags >= 2^63 stored as REAL in the source cache (precision lost upstream)")
        v = int(v)
    return v & U64


def _effects(ctx, e, k, r, kids) -> None:
    """Effects 1..3 -> spell_effect (index 0..2, never compacted, D20); an all-default effect is not stored."""
    for i in (1, 2, 3):
        ev = {name: r[f"{s}{i}"] for name, s in EFF}
        for kk in range(3):
            ev[f"spell_class_mask_{kk}"] = r[f"EffectSpellClassMask{i}_{kk + 1}"]
        vals = [v for name, v in ev.items() if v is not ABSENT and name != "dmg_multiplier"]
        if not any(vals) and ev["dmg_multiplier"] in (0, 1):     # unused DBC slot (DmgMultiplier 0 or 1)
            ctx.rule("R-EMPTYSLOT", e, 1, "spell_template slot")
            continue
        it = ev["item_type"]
        if isinstance(it, float) or (isinstance(it, int) and it >= 1 << 63):
            ctx.rule("R-CLAMP", e, 1, "EffectItemType >= 2^63 (stored as REAL in the source cache): signed 64-bit two's complement")
            it = int(it) & U64
            ev["item_type"] = it - (1 << 64) if it >= 1 << 63 else it
        ev.update({"spell_id": k, "effect_index": i - 1})
        kids["spell_effect"][e].append(ev)


def _spells(ctx) -> None:
    n = ctx.norm
    attrs = ctx.flags.spell_attribute_columns()
    cols = sorted(set(SP_MAP.values()) | {"Id", "School", "SchoolMask", "SpellFamilyFlags"} | {legacy for _, legacy in attrs}
                  | {f"{s}{i}" for _, s in EFF for i in (1, 2, 3)} | {f"EffectSpellClassMask{i}_{k}" for i in (1, 2, 3) for k in (1, 2, 3)}
                  | {f"Reagent{i}" for i in range(1, 9)} | {f"ReagentCount{i}" for i in range(1, 9)})
    per = {}
    kids = defaultdict(lambda: {e: [] for e in EXPS})
    for e in EXPS:
        cone = {r["Id"]: r["ConeDegrees"] for r in ctx.src.fetch(e, "spell_cone", ["Id", "ConeDegrees"])}
        elix = {r["entry"]: r["mask"] for r in ctx.src.fetch(e, "spell_elixir", ["entry", "mask"])}
        thr = {r["entry"]: r for r in ctx.src.fetch(e, "spell_threat", ["entry", "Threat", "multiplier", "ap_bonus", "inverseEffectMask"])}
        facing = {r["entry"]: r["facingcasterflag"] for r in ctx.src.fetch(e, "spell_facing", ["entry", "facingcasterflag"])} if e == "v" else {}
        if e == "t":
            ctx.rule("R-UNREAD", e, ctx.src.count(e, "spell_facing"), "spell_facing")
        rows = {}
        for r in ctx.src.fetch(e, "spell.spell_template", cols):
            k = r["Id"]
            d = {"id": k}
            for t, s in SP_MAP.items():
                d[t] = r[s]
            if d["equipped_item_class"] == -1 and d["equipped_item_inventory_type_mask"] == 0 \
                    and d["equipped_item_subclass_mask"] == -1:     # any item: the mask is never read (R-SUBCLASS-ANY)
                ctx.rule("R-SUBCLASS-ANY", e, 1, "spell_template.EquippedItemSubClassMask")
                d["equipped_item_subclass_mask"] = 0
            d["rank_text"] = n.txt(d["rank_text"], e, "spell.Rank1")
            if r["School"] is not ABSENT:
                ctx.rule("R-SCHOOL", e, 1, "School -> SchoolMask")
            d["school_mask"] = ctx.flags.value("spell.school_mask", e, r)      # v: School id -> mask (registry)
            d["facing_caster_flags"] = ctx.flags.value("spell.facing_caster_flags", e,
                                                       {"facingcasterflag": facing.pop(k, 0)} if e == "v" else r)
            for tcol in SP_FLAGS:
                d[tcol] = ctx.flags.value(f"spell.{tcol}", e, r)
            ff = u64(ctx, r["SpellFamilyFlags"], e)
            d["spell_family_flags_0"], d["spell_family_flags_1"] = ff & 0xFFFFFFFF, ff >> 32
            for tcol, _ in attrs:
                d[tcol] = ctx.flags.value(f"spell.{tcol}", e, r)
            d["cone_degrees"] = cone.pop(k) if k in cone else None
            el = elix.pop(k, None)
            d["elixir_mask"] = None if el is None else ctx.flags.value("spell.elixir_mask", e, {"mask": el})
            t = thr.pop(k, None)
            d["threat_value"] = t["Threat"] if t else None
            d["threat_multiplier"] = t["multiplier"] if t else None
            d["threat_ap_bonus"] = t["ap_bonus"] if t else None
            d["threat_inverse_effect_mask"] = t["inverseEffectMask"] if t else None
            rows[k] = d
            _effects(ctx, e, k, r, kids)
            for i in range(1, 9):
                if not ctx.src.empty_slot(e, "spell.spell_template", r, (f"Reagent{i}", f"ReagentCount{i}")):
                    kids["spell_reagent"][e].append({"spell_id": k, "slot": i, "item_id": r[f"Reagent{i}"], "item_count": r[f"ReagentCount{i}"]})
        for name, left in (("spell_cone", cone), ("spell_elixir", elix), ("spell_threat", thr), ("spell_facing", facing)):
            if left:
                ctx.rule("R-ORPHAN-ROW", e, len(left), f"{name} for a spell absent from the spell DB")
        per[e] = rows
    entities.write(ctx, "spell", per, "id")
    for t, p in kids.items():
        sets.write(ctx, t, p)


def _proc(ctx, sp) -> None:
    """spell_proc_event: family_mask_<effect a/b/c>_<32-bit word 0..2>. v/t: SpellFamilyMask<effect> is 64-bit, split
    in words 0 / 1; w: SpellFamilyMask<word A/B/C><effect> (Spells/SpellMgr.cpp: effect i = fields A_i | B_i << 32, C_i)."""
    n = ctx.norm
    fl = ctx.flags
    m = {"spell_id": ("entry", sp), "school_mask": ("SchoolMask", fl.fn("spell_proc.school_mask")), "spell_family_name": ("SpellFamilyName", same),
         "proc_flags": ("procFlags", fl.fn("spell_proc.proc_flags")), "proc_ex": ("procEx", fl.fn("spell_proc.proc_ex")), "ppm_rate": ("ppmRate", same), "custom_chance": ("CustomChance", same),
         "cooldown": ("Cooldown", same)}
    m.update({f"_m{i}": (f"SpellFamilyMask{i}", same) for i in range(3)})
    m.update({f"_w{x}{k}": (f"SpellFamilyMask{'ABC'[k]}{'abc'.index(x)}", same) for x in "abc" for k in range(3)})
    per = n.rows("spell_proc_event", m)
    for e in EXPS:
        for d in per[e]:
            for j, x in enumerate("abc"):
                legacy = d.pop(f"_m{j}")
                for k in range(3):
                    w = d.pop(f"_w{x}{k}")
                    if w is ABSENT:
                        w = 0 if legacy is ABSENT else (u64(ctx, legacy, e) >> (32 * k)) & 0xFFFFFFFF if k < 2 else 0
                    d[f"family_mask_{x}_{k}"] = w
    sets.write(ctx, "spell_proc", per)
    sets.write(ctx, "spell_proc_item_enchant", n.rows("spell_proc_item_enchant", {"spell_id": ("entry", sp), "ppm_rate": ("ppmRate", same)}))


def _satellites(ctx) -> None:
    n = ctx.norm
    sp = n.need("spell", "spell satellite")
    _proc(ctx, sp)
    cols = ["spell_id", "area_id", "quest_start_id", "quest_start_active", "quest_end_id", "condition_id", "aura_spell_id", "race_mask",
            "gender", "autocast"]

    def race_mask(v, e, r):              # 0 -> NULL (R-NULL0), else semantic race mask (D31 Q8)
        return None if n.z(v, e, "spell_area.racemask") is None else ctx.flags.value("spell_area.race_mask", e, r)
    rows = sets.merge_rows(n.rows("spell_area", {
        "spell_id": ("spell", sp), "area_id": ("area", same),
        "quest_start_id": ("quest_start", n.opt("quest_template", "spell_area.quest_start")),
        "quest_start_active": ("quest_start_active", n.boolv("spell_area.quest_start_active")),
        "quest_end_id": ("quest_end", n.opt("quest_template", "spell_area.quest_end")),
        "condition_id": ("condition_id", n.condition("spell_area.condition_id")), "aura_spell_id": ("aura_spell", same),
        "race_mask": ("racemask", race_mask), "gender": ("gender", same), "autocast": ("autocast", n.boolv("spell_area.autocast"))}), cols, ctx.rule)
    rows.sort(key=lambda r: tuple(-1 if r[c] is None else r[c] for c in cols) + (r["expansion_mask"],))
    for i, r in enumerate(rows, 1):
        r["id"] = i
    ctx.out.insert("spell_area", rows)
    sets.write(ctx, "spell_chain", n.rows("spell_chain", {
        "spell_id": ("spell_id", sp), "prev_spell_id": ("prev_spell", n.opt("spell", "spell_chain.prev_spell")),
        "first_spell_id": ("first_spell", sp), "chain_rank": ("rank", same),
        "required_spell_id": ("req_spell", n.opt("spell", "spell_chain.req_spell"))}))
    sets.identity(ctx, "spell_group", "spell_group")
    sets.write(ctx, "spell_group_version", n.rows("spell_group", {
        "spell_group_id": ("Id", same), "stack_rule": ("Rule", same), "name": ("Name", n.ntext("spell_group.Name"))}))
    sets.write(ctx, "spell_group_spell", n.rows("spell_group_spell", {
        "spell_group_id": ("Id", n.need("spell_group", "spell_group_spell.Id")), "spell_id": ("SpellId", sp)}))
    sets.write(ctx, "spell_learn_spell", n.rows("spell_learn_spell", {
        "spell_id": ("entry", sp), "learned_spell_id": ("SpellID", sp), "active": ("Active", n.boolv("spell_learn_spell.Active"))}))
    w_idx = defaultdict(set)
    for r in ctx.src.fetch("w", "spell_pet_auras", ["spell", "pet", "aura", "effectId"]):
        w_idx[(r["spell"], r["pet"], r["aura"])].add(r["effectId"])

    def petidx(v, e, r):
        if v is not ABSENT:
            return v
        ks = w_idx.get((r["spell"], r["pet"], r["aura"]), set())
        ctx.rule("R-PETAURA", e, 1, "effect_index derived")
        return min(ks) if len(ks) == 1 else 0
    sets.write(ctx, "spell_pet_aura", n.rows("spell_pet_auras", {
        "spell_id": ("spell", sp), "effect_index": ("effectId", petidx), "pet_creature_id": ("pet", same), "aura_spell_id": ("aura", sp)}))
    sets.write(ctx, "spell_target_position", n.rows("spell_target_position", {
        "spell_id": ("id", sp), "map_id": ("target_map", same), "pos_x": ("target_position_x", same),
        "pos_y": ("target_position_y", same), "pos_z": ("target_position_z", same), "orientation": ("target_orientation", same)}))
    sets.write(ctx, "spell_implicit_target", n.rows("spell_script_target", {
        "spell_id": ("entry", sp), "target_type": ("type", same), "target_entry": ("targetEntry", same),
        "inverse_effect_mask": ("inverseEffectMask", same)}))


def build(ctx) -> None:
    _spells(ctx)
    _satellites(ctx)
