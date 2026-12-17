"""Players and pets (levels, stats, creation), reputation, mail rewards, spell clicks, vehicles,
achievements, LFG."""
from __future__ import annotations

from .. import merge_sets as sets
from ..normalize import same
from ..reader import EXPS


def _with_row_ids(ctx, table: str, per: dict, cols: list[str]) -> None:
    """Tables without a natural key: merged rows sorted by content, then numbered from 1."""
    rows = sets.merge_rows(per, cols, ctx.rule)
    rows.sort(key=lambda r: tuple(-1 if r[c] is None else r[c] for c in cols) + (r["expansion_mask"],))
    for i, r in enumerate(rows, 1):
        r["id"] = i
    ctx.out.insert(table, rows)


def _players(ctx) -> None:
    n = ctx.norm
    per = {e: {} for e in EXPS}
    for e in EXPS:   # player_xp_for_level + exploration_basexp: one row per level
        for r in ctx.src.fetch(e, "player_xp_for_level", ["lvl", "xp_for_next_level"]):
            per[e].setdefault(r["lvl"], {"level": r["lvl"], "xp_for_next_level": None, "exploration_base_xp": None})[
                "xp_for_next_level"] = r["xp_for_next_level"]
        for r in ctx.src.fetch(e, "exploration_basexp", ["level", "basexp"]):
            per[e].setdefault(r["level"], {"level": r["level"], "xp_for_next_level": None, "exploration_base_xp": None})[
                "exploration_base_xp"] = r["basexp"]
    sets.write(ctx, "player_level_xp", {e: list(per[e].values()) for e in EXPS})
    sets.write(ctx, "player_classlevelstats", n.rows("player_classlevelstats", {
        "unit_class": ("class", same), "level": ("level", same), "base_health": ("basehp", same), "base_mana": ("basemana", same)}))
    sets.write(ctx, "player_levelstats", n.rows("player_levelstats", {
        "race": ("race", same), "unit_class": ("class", same), "level": ("level", same), "strength": ("str", same),
        "agility": ("agi", same), "stamina": ("sta", same), "intellect": ("inte", same), "spirit": ("spi", same)}))
    sets.write(ctx, "player_create_info", n.rows("playercreateinfo", {
        "race": ("race", same), "unit_class": ("class", same), "map_id": ("map", same), "zone_id": ("zone", same),
        "pos_x": ("position_x", same), "pos_y": ("position_y", same), "pos_z": ("position_z", same), "orientation": ("orientation", same)}))
    sets.write(ctx, "player_create_action", n.rows("playercreateinfo_action", {
        "race": ("race", same), "unit_class": ("class", same), "button": ("button", same), "action": ("action", same),
        "action_type": ("type", same)}))
    sets.write(ctx, "player_create_skill", n.rows("playercreateinfo_skills", {
        "race_mask": ("raceMask", ctx.flags.fn("player_create_skill.race_mask")),
        "class_mask": ("classMask", ctx.flags.fn("player_create_skill.class_mask")), "skill_id": ("skill", same), "step": ("step", same),
        "note": ("note", n.ntext("skills.note"))}))
    sets.write(ctx, "player_create_spell", n.rows("playercreateinfo_spell", {
        "race": ("race", same), "unit_class": ("class", same), "spell_id": ("Spell", n.need("spell", "playercreateinfo_spell.Spell")),
        "note": ("Note", n.ntext("pcs.Note"))}))


def _pets(ctx) -> None:
    n = ctx.norm
    sets.write(ctx, "pet_levelstats", n.rows("pet_levelstats", {
        "creature_id": ("creature_entry", n.need("creature_template", "pet_levelstats.creature_entry")),
        "level": ("level", same), "health": ("hp", same), "mana": ("mana", same), "armor": ("armor", same),
        "strength": ("str", same), "agility": ("agi", same), "stamina": ("sta", same), "intellect": ("inte", same), "spirit": ("spi", same)}))
    sets.write(ctx, "pet_name_generation", n.rows("pet_name_generation", {
        "id": ("id", same), "word": ("word", same), "creature_id": ("entry", same), "half": ("half", n.boolv("pet_name_generation.half"))}))
    per = {e: [] for e in EXPS}
    for e in EXPS:
        for r in ctx.src.fetch(e, "petcreateinfo_spell", ["entry", "Spell1", "Spell2", "Spell3", "Spell4"]):
            if r["entry"] not in ctx.keys["creature_template"][e]:
                ctx.rule("R-ORPHAN-ROW", e, 1, "petcreateinfo_spell.entry")
                continue
            for i in range(1, 5):
                s = r[f"Spell{i}"]
                if not ctx.src.empty_slot(e, "petcreateinfo_spell", r, (f"Spell{i}",)):
                    if s in ctx.keys["spell"][e]:
                        per[e].append({"creature_id": r["entry"], "slot": i, "spell_id": s})
                    else:
                        ctx.rule("R-ORPHAN-ROW", e, 1, "petcreateinfo_spell.Spell")
    sets.write(ctx, "pet_create_spell", per)


def _reputation_and_mail(ctx) -> None:
    n = ctx.norm
    sets.write(ctx, "reputation_reward_rate", n.rows("reputation_reward_rate", {
        "faction_id": ("faction", same), "quest_rate": ("quest_rate", same), "creature_rate": ("creature_rate", same),
        "spell_rate": ("spell_rate", same)}))
    per = {e: [] for e in EXPS}
    for e in EXPS:
        for r in ctx.src.fetch(e, "reputation_spillover_template", ["faction"] + [f"faction{i}" for i in range(1, 5)]
                               + [f"rate_{i}" for i in range(1, 5)] + [f"rank_{i}" for i in range(1, 5)]):
            for i in range(1, 5):
                if not ctx.src.empty_slot(e, "reputation_spillover_template", r, (f"faction{i}", f"rate_{i}", f"rank_{i}")):
                    per[e].append({"faction_id": r["faction"], "slot": i, "target_faction_id": r[f"faction{i}"],
                                   "rate": r[f"rate_{i}"], "max_rank": r[f"rank_{i}"]})
    sets.write(ctx, "reputation_spillover", per)
    sets.write(ctx, "mail_level_reward", n.rows("mail_level_reward", {
        "level": ("level", same), "race_mask": ("raceMask", ctx.flags.fn("mail_level_reward.race_mask")),
        "mail_template_id": ("mailTemplateId", same),
        "sender_creature_id": ("senderEntry", n.need("creature_template", "mail_level_reward.senderEntry"))}, unread="v"))


def _vehicles_and_misc(ctx) -> None:
    n = ctx.norm
    cols = ["creature_id", "spell_id", "quest_start_id", "quest_start_active", "quest_end_id", "cast_flags", "condition_id"]
    _with_row_ids(ctx, "npc_spellclick_spell", n.rows("npc_spellclick_spells", {
        "creature_id": ("npc_entry", n.need("creature_template", "spellclick.npc_entry")),
        # 0 = no spell (the click runs the creature script; ObjectMgr::LoadNPCSpellClickSpells: "spell can be 0");
        # an absent spell id makes the core skip the row (R-ORPHAN-ROW)
        "spell_id": ("spell_id", lambda v, e, r: n.z(v, e, "spellclick.spell_id") if v == 0 else n.need("spell", "spellclick.spell_id")(v, e, r)),
        "quest_start_id": ("quest_start", n.opt("quest_template", "spellclick.quest_start")),
        "quest_start_active": ("quest_start_active", n.boolv("spellclick.quest_start_active")),
        "quest_end_id": ("quest_end", n.opt("quest_template", "spellclick.quest_end")),
        "cast_flags": ("cast_flags", ctx.flags.fn("npc_spellclick_spell.cast_flags")),
        "condition_id": ("condition_id", n.condition("spellclick.condition_id"))}, unread="v"), cols)
    sets.write(ctx, "vehicle_accessory", n.rows("vehicle_accessory", {
        "vehicle_creature_id": ("vehicle_entry", n.need("creature_template", "vehicle_accessory.vehicle_entry")),
        "seat_id": ("seat", same), "accessory_creature_id": ("accessory_entry", n.need("creature_template", "vehicle_accessory.accessory_entry")),
        "ride_spell_id": ("RideSpellId", n.opt("spell", "vehicle_accessory.RideSpellId")),
        "comment": ("comment", n.ntext("vehicle_accessory.comment"))}, unread="v"))
    sets.write(ctx, "vehicle_seat_addon", n.rows("vehicle_seat_addon", {
        "seat_id": ("SeatEntry", same), "seat_orientation": ("SeatOrientation", same), "exit_x": ("ExitParamX", same),
        "exit_y": ("ExitParamY", same), "exit_z": ("ExitParamZ", same), "exit_orientation": ("ExitParamO", same),
        "exit_param_value": ("ExitParamValue", same)}))
    sets.write(ctx, "achievement_criteria_requirement", n.rows("achievement_criteria_requirement", {
        "criteria_id": ("criteria_id", same), "requirement_type": ("type", same),
        # polymorphic: value1 of ACHIEVEMENT_CRITERIA_REQUIRE_WORLDSTATE_CONDITION (25) is a condition id (R-COND)
        "value_1": ("value1", lambda v, e, r: n.cond(v, e, "achievement_criteria_requirement.value1 (type 25)") if r["type"] == 25 and v else v),
        "value_2": ("value2", same)}))
    sets.write(ctx, "achievement_reward", n.rows("achievement_reward", {
        "achievement_id": ("entry", same), "gender": ("gender", same), "title_alliance_id": ("title_A", same),
        "title_horde_id": ("title_H", same), "item_id": ("item", n.opt("item_template", "achievement_reward.item")),
        "sender_creature_id": ("sender", n.opt("creature_template", "achievement_reward.sender")),
        "subject": ("subject", n.ntext("ar.subject")), "text": ("text", n.ntext("ar.text"))}))
    sets.write(ctx, "lfg_dungeon_template", n.rows("lfg_dungeon_template", {
        "dungeon_id": ("dungeonId", same), "name": ("name", n.ntext("lfg.name")), "pos_x": ("position_x", same),
        "pos_y": ("position_y", same), "pos_z": ("position_z", same), "orientation": ("orientation", same)}))
    sets.write(ctx, "lfg_dungeon_reward", n.rows("lfg_dungeon_rewards", {
        "dungeon_id": ("dungeonId", same), "max_level": ("maxLevel", same),
        "first_quest_id": ("firstQuestId", n.need("quest_template", "lfg.firstQuestId")),
        "other_quest_id": ("otherQuestId", n.opt("quest_template", "lfg.otherQuestId"))}))


LOCALE_SLOTS = ("koKR", "frFR", "deDE", "zhCN", "zhTW", "esES", "esMX", "ruRU")   # DBC name slots 2..9


def _restored(ctx) -> None:
    """Tables a core of the snapshot reads from the world DB and cmdb had dropped (D34, capability check)."""
    n = ctx.norm
    fmap = {"id": ("Entry", same), "reputation_list_id": ("ReputationListID", same),
            **{f"base_rep_race_mask_{i}": (f"BaseRepRaceMask{i}", same) for i in range(1, 5)},
            **{f"base_rep_class_mask_{i}": (f"BaseRepClassMask{i}", same) for i in range(1, 5)},
            **{f"base_rep_value_{i}": (f"BaseRepValue{i}", same) for i in range(1, 5)},
            **{f"reputation_flags_{i}": (f"ReputationFlags{i}", same) for i in range(1, 5)},
            "team_id": ("Team", same), "spillover_rate_in": ("SpilloverRateIn", same), "spillover_rate_out": ("SpilloverRateOut", same),
            "spillover_max_rank_in": ("SpilloverMaxRankIn", same), "spillover_rank_unk": ("SpilloverRank_unk", same),
            "name": ("FactionName1", same)}
    sets.write(ctx, "faction", n.rows("faction_store", fmap))
    loc = {e: [] for e in EXPS}
    for e in EXPS:
        for r in ctx.src.fetch(e, "faction_store", ["Entry"] + [f"FactionName{i}" for i in range(2, 10)]):
            for i, lc in enumerate(LOCALE_SLOTS, 2):
                if r[f"FactionName{i}"]:
                    loc[e].append({"faction_id": r["Entry"], "locale": lc, "name": r[f"FactionName{i}"]})
    sets.write(ctx, "faction_locale", loc)
    sets.write(ctx, "area_group", n.rows("area_group_template", {
        "id": ("Id", same), **{f"area_id_{i}": (f"AreaId{i}", same) for i in range(1, 7)}, "next_group_id": ("NextGroup", same)}))
    sets.write(ctx, "player_create_item", n.rows("playercreateinfo_item", {
        "race": ("race", same), "class": ("class", same), "item_id": ("itemid", n.need("item_template", "playercreateinfo_item.itemid")),
        "amount": ("amount", same)}))
    sets.write(ctx, "spell_affect", n.rows("spell_affect", {
        "spell_id": ("entry", n.need("spell", "spell_affect.entry")), "effect_index": ("effectId", same),
        "spell_family_mask": ("SpellFamilyMask", same)}))
    sets.write(ctx, "spam_record", n.rows("spam_records", {"id": ("id", same), "record": ("record", same)}))


def build(ctx) -> None:
    _restored(ctx)
    _players(ctx)
    _pets(ctx)
    _reputation_and_mail(ctx)
    _vehicles_and_misc(ctx)
