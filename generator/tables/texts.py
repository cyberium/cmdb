"""Texts: broadcast_text, npc_text (option lists, D25), gossip menus, page texts, points of interest, greetings.

broadcast_text is the only text store (D9d). A version of a broadcast_text exists in an expansion only when the source of
that expansion has it, or makes it through an identical npc_text option (D46); its attributes are those of that
expansion, never copied from another one. An npc_text option (legacy texts of npc_text) is resolved by exact match on
texts, language, emotes and delays (`_bt_key`), deterministically (D46):
  1. R-BTEXT     a broadcast_text of the source of the expansion with that content: the best translated one (D53: most
                 locales, then most translated fields, for these English texts; generator/locales.bt_scores), then the
                 smallest id;
  2. R-BTEXT-EXT else a Blizzard broadcast_text (id < 1000000) of another expansion with that content, absent from the
                 source of this expansion and not the target of an npc_text_broadcast_text option of this expansion (that
                 reference stays orphan, R-ORPHAN-KEPT): the best translated, then the smallest id; its version in this
                 expansion is made from the
                 option (matched columns) with the neutral value (0) in every other column (chat type, condition, emotes
                 id, flags, sounds): nothing of another expansion is copied;
  3. R-BTEXT-NEW else the synthetic broadcast_text of that content (>= 1000000, meta_id_range), one id per content,
                 given in order of first need (expansions v, t, w; npc_text ID; slot), same neutral values.
An npc_text_broadcast_text option keeps its broadcast_text id as is; a target absent from the source of its expansion
stays absent there (R-ORPHAN-KEPT): the core of that expansion shows the option empty, as it does with the source.
The generator stops if one id would need two different contents in one expansion (never the case on the snapshot).
"""
from __future__ import annotations

from collections import defaultdict

from .. import merge_sets as sets
from ..locales import bt_scores
from ..normalize import same
from ..reader import BIT, EXPS

SYNTHETIC_BTEXT = 1000000
D53_DETAIL = "npc_text option, better translated than the smallest id (D53)"
BT_SRC = ["Id", "Text", "Text1", "ChatTypeID", "LanguageID", "ConditionID", "EmotesID", "Flags",
          "SoundEntriesID1", "SoundEntriesID2", "EmoteID1", "EmoteID2", "EmoteID3", "EmoteDelay1", "EmoteDelay2", "EmoteDelay3"]
# columns of a broadcast_text version that an npc_text option does not carry: neutral in a version made from an option
BT_NEUTRAL = {"chat_type": 0, "player_condition_id": 0, "emotes_id": 0, "flags": 0, "sound_id_1": 0, "sound_id_2": 0}


def _bt_key(r) -> tuple:
    """Exact-match key of a broadcast_text version (D9d)."""
    return (r["text_male"], r["text_female"], r["language_id"], r["emote_id_1"], r["emote_id_2"], r["emote_id_3"],
            r["emote_delay_1"], r["emote_delay_2"], r["emote_delay_3"])


def _from_key(bid: int, k: tuple) -> dict:
    """A broadcast_text version made from an npc_text option: matched columns from it, the others neutral (D46)."""
    return {"broadcast_text_id": bid, "text_male": k[0], "text_female": k[1], "language_id": k[2],
            "emote_id_1": k[3], "emote_id_2": k[4], "emote_id_3": k[5],
            "emote_delay_1": k[6], "emote_delay_2": k[7], "emote_delay_3": k[8], **BT_NEUTRAL}


class BroadcastTexts:
    """broadcast_text versions per expansion, with the exact-match index of the sources used by npc_text options."""

    def __init__(self, ctx) -> None:
        self.ctx = ctx
        n = ctx.norm
        self.per = {}
        for e in EXPS:
            self.per[e] = []
            for r in ctx.src.fetch(e, "broadcast_text", BT_SRC):
                self.per[e].append({
                    "broadcast_text_id": r["Id"], "text_male": n.txt(r["Text"], e, "broadcast_text.Text"),
                    "text_female": n.txt(r["Text1"], e, "broadcast_text.Text1"), "chat_type": r["ChatTypeID"],
                    "language_id": r["LanguageID"], "player_condition_id": r["ConditionID"], "emotes_id": r["EmotesID"],
                    "flags": ctx.flags.value("broadcast_text_version.flags", e, r), "sound_id_1": r["SoundEntriesID1"], "sound_id_2": r["SoundEntriesID2"],
                    "emote_id_1": r["EmoteID1"], "emote_id_2": r["EmoteID2"], "emote_id_3": r["EmoteID3"],
                    "emote_delay_1": r["EmoteDelay1"], "emote_delay_2": r["EmoteDelay2"], "emote_delay_3": r["EmoteDelay3"]})
        self.src_ids = {e: {r["broadcast_text_id"] for r in self.per[e]} for e in EXPS}
        self.index = defaultdict(lambda: defaultdict(set))   # exact-match key -> {Blizzard id: {exp whose source has it}}
        for e in EXPS:
            for r in self.per[e]:
                self.index[_bt_key(r)][r["broadcast_text_id"]].add(e)
        self.made = {e: {} for e in EXPS}    # id -> key of the versions made from an option in e (R-BTEXT-EXT, R-BTEXT-NEW)
        self.orphan_targets = {e: set() for e in EXPS}       # set by _npc_text_options before any resolve()
        self.ref_only: set[int] = set()      # referenced ids absent from every source (identity row only)
        self.synth: dict[tuple, int] = {}
        self.next_id = SYNTHETIC_BTEXT
        self.score = bt_scores(ctx, self.per)            # D53: translations of each id for a given English text

    def best(self, ids, k) -> int:
        """D53: among identical Blizzard broadcast_texts, the best translated (most locales, then most translated
        fields, for the option's texts), then the smallest id."""
        return min(ids, key=lambda b: (*(-x for x in self.score(b, k[0], k[1])), b))

    def _make(self, e, bid, k) -> None:
        if bid in self.made[e]:
            if self.made[e][bid] != k:
                raise ValueError(f"broadcast_text {bid} would need two contents in expansion {e} (D46): decide by hand")
            return
        self.made[e][bid] = k
        self.per[e].append(_from_key(bid, k))
        self.ctx.keys["broadcast_text"][e].add(bid)

    def resolve(self, e, k) -> int:
        """broadcast_text id of an npc_text option of expansion e with exact-match key `k` (rules in the module doc)."""
        rule = self.ctx.rule
        cands = self.index.get(k, {})
        same_exp = [b for b, es in cands.items() if e in es]
        if same_exp:
            bid = self.best(same_exp, k)
            rule("R-BTEXT", e, 1, "npc_text option" if bid == min(same_exp) else D53_DETAIL)
            return bid
        usable = [b for b in cands if b not in self.src_ids[e] and b not in self.orphan_targets[e]]
        taken = [b for b in usable if self.made[e].get(b, k) != k]
        if taken:
            raise ValueError(f"broadcast_text {min(taken)} would need two contents in expansion {e} (D46): decide by hand")
        if usable:
            bid = self.best(usable, k)
            self._make(e, bid, k)
            rule("R-BTEXT-EXT", e, 1, "npc_text option" if bid == min(usable) else D53_DETAIL)
            return bid
        if k not in self.synth:
            self.synth[k] = self.next_id
            self.next_id += 1
        bid = self.synth[k]
        self._make(e, bid, k)
        rule("R-BTEXT-NEW", e, 1, "npc_text option")
        return bid

    def ids(self) -> list[int]:
        """Every id of the identity table broadcast_text."""
        return sorted({r["broadcast_text_id"] for e in EXPS for r in self.per[e]} | self.ref_only)


def _npc_text_options(ctx, bt):
    """Option rows and heads of npc_text (legacy texts) and npc_text_broadcast_text, per expansion."""
    n = ctx.norm
    opts = {e: [] for e in EXPS}
    heads = {e: [] for e in EXPS}
    legacy_cols = (["ID"] + [f"text{i}_0" for i in range(8)] + [f"text{i}_1" for i in range(8)] + [f"lang{i}" for i in range(8)]
                   + [f"prob{i}" for i in range(8)] + [f"em{i}_{j}" for i in range(8) for j in range(6)])
    linked = {}
    for e in EXPS:              # first the references: their orphan targets are never made in their expansion
        linked[e] = ctx.src.fetch(e, "npc_text_broadcast_text",
                                  ["Id"] + [f"Prob{i}" for i in range(8)] + [f"BroadcastTextId{i}" for i in range(8)])
        for r in linked[e]:
            for i in range(8):
                b = r[f"BroadcastTextId{i}"]
                if b not in bt.src_ids[e] and not (b == 0 and r[f"Prob{i}"] == 0):
                    bt.orphan_targets[e].add(b)
    for e in EXPS:
        for r in sorted(ctx.src.fetch(e, "npc_text", legacy_cols), key=lambda r: r["ID"]):
            heads[e].append(r["ID"])
            for i in range(8):
                ems = [r[f"em{i}_{j}"] for j in range(6)]
                if ctx.src.empty_slot(e, "npc_text", r, [f"text{i}_0", f"text{i}_1", f"lang{i}", f"prob{i}"]
                                      + [f"em{i}_{j}" for j in range(6)]):
                    continue
                # R-EMPTY counted on stored options only (an empty slot is R-EMPTYSLOT)
                t0, t1 = n.txt(r[f"text{i}_0"], e, "npc_text.text"), n.txt(r[f"text{i}_1"], e, "npc_text.text")
                k = (t0, t1, r[f"lang{i}"], ems[1], ems[3], ems[5], ems[0], ems[2], ems[4])
                opts[e].append((r["ID"], i, bt.resolve(e, k), r[f"prob{i}"]))
    every = set().union(*bt.src_ids.values())
    for e in EXPS:
        for r in linked[e]:
            heads[e].append(r["Id"])
            for i in range(8):
                b = r[f"BroadcastTextId{i}"]
                if ctx.src.empty_slot(e, "npc_text_broadcast_text", r, (f"BroadcastTextId{i}", f"Prob{i}")):
                    continue
                if b not in bt.src_ids[e]:       # kept as is: no version in e, the core of e shows the option empty
                    ctx.rule("R-ORPHAN-KEPT", e, 1, "npc_text_broadcast_text option")
                    if b not in every:
                        bt.ref_only.add(b)
                opts[e].append((r["Id"], i, b, r[f"Prob{i}"]))
    return opts, heads


def _npc_texts(ctx, opts, heads) -> None:
    """A version of an npc_text = its whole option list (D25)."""
    lists = {e: {} for e in EXPS}
    for e in EXPS:
        for npc_text_id, slot, bid, prob in opts[e]:
            lists[e].setdefault(npc_text_id, []).append((slot, bid, prob))
        for h in heads[e]:
            lists[e].setdefault(h, [])
    ver = defaultdict(int)
    for e in EXPS:
        for i, lst in lists[e].items():
            ver[(i, tuple(sorted(lst)))] |= BIT[e]
    ctx.out.insert("npc_text", [{"id": i} for i in sorted({i for i, _ in ver})])
    ctx.out.insert("npc_text_version", [{"npc_text_id": i, "expansion_mask": m} for (i, _), m in ver.items()])
    ctx.out.insert("npc_text_option", [{"npc_text_id": i, "expansion_mask": m, "slot": s, "broadcast_text_id": b, "probability": p}
                                       for (i, lst), m in ver.items() for s, b, p in lst])


def _gossip_order(ctx, e: str, kept: set) -> dict:
    """menu -> its text ids in the order the core of `e` prefers them (Player::GetGossipTextId): the greatest
    condition_id met (first row loaded on a tie), else the last unconditional row loaded; rows are loaded in primary
    key order (entry, text_id, script_id), an unknown condition is loaded as none. Rows of one text (R-GOSSIP-OR) must
    be next to each other in that order, or no single row could stand for them."""
    conds = {r["condition_entry"] for r in ctx.src.fetch(e, "conditions", ["condition_entry"])}
    rows = defaultdict(list)
    for r in sorted(ctx.src.fetch(e, "gossip_menu", ["entry", "text_id", "script_id", "condition_id"]),
                    key=lambda r: (r["entry"], r["text_id"], r["script_id"])):
        if (r["entry"], r["text_id"]) in kept:
            rows[r["entry"]].append((r["condition_id"] if r["condition_id"] in conds else 0, r["text_id"]))
    order = {}
    for m, lst in rows.items():
        texts: list[int] = []
        for i in sorted(range(len(lst)), key=lambda i: (0, -lst[i][0], i) if lst[i][0] else (1, -i)):
            t = lst[i][1]
            if texts and texts[-1] == t:
                continue
            if t in texts:
                raise ValueError(f"gossip_menu {m} ({e}): the rows of text {t} are not next to each other in the order "
                                 "of the core, one row cannot stand for them (R-GOSSIP-OR)")
            texts.append(t)
        order[m] = texts
    return order


def _merged_order(lists: list[list]) -> list | None:
    """One order of the union of the items that keeps each list's order (most preferred first; ties: smallest item),
    or None when the lists contradict each other."""
    succ, npred = defaultdict(set), defaultdict(int)
    nodes = {x for lst in lists for x in lst}
    for lst in lists:
        for a, b in zip(lst, lst[1:]):
            if b not in succ[a]:
                succ[a].add(b)
                npred[b] += 1
    key = lambda x: (x[0], x[1] is not None, x[1] or 0)      # noqa: E731  (text id, condition id or none)
    ready, out = sorted((x for x in nodes if not npred[x]), key=key), []
    while ready:
        x = ready.pop(0)
        out.append(x)
        for b in succ[x]:
            npred[b] -= 1
            if not npred[b]:
                ready.append(b)
        ready.sort(key=key)
    return out if len(out) == len(nodes) else None


def _gossip_check_order(ctx, per) -> None:
    """gossip_menu_text.check_order (R-GOSSIP-ORDER, D70): the order the cores read in the legacy condition ids, which
    the re-allocated ids no longer keep, written as a list tried from 1 up (the first met is shown). One list per menu
    over its rows (text, condition) of every expansion when the expansions agree, so that identical rows still merge;
    else one list per expansion."""
    cond = {e: {(d["gossip_menu_id"], d["npc_text_id"]): d["condition_id"] for d in per[e]} for e in EXPS}
    pref = {e: _gossip_order(ctx, e, set(cond[e])) for e in EXPS}
    rank = {}
    for m in sorted({m for e in EXPS for m in pref[e]}):
        lists = {e: [(t, cond[e][(m, t)]) for t in pref[e][m]] for e in EXPS if m in pref[e]}
        merged = _merged_order(list(lists.values()))
        for e, lst in lists.items():
            ref = merged if merged is not None else lst
            for x in lst:
                rank[(m, x[0], e)] = ref.index(x) + 1
    for e in EXPS:
        for d in per[e]:
            d["check_order"] = rank[(d["gossip_menu_id"], d["npc_text_id"], e)]
        ctx.rule("R-GOSSIP-ORDER", e, len(per[e]), "gossip_menu_text.check_order")


def _gossip(ctx) -> None:
    n = ctx.norm
    sets.identity(ctx, "gossip_menu", "gossip_menu")
    per = n.rows("gossip_menu", {"gossip_menu_id": ("entry", same), "npc_text_id": ("text_id", n.need("npc_text", "gossip_menu.text_id")),
                                 "condition_id": ("condition_id", n.condition("gossip_menu.condition_id"))})
    for e in EXPS:   # rows differing only by the dropped script_id: one row, OR of their conditions
        grp = defaultdict(list)
        for d in per[e]:
            grp[(d["gossip_menu_id"], d["npc_text_id"])].append(d)
        out = []
        for k, lst in grp.items():
            if len(lst) > 1:
                cs = sorted(d["condition_id"] for d in lst)
                c = None if None in cs else ctx.ids.or_condition(cs)
                ctx.rule("R-GOSSIP-OR", e, len(lst), "gossip_menu rows differing only by script_id")
                out.append({"gossip_menu_id": k[0], "npc_text_id": k[1], "condition_id": c})
            else:
                out.append(lst[0])
        per[e] = out
    _gossip_check_order(ctx, per)
    sets.write(ctx, "gossip_menu_text", per)

    def action_menu(v, e, r):
        if v == -1:                                  # close the gossip: action_closes_gossip = 1
            ctx.rule("R-SIGN", e, 1, "gossip_menu_option.action_menu_id")
            return None
        return n.ref(v, "gossip_menu", e, "gossip_menu_option.action_menu_id")     # 0 -> NULL (R-NULL0)
    sets.write(ctx, "gossip_menu_option", n.rows("gossip_menu_option", {
        "gossip_menu_id": ("menu_id", same), "option_index": ("id", same), "option_icon": ("option_icon", same),
        "option_text": ("option_text", n.ntext("gossip_menu_option.option_text")),
        "option_broadcast_text_id": ("option_broadcast_text", n.opt("broadcast_text", "gossip_menu_option.option_broadcast_text")),
        "option_type": ("option_id", same), "required_npc_flags": ("npc_option_npcflag", ctx.flags.fn("gossip_menu_option.required_npc_flags")),
        "action_menu_id": ("action_menu_id", action_menu),
        "action_closes_gossip": ("action_menu_id", lambda v, e, r: 1 if v == -1 else 0),
        "action_poi_id": ("action_poi_id", n.opt("point_of_interest", "gossip_menu_option.action_poi_id")),
        "box_coded": ("box_coded", n.boolv("gossip_menu_option.box_coded", positive=False)), "box_money": ("box_money", same), "box_text": ("box_text", n.ntext("gossip_menu_option.box_text")),
        "box_broadcast_text_id": ("box_broadcast_text", n.opt("broadcast_text", "gossip_menu_option.box_broadcast_text")),
        "condition_id": ("condition_id", n.condition("gossip_menu_option.condition_id"))}))


def _poi_icon(ctx):
    """R-POI-ICON: enum Poi_Icon of 1.12 / 2.4.3 -> the 3.3.5a numbering (ICON_POI_BLANK inserted at 0): k -> k + 1
    for k < 15, 15 -> 0, 16+ unchanged (bijective; the 1.12 / 2.4.3 core applies the inverse)."""
    def fn(v, e, r):
        if e == "w" or v is None or v >= 16:
            return v
        ctx.rule("R-POI-ICON", e, 1, "points_of_interest.icon")
        return 0 if v == 15 else v + 1
    return fn


def build(ctx) -> None:
    n = ctx.norm
    bt = BroadcastTexts(ctx)
    opts, heads = _npc_text_options(ctx, bt)
    ctx.out.insert("broadcast_text", [{"id": i} for i in bt.ids()])
    sets.write(ctx, "broadcast_text_version", bt.per)
    _npc_texts(ctx, opts, heads)
    _gossip(ctx)
    sets.identity(ctx, "page_text", "page_text")
    sets.write(ctx, "page_text_version", n.rows("page_text", {
        "page_text_id": ("entry", same), "text": ("text", same), "next_page_id": ("next_page", n.opt("page_text", "page_text.next_page"))}))
    sets.identity(ctx, "point_of_interest", "point_of_interest")
    sets.write(ctx, "point_of_interest_version", n.rows("points_of_interest", {
        "point_of_interest_id": ("entry", same), "pos_x": ("x", same), "pos_y": ("y", same), "icon": ("icon", _poi_icon(ctx)),
        "flags": ("flags", ctx.flags.fn("point_of_interest_version.flags")), "importance": ("data", same), "icon_name": ("icon_name", same)}))
    for tbl, typ, idcol, key in (("creature_quest_greeting", 0, "creature_id", "creature_template"),
                                 ("gameobject_quest_greeting", 1, "gameobject_id", "gameobject_template")):
        sets.write(ctx, tbl, n.rows("questgiver_greeting", {
            idcol: ("Entry", n.need(key, f"questgiver_greeting type {typ}")), "text": ("Text", same),
            "emote_id": ("EmoteId", same), "emote_delay_ms": ("EmoteDelay", same)}, where=f"WHERE Type = {typ}"))
    sets.write(ctx, "trainer_greeting", n.rows("trainer_greeting", {
        "creature_id": ("Entry", n.need("creature_template", "trainer_greeting.Entry")), "text": ("Text", same)}))
