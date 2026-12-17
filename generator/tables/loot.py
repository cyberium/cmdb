"""Loot (D27): the 12 *_loot_template become loot_item (an item) and loot_reference_link (a call
to a loot_reference, `occurrence` canonical when a reference is called twice)."""
from __future__ import annotations

from collections import defaultdict

from .. import merge_sets as sets
from ..normalize import same
from ..reader import ABSENT, EXPS

LOOT_SRC = {"creature": "creature_loot_template", "disenchant": "disenchant_loot_template", "fishing": "fishing_loot_template",
            "gameobject": "gameobject_loot_template", "item": "item_loot_template", "mail": "mail_loot_template",
            "milling": "milling_loot_template", "pickpocketing": "pickpocketing_loot_template", "prospecting": "prospecting_loot_template",
            "reference": "reference_loot_template", "skinning": "skinning_loot_template", "spell": "spell_loot_template"}
SRC_COLS = ["entry", "item", "ChanceOrQuestChance", "groupid", "mincountOrRef", "maxcount", "condition_id", "comments"]


def _occurrence_order(x) -> tuple:
    return (x["group_id"], x["chance"], x["max_count"], x["condition_id"] or 0, x["comment"] or "")


def build(ctx) -> None:
    n = ctx.norm
    sets.identity(ctx, "loot_reference", "loot_reference")
    sets.write(ctx, "loot_reference_name", n.rows("reference_loot_template_names", {"loot_reference_id": ("entry", same), "name": ("name", same)}))
    items = {e: [] for e in EXPS}
    links = {e: [] for e in EXPS}
    for e in EXPS:
        for lt, tbl in LOOT_SRC.items():
            if lt == "spell" and e == "v":
                ctx.rule("R-UNREAD", e, ctx.src.count(e, "spell_loot_template"), "spell_loot_template")
                continue
            occ = defaultdict(list)
            for r in ctx.src.fetch(e, tbl, SRC_COLS):
                ch = r["ChanceOrQuestChance"]
                nq = 1 if ch < 0 else 0
                if nq:
                    ctx.rule("R-SIGN", e, 1, "loot ChanceOrQuestChance < 0")
                c = n.cond(r["condition_id"], e, f"{tbl}.condition_id")
                com = n.txt(r["comments"], e, "loot.comments") if r["comments"] is not ABSENT else None
                if r["mincountOrRef"] < 0:
                    ref_id = -r["mincountOrRef"]
                    ctx.rule("R-SIGN", e, 1, "loot mincountOrRef < 0")
                    if ref_id not in ctx.keys["loot_reference"][e]:
                        ctx.rule("R-ORPHAN-ROW", e, 1, "loot reference to missing reference_loot_template")
                        continue
                    # the item value of a reference row is read for grouped references (LootMgr IsItemAlreadyIn,
                    # HasQuestForItem): kept; NULL when it is the reference id itself (the usual placeholder)
                    ph = r["item"]
                    if ph == ref_id:
                        ctx.rule("R-LOOTREF", e, 1, "placeholder item = reference id")
                        ph = None
                    occ[(r["entry"], ref_id)].append({"loot_type": lt, "loot_id": r["entry"], "loot_reference_id": ref_id,
                                                      "chance": abs(ch), "needs_quest": nq, "group_id": r["groupid"],
                                                      "max_count": r["maxcount"], "condition_id": c, "comment": com,
                                                      "placeholder_item_id": ph})
                else:
                    if r["item"] not in ctx.keys["item_template"][e]:
                        ctx.rule("R-ORPHAN-ROW", e, 1, f"{tbl}.item")
                        continue
                    items[e].append({"loot_type": lt, "loot_id": r["entry"], "item_id": r["item"], "chance": abs(ch), "needs_quest": nq,
                                     "group_id": r["groupid"], "min_count": r["mincountOrRef"], "max_count": r["maxcount"],
                                     "condition_id": c, "comment": com})
            for lst in occ.values():
                lst.sort(key=_occurrence_order)
                for i, x in enumerate(lst):
                    x["occurrence"] = i
                    links[e].append(x)
    sets.write(ctx, "loot_item", items)
    sets.write(ctx, "loot_reference_link", links)
