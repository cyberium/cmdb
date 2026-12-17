"""Quest templates (Pattern A), their flat arrays split into child tables, quest relations and POIs (D25)."""
from __future__ import annotations

from collections import defaultdict

from .. import merge_entities as entities
from .. import merge_sets as sets
from ..normalize import same
from ..reader import ABSENT, BIT, EXPS

QT_MAP = {"method": "Method", "zone_or_sort": "ZoneOrSort", "min_level": "MinLevel", "max_level": "MaxLevel", "quest_level": "QuestLevel",
          "quest_type": "Type", "required_skill": "RequiredSkill", "required_skill_value": "RequiredSkillValue",
          "rep_objective_faction": "RepObjectiveFaction", "rep_objective_value": "RepObjectiveValue",
          "required_min_rep_faction": "RequiredMinRepFaction", "required_min_rep_value": "RequiredMinRepValue",
          "required_max_rep_faction": "RequiredMaxRepFaction", "required_max_rep_value": "RequiredMaxRepValue",
          "suggested_players": "SuggestedPlayers", "limit_time_sec": "LimitTime", "exclusive_group": "ExclusiveGroup",
          "src_item_count": "SrcItemCount", "src_spell_id": "SrcSpell", "title": "Title", "details": "Details", "objectives": "Objectives",
          "offer_reward_text": "OfferRewardText", "request_items_text": "RequestItemsText", "end_text": "EndText", "completed_text": "CompletedText",
          "char_title_id": "CharTitleId", "players_slain": "PlayersSlain", "bonus_talents": "BonusTalents", "reward_xp_id": "RewXPId",
          "reward_or_required_money": "RewOrReqMoney", "reward_money_max_level": "RewMoneyMaxLevel", "reward_spell_id": "RewSpell",
          "reward_spell_cast_id": "RewSpellCast", "reward_mail_template_id": "RewMailTemplateId", "reward_mail_delay_sec": "RewMailDelaySecs",
          "reward_honor_addition": "RewHonorAddition", "reward_honor_multiplier": "RewHonorMultiplier",
          "reward_honorable_kills": "RewHonorableKills", "point_map_id": "PointMapId", "point_x": "PointX", "point_y": "PointY", "point_opt": "PointOpt"}
TEXTS = ("details", "objectives", "offer_reward_text", "request_items_text", "end_text", "completed_text")
SRC_COLS = (set(QT_MAP.values()) | {"entry", "RequiredClasses", "RequiredRaces", "RequiredCondition", "QuestFlags", "SpecialFlags",
                                    "PrevQuestId", "NextQuestId", "BreadcrumbForQuestId", "NextQuestInChain", "SrcItemId"}
            | {f"{c}{i}" for c in ("ReqItemId", "ReqItemCount") for i in range(1, 7)}
            | {f"{c}{i}" for c in ("ReqSourceId", "ReqSourceCount") for i in range(1, 5)}
            | {f"{c}{i}" for c in ("ReqCreatureOrGOId", "ReqCreatureOrGOCount", "ReqSpellCast", "ObjectiveText") for i in range(1, 5)}
            | {f"{c}{i}" for c in ("RewChoiceItemId", "RewChoiceItemCount") for i in range(1, 7)}
            | {f"{c}{i}" for c in ("RewItemId", "RewItemCount") for i in range(1, 5)}
            | {f"{c}{i}" for c in ("RewRepFaction", "RewRepValue", "RewRepValueId", "RewMaxRepValue") for i in range(1, 6)}
            | {f"{c}{i}" for c in ("DetailsEmote", "DetailsEmoteDelay", "OfferRewardEmote", "OfferRewardEmoteDelay") for i in range(1, 5)}
            | {"IncompleteEmote", "IncompleteEmoteDelay", "CompleteEmote", "CompleteEmoteDelay"})
SRC_COLS = sorted(SRC_COLS)


def _children(ctx, e, k, r, kids) -> None:
    """Required items / goals, rewards, reputations and emotes of one quest."""
    n = ctx.norm
    empty = ctx.src.empty_slot
    for kind, pre, cnt in (("required", "ReqItem", 6), ("source", "ReqSource", 4)):
        for i in range(1, cnt + 1):
            it, c = r[f"{pre}Id{i}"], r[f"{pre}Count{i}"]
            if it is ABSENT or empty(e, "quest_template", r, (f"{pre}Id{i}", f"{pre}Count{i}")):
                continue
            kids["quest_req_item"][e].append({"quest_id": k, "item_kind": kind, "slot": i,
                                              "item_id": n.ref(it, "item_template", e, f"quest {pre}Id"), "item_count": c})
    for i in range(1, 5):
        g, c, s = r[f"ReqCreatureOrGOId{i}"], r[f"ReqCreatureOrGOCount{i}"], r[f"ReqSpellCast{i}"]
        if empty(e, "quest_template", r, (f"ReqCreatureOrGOId{i}", f"ReqCreatureOrGOCount{i}", f"ReqSpellCast{i}", f"ObjectiveText{i}")):
            continue
        o = n.txt(r[f"ObjectiveText{i}"], e, "quest ObjectiveText")     # R-EMPTY on stored goals only
        cr = n.ref(g, "creature_template", e, "quest ReqCreatureId") if g and g > 0 else None
        go = n.ref(-g, "gameobject_template", e, "quest ReqGOId") if g and g < 0 else None
        if g and g < 0:
            ctx.rule("R-SIGN", e, 1, "quest ReqCreatureOrGOId < 0")
        kids["quest_req_goal"][e].append({"quest_id": k, "slot": i, "creature_id": cr, "gameobject_id": go, "target_count": c,
                                          "spell_cast_id": n.z(s, e, "quest ReqSpellCast"), "objective_text": o})
    for kind, pre, cnt in (("fixed", "RewItem", 4), ("choice", "RewChoiceItem", 6)):
        for i in range(1, cnt + 1):
            it, c = r[f"{pre}Id{i}"], r[f"{pre}Count{i}"]
            if not empty(e, "quest_template", r, (f"{pre}Id{i}", f"{pre}Count{i}")):
                kids["quest_reward_item"][e].append({"quest_id": k, "reward_kind": kind, "slot": i,
                                                     "item_id": n.ref(it, "item_template", e, f"quest {pre}Id"), "item_count": c})
    for i in range(1, 6):
        cols = (f"RewRepFaction{i}", f"RewRepValueId{i}", f"RewRepValue{i}", f"RewMaxRepValue{i}")
        v = [r[c] for c in cols]
        # empty = every value at its MySQL default (RewMaxRepValue defaults to 42999, not 0): never stored
        if not empty(e, "quest_template", r, cols):
            if e in "vt" and v[2]:                  # points (1.12 / 2.4.3) -> hundredths of a point (3.3.5a unit)
                ctx.rule("R-REP-X100", e, 1, "quest_template.RewRepValue")
                v[2] *= 100
            kids["quest_reward_reputation"][e].append({"quest_id": k, "slot": i, "faction_id": v[0], "value_id": v[1],
                                                       "value": v[2], "max_value": v[3]})
    for phase, pre, cnt in (("details", "DetailsEmote", 4), ("offer_reward", "OfferRewardEmote", 4)):
        for i in range(1, cnt + 1):
            em, dl = r[f"{pre}{i}"], r[f"{pre}Delay{i}"]
            if not empty(e, "quest_template", r, (f"{pre}{i}", f"{pre}Delay{i}")):
                kids["quest_emote"][e].append({"quest_id": k, "phase": phase, "slot": i, "emote_id": em, "delay_ms": dl})
    for phase, pre in (("incomplete", "IncompleteEmote"), ("complete", "CompleteEmote")):
        if not empty(e, "quest_template", r, (pre, f"{pre}Delay")):
            kids["quest_emote"][e].append({"quest_id": k, "phase": phase, "slot": 1, "emote_id": r[pre], "delay_ms": r[f"{pre}Delay"]})


def _template_row(ctx, e, r, kids) -> dict:
    n = ctx.norm
    k = r["entry"]
    d = {"entry": k}
    for t, s in QT_MAP.items():
        d[t] = r[s]
    for t in TEXTS:
        d[t] = n.txt(d[t], e, f"quest_template.{t}")
    for t, s in (("class_mask", "RequiredClasses"), ("race_mask", "RequiredRaces")):   # D31 Q8
        d[t] = None if n.z(r[s], e, f"quest_template.{s}") is None else ctx.flags.value(f"quest_template.{t}", e, r)
    d["required_condition_id"] = n.cond(r["RequiredCondition"], e, "quest_template.RequiredCondition")
    d["quest_flags"] = ctx.flags.value("quest_template.quest_flags", e, r)
    d["quest_special_flags"] = ctx.flags.value("quest_template.quest_special_flags", e, r)
    for t, s in (("prev_quest", "PrevQuestId"), ("next_quest", "NextQuestId")):
        v = r[s]
        d[f"{t}_active"] = 1 if v < 0 else 0
        if v < 0:
            ctx.rule("R-SIGN", e, 1, f"quest_template.{s}")
        d[f"{t}_id"] = n.ref(abs(v), "quest_template", e, f"quest_template.{s}")
    d["breadcrumb_for_quest_id"] = n.ref(r["BreadcrumbForQuestId"], "quest_template", e, "quest_template.BreadcrumbForQuestId")
    d["next_quest_in_chain"] = n.ref(r["NextQuestInChain"], "quest_template", e, "quest_template.NextQuestInChain")
    d["src_item_id"] = n.ref(r["SrcItemId"], "item_template", e, "quest_template.SrcItemId")
    _children(ctx, e, k, r, kids)
    return d


def _relations(ctx) -> None:
    """Quest givers (start) and enders (end) of creatures and gameobjects; area trigger objectives."""
    for tbl, idcol, key, s_start, s_end in (
            ("creature_quest", "creature_id", "creature_template", "creature_questrelation", "creature_involvedrelation"),
            ("gameobject_quest", "gameobject_id", "gameobject_template", "gameobject_questrelation", "gameobject_involvedrelation")):
        per = {e: [] for e in EXPS}
        for e in EXPS:
            for role, st in (("start", s_start), ("end", s_end)):
                for r in ctx.src.fetch(e, st, ["id", "quest"]):
                    if r["id"] in ctx.keys[key][e] and r["quest"] in ctx.keys["quest_template"][e]:
                        per[e].append({idcol: r["id"], "quest_id": r["quest"], "role": role})
                    else:
                        ctx.rule("R-ORPHAN-ROW", e, 1, st)
        sets.write(ctx, tbl, per)
    n = ctx.norm
    sets.write(ctx, "areatrigger_quest", n.rows("areatrigger_involvedrelation", {
        "areatrigger_id": ("id", same), "quest_id": ("quest", n.need("quest_template", "areatrigger_involvedrelation.quest"))}))


def _pois(ctx) -> None:
    """Quest POI: a version = attributes + the whole polygon (D25)."""
    pois = {}
    for e in EXPS:
        if e == "v":
            ctx.rule("R-UNREAD", e, ctx.src.count(e, "quest_poi") + ctx.src.count(e, "quest_poi_points"), "quest_poi + quest_poi_points")
            continue
        if not ctx.src.has_table(e, "quest_poi"):
            continue
        pts = defaultdict(list)
        for r in ctx.src.fetch(e, "quest_poi_points", ["questId", "poiId", "x", "y"]):
            pts[(r["questId"], r["poiId"])].append((r["x"], r["y"]))
        heads = set()
        for r in ctx.src.fetch(e, "quest_poi", ["questId", "poiId", "objIndex", "mapId", "mapAreaId", "floorId", "unk3", "unk4"]):
            if r["questId"] not in ctx.keys["quest_template"][e]:
                ctx.rule("R-ORPHAN-ROW", e, 1, "quest_poi.questId")
                continue
            key = (r["questId"], r["poiId"])
            heads.add(key)
            ver = (r["objIndex"], r["mapId"], r["mapAreaId"], r["floorId"], r["unk3"], r["unk4"], tuple(pts.get(key, ())))
            pois[(key, ver)] = pois.get((key, ver), 0) | BIT[e]
        for key, p in pts.items():
            if key not in heads:
                ctx.rule("R-ORPHAN-ROW", e, len(p), "quest_poi_points without quest_poi")
    ctx.out.insert("quest_poi", [{"quest_id": k[0], "poi_id": k[1], "expansion_mask": m, "objective_index": v[0], "map_id": v[1],
                                  "area_id": v[2], "floor_id": v[3], "unk_3": v[4], "unk_4": v[5]} for (k, v), m in pois.items()])
    ctx.out.insert("quest_poi_point", [{"quest_id": k[0], "poi_id": k[1], "expansion_mask": m, "point_index": i, "x": x, "y": y}
                                       for (k, v), m in pois.items() for i, (x, y) in enumerate(v[6])])


def build(ctx) -> None:
    per = {}
    kids = defaultdict(lambda: {e: [] for e in EXPS})
    for e in EXPS:
        per[e] = {r["entry"]: _template_row(ctx, e, r, kids) for r in ctx.src.fetch(e, "quest_template", SRC_COLS)}
    entities.write(ctx, "quest_template", per, "entry")
    for t, p in kids.items():
        sets.write(ctx, t, p)
    _relations(ctx)
    _pois(ctx)
