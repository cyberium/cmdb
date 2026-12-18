"""Vendor and trainer lists: shared templates keep their id, personal lists (npc_vendor, npc_trainer)
get the id 1000000 + creature entry (R-LIST, meta_id_remap); creature -> list links merged with the
template links found in creature_template (ctx.list_links)."""
from __future__ import annotations

from .. import merge_sets as sets
from ..reader import ABSENT, EXPS

PERSONAL_LIST = 1000000
VENDOR_SRC = ["entry", "item", "maxcount", "incrtime", "slot", "condition_id", "comments", "ExtendedCost"]
TRAINER_SRC = ["entry", "spell", "spellcost", "reqskill", "reqskillvalue", "reqlevel", "ReqAbility1", "ReqAbility2", "ReqAbility3",
               "condition_id"]


def _vendor_row(ctx, e, lid, r, c):
    if r["item"] not in ctx.keys["item_template"][e]:
        return None
    return {"vendor_list_id": lid, "item_id": r["item"], "extended_cost": 0 if r["ExtendedCost"] is ABSENT else r["ExtendedCost"],
            "max_count": r["maxcount"], "restock_sec": r["incrtime"], "slot": r["slot"], "condition_id": c,
            "comment": ctx.norm.txt(r["comments"], e, "vendor.comments")}


def _trainer_row(ctx, e, lid, r, c):
    if r["spell"] not in ctx.keys["spell"][e]:
        return None
    return {"trainer_list_id": lid, "spell_id": r["spell"], "spell_cost": r["spellcost"], "required_skill": r["reqskill"],
            "required_skill_value": r["reqskillvalue"], "required_level": r["reqlevel"], "required_ability_1": r["ReqAbility1"],
            "required_ability_2": r["ReqAbility2"], "required_ability_3": r["ReqAbility3"], "condition_id": c}


def build(ctx) -> None:
    for kind, tpl, own, cols, make, target in (
            ("vendor", "npc_vendor_template", "npc_vendor", VENDOR_SRC, _vendor_row, ("item", "vendor_list_item")),
            ("trainer", "npc_trainer_template", "npc_trainer", TRAINER_SRC, _trainer_row, ("spell", "trainer_list_spell"))):
        lst = f"{kind}_list"
        sets.identity(ctx, lst, lst)
        per = {e: [] for e in EXPS}
        links = {e: [] for e in EXPS}
        for e in EXPS:
            for tbl, personal in ((tpl, False), (own, True)):
                seen_owner = set()
                for r in ctx.src.fetch(e, tbl, cols):
                    lid = r["entry"] + PERSONAL_LIST if personal else r["entry"]
                    if personal:
                        if r["entry"] not in ctx.keys["creature_template"][e]:
                            ctx.rule("R-ORPHAN-ROW", e, 1, f"{tbl}.entry")
                            continue
                        if r["entry"] not in seen_owner:
                            seen_owner.add(r["entry"])
                            links[e].append({"creature_id": r["entry"], f"{lst}_id": lid})
                            ctx.rule("R-LIST", e, 1, f"{tbl} personal list")
                            ctx.ids.record(tbl, r["entry"], e, lst, lid)
                    c = ctx.norm.cond(r["condition_id"], e, f"{tbl}.condition_id")
                    row = make(ctx, e, lid, r, c)
                    if row is None:
                        ctx.rule("R-ORPHAN-ROW", e, 1, f"{tbl}.{target[0]}")
                        continue
                    per[e].append(row)
        sets.write(ctx, target[1], per)
        template_links = ctx.list_links[f"creature_{lst}"]
        for e in EXPS:
            links[e] += template_links[e]
        sets.write(ctx, f"creature_{lst}", links)
