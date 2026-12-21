#!/usr/bin/env python3
"""Audit of a cmdb database (D23): correct and complete for every expansion.

    python3 -I tools/audit.py [base]                  # default: out/cmdb.sqlite (generator/build.py), with the sources
    python3 -I tools/audit.py --invariants [base]     # the format only, without the sources (db/, updates, releases)

Correct : SQL foreign keys; per-expansion references (a row of mask m only points to
          entities present in every expansion of m, Pattern A effective values included; a reference kept
          orphan must be the same orphan in the source of that expansion, R-ORPHAN-KEPT);
          non-overlapping versions and overrides; logical conditions (children below their parent and present,
          value_3 / value_4 and NOT included); per-expansion loot group sums equal to the sources'; every flag
          value valid for its expansion (registry schema/flags, D7 / D31; runtime states in templates and
          static-flag gaps reported, Q4 / Q7); [9] the meta_* contract tables equal to their source of truth
          (DDL contract rows, frozen override bits schema/override_bits.py, flag registry schema/flags), bit
          values = 2^bit; [10] no expansion bit outside meta_expansion; [11] no override bit outside
          meta_override_column; [12] canonical form (no override bit equal to its base value, no two equal
          overrides of a key, no identical versions split, except at a lineage boundary; content-addressed rows
          unique); [13] spawn group
          references by group type; [14] lineage invariant (D49: an entity's own data never serves two lineages
          of a recycled id); [15] translations of child rows present in every expansion of their mask (except
          a quest objective without English text in an expansion, D58 / D59: no goal row there, its quest there);
          [16] domain of every cell, as the servers accept it (the declared type of its column: INTEGER a 32-bit
          integer, BIGINT a 64-bit integer, DOUBLE PRECISION a finite number, TEXT / VARCHAR(n) a text without NUL of
          at most n characters; never a BLOB; NULL only where the column accepts it).
Complete: entity keys of every source table present for each expansion (via meta_id_remap),
          compared with the counted exclusion rules (out/rules.tsv).
Prints a compact report (examples of each failure); exit code 1 if a hard invariant fails.
"""
from __future__ import annotations

import csv
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import sources as src  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
_ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
DB = Path(_ARGS[0]) if _ARGS else ROOT / "out/cmdb.sqlite"
# --invariants: the format only, without the sources (releases, updates, db/); the full audit adds the fidelity to the
# sources the conversion is made from (sections [5] source comparison, [8], and the orphans checked in the sources).
INVARIANTS = "--invariants" in sys.argv[1:]
WRITE_KEPT = "--write-kept-orphans" in sys.argv[1:]
KEPT_FILE = ROOT / "schema/kept_orphans.py"
KEPT_SEEN: set = set()      # (table, column, expansion, key) accepted as kept orphans of the sources
EXPS, BIT = src.EXPANSIONS, src.BIT
ALL = 1 | 2 | 4

# identity table -> tables whose rows give it existence (column holding the id, optional filter)
EXISTS = {
    "string_id": [("string_id_version", "string_id", "")],
    "worldstate_expression": [("worldstate_expression_version", "worldstate_expression_id", "")],
    "server_string": [("server_string_version", "server_string_id", "")],
    "broadcast_text": [("broadcast_text_version", "broadcast_text_id", "")],
    "npc_text": [("npc_text_version", "npc_text_id", "")],
    "gossip_menu": [("gossip_menu_text", "gossip_menu_id", ""), ("gossip_menu_option", "gossip_menu_id", "")],
    "page_text": [("page_text_version", "page_text_id", "")],
    "point_of_interest": [("point_of_interest_version", "point_of_interest_id", "")],
    "creature_spawn_template": [("creature_spawn_template_version", "creature_spawn_template_id", "")],
    "spawn_group": [("spawn_group_version", "spawn_group_id", "")],
    "loot_reference": [("loot_reference_name", "loot_reference_id", ""),
                       ("loot_item", "loot_id", "WHERE loot_type = 'reference'"),
                       ("loot_reference_link", "loot_id", "WHERE loot_type = 'reference'")],
    "vendor_list": [("vendor_list_item", "vendor_list_id", "")],
    "trainer_list": [("trainer_list_spell", "trainer_list_id", "")],
    "instance_encounter": [("instance_encounter_version", "instance_encounter_id", "")],
    "areatrigger_teleport": [("areatrigger_teleport_version", "areatrigger_teleport_id", "")],
    "world_safe_loc": [("world_safe_loc_version", "world_safe_loc_id", "")],
    "battleground_template": [("battleground_template_version", "battleground_template_id", "")],
    "game_event": [("game_event_version", "game_event_id", "")],
    "spell_group": [("spell_group_version", "spell_group_id", "")],
}
PATRON_A = {"creature_template": "entry", "gameobject_template": "entry", "item_template": "entry", "quest_template": "entry",
            "spell": "id", "creature": "guid", "gameobject": "guid"}
CONTENT = {"conditions", "creature_equipment"}
FAIL = []
EXAMPLES: dict = defaultdict(list)


def _src_orphans_ntbt(e):
    """(npc_text id, slot, broadcast_text id) of the npc_text_broadcast_text options of the source of e whose text is
    absent from that source."""
    conn = src.connect(e)
    have = {r[0] for r in conn.execute("SELECT Id FROM broadcast_text")}
    out = set()
    for r in conn.execute("SELECT Id, " + ", ".join(f"BroadcastTextId{i}, Prob{i}" for i in range(8)) + " FROM npc_text_broadcast_text"):
        for i in range(8):
            b, p = r[1 + 2 * i], r[2 + 2 * i]
            if not (b == 0 and p == 0) and b not in have:
                out.add((r[0], i, b))
    return out


# (table, column) -> fn(bit, row) -> bool: the reference is an orphan of the source of that expansion (D35, D46, D49)
_ORPHAN_CACHE: dict = {}
KEPT_ORPHANS = {
    ("npc_text_option", "broadcast_text_id"): lambda e, d: (d["npc_text_id"], d["slot"], d["broadcast_text_id"]) in
    _ORPHAN_CACHE.setdefault(("ntbt", e), _src_orphans_ntbt(e)),
}


def frozen_kept() -> set:
    """The orphans of the sources kept by the conversion (R-ORPHAN-KEPT), frozen in schema/kept_orphans.py by
    `tools/audit.py --write-kept-orphans` (full audit, with the sources)."""
    ns: dict = {}
    exec(KEPT_FILE.read_text(encoding="utf-8"), ns)
    return {tuple(x) for x in ns["KEPT_ORPHANS"]}


def kept_orphan(t, col, b, d) -> bool:
    e = next(x for x in EXPS if BIT[x] == b)
    key = (t, col, e, repr((d["npc_text_id"], d["slot"], d["broadcast_text_id"])))
    ok = key in frozen_kept() if INVARIANTS else KEPT_ORPHANS[(t, col)](e, d)
    if ok:
        KEPT_SEEN.add(key)
    return ok


def say(line):
    print(line, flush=True)


def tables(c):
    return [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]


def cols(c, t):
    return [r[1] for r in c.execute(f'PRAGMA table_info("{t}")')]


def pk(c, t):
    return [r[1] for r in sorted(c.execute(f'PRAGMA table_info("{t}")'), key=lambda r: r[5]) if r[5]]


def masks_by_key(c, t, keycols):
    out = defaultdict(list)
    q = f'SELECT {", ".join(keycols)}, expansion_mask FROM "{t}"'
    for row in c.execute(q):
        out[row[:-1]].append(row[-1])
    return out


def existence(c):
    """{table: {key: mask}} for every FK target."""
    ex = {}
    for t, k in PATRON_A.items():
        ex[t] = {r[0]: r[1] for r in c.execute(f'SELECT {k}, expansion_mask FROM "{t}"')}
    for t, srcs in EXISTS.items():
        m = defaultdict(int)
        for tbl, col, where in srcs:
            for i, mm in c.execute(f'SELECT {col}, expansion_mask FROM "{tbl}" {where}'):
                m[i] |= mm
        ex[t] = dict(m)
    for t in CONTENT:
        ex[t] = {r[0]: ALL for r in c.execute(f'SELECT id FROM "{t}"')}
    return ex


def effective_rows(c, t):
    """Per-expansion effective rows of a Pattern A table: yields (exp_bit, rowdict)."""
    k = PATRON_A[t]
    names = cols(c, t)
    ovr = defaultdict(list)
    onames = cols(c, t + "_override")
    bits = {(r[0]): (r[1], r[2]) for r in c.execute("SELECT column_name, mask_word, bit_index FROM meta_override_column WHERE table_name = ?", (t,))}
    for row in c.execute(f'SELECT * FROM "{t}_override"'):
        d = dict(zip(onames, row))
        ovr[d[k]].append(d)
    for row in c.execute(f'SELECT * FROM "{t}"'):
        base = dict(zip(names, row))
        for e in EXPS:
            b = BIT[e]
            if not base["expansion_mask"] & b:
                continue
            eff = dict(base)
            for o in ovr.get(base[k], ()):
                if o["expansion_mask"] & b:
                    for col, (w, bit) in bits.items():
                        m = o["override_mask"] if w == 1 else o.get("override_mask_2", 0)
                        if m >> bit & 1:
                            eff[col] = o[col]
            yield b, eff


def check_sql_fk(c):
    bad = Counter()
    for t, rowid, parent, fkid in c.execute("PRAGMA foreign_key_check"):
        bad[(t, parent)] += 1
    say(f"[1] SQL foreign keys: {sum(bad.values())} violations" + ("" if not bad else "  " + ", ".join(f"{t}->{p}: {n}" for (t, p), n in bad.most_common(12))))
    if bad:
        FAIL.append("sql fk")


def is_override(t, every) -> bool:
    """Pattern A override table: `<t>_override` whose base `<t>` exists (creature_cls_override is a versioned table)."""
    return t.endswith("_override") and t[:-9] in every


def check_overlap(c):
    issues = Counter()
    every = set(tables(c))
    for t in tables(c):
        names = cols(c, t)
        if "expansion_mask" not in names or is_override(t, every) or t.startswith("meta_"):
            continue
        p = pk(c, t)
        if p == ["id"] and t in ("npc_spellclick_spell", "spell_area"):
            keycols = [n for n in names if n not in ("id", "expansion_mask")]
        elif "expansion_mask" in p:
            keycols = [x for x in p if x != "expansion_mask"]
        else:
            continue
        for key, ms in masks_by_key(c, t, keycols).items():
            acc = 0
            for m in ms:
                if acc & m:
                    issues[t] += 1
                acc |= m
    # overrides: disjoint, inside the base mask, never on the base (most recent) expansion
    for t, k in PATRON_A.items():
        base = {r[0]: r[1] for r in c.execute(f'SELECT {k}, expansion_mask FROM "{t}"')}
        for key, ms in masks_by_key(c, t + "_override", [k]).items():
            acc = 0
            bm = base[key[0]]
            top = 1 << (bm.bit_length() - 1)
            for m in ms:
                if acc & m or m & ~bm or m & top:
                    issues[t + "_override"] += 1
                acc |= m
    say(f"[2] overlapping versions / overrides: {sum(issues.values())}" + ("" if not issues else "  " + str(dict(issues))))
    if issues:
        FAIL.append("overlap")


def check_per_expansion_refs(c, ex):
    """Every non-null FK value of a row present in expansion b must exist in b, unless it is a kept orphan of
    the source (R-ORPHAN-KEPT: the same reference, target absent from the same expansion of the source)."""
    bad = Counter()
    kept = Counter()
    checked = 0
    every = set(tables(c))
    for t in tables(c):
        if t.startswith("meta_") or t in CONTENT or is_override(t, every):
            continue
        names = cols(c, t)
        fks = defaultdict(list)
        for fk in c.execute(f'PRAGMA foreign_key_list("{t}")'):
            fks[fk[0]].append((fk[3], fk[2], fk[4]))
        single = [v[0] for v in fks.values() if len(v) == 1 and v[0][1] in ex]
        if not single:
            continue
        if t in PATRON_A:
            rows = effective_rows(c, t)
        elif "expansion_mask" in names:
            def gen(t=t, names=names):
                for row in c.execute(f'SELECT * FROM "{t}"'):
                    d = dict(zip(names, row))
                    for e in EXPS:
                        if d["expansion_mask"] & BIT[e]:
                            yield BIT[e], d
            rows = gen()
        else:
            continue
        for b, d in rows:
            for col, parent, _ in single:
                v = d[col]
                if v is None:
                    continue
                checked += 1
                if not ex[parent].get(v, 0) & b:
                    if (t, col) in KEPT_ORPHANS and kept_orphan(t, col, b, d):
                        kept[(t, col)] += 1
                        continue
                    bad[(t, col, parent)] += 1
                    if len(EXAMPLES[(t, col)]) < 3:
                        EXAMPLES[(t, col)].append(f"{ {k: d[k] for k in pk(c, t)} } -> {v} (bit {b})")
    # equipment triplets: their items exist in every expansion of the referencing rows
    items = ex["item_template"]
    eq = {r[0]: r[1:] for r in c.execute("SELECT id, main_hand_item_id, off_hand_item_id, ranged_item_id FROM creature_equipment")}
    for t, col in (("creature_template", "equipment_id"),):
        for b, d in effective_rows(c, t):
            if d[col] is not None:
                for it in eq[d[col]]:
                    if it is not None and not items.get(it, 0) & b:
                        bad[("creature_equipment", "item", "item_template")] += 1
    say(f"[3] per-expansion references (m subset of e): {checked} checked, {sum(bad.values())} violations"
        + (f" ({sum(kept.values())} kept orphans of the source: {dict(kept)})" if kept else "")
        + ("" if not bad else "  " + ", ".join(f"{t}.{col}->{p}: {n} e.g. {EXAMPLES[(t, col)]}" for (t, col, p), n in bad.most_common(15))))
    if bad:
        FAIL.append("per-expansion refs")


def check_conditions(c):
    """Logical conditions as the cores load them (ConditionEntry::IsValid): NOT (-3) value_1, AND / OR (-1 / -2)
    value_1, value_2 and value_3 / value_4 when non-zero are condition ids below the parent's id, and exist."""
    ids = {r[0] for r in c.execute("SELECT id FROM conditions")}
    order, missing = [], []
    for i, t, v1, v2, v3, v4 in c.execute("SELECT id, condition_type, value_1, value_2, value_3, value_4 FROM conditions WHERE condition_type < 0"):
        kids = [v1] if t == -3 else [v1, v2] + [v for v in (v3, v4) if v]
        if any(k >= i for k in kids):
            order.append(i)
        if any(k not in ids for k in kids):
            missing.append(i)
    say(f"[4] logical conditions: {len(order)} child id >= parent id, {len(missing)} AND / OR / NOT with a missing child"
        + ("" if not order + missing else f"  e.g. {(order + missing)[:5]}"))
    if order or missing:
        FAIL.append("conditions")


def loot_sums(rows):
    acc = defaultdict(float)
    for lt, lid, g, ch, nq in rows:
        if g:
            acc[(lt, lid, g)] += ch
    return {k for k, v in acc.items() if v > 100.01}  # float32 chances: tolerance


def check_loot(c):
    src_lt = {"creature": "creature_loot_template", "gameobject": "gameobject_loot_template", "item": "item_loot_template",
              "reference": "reference_loot_template", "skinning": "skinning_loot_template", "fishing": "fishing_loot_template",
              "pickpocketing": "pickpocketing_loot_template", "disenchant": "disenchant_loot_template"}
    out = []
    for e in EXPS:
        b = BIT[e]
        mine = loot_sums(c.execute("""SELECT loot_type, loot_id, group_id, chance, needs_quest FROM loot_item WHERE expansion_mask & ? != 0
                                      UNION ALL SELECT loot_type, loot_id, group_id, chance, needs_quest FROM loot_reference_link WHERE expansion_mask & ? != 0""", (b, b)))
        if INVARIANTS:
            out.append(f"{e}: {len(mine)} groups > 100 %")
            if mine:
                FAIL.append(f"loot sums {e}")
                EXAMPLES[("loot", e)] = sorted(mine)[:3]
            continue
        conn = src.connect(e)
        theirs = set()
        for lt, tbl in src_lt.items():
            rows = [(lt, r[0], r[1], abs(r[2]), 0) for r in conn.execute(f"SELECT entry, groupid, ChanceOrQuestChance FROM {tbl}")]
            theirs |= loot_sums(rows)
        mine = {k for k in mine if k[0] in src_lt}
        out.append(f"{e}: {len(mine)} groups > 100 % (source {len(theirs)}, same set: {mine == theirs})")
        if mine != theirs:
            FAIL.append(f"loot sums {e}")
            EXAMPLES[("loot", e)] = sorted(mine ^ theirs)[:3]
    say("[5] loot group sums per expansion: " + "; ".join(out)
        + "".join(f"  {e} differs e.g. {EXAMPLES[('loot', e)]}" for e in EXPS if ("loot", e) in EXAMPLES))
    check_list_orders(c)


def check_list_orders(c):
    """[5b] load orders well defined (GUIDE 2.5): in a loot of one expansion, objects and reference calls merge by
    their order number (item_id; COALESCE(placeholder_item_id, loot_reference_id)), unique like the source key
    (entry, item); a creature has at most one personal and one shared vendor / trainer list per expansion; the texts
    of a gossip menu have distinct places in its list per expansion (check_order: the first met is shown, D70).
    Reported without failing: texts placed after a text without condition, never shown (the source has them)."""
    bad, never = Counter(), {}
    for e in EXPS:
        b = BIT[e]
        q = """SELECT loot_type, loot_id, n, COUNT(*) FROM (
                 SELECT loot_type, loot_id, item_id AS n FROM loot_item WHERE (expansion_mask & ?) <> 0
                 UNION ALL SELECT loot_type, loot_id, COALESCE(placeholder_item_id, loot_reference_id) FROM loot_reference_link
                 WHERE (expansion_mask & ?) <> 0) GROUP BY loot_type, loot_id, n HAVING COUNT(*) > 1"""
        for r in c.execute(q, (b, b)):
            bad["loot order number not unique"] += 1
            if len(EXAMPLES[("order", "loot")]) < 3:
                EXAMPLES[("order", "loot")].append(f"{e} {r[:3]}")
        for kind in ("vendor", "trainer"):
            lo, hi = c.execute("SELECT MIN(range_start), MAX(range_end) FROM meta_id_range WHERE table_name = ?",
                               (f"{kind}_list",)).fetchone()
            q = (f"SELECT creature_id, SUM({kind}_list_id BETWEEN ? AND ?), SUM({kind}_list_id NOT BETWEEN ? AND ?) "
                 f"FROM creature_{kind}_list WHERE (expansion_mask & ?) <> 0 GROUP BY creature_id")
            for cid, own, shared in c.execute(q, (lo, hi, lo, hi, b)):
                if own > 1 or shared > 1:
                    bad[f"{kind} lists per creature"] += 1
                    if len(EXAMPLES[("order", kind)]) < 3:
                        EXAMPLES[("order", kind)].append(f"{e} creature {cid}: {own} personal, {shared} shared")
        q = ("SELECT gossip_menu_id, check_order, COUNT(*) FROM gossip_menu_text WHERE (expansion_mask & ?) <> 0 "
             "GROUP BY gossip_menu_id, check_order HAVING COUNT(*) > 1")
        for r in c.execute(q, (b,)):
            bad["gossip text check_order not unique"] += 1
            if len(EXAMPLES[("order", "gossip")]) < 3:
                EXAMPLES[("order", "gossip")].append(f"{e} menu {r[0]} check_order {r[1]}: {r[2]} texts")
        q = ("SELECT COUNT(*) FROM gossip_menu_text g WHERE (g.expansion_mask & ?) <> 0 AND EXISTS (SELECT 1 FROM "
             "gossip_menu_text d WHERE d.gossip_menu_id = g.gossip_menu_id AND (d.expansion_mask & ?) <> 0 "
             "AND d.condition_id IS NULL AND d.check_order < g.check_order)")
        never[e] = c.execute(q, (b, b)).fetchone()[0]
    say(f"[5b] list orders well defined (loot order numbers unique, one personal + one shared list, gossip text places "
        f"unique): {sum(bad.values())} violations"
        + ("" if not bad else "  " + ", ".join(f"{k}: {n} e.g. {EXAMPLES[('order', k.split()[0])]}" for k, n in bad.items())))
    say("    gossip texts never shown (after a text without condition in their list), v/t/w: "
        + "/".join(str(never[e]) for e in EXPS))
    if bad:
        FAIL.append("list orders")


def effective(c, table, columns):
    """Counter {(exp, values of `columns`): rows} as the core of each expansion sees them: Pattern A base +
    overrides (column overridden iff its override bit is set), else one row per expansion of its mask;
    a table without expansion_mask (content-addressed) counts for every expansion."""
    names = cols(c, table)
    sel = ", ".join(columns)
    out = Counter()
    if "expansion_mask" not in names:
        for *vals, n in c.execute(f'SELECT {sel}, COUNT(*) FROM "{table}" GROUP BY {sel}'):
            for e in EXPS:
                out[(e, tuple(vals))] += n
        return out
    if table not in PATRON_A:
        for *vals, m, n in c.execute(f'SELECT {sel}, expansion_mask, COUNT(*) FROM "{table}" GROUP BY {sel}, expansion_mask'):
            for e in EXPS:
                if m & BIT[e]:
                    out[(e, tuple(vals))] += n
        return out
    k = PATRON_A[table]
    bits = {col: c.execute("SELECT mask_word, bit_index FROM meta_override_column WHERE table_name = ? AND column_name = ?",
                           (table, col)).fetchone() for col in columns}
    ocols = cols(c, table + "_override")
    ovr = defaultdict(list)
    for row in c.execute(f'SELECT {k}, expansion_mask, override_mask, {"override_mask_2" if "override_mask_2" in ocols else "0"}, {sel} '
                         f'FROM "{table}_override"'):
        ovr[row[0]].append(row[1:])
    for key, m, *vals in c.execute(f'SELECT {k}, expansion_mask, {sel} FROM "{table}"'):
        for e in EXPS:
            b = BIT[e]
            if not m & b:
                continue
            eff = list(vals)
            for om, w1, w2, *ov in ovr.get(key, ()):
                if om & b:
                    for i, col in enumerate(columns):
                        w, bit = bits[col]
                        if ((w1 if w == 1 else w2) >> bit) & 1:
                            eff[i] = ov[i]
            out[(e, tuple(eff))] += 1
    return out


def check_flags(c):
    """D7 / D31: every value of every flag column valid for each expansion it applies to (registry
    schema/flags: no undefined bit, no flag absent from the expansion unless the column is inert there);
    meta_flag_* equal to the registry. Reported without failing: runtime states set in templates (Q4),
    gaps between static_flags_* and the columns they repeat (Q7)."""
    sys.path.insert(0, str(ROOT))
    from schema import flags as F
    present = [d for d in F.DOMAIN_LIST if d.name.rsplit(".", 1)[1] in cols(c, d.name.rsplit(".", 1)[0])]
    bad, checked, inert = Counter(), 0, 0
    for d in present:
        table, col = d.name.rsplit(".", 1)
        for (e, (v,)), n in effective(c, table, [col]).items():
            if d.inert_in(e):
                inert += n
                continue
            checked += n
            for p in d.validate(e, v):
                bad[(d.name, e, p.split(": ", 1)[1])] += n
    meta_bad = []          # the meta_flag_* tables are compared with the registry in [9]
    say(f"[6] flags: {len(present)} semantic columns (registry {len(F.DOMAIN_LIST)} domains), {checked} values checked per expansion "
        f"({inert} in inert expansions, D31 Q1), {sum(bad.values())} invalid" + ("" if not bad else "  " + "; ".join(
            f"{n} {e}: {p} [{dom}]" for (dom, e, p), n in bad.most_common(8)))
        + ("" if not meta_bad else f"; meta tables differ from the registry: {meta_bad}"))
    if bad or meta_bad:
        FAIL.append("flags")
    # Q4: runtime states set in templates (kept, reported)
    parts = []
    for name, flags in F.RUNTIME_STATES.items():
        d = F.domain(name)
        table, col = name.rsplit(".", 1)
        if col not in cols(c, table):
            continue
        eff = effective(c, table, [col])
        for fl in flags:
            b = d.by_name[fl].sem
            per = {e: sum(n for (ee, (v,)), n in eff.items() if ee == e and v and v >> b & 1) for e in EXPS}
            if any(per.values()):
                parts.append(f"{fl} {per['v']}/{per['t']}/{per['w']}" + (" (spawn tpl)" if table.startswith("creature_spawn") else ""))
    say("    Q4 runtime states set in templates (v/t/w, kept): " + (", ".join(parts) or "none"))
    # Q7: static flags vs the columns they repeat (kept separate, gaps measured)
    pairs = F.STATIC_DUPLICATES
    colset = sorted({x.rsplit(".", 1)[1] for a, _, b, _ in pairs for x in (a, b)})
    eff = effective(c, "creature_template", colset)
    pos = {col: i for i, col in enumerate(colset)}
    only_static, only_other, top = Counter(), Counter(), Counter()
    for a, fa, b, fbs in pairs:
        da, db = F.domain(a), F.domain(b)
        ba = da.by_name[fa].sem
        mb = sum(1 << db.by_name[f].sem for f in fbs)
        label = f"{a.rsplit('.', 1)[1].replace('static_flags_', 's')}.{fa}"
        for (e, vals), n in eff.items():
            if da.inert_in(e) or db.inert_in(e):
                continue
            va, vb = vals[pos[a.rsplit(".", 1)[1]]] or 0, vals[pos[b.rsplit(".", 1)[1]]] or 0
            sa, sb = bool(va >> ba & 1), bool(vb & mb)
            if sa and not sb:
                only_static[e] += n
            elif sb and not sa:
                only_other[e] += n
            if sa != sb:
                top[label] += n
    say(f"    Q7 static flags vs the columns they repeat ({len(pairs)} pairs, rows x pairs, v/t/w): static only "
        f"{only_static['v']}/{only_static['t']}/{only_static['w']}, other column only {only_other['v']}/{only_other['t']}/{only_other['w']}; "
        "most: " + ", ".join(f"{k} {n}" for k, n in top.most_common(5)))


def check_int32(c):
    """Portability: an INTEGER column must fit MariaDB INT (signed 32 bit); BIGINT otherwise."""
    bad = []
    for t in tables(c):
        for _, name, typ, *_ in c.execute(f'PRAGMA table_info("{t}")'):
            if typ.upper() == "INTEGER":
                lo, hi = c.execute(f'SELECT MIN({name}), MAX({name}) FROM "{t}"').fetchone()
                if lo is not None and (lo < -(1 << 31) or hi >= 1 << 31):
                    bad.append(f"{t}.{name} [{lo}, {hi}]")
    say(f"[7] INTEGER columns outside signed 32 bit (need BIGINT for MariaDB): {len(bad)}" + ("" if not bad else "  " + ", ".join(bad)))
    if bad:
        FAIL.append("int32")


def _rows(c, sql, args=()):
    return [tuple(r) for r in c.execute(sql, args)]


def check_contracts(c):
    """[9] meta_* = their source of truth: the contract rows of the DDL (meta_expansion, meta_id_range,
    meta_override_column), the frozen override bits (schema/override_bits.py), the flag registry (schema/flags:
    meta_flag_bit, meta_flag_legacy, meta_flag_absence, row by row, and each legacy bit read back by the registry's
    own projection), bit_value = 2^bit_index, legacy_value = what the flag adds to its legacy column."""
    sys.path.insert(0, str(ROOT))
    sys.path.insert(0, str(ROOT / "schema"))
    from schema import flags as F
    import override_bits as OB
    bad = defaultdict(list)
    ddl = sqlite3.connect(":memory:")
    ddl.executescript((ROOT / "db/schema.sql").read_text(encoding="utf-8"))
    for t in ("meta_expansion", "meta_id_range", "meta_override_column"):
        names = cols(ddl, t)
        want = set(_rows(ddl, f'SELECT {", ".join(names)} FROM "{t}"'))
        got = set(_rows(c, f'SELECT {", ".join(names)} FROM "{t}"'))
        for r in sorted(want ^ got, key=str)[:3]:
            bad[t].append(("missing " if r in want else "extra ") + str(r))
    frozen = {(t, col, w, b, 1 << b) for t, d in OB.BITS.items() for col, (w, b) in d.items()}
    got = set(_rows(c, "SELECT table_name, column_name, mask_word, bit_index, bit_value FROM meta_override_column"))
    for r in sorted(frozen ^ got, key=str)[:3]:
        bad["meta_override_column (frozen bits)"].append(("missing " if r in frozen else "extra ") + str(r))
    names = {d.name for d in F.DOMAIN_LIST if d.name.rsplit(".", 1)[1] in cols(c, d.name.rsplit(".", 1)[0])}
    for t, rows in F.meta_rows(names).items():
        keys = cols(c, t)
        want = {tuple(r.get(k) if r.get(k) != "" else None for k in keys) for r in rows}
        got = set(_rows(c, f'SELECT {", ".join(keys)} FROM "{t}"'))
        for r in sorted(want ^ got, key=str)[:3]:
            bad[t].append(("missing " if r in want else "extra ") + str(r))
    for t, q in (("meta_flag_bit", "SELECT table_name, column_name, bit_index FROM meta_flag_bit WHERE bit_value <> (1 << bit_index)"),
                 ("meta_flag_legacy", "SELECT table_name, column_name, legacy_bit FROM meta_flag_legacy WHERE "
                  "(bit_index IS NULL) <> (bit_value IS NULL) OR bit_value <> (1 << bit_index) OR legacy_value <> CASE legacy_kind "
                  "WHEN 'bit' THEN (1 << legacy_bit) WHEN 'bool' THEN 1 ELSE legacy_bit END")):
        for r in _rows(c, q)[:3]:
            bad[t].append(f"bit value wrong {r}")
    # the projection the cores use, read back by the registry's own conversion (an independent path: to_legacy)
    for t, col, eb, lcol, kind, lbit, bit, st in _rows(c, "SELECT table_name, column_name, expansion_bit, legacy_column, "
                                                        "legacy_kind, legacy_bit, bit_index, status FROM meta_flag_legacy "
                                                        "WHERE bit_index IS NOT NULL AND status IN ('mapped', 'client_only')"):
        e = next(x for x in EXPS if BIT[x] == eb)
        got_l = F.to_legacy(f"{t}.{col}", e, 1 << bit).get(lcol.rsplit(".", 1)[1])
        want_l = (1 << lbit) if kind == "bit" else 1 if kind == "bool" else lbit
        if got_l is None or (got_l & want_l) != want_l if kind == "bit" else got_l != want_l:
            bad["meta_flag_legacy (projection)"].append(f"{t}.{col} e={e} bit {bit} -> {lcol} {kind} {lbit}, registry {got_l}")
    release_contract(c, bad)
    n = sum(len(v) for v in bad.values())
    say(f"[9] meta contracts = their source of truth (DDL contract rows, schema/override_bits.py, schema/flags, "
        f"meta_release: db/VERSION, the content fingerprint): "
        f"{n} difference(s)" + ("" if not bad else "  " + "; ".join(
            f"{t}: {v if t == 'meta_release' else v[:3]}" for t, v in bad.items())))   # meta_release: few, all shown
    if bad:
        FAIL.append("meta contracts")


def _fingerprint(c) -> str:
    """content_sha256 re-implemented from its definition (D64, tools/release.py docstring), never imported: every
    table but meta_release by name; `T<name>(<cols>)\n`; rows in key order, values N / I<int> / F<float.hex()> /
    S<characters>:<text> joined by ',' + '\n'."""
    import hashlib
    h = hashlib.sha256()
    for (t,) in c.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' "
                          "AND name <> 'meta_release' ORDER BY name"):
        info = c.execute(f'PRAGMA table_info("{t}")').fetchall()
        names = [r[1] for r in info]
        key = [r[1] for r in sorted(info, key=lambda r: r[5]) if r[5]] or names
        h.update(f"T{t}({','.join(names)})\n".encode())
        for row in c.execute(f'SELECT {", ".join(chr(34) + n + chr(34) for n in names)} FROM "{t}" ORDER BY '
                             + ", ".join(f'"{k}"' for k in key)):
            parts = []
            for v in row:
                if v is None:
                    parts.append("N")
                elif isinstance(v, int):
                    parts.append(f"I{v}")
                elif isinstance(v, float):
                    parts.append("F" + float.hex(v))
                else:
                    parts.append(f"S{len(v)}:{v}")
            h.update((",".join(parts) + "\n").encode("utf-8", "surrogatepass"))
    return h.hexdigest()


def release_contract(c, bad) -> None:
    """meta_release (D67): one row of the version of db/VERSION (SS, RR); a local build (channel 'dev': no date, no
    fingerprint, no update counted, the week of db/VERSION) or a release: 'release' (no week, no update), 'prerelease'
    (a week, no update) or 'nightly' (a week, the updates applied since the anchor); a date; a fingerprint equal to the
    content."""
    import re
    import version as V
    rows = _rows(c, "SELECT version_major, version_minor, prerelease_week, channel, build_date, pending_updates, "
                    "content_sha256 FROM meta_release")
    if len(rows) != 1:
        bad["meta_release"].append(f"{len(rows)} rows instead of 1")
        return
    major, minor, week, channel, date, pending, fp = rows[0]
    ss, rr, series = V.read_series()
    if (major, minor) != (ss, rr):
        bad["meta_release"].append(f"version {major}.{minor}, db/VERSION says {V.text(ss, rr, series)}")
    if channel == "dev":
        if date is not None or fp is not None or pending:
            bad["meta_release"].append(f"local build with release fields {(date, pending, fp)}")
        if week != series:
            bad["meta_release"].append(f"local build of week {week}, db/VERSION says {series}")
    else:                                   # each condition on its own: several errors are all reported
        if channel not in ("release", "prerelease", "nightly"):
            bad["meta_release"].append(f"channel {channel!r}")
        if channel != "nightly" and pending:
            bad["meta_release"].append(f"{channel} release with {pending} updates applied since its anchor")
        if (channel == "release") != (week is None):
            bad["meta_release"].append(f"{channel} release with week {week}")
        if channel != "release" and week != series:
            bad["meta_release"].append(f"{channel} release of week {week}, db/VERSION says {series}")
        if not date or not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", date):
            bad["meta_release"].append(f"build date {date!r}")
        if fp != _fingerprint(c):
            bad["meta_release"].append("content_sha256 differs from the content")


def check_table_object(c):
    """[10b] no row in an expansion where its table has no object (D71): every column of the table fed by a source
    column (generator/data/column-coverage.tsv) is listed for that expansion in meta_absent_column (the source has no
    such column, or its core never reads the table). Such a row would mean nothing to the core of that expansion."""
    fed = defaultdict(set)
    with (ROOT / "generator/data/column-coverage.tsv").open(encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            if r["status"] in ("kept", "flag"):
                for tg in r["target_or_reason"].split(", "):
                    t, _, col = tg.partition(".")
                    fed[t].add(col)
    absent = defaultdict(set)
    for t, col, b in c.execute("SELECT table_name, column_name, expansion_bit FROM meta_absent_column"):
        absent[(t, b)].add(col)
    bad, empty = Counter(), 0
    for t in sorted(set(fed) & set(tables(c))):
        if "expansion_mask" not in cols(c, t):
            continue
        for (b,) in c.execute("SELECT expansion_bit FROM meta_expansion ORDER BY expansion_bit"):
            if fed[t] <= absent[(t, b)]:
                empty += 1
                for (n,) in c.execute(f'SELECT COUNT(*) FROM "{t}" WHERE (expansion_mask & ?) <> 0', (b,)):
                    if n:
                        bad[(t, b)] = n
    say(f"[10b] rows in an expansion where their table has no object: {sum(bad.values())} ({empty} tables x expansions "
        "without object)" + ("" if not bad else "  " + ", ".join(f"{t} bit {b}: {n}" for (t, b), n in bad.items())))
    if bad:
        FAIL.append("rows where their table has no object")


def check_mask_bits(c):
    """[10] every expansion_mask / expansion_bit value made of bits of meta_expansion (D24: the auditor rejects
    unknown bits); [11] every override bit set belongs to a column of meta_override_column."""
    known = sum(r[0] for r in c.execute("SELECT expansion_bit FROM meta_expansion"))
    bad = Counter()
    for t in tables(c):
        names = cols(c, t)
        if t == "meta_expansion":
            continue
        for col in ("expansion_mask", "expansion_bit"):
            if col in names:
                for r in _rows(c, f'SELECT rowid, "{col}" FROM "{t}" WHERE "{col}" & ~? <> 0 OR "{col}" = 0', (known,)):
                    bad[(t, col)] += 1
                    if len(EXAMPLES[("mask", t)]) < 3:
                        EXAMPLES[("mask", t)].append(f"{col}={r[1]}")
    say(f"[10] expansion bits outside meta_expansion (mask {known}): {sum(bad.values())}"
        + ("" if not bad else "  " + ", ".join(f"{t}.{col}: {n} e.g. {EXAMPLES[('mask', t)]}" for (t, col), n in bad.items())))
    if bad:
        FAIL.append("unknown expansion bits")
    stray = Counter()
    for t, k in PATRON_A.items():
        declared = {1: 0, 2: 0}
        for w, b in c.execute("SELECT mask_word, bit_index FROM meta_override_column WHERE table_name = ?", (t,)):
            declared[w] |= 1 << b
        two = "override_mask_2" in cols(c, t + "_override")
        q = (f'SELECT {k}, expansion_mask, override_mask, {"override_mask_2" if two else "0"} FROM "{t}_override" '
             f'WHERE override_mask & ~? <> 0' + (" OR override_mask_2 & ~? <> 0" if two else ""))
        for key, m, w1, w2 in _rows(c, q, (declared[1], declared[2]) if two else (declared[1],)):
            stray[t] += 1
            if len(EXAMPLES[("obits", t)]) < 3:
                EXAMPLES[("obits", t)].append(f"{k} {key} mask {m}: word 1 {w1 & ~declared[1]:#x}, word 2 {w2 & ~declared[2]:#x}")
    say(f"[11] override bits without a column of meta_override_column: {sum(stray.values())}"
        + ("" if not stray else "  " + ", ".join(f"{t}: {n} e.g. {EXAMPLES[('obits', t)]}" for t, n in stray.items())))
    if stray:
        FAIL.append("override bits without column")


def lineages(c):
    out = defaultdict(list)
    for t, i, m in c.execute("SELECT table_name, entity_id, expansion_mask FROM meta_recycled_id"):
        out[(t, i)].append(m)
    return out


def owned(c):
    """(table, first PK column, entity) of the tables keyed by a Pattern A entity (its own data: children,
    overrides, translations, D49)."""
    every = set(tables(c))
    out = []
    for t in sorted(every):
        if t.startswith("meta_") or t in PATRON_A or "expansion_mask" not in cols(c, t):
            continue
        p = pk(c, t)
        if not p:
            continue
        if is_override(t, every) and t[:-9] in PATRON_A:
            out.append((t, p[0], t[:-9]))
            continue
        for fk in c.execute(f'PRAGMA foreign_key_list("{t}")'):
            if fk[3] == p[0] and fk[2] in PATRON_A and fk[4] == PATRON_A[fk[2]]:
                out.append((t, p[0], fk[2]))
    return out


def headers(c):
    """header table -> [(child table, [(child col, header col)])]: lists versioned as a whole (D25)."""
    out = defaultdict(list)
    for t in tables(c):
        fks = defaultdict(list)
        for fk in c.execute(f'PRAGMA foreign_key_list("{t}")'):
            fks[fk[0]].append((fk[2], fk[3], fk[4]))
        for v in fks.values():
            if any(x[1] == "expansion_mask" for x in v):
                out[v[0][0]].append((t, [(x[1], x[2]) for x in v]))
    return out


def check_canonical(c, lin):
    """[12] canonical form: no override bit whose value equals the base value; no two overrides of one key with the
    same overridden columns and values (one row with both masks); no two rows of a versioned table equal in every
    column but expansion_mask (a header compared with its child rows), except own data split at a lineage boundary."""
    bad = Counter()
    for t, k in PATRON_A.items():
        bits = {col: (w, b) for col, w, b in c.execute("SELECT column_name, mask_word, bit_index FROM meta_override_column WHERE table_name = ?", (t,))}
        bnames, onames = cols(c, t), cols(c, t + "_override")
        base = {r[0]: dict(zip(bnames, r)) for r in c.execute(f'SELECT * FROM "{t}"')}
        seen = defaultdict(list)
        for r in c.execute(f'SELECT * FROM "{t}_override"'):
            o = dict(zip(onames, r))
            m1, m2 = o["override_mask"] or 0, o.get("override_mask_2") or 0
            flagged = tuple(sorted((col, o[col]) for col, (w, b) in bits.items() if ((m1 if w == 1 else m2) >> b) & 1))
            b0 = base.get(o[k], {})
            for col, v in flagged:
                if col in b0 and b0[col] == v and type(b0[col]) is type(v):
                    bad[(t + "_override", "bit equal to the base value")] += 1
                    if len(EXAMPLES[("canon", t)]) < 3:
                        EXAMPLES[("canon", t)].append(f"{k} {o[k]} mask {o['expansion_mask']}: {col}")
            seen[(o[k], flagged)].append(o["expansion_mask"])
        for (key, _), ms in seen.items():
            if len(ms) > 1 and not split_by_lineage(lin.get((t, key)), ms):
                bad[(t + "_override", "two equal overrides of one key")] += 1
                if len(EXAMPLES[("canon", t)]) < 3:
                    EXAMPLES[("canon", t)].append(f"{k} {key} masks {ms}")
    for t, skip in (("conditions", ("id", "comment")), ("creature_equipment", ("id",))):   # content-addressed: unique content
        keep = [n for n in cols(c, t) if n not in skip]
        for r in c.execute(f'SELECT group_concat(id) FROM "{t}" GROUP BY {", ".join(keep)} HAVING COUNT(*) > 1'):
            bad[(t, "same content under two ids")] += 1
            if len(EXAMPLES[("canon", t)]) < 3:
                EXAMPLES[("canon", t)].append(f"ids {r[0]}")
    own = {t: (col, ent) for t, col, ent in owned(c)}
    hdr = headers(c)
    kids = {child for lst in hdr.values() for child, _ in lst}      # compared as part of their header's content
    every = set(tables(c))
    for t in sorted(every):
        names = cols(c, t)
        if "expansion_mask" not in names or t.startswith("meta_") or t in PATRON_A or is_override(t, every) or t in kids:
            continue
        p = pk(c, t)
        keep = [n for n in names if n != "expansion_mask" and not (p == ["id"] and n == "id")]
        if t in hdr:
            content = defaultdict(list)
            for child, pairs in hdr[t]:
                ccols = cols(c, child)
                extra = [x for x in ccols if x not in {cc for cc, _ in pairs}]
                for r in c.execute(f'SELECT {", ".join(cc for cc, _ in pairs)}, {", ".join(extra)} FROM "{child}"'):
                    content[(child,) + tuple(r[:len(pairs)])].append(tuple(r[len(pairs):]))
            groups = defaultdict(list)
            for r in c.execute(f'SELECT {", ".join(names)} FROM "{t}"'):
                d = dict(zip(names, r))
                kids = tuple(tuple(sorted(content.get((child,) + tuple(d[h] for _, h in pairs), []), key=str)) for child, pairs in hdr[t])
                groups[(tuple(d[n] for n in keep), kids)].append(d["expansion_mask"])
            dup = [(k[0], ms) for k, ms in groups.items() if len(ms) > 1]
        else:
            q = (f'SELECT {", ".join(keep)}, group_concat(expansion_mask) FROM "{t}" GROUP BY {", ".join(keep)} '
                 f'HAVING COUNT(*) > 1')
            dup = [(r[:-1], [int(x) for x in str(r[-1]).split(",")]) for r in c.execute(q)]
        for vals, ms in dup:
            if t in own:
                col, ent = own[t]
                if split_by_lineage(lin.get((ent, vals[keep.index(col)])), ms):
                    continue
            bad[(t, "identical versions split")] += 1
            if len(EXAMPLES[("canon", t)]) < 3:
                key = [k for k in p if k in keep] or keep[:2]
                EXAMPLES[("canon", t)].append(" ".join(f"{k}={vals[keep.index(k)]}" for k in key) + f" masks {ms}")
    say(f"[12] canonical form: {sum(bad.values())} violation(s)"
        + ("" if not bad else "  " + ", ".join(f"{t} ({why}): {n} e.g. {EXAMPLES[('canon', t.removesuffix('_override'))] or EXAMPLES[('canon', t)]}"
                                               for (t, why), n in bad.items())))
    if bad:
        FAIL.append("canonical form")


def split_by_lineage(lmasks, ms) -> bool:
    """True when the masks `ms` of equal rows each lie in a different lineage (D49 split)."""
    if not lmasks:
        return False
    owner = []
    for m in ms:
        hit = [i for i, lm in enumerate(lmasks) if lm & m]
        if len(hit) != 1:
            return False
        owner.append(hit[0])
    return len(set(owner)) == len(owner)


SG_REFS = (("spawn_group_spawn", "guid", ("creature", "gameobject"), "Guid"),
           ("spawn_group_entry", "entry", ("creature_template", "gameobject_template"), "Entry"),
           ("spawn_group_squad", "guid", ("creature", "gameobject"), "Guid"),
           ("spawn_group_squad", "entry", ("creature_template", "gameobject_template"), "Entry"))


def check_spawn_groups(c, ex):
    """[13] polymorphic references of spawn groups: a member (guid) or entry of a group of type 0 is a creature,
    otherwise a gameobject, present in every expansion of the row's mask (with the group's type in that
    expansion); else it must be the same orphan in the source of that expansion (R-ORPHAN-KEPT, D35, D49)."""
    gtype = {}
    for gid, m, gt in c.execute("SELECT spawn_group_id, expansion_mask, group_type FROM spawn_group_version"):
        for e in EXPS:
            if m & BIT[e]:
                gtype[(gid, e)] = gt
    bad, kept, checked = Counter(), Counter(), 0
    src_cache = {}
    for table, col, kinds, scol in SG_REFS:
        for gid, v, m in c.execute(f'SELECT spawn_group_id, "{col}", expansion_mask FROM "{table}"'):
            if not v:
                continue
            for e in EXPS:
                if not m & BIT[e]:
                    continue
                checked += 1
                gt = gtype.get((gid, e))
                if gt is None:
                    bad[(table, "no group version")] += 1
                    continue
                target = kinds[0] if gt == 0 else kinds[1]
                if ex[target].get(v, 0) & BIT[e]:
                    continue
                if INVARIANTS:
                    fk = (table, col, e, repr((gid, v)))
                    if fk in frozen_kept():
                        kept[(table, col, e)] += 1
                        KEPT_SEEN.add(fk)
                    else:
                        bad[(table, f"{col} absent from {target}")] += 1
                        if len(EXAMPLES[("sg", table)]) < 3:
                            EXAMPLES[("sg", table)].append(f"group {gid} {col} {v} in {e}")
                    continue
                key = (e, table, scol)
                if key not in src_cache:
                    conn = src.connect(e)
                    st = dict(conn.execute("SELECT Id, Type FROM spawn_group"))
                    have = {kk: {r[0] for r in conn.execute(f"SELECT {kc} FROM {kk}")}
                            for kk, kc in (("creature", "guid"), ("gameobject", "guid"), ("creature_template", "Entry"),
                                           ("gameobject_template", "entry"))}
                    src_cache[key] = {(i, x) for i, x in conn.execute(f"SELECT Id, {scol} FROM {table}")
                                      if x and i in st and x not in have[kinds[0] if st[i] == 0 else kinds[1]]}
                if (gid, v) in src_cache[key]:
                    kept[(table, col, e)] += 1
                    KEPT_SEEN.add((table, col, e, repr((gid, v))))
                else:
                    bad[(table, f"{col} absent from {target}")] += 1
                    if len(EXAMPLES[("sg", table)]) < 3:
                        EXAMPLES[("sg", table)].append(f"group {gid} {col} {v} in {e}")
    say(f"[13] spawn group references by group type: {checked} checked, {sum(bad.values())} violations"
        + (f" ({sum(kept.values())} kept orphans of the source, R-ORPHAN-KEPT: "
           + ", ".join(f"{t}.{col} {e} {n}" for (t, col, e), n in kept.items()) + ")" if kept else "")
        + ("" if not bad else "  " + ", ".join(f"{t} {why}: {n} e.g. {EXAMPLES[('sg', t)]}" for (t, why), n in bad.items())))
    if bad:
        FAIL.append("spawn group references")


def check_lineages(c, lin):
    """[14] lineage invariant (D49): a reference to a recycled id may cover several lineages, but no row of the
    entity's own data (a table keyed by the entity: children, overrides, translations) meets two lineages."""
    bad = Counter()
    for t, col, ent in owned(c):
        for v, m in c.execute(f'SELECT "{col}", expansion_mask FROM "{t}"'):
            lm = lin.get((ent, v))
            if lm and sum(1 for x in lm if x & m) > 1:
                bad[t] += 1
                if len(EXAMPLES[("lin", t)]) < 3:
                    EXAMPLES[("lin", t)].append(f"{col} {v} mask {m} lineages {lm}")
    say(f"[14] own data of a recycled id serving two lineages (D49): {sum(bad.values())}"
        + ("" if not bad else "  " + ", ".join(f"{t}: {n} e.g. {EXAMPLES[('lin', t)]}" for t, n in bad.items())))
    if bad:
        FAIL.append("lineages")


# translation of a child row -> (child table, key columns shared with it): the SQL FK only reaches the entity
LOCALE_CHILD = {"quest_req_goal_locale": ("quest_req_goal", ("quest_id", "slot")),
                "gossip_menu_option_locale": ("gossip_menu_option", ("gossip_menu_id", "option_index"))}
# D58 / D59: in an expansion where a quest objective has no goal row (no English objective) but its quest exists, the
# objective may carry the translation the first level of that expansion gives it (R-LOC-GOAL-KEPT, R-LOC-FL-SHOWN: the
# core sends it); the values themselves are checked by value_check
NO_ENGLISH_CHILD = {"quest_req_goal_locale": ("quest_template", "entry")}


def check_child_translations(c):
    """[15] a translation of a child row (quest objective, gossip option) exists only where the child exists: its
    key is a row of the child table in every expansion of the translation's mask (no FK can say it: the child's key
    holds expansion_mask). Only exception (D58 / D59): an objective translated in an expansion where it has no goal row
    (no English objective) and its quest exists."""
    bad = Counter()
    n = kept = 0
    for t, (child, keys) in LOCALE_CHILD.items():
        have = defaultdict(int)
        for *k, m in c.execute(f'SELECT {", ".join(keys)}, expansion_mask FROM "{child}"'):
            have[tuple(k)] |= m
        parent = {}
        if t in NO_ENGLISH_CHILD:
            ptbl, pkey = NO_ENGLISH_CHILD[t]
            parent = dict(c.execute(f'SELECT "{pkey}", expansion_mask FROM "{ptbl}"'))
        for *k, m in c.execute(f'SELECT {", ".join(keys)}, expansion_mask FROM "{t}"'):
            n += 1
            k = tuple(k)
            rest = m & ~have.get(k, 0)                  # expansions of the translation without the child row
            if rest and parent and not rest & ~parent.get(k[0], 0):
                kept += 1
            elif rest:
                bad[t] += 1
    say(f"[15] translations of child rows present in every expansion of their mask: {n} checked, {sum(bad.values())} violations"
        f" ({kept} objectives translated in an expansion without goal row, where their quest exists: D58 / D59)")
    if bad:
        FAIL.append("child translations")


# key coverage: source table, key SQL (per expansion), cmdb projection SQL (per expansion bit), remap table
COVER = [
    ("creature_template", "SELECT Entry FROM creature_template", "SELECT entry FROM creature_template WHERE expansion_mask & ? != 0"),
    ("creature_template (D42 archive)", "SELECT Entry FROM creature_template", "SELECT creature_id FROM legacy_creature_stats WHERE expansion_mask & ? != 0"),
    ("gameobject_template", "SELECT entry FROM gameobject_template", "SELECT entry FROM gameobject_template WHERE expansion_mask & ? != 0"),
    ("item_template", "SELECT entry FROM item_template", "SELECT entry FROM item_template WHERE expansion_mask & ? != 0"),
    ("quest_template", "SELECT entry FROM quest_template", "SELECT entry FROM quest_template WHERE expansion_mask & ? != 0"),
    ("spell_template (spell DB)", "SELECT Id FROM spell.spell_template", "SELECT id FROM spell WHERE expansion_mask & ? != 0"),
    ("creature", "SELECT guid FROM creature", "SELECT guid FROM creature WHERE expansion_mask & ? != 0"),
    ("gameobject", "SELECT guid FROM gameobject", "SELECT guid FROM gameobject WHERE expansion_mask & ? != 0"),
    ("creature_loot_template", "SELECT entry || ':' || item FROM creature_loot_template WHERE mincountOrRef >= 0",
     "SELECT loot_id || ':' || item_id FROM loot_item WHERE loot_type = 'creature' AND expansion_mask & ? != 0"),
    ("reference_loot_template", "SELECT entry || ':' || item FROM reference_loot_template WHERE mincountOrRef >= 0",
     "SELECT loot_id || ':' || item_id FROM loot_item WHERE loot_type = 'reference' AND expansion_mask & ? != 0"),
    ("*_loot_template (references)", " UNION ALL ".join(f"SELECT '{lt}:' || entry || ':' || -mincountOrRef FROM {lt}_loot_template WHERE mincountOrRef < 0" for lt in ("creature", "gameobject", "item", "reference", "skinning", "pickpocketing", "fishing", "disenchant", "mail")),
     "SELECT loot_type || ':' || loot_id || ':' || loot_reference_id FROM loot_reference_link WHERE expansion_mask & ? != 0"),
    ("npc_vendor (personal)", "SELECT (entry + 1000000) || ':' || item || ':' || {ec} FROM npc_vendor",
     "SELECT vendor_list_id || ':' || item_id || ':' || extended_cost FROM vendor_list_item WHERE expansion_mask & ? != 0"),
    ("npc_vendor_template", "SELECT entry || ':' || item || ':' || {ec} FROM npc_vendor_template",
     "SELECT vendor_list_id || ':' || item_id || ':' || extended_cost FROM vendor_list_item WHERE expansion_mask & ? != 0"),
    ("npc_trainer (personal)", "SELECT (entry + 1000000) || ':' || spell FROM npc_trainer",
     "SELECT trainer_list_id || ':' || spell_id FROM trainer_list_spell WHERE expansion_mask & ? != 0"),
    ("creature_questrelation", "SELECT id || ':' || quest FROM creature_questrelation",
     "SELECT creature_id || ':' || quest_id FROM creature_quest WHERE role = 'start' AND expansion_mask & ? != 0"),
    ("gossip_menu", "SELECT entry || ':' || text_id FROM gossip_menu", "SELECT gossip_menu_id || ':' || npc_text_id FROM gossip_menu_text WHERE expansion_mask & ? != 0"),
    ("gossip_menu_option", "SELECT menu_id || ':' || id FROM gossip_menu_option",
     "SELECT gossip_menu_id || ':' || option_index FROM gossip_menu_option WHERE expansion_mask & ? != 0"),
    ("npc_text", "SELECT ID FROM npc_text UNION SELECT Id FROM npc_text_broadcast_text", "SELECT npc_text_id FROM npc_text_version WHERE expansion_mask & ? != 0"),
    ("broadcast_text", "SELECT Id FROM broadcast_text", "SELECT broadcast_text_id FROM broadcast_text_version WHERE expansion_mask & ? != 0"),
    ("conditions", "SELECT condition_entry FROM conditions", None),
    ("creature_equip_template", "SELECT entry FROM creature_equip_template", None),
    ("spawn_group", "SELECT Id FROM spawn_group", "SELECT spawn_group_id FROM spawn_group_version WHERE expansion_mask & ? != 0"),
    ("spawn_group_spawn", "SELECT Id || ':' || Guid FROM spawn_group_spawn", "SELECT spawn_group_id || ':' || guid FROM spawn_group_spawn WHERE expansion_mask & ? != 0"),
    ("creature_addon", "SELECT guid FROM creature_addon", "SELECT guid FROM creature_spawn_addon WHERE expansion_mask & ? != 0"),
    ("gameobject_addon", "SELECT guid FROM gameobject_addon", "SELECT guid FROM gameobject_spawn_addon WHERE expansion_mask & ? != 0"),
    ("creature_spawn_entry", "SELECT guid || ':' || entry FROM creature_spawn_entry", "SELECT guid || ':' || creature_id FROM creature_spawn_entry WHERE expansion_mask & ? != 0"),
    ("game_event", "SELECT entry FROM game_event", "SELECT game_event_id FROM game_event_version WHERE expansion_mask & ? != 0"),
    ("game_event_creature", "SELECT guid || ':' || abs(event) FROM game_event_creature",
     "SELECT guid || ':' || game_event_id FROM game_event_creature WHERE expansion_mask & ? != 0"),
    ("page_text", "SELECT entry FROM page_text", "SELECT page_text_id FROM page_text_version WHERE expansion_mask & ? != 0"),
    ("areatrigger_teleport", "SELECT id FROM areatrigger_teleport", "SELECT areatrigger_teleport_id FROM areatrigger_teleport_version WHERE expansion_mask & ? != 0"),
    ("quest_poi", "SELECT questId || ':' || poiId FROM quest_poi", "SELECT quest_id || ':' || poi_id FROM quest_poi WHERE expansion_mask & ? != 0"),
    ("spell_proc_event", "SELECT entry FROM spell_proc_event", "SELECT spell_id FROM spell_proc WHERE expansion_mask & ? != 0"),
    ("spell_script_target", "SELECT entry || ':' || type || ':' || targetEntry FROM spell_script_target",
     "SELECT spell_id || ':' || target_type || ':' || target_entry FROM spell_implicit_target WHERE expansion_mask & ? != 0"),
    ("spell_chain", "SELECT spell_id FROM spell_chain", "SELECT spell_id FROM spell_chain WHERE expansion_mask & ? != 0"),
    ("creature_template_spells+charmed", None, None),
]


DOUBLE_MAX = "1.7976931348623157e308"
VARCHAR_N = re.compile(r"VARCHAR\((\d+)\)")


def domain_condition(typ: str, name: str, notnull: bool) -> str | None:
    """SQL condition true for a cell of column `name` outside the domain of its declared type (None: a type outside the
    portable set of the format)."""
    q, t = f'"{name}"', typ.upper()
    conds = [f"{q} IS NULL"] if notnull else []
    if t == "INTEGER":
        conds.append(f"(typeof({q}) NOT IN ('integer', 'null') OR {q} NOT BETWEEN -2147483648 AND 2147483647)")
    elif t == "BIGINT":
        conds.append(f"typeof({q}) NOT IN ('integer', 'null')")
    elif t == "DOUBLE PRECISION":
        conds.append(f"(typeof({q}) NOT IN ('real', 'integer', 'null') OR abs({q}) > {DOUBLE_MAX})")
    elif t == "TEXT" or VARCHAR_N.fullmatch(t):
        m = VARCHAR_N.fullmatch(t)
        conds.append(f"(typeof({q}) NOT IN ('text', 'null') OR instr(CAST({q} AS BLOB), x'00') > 0"
                     + (f" OR length({q}) > {m.group(1)}" if m else "") + ")")
    else:
        return None
    return " OR ".join(conds)


def check_domains(c):
    """[16] every cell inside the domain of its declared type, as MariaDB (strict) and PostgreSQL accept it: one scan
    per table, one counter per column."""
    bad = Counter()
    for t in tables(c):
        info = list(c.execute(f'PRAGMA table_info("{t}")'))
        key = pk(c, t) or ["rowid"]
        conds = []
        for _, name, typ, notnull, _, _ in info:
            cond = domain_condition(typ, name, bool(notnull))
            if cond is None:
                bad[(t, name)] += 1
                EXAMPLES[("dom", t, name)].append(f"type {typ!r} outside the portable set")
                continue
            conds.append((name, typ, cond))
        if not conds:
            continue
        counts = c.execute("SELECT " + ", ".join(f"SUM(CASE WHEN {cond} THEN 1 ELSE 0 END)" for _, _, cond in conds)
                           + f' FROM "{t}"').fetchone()
        for (name, typ, cond), n in zip(conds, counts):
            if n:
                bad[(t, name)] += n
                for r in c.execute(f'SELECT {", ".join(chr(34) + k + chr(34) for k in key)}, typeof("{name}"), '
                                   f'substr(quote("{name}"), 1, 40) FROM "{t}" WHERE {cond} LIMIT 3'):
                    EXAMPLES[("dom", t, name)].append(f"{dict(zip(key, r[:-2]))}: {r[-2]} {r[-1]} (not {typ})")
    say(f"[16] cells outside the domain of their column (type, range, length, NUL, BLOB, NULL): {sum(bad.values())}"
        + ("" if not bad else "  " + ", ".join(f"{t}.{col}: {n} e.g. {EXAMPLES[('dom', t, col)][:3]}"
                                                for (t, col), n in bad.items())))
    if bad:
        FAIL.append("domain")


def check_coverage(c):
    say("[8] key coverage (source key present for the same expansion in cmdb; missing = excluded by a counted rule):")
    remap = defaultdict(set)
    for st, si, eb in c.execute("SELECT source_table, source_id, expansion_bit FROM meta_id_remap"):
        remap[(st, eb)].add(si)
    tot_src = tot_miss = 0
    lines = []
    for name, sq, cq in COVER:
        if sq is None:
            continue
        per = []
        for e in EXPS:
            conn = src.connect(e)
            q = sq
            if "{ec}" in q:
                q = q.replace("{ec}", "ExtendedCost" if e != "v" else "0")
            try:
                keys = {str(r[0]) for r in conn.execute(q)}
            except sqlite3.Error:
                per.append(f"{e}=-")
                continue
            if cq is None:   # content-addressed: every legacy id is either kept or remapped
                kept = {str(r[0]) for r in c.execute(f"SELECT id FROM {'conditions' if name == 'conditions' else 'creature_equipment'}")}
                st = "conditions" if name == "conditions" else "creature_equip_template"
                miss = {k for k in keys if k not in kept and int(k) not in remap[(st, BIT[e])]}
                rem = sum(1 for k in keys if int(k) in remap[(st, BIT[e])])
                per.append(f"{e}={len(keys)}/miss {len(miss)}/remap {rem}")
            else:
                mine = {str(r[0]) for r in c.execute(cq, (BIT[e],))}
                miss = keys - mine
                per.append(f"{e}={len(keys)}/miss {len(miss)}")
            tot_src += len(keys)
            tot_miss += len(miss)
        lines.append(f"    {name:32s} " + "  ".join(per))
    for line in lines:
        say(line)
    say(f"    total: {tot_src} source keys, {tot_miss} missing (each one must be explained by a rule in out/rules.tsv)")


def main():
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    say(f"cmdb audit of {DB}" + (" (invariants of the format, without the sources)" if INVARIANTS else ""))
    check_sql_fk(c)
    check_overlap(c)
    ex = existence(c)
    check_per_expansion_refs(c, ex)
    check_conditions(c)
    check_loot(c)
    check_flags(c)
    check_int32(c)
    if not INVARIANTS:
        check_coverage(c)
    check_contracts(c)
    check_mask_bits(c)
    check_table_object(c)
    lin = lineages(c)
    check_canonical(c, lin)
    check_spawn_groups(c, ex)
    check_lineages(c, lin)
    check_child_translations(c)
    check_domains(c)
    if WRITE_KEPT and not INVARIANTS and not FAIL:
        KEPT_FILE.write_text(
            '"""Orphans of the source databases kept by the conversion (R-ORPHAN-KEPT, D35, D49): references to a row\n'
            'that the source of that expansion does not have either. Frozen from the full audit with the sources\n'
            '(`python3 -I tools/audit.py --write-kept-orphans`); `tools/audit.py --invariants` accepts these and no other.\n'
            'Each: (table, column, expansion, repr of the key).\n"""\n'
            "KEPT_ORPHANS = [\n" + "".join(f"    {k!r},\n" for k in sorted(KEPT_SEEN)) + "]\n", encoding="utf-8")
        say(f"{len(KEPT_SEEN)} kept orphans written to {KEPT_FILE.relative_to(ROOT)}")
    say("RESULT: " + ("OK" if not FAIL else "FAIL " + ", ".join(FAIL)))
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
