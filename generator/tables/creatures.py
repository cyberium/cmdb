"""Creature templates (Pattern A) and their satellites.

creature_template_addon is folded into creature_template (R-ADDON0); the flat arrays
(models, resistances, difficulties, quest items, action bars) become child tables;
vendor / trainer list links are handed to vendors.py (ctx.list_links).
CLS (Step 3) plugs in here: the class-level stats and the multipliers of the CLS
socle replace creature_template_classlevelstats before the merge. The pre-CLS columns
and *OLD go to the archive legacy_creature_stats (D42, never read by a core);
creature_cls_override is left empty (corrections are the user's, after tools/cls_check.py).
"""
from __future__ import annotations

from collections import defaultdict

from .. import merge_entities as entities
from .. import merge_sets as sets
from ..normalize import same
from ..reader import ABSENT, EXPS

CT_MAP = {
    "name": "Name", "subname": "SubName", "icon_name": "IconName", "min_level": "MinLevel", "max_level": "MaxLevel", "faction": "Faction",
    "scale": "Scale", "family": "Family", "creature_type": "CreatureType", "racial_leader": "RacialLeader",
    "speed_walk": "SpeedWalk", "speed_run": "SpeedRun", "hover_height": "HoverHeight", "detection_range": "Detection",
    "call_for_help_range": "CallForHelp", "pursuit_ms": "Pursuit", "leash_range": "Leash", "unit_class": "UnitClass",
    "creature_rank": "Rank", "expansion": "Expansion", "health_multiplier": "HealthMultiplier", "power_multiplier": "PowerMultiplier",
    "damage_multiplier": "DamageMultiplier", "damage_variance": "DamageVariance", "armor_multiplier": "ArmorMultiplier",
    "experience_multiplier": "ExperienceMultiplier", "strength_multiplier": "StrengthMultiplier", "agility_multiplier": "AgilityMultiplier",
    "stamina_multiplier": "StaminaMultiplier", "intellect_multiplier": "IntellectMultiplier", "spirit_multiplier": "SpiritMultiplier",
    "melee_attack_time_ms": "MeleeBaseAttackTime", "ranged_attack_time_ms": "RangedBaseAttackTime", "damage_school": "DamageSchool",
    "min_loot_gold": "MinLootGold", "max_loot_gold": "MaxLootGold", "loot_id": "LootId", "pickpocket_loot_id": "PickpocketLootId",
    "skinning_loot_id": "SkinningLootId", "kill_credit_1": "KillCredit1", "kill_credit_2": "KillCredit2",
    "pet_spell_data_id": "PetSpellDataId",
    "trainer_type": "TrainerType", "trainer_spell_id": "TrainerSpell", "trainer_class": "TrainerClass", "trainer_race": "TrainerRace",
    "gossip_menu_id": "GossipMenuId", "interaction_pause_ms": "InteractionPauseTimer", "corpse_decay_sec": "CorpseDecay",
    "string_id_1": "StringId1", "string_id_2": "StringId2", "equipment_id": "EquipmentTemplateId",
    "movement_info_id": "MovementTemplateId", "vehicle_id": "VehicleTemplateId",
}
CT_FLAGS = ["npc_flags", "unit_flags", "unit_flags_2", "dynamic_flags", "creature_flags", "creature_type_flags",
            "static_flags_1", "static_flags_2", "static_flags_3", "static_flags_4", "inhabit_flags", "regen_flags",
            "mechanic_immune_mask", "school_immune_mask", "immunity_flags"]
ADDON = {"mount_display_id": "mount", "stand_state": "stand_state", "sheath_state": "sheath_state", "emote_id": "emote"}
ADDON_FLAGS = {"move_flags": "moveflags", "pvp_flags": "pvp_flags"}     # semantic flags (pvp_flags: + UnitFlags 0x1000 in v/t)
SCHOOLS = ("Holy", "Fire", "Nature", "Frost", "Shadow", "Arcane")
# D42: pre-CLS columns and *OLD of creature_template -> legacy_creature_stats (archive, same values, snake_case names)
LEGACY_STATS = {
    "min_level_health": "MinLevelHealth", "max_level_health": "MaxLevelHealth", "min_level_mana": "MinLevelMana",
    "max_level_mana": "MaxLevelMana", "min_melee_dmg": "MinMeleeDmg", "max_melee_dmg": "MaxMeleeDmg",
    "min_ranged_dmg": "MinRangedDmg", "max_ranged_dmg": "MaxRangedDmg", "armor": "Armor",
    "melee_attack_power": "MeleeAttackPower", "ranged_attack_power": "RangedAttackPower",
    "damage_multiplier_old": "DamageMultiplierOLD", "damage_variance_old": "DamageVarianceOLD",
}
SRC_COLS = sorted(set(CT_MAP.values())
                  | {"Entry", "Civilian", "NpcFlags", "UnitFlags", "UnitFlags2", "DynamicFlags", "ExtraFlags", "CreatureTypeFlags",
                     "StaticFlags1", "StaticFlags2", "StaticFlags3", "StaticFlags4", "InhabitType", "RegenerateStats",
                     "MechanicImmuneMask", "SchoolImmuneMask", "ImmunityFlags",
                     "CharmedSpellList", "VendorTemplateId", "TrainerTemplateId", "HeroicEntry",
                     "DifficultyEntry1", "DifficultyEntry2", "DifficultyEntry3"}
                  | {f"DisplayId{i}" for i in range(1, 5)} | {f"DisplayIdProbability{i}" for i in range(1, 5)}
                  | {f"Resistance{s}" for s in SCHOOLS} | {f"QuestItem{i}" for i in range(1, 7)})


def _action(ctx, creature, bar, set_id, slot, spell, e):
    """One action bar slot: spell 2 is the melee attack, other spells must exist in e."""
    if spell == 2:
        ctx.rule("R-ACTION-ATTACK", e, 1, "creature_action_spell")
        return {"creature_id": creature, "bar_kind": bar, "set_id": set_id, "slot": slot, "action_type": "attack", "spell_id": None}
    if spell not in ctx.keys["spell"][e]:
        ctx.rule("R-ORPHAN-ROW", e, 1, f"creature_action_spell {bar}")
        return None
    return {"creature_id": creature, "bar_kind": bar, "set_id": set_id, "slot": slot, "action_type": "spell", "spell_id": spell}


def _template_row(ctx, e, r, addon, kids) -> dict:
    """cmdb creature_template row of one source row; its child rows go to `kids`."""
    n, keys, rule = ctx.norm, ctx.keys, ctx.rule
    k = r["Entry"]
    d = {"entry": k}
    for t, s in CT_MAP.items():
        d[t] = r[s]
    d["racial_leader"] = n.boolv("creature_template.RacialLeader", positive=False)(d["racial_leader"], e, r)
    d["subname"] = n.txt(d["subname"], e, "creature_template.SubName")
    d["icon_name"] = n.txt(d["icon_name"], e, "creature_template.IconName")
    for t in ("loot_id", "pickpocket_loot_id", "skinning_loot_id", "trainer_spell_id"):
        d[t] = n.z(d[t], e, f"creature_template.{t}")
    for t in ("kill_credit_1", "kill_credit_2"):
        d[t] = n.ref(d[t], "creature_template", e, f"creature_template.{t}")
    d["gossip_menu_id"] = n.ref(d["gossip_menu_id"], "gossip_menu", e, "creature_template.GossipMenuId")
    for t in ("string_id_1", "string_id_2"):
        d[t] = n.ref(d[t], "string_id", e, f"creature_template.{t}")
    d["equipment_id"] = n.equip(d["equipment_id"], e, "creature_template.EquipmentTemplateId")
    for f in CT_FLAGS:
        d[f] = ctx.flags.value(f"creature_template.{f}", e, r)
    a = addon.get(k)
    legacy = dict(r)                       # template + addon legacy columns, for the flag registry
    if a:
        for t, s in ADDON.items():
            d[t] = a[s]
        legacy.update({s: a[s] for s in ADDON_FLAGS.values()})
        for sp in (a["auras"] or "").split():
            if int(sp) in keys["spell"][e]:
                kids["creature_template_aura"][e].append({"creature_id": k, "spell_id": int(sp)})
            else:
                rule("R-ORPHAN-ROW", e, 1, "creature_template_addon.auras")
    else:
        for t, s in ADDON.items():
            d[t] = 0 if s in ctx.src.cols(e, "creature_template_addon") else ABSENT
        legacy.update({s: 0 if s in ctx.src.cols(e, "creature_template_addon") else ABSENT for s in ADDON_FLAGS.values()})
        rule("R-ADDON0", e, 1, "no addon row")
    d["has_addon"] = 1 if a else 0                     # absent row != row at zero (sheath, difficulty inheritance)
    for t in ADDON_FLAGS:
        d[t] = ctx.flags.value(f"creature_template.{t}", e, legacy)
    empty = ctx.src.empty_slot
    for i in range(1, 5):
        di, p = r[f"DisplayId{i}"], r[f"DisplayIdProbability{i}"]
        if not empty(e, "creature_template", r, (f"DisplayId{i}", f"DisplayIdProbability{i}")):
            kids["creature_model"][e].append({"creature_id": k, "slot": i, "display_id": di, "probability": p})
    for i, s in enumerate(SCHOOLS, 1):
        if not empty(e, "creature_template", r, (f"Resistance{s}",)):
            kids["creature_resistance"][e].append({"creature_id": k, "school": i, "resistance": r[f"Resistance{s}"]})
    diffs = [(1, "HeroicEntry")] if r["HeroicEntry"] is not ABSENT else []
    diffs += [(i, f"DifficultyEntry{i}") for i in (1, 2, 3) if r[f"DifficultyEntry{i}"] is not ABSENT]
    for i, col in diffs:
        de = r[col]
        if not empty(e, "creature_template", r, (col,)):
            if de in keys["creature_template"][e]:
                kids["creature_difficulty"][e].append({"creature_id": k, "difficulty": i, "difficulty_entry": de})
            else:
                rule("R-ORPHAN-ROW", e, 1, "creature_template.DifficultyEntry")
    for i in range(1, 7):
        qi = r[f"QuestItem{i}"]
        if qi is not ABSENT and not empty(e, "creature_template", r, (f"QuestItem{i}",)):
            if qi in keys["item_template"][e]:
                kids["creature_quest_item"][e].append({"creature_id": k, "slot": i, "item_id": qi})
            else:
                rule("R-ORPHAN-ROW", e, 1, "creature_template.QuestItem")
    for col, lst, key in (("VendorTemplateId", "creature_vendor_list", "vendor_list"),
                          ("TrainerTemplateId", "creature_trainer_list", "trainer_list")):
        v = r[col]
        if v:
            if v in keys[key][e]:
                kids[lst][e].append({"creature_id": k, f"{key}_id": v})
            else:
                rule("R-ORPHAN-REF", e, 1, f"creature_template.{col}")
    cl = r["CharmedSpellList"]
    if cl:
        for s in ctx.src.fetch(e, "creature_spell_list", ["Position", "SpellId"], f"WHERE Id = {int(cl)}"):
            kids["creature_action_spell"][e].append(_action(ctx, k, "charmed", 0, s["Position"], s["SpellId"], e))
    return d


def build_templates(ctx) -> None:
    per = {}
    kids = defaultdict(lambda: {e: [] for e in EXPS})
    for e in EXPS:
        addon = {r["entry"]: r for r in ctx.src.fetch(e, "creature_template_addon", ["entry", *ADDON.values(), *ADDON_FLAGS.values(), "auras"])}
        per[e] = {r["Entry"]: _template_row(ctx, e, r, addon, kids) for r in ctx.src.fetch(e, "creature_template", SRC_COLS)}
    for e in EXPS:
        for r in ctx.src.fetch(e, "creature_template_spells", ["entry", "setId"] + [f"spell{i}" for i in range(1, 11)]):
            if r["entry"] not in ctx.keys["creature_template"][e]:
                ctx.rule("R-ORPHAN-ROW", e, 1, "creature_template_spells.entry")
                continue
            for i in range(1, 11):
                if not ctx.src.empty_slot(e, "creature_template_spells", r, (f"spell{i}",)):
                    kids["creature_action_spell"][e].append(_action(ctx, r["entry"], "template", r["setId"], i, r[f"spell{i}"], e))
    entities.write(ctx, "creature_template", per, "entry")
    for t, p in kids.items():
        p = {e: [x for x in p[e] if x is not None] for e in EXPS}
        if t in ("creature_vendor_list", "creature_trainer_list"):
            ctx.list_links[t] = p
            continue
        sets.write(ctx, t, p)


def build_misc(ctx) -> None:
    n = ctx.norm
    sets.write(ctx, "creature_immunity", n.rows("creature_immunities", {
        "creature_id": ("Entry", n.need("creature_template", "creature_immunities.Entry")),
        "set_id": ("SetId", same), "immunity_type": ("Type", same), "immunity_value": ("Value", same)}))
    sets.write(ctx, "creature_onkill_reputation", n.rows("creature_onkill_reputation", {
        "creature_id": ("creature_id", n.need("creature_template", "creature_onkill_reputation")),
        "faction_id_1": ("RewOnKillRepFaction1", n.nullz("onkill.faction")), "max_standing_1": ("MaxStanding1", same),
        "is_team_award_1": ("IsTeamAward1", n.boolv("IsTeamAward1")), "value_1": ("RewOnKillRepValue1", same),
        "faction_id_2": ("RewOnKillRepFaction2", n.nullz("onkill.faction")), "max_standing_2": ("MaxStanding2", same),
        "is_team_award_2": ("IsTeamAward2", n.boolv("IsTeamAward2")), "value_2": ("RewOnKillRepValue2", same),
        "team_dependent": ("TeamDependent", n.boolv("TeamDependent", positive=False))}))
    m = {"unit_class": ("Class", same), "level": ("Level", same)}
    for t, s in [("base_health_exp0", "BaseHealthExp0"), ("base_health_exp1", "BaseHealthExp1"), ("base_health_exp2", "BaseHealthExp2"),
                 ("base_mana", "BaseMana"), ("base_armor", "BaseArmor"), ("strength", "Strength"), ("agility", "Agility"),
                 ("stamina", "Stamina"), ("intellect", "Intellect"), ("spirit", "Spirit"),
                 ("base_damage_exp0", "BaseDamageExp0"), ("base_damage_exp1", "BaseDamageExp1"), ("base_damage_exp2", "BaseDamageExp2"),
                 ("base_melee_ap", "BaseMeleeAttackPower"), ("base_ranged_ap", "BaseRangedAttackPower")]:
        m[t] = (s, same)
    sets.write(ctx, "creature_classlevelstats", n.rows("creature_template_classlevelstats", m))
    # D42: archive of the pre-CLS stats (never read by a core), exact values per expansion, identical rows merged
    sets.write(ctx, "legacy_creature_stats", n.rows("creature_template", {
        "creature_id": ("Entry", same), **{t: (s, same) for t, s in LEGACY_STATS.items()}}))
    # D45: archive of the *OLD columns of creature_template_classlevelstats (never read by a core)
    sets.write(ctx, "legacy_classlevelstats", n.rows("creature_template_classlevelstats", {
        "unit_class": ("Class", same), "level": ("Level", same),
        **{f"base_damage_exp{i}_old": (f"BaseDamageExp{i}OLD", same) for i in range(3)}}))
    sets.write(ctx, "creature_cls_override", cls_fallback_kept(ctx))
    sets.write(ctx, "creature_model_info", n.rows("creature_model_info", {
        "display_id": ("modelid", same), "bounding_radius": ("bounding_radius", same), "combat_reach": ("combat_reach", same),
        "speed_walk": ("SpeedWalk", same), "speed_run": ("SpeedRun", same), "gender": ("gender", same),
        "other_gender_display_id": ("modelid_other_gender", same), "alternative_display_id": ("modelid_alternative", same)}))
    sets.write(ctx, "creature_model_race", n.rows("creature_model_race", {
        "display_id": ("modelid", same), "race_mask": ("racemask", ctx.flags.fn("creature_model_race.race_mask")),
        "creature_id": ("creature_entry", n.opt("creature_template", "creature_model_race.creature_entry")),
        "racial_display_id": ("modelid_racial", same)}, unread="v"))
    sets.write(ctx, "pet_autocast_spell", n.rows("pet_autocast_spell_list", {
        "creature_id": ("CreatureEntry", n.need("creature_template", "pet_autocast.CreatureEntry")),
        "spell_id": ("SpellId", n.need("spell", "pet_autocast.SpellId")),
        "target_id": ("TargetId", same), "comment": ("Comments", n.ntext("pet_autocast.Comments"))}))


# --------------------------------------------------------------------------------------- D44
CLS_INFO = ("Entry", "MinLevel", "MaxLevel", "UnitClass", "Rank", "Expansion", "HealthMultiplier", "PowerMultiplier",
            "DamageMultiplier", "DamageVariance", "ArmorMultiplier", "StrengthMultiplier", "AgilityMultiplier",
            "StaminaMultiplier", "IntellectMultiplier", "SpiritMultiplier", "RegenerateStats")
CLS_TABLE = {"unit_class": "Class", "level": "Level", "base_mana": "BaseMana", "base_melee_ap": "BaseMeleeAttackPower",
             "base_ranged_ap": "BaseRangedAttackPower", "base_armor": "BaseArmor", "strength": "Strength",
             "agility": "Agility", "stamina": "Stamina", "intellect": "Intellect", "spirit": "Spirit",
             **{f"base_health_exp{i}": f"BaseHealthExp{i}" for i in range(3)},
             **{f"base_damage_exp{i}": f"BaseDamageExp{i}" for i in range(3)}}
OVERRIDE_COLS = ("health_min", "health_max", "mana_min", "mana_max", "armor", "melee_damage_min", "melee_damage_max",
                 "ranged_damage_min", "ranged_damage_max", "melee_attack_power", "ranged_attack_power")


def _raw(ctx, e: str, table: str, cols) -> list[dict]:
    """Source rows read directly (no R-D30 count: these values are not copied, they feed a computation)."""
    have = ctx.src.cols(e, table)
    got = [c for c in cols if c in have]
    rows = ctx.src.conn[e].execute(f'SELECT {", ".join(chr(34) + c + chr(34) for c in got)} FROM "{table}" ORDER BY rowid')
    return [{**{c: 0 for c in cols}, **dict(zip(got, r))} for r in rows]


def cls_fallback_kept(ctx) -> dict:
    """R-CLS-FALLBACK-KEPT (D44): a creature whose SOURCE selects the pre-CLS fallback of its core (t/w Expansion -1,
    bad class or a level without CLS; a negative multiplier) keeps the final stats that core computes from the old
    columns (tools/cls.py, exact emulation), in creature_cls_override for the groups it takes from them. Projected back
    to the old core (tools/cls.project), these values give the same old columns and the same stats (proven by
    tools/capability_check.py)."""
    import cls as CLS                          # tools/cls.py (tools/ is on the path: generator/reader.py)
    from ..floats import shortest_f32
    per = {}
    for e in EXPS:
        table = CLS.ClsTable(e, [{k: r[v] for k, v in CLS_TABLE.items()}
                                 for r in _raw(ctx, e, "creature_template_classlevelstats", CLS_TABLE.values())])
        out = []
        for r in _raw(ctx, e, "creature_template", CLS_INFO + CLS.LEGACY):
            info = {k: (CLS.f(r[k]) if k in CLS.FLOAT_INFO else r[k]) for k in CLS_INFO}
            info = CLS.load_fix(e, info, table)
            groups = CLS.source_fallback(e, info, table)
            if not groups:
                continue
            old = {c: (CLS.f(r[c]) if c in CLS.LEGACY_FLOAT else r[c]) for c in CLS.LEGACY}
            lo = CLS.stats(e, info, table, info["MinLevel"], old)
            hi = CLS.stats(e, info, table, info["MaxLevel"], old)
            row = {"creature_id": r["Entry"], **{c: None for c in OVERRIDE_COLS}}
            vals = {"health_min": lo["health"], "health_max": hi["health"], "mana_min": lo["mana"], "mana_max": hi["mana"],
                    "armor": lo["armor"], "melee_damage_min": shortest_f32(lo["melee_min"]),
                    "melee_damage_max": shortest_f32(lo["melee_max"]), "ranged_damage_min": shortest_f32(lo["ranged_min"]),
                    "ranged_damage_max": shortest_f32(lo["ranged_max"]), "melee_attack_power": lo["melee_ap"],
                    "ranged_attack_power": lo["ranged_ap"]}
            for c, v in vals.items():
                if CLS.OVERRIDE[c][0] in groups:
                    row[c] = v
            out.append(row)
            ctx.rule("R-CLS-FALLBACK-KEPT", e, 1, "creature_cls_override")
        per[e] = out
    return per
