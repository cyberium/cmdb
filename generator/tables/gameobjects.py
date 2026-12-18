"""Gameobject templates (Pattern A): data0..23 split by the GameObjectInfo union of each core.

Fields that are references (lock, loot, linked trap, page text, gossip menu) become
columns; the other non-zero data stay in gameobject_template_data. The union layout
per type and expansion is recorded in meta_go_type_field.
"""
from __future__ import annotations

import re
from collections import defaultdict

from .. import merge_entities as entities
from .. import merge_sets as sets
from ..reader import ABSENT, BIT, EXPS, src

GO_REFS = {"lockId": "lock_id", "lootId": "loot_id", "linkedTrapId": "linked_trap_id", "linkedTrap": "linked_trap_id",
           "pageId": "page_text_id", "pageID": "page_text_id", "gossipID": "gossip_menu_id", "gossipId": "gossip_menu_id"}
REF_KEYS = {"linked_trap_id": "gameobject_template", "page_text_id": "page_text", "gossip_menu_id": "gossip_menu"}
SRC_COLS = (["entry", "type", "displayId", "name", "IconName", "OpeningText", "ClosingText", "faction", "flags", "ExtraFlags", "size",
             "mingold", "maxgold", "CustomData1", "StringId"] + [f"data{i}" for i in range(24)] + [f"questItem{i}" for i in range(1, 7)])


def go_layout(e: str) -> dict[int, dict[int, str]]:
    """{go_type: {data_index: field_name}} from the GameObjectInfo union of one core.

    GameObject.h declares two unions: the data0..23 view, then custom fields fed by other columns
    (trapCustom.triggerOn, summoningRitualCustom.delay come from CustomData1). Only the first
    declaration of a type is the data0..23 layout; a later one must never replace it.
    """
    text = (src.CORE_SRC[e] / "Entities/GameObject.h").read_text(errors="replace")
    out = {}
    for m in re.finditer(r"//\s*(\d+)\s+GAMEOBJECT_TYPE_\w+[^\n]*\n\s*struct\s*\{(.*?)\}\s*\w+;", text, re.S):
        fields = []
        for line in m.group(2).split("\n"):
            mm = re.match(r"\s*(?:uint32|int32|float)\s+(\w+)(?:\[(\d+)\])?\s*;", line)
            if mm:
                fields += [mm.group(1)] * int(mm.group(2) or 1)
        out.setdefault(int(m.group(1)), dict(enumerate(fields)))
    return out


def _data_fields(ctx, e, r, d, layout, kids, meta) -> None:
    """data0..23 of one row: references to columns of d, the rest to gameobject_template_data."""
    k = r["entry"]
    for i in range(24):
        v = r[f"data{i}"]
        fname = layout.get(i, f"data{i}")
        meta[(r["type"], i, fname)] |= BIT[e]
        tcol = GO_REFS.get(fname)
        if tcol:
            if v in (0, -1):
                if v == -1:
                    kids["gameobject_template_data"][e].append({"gameobject_id": k, "data_index": i, "value": v})
                else:
                    ctx.rule("R-NULL0", e, 1, f"gameobject_template.{tcol}")    # 0 = no reference
                continue
            key = REF_KEYS.get(tcol)
            if key and v not in ctx.keys[key][e]:
                # no FK target in this expansion: the value stays in its data slot (stored once, the column is NULL),
                # so the core reads the same slot (an orphan goober gossipID still opens a gossip window) (D35)
                ctx.rule("R-ORPHAN-RAW", e, 1, f"gameobject_template.{tcol}")
                kids["gameobject_template_data"][e].append({"gameobject_id": k, "data_index": i, "value": v})
                continue
            d[tcol] = v
            continue
        if fname == "autoCloseTime":
            # promoted to auto_close_ms (REAL): ms in 3.3.5; 1/65536 s in 1.12 / 2.4.3 -> raw * 1000 / 65536, a binary
            # fraction (65536 = 2^16), exact in a double and reversible on the whole 32-bit domain (D34)
            if v:
                if e in "vt":
                    ctx.rule("R-AUTOCLOSE", e, 1, "exact")
                d["auto_close_ms"] = v * 1000 / 65536 if e in "vt" else float(v)
            continue
        if v:
            kids["gameobject_template_data"][e].append({"gameobject_id": k, "data_index": i, "value": v})


def build(ctx) -> None:
    n = ctx.norm
    per = {}
    kids = defaultdict(lambda: {e: [] for e in EXPS})
    meta = defaultdict(int)
    for e in EXPS:
        layout = go_layout(e)
        for t, fields in layout.items():        # the whole layout, types without any row included (12, 21...)
            for i, f in fields.items():
                meta[(t, i, f)] |= BIT[e]
        rows = {}
        for r in ctx.src.fetch(e, "gameobject_template", SRC_COLS):
            if not 0 <= r["type"] <= 35:
                ctx.rule("R-ORPHAN-ROW", e, 1, "gameobject_template type > 35 (post-WotLK import)")
                continue
            k = r["entry"]
            d = {"entry": k, "go_type": r["type"], "display_id": r["displayId"], "name": r["name"],
                 "icon_name": n.txt(r["IconName"], e, "go.IconName"), "opening_text": n.txt(r["OpeningText"], e, "go.OpeningText"),
                 "closing_text": n.txt(r["ClosingText"], e, "go.ClosingText"), "faction": r["faction"],
                 "go_flags": ctx.flags.value("gameobject_template.go_flags", e, r),
                 "go_extra_flags": ctx.flags.value("gameobject_template.go_extra_flags", e, r),
                 "size": r["size"], "min_money_loot": r["mingold"], "max_money_loot": r["maxgold"],
                 "custom_data_1": r["CustomData1"], "string_id": n.ref(r["StringId"], "string_id", e, "go.StringId"),
                 "lock_id": None, "loot_id": None, "linked_trap_id": None, "page_text_id": None, "gossip_menu_id": None,
                 "auto_close_ms": None}
            _data_fields(ctx, e, r, d, layout.get(r["type"], {}), kids, meta)
            for i in range(1, 7):
                qi = r[f"questItem{i}"]
                if qi is not ABSENT and not ctx.src.empty_slot(e, "gameobject_template", r, (f"questItem{i}",)):
                    if qi in ctx.keys["item_template"][e]:
                        kids["gameobject_template_quest_item"][e].append({"gameobject_id": k, "slot": i, "item_id": qi})
                    else:
                        ctx.rule("R-ORPHAN-ROW", e, 1, "gameobject_template.questItem")
            rows[k] = d
        per[e] = rows
        if e == "v":
            continue
        for r in ctx.src.fetch(e, "gameobject_template_addon", ["Entry", "Artkit0", "Artkit1", "Artkit2", "Artkit3"]):
            if r["Entry"] not in rows:
                ctx.rule("R-ORPHAN-ROW", e, 1, "gameobject_template_addon.Entry")
                continue
            for i in range(4):
                if not ctx.src.empty_slot(e, "gameobject_template_addon", r, (f"Artkit{i}",)):
                    kids["gameobject_template_artkit"][e].append({"gameobject_id": r["Entry"], "slot": i, "artkit_id": r[f"Artkit{i}"]})
    ctx.rule("R-UNREAD", "v", ctx.src.count("v", "gameobject_template_addon"), "gameobject_template_addon")
    entities.write(ctx, "gameobject_template", per, "entry")
    for t, p in kids.items():
        sets.write(ctx, t, p)
    ctx.out.insert("meta_go_type_field", [
        {"go_type": t, "data_index": i, "expansion_mask": m, "field_name": f,
         "unit": "ms" if f == "autoCloseTime" else None,
         "ref_kind": "auto_close_ms" if f == "autoCloseTime" else GO_REFS.get(f)} for (t, i, f), m in meta.items()])
