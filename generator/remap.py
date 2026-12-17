"""Stage 2: identifiers re-allocated by content (D24), traced in meta_id_remap.

Only the content-addressed tables are remapped: `conditions` (one id per distinct
condition tuple; a logical condition keeps an id above its children, as
Conditions.cpp requires) and `creature_equipment` (one id per item triplet), plus
the personal vendor / trainer lists (id 1000000 + creature entry, vendors.py).
Spawn guids, game_tele ids, loot references, spawn groups are never remapped: an id
reused for something else in another expansion becomes another version.
"""
from __future__ import annotations

from collections import defaultdict

from .reader import ABSENT, BIT, EXPS

COND_FIRST_NEW = 9000000         # conditions whose legacy id is taken or below a child
COND_FIRST_OR = 9500000          # synthetic OR conditions (R-GOSSIP-OR)
EQUIP_FIRST_NEW = 9000000


class IdRemap:
    def __init__(self, ctx) -> None:
        self.ctx = ctx
        self.cond_of: dict[tuple, int] = {}       # (exp, legacy id) -> canonical condition id
        self.equip_of: dict[tuple, int] = {}      # (exp, legacy id) -> canonical equipment id
        self.or_conds: dict[tuple, int] = {}
        self.next_or = COND_FIRST_OR
        self.remaps: list[tuple] = []             # (source table, source id, expansion bit, target table, target id)

    def record(self, source_table, source_id, e, target_table, target_id) -> None:
        self.remaps.append((source_table, source_id, BIT[e], target_table, target_id))

    # ------------------------------------------------------------ conditions

    def build_conditions(self) -> None:
        ctx = self.ctx
        raw = {e: {r["condition_entry"]: r for r in ctx.src.fetch(
            e, "conditions", ["condition_entry", "type", "value1", "value2", "value3", "value4", "flags", "comments"])}
            for e in EXPS}
        depth: dict[tuple, int] = {}

        def kids(r):
            t = r["type"]
            if t == -3:
                return [r["value1"]]
            if t in (-1, -2):
                return [r["value1"], r["value2"]] + [v for v in (r["value3"], r["value4"]) if v]
            return []

        def dep(e, i, stack=()):
            if (e, i) in depth:
                return depth[(e, i)]
            ks = [k for k in kids(raw[e][i]) if k in raw[e] and k not in stack]
            d = 1 + max(dep(e, k, stack + (i,)) for k in ks) if ks else 0
            depth[(e, i)] = d
            return d

        for e in EXPS:
            for i in raw[e]:
                dep(e, i)
        canon = self.cond_of
        taken: dict[int, tuple] = {}
        by_tuple: dict[tuple, int] = {}
        comments: dict[tuple, list] = defaultdict(list)         # tuple -> [(exp order, legacy id, comment)]
        next_id = COND_FIRST_NEW
        # leaves first: a logical condition is addressed by the canonical ids of its children
        for d in sorted(set(depth.values())):
            pend: dict[tuple, list] = defaultdict(list)
            for (e, i), dd in depth.items():
                if dd != d:
                    continue
                r = raw[e][i]
                vals = [r["value1"], r["value2"], r["value3"], r["value4"]]
                if r["type"] < 0:
                    n = 1 if r["type"] == -3 else 4
                    vals = [canon.get((e, v), v) if (j < n and v) else v for j, v in enumerate(vals)]
                tup = (r["type"], *vals, ctx.flags.value("conditions.flags", e, r))
                pend[tup].append((e, i))
                if r["comments"]:
                    comments[tup].append((EXPS.index(e), i, r["comments"]))
            for tup, members in sorted(pend.items(), key=lambda kv: min(m[1] for m in kv[1])):
                if tup in by_tuple:
                    cid = by_tuple[tup]
                else:
                    # keep a legacy id (most recent expansion first) if free and above every child
                    cid = None
                    kid_ids = [v for v in tup[1:5] if v] if tup[0] < 0 else []
                    for e, i in sorted(members, key=lambda m: (-BIT[m[0]], m[1])):
                        if i not in taken and all(k < i for k in kid_ids):
                            cid = i
                            break
                    if cid is None:
                        cid, next_id = next_id, next_id + 1
                    taken[cid] = tup
                    by_tuple[tup] = cid
                for e, i in members:
                    canon[(e, i)] = cid
                    if cid != i:
                        ctx.rule("R-COND", e, 1, "conditions")
                        self.record("conditions", i, e, "conditions", cid)
        ctx.out.insert("conditions", [{"id": cid, "condition_type": t[0], "value_1": t[1], "value_2": t[2], "value_3": t[3],
                                       "value_4": t[4], "flags": t[5], "comment": self._comment(comments.get(t, []))}
                                      for t, cid in by_tuple.items()])

    def _comment(self, found: list) -> str | None:
        """Every distinct comment of the source rows merged on one tuple, in source order (v, t, w, legacy id),
        one per line; the extra ones are counted (R-COND-COMMENT)."""
        out: list[str] = []
        for x, _, c in sorted(found):
            if c not in out:
                if out:
                    self.ctx.rule("R-COND-COMMENT", EXPS[x], 1, "conditions.comments")
                out.append(c)
        return "\n".join(out) or None

    def cond(self, v, e, detail):
        """Legacy condition id -> canonical id; 0 -> NULL; unknown -> NULL (counted)."""
        if v is ABSENT or v is None:
            return v
        if v == 0:
            self.ctx.rule("R-NULL0", e, 1, detail)
            return None
        if (e, v) not in self.cond_of:
            self.ctx.rule("R-ORPHAN-REF", e, 1, detail)
            return None
        return self.cond_of[(e, v)]

    def or_condition(self, ids: list[int]) -> int:
        """Synthetic CONDITION_OR (-2) over canonical ids; its id is above its children (Conditions.cpp)."""
        t = (-2, ids[0], ids[1], ids[2] if len(ids) > 2 else 0, ids[3] if len(ids) > 3 else 0, 0)
        if t not in self.or_conds:
            self.or_conds[t] = self.next_or
            self.next_or += 1
            self.ctx.out.insert("conditions", [{"id": self.or_conds[t], "condition_type": -2, "value_1": t[1], "value_2": t[2],
                                                "value_3": t[3], "value_4": t[4], "flags": 0,
                                                "comment": "cmdb: OR of gossip_menu rows merged (R-GOSSIP-OR)"}])
        return self.or_conds[t]

    # ------------------------------------------------------------ equipment

    def build_equipment(self) -> None:
        ctx, n = self.ctx, self.ctx.norm
        members = defaultdict(list)
        raw_cols = [f"{c}{i}" for c in ("equipmodel", "equipinfo", "equipslot") for i in (1, 2, 3)]
        for e in EXPS:
            for r in ctx.src.fetch(e, "creature_equip_template", ["entry", "equipentry1", "equipentry2", "equipentry3"]):
                t = tuple(n.ref(r[f"equipentry{i}"], "item_template", e, "creature_equip_template.equipentry") for i in (1, 2, 3))
                members[t].append((e, r["entry"], "creature_equip_template"))
            # 2.4.3 deprecated format still read by its core (Creature::LoadEquipment falls back on it): display id, packed
            # item info and slot per hand; the core uses it only for an id absent from creature_equip_template (D34)
            normal = {i for (ee, i, _) in (m for ms in members.values() for m in ms) if ee == e}
            for r in ctx.src.fetch(e, "creature_equip_template_raw", ["entry"] + raw_cols):
                if r["entry"] in normal:
                    continue                                   # shadowed by the normal row in the core: never read
                for c in raw_cols:
                    if r[c] == 0:
                        ctx.rule("R-NULL0", e, 1, f"creature_equip_template_raw.{c}")
                t = ("raw",) + tuple(r[c] or None for c in raw_cols)
                members[t].append((e, r["entry"], "creature_equip_template_raw"))
        by_tuple: dict[tuple, int] = {}
        taken = set()
        nxt = EQUIP_FIRST_NEW
        for t, ms in sorted(members.items(), key=lambda kv: min(m[1] for m in kv[1])):
            cid = None
            for e, i, _ in sorted(ms, key=lambda m: (-BIT[m[0]], m[1])):
                if i not in taken:
                    cid = i
                    break
            if cid is None:
                cid, nxt = nxt, nxt + 1
            taken.add(cid)
            by_tuple[t] = cid
            for e, i, st in ms:
                self.equip_of[(e, i)] = cid
                if cid != i:
                    ctx.rule("R-EQUIP", e, 1, st)
                    self.record(st, i, e, "creature_equipment", cid)
        rows = []
        for t, cid in by_tuple.items():
            if t[0] == "raw":
                rows.append({"id": cid, "main_hand_item_id": None, "off_hand_item_id": None, "ranged_item_id": None,
                             **{f"raw_{k}_{i}": t[1 + 3 * j + (i - 1)] for j, k in enumerate(("display_id", "info", "slot"))
                                for i in (1, 2, 3)}})
            else:
                rows.append({"id": cid, "main_hand_item_id": t[0], "off_hand_item_id": t[1], "ranged_item_id": t[2],
                             **{f"raw_{k}_{i}": None for k in ("display_id", "info", "slot") for i in (1, 2, 3)}})
        ctx.out.insert("creature_equipment", rows)

    def equip(self, v, e, detail):
        """Legacy equipment id -> canonical id; 0 -> NULL; unknown -> NULL (counted)."""
        if v is ABSENT or v is None:
            return v
        if v == 0:
            self.ctx.rule("R-NULL0", e, 1, detail)
            return None
        if (e, v) not in self.equip_of:
            self.ctx.rule("R-ORPHAN-REF", e, 1, detail)
            return None
        return self.equip_of[(e, v)]

    def has_equip(self, e, v) -> bool:
        return (e, v) in self.equip_of

    # ------------------------------------------------------------ meta_id_remap

    def write(self) -> None:
        seen, rows = set(), []
        for st, si, eb, tt, ti in self.remaps:
            if (st, si, eb) not in seen:
                seen.add((st, si, eb))
                rows.append({"source_table": st, "source_id": si, "expansion_bit": eb, "target_table": tt, "target_id": ti})
        self.ctx.out.insert("meta_id_remap", rows)
