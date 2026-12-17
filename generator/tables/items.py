"""Item templates (Pattern A), their flat arrays split into child tables, and item-related tables."""
from __future__ import annotations

from collections import defaultdict

from .. import merge_entities as entities
from .. import merge_sets as sets
from ..normalize import same
from ..reader import ABSENT, EXPS

IT_MAP = {"item_class": "class", "item_subclass": "subclass", "sound_override_subclass": "unk0", "name": "name", "display_id": "displayid",
          "quality": "Quality", "buy_count": "BuyCount", "buy_price": "BuyPrice", "sell_price": "SellPrice", "inventory_type": "InventoryType",
          "item_level": "ItemLevel", "required_level": "RequiredLevel", "required_skill": "RequiredSkill", "required_skill_rank": "RequiredSkillRank",
          "required_spell_id": "requiredspell", "required_honor_rank": "requiredhonorrank", "required_city_rank": "RequiredCityRank",
          "required_reputation_faction": "RequiredReputationFaction", "required_reputation_rank": "RequiredReputationRank",
          "max_count": "maxcount", "stackable": "stackable", "container_slots": "ContainerSlots", "stats_count": "StatsCount",
          "scaling_stat_distribution": "ScalingStatDistribution", "scaling_stat_value": "ScalingStatValue", "armor": "armor",
          "delay_ms": "delay", "ammo_type": "ammo_type", "ranged_mod_range": "RangedModRange", "bonding": "bonding",
          "description": "description", "page_text_id": "PageText", "language_id": "LanguageID", "page_material": "PageMaterial",
          "start_quest_id": "startquest", "lock_id": "lockid", "material": "Material", "sheath": "sheath",
          "random_property": "RandomProperty", "random_suffix": "RandomSuffix", "block": "block", "item_set": "itemset",
          "max_durability": "MaxDurability", "area_id": "area", "map_id": "Map", "totem_category": "TotemCategory",
          "socket_bonus": "socketBonus", "gem_properties": "GemProperties", "required_disenchant_skill": "RequiredDisenchantSkill",
          "armor_damage_modifier": "ArmorDamageModifier", "duration": "Duration", "item_limit_category": "ItemLimitCategory",
          "holiday_id": "HolidayId", "disenchant_loot_id": "DisenchantID", "food_type": "FoodType",
          "min_money_loot": "minMoneyLoot", "max_money_loot": "maxMoneyLoot"}
SPELL_SLOT = ["spellid", "spelltrigger", "spellcharges", "spellppmRate", "spellcooldown", "spellcategory", "spellcategorycooldown"]
EMPTY_SPELL_SLOT = [0, 0, 0, 0, -1, 0, -1]
SCHOOLS = ("holy", "fire", "nature", "frost", "shadow", "arcane")
SRC_COLS = sorted(set(IT_MAP.values()) | {"entry", "Flags", "Flags2", "ExtraFlags", "AllowableClass", "AllowableRace", "BagFamily"}
                  | {f"stat_{c}{i}" for c in ("type", "value") for i in range(1, 11)}
                  | {f"dmg_{c}{i}" for c in ("min", "max", "type") for i in range(1, 6)}
                  | {f"{s}_res" for s in SCHOOLS}
                  | {f"{c}_{i}" for c in SPELL_SLOT for i in range(1, 6)} | {f"socketColor_{i}" for i in range(1, 4)})


def _template_row(ctx, e, r, kids) -> dict:
    n = ctx.norm
    k = r["entry"]
    d = {"entry": k}
    for t, s in IT_MAP.items():
        d[t] = r[s]
    d["description"] = n.txt(d["description"], e, "item_template.description")
    d["page_text_id"] = n.ref(d["page_text_id"], "page_text", e, "item_template.PageText")
    # kept even when the quest is absent from the expansion: sent as is to the client (ItemHandler), D34 / D35
    d["start_quest_id"] = n.z(d["start_quest_id"], e, "item_template.startquest")
    d["disenchant_loot_id"] = n.z(d["disenchant_loot_id"], e, "item_template.DisenchantID")
    for t, s in (("class_mask", "AllowableClass"), ("race_mask", "AllowableRace")):
        v = r[s]
        if v == -1:
            ctx.rule("R-NULL0", e, 1, f"item_template.{s} -1")
            v = None
        else:
            v = ctx.flags.value(f"item_template.{t}", e, r)   # D31 Q8 (R-FLAG-NOOP, R-MASK-ALL)
        d[t] = v
    d["bag_family"] = ctx.flags.value("item_template.bag_family", e, r)
    d["item_flags"] = ctx.flags.value("item_template.item_flags", e, r)
    d["item_flags_2"] = ctx.flags.value("item_template.item_flags_2", e, r)
    d["item_extra_flags"] = ctx.flags.value("item_template.item_extra_flags", e, r)
    empty = ctx.src.empty_slot
    for i in range(1, 11):
        if not empty(e, "item_template", r, (f"stat_type{i}", f"stat_value{i}")):
            kids["item_stat"][e].append({"item_id": k, "slot": i, "stat_type": r[f"stat_type{i}"], "stat_value": r[f"stat_value{i}"]})
    for i, s in enumerate(SCHOOLS, 1):
        if not empty(e, "item_template", r, (f"{s}_res",)):
            kids["item_resistance"][e].append({"item_id": k, "school": i, "resistance": r[f"{s}_res"]})
    for i in range(1, 6):
        v = [r[f"dmg_{c}{i}"] for c in ("min", "max", "type")]
        if v[0] is not ABSENT and not empty(e, "item_template", r, [f"dmg_{c}{i}" for c in ("min", "max", "type")]):
            kids["item_damage"][e].append({"item_id": k, "slot": i, "damage_min": v[0], "damage_max": v[1], "damage_school": v[2]})
    for i in range(1, 6):
        v = [r[f"{c}_{i}"] for c in SPELL_SLOT]
        if v == EMPTY_SPELL_SLOT:
            ctx.rule("R-EMPTYSLOT", e, 1, "item_template slot")
            continue
        if v[0] and v[0] not in ctx.keys["spell"][e]:
            ctx.rule("R-CLAMP", e, 1, "item_spell.spell_id absent from spell DB (kept raw, no FK)")
        kids["item_spell"][e].append({"item_id": k, "slot": i, "spell_id": v[0], "trigger_type": v[1], "charges": v[2], "ppm_rate": v[3],
                                      "cooldown_ms": v[4], "category": v[5], "category_cooldown_ms": v[6]})
    for i in range(1, 4):
        c = r[f"socketColor_{i}"]
        if c is not ABSENT and not empty(e, "item_template", r, (f"socketColor_{i}",)):
            kids["item_socket"][e].append({"item_id": k, "slot": i, "socket_color": c})
    return d


def build(ctx) -> None:
    n = ctx.norm
    per = {}
    kids = defaultdict(lambda: {e: [] for e in EXPS})
    for e in EXPS:
        per[e] = {r["entry"]: _template_row(ctx, e, r, kids) for r in ctx.src.fetch(e, "item_template", SRC_COLS)}
    entities.write(ctx, "item_template", per, "entry")
    for t, p in kids.items():
        sets.write(ctx, t, p)
    per = {e: [] for e in EXPS}
    for e in EXPS:
        for tbl, kind in (("item_convert", "faction"), ("item_expire_convert", "expire")):
            rows = ctx.src.fetch(e, tbl, ["entry", "item"])
            if e == "v":
                ctx.rule("R-UNREAD", e, len(rows), tbl)
                continue
            for r in rows:
                if r["entry"] in ctx.keys["item_template"][e] and r["item"] in ctx.keys["item_template"][e]:
                    per[e].append({"item_id": r["entry"], "conversion_kind": kind, "target_item_id": r["item"]})
                else:
                    ctx.rule("R-ORPHAN-ROW", e, 1, tbl)
    sets.write(ctx, "item_conversion", per)
    sets.write(ctx, "item_random_enchantment", n.rows("item_enchantment_template", {
        "group_id": ("entry", same), "enchant_id": ("ench", same), "chance": ("chance", same)}))
    sets.write(ctx, "item_required_target", n.rows("item_required_target", {
        "item_id": ("entry", n.need("item_template", "item_required_target.entry")),
        "target_type": ("type", same), "target_entry": ("targetEntry", same)}))
    sets.write(ctx, "skill_discovery", n.rows("skill_discovery_template", {
        "spell_id": ("spellId", n.need("spell", "skill_discovery.spellId")), "required_spell_id": ("reqSpell", same),
        "required_skill_value": ("reqSkillValue", same), "chance": ("chance", same)}, unread="v"))
    sets.write(ctx, "skill_extra_item", n.rows("skill_extra_item_template", {
        "spell_id": ("spellId", n.need("spell", "skill_extra_item.spellId")),
        "required_specialization": ("requiredSpecialization", same), "additional_chance": ("additionalCreateChance", same),
        "additional_max_num": ("additionalMaxNum", same)}, unread="v"))
    sets.write(ctx, "skill_fishing_base_level", n.rows("skill_fishing_base_level", {"area_id": ("entry", same), "skill_level": ("skill", same)}))
