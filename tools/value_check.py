#!/usr/bin/env python3
"""Value check (D33 (2)): every kept source value, column by column and expansion by expansion, is what
the core of that expansion reads in cmdb, or the result of a declared and counted rule.

    python3 -I tools/value_check.py [base] [-n 3] [--table creature_template] [--rules out/rules.tsv]

For each source table and expansion: read cmdb as the core of that expansion would (tools/cmdb_read.py:
Pattern A base + override_mask, versions, sets), pair every source row with its cmdb row (same key, ids
through meta_id_remap), compare every column of status `kept` / `flag` of generator/data/column-coverage.tsv.
A difference is either one of the declared rules of generator/rules.py, re-implemented HERE from its
definition (this tool never imports the generator: a check reusing the code it checks catches nothing),
flags through the registry (schema/flags), floats equal in float32 (D30); or an error. Source rows absent
from cmdb must be declared purges, and no cmdb row of an expansion may be invented. The rule counts found
are compared with out/rules.tsv. Every `kept` / `flag` column of the coverage matrix is checked, or listed
as pending with its reason. Exit code 1 on any error; the last line is a short summary.
"""
from __future__ import annotations

import argparse
import re
import unicodedata
import struct
import subprocess
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

sys.dont_write_bytecode = True
TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(ROOT))
import sources as SRC  # noqa: E402
from cmdb_read import CmdbReader, CmdbReadError  # noqa: E402
from schema import flags as FLAGS  # noqa: E402  (the registry, round-trip tested on its own: tests/test_flags.py)

EXPS = SRC.EXPANSIONS
BIT = SRC.BIT
COVERAGE = ROOT / "generator/data/column-coverage.tsv"
SKIP = object()          # plan getter result: nothing to compare for this cell
UNDECLARED = "UNDECLARED"  # a transformation the data needs but no rule of generator/rules.py declares (always reported)
SRC_TABLE = {"spell_template": "spell.spell_template"}   # coverage-matrix name -> source table


# ---------------------------------------------------------------------------------------------- floats (D30)

def f32(x):
    """The float32 a core reads for x (None if out of float32 range)."""
    try:
        return struct.unpack("<f", struct.pack("<f", x))[0]
    except (OverflowError, struct.error):
        return None


_SHORT: dict = {}


def shortest_f32(x: float) -> float:
    """Shortest decimal writing giving back the same float32 (D30), re-implemented here."""
    r = _SHORT.get(x)
    if r is None:
        t = f32(x)
        r = t
        if t is not None and t == t:
            for p in range(1, 10):
                s = float(f"{t:.{p}g}")
                if f32(s) == t:
                    r = s
                    break
        if len(_SHORT) < 2_000_000:
            _SHORT[x] = r
    return r


class F:
    """Expected value of a source FLOAT / DOUBLE / DECIMAL column: same float32, shortest writing (R-D30)."""
    __slots__ = ("v",)

    def __init__(self, v):
        self.v = v

    def __repr__(self):
        return f"F({self.v!r})"


class Alt:
    """Expected value with alternatives: [(value, rule or None)], first match wins. `generic` marks the
    pure value rules (R-NULL0, R-EMPTY) that must be applied to every equal value of a column or to none."""
    __slots__ = ("alts", "generic")

    def __init__(self, *alts, generic=False):
        self.alts = alts
        self.generic = generic

    def __repr__(self):
        return "Alt" + repr(self.alts)


def _null0(v):
    return Alt((v, None), (None, "R-NULL0"), generic=True)


def _empty(v):
    return Alt((v, None), (None, "R-EMPTY"), generic=True)


# ---------------------------------------------------------------------------------------------- the checker

class Target:
    """The rows of one cmdb table for one expansion, paired with source rows as they come."""

    def __init__(self, ck: "Checker", table: str, e: str, key, rows=None, explain=None):
        self.ck, self.table, self.e, self.key = ck, table, e, tuple(key)
        self.explain = explain
        self.rows = rows if rows is not None else ck.db.keyed(table, e, self.key)
        self.seen: set = set()
        self.nullable = {c: ck.db.nullable(table, c) for c in ck.db.columns(table)}

    def check(self, key, srow, plan, src: str, drop: str | None = None, drop_detail: str | None = None) -> dict | None:
        """Pair one source row (dict) with the cmdb row of `key`; compare the plan [(cmdb column, getter,
        label)]; getter = source column name (plain value: R-NULL0 / R-EMPTY when the cmdb column is nullable,
        float32 when the source column is a float) or fn(srow) -> expected (value, F, Alt or SKIP).
        `drop` = rule name when the row must be absent (declared purge). Returns the cmdb row."""
        ck, e = self.ck, self.e
        st = ck.stats[self.table]
        if drop:                                       # declared purge: the row must be absent
            st["dropped by rule"] += 1
            ck.count(drop, e, drop_detail or src)
            if key in self.rows and key not in self.seen:
                ck.error(self.table, f"row kept though {drop} drops it", e, f"{src} key {key}")
            return None
        if key in self.seen:
            ck.error(self.table, "two source rows for one cmdb key", e, f"{src} key {key}")
            return None
        self.seen.add(key)
        a = self.rows.get(key)
        if a is None:
            ck.error(self.table, "source row lost", e, f"{src} key {dict(zip(self.key, key))}")
            return None
        st["rows"] += 1
        fl = ck.floats(e, src)
        nul = self.nullable
        for tcol, get, label in plan:
            if type(get) is str:
                v = srow[get]
                if v is None:
                    exp = None
                elif get in fl:
                    exp = F(v)
                elif v == 0 and type(v) is int and nul[tcol]:
                    exp = _null0(v)
                elif v == "" and nul[tcol]:
                    exp = _empty(v)
                else:
                    exp = v
                lab = label or f"{src}.{get}"
            else:
                exp = get(srow)
                if exp is SKIP:
                    continue
                lab = label
            ck.compare(self.table, e, tcol, exp, a[tcol], lab, key)
            rt = ck.remapped_fk(self.table, tcol)
            if rt:
                # a reference to a table whose ids are re-allocated (conditions, equipment): the raw id means nothing
                # across expansions, so compare what the source id and the cmdb id DESIGNATE (content), not the id
                legacy_col = getattr(get, "remap", None)
                if legacy_col is None:
                    ck.error(self.table, "reference to a re-allocated table not remapped / not compared by content", e,
                             f"{tcol} -> {rt} ({lab})")
                else:
                    ck.designates(self.table, e, tcol, rt, srow[legacy_col], a[tcol], key)
        return a

    def finish(self):
        """Rows of this expansion that no source row explains: invented, unless `explain` names a rule."""
        for k, r in self.rows.items():
            if k in self.seen:
                continue
            rule = self.explain(k, r) if self.explain else None
            if rule:
                rule, detail = rule if isinstance(rule, tuple) else (rule, self.table)
                self.ck.count(rule, self.e, detail)
                self.ck.stats[self.table]["extra rows by rule"] += 1
            else:
                self.ck.error(self.table, "row invented (no source row)", self.e, f"key {dict(zip(self.key, k))}")


class FlagExp:
    """Expected flag value with the rules its conversion applies (counted when the value matches)."""
    __slots__ = ("v", "rules")

    def __init__(self, v, rules):
        self.v, self.rules = v, rules


class Checker:
    def __init__(self, db_path: Path, examples: int = 3, only: set | None = None) -> None:
        self.db = CmdbReader(db_path)
        self.src = {e: SRC.connect(e) for e in EXPS}
        self.examples = examples
        self.only = only
        self.counts: Counter = Counter()                 # (rule, exp, detail) -> n
        self.errors: dict = defaultdict(lambda: [0, []])  # (table, kind) -> [n, examples]
        self.warnings: dict = defaultdict(lambda: [0, []])  # (table, kind) -> [n, examples], not blocking
        self.stats: dict = defaultdict(Counter)           # cmdb table -> counters
        self.covered: dict = {}                           # 'source_table.column' -> how
        self.pending: dict = {}                           # 'source_table.column' -> reason
        self.branch: dict = defaultdict(set)              # (table, column, exp, rule) -> {kept, ruled}
        self._floats: dict = {}
        self._defaults: dict = {}
        self.cov = self._coverage()
        ts: dict = defaultdict(set)
        for sc, (_, _, tgt) in self.cov.items():
            for t in tgt.split(", "):
                ts[t].add(sc)
        self.target_source = {t: next(iter(v)) for t, v in ts.items() if len(v) == 1}

    # ------------------------------------------------------------------ references to re-allocated tables

    REMAPPED = {"conditions": "conditions", "creature_equipment": "creature_equip_template"}   # cmdb -> legacy table

    def remapped_fk(self, table: str, col: str) -> str | None:
        """cmdb table re-allocated by content (conditions, creature_equipment) that `table.col` references (FK)."""
        if not hasattr(self, "_fks"):
            self._fks = {}
        if table not in self._fks:
            self._fks[table] = {r[3]: r[2] for r in self.db.conn.execute(f'PRAGMA foreign_key_list("{table}")')}
        t = self._fks[table].get(col)
        return t if t in self.REMAPPED else None

    def _src_cond(self, e, cid, depth=0):
        if not hasattr(self, "_sconds"):
            self._sconds = {}
        if e not in self._sconds:
            self._sconds[e] = {r[0]: r[1:] for r in self.src[e].execute(
                "SELECT condition_entry, type, value1, value2, value3, value4, flags FROM conditions")}
        r = self._sconds[e].get(cid)
        if r is None or depth > 20:
            return ("missing", cid)
        t, *vals, fl = r
        sem = FLAGS.domain("conditions.flags").to_semantic(e, {"flags": fl})
        return (t, *[self._src_cond(e, v, depth + 1) if k + 1 in LOGIC.get(t, ()) and v else v for k, v in enumerate(vals)], sem)

    def _db_cond(self, cid, depth=0):
        if not hasattr(self, "_dconds"):
            self._dconds = {r[0]: r[1:] for r in self.db.conn.execute(
                "SELECT id, condition_type, value_1, value_2, value_3, value_4, flags FROM conditions")}
        r = self._dconds.get(cid)
        if r is None or depth > 20:
            return ("missing", cid)
        t, *vals, fl = r
        return (t, *[self._db_cond(v, depth + 1) if k + 1 in LOGIC.get(t, ()) and v else v for k, v in enumerate(vals)], fl)

    def _src_equip(self, e, eid):
        if not hasattr(self, "_sequip"):
            self._sequip = {}
        if e not in self._sequip:
            raw = ", ".join(c for _, c in RAW_EQUIP)
            d = {}
            if self.has(e, "creature_equip_template_raw"):
                d = {r[0]: (None, None, None) + tuple(x or None for x in r[1:]) for r in self.src[e].execute(
                    f"SELECT entry, {raw} FROM creature_equip_template_raw")}
            d.update({r[0]: tuple(x or None for x in r[1:]) + (None,) * 9 for r in self.src[e].execute(
                "SELECT entry, equipentry1, equipentry2, equipentry3 FROM creature_equip_template")})
            self._sequip[e] = d
        return self._sequip[e].get(eid, ("missing", eid))

    def _db_equip(self, eid):
        if not hasattr(self, "_dequip"):
            raw = ", ".join(t for t, _ in RAW_EQUIP)
            self._dequip = {r[0]: tuple(r[1:]) for r in self.db.conn.execute(
                f"SELECT id, main_hand_item_id, off_hand_item_id, ranged_item_id, {raw} FROM creature_equipment")}
        return self._dequip.get(eid, ("missing", eid))

    def designates(self, table, e, tcol, rt, legacy, actual, key):
        """The source id `legacy` (expansion e) and the cmdb id `actual` must designate the same content."""
        if legacy in (None, 0) or actual is None:
            return
        self.stats[table]["references compared by content"] += 1
        if rt == "conditions":
            want, got = self._src_cond(e, legacy), self._db_cond(actual)
        else:
            want, got = self._src_equip(e, legacy), self._db_equip(actual)
        if want != got:
            self.error(table, f"reference designates another {rt} row than the source", e,
                       f"{tcol} key {key}: source {legacy} = {want}, cmdb {actual} = {got}")

    # ------------------------------------------------------------------ bookkeeping

    def error(self, table, kind, e, example):
        slot = self.errors[(table, kind)]
        slot[0] += 1
        if len(slot[1]) < self.examples:
            slot[1].append(f"{e}: {example}")
        self.stats[table]["errors"] += 1

    def warn(self, table, kind, e, example):
        """A deviation that changes no value read by a core (reported, not blocking)."""
        slot = self.warnings[(table, kind)]
        slot[0] += 1
        if len(slot[1]) < self.examples:
            slot[1].append(f"{e}: {example}")

    def count(self, rule, e, detail, n=1):
        self.counts[(rule, e, detail)] += n

    def cover(self, *cols, how="checked"):
        for c in cols:
            self.covered.setdefault(c, how)

    def compare(self, table, e, tcol, exp, actual, label, key):
        st = self.stats[table]
        st["values"] += 1
        if type(exp) is FlagExp:
            if exp.v != actual:
                self.error(table, f"value differs: {tcol}", e, f"{label} key {key}: expected flags {exp.v!r}, cmdb {actual!r}")
                return
            for rule, detail in exp.rules:
                st[rule] += 1
                self.count(rule, e, detail)
            self.covered.setdefault(label, "checked")
            return
        ok, rule = self.match(exp, actual)
        if not ok:
            self.error(table, f"value differs: {tcol}", e, f"{label} key {key}: expected {exp!r}, cmdb {actual!r}")
            return
        if rule:
            st[rule] += 1
            self.count(rule, e, label.split(".")[0] if rule == "R-D30" else label)
            if isinstance(exp, Alt) and exp.generic:
                self.branch[(table, tcol, e, rule)].add("ruled")
        elif isinstance(exp, Alt) and exp.generic:
            for _, r in exp.alts:
                if r:
                    self.branch[(table, tcol, e, r)].add("kept")
        if label not in self.covered:
            self.covered[label] = "checked"

    def match(self, exp, a):
        """(ok, rule) for an expected spec and the cmdb value."""
        t = type(exp)
        if t is Alt:
            for v, rule in exp.alts:
                ok, r = self.match(v, a)
                if ok:
                    return True, rule or r
            return False, None
        if t is F:                           # D30: exactly the shortest writing of the source float32
            v = exp.v
            if a is None or isinstance(a, str):
                return False, None
            sv = shortest_f32(v)
            if sv is None:                   # outside the float32 range: kept as is
                return a == v, None
            if a != sv:
                return False, None           # another float32, or the same one not written the D30 way
            return True, ("R-D30" if sv != v else None)
        if exp is None:
            return a is None, None
        if a is None:
            return False, None
        return exp == a and isinstance(exp, str) == isinstance(a, str), None

    # ------------------------------------------------------------------ sources

    def fetch(self, e: str, table: str, where: str = "", order: str = "rowid") -> list[dict]:
        """All columns of a source table in source order ([] if the table does not exist in e)."""
        table = SRC_TABLE.get(table, table)
        cols = SRC.columns(self.src[e], table)
        if not cols:
            return []
        schema, _, tbl = table.rpartition(".")
        q = f'SELECT * FROM {schema + "." if schema else ""}"{tbl}" {where} ORDER BY {order}'
        cur = self.src[e].execute(q)
        names = [d[0] for d in cur.description]
        return [dict(zip(names, r)) for r in cur]

    def has(self, e: str, table: str, column: str | None = None) -> bool:
        cols = SRC.columns(self.src[e], SRC_TABLE.get(table, table))
        return bool(cols) and (column is None or column in cols)

    def floats(self, e: str, table: str) -> set:
        k = (e, table)
        if k not in self._floats:
            schema, tbl = SRC.split_table(SRC_TABLE.get(table, table))
            try:
                self._floats[k] = {r[0] for r in self.src[e].execute(
                    f'SELECT column_name FROM "{schema}"._mysql_columns WHERE table_name = ? AND (column_type LIKE '
                    f"'float%' OR column_type LIKE 'double%' OR column_type LIKE 'decimal%')", (tbl,))}
            except Exception:
                self._floats[k] = set()
        return self._floats[k]

    def default(self, e: str, table: str, column: str):
        """MySQL default of a source column, as a Python value (legacy default of array slots)."""
        k = (e, table)
        if k not in self._defaults:
            schema, tbl = SRC.split_table(SRC_TABLE.get(table, table))
            d = {}
            for c, typ, nullable, dv in self.src[e].execute(
                    f'SELECT column_name, column_type, nullable, column_default FROM "{schema}"._mysql_columns WHERE table_name = ?',
                    (tbl,)):
                if (dv is None or dv == "NULL") and not nullable and re.match(r"(float|double|decimal|(tiny|small|medium|big)?int)", typ):
                    d[c] = 0          # NOT NULL number without DEFAULT: the implicit MySQL default is 0
                elif dv is None or dv == "NULL":
                    d[c] = None
                elif re.match(r"(float|double|decimal)", typ):
                    d[c] = float(dv)
                elif re.match(r"(tiny|small|medium|big)?int", typ):
                    d[c] = int(dv)
                else:
                    d[c] = dv.strip("'")
            self._defaults[k] = d
        return self._defaults[k].get(column)

    # ------------------------------------------------------------------ coverage matrix

    def _coverage(self) -> dict:
        out = {}
        with open(COVERAGE, encoding="utf-8") as fh:
            next(fh)
            for line in fh:
                t, c, pres, status, target = line.rstrip("\n").split("\t")
                if status in ("kept", "flag"):
                    out[f"{t}.{c}"] = (pres, status, target)
        return out

    # ------------------------------------------------------------------ flags

    def flag(self, domain: str, e: str, srow: dict, label: str):
        """Expected semantic value of a flag column from the legacy columns of a source row (registry)."""
        d = FLAGS.domain(domain)
        if not d.applies(e):
            return SKIP                       # column absent from e and inert: does not apply (D31 Q1)
        fields = d.fields.get(e)
        if not fields:
            return 0
        legacy = {c: srow.get(c) for c in fields}
        dropped: Counter = Counter()
        sem = d.to_semantic(e, legacy, dropped)
        rules = []
        for (dom, ex, fl), n in dropped.items():
            rules.append(("R-MASK-ALL" if fl.startswith(":") else "R-FLAG-NOOP", f"{dom}.{fl.lstrip(':')}"))
        if sem is None and d.is_null(e, legacy):
            rules.append(("R-NULL0", label))
        elif sem is not None and (len(legacy) > 1 or next(iter(legacy.values())) != sem):
            rules.append(("R-FLAG", domain))
        return FlagExp(sem, rules)




# ============================================================================================== specs: helpers

def ref(ck: Checker, e: str, col: str, remap_table: str | None = None):
    """Getter of an optional reference: 0 -> NULL (R-NULL0), id through meta_id_remap if `remap_table`."""
    rm = ck.db.remap(remap_table, e) if remap_table else {}

    def get(r):
        v = r[col]
        if v is None:
            return None
        if v == 0:
            return _null0(0)
        return rm.get(v, v)
    if remap_table:
        get.remap = col                  # Target.check compares the content this legacy id and the cmdb id designate
    return get


# ---------------------------------------------------------------- value rules of a column whose meaning changes
# Re-implemented from their definition (the meaning statuses of schema/meaning.py), each with its inverse: (forward, inverse, domain of
# the source column in v / t). prove_bijections() checks inverse(forward(x)) == x and injectivity on the whole domain.
def _poi_icon(v):        # enum Poi_Icon: 3.3.5a inserts ICON_POI_BLANK at 0
    return v if v >= 16 else 0 if v == 15 else v + 1


def _poi_icon_back(q):
    return q if q >= 16 else 15 if q == 0 else q - 1


def _anim(p):            # percentage (v/t) -> byte (w), half up; above 100: shifted past 255
    return (p * 255 * 2 + 100) // 200 if p <= 100 else p + 155


def _anim_back(q):
    return (q * 200 + 255) // 510 if q <= 255 else q - 155


BIJECTIONS = {
    "R-POI-ICON": (_poi_icon, _poi_icon_back, range(0, 1 << 16)),          # mediumint unsigned: identity from 16 on
    "R-ANIMPROGRESS": (_anim, _anim_back, range(0, 256)),                   # tinyint unsigned
    # mediumint: linear, so its ends and a stride prove it (and the 32-bit INT of cmdb holds both ends)
    "R-REP-X100": (lambda v: v * 100, lambda q: q // 100 if q % 100 == 0 else None,
                   [-(1 << 23), (1 << 23) - 1, *range(-(1 << 23), 1 << 23, 4099)]),
}


def prove_bijections(ck: "Checker"):
    for rule, (fwd, back, dom) in BIJECTIONS.items():
        seen = {}
        for x in sorted(set(dom)):
            y = fwd(x)
            if back(y) != x or y in seen:
                ck.error("rules", "conversion not exact or not reversible", "-", f"{rule}: {x} -> {y} -> {back(y)}")
                break
            seen[y] = x
        if not -(1 << 31) <= min(seen) <= max(seen) < 1 << 31:
            ck.error("rules", "conversion overflows a 32-bit INT", "-", rule)


def value_rule(ck: "Checker", rule: str, col: str, e: str, applies: str = "vt", clamp_above=None):
    """Getter: the source value of `col` through `rule` in the expansions `applies` (Alt counted when it changes);
    a value above `clamp_above` (outside the documented domain) is also reported under R-CLAMP."""
    fwd = BIJECTIONS[rule][0]

    def get(r):
        v = r[col]
        if e not in applies or v is None:
            return v
        if clamp_above is not None and v > clamp_above:
            ck.count("R-CLAMP", e, f"{BIJECTION_SRC[rule]} > {clamp_above}")
        y = fwd(v)
        return v if y == v else Alt((y, rule))
    return get


def per_exp(factory):
    """Mark an unpivot getter factory fn(e) -> getter (the slot value depends on the expansion)."""
    factory.per_exp = True
    return factory


BIJECTION_SRC = {"R-POI-ICON": "points_of_interest.icon", "R-ANIMPROGRESS": "gameobject_addon.animprogress",
                 "R-REP-X100": "quest_template.RewRepValue"}
# (source table, column) -> getter factory fn(ck, e); used by auto_plan
VALUE_RULES = {
    **{k: (lambda ck, e, c=k[1], pos=pos: bool_rule(c, pos)) for k, pos in {
        ("creature_onkill_reputation", "TeamDependent"): False, ("creature_template", "RacialLeader"): False,
        ("instance_template", "mountAllowed"): False, ("gossip_menu_option", "box_coded"): False,
        ("pet_name_generation", "half"): True, ("npc_spellclick_spells", "quest_start_active"): True,
        ("spell_area", "quest_start_active"): True, ("spell_area", "autocast"): True,
        ("spell_learn_spell", "Active"): True}.items()},
    ("points_of_interest", "icon"): lambda ck, e: value_rule(ck, "R-POI-ICON", "icon", e),
    ("gameobject_addon", "animprogress"): lambda ck, e: value_rule(ck, "R-ANIMPROGRESS", "animprogress", e, clamp_above=100),
}


def auto_plan(ck: Checker, e: str, src: str, target: str, skip=()) -> list:
    """Plan of every `kept` / `flag` column of `src` whose only target in `target` is one column.
    Flag columns go through the registry; *condition_id columns through the condition remap."""
    plan, seen = [], set()
    for sc, (_, status, tgt) in ck.cov.items():
        st, _, col = sc.partition(".")
        if st != src or col in skip:
            continue
        outs = [x.split(".", 1)[1] for x in tgt.split(", ") if x.split(".", 1)[0] == target]
        if len(outs) != 1:
            continue
        tcol = outs[0]
        if not ck.has(e, src, col):
            continue                                   # column absent from this expansion: does not apply
        dom = f"{target}.{tcol}"
        if dom in FLAGS.REGISTRY:
            if tcol in seen:
                ck.cover(sc)
                continue
            plan.append((tcol, (lambda r, dom=dom, lab=sc: ck.flag(dom, e, r, lab)), sc))
        elif ck.remapped_fk(target, tcol) == "conditions":
            plan.append((tcol, ref(ck, e, col, "conditions"), sc))
        elif ck.remapped_fk(target, tcol) == "creature_equipment":
            plan.append((tcol, equipment_ref(ck, e, col), sc))
        elif (src, col) in VALUE_RULES:
            plan.append((tcol, VALUE_RULES[(src, col)](ck, e), sc))
        else:
            plan.append((tcol, col, None))
        seen.add(tcol)
    return plan


def key_flag(ck: Checker, dom: str, e: str, label: str):
    """Key getter of a flag column (race / class masks used as keys): semantic value, rules counted."""
    def get(r):
        x = ck.flag(dom, e, r, label)
        if x is SKIP:
            return None
        for rule, detail in x.rules:
            ck.count(rule, e, detail)
        ck.cover(label)
        return x.v
    return get


def unread(e: str, exps: str):
    """Declared purge R-UNREAD: rows of a table the core of that expansion never reads."""
    return "R-UNREAD" if e in exps else None


def simple(ck: Checker, src: str, target: str, key, *, skip=(), extra=None, drop=None, explain=None,
           rows=None, plan_filter=None):
    """One source row = one cmdb row of `target` per expansion. key = [(cmdb column, source column or fn)]."""
    for e in EXPS:
        srows = rows(e) if rows else ck.fetch(e, src)
        T = Target(ck, target, e, [t for t, _ in key], explain=(lambda k, r, e=e: explain(e, k, r)) if explain else None)
        plan = auto_plan(ck, e, src, target, skip=[s for _, s in key if isinstance(s, str)] + list(skip))
        if extra:
            plan += extra(e)
        if plan_filter:
            plan = plan_filter(e, plan)
        kf = [(s if callable(s) else (lambda r, s=s: r[s])) for _, s in key]
        for r in srows:
            k = tuple(f(r) for f in kf)
            d = drop(e, r) if drop else None
            T.check(k, r, plan, src, drop=d, drop_detail=None)
        T.finish()
        # the plan checks these columns even when the source table is empty (a table a core reads, 0 row today)
        ck.cover(*(f"{src}.{g}" for _, g, lab in plan if isinstance(g, str) and lab is None))
    ck.cover(*(f"{src}.{s}" for _, s in key if isinstance(s, str)))


def bool_rule(col, positive=True):
    """R-BOOL: a value read as a boolean stored as 0 / 1, as its core reads it: Field::GetBool() is x > 0 (`positive`),
    SQLStorage 'l' (GetUInt32() > 0) and `GetUInt8() != 0` are x != 0."""
    def get(r):
        v = r[col]
        if v in (0, 1, None):
            return v
        return Alt((int(v > 0) if positive else int(v != 0), "R-BOOL"))
    return get


# ============================================================================================== specs: simple tables

# (source table, cmdb table, key [(cmdb column, source column)], R-UNREAD expansions)
SIMPLE = [
    # restored by the capability check (D34): tables a core reads from the world DB
    ("faction_store", "faction", [("id", "Entry")], ""),
    ("area_group_template", "area_group", [("id", "Id")], ""),
    ("playercreateinfo_item", "player_create_item", [("race", "race"), ("class", "class"), ("item_id", "itemid")], ""),
    ("spell_affect", "spell_affect", [("spell_id", "entry"), ("effect_index", "effectId")], ""),
    ("spam_records", "spam_record", [("id", "id")], ""),
    ("string_id", "string_id_version", [("string_id", "Id")], ""),
    ("worldstate_name", "worldstate_name", [("worldstate_id", "Id")], ""),
    ("worldstate_expression", "worldstate_expression_version", [("worldstate_expression_id", "Id")], ""),
    ("command", "command", [("name", "name")], ""),
    ("reserved_name", "reserved_name", [("name", "name")], ""),
    ("warden_scans", "warden_scan", [("id", "id")], ""),
    ("mangos_string", "server_string_version", [("server_string_id", "entry")], ""),
    ("points_of_interest", "point_of_interest_version", [("point_of_interest_id", "entry")], ""),
    ("trainer_greeting", "trainer_greeting", [("creature_id", "Entry")], ""),
    ("page_text", "page_text_version", [("page_text_id", "entry")], ""),
    ("creature_immunities", "creature_immunity",
     [("creature_id", "Entry"), ("set_id", "SetId"), ("immunity_type", "Type"), ("immunity_value", "Value")], ""),
    ("creature_template_classlevelstats", "creature_classlevelstats", [("unit_class", "Class"), ("level", "Level")], ""),
    ("creature_template", "legacy_creature_stats", [("creature_id", "Entry")], ""),   # D42 archive, every value exact
    ("creature_template_classlevelstats", "legacy_classlevelstats", [("unit_class", "Class"), ("level", "Level")], ""),  # D45
    ("creature_model_info", "creature_model_info", [("display_id", "modelid")], ""),
    ("pet_autocast_spell_list", "pet_autocast_spell", [("creature_id", "CreatureEntry"), ("spell_id", "SpellId")], ""),
    ("creature_conditional_spawn", "creature_conditional_spawn", [("guid", "Guid")], ""),
    ("creature_spawn_data", "creature_spawn_data", [("guid", "Guid")], ""),
    ("npc_gossip", "creature_spawn_gossip", [("guid", "npc_guid")], ""),
    ("creature_battleground", "creature_battleground", [("guid", "guid")], ""),
    ("gameobject_battleground", "gameobject_battleground", [("guid", "guid")], ""),
    ("spawn_group", "spawn_group_version", [("spawn_group_id", "Id")], ""),
    ("spawn_group_entry", "spawn_group_entry", [("spawn_group_id", "Id"), ("entry", "Entry")], ""),
    ("spawn_group_spawn", "spawn_group_spawn", [("spawn_group_id", "Id"), ("guid", "Guid")], ""),
    ("spawn_group_formation", "spawn_group_formation", [("spawn_group_id", "Id")], ""),
    ("spawn_group_linked_group", "spawn_group_link", [("spawn_group_id", "Id"), ("linked_spawn_group_id", "LinkedId")], ""),
    ("spawn_group_squad", "spawn_group_squad", [("spawn_group_id", "Id"), ("squad_id", "SquadId"), ("guid", "Guid")], ""),
    ("item_enchantment_template", "item_random_enchantment", [("group_id", "entry"), ("enchant_id", "ench")], ""),
    ("item_required_target", "item_required_target",
     [("item_id", "entry"), ("target_type", "type"), ("target_entry", "targetEntry")], ""),
    ("skill_discovery_template", "skill_discovery", [("spell_id", "spellId"), ("required_spell_id", "reqSpell")], "v"),
    ("skill_extra_item_template", "skill_extra_item", [("spell_id", "spellId")], "v"),
    ("skill_fishing_base_level", "skill_fishing_base_level", [("area_id", "entry")], ""),
    ("areatrigger_involvedrelation", "areatrigger_quest", [("areatrigger_id", "id")], ""),
    ("quest_poi", "quest_poi", [("quest_id", "questId"), ("poi_id", "poiId")], "v"),
    ("instance_template", "instance_template", [("map_id", "map")], ""),
    ("access_requirement", "instance_access", [("map_id", "mapId"), ("difficulty", "difficulty")], ""),
    ("areatrigger_teleport", "areatrigger_teleport_version", [("areatrigger_teleport_id", "id")], ""),
    ("areatrigger_tavern", "areatrigger_tavern", [("areatrigger_id", "id")], ""),
    ("world_safe_locs", "world_safe_loc_version", [("world_safe_loc_id", "id")], ""),
    ("game_graveyard_zone", "graveyard_zone",
     [("world_safe_loc_id", "id"), ("ghost_zone_id", "ghost_loc"), ("link_kind", "link_kind")], ""),
    ("battleground_template", "battleground_template_version", [("battleground_template_id", "id")], ""),
    ("battlemaster_entry", "battlemaster", [("creature_id", "entry")], ""),
    ("battleground_events", "battleground_event", [("map_id", "map"), ("event_1", "event1"), ("event_2", "event2")], ""),
    ("game_tele", "game_tele", [("id", "id")], ""),
    ("taxi_shortcuts", "taxi_shortcut", [("path_id", "pathid")], ""),
    ("transports", "transport", [("gameobject_id", "entry")], ""),
    ("game_event_quest", "game_event_quest", [("quest_id", "quest"), ("game_event_id", "event")], ""),
    ("player_classlevelstats", "player_classlevelstats", [("unit_class", "class"), ("level", "level")], ""),
    ("player_levelstats", "player_levelstats", [("race", "race"), ("unit_class", "class"), ("level", "level")], ""),
    ("playercreateinfo", "player_create_info", [("race", "race"), ("unit_class", "class")], ""),
    ("playercreateinfo_action", "player_create_action", [("race", "race"), ("unit_class", "class"), ("button", "button")], ""),
    ("playercreateinfo_spell", "player_create_spell", [("race", "race"), ("unit_class", "class"), ("spell_id", "Spell")], ""),
    ("pet_levelstats", "pet_levelstats", [("creature_id", "creature_entry"), ("level", "level")], ""),
    ("pet_name_generation", "pet_name_generation", [("id", "id")], ""),
    ("reputation_reward_rate", "reputation_reward_rate", [("faction_id", "faction")], ""),
    ("vehicle_accessory", "vehicle_accessory", [("vehicle_creature_id", "vehicle_entry"), ("seat_id", "seat")], "v"),
    ("vehicle_seat_addon", "vehicle_seat_addon", [("seat_id", "SeatEntry")], ""),
    ("achievement_reward", "achievement_reward", [("achievement_id", "entry"), ("gender", "gender")], ""),
    ("lfg_dungeon_template", "lfg_dungeon_template", [("dungeon_id", "dungeonId")], ""),
    ("lfg_dungeon_rewards", "lfg_dungeon_reward", [("dungeon_id", "dungeonId"), ("max_level", "maxLevel")], ""),
    ("spell_proc_item_enchant", "spell_proc_item_enchant", [("spell_id", "entry")], ""),
    ("spell_chain", "spell_chain", [("spell_id", "spell_id")], ""),
    ("spell_group", "spell_group_version", [("spell_group_id", "Id")], ""),
    ("spell_group_spell", "spell_group_spell", [("spell_group_id", "Id"), ("spell_id", "SpellId")], ""),
    ("spell_learn_spell", "spell_learn_spell", [("spell_id", "entry"), ("learned_spell_id", "SpellID")], ""),
    ("spell_target_position", "spell_target_position", [("spell_id", "id")], ""),
    ("spell_script_target", "spell_implicit_target",
     [("spell_id", "entry"), ("target_type", "type"), ("target_entry", "targetEntry")], ""),
]


def spec_simple(ck: Checker):
    for src, target, key, unread_in in SIMPLE:
        if ck.only and target not in ck.only:
            continue
        drop = (lambda e, r, u=unread_in: unread(e, u)) if unread_in else None
        simple(ck, src, target, key, drop=drop)


def spec_instance_ghost_entrance(ck: Checker):
    """instance_template.ghostEntrance*: 1.12 only (t/w read Map.dbc); no row for an expansion without the columns."""
    simple(ck, "instance_template", "instance_ghost_entrance", [("map_id", "map")],
           rows=lambda e: ck.fetch(e, "instance_template") if ck.has(e, "instance_template", "ghostEntranceMap") else [],
           plan_filter=lambda e, plan: [p for p in plan if p[0] != "map_id"])


FACTION_LOCALES = ("koKR", "frFR", "deDE", "zhCN", "zhTW", "esES", "esMX", "ruRU")   # Faction.dbc name slots 2..9


def spec_faction_locale(ck: Checker):
    """faction_store.FactionName2..9 (2.4.3 DBC locale slots) -> faction_locale: one row per non-empty name."""
    for e in EXPS:
        T = Target(ck, "faction_locale", e, ("faction_id", "locale"))
        for r in ck.fetch(e, "faction_store"):
            for i, lc in enumerate(FACTION_LOCALES, 2):
                v = r[f"FactionName{i}"]
                if v in (None, ""):
                    continue
                T.check((r["Entry"], lc), r, [("name", f"FactionName{i}", None)], "faction_store")
        T.finish()
    ck.cover(*(f"faction_store.FactionName{i}" for i in range(2, 10)))


def spec_achievement_requirement(ck: Checker):
    """achievement_criteria_requirement: value1 of type 25 (ACHIEVEMENT_CRITERIA_REQUIRE_WORLDSTATE_CONDITION) is a condition
    id (polymorphic reference, schema/capability.LOGICAL_REFS): re-allocated by R-COND, compared by designated content."""
    def extra(e):
        rm = ck.db.remap("conditions", e)

        def value1(r):
            v = r["value1"]
            if r["type"] != 25 or not v:
                return v
            got = ck.db.conn.execute("SELECT value_1 FROM achievement_criteria_requirement WHERE criteria_id = ? AND "
                                     "requirement_type = 25 AND (expansion_mask & ?) != 0", (r["criteria_id"], BIT[e])).fetchone()
            if got:
                ck.designates("achievement_criteria_requirement", e, "value_1", "conditions", v, got[0], (r["criteria_id"], 25))
            return rm.get(v, v)
        return [("value_1", value1, "achievement_criteria_requirement.value1")]
    simple(ck, "achievement_criteria_requirement", "achievement_criteria_requirement",
           [("criteria_id", "criteria_id"), ("requirement_type", "type")], skip=("value1",), extra=extra)


def spec_onkill(ck: Checker):
    simple(ck, "creature_onkill_reputation", "creature_onkill_reputation", [("creature_id", "creature_id")],
           skip=("IsTeamAward1", "IsTeamAward2"),
           extra=lambda e: [("is_team_award_1", bool_rule("IsTeamAward1"), "creature_onkill_reputation.IsTeamAward1"),
                            ("is_team_award_2", bool_rule("IsTeamAward2"), "creature_onkill_reputation.IsTeamAward2")])


def spec_signed_event(ck: Checker):
    """game_event_creature / _gameobject: event < 0 = despawn during the event (R-SIGN)."""
    for src in ("game_event_creature", "game_event_gameobject"):
        for e in EXPS:
            T = Target(ck, src, e, ("guid", "game_event_id", "despawn"))
            for r in ck.fetch(e, src):
                ev = r["event"]
                if ev < 0:
                    ck.count("R-SIGN", e, f"{src}.event < 0")
                T.check((r["guid"], abs(ev), 1 if ev < 0 else 0), r, [], src)
            T.finish()
        ck.cover(f"{src}.guid", f"{src}.event")


def spec_masked_keys(ck: Checker):
    """Tables whose key holds a race / class mask (registry, D31 Q8)."""
    for src, target, keys, unread_in in [
        ("creature_model_race", "creature_model_race", [("display_id", "modelid"), ("race_mask", "racemask")], "v"),
        ("game_event_mail", "game_event_mail", [("game_event_id", "event"), ("race_mask", "raceMask"), ("quest_id", "quest")], ""),
        ("mail_level_reward", "mail_level_reward", [("level", "level"), ("race_mask", "raceMask")], "v"),
        ("playercreateinfo_skills", "player_create_skill",
         [("race_mask", "raceMask"), ("class_mask", "classMask"), ("skill_id", "skill")], ""),
    ]:
        for e in EXPS:
            T = Target(ck, target, e, [t for t, _ in keys])
            kf = []
            for t, s in keys:
                dom = f"{target}.{t}"
                kf.append(key_flag(ck, dom, e, f"{src}.{s}") if dom in FLAGS.REGISTRY else (lambda r, s=s: r[s]))
            plan = auto_plan(ck, e, src, target, skip=[s for _, s in keys])
            for r in ck.fetch(e, src):
                if unread(e, unread_in):
                    ck.count("R-UNREAD", e, src)
                    ck.stats[target]["dropped by rule"] += 1
                    continue
                T.check(tuple(f(r) for f in kf), r, plan, src)
            T.finish()
        ck.cover(*(f"{src}.{s}" for _, s in keys))



# ============================================================================================== specs: content-addressed ids

LOGIC = {-1: (1, 2, 3, 4), -2: (1, 2, 3, 4), -3: (1,)}   # AND / OR (value3, value4 optional) / NOT: condition ids (Conditions.cpp Meets)


def spec_conditions(ck: Checker):
    """conditions: content-addressed, no mask; legacy id -> cmdb id via meta_id_remap (R-COND)."""
    actual = {r["id"]: r for r in ck.db.rows("conditions", "w")}
    claimed: dict = {}
    comments: dict = defaultdict(list)            # cmdb id -> [(exp order, legacy id, comment)]
    kept_comment: dict = {}
    for e in EXPS:
        rm = ck.db.remap("conditions", e)
        ck.count("R-COND", e, "conditions", len(rm))
        T = Target(ck, "conditions", e, ("id",), rows={(k,): v for k, v in actual.items()})
        for r in ck.fetch(e, "conditions"):
            tid = rm.get(r["condition_entry"], r["condition_entry"])
            if r["comments"]:
                comments[tid].append((EXPS.index(e), r["condition_entry"], r["comments"]))
            if (tid,) in T.seen:                  # two legacy ids of one expansion merged on one tuple
                T.seen.discard((tid,))
            plan = [("condition_type", "type", None),
                    ("flags", lambda r, e=e: ck.flag("conditions.flags", e, r, "conditions.flags"), "conditions.flags")]
            for k in (1, 2, 3, 4):
                if k in LOGIC.get(r["type"], ()):
                    plan.append((f"value_{k}", lambda r, k=k, rm=rm: rm.get(r[f"value{k}"], r[f"value{k}"]), f"conditions.value{k}"))
                else:
                    plan.append((f"value_{k}", f"value{k}", None))
            if T.check((tid,), r, plan, "conditions"):
                claimed[tid] = True
        ck.cover("conditions.condition_entry", "conditions.comments")
    for tid, a in actual.items():
        if tid in claimed:
            # R-COND-COMMENT: every distinct source comment, one per line, in (expansion, legacy id) order
            want: list = []
            for x, _, c in sorted(comments[tid]):
                if c not in want:
                    if want:
                        ck.count("R-COND-COMMENT", EXPS[x], "conditions.comments")
                    want.append(c)
            ck.stats["conditions"]["values"] += 1
            if a["comment"] != ("\n".join(want) or None):
                ck.error("conditions", "comment differs from the merged source comments", "-",
                         f"id {tid}: {a['comment']!r} vs {want}")
        elif not in_ranges(tid, id_ranges(ck, "conditions")):     # synthetic OR (R-GOSSIP-OR): a reserved range
            ck.error("conditions", "row invented (no source row)", "-", f"id {tid}")


RAW_EQUIP = [(f"raw_{k}_{i}", f"{c}{i}") for k, c in (("display_id", "equipmodel"), ("info", "equipinfo"), ("slot", "equipslot"))
             for i in (1, 2, 3)]


def spec_equipment(ck: Checker):
    """creature_equip_template (+ creature_equip_template_raw, 2.4.3) -> creature_equipment: content-addressed (R-EQUIP)."""
    actual = {(r["id"],): r for r in ck.db.rows("creature_equipment", "w")}
    claimed = set()
    for e in EXPS:
        rm = ck.db.remap("creature_equip_template", e)
        ck.count("R-EQUIP", e, "creature_equip_template", len(rm))
        T = Target(ck, "creature_equipment", e, ("id",), rows=actual)
        normal = set()
        for r in ck.fetch(e, "creature_equip_template"):
            normal.add(r["entry"])
            tid = rm.get(r["entry"], r["entry"])
            T.seen.discard((tid,))
            plan = [(f"{slot}_item_id", (lambda r, i=i: _null0(0) if r[f"equipentry{i}"] == 0 else r[f"equipentry{i}"]),
                     "creature_equip_template.equipentry")
                    for i, slot in ((1, "main_hand"), (2, "off_hand"), (3, "ranged"))]
            plan += [(t, lambda r: None, None) for t, _ in RAW_EQUIP]
            if T.check((tid,), r, plan, "creature_equip_template"):
                claimed.add(tid)
        rmr = ck.db.remap("creature_equip_template_raw", e)
        ck.count("R-EQUIP", e, "creature_equip_template_raw", len(rmr))
        for r in ck.fetch(e, "creature_equip_template_raw"):
            if r["entry"] in normal:            # shadowed by the normal row (the core reads the normal one)
                continue
            tid = rmr.get(r["entry"], r["entry"])
            T.seen.discard((tid,))
            plan = [(f"{slot}_item_id", lambda r: None, None) for slot in ("main_hand", "off_hand", "ranged")]
            plan += [(t, (lambda r, c=c: Alt((None, "R-NULL0")) if r[c] == 0 else r[c]), f"creature_equip_template_raw.{c}")
                     for t, c in RAW_EQUIP]
            if T.check((tid,), r, plan, "creature_equip_template_raw"):
                claimed.add(tid)
    for (tid,) in actual:
        if tid not in claimed:
            ck.error("creature_equipment", "row invented (no source row)", "-", f"id {tid}")
    ck.cover("creature_equip_template.entry", "creature_equip_template.equipentry1",
             "creature_equip_template.equipentry2", "creature_equip_template.equipentry3",
             "creature_equip_template_raw.entry", *(f"creature_equip_template_raw.{c}" for _, c in RAW_EQUIP))


def equipment_ref(ck: Checker, e: str, col: str):
    """Reference to a creature_equip_template (or 2.4.3 raw) id: 0 -> NULL (R-NULL0), id through meta_id_remap."""
    rm = {**ck.db.remap("creature_equip_template_raw", e), **ck.db.remap("creature_equip_template", e)}

    def get(r):
        v = r[col]
        if v == 0:
            return _null0(0)
        return rm.get(v, v)
    get.remap = col
    return get


# ============================================================================================== specs: other special tables

def spec_spawn_template(ck: Checker):
    """creature_spawn_data_template: -1 / 0 sentinels (inherit), equipment mode (B2.8)."""
    for e in EXPS:
        equips = {r[0] for r in ck.src[e].execute("SELECT entry FROM creature_equip_template")}
        rm = ck.db.remap("creature_equip_template", e)

        def mode(r):
            v = r["EquipmentId"]
            if v < -1 or (v > 0 and v not in equips):
                # Creature::LoadEquipment(id) returns before any change when the id has no row: same as 0 (D34)
                return Alt(("none", "R-ORPHAN-REF"))
            if v in (-1, 0):                  # sentinel -> mode (R-EQUIP-MODE): -1 keep the template's, 0 none
                ck.count("R-EQUIP-MODE", e, "creature_spawn_data_template.EquipmentId")
                return "inherit" if v == -1 else "none"
            return "set"

        def equip(r):
            v = r["EquipmentId"]
            if v <= 0 or v not in equips:
                return None                        # mode 'none' / 'inherit' (counted with the mode)
            return rm.get(v, v)
        equip.remap = "EquipmentId"

        def inherit0(col):
            return lambda r: Alt((None, "R-NULL0")) if r[col] == 0 else r[col]

        extra = [("equipment_mode", mode, "creature_spawn_data_template.EquipmentId|spawn_template.EquipmentId"),
                 ("equipment_id", equip, "creature_spawn_data_template.EquipmentId"),
                 ("faction", inherit0("Faction"), "creature_spawn_data_template.Faction"),
                 ("display_id", inherit0("ModelId"), "creature_spawn_data_template.ModelId")]
        T = Target(ck, "creature_spawn_template_version", e, ("creature_spawn_template_id",))
        plan = auto_plan(ck, e, "creature_spawn_data_template", "creature_spawn_template_version",
                         skip=("Entry", "EquipmentId", "Faction", "ModelId")) + extra
        for r in ck.fetch(e, "creature_spawn_data_template"):
            T.check((r["Entry"],), r, plan, "creature_spawn_data_template")
        T.finish()
    ck.cover("creature_spawn_data_template.Entry")


def spec_gossip_option(ck: Checker):
    """gossip_menu_option: action_menu_id -1 = close the gossip, 0 = none."""
    def action(r):
        v = r["action_menu_id"]
        return Alt((None, "R-SIGN")) if v == -1 else _null0(0) if v == 0 else v

    def closes(r):
        return 1 if r["action_menu_id"] == -1 else 0

    simple(ck, "gossip_menu_option", "gossip_menu_option", [("gossip_menu_id", "menu_id"), ("option_index", "id")],
           skip=("action_menu_id",),
           extra=lambda e: [("action_menu_id", action, "gossip_menu_option.action_menu_id"),
                            ("action_closes_gossip", closes, "gossip_menu_option.action_menu_id")])


def spec_orphans(ck: Checker):
    """Spawn satellites whose spawn does not exist in the same expansion: R-ORPHAN-ROW."""
    for src, target, key, parent in [
        ("creature_spawn_entry", "creature_spawn_entry", [("guid", "guid"), ("creature_id", "entry")], "creature"),
        ("gameobject_spawn_entry", "gameobject_spawn_entry", [("guid", "guid"), ("gameobject_id", "entry")], "gameobject"),
        ("gameobject_addon", "gameobject_spawn_addon", [("guid", "guid")], "gameobject"),
    ]:
        guids = {e: {r[0] for r in ck.src[e].execute(f"SELECT guid FROM {parent}")} for e in EXPS}
        simple(ck, src, target, key, drop=lambda e, r, g=guids: None if r["guid"] in g[e] else "R-ORPHAN-ROW")
        for e in EXPS:                              # detail of out/rules.tsv
            n = ck.counts.pop(("R-ORPHAN-ROW", e, src), 0)
            if n:
                ck.count("R-ORPHAN-ROW", e, f"{src}.guid", n)


def spec_quest_poi_points(ck: Checker):
    """quest_poi_points: no key; point_index = source row order within (quest, poi)."""
    for e in EXPS:
        pois = {(r[0], r[1]) for r in ck.src[e].execute("SELECT questId, poiId FROM quest_poi")} if ck.has(e, "quest_poi") else set()
        T = Target(ck, "quest_poi_point", e, ("quest_id", "poi_id", "point_index"))
        idx: Counter = Counter()
        plan = auto_plan(ck, e, "quest_poi_points", "quest_poi_point", skip=("questId", "poiId"))
        for r in ck.fetch(e, "quest_poi_points"):
            qp = (r["questId"], r["poiId"])
            i = idx[qp]
            idx[qp] += 1
            drop = "R-UNREAD" if e == "v" else None if qp in pois else "R-ORPHAN-ROW"
            T.check((*qp, i), r, plan, "quest_poi_points", drop=drop,
                    drop_detail="quest_poi_points" if drop == "R-UNREAD" else "quest_poi_points without quest_poi")
        T.finish()
    ck.cover("quest_poi_points.questId", "quest_poi_points.poiId")


def is_default(v, d) -> bool:
    """Legacy default of an array slot value (a TEXT column has no MySQL default: '' and NULL are empty)."""
    return v == d or (d is None and v in (None, ""))


def unpivot(ck: Checker, src: str, target: str, key, slots, *, slotcols=None, empty="default", rows=None, drop=None):
    """Flat array -> one cmdb row per slot. key = [(cmdb column, source column)]; slots = [(slot value(s),
    {cmdb column: source column or fn})]; slotcols = cmdb key columns of the slot (default SLOTCOL[target]).
    A slot whose source values all equal their legacy default is not stored (R-EMPTYSLOT); `empty` =
    fn(row, cols) overrides that test. Columns absent from an expansion's source are not compared."""
    slotcols = slotcols or [SLOTCOL[target]]
    for e in EXPS:
        T = Target(ck, target, e, [t for t, _ in key] + list(slotcols))
        empty_e = empty if empty == "default" or getattr(empty, "__code__", None) and empty.__code__.co_argcount == 2 else empty(e)
        srows = rows(e) if rows else ck.fetch(e, src)
        present = set(srows[0]) if srows else set()
        for r in srows:
            base = tuple(r[s] for _, s in key)
            d = drop(e, r) if drop else None
            if d:
                ck.count(d, e, DROP_DETAIL.get((d, target), src))
                ck.stats[target]["dropped by rule"] += 1
                continue
            for slot, cols in slots:
                cols = {t: c for t, c in cols.items() if not isinstance(c, str) or c in present}
                if not any(isinstance(c, str) for c in cols.values()):
                    continue                        # slot absent from this expansion
                if empty == "default":
                    is_empty = all(is_default(r[c], ck.default(e, src, c)) for c in cols.values() if isinstance(c, str))
                else:
                    is_empty = empty_e(r, cols)
                sk = (*base, *(slot if isinstance(slot, tuple) else (slot,)))
                if is_empty:
                    if sk in T.rows:                # harmless (the core reads the defaults) but against R-EMPTYSLOT
                        ck.warn(target, "slot at its legacy defaults stored (R-EMPTYSLOT not applied)", e, f"{src} key {sk}")
                    else:
                        ck.count("R-EMPTYSLOT", e, f"{src} slot")
                        ck.stats[target]["R-EMPTYSLOT"] += 1
                    T.seen.add(sk)
                    continue
                plan = [(t, c(e) if getattr(c, "per_exp", False) else c, None if isinstance(c, str) else f"{src}.{t}")
                        for t, c in cols.items() if t[0] != "_"]
                T.check(sk, r, plan, src)
        T.finish()
    ck.cover(*(f"{src}.{s}" for _, s in key))
    for _, cols in slots:
        ck.cover(*(f"{src}.{c}" for c in cols.values() if isinstance(c, str)))


DROP_DETAIL = {("R-ORPHAN-ROW", "gameobject_template"): "gameobject_template type > 35 (post-WotLK import)",
               ("R-ORPHAN-ROW", "gameobject_template_quest_item"): "gameobject_template type > 35 (post-WotLK import)"}
SLOTCOL = {"game_weather": "season", "reputation_spillover": "slot", "pet_create_spell": "slot", "creature_model": "slot",
           "creature_difficulty": "difficulty", "creature_resistance": "school", "creature_quest_item": "slot",
           "gameobject_template_quest_item": "slot", "gameobject_template_artkit": "slot", "item_stat": "slot",
           "item_resistance": "school", "item_damage": "slot", "item_spell": "slot", "item_socket": "slot",
           "quest_req_goal": "slot", "quest_reward_reputation": "slot", "spell_effect": "effect_index", "spell_reagent": "slot"}


def spec_unpivots_small(ck: Checker):
    seasons = [(name, {"rain_chance": f"{name}_rain_chance", "snow_chance": f"{name}_snow_chance",
                       "storm_chance": f"{name}_storm_chance"}) for name in ("spring", "summer", "fall", "winter")]
    unpivot(ck, "game_weather", "game_weather", [("zone_id", "zone")], seasons)
    unpivot(ck, "reputation_spillover_template", "reputation_spillover", [("faction_id", "faction")],
            [(i, {"target_faction_id": f"faction{i}", "rate": f"rate_{i}", "max_rank": f"rank_{i}"}) for i in range(1, 5)],
            empty=lambda r, c: r[c["target_faction_id"]] == 0)
    unpivot(ck, "petcreateinfo_spell", "pet_create_spell", [("creature_id", "entry")],
            [(i, {"spell_id": f"Spell{i}"}) for i in range(1, 5)])


def spec_merged_pairs(ck: Checker):
    """Two source tables merged into one cmdb table, told apart by a kind column."""
    for target, kcol, parts in [
        ("creature_quest", "role", [("creature_questrelation", "start"), ("creature_involvedrelation", "end")]),
        ("gameobject_quest", "role", [("gameobject_questrelation", "start"), ("gameobject_involvedrelation", "end")]),
    ]:
        ent = "creature_id" if target == "creature_quest" else "gameobject_id"
        for e in EXPS:
            T = Target(ck, target, e, (ent, "quest_id", kcol))
            for src, kind in parts:
                for r in ck.fetch(e, src):
                    T.check((r["id"], r["quest"], kind), r, [], src)
                ck.cover(f"{src}.id", f"{src}.quest")
            T.finish()
    for e in EXPS:
        T = Target(ck, "item_conversion", e, ("item_id", "conversion_kind"))
        for src, kind in (("item_convert", "faction"), ("item_expire_convert", "expire")):
            for r in ck.fetch(e, src):
                T.check((r["entry"], kind), r, [("target_item_id", "item", None)], src, drop=unread(e, "v"))
            ck.cover(f"{src}.entry", f"{src}.item")
        T.finish()
    for e in EXPS:                       # greetings: Type 0 creature, 1 gameobject
        Tc = Target(ck, "creature_quest_greeting", e, ("creature_id",))
        Tg = Target(ck, "gameobject_quest_greeting", e, ("gameobject_id",))
        plan = [("text", "Text", None), ("emote_id", "EmoteId", None), ("emote_delay_ms", "EmoteDelay", None)]
        for r in ck.fetch(e, "questgiver_greeting"):
            T = Tc if r["Type"] == 0 else Tg if r["Type"] == 1 else None
            if T is None:
                ck.error("creature_quest_greeting", "unknown questgiver_greeting.Type", e, str(r))
                continue
            T.check((r["Entry"],), r, plan, "questgiver_greeting")
        Tc.finish()
        Tg.finish()
    ck.cover("questgiver_greeting.Entry", "questgiver_greeting.Type")


def spec_merged_columns(ck: Checker):
    """Two source tables sharing a key merged in one cmdb row (missing side = NULL columns)."""
    for target, key, parts in [
        ("player_level_xp", ("level",), [("player_xp_for_level", "lvl", {"xp_for_next_level": "xp_for_next_level"}),
                                          ("exploration_basexp", "level", {"exploration_base_xp": "basexp"})]),
        ("game_event_version", ("game_event_id",), [("game_event", "entry", None),
                                                     ("game_event_time", "entry", {"start_time": "start_time", "end_time": "end_time"})]),
        ("instance_encounter_version", ("instance_encounter_id",), [
            ("instance_dungeon_encounters", "Id", None),
            ("instance_encounters", "entry", {"credit_type": "creditType", "credit_entry": "creditEntry",
                                               "last_encounter_dungeon": "lastEncounterDungeon"})]),
    ]:
        for e in EXPS:
            T = Target(ck, target, e, key)
            merged: dict = {}
            sides: dict = defaultdict(set)
            for i, (src, kc, cols) in enumerate(parts):
                for r in ck.fetch(e, src):
                    merged.setdefault(r[kc], {}).update(r)
                    sides[r[kc]].add(i)
            plans = []
            for i, (src, kc, cols) in enumerate(parts):
                if cols is None:
                    p = [(t, plain_getter(ck, e, src, g, target, t), f"{src}.{g}") if isinstance(g, str) else (t, g, lab)
                         for t, g, lab in auto_plan(ck, e, src, target, skip=(kc,))]
                else:
                    p = [(t, plain_getter(ck, e, src, c, target, t), f"{src}.{c}") for t, c in cols.items() if ck.has(e, src, c)]
                plans.append((src, p, cols))
                ck.cover(f"{src}.{kc}")
            for k, r in merged.items():
                plan = []
                for i, (src, p, cols) in enumerate(plans):
                    if i in sides[k]:
                        plan += p
                    else:                      # no row in this side table: its columns are NULL
                        plan += [(t, (lambda r: None), lab) for t, _, lab in p]
                src0 = parts[0][0] if 0 in sides[k] else parts[1][0]
                T.check((k,), r, plan, src0)
            T.finish()


def spec_creature_addon(ck: Checker):
    """creature_addon -> creature_spawn_addon + creature_spawn_aura (auras: space-separated spell ids)."""
    simple(ck, "creature_addon", "creature_spawn_addon", [("guid", "guid")], skip=("auras",))
    for e in EXPS:
        T = Target(ck, "creature_spawn_aura", e, ("guid", "spell_id"))
        for r in ck.fetch(e, "creature_addon"):
            for sp in (r["auras"] or "").split():
                T.check((r["guid"], int(sp)), r, [], "creature_addon")
        T.finish()
    ck.cover("creature_addon.auras")


def wotlk_family_columns(path: Path | None = None) -> dict[str, str]:
    """cmdb family_mask_<effect a/b/c>_<word 0..2> -> the WotLK source column, read in the loader of the WotLK core
    (SpellMgr::LoadSpellProcEvents): its SELECT gives the order of the columns, and
    ClassFamilyMask(fields[i + a] | fields[i + b] << 32, fields[i + c]) the word each one is for effect i."""
    text = (path or SRC.CORE_SRC[EXPS[-1]] / "Spells/SpellMgr.cpp").read_text(encoding="utf-8", errors="replace")
    sel = re.search(r'Query\("SELECT ([^"]*) FROM spell_proc_event"\)', text)
    comp = re.search(r"ClassFamilyMask\(\s*\(uint64\)fields\[i \+ (\d+)\]\.GetUInt32\(\)\s*\|\s*\(\(uint64\)fields\[i \+ "
                     r"(\d+)\]\.GetUInt32\(\) << 32\),\s*fields\[i \+ (\d+)\]\.GetUInt32\(\)\)", text)
    if not sel or not comp:
        raise ValueError("the loader of spell_proc_event in the WotLK core changed: family masks not readable")
    cols = [c.strip() for c in sel.group(1).split(",")]
    return {f"family_mask_{x}_{w}": cols[int(off) + i] for i, x in enumerate("abc") for w, off in enumerate(comp.groups())}


def family_mask_model_errors(cov: dict, mapping: dict[str, str]) -> list[str]:
    """The model (coverage matrix) must feed each cmdb family mask column from the WotLK column that the core reads
    for that effect and word: the masks are 0 in the sources, so only this check can see a transposition (D72)."""
    bad = []
    for col, src in sorted(mapping.items()):
        got = cov.get(f"spell_proc_event.{src}")
        if got is None or f"spell_proc.{col}" not in got[2].split(", "):
            bad.append(f"spell_proc.{col}: the WotLK core reads it from {src}, the model maps {src} to "
                       f"{got[2] if got else 'nothing'}")
    return bad


def spec_spell_proc(ck: Checker):
    """spell_proc_event: v/t 64-bit family masks split in two 32-bit words; w three words, mapped as its core reads
    them (wotlk_family_columns), the model checked against it."""
    def word(col, hi):
        def get(r):
            v = r[col] & 0xFFFFFFFFFFFFFFFF
            return (v >> 32) & 0xFFFFFFFF if hi else v & 0xFFFFFFFF
        return get

    wmap = wotlk_family_columns()
    for why in family_mask_model_errors(ck.cov, wmap):
        ck.error("spell_proc", "family mask fed by another WotLK column than its core reads", "w", why)

    def extra(e):
        if ck.has(e, "spell_proc_event", "SpellFamilyMaskA0"):
            return [(col, src, None) for col, src in wmap.items()]
        out = []
        for j, x in enumerate("abc"):
            out += [(f"family_mask_{x}_0", word(f"SpellFamilyMask{j}", False), f"spell_proc_event.SpellFamilyMask{j}"),
                    (f"family_mask_{x}_1", word(f"SpellFamilyMask{j}", True), f"spell_proc_event.SpellFamilyMask{j}"),
                    (f"family_mask_{x}_2", (lambda r: 0), f"spell_proc_event.SpellFamilyMask{j}")]
        return out
    fam = [f"SpellFamilyMask{j}" for j in range(3)] + [f"SpellFamilyMask{x}{i}" for x in "ABC" for i in range(3)]
    simple(ck, "spell_proc_event", "spell_proc", [("spell_id", "entry")], skip=fam, extra=extra)
    ck.cover(*(f"spell_proc_event.{c}" for c in fam))


def multiset(ck: Checker, e: str, src: str, target: str, cols, *, drop=None):
    """Tables with a technical id: compare the multisets of natural tuples, for one expansion.
    cols = [(cmdb column, getter)] (getter: source column or fn(row) -> expected value)."""
    actual = Counter(tuple(r[c] for c, _ in cols) for r in ck.db.rows(target, e))
    exp = Counter()
    for r in ck.fetch(e, src):
        d = drop(e, r) if drop else None
        if d:
            rule, detail = d
            ck.count(rule, e, detail)
            ck.stats[target]["dropped by rule"] += 1
            continue
        exp[tuple(g(r) if callable(g) else r[g] for _, g in cols)] += 1
    ck.stats[target]["values"] += sum(exp.values()) * len(cols)
    ck.stats[target]["rows"] += sum((exp & actual).values())
    for t, n in (exp - actual).items():
        ck.error(target, "source row lost or changed", e, f"{src} {dict(zip([c for c, _ in cols], t))} x{n}")
    for t, n in (actual - exp).items():
        ck.error(target, "row invented or changed", e, f"{dict(zip([c for c, _ in cols], t))} x{n}")


def _flagv(ck, dom, e, label):
    def get(r):
        x = ck.flag(dom, e, r, label)
        if x is SKIP:
            return None
        for rule, detail in x.rules:
            ck.count(rule, e, detail)
        return x.v
    return get


def _nul(col, label, ck, e, rm=None):
    def get(r):
        v = r[col]
        if v == 0:
            ck.count("R-NULL0", e, label)
            return None
        return rm.get(v, v) if rm else v
    return get


def spec_technical_keys(ck: Checker):
    src = "npc_spellclick_spells"
    spells = {e: {r[0] for r in ck.src[e].execute("SELECT Id FROM spell.spell_template")} for e in EXPS}
    for e in EXPS:
        if not ck.has(e, src):
            continue
        rm = ck.db.remap("conditions", e)
        cols = [("creature_id", "npc_entry"), ("spell_id", _nul("spell_id", "spellclick.spell_id", ck, e)),
                ("quest_start_id", _nul("quest_start", "spellclick.quest_start", ck, e)), ("quest_start_active", "quest_start_active"),
                ("quest_end_id", _nul("quest_end", "spellclick.quest_end", ck, e)),
                ("cast_flags", _flagv(ck, "npc_spellclick_spell.cast_flags", e, f"{src}.cast_flags")),
                ("condition_id", _nul("condition_id", "spellclick.condition_id", ck, e, rm))]
        multiset(ck, e, src, "npc_spellclick_spell", cols,
                 drop=lambda e2, r: ("R-UNREAD", src) if e == "v" else (("R-ORPHAN-ROW", "spellclick.spell_id") if r["spell_id"] and r["spell_id"] not in spells[e] else None))
    ck.cover(*(f"{src}.{c}" for c in ("npc_entry", "spell_id", "quest_start", "quest_start_active", "quest_end", "cast_flags", "condition_id")))
    src = "spell_area"
    for e in EXPS:
        rm = ck.db.remap("conditions", e)
        cols = [("spell_id", "spell"), ("area_id", "area"), ("quest_start_id", _nul("quest_start", "spell_area.quest_start", ck, e)),
                ("quest_start_active", "quest_start_active"), ("quest_end_id", _nul("quest_end", "spell_area.quest_end", ck, e)),
                ("condition_id", _nul("condition_id", "spell_area.condition_id", ck, e, rm)), ("aura_spell_id", "aura_spell"),
                ("race_mask", _flagv(ck, "spell_area.race_mask", e, "spell_area.racemask")), ("gender", "gender"), ("autocast", "autocast")]
        multiset(ck, e, src, "spell_area", cols)
    ck.cover(*(f"{src}.{c}" for c in ("spell", "area", "quest_start", "quest_start_active", "quest_end", "condition_id",
                                        "aura_spell", "racemask", "gender", "autocast")))


def spec_pet_auras(ck: Checker):
    """spell_pet_auras: v/t have no effectId; their core computes it (SpellMgr::LoadSpellPetAuras, t:Spells/SpellMgr.cpp:1980):
    the FIRST effect that is SPELL_EFFECT_DUMMY (3) or SPELL_EFFECT_APPLY_AURA (6) with SPELL_AURA_DUMMY (4); the stored
    index must be that one (R-PETAURA, finding F8 of the second critical review: same definition as the core)."""
    for e in EXPS:
        T = Target(ck, "spell_pet_aura", e, ("spell_id", "effect_index", "pet_creature_id"))
        has_idx = ck.has(e, "spell_pet_auras", "effectId")
        eff = {}
        if not has_idx:
            for r in ck.src[e].execute("SELECT Id, Effect1, Effect2, Effect3, EffectApplyAuraName1, EffectApplyAuraName2, "
                                       "EffectApplyAuraName3 FROM spell.spell_template"):
                eff[r[0]] = [i for i in range(3) if r[1 + i] == 3 or (r[1 + i] == 6 and r[4 + i] == 4)][:1]
        for r in ck.fetch(e, "spell_pet_auras"):
            if has_idx:
                idx = r["effectId"]
            else:
                cand = eff.get(r["spell"], [])
                ck.count("R-PETAURA", e, "effect_index derived")
                if len(cand) != 1:
                    ck.error("spell_pet_aura", "effect index not derivable from the spell", e, f"spell {r['spell']}: {cand}")
                    continue
                idx = cand[0]
            T.check((r["spell"], idx, r["pet"]), r, [("aura_spell_id", "aura", None)], "spell_pet_auras")
        T.finish()
    ck.cover("spell_pet_auras.spell", "spell_pet_auras.effectId", "spell_pet_auras.pet", "spell_pet_auras.aura")



# ============================================================================================== specs: Pattern A tables

def pattern_a(ck: Checker, e: str, srcs, target: str, key: str, skey: str, rows, *, extra=(), skip=(), drop=None):
    """One Pattern A table for expansion e: `rows` are the merged source rows; plan = every kept column of
    `srcs` going to `target` (auto_plan) + `extra`."""
    T = Target(ck, target, e, (key,))
    plan, have = [], set()
    for i, src in enumerate(srcs):
        for p in auto_plan(ck, e, src, target, skip=(skey, *skip)):
            if p[0] not in have:
                if i and isinstance(p[1], str):       # column of a secondary source: its own float types
                    p = (p[0], plain_getter(ck, e, src, p[1], target, p[0]), f"{src}.{p[1]}")
                plan.append(p)
                have.add(p[0])
    plan = [p for p in plan if p[0] not in {x[0] for x in extra}] + list(extra)
    for r in rows:
        d = drop(r) if drop else None
        T.check((r[skey],), r, plan, srcs[0], drop=d, drop_detail=DROP_DETAIL.get((d, target)))
    T.finish()
    ck.cover(f"{srcs[0]}.{skey}")
    return T


def plain_getter(ck: Checker, e: str, src: str, col: str, target: str, tcol: str):
    """Getter of a plain column read from a source other than the row's main table (same rules as Target.check)."""
    isf = col in ck.floats(e, src)
    nul = ck.db.nullable(target, tcol)

    def get(r):
        v = r.get(col)
        if v is None:
            return None
        if isf:
            return F(v)
        if nul and type(v) is int and v == 0:
            return _null0(0)
        if nul and v == "":
            return _empty(v)
        return v
    return get


def flagcol(ck, dom, e, label):
    return (dom.split(".", 1)[1], lambda r: ck.flag(dom, e, r, label), label)


def spec_creature_template(ck: Checker):
    addon_cols = ("mount", "stand_state", "sheath_state", "emote", "moveflags", "pvp_flags")
    for e in EXPS:
        addons = {r["entry"]: r for r in ck.fetch(e, "creature_template_addon")}
        equips = {r[0] for r in ck.src[e].execute("SELECT entry FROM creature_equip_template")}
        if ck.has(e, "creature_equip_template_raw"):
            equips |= {r[0] for r in ck.src[e].execute("SELECT entry FROM creature_equip_template_raw")}
        rm_eq = {**ck.db.remap("creature_equip_template_raw", e), **ck.db.remap("creature_equip_template", e)}
        rows = []
        for r in ck.fetch(e, "creature_template"):
            a = addons.get(r["Entry"])
            m = dict(r)
            m["__has_addon"] = 0 if a is None else 1
            if a is None:
                ck.count("R-ADDON0", e, "no addon row")
                a = {c: 0 for c in addon_cols}
            m.update({c: a.get(c, 0) for c in addon_cols if c in a})
            rows.append(m)

        def equip(r):
            v = r["EquipmentTemplateId"]
            if v == 0:
                return _null0(0)
            if v not in equips:
                return Alt((None, "R-ORPHAN-REF"))
            return rm_eq.get(v, v)
        equip.remap = "EquipmentTemplateId"
        extra = [flagcol(ck, "creature_template.unit_flags", e, "creature_template.UnitFlags"),
                 flagcol(ck, "creature_template.pvp_flags", e, "creature_template.UnitFlags"),
                 ("equipment_id", equip, "creature_template.EquipmentTemplateId"),
                 ("has_addon", lambda r: r["__has_addon"], "creature_template_addon.entry (row exists)")]
        pattern_a(ck, e, ["creature_template", "creature_template_addon"], "creature_template", "entry", "Entry", rows,
                 extra=extra, skip=("UnitFlags", "EquipmentTemplateId", "entry", "auras"))
        ck.cover("creature_template_addon.entry", "creature_template_addon.pvp_flags")
        # template auras
        T = Target(ck, "creature_template_aura", e, ("creature_id", "spell_id"))
        for r in addons.values():
            for sp in (r["auras"] or "").split():
                T.check((r["entry"], int(sp)), r, [], "creature_template_addon")
        T.finish()
        ck.cover("creature_template_addon.auras")
    unpivot(ck, "creature_template", "creature_model", [("creature_id", "Entry")],
            [(i, {"display_id": f"DisplayId{i}", "probability": f"DisplayIdProbability{i}"}) for i in range(1, 5)])
    unpivot(ck, "creature_template", "creature_difficulty", [("creature_id", "Entry")],
            [(1, {"difficulty_entry": "HeroicEntry"})] + [(i, {"difficulty_entry": f"DifficultyEntry{i}"}) for i in range(1, 4)])
    unpivot(ck, "creature_template", "creature_resistance", [("creature_id", "Entry")],
            [(i + 1, {"resistance": f"Resistance{n}"}) for i, n in enumerate(("Holy", "Fire", "Nature", "Frost", "Shadow", "Arcane"))])
    unpivot(ck, "creature_template", "creature_quest_item", [("creature_id", "Entry")],
            [(i, {"item_id": f"QuestItem{i}"}) for i in range(1, 7)])
    # action bars (D16): creature_template_spells (template bar) + CharmedSpellList -> creature_spell_list (charmed bar)
    for e in EXPS:
        T = Target(ck, "creature_action_spell", e, ("creature_id", "bar_kind", "set_id", "slot"))

        def act(v, e=e):
            if v == 2:                        # hard-coded melee attack of the 3 cores (Unit.cpp), no spell 2 in any DBC
                ck.count("R-ACTION-ATTACK", e, "creature_action_spell")
                return "attack", None
            return "spell", v
        for r in ck.fetch(e, "creature_template_spells"):
            for i in range(1, 11):
                v = r.get(f"spell{i}")
                if v is None:
                    continue
                if v == 0:
                    if (r["entry"], "template", r["setId"], i) in T.rows:
                        ck.error("creature_action_spell", "empty slot stored", e, f"{r['entry']} set {r['setId']} slot {i}")
                    ck.count("R-EMPTYSLOT", e, "creature_template_spells slot")
                    continue
                kind, sp = act(v)
                T.check((r["entry"], "template", r["setId"], i), r,
                        [("action_type", lambda r, k=kind: k, f"creature_template_spells.spell{i}"),
                         ("spell_id", lambda r, sp=sp: sp, f"creature_template_spells.spell{i}")], "creature_template_spells")
        lists = defaultdict(list)
        for r in ck.fetch(e, "creature_spell_list"):
            lists[r["Id"]].append(r)
        for c in ck.fetch(e, "creature_template"):
            lid = c.get("CharmedSpellList") or 0
            if not lid:
                continue
            for r in lists.get(lid, ()):
                kind, sp = act(r["SpellId"])
                T.check((c["Entry"], "charmed", 0, r["Position"]), r,
                        [("action_type", lambda r, k=kind: k, "creature_spell_list.SpellId"),
                         ("spell_id", lambda r, sp=sp: sp, "creature_spell_list.SpellId")], "creature_spell_list")
        T.finish()
    ck.cover("creature_template_spells.entry", "creature_template_spells.setId", "creature_template.CharmedSpellList",
             "creature_spell_list.Position", "creature_spell_list.SpellId",
             *(f"creature_template_spells.spell{i}" for i in range(1, 11)))


def go_layout(e: str) -> dict:
    """{(go type, data index): field name} parsed from GameObject.h of the core of e (union of per-type structs)."""
    path = SRC.CORE_SRC[e] / "Entities/GameObject.h"
    out, cur, last = {}, None, -1
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        m = re.match(r"\s*//\s*(\d+)\s+GAMEOBJECT_TYPE_\w+", line)
        if m:
            t = int(m.group(1))
            if t <= last:
                break                                   # a second union (raw / helpers): stop
            cur = last = t
            continue
        m = re.match(r"\s*u?int32\s+(\w+);\s*//\s*(\d+)", line)
        if m and cur is not None:
            out[(cur, int(m.group(2)))] = m.group(1)
    return out


GO_PROMOTED = {"lockId": "lock_id", "lootId": "loot_id", "linkedTrapId": "linked_trap_id", "linkedTrap": "linked_trap_id",
               "pageID": "page_text_id", "pageId": "page_text_id", "gossipID": "gossip_menu_id"}


def check_go_catalog(ck: Checker, e: str, layout: dict):
    """meta_go_type_field (written by the generator) vs the layout parsed here from GameObject.h of e."""
    meta = {(t, i): (n, u, r) for t, i, n, u, r in ck.db.conn.execute(
        "SELECT go_type, data_index, field_name, unit, ref_kind FROM meta_go_type_field WHERE (expansion_mask & ?) != 0", (BIT[e],))}
    promoted_cols = set(GO_PROMOTED.values()) | {"auto_close_ms"}
    for (t, i), name in sorted(layout.items()):
        ck.stats["meta_go_type_field"]["values"] += 1
        n, u, r = meta.get((t, i), (None, None, None))
        want_ref = "auto_close_ms" if name == "autoCloseTime" else GO_PROMOTED.get(name)
        want_unit = "ms" if name == "autoCloseTime" else None
        if n != name or (r if r in promoted_cols else None) != want_ref or u != want_unit:
            ck.error("meta_go_type_field", "differs from GameObject.h", e,
                     f"type {t} data{i}: header {name!r}{' -> ' + want_ref if want_ref else ''}{' (ms)' if want_unit else ''}, "
                     f"catalog {n!r} unit {u!r} ref {r!r}")
    for (t, i), (n, u, r) in sorted(meta.items()):
        if (t, i) not in layout and n != f"data{i}":       # an unnamed slot holding a value is catalogued 'data<i>'
            ck.error("meta_go_type_field", "catalog row absent from GameObject.h", e, f"type {t} data{i}: {n!r}")


def spec_gameobject_template(ck: Checker):
    for e in EXPS:
        layout = go_layout(e)
        check_go_catalog(ck, e, layout)
        promoted = {k: GO_PROMOTED[n] for k, n in layout.items() if n in GO_PROMOTED}
        autoclose_slots = {k for k, n in layout.items() if n == "autoCloseTime"}
        gossips = {r[0] for r in ck.src[e].execute("SELECT entry FROM gossip_menu UNION SELECT menu_id FROM gossip_menu_option")}
        gos = {r[0] for r in ck.src[e].execute("SELECT entry FROM gameobject_template")}
        pages = {r[0] for r in ck.src[e].execute("SELECT entry FROM page_text")}
        exists = {"gossip_menu_id": gossips, "linked_trap_id": gos, "page_text_id": pages}
        rows = ck.fetch(e, "gameobject_template")
        post_wotlk = lambda r: "R-ORPHAN-ROW" if e != "w" and r["type"] > 35 else None  # noqa: E731

        def prom(col):
            def get(r):
                vals = [r[f"data{i}"] for (t, i), c in promoted.items() if t == r["type"] and c == col]
                if not vals:
                    return None
                v = vals[0]
                if v == 0:
                    return Alt((None, "R-NULL0"))      # 0 = no reference
                if col in exists and v not in exists[col]:
                    return Alt((None, "R-ORPHAN-RAW"))      # kept in its raw data slot (checked below)
                return v
            return get
        extra = [(c, prom(c), f"gameobject_template.{c}") for c in sorted(set(GO_PROMOTED.values()))]

        def autoclose(r):
            # promoted REAL column, ms: 1/65536 s (v/t) -> raw * 1000 / 65536, exact (binary fraction), R-AUTOCLOSE
            idx = [i for (t, i) in autoclose_slots if t == r["type"]]
            v = r[f"data{idx[0]}"] if idx else 0
            if not v:
                return None
            if e in ("v", "t"):
                ms = v * 1000 / 65536
                if ms * 65536 / 1000 != v:
                    ck.error("gameobject_template", "R-AUTOCLOSE not exact", e, f"entry {r['entry']}: {v} -> {ms}")
                ck.count("R-AUTOCLOSE", e, "exact")
                return ms
            return float(v)
        extra.append(("auto_close_ms", autoclose, "gameobject_template.data0..23 (autoCloseTime)"))
        pattern_a(ck, e, ["gameobject_template"], "gameobject_template", "entry", "entry", rows, extra=extra,
                 skip=tuple(f"data{i}" for i in range(24)), drop=post_wotlk)
        # data0..23 not promoted -> gameobject_template_data (non-zero values; autoCloseTime in ms, R-AUTOCLOSE)
        T = Target(ck, "gameobject_template_data", e, ("gameobject_id", "data_index"))
        for r in rows:
            if post_wotlk(r):
                continue
            for i in range(24):
                v = r[f"data{i}"]
                col = promoted.get((r["type"], i))
                if col:
                    if not (v and col in exists and v not in exists[col]):
                        continue                          # in its column (or 0 = none)
                    # R-ORPHAN-RAW (D35): no target in this expansion -> raw data slot, exact value, column NULL
                    T.check((r["entry"], i), r, [("value", lambda r, x=v: x, f"gameobject_template.data{i}")], "gameobject_template")
                    continue
                if v == 0:
                    if (r["entry"], i) in T.rows:
                        ck.error("gameobject_template_data", "zero value stored", e, f"entry {r['entry']} data{i}")
                    continue
                if (r["type"], i) in autoclose_slots:      # promoted to auto_close_ms (checked above), never a data row
                    T.seen.add((r["entry"], i))
                    if (r["entry"], i) in T.rows:
                        ck.error("gameobject_template_data", "promoted autoCloseTime also stored as data", e, f"entry {r['entry']} data{i}")
                    continue
                exp = v
                T.check((r["entry"], i), r, [("value", lambda r, x=exp: x, f"gameobject_template.data{i}")], "gameobject_template")
        T.finish()
    ck.cover(*(f"gameobject_template.data{i}" for i in range(24)))
    unpivot(ck, "gameobject_template", "gameobject_template_quest_item", [("gameobject_id", "entry")],
            [(i, {"item_id": f"questItem{i}"}) for i in range(1, 7)],
            drop=lambda e, r: "parent dropped (R-ORPHAN-ROW)" if e != "w" and r["type"] > 35 else None)
    unpivot(ck, "gameobject_template_addon", "gameobject_template_artkit", [("gameobject_id", "Entry")],
            [(i, {"artkit_id": f"Artkit{i}"}) for i in range(4)], drop=lambda e, r: unread(e, "v"))


def spec_item_template(ck: Checker):
    for e in EXPS:
        quests = {r[0] for r in ck.src[e].execute("SELECT entry FROM quest_template")}

        def startquest(r):
            v = r["startquest"]
            if v == 0:
                return _null0(0)
            return v            # kept even when the quest is absent from the expansion (sent to the client, D34)
        pattern_a(ck, e, ["item_template"], "item_template", "entry", "entry", ck.fetch(e, "item_template"),
                 extra=[("start_quest_id", startquest, "item_template.startquest")])
    unpivot(ck, "item_template", "item_stat", [("item_id", "entry")],
            [(i, {"stat_type": f"stat_type{i}", "stat_value": f"stat_value{i}"}) for i in range(1, 11)])
    unpivot(ck, "item_template", "item_resistance", [("item_id", "entry")],
            [(i + 1, {"resistance": f"{n}_res"}) for i, n in enumerate(("holy", "fire", "nature", "frost", "shadow", "arcane"))])
    unpivot(ck, "item_template", "item_damage", [("item_id", "entry")],
            [(i, {"damage_min": f"dmg_min{i}", "damage_max": f"dmg_max{i}", "damage_school": f"dmg_type{i}"}) for i in range(1, 6)])
    unpivot(ck, "item_template", "item_spell", [("item_id", "entry")],
            [(i, {"spell_id": f"spellid_{i}", "trigger_type": f"spelltrigger_{i}", "charges": f"spellcharges_{i}",
                  "ppm_rate": f"spellppmRate_{i}", "cooldown_ms": f"spellcooldown_{i}", "category": f"spellcategory_{i}",
                  "category_cooldown_ms": f"spellcategorycooldown_{i}"}) for i in range(1, 6)])
    unpivot(ck, "item_template", "item_socket", [("item_id", "entry")],
            [(i, {"socket_color": f"socketColor_{i}"}) for i in range(1, 4)])


def spec_quest_template(ck: Checker):
    def signed(col, part):
        def get(r):
            v = r[col]
            if part == "id":
                if v == 0:
                    return _null0(0)
                return Alt((-v, "R-SIGN")) if v < 0 else v
            return 1 if v < 0 else 0
        return get
    for e in EXPS:
        extra = [("prev_quest_id", signed("PrevQuestId", "id"), "quest_template.PrevQuestId"),
                 ("prev_quest_active", signed("PrevQuestId", "flag"), "quest_template.PrevQuestId"),
                 ("next_quest_id", signed("NextQuestId", "id"), "quest_template.NextQuestId"),
                 ("next_quest_active", signed("NextQuestId", "flag"), "quest_template.NextQuestId")]
        pattern_a(ck, e, ["quest_template"], "quest_template", "entry", "entry", ck.fetch(e, "quest_template"), extra=extra)
    unpivot(ck, "quest_template", "quest_req_item", [("quest_id", "entry")],
            [(("required", i), {"item_id": f"ReqItemId{i}", "item_count": f"ReqItemCount{i}"}) for i in range(1, 7)]
            + [(("source", i), {"item_id": f"ReqSourceId{i}", "item_count": f"ReqSourceCount{i}"}) for i in range(1, 5)],
            slotcols=("item_kind", "slot"))

    def goal(i, part):
        def get(r):
            v = r[f"ReqCreatureOrGOId{i}"]
            if part == "creature":
                return v if v > 0 else None
            if v < 0:
                return Alt((-v, "R-SIGN"))
            return None
        return get
    unpivot(ck, "quest_template", "quest_req_goal", [("quest_id", "entry")],
            [(i, {"creature_id": goal(i, "creature"), "gameobject_id": goal(i, "gameobject"), "_test": f"ReqCreatureOrGOId{i}",
                  "target_count": f"ReqCreatureOrGOCount{i}", "spell_cast_id": f"ReqSpellCast{i}",
                  "objective_text": f"ObjectiveText{i}"}) for i in range(1, 5)])
    unpivot(ck, "quest_template", "quest_reward_item", [("quest_id", "entry")],
            [(("fixed", i), {"item_id": f"RewItemId{i}", "item_count": f"RewItemCount{i}"}) for i in range(1, 5)]
            + [(("choice", i), {"item_id": f"RewChoiceItemId{i}", "item_count": f"RewChoiceItemCount{i}"}) for i in range(1, 7)],
            slotcols=("reward_kind", "slot"))
    unpivot(ck, "quest_template", "quest_reward_reputation", [("quest_id", "entry")],
            [(i, {"faction_id": f"RewRepFaction{i}", "value_id": f"RewRepValueId{i}", "_test": f"RewRepValue{i}",
                  "value": per_exp(lambda e, i=i: value_rule(ck, "R-REP-X100", f"RewRepValue{i}", e)),
                  "max_value": f"RewMaxRepValue{i}"}) for i in range(1, 6)])
    unpivot(ck, "quest_template", "quest_emote", [("quest_id", "entry")],
            [(("details", i), {"emote_id": f"DetailsEmote{i}", "delay_ms": f"DetailsEmoteDelay{i}"}) for i in range(1, 5)]
            + [(("offer_reward", i), {"emote_id": f"OfferRewardEmote{i}", "delay_ms": f"OfferRewardEmoteDelay{i}"}) for i in range(1, 5)]
            + [(("incomplete", 1), {"emote_id": "IncompleteEmote", "delay_ms": "IncompleteEmoteDelay"}),
               (("complete", 1), {"emote_id": "CompleteEmote", "delay_ms": "CompleteEmoteDelay"})],
            slotcols=("phase", "slot"))



def spec_spell(ck: Checker):
    """spell_template (+ spell_cone, spell_elixir, spell_facing (v), spell_threat) -> spell, spell_effect, spell_reagent."""
    sat_cols = {"spell_cone": ("Id", ["ConeDegrees"]), "spell_elixir": ("entry", ["mask"]),
                "spell_facing": ("entry", ["facingcasterflag"]),
                "spell_threat": ("entry", ["Threat", "multiplier", "ap_bonus", "inverseEffectMask"])}
    for e in EXPS:
        spells = ck.fetch(e, "spell_template")
        ids = {r["Id"] for r in spells}
        sats = {}
        for t, (k, cols) in sat_cols.items():
            sats[t] = {}
            for r in ck.fetch(e, t):
                if t == "spell_facing" and e != "v":
                    ck.count("R-UNREAD", e, "spell_facing")
                    continue
                if r[k] not in ids:
                    if t == "spell_cone":
                        ck.count("R-ORPHAN-ROW", e, "spell_cone for a spell absent from the spell DB")
                    else:
                        ck.error("spell", f"{t} row for a spell absent from the spell DB, no rule", e, f"{k} {r[k]}")
                    continue
                sats[t][r[k]] = r
        rows = []
        for r in spells:
            m = dict(r)
            for t, (k, cols) in sat_cols.items():
                x = sats[t].get(r["Id"])
                for c in cols:
                    m[c] = x[c] if x else (0 if t == "spell_facing" else None)
            rows.append(m)
            if e == "v":
                ck.count("R-SCHOOL", e, "School -> SchoolMask")

        def fam(hi):
            def get(r):
                v = r["SpellFamilyFlags"] & 0xFFFFFFFFFFFFFFFF
                return (v >> 32) & 0xFFFFFFFF if hi else v & 0xFFFFFFFF
            return get

        def elixir(r):
            return None if r["mask"] is None else ck.flag("spell.elixir_mask", e, r, "spell_elixir.mask")

        def facing(r):
            return ck.flag("spell.facing_caster_flags", e, r, "spell_facing.facingcasterflag" if e == "v" else "spell_template.FacingCasterFlags")

        def subclass(r):          # R-SUBCLASS-ANY: -1 under class -1 (any item) and no slot mask is read by no core -> 0
            v = r["EquippedItemSubClassMask"]
            if v == -1 and r["EquippedItemClass"] == -1 and r["EquippedItemInventoryTypeMask"] == 0:
                return Alt((0, "R-SUBCLASS-ANY"))
            return v
        extra = [("spell_family_flags_0", fam(False), "spell_template.SpellFamilyFlags"),
                 ("spell_family_flags_1", fam(True), "spell_template.SpellFamilyFlags"),
                 ("elixir_mask", elixir, "spell_elixir.mask"), ("facing_caster_flags", facing, "spell_template.FacingCasterFlags"),
                 ("equipped_item_subclass_mask", subclass, "spell_template.EquippedItemSubClassMask")]
        pattern_a(ck, e, ["spell_template", "spell_cone", "spell_threat"], "spell", "id", "Id", rows, extra=extra,
                 skip=("SpellFamilyFlags", "Id", "entry", "EquippedItemSubClassMask"))
    ck.cover("spell_cone.ConeDegrees", "spell_elixir.mask", "spell_facing.facingcasterflag", "spell_threat.Threat",
             "spell_threat.multiplier", "spell_threat.ap_bonus", "spell_threat.inverseEffectMask")
    fields = [("effect", "Effect{}"), ("die_sides", "EffectDieSides{}"), ("base_dice", "EffectBaseDice{}"),
              ("real_points_per_level", "EffectRealPointsPerLevel{}"), ("base_points", "EffectBasePoints{}"),
              ("mechanic", "EffectMechanic{}"), ("implicit_target_a", "EffectImplicitTargetA{}"),
              ("implicit_target_b", "EffectImplicitTargetB{}"), ("radius_index", "EffectRadiusIndex{}"),
              ("apply_aura_name", "EffectApplyAuraName{}"), ("amplitude", "EffectAmplitude{}"),
              ("multiple_value", "EffectMultipleValue{}"), ("chain_target", "EffectChainTarget{}"),
              ("item_type", "EffectItemType{}"), ("misc_value", "EffectMiscValue{}"), ("misc_value_b", "EffectMiscValueB{}"),
              ("trigger_spell", "EffectTriggerSpell{}"), ("points_per_combo_point", "EffectPointsPerComboPoint{}"),
              ("dmg_multiplier", "DmgMultiplier{}"), ("bonus_coefficient", "EffectBonusCoefficient{}"),
              ("bonus_coefficient_from_ap", "EffectBonusCoefficientFromAP{}"), ("misc_serverside", "EffectMiscServerside{}"),
              ("dice_per_level", "EffectDicePerLevel{}"),
              ("spell_class_mask_0", "EffectSpellClassMask{}_1"), ("spell_class_mask_1", "EffectSpellClassMask{}_2"),
              ("spell_class_mask_2", "EffectSpellClassMask{}_3")]
    def effect_empty_fn(e):
        def empty(r, cols):                    # unused DBC slot: every value at its default, DmgMultiplier 0 or 1
            return all(is_default(r[c], ck.default(e, "spell_template", c)) or (c.startswith("DmgMultiplier") and r[c] == 1)
                       for c in cols.values() if isinstance(c, str))
        return empty
    unpivot(ck, "spell_template", "spell_effect", [("spell_id", "Id")],
            [(i, {t: c.format(i + 1) for t, c in fields}) for i in range(3)], empty=effect_empty_fn)
    unpivot(ck, "spell_template", "spell_reagent", [("spell_id", "Id")],
            [(i, {"item_id": f"Reagent{i}", "item_count": f"ReagentCount{i}"}) for i in range(1, 9)])


def spec_spawns(ck: Checker):
    for e in EXPS:
        def cid(r):
            return Alt((None, "R-NULL0")) if r["id"] == 0 else r["id"]
        pattern_a(ck, e, ["creature"], "creature", "guid", "guid", ck.fetch(e, "creature"),
                 extra=[("creature_id", cid, "creature.id = 0 (spawn_entry / group)")])
        rows = ck.fetch(e, "gameobject")

        def rot(k):                            # kept as stored: q and -q send different values to the client (D34)
            def get(r):
                return F(r[f"rotation{k}"])
            return get
        pattern_a(ck, e, ["gameobject"], "gameobject", "guid", "guid", rows,
                 extra=[("gameobject_id", cid, "gameobject.id = 0")]
                 + [(f"rotation_{k}", rot(k), f"gameobject.rotation{k}") for k in range(4)])
    ck.cover("creature.id", "gameobject.id", *(f"gameobject.rotation{k}" for k in range(4)))



# ============================================================================================== specs: loot, vendors, texts

LOOT_TYPES = ("creature", "disenchant", "fishing", "gameobject", "item", "mail", "milling", "pickpocketing",
              "prospecting", "reference", "skinning", "spell")


def spec_loot(ck: Checker):
    """12 *_loot_template -> loot_item (mincountOrRef >= 0) + loot_reference_link (< 0: reference call, R-LOOTREF)."""
    for e in EXPS:
        Ti = Target(ck, "loot_item", e, ("loot_type", "loot_id", "item_id"))
        rm = ck.db.remap("conditions", e)
        actual_links = defaultdict(Counter)
        cols = ("chance", "needs_quest", "group_id", "max_count", "condition_id", "comment", "placeholder_item_id")
        for r in ck.db.rows("loot_reference_link", e):
            actual_links[(r["loot_type"], r["loot_id"], r["loot_reference_id"])][tuple(r[c] for c in cols)] += 1
        exp_links = defaultdict(Counter)
        for lt in LOOT_TYPES:
            src = f"{lt}_loot_template"
            drop = "R-UNREAD" if lt == "spell" and e == "v" else None

            def chance(r):
                v = r["ChanceOrQuestChance"]
                return F(-v) if v < 0 else F(v)
            plan = [("chance", chance, f"{src}.ChanceOrQuestChance"),
                    ("needs_quest", lambda r: 1 if r["ChanceOrQuestChance"] < 0 else 0, f"{src}.ChanceOrQuestChance"),
                    ("group_id", "groupid", None), ("min_count", "mincountOrRef", None), ("max_count", "maxcount", None),
                    ("condition_id", ref(ck, e, "condition_id", "conditions"), f"{src}.condition_id")]
            if ck.has(e, src, "comments"):
                plan.append(("comment", "comments", "loot.comments"))
            for r in ck.fetch(e, src):
                if drop:
                    ck.count("R-UNREAD", e, src)
                    continue
                if r["mincountOrRef"] >= 0:
                    if r["ChanceOrQuestChance"] < 0:
                        ck.count("R-SIGN", e, "loot ChanceOrQuestChance < 0")
                    Ti.check((lt, r["entry"], r["item"]), r, plan, src)
                else:
                    ck.count("R-SIGN", e, "loot mincountOrRef < 0")
                    ph = r["item"]
                    if ph == -r["mincountOrRef"]:
                        ck.count("R-LOOTREF", e, "placeholder item = reference id")
                        ph = None
                    c = r["ChanceOrQuestChance"]
                    cs = shortest_f32(c)
                    if cs != c:
                        ck.count("R-D30", e, src)
                    cond = r["condition_id"]
                    if cond == 0:
                        ck.count("R-NULL0", e, f"{src}.condition_id")
                    com = r.get("comments")
                    if com == "":
                        ck.count("R-EMPTY", e, "loot.comments")
                    exp_links[(lt, r["entry"], -r["mincountOrRef"])][(
                        cs, 0, r["groupid"], r["maxcount"], None if not cond else rm.get(cond, cond),
                        None if com in ("", None) else com, ph)] += 1
            for c in ("entry", "item", "ChanceOrQuestChance", "groupid", "mincountOrRef", "maxcount", "condition_id", "comments"):
                ck.cover(f"{src}.{c}")
        Ti.finish()
        st = ck.stats["loot_reference_link"]
        for k in set(exp_links) | set(actual_links):
            a, x = actual_links.get(k, Counter()), exp_links.get(k, Counter())
            st["values"] += sum(x.values()) * len(cols)
            st["rows"] += sum((a & x).values())
            for t, n in (x - a).items():
                ck.error("loot_reference_link", "reference call lost or changed", e, f"{k} {dict(zip(cols, t))} x{n}")
            for t, n in (a - x).items():
                ck.error("loot_reference_link", "reference call invented or changed", e, f"{k} {dict(zip(cols, t))} x{n}")
    simple(ck, "reference_loot_template_names", "loot_reference_name", [("loot_reference_id", "entry")])


def spec_vendors(ck: Checker):
    """npc_vendor (personal list 1000000 + creature, R-LIST) + npc_vendor_template + VendorTemplateId; same for trainers."""
    for kind, src, tsrc, tcol, items, ikey, link, plan_cols in [
        ("vendor", "npc_vendor", "npc_vendor_template", "VendorTemplateId", "vendor_list_item", ("vendor_list_id", "item_id", "extended_cost"),
         "creature_vendor_list", [("max_count", "maxcount"), ("restock_sec", "incrtime"), ("slot", "slot"), ("comment", "comments")]),
        ("trainer", "npc_trainer", "npc_trainer_template", "TrainerTemplateId", "trainer_list_spell", ("trainer_list_id", "spell_id"),
         "creature_trainer_list", [("spell_cost", "spellcost"), ("required_skill", "reqskill"), ("required_skill_value", "reqskillvalue"),
                                   ("required_level", "reqlevel"), ("required_ability_1", "ReqAbility1"),
                                   ("required_ability_2", "ReqAbility2"), ("required_ability_3", "ReqAbility3")]),
    ]:
        for e in EXPS:
            rm = ck.db.remap(src, e)
            T = Target(ck, items, e, ikey)
            Tl = Target(ck, link, e, ("creature_id", f"{kind}_list_id"))
            personal = set()
            for table, personal_list in ((src, True), (tsrc, False)):
                rows = ck.fetch(e, table)
                base = [(t, c, None) for t, c in plan_cols if ck.has(e, table, c)]
                base.append(("condition_id", ref(ck, e, "condition_id", "conditions"), f"{table}.condition_id"))
                for r in rows:
                    lid = r["entry"]
                    if personal_list:
                        lid = rm.get(r["entry"])
                        if lid != 1_000_000 + r["entry"] or not in_ranges(lid, id_ranges(ck, f"{kind}_list")):
                            ck.error(items, "personal list id is not 1000000 + creature entry (R-LIST) inside meta_id_range", e,
                                     f"{src} entry {r['entry']} -> {lid}")
                            continue
                        personal.add(r["entry"])
                    key = (lid, r["item"], r.get("ExtendedCost", 0)) if kind == "vendor" else (lid, r["spell"])
                    T.check(key, r, base, table)
                for c in ("entry", "item", "spell", "ExtendedCost", "condition_id", *(c for _, c in plan_cols)):
                    if f"{table}.{c}" in ck.cov:
                        ck.cover(f"{table}.{c}")
            ck.count("R-LIST", e, f"{src} personal list", len(personal))
            if len(rm) != len(personal):
                ck.error(items, "meta_id_remap entries without a personal list", e, f"{len(rm)} remaps, {len(personal)} lists")
            for c in personal:
                Tl.check((c, 1_000_000 + c), {}, [], src)
            for r in ck.fetch(e, "creature_template"):
                if r.get(tcol):
                    Tl.check((r["Entry"], r[tcol]), r, [], "creature_template")
            ck.cover(f"creature_template.{tcol}")
            T.finish()
            Tl.finish()


NPC_TEXT_SLOT = ("text{}_0", "text{}_1", "lang{}", "prob{}", "em{}_0", "em{}_1", "em{}_2", "em{}_3", "em{}_4", "em{}_5")


def id_ranges(ck: Checker, table: str) -> list[tuple[int, int]]:
    """Reserved id ranges of a cmdb table, read from meta_id_range of the checked base (no threshold coded here)."""
    return [(a, b) for a, b in ck.db.conn.execute(
        "SELECT range_start, range_end FROM meta_id_range WHERE table_name = ? ORDER BY range_start", (table,))]


def in_ranges(i: int, ranges) -> bool:
    return any(a <= i <= b for a, b in ranges)


BT_KEY = ("text_male", "text_female", "language_id", "emote_id_1", "emote_id_2", "emote_id_3",
          "emote_delay_1", "emote_delay_2", "emote_delay_3")
BT_NEUTRAL = {"chat_type": 0, "player_condition_id": 0, "emotes_id": 0, "flags": 0, "sound_id_1": 0, "sound_id_2": 0}


def _nz(v):
    return None if v == "" else v


def spec_texts(ck: Checker):
    """broadcast_text -> broadcast_text_version; npc_text (legacy texts, matched to a broadcast_text, D9d) and
    npc_text_broadcast_text -> npc_text_version + npc_text_option. Re-derived here from D46, option by option:
    the broadcast_text of a legacy option is the best translated id (D53: most locales, then most translated fields for
    the option's texts, tr_bt_scores), then the smallest, of the source of its expansion with the same content
    (R-BTEXT), else the best translated, then smallest, Blizzard id of another expansion with that content, absent from
    this source and not an orphan target of this expansion (R-BTEXT-EXT), else the one synthetic id of that content (R-BTEXT-NEW, inside
    meta_id_range); a version that the source of the expansion does not have holds the option's content and the
    neutral value in every other column, whatever the rule; an npc_text_broadcast_text option keeps its id, and a target
    absent from the source of its expansion must stay absent there (R-ORPHAN-KEPT). Every column of every version is
    compared, per expansion."""
    syn_range = id_ranges(ck, "broadcast_text")
    src = {e: {r["Id"]: r for r in ck.fetch(e, "broadcast_text")} for e in EXPS}
    index: dict = defaultdict(lambda: defaultdict(set))          # content -> {source id: {exp}}
    for e in EXPS:
        for i, r in src[e].items():
            if in_ranges(i, syn_range):
                ck.error("broadcast_text_version", "Blizzard id inside the synthetic range of meta_id_range", e, f"id {i}")
            index[(_nz(r["Text"]), _nz(r["Text1"]), r["LanguageID"], r["EmoteID1"], r["EmoteID2"], r["EmoteID3"],
                   r["EmoteDelay1"], r["EmoteDelay2"], r["EmoteDelay3"])][i].add(e)
    linked = {e: ck.fetch(e, "npc_text_broadcast_text") for e in EXPS}
    orphan = {e: {r[f"BroadcastTextId{i}"] for r in linked[e] for i in range(8)
                  if not (r[f"BroadcastTextId{i}"] == 0 and r[f"Prob{i}"] == 0) and r[f"BroadcastTextId{i}"] not in src[e]}
              for e in EXPS}
    score = tr_bt_scores(ck)

    def best(ids, k):                  # D53: most locales, then most translated fields, for these texts; then smallest id
        return min(ids, key=lambda b: (*(-x for x in score(b, k[0], k[1])), b))
    syn_of: dict = {}                                             # content -> synthetic id (one per content)
    for e in EXPS:
        bt_all = ck.db.keyed("broadcast_text_version", e, ("broadcast_text_id",))
        made: dict = {}                                           # id -> content of a version made from options of e
        To = Target(ck, "npc_text_option", e, ("npc_text_id", "slot"))
        Tv = Target(ck, "npc_text_version", e, ("npc_text_id",))
        for r in ck.fetch(e, "npc_text"):
            Tv.check((r["ID"],), r, [], "npc_text")
            for i in range(8):
                cols = [c.format(i) for c in NPC_TEXT_SLOT]
                if all(is_default(r[c], ck.default(e, "npc_text", c)) for c in cols):
                    ck.count("R-EMPTYSLOT", e, "npc_text slot")
                    if (r["ID"], i) in To.rows:
                        ck.error("npc_text_option", "empty slot stored", e, f"npc_text {r['ID']} slot {i}")
                    To.seen.add((r["ID"], i))
                    continue
                a = To.check((r["ID"], i), r, [("probability", f"prob{i}", None)], "npc_text")
                if a is None:
                    continue
                k = (_nz(r[f"text{i}_0"]), _nz(r[f"text{i}_1"]), r[f"lang{i}"], r[f"em{i}_1"], r[f"em{i}_3"], r[f"em{i}_5"],
                     r[f"em{i}_0"], r[f"em{i}_2"], r[f"em{i}_4"])
                cands = index.get(k, {})
                same_exp = [b for b, es in cands.items() if e in es]
                usable = [b for b in cands if b not in src[e] and b not in orphan[e]]
                bid = a["broadcast_text_id"]
                where = f"npc_text {r['ID']} slot {i}"
                if same_exp:
                    rule, want, lowest = "R-BTEXT", best(same_exp, k), min(same_exp)
                elif usable:
                    rule, want, lowest = "R-BTEXT-EXT", best(usable, k), min(usable)
                else:
                    lowest = None
                    rule, want = "R-BTEXT-NEW", syn_of.setdefault(k, bid)
                    if not in_ranges(bid, syn_range):
                        ck.error("npc_text_option", "synthetic broadcast_text outside meta_id_range", e, f"{where} -> {bid}")
                ck.stats["npc_text_option"]["values"] += 1
                if bid != want:                    # reported, and the content of the text it points to compared below
                    ck.error("npc_text_option", f"broadcast_text differs from the choice of D46 ({rule})", e,
                             f"{where} -> {bid}, expected {want}")
                ck.count(rule, e, "npc_text option" if want == lowest or lowest is None else
                         "npc_text option, better translated than the smallest id (D53)")
                if rule != "R-BTEXT" and made.setdefault(bid, k) != k:
                    ck.error("broadcast_text_version", "one version made from two contents", e, f"id {bid} ({where})")
                b = bt_all.get((bid,))
                if b is None:
                    ck.error("npc_text_option", "broadcast_text absent from the expansion", e, f"{where} -> {bid}")
                    continue
                exp = dict(zip(BT_KEY, k))
                exp.update(text_male=r[f"text{i}_0"], text_female=r[f"text{i}_1"])
                for c, v in exp.items():
                    x = Alt((None, "R-EMPTY")) if v == "" else v
                    ck.compare("broadcast_text_version", e, c, x, b[c], "npc_text.text" if c.startswith("text") else f"npc_text.{c}", (bid,))
        for r in linked[e]:
            Tv.check((r["Id"],), r, [], "npc_text_broadcast_text")
            for i in range(8):
                if r[f"BroadcastTextId{i}"] == 0 and r[f"Prob{i}"] == 0:
                    ck.count("R-EMPTYSLOT", e, "npc_text_broadcast_text slot")
                    To.seen.add((r["Id"], i))
                    continue
                a = To.check((r["Id"], i), r, [("broadcast_text_id", f"BroadcastTextId{i}", None), ("probability", f"Prob{i}", None)],
                             "npc_text_broadcast_text")
                bid = r[f"BroadcastTextId{i}"]
                if a is not None and bid not in src[e]:
                    ck.count("R-ORPHAN-KEPT", e, "npc_text_broadcast_text option")      # per option
                    if (bid,) in bt_all:
                        ck.error("broadcast_text_version", "orphan target of the source present in cmdb (the core would show "
                                 "a text where the source shows none)", e, f"npc_text_broadcast_text {r['Id']} slot {i} -> {bid}")
        To.finish()
        Tv.finish()
        ck.cover(*(f"npc_text.{c.format(i)}" for c in NPC_TEXT_SLOT for i in range(8)), "npc_text.ID",
                 *(f"npc_text_broadcast_text.{c}{i}" for c in ("BroadcastTextId", "Prob") for i in range(8)), "npc_text_broadcast_text.Id")
        T = Target(ck, "broadcast_text_version", e, ("broadcast_text_id",), rows=bt_all)
        plan = auto_plan(ck, e, "broadcast_text", "broadcast_text_version", skip=("Id",))
        for r in src[e].values():
            T.check((r["Id"],), r, plan, "broadcast_text")
        for (bid,), b in bt_all.items():               # versions the source of e does not have: made from an option
            if bid in src[e]:
                continue
            T.seen.add((bid,))
            k = made.get(bid)
            if k is None:
                ck.error("broadcast_text_version", "version without source row nor option of the expansion (invented)", e, f"id {bid}")
                continue
            ck.stats["broadcast_text_version"]["extra rows by rule"] += 1
            for c, v in [*zip(BT_KEY, k), *BT_NEUTRAL.items()]:
                ck.stats["broadcast_text_version"]["values"] += 1
                if b[c] != v:
                    ck.error("broadcast_text_version", f"value differs: {c} (version made from an option: option content, "
                             "else neutral; D46)", e, f"id {bid}: expected {v!r}, cmdb {b[c]!r}")
        T.finish()
    ids = defaultdict(set)
    for k, i in syn_of.items():
        ids[i].add(k)
    for i, ks in ids.items():
        if len(ks) > 1:
            ck.error("broadcast_text_version", "one synthetic id for two contents", "-", f"id {i}")
    ck.cover("broadcast_text.Id")


def spec_gossip_menu(ck: Checker):
    """gossip_menu -> gossip_menu_text; rows differing only by the dropped script_id: OR of their conditions (R-GOSSIP-OR)."""
    conds = {r["id"]: r for r in ck.db.rows("conditions", "w")}
    for e in EXPS:
        rm = ck.db.remap("conditions", e)
        T = Target(ck, "gossip_menu_text", e, ("gossip_menu_id", "npc_text_id"))
        groups = defaultdict(list)
        for r in ck.fetch(e, "gossip_menu"):
            groups[(r["entry"], r["text_id"])].append(r)
        for k, rows in groups.items():
            cs = sorted({rm.get(r["condition_id"], r["condition_id"]) if r["condition_id"] else 0 for r in rows})
            if len(cs) == 1:
                exp = _null0(0) if cs[0] == 0 else cs[0]
                getter = lambda r, x=exp: x      # noqa: E731
                getter.remap = "condition_id"      # compared by designated content as well (Target.check)
                T.check(k, rows[0], [("condition_id", getter, "gossip_menu.condition_id")], "gossip_menu")
                continue
            a = T.check(k, rows[0], [], "gossip_menu")
            if a is None:
                continue
            c = conds.get(a["condition_id"])
            ok = c is not None and c["condition_type"] == -2 and sorted(
                v for v in (c["value_1"], c["value_2"], c["value_3"], c["value_4"]) if v) == [x for x in cs if x] and 0 not in cs
            ck.stats["gossip_menu_text"]["values"] += 1
            if ok:
                ck.count("R-GOSSIP-OR", e, "gossip_menu rows differing only by script_id", len(rows))
                ck.stats["gossip_menu_text"]["R-GOSSIP-OR"] += 1
            else:
                ck.error("gossip_menu_text", "merged rows: condition is not the OR of their conditions", e, f"{k}: {cs} -> {a['condition_id']}")
        T.finish()
    ck.cover("gossip_menu.entry", "gossip_menu.text_id", "gossip_menu.condition_id")
    gossip_text_choice(ck)


GOSSIP_MAX_CONDITIONS = 12          # 2^12 assignments per menu at most (the sources have 7)


def gossip_text_choice(ck: Checker):
    """The text each menu shows (D70), simulated on every true / false assignment of the conditions of the menu.
    Legacy: Player::GetGossipTextId (pinned, R-GOSSIP-PRIORITY) run literally over the rows in primary key order
    (entry, text_id, script_id), the order InnoDB returns them in: a row wins when it has no condition and no
    conditional row won yet, or when its legacy condition_id is greater than the last winner's and is met; a condition
    id absent from `conditions` is loaded as none. cmdb: the list by check_order (unique per menu and expansion), the
    first row whose condition is empty or met. Truth is given per cmdb condition id (one content, one truth: the legacy
    ids remapped onto it are compared by content elsewhere); a synthetic OR (R-GOSSIP-OR) is met when one of its
    children is."""
    conds = {r["id"]: r for r in ck.db.rows("conditions", "w")}
    for e in EXPS:
        rm = ck.db.remap("conditions", e)
        known = {r[0] for r in ck.src[e].execute("SELECT condition_entry FROM conditions")}
        src = defaultdict(list)
        for r in ck.fetch(e, "gossip_menu", order="entry, text_id, script_id"):
            c = r["condition_id"] if r["condition_id"] in known else 0
            src[r["entry"]].append((r["text_id"], c, rm.get(c, c)))
        db = defaultdict(list)
        for r in ck.db.rows("gossip_menu_text", e):
            db[r["gossip_menu_id"]].append((r["npc_text_id"], r["condition_id"], r["check_order"]))
        for m in sorted(src.keys() | db.keys()):
            legacy, rows = src.get(m, []), db.get(m, [])
            places = [p for _, _, p in rows]
            if len(set(places)) != len(places):
                ck.error("gossip_menu_text", "two texts of a menu share a check_order", e, f"menu {m}: {sorted(places)}")
                continue
            rows.sort(key=lambda r: r[2])
            var = sorted({k for _, c, k in legacy if c})
            leaves = {}
            for _, c, _ in rows:
                if c is None or c in leaves:
                    continue
                r = conds.get(c)
                kids = [v for v in (r["value_1"], r["value_2"], r["value_3"], r["value_4"]) if v] if r else []
                if c in var:
                    leaves[c] = [c]
                elif r and r["condition_type"] == -2 and kids and all(k in var for k in kids):
                    leaves[c] = kids
                else:
                    leaves[c] = None
            bad = [c for c, lv in leaves.items() if lv is None]
            if bad:
                ck.error("gossip_menu_text", "text condition is none of the conditions of the source menu", e,
                         f"menu {m}: conditions {bad} (source {var})")
                continue
            if len(var) > GOSSIP_MAX_CONDITIONS:
                ck.error("gossip_menu_text", "too many conditions in a menu to simulate", e, f"menu {m}: {len(var)}")
                continue
            ck.stats["gossip_menu_text"]["menus simulated"] += 1
            for bits in range(1 << len(var)):
                met = {k for i, k in enumerate(var) if bits >> i & 1}
                shown, last = None, 0
                for t, c, k in legacy:                       # Player::GetGossipTextId
                    if (not c and not last) or (c > last and k in met):
                        shown, last = t, c
                got = next((t for t, c, _ in rows if c is None or any(x in met for x in leaves[c])), None)
                if got != shown:
                    ck.error("gossip_menu_text", "menu shows another text", e,
                             f"menu {m}: conditions met {sorted(met)}: legacy text {shown}, cmdb text {got}")
                    break
        ck.count("R-GOSSIP-ORDER", e, "gossip_menu_text.check_order", len({(m, t) for m, lst in src.items() for t, _, _ in lst}))
    ck.cover("gossip_menu.condition_id")


def spec_identities(ck: Checker):
    """Identity tables: one row per id having at least one version / child row (no expansion: union)."""
    for ident, parts in [
        ("string_id", [("string_id_version", "string_id")]), ("worldstate_expression", [("worldstate_expression_version", "worldstate_expression_id")]),
        ("server_string", [("server_string_version", "server_string_id")]), ("broadcast_text", [("broadcast_text_version", "broadcast_text_id")]),
        ("npc_text", [("npc_text_version", "npc_text_id")]), ("page_text", [("page_text_version", "page_text_id")]),
        ("gossip_menu", [("gossip_menu_text", "gossip_menu_id"), ("gossip_menu_option", "gossip_menu_id")]),
        ("point_of_interest", [("point_of_interest_version", "point_of_interest_id")]),
        ("creature_spawn_template", [("creature_spawn_template_version", "creature_spawn_template_id")]),
        ("spawn_group", [("spawn_group_version", "spawn_group_id")]),
        ("loot_reference", [("loot_reference_name", "loot_reference_id"), ("loot_item", "loot_id", "loot_type = 'reference'"),
                            ("loot_reference_link", "loot_id", "loot_type = 'reference'")]),
        ("vendor_list", [("vendor_list_item", "vendor_list_id")]), ("trainer_list", [("trainer_list_spell", "trainer_list_id")]),
        ("instance_encounter", [("instance_encounter_version", "instance_encounter_id")]),
        ("areatrigger_teleport", [("areatrigger_teleport_version", "areatrigger_teleport_id")]),
        ("world_safe_loc", [("world_safe_loc_version", "world_safe_loc_id")]),
        ("battleground_template", [("battleground_template_version", "battleground_template_id")]),
        ("game_event", [("game_event_version", "game_event_id")]), ("spell_group", [("spell_group_version", "spell_group_id")]),
    ]:
        ids = {r[0] for r in ck.db.conn.execute(f'SELECT id FROM "{ident}"')}
        used = set()
        for p in parts:
            used |= {r[0] for r in ck.db.conn.execute(f'SELECT DISTINCT {p[1]} FROM "{p[0]}"' + (f" WHERE {p[2]}" if len(p) > 2 else ""))}
        ck.stats[ident]["rows"] += len(ids & used)
        for i in sorted(ids - used)[:50]:
            ck.error(ident, "identity without any version or child row", "-", f"id {i}")
        for i in sorted(used - ids)[:50]:
            ck.error(ident, "version or child row without identity", "-", f"id {i}")



def spec_game_event_creature_data(ck: Checker):
    simple(ck, "game_event_creature_data", "game_event_creature_data", [("guid", "guid"), ("game_event_id", "event")],
           skip=("equipment_id",),
           extra=lambda e: [("equipment_id", equipment_ref(ck, e, "equipment_id"), "game_event_creature_data.equipment_id")])


RECYCLE = {"creature_template": ("creature_template", "Entry", "Name"), "gameobject_template": ("gameobject_template", "entry", "name"),
           "item_template": ("item_template", "entry", "name"), "quest_template": ("quest_template", "entry", "Title"),
           "spell": ("spell_template", "Id", "SpellName")}


NAME_STOP = {"old", "zzold", "deprecated", "unused", "test", "the", "of", "and", "zz", "nyi", "dnd", "dep", "ph",
             "de", "la", "le", "les", "du", "des"}
# identity of an entity besides its name (re-stated from the definition of R-RECYCLED, not imported)
RECYCLE_IDENTITY = {"creature_template": ("DisplayId1", "CreatureType", "Family"), "gameobject_template": ("type", "displayId"),
                    "item_template": ("class", "subclass", "displayid", "InventoryType"),
                    "quest_template": ("ZoneOrSort", "QuestLevel", "ReqItemId1", "ReqCreatureOrGOId1", "SrcItemId"),
                    "spell": ("SpellIconID", "SpellVisual", "Effect1", "EffectApplyAuraName1", "EffectImplicitTargetA1")}


def name_words(name: str) -> set:
    plain = "".join(ch for ch in unicodedata.normalize("NFD", name or "") if not unicodedata.combining(ch)).lower()
    return {w for w in re.split(r"[^a-z0-9]+", plain) if len(w) > 2 and w not in NAME_STOP}


RECYCLED_KEY = {"creature_template": "entry", "gameobject_template": "entry", "item_template": "entry",
                "quest_template": "entry", "spell": "id"}


def count_lineage_splits(ck: Checker, lineages: dict):
    """R-LINEAGE-SPLIT (D49): rows of an entity's own data (table whose primary key starts with an FK to the entity,
    or its override) equal in every column but expansion_mask, each mask inside a different lineage of a recycled
    id: one source row split per lineage. Counted per group (the rule counts one split row); a group that is not a
    lineage split is the auditor's canonical-form error ([12])."""
    conn = ck.db.conn
    for t in sorted(ck.db.tables):
        if t.startswith("meta_") or t in RECYCLED_KEY or "expansion_mask" not in ck.db.columns(t):
            continue
        pkey = ck.db.primary_key(t)
        if not pkey:
            continue
        ent = t[:-9] if t.endswith("_override") and t[:-9] in RECYCLED_KEY else None
        for fk in conn.execute(f'PRAGMA foreign_key_list("{t}")'):
            if fk[3] == pkey[0] and fk[2] in RECYCLED_KEY and fk[4] == RECYCLED_KEY[fk[2]]:
                ent = fk[2]
        if ent is None:
            continue
        keep = [c for c in ck.db.columns(t) if c != "expansion_mask"]
        q = f'SELECT {", ".join(keep)}, group_concat(expansion_mask) FROM "{t}" GROUP BY {", ".join(keep)} HAVING COUNT(*) > 1'
        for r in conn.execute(q):
            lm = lineages.get((ent, r[keep.index(pkey[0])]))
            ms = [int(x) for x in str(r[-1]).split(",")]
            if lm and all(sum(1 for x in lm if x & m) == 1 for m in ms) and \
                    len({next(i for i, x in enumerate(lm) if x & m) for m in ms}) == len(ms):
                ck.count("R-LINEAGE-SPLIT", "w", t)


def spec_recycled(ck: Checker):
    """R-RECYCLED: meta_recycled_id = the lineages of the rule's definition, recomputed from the sources: two versions
    of an id are one entity when their names share a word, a name has no word, or their identity columns are equal;
    lineages = connected components. A difference is an error; the count of out/rules.tsv is the number of ids."""
    actual = defaultdict(set)
    rows = defaultdict(dict)                         # (table, id) -> {mask: (lineage, label)}
    for t, i, lin, m, label in ck.db.conn.execute("SELECT table_name, entity_id, lineage, expansion_mask, label FROM meta_recycled_id"):
        actual[(t, i)].add(m)
        rows[(t, i)][m] = (lin, label)
    for table in RECYCLE:
        ck.count("R-RECYCLED", "w", table, sum(1 for (t, _), ms in actual.items() if t == table and len(ms) > 1))
    count_lineage_splits(ck, {k: sorted(v) for k, v in actual.items()})
    for table, (src, k, n) in RECYCLE.items():
        ver = defaultdict(dict)
        for e in EXPS:
            for r in ck.fetch(e, src):
                ver[r[k]][e] = (r[n], tuple(r[c] for c in RECYCLE_IDENTITY[table]))
        for i, d in ver.items():
            groups: list = []                        # [set of expansions]
            for e in EXPS:
                if e not in d:
                    continue
                w = name_words(d[e][0])
                hit = [g for g in groups if any(not w or not name_words(d[x][0]) or w & name_words(d[x][0])
                                                or d[x][1] == d[e][1] for x in g)]
                ng = {e}.union(*hit)
                groups = [g for g in groups if g not in hit] + [ng]
            masks = {sum(BIT[x] for x in g) for g in groups} if len(groups) > 1 else set()
            got = actual.get((table, i), set())
            ck.stats["meta_recycled_id"]["values"] += 1
            if got != masks:
                ck.error("meta_recycled_id", "lineages differ from the definition of R-RECYCLED", "-",
                         f"{table} {i}: definition {sorted(masks)}, cmdb {sorted(got)} { {e: x[0] for e, x in d.items()} }")
                continue
            # numbering: 1 = the lineage of the oldest expansion, then by first expansion; label = name in that expansion
            for n, m in enumerate(sorted(masks, key=lambda m: m & -m), 1):
                first = next(e for e in EXPS if m & BIT[e])
                ck.stats["meta_recycled_id"]["values"] += 2
                lin, label = rows[(table, i)][m]
                if (lin, label) != (n, d[first][0]):
                    ck.error("meta_recycled_id", "lineage number or label differs (1 = oldest; label = name in the first "
                             "expansion of the lineage)", "-", f"{table} {i} mask {m}: expected ({n}, {d[first][0]!r}), "
                             f"cmdb ({lin}, {label!r})")


# ============================================================================================== translations (D54-D57)
# Re-implemented here from the definitions of D54 / D55, never imported from
# the generator. Every non-empty text of every source (first level of each expansion, every version of the sub-folder
# files) is anchored to the English text it translates, then, for every expansion having that English text, it is
# the cmdb value or a loser of the choice (R-LOC-PRIORITY); a claim it cannot honour is R-LOC-ANCHOR or R-LOC-ORPHAN.
# D58 / D59: a first-level text of an expansion whose English text is empty there (or, quest objective, whose goal row
# is absent there while the quest exists) is the value of that expansion, as its core shows it (R-LOC-GOAL-KEPT when the
# text has no English text anywhere, R-LOC-FL-SHOWN when D54 anchors it elsewhere); every text written in no *_locale
# table is in the archive legacy_locale_text, one row per source carrying it, and the archive holds nothing else.

TR_LEGACY = ("koKR", "frFR", "deDE", "zhCN", "zhTW", "esES", "esMX", "ruRU")       # legacy columns _loc1 .. _loc8
TR_RECENT = {"v": 0, "t": 1, "w": 2}
# cmdb table: (source table, source keys, cmdb keys, [(cmdb text column, source column template)], English table,
#              English columns, recycled-id table of the first key, source filter); templates: {n} = locale 1..8,
#              {s} = quest goal slot 1..4; broadcast_text_locale is vertical (one source row per Id and Locale)
TR_TABLES = {
    "broadcast_text_locale": ("broadcast_text_locale", ("Id",), ("broadcast_text_id",),
                              [("text_male", "Text_lang"), ("text_female", "Text1_lang")], "broadcast_text_version",
                              ("text_male", "text_female"), None, ""),
    "creature_template_locale": ("locales_creature", ("entry",), ("creature_id",), [("name", "name_loc{n}"), ("subname", "subname_loc{n}")],
                                 "creature_template", ("name", "subname"), "creature_template", ""),
    "gameobject_template_locale": ("locales_gameobject", ("entry",), ("gameobject_id",),
                                   [("name", "name_loc{n}"), ("opening_text", "opening_text_loc{n}"), ("closing_text", "closing_text_loc{n}")],
                                   "gameobject_template", ("name", "opening_text", "closing_text"), "gameobject_template", ""),
    "item_template_locale": ("locales_item", ("entry",), ("item_id",), [("name", "name_loc{n}"), ("description", "description_loc{n}")],
                             "item_template", ("name", "description"), "item_template", ""),
    "quest_template_locale": ("locales_quest", ("entry",), ("quest_id",),
                              [(c, s + "_loc{n}") for c, s in (("title", "Title"), ("details", "Details"), ("objectives", "Objectives"),
                                                              ("offer_reward_text", "OfferRewardText"), ("request_items_text", "RequestItemsText"),
                                                              ("end_text", "EndText"), ("completed_text", "CompletedText"))],
                              "quest_template", ("title", "details", "objectives", "offer_reward_text", "request_items_text",
                                                 "end_text", "completed_text"), "quest_template", ""),
    "quest_req_goal_locale": ("locales_quest", ("entry",), ("quest_id", "slot"), [("objective_text", "ObjectiveText{s}_loc{n}")],
                              "quest_req_goal", ("objective_text",), "quest_template", ""),
    "gossip_menu_option_locale": ("locales_gossip_menu_option", ("menu_id", "id"), ("gossip_menu_id", "option_index"),
                                  [("option_text", "option_text_loc{n}"), ("box_text", "box_text_loc{n}")], "gossip_menu_option",
                                  ("option_text", "box_text"), None, ""),
    "page_text_locale": ("locales_page_text", ("entry",), ("page_text_id",), [("text", "Text_loc{n}")], "page_text_version", ("text",), None, ""),
    "point_of_interest_locale": ("locales_points_of_interest", ("entry",), ("point_of_interest_id",), [("icon_name", "icon_name_loc{n}")],
                                 "point_of_interest_version", ("icon_name",), None, ""),
    "creature_quest_greeting_locale": ("locales_questgiver_greeting", ("Entry",), ("creature_id",), [("text", "Text_loc{n}")],
                                       "creature_quest_greeting", ("text",), "creature_template", "WHERE Type = 0"),
    "gameobject_quest_greeting_locale": ("locales_questgiver_greeting", ("Entry",), ("gameobject_id",), [("text", "Text_loc{n}")],
                                         "gameobject_quest_greeting", ("text",), "gameobject_template", "WHERE Type = 1"),
    "trainer_greeting_locale": ("locales_trainer_greeting", ("Entry",), ("creature_id",), [("text", "Text_loc{n}")],
                                "trainer_greeting", ("text",), "creature_template", ""),
    "areatrigger_teleport_locale": ("locales_areatrigger_teleport", ("Entry",), ("areatrigger_teleport_id",), [("failed_text", "Text_loc{n}")],
                                    "areatrigger_teleport_version", ("failed_text",), None, ""),
    "achievement_reward_locale": ("locales_achievement_reward", ("entry", "gender"), ("achievement_id", "gender"),
                                  [("subject", "subject_loc{n}"), ("text", "text_loc{n}")], "achievement_reward", ("subject", "text"), None, ""),
    "server_string_locale": ("mangos_string", ("entry",), ("server_string_id",), [("content", "content_loc{n}")], "server_string_version",
                             ("content",), None, ""),
}
TR_EN_KEY = {"broadcast_text_version": ("broadcast_text_id",), "creature_template": ("entry",), "gameobject_template": ("entry",),
             "item_template": ("entry",), "quest_template": ("entry",), "quest_req_goal": ("quest_id", "slot"),
             "gossip_menu_option": ("gossip_menu_id", "option_index"), "page_text_version": ("page_text_id",),
             "point_of_interest_version": ("point_of_interest_id",), "creature_quest_greeting": ("creature_id",),
             "gameobject_quest_greeting": ("gameobject_id",), "trainer_greeting": ("creature_id",),
             "areatrigger_teleport_version": ("areatrigger_teleport_id",), "achievement_reward": ("achievement_id", "gender"),
             "server_string_version": ("server_string_id",)}
TR_SCRIPTS = {"ruRU": "Ѐ-ӿ", "zhCN": "㐀-鿿豈-﫿", "zhTW": "㐀-鿿豈-﫿",
              "koKR": "가-힯ᄀ-ᇿ㄰-㆏"}

# entity a child translation table hangs on, in the sources (D57 detail of an orphan, D59 objectives without English)
TR_PARENT = {"quest_req_goal_locale": ("quest_template", "entry"), "creature_quest_greeting_locale": ("creature_template", "Entry"),
             "gameobject_quest_greeting_locale": ("gameobject_template", "entry"), "trainer_greeting_locale": ("creature_template", "Entry")}
TR_ARCHIVE = "legacy_locale_text"
# D58: fields whose first-level text over an empty English text the core never shows (BroadcastText::GetText takes the
# female texts only if the English female text is not empty; no caller passes forceGender); every other field is shown
TR_NOT_SHOWN = {("broadcast_text_locale", "text_female")}
TR_SHOWN_CRITERION = "first level shown over an empty English text (D58)"
TR_SHOWN_MISSING = "first-level text shown by the core over an empty English text missing (D58)"
TR_ARCHIVE_COLS = ("source", "source_date", "source_column", "reason", "detail", "text")
_TR_FIRST: dict = {}


def tr_first_level(e: str) -> tuple[str, str]:
    """(commit, ISO date) of the first level of e: the snapshot commit of its DB repository, dated by git (read-only)."""
    if e not in _TR_FIRST:
        sha = SRC.SNAPSHOT[e]["db"]
        date = subprocess.run(["git", "-C", str(SRC.repo_path(e, "db", sha)), "show", "-s", "--format=%cs", sha],
                              capture_output=True, text=True, check=True).stdout.strip()
        _TR_FIRST[e] = (sha, date)
    return _TR_FIRST[e]


def tr_marks(text: str) -> tuple:
    """What a translation keeps of its English text, whatever the language: the numbers (decimal digits of any script,
    as integers) and the $-codes but the line break $B, each as a sorted list."""
    return (sorted(int(x) for x in re.findall(r"\d+", text)),
            sorted(x.lower() for x in re.findall(r"\$[A-Za-z]", text) if x not in ("$B", "$b")))


def tr_bad_script(locale: str, text: str) -> bool:
    letters = TR_SCRIPTS.get(locale)
    if not letters:
        return False
    plain = re.sub(r"\$[A-Za-z]", "", text)
    has_latin = re.search("[A-Za-z]", plain) is not None
    if has_latin and not re.search(f"[{letters}]", plain):
        return True
    return locale == "ruRU" and any(re.search("[A-Za-z]", w) and re.search(f"[{letters}]", w) for w in re.findall(r"\w+", plain))


class TrText:
    """One distinct text of one field of one (key, locale), all sources carrying it pooled."""
    __slots__ = ("claims", "fl", "sub", "rows", "version", "how")

    def __init__(self):
        self.claims, self.fl, self.sub, self.rows, self.version, self.how = set(), set(), None, [], None, ""


def tr_versions(ck: Checker, table: str, cols, lineage_table) -> tuple[dict, dict]:
    """English versions read as each core reads cmdb: {key: [{(lineage, text): set of exps} per field]}, and
    {key: set of exps where the key exists}."""
    absent = set(ck.db.conn.execute("SELECT column_name, expansion_bit FROM meta_absent_column WHERE table_name = ?", (table,)))
    lin = {}
    if lineage_table:
        for i, ln, m in ck.db.conn.execute("SELECT entity_id, lineage, expansion_mask FROM meta_recycled_id WHERE table_name = ?",
                                            (lineage_table,)):
            for e in EXPS:
                if m & BIT[e]:
                    lin[(i, e)] = ln
    keys = TR_EN_KEY[table]
    vers: dict = defaultdict(lambda: [defaultdict(set) for _ in cols])
    exists: dict = defaultdict(set)
    for e in EXPS:
        for k, r in ck.db.keyed(table, e, keys).items():
            exists[k].add(e)
            for i, c in enumerate(cols):
                if (c, BIT[e]) not in absent:
                    vers[k][i][(lin.get((k[0], e), 0), r[c] or "")].add(e)
    return vers, exists


def tr_sources(ck: Checker, name: str, counts: Counter):
    """{(cmdb key, locale): [(claims, first-level exp or None, sub-folder rank or None, texts per field)]}; source
    rows with no text for this table counted (R-LOC-EMPTY) per claimed expansion."""
    stbl, skeys, _, fields, _, _, _, where = TR_TABLES[name]
    out: dict = defaultdict(list)
    goal = name == "quest_req_goal_locale"

    def wide(row):                     # one source row -> [(key, locale, texts)]
        res = []
        for n in range(1, 9):
            for s in ((1, 2, 3, 4) if goal else (None,)):
                texts = tuple((row.get(t.format(n=n, s=s)) or None) for _, t in fields)
                res.append((tuple(row[k] for k in skeys) + ((s,) if goal else ()), TR_LEGACY[n - 1], texts))
        return res

    def take(items, claims, fl, sub):
        if not any(any(t) for _, _, t in items):
            for e in claims:
                counts[("R-LOC-EMPTY", e, name)] += 1
            return
        for key, loc, texts in items:
            if any(texts):
                out[(key, loc)].append((claims, fl, sub, texts))

    for e in EXPS:
        for r in ck.fetch(e, stbl, where):
            if name == "broadcast_text_locale":
                take([((r["Id"],), r["Locale"], (r["Text_lang"] or None, r["Text1_lang"] or None))], {e}, e, None)
            else:
                take(wide(r), {e}, e, None)
    if name != "broadcast_text_locale":
        db = SRC.open_ro(SRC.LOCALES_DB)
        versions: dict = {}
        for fid, e, sha, date, path in db.execute("SELECT file_id, exp, sha256, version_date, path FROM subdir_file ORDER BY file_id"):
            versions.setdefault(sha, [fid, set(), date, path])[1].add(e)
        have = {r[1] for r in db.execute(f'PRAGMA table_info("{stbl}")')}
        if have:
            for sha, (fid, claims, date, path) in versions.items():
                cur = db.execute(f'SELECT * FROM "{stbl}" WHERE file_id = ? {"AND " + where[6:] if where else ""} ORDER BY rowid', (fid,))
                names = [d[0] for d in cur.description]
                rank = (int(date.replace("-", "")), len(claims), sha, path, date)   # D55 order, then file and date (D59)
                for row in cur:
                    take(wide(dict(zip(names, row))), set(claims), None, rank)
        db.close()
    return out


def tr_anchor(versions: list, texts: dict, rows: list, nfields: int) -> None:
    """Anchor every distinct text of one (key, locale) (D54); versions[field] = {(lineage, English): exps}."""
    pending = []
    for (fi, t), x in texts.items():
        vs = versions[fi] if versions else {}
        if not vs:
            x.how = "orphan"
            continue
        if len(vs) == 1:
            x.version, x.how = next(iter(vs)), "single"
            continue
        live = [v for v in vs if v[1]] or list(vs)
        by_marks = [v for v in live if tr_marks(v[1]) == tr_marks(t)]
        same = [v for v in live if v[1] == t]
        if len(by_marks) == 1 and len(live) > 1:
            x.version, x.how = by_marks[0], "evidence"
        elif len(same) == 1:
            x.version, x.how = same[0], "evidence"
        elif len(live) == 1:
            x.version, x.how = live[0], "evidence"
        else:
            claimed = [v for v in live if vs[v] & x.claims]
            if len(claimed) == 1:
                x.version, x.how = claimed[0], "claim"
            elif claimed:
                pending.append((fi, t, x, claimed))
            else:
                x.version, x.how = max(live, key=lambda v: max(TR_RECENT[e] for e in vs[v])), "recent"
    for fi, t, x, claimed in pending:
        proven = None
        for ri in x.rows:
            for fj, u in enumerate(rows[ri][3]):
                if fj != fi and u:
                    o = texts[(fj, u)]
                    if o.how == "evidence":
                        ex = versions[fj][o.version]
                        proven = set(ex) if proven is None else proven & ex
        vs = versions[fi]
        hit = [v for v in claimed if proven and vs[v] & proven]
        if len(hit) == 1:
            x.version, x.how = hit[0], "row"
        else:
            x.version, x.how = max(claimed, key=lambda v: max(TR_RECENT[e] for e in vs[v] & x.claims)), "recent"


def tr_order(x: TrText, t: str, e: str, en: str, loc: str) -> tuple:
    """D55, smaller first: same numbers and $-codes as the English text of e, not a copy of it, script without defect,
    then the source: first level of e; sub-folder version (newest, then held by more repositories, then sha); first
    level of another expansion (most recent); then the text."""
    if e in x.fl:
        src = (0,)
    elif x.sub:
        src = (1, -x.sub[0], -x.sub[1], x.sub[2])
    else:
        src = (2, -max(TR_RECENT[f] for f in x.fl))
    return (tr_marks(t) != tr_marks(en), t == en, tr_bad_script(loc, t), src, t)


TR_CRITERIA = ("digits and $-codes", "not a copy of the English text", "script", "source")


def tr_bt_scores(ck: Checker):
    """D53 score of a broadcast_text for given English texts: (locales, translated fields) of its translations
    anchored to that English text, a female translation counted only if the English female text is not empty (else the
    core shows the male texts: ObjectMgr.h BroadcastText::GetText); versions from the sources (versions made from
    npc_text options add none)."""
    if getattr(ck, "_tr_bt_scores", None) is None:
        vers: dict = defaultdict(lambda: [defaultdict(set), defaultdict(set)])
        for e in EXPS:
            for r in ck.fetch(e, "broadcast_text"):
                vers[r["Id"]][0][(0, r["Text"] or "")].add(e)
                vers[r["Id"]][1][(0, r["Text1"] or "")].add(e)
        have: dict = defaultdict(set)
        for (key, loc), rows in tr_sources(ck, "broadcast_text_locale", Counter()).items():
            texts = tr_texts(rows, 2)
            tr_anchor(vers.get(key[0]), texts, rows, 2)
            for (fi, _), x in texts.items():
                if x.version is not None and (fi == 0 or x.version[1]):   # female: shown only with an English female text
                    have[(key[0], fi, x.version[1])].add(loc)
        ck._tr_bt_scores = have
    have = ck._tr_bt_scores

    def score(b, male, female):
        m, f = have.get((b, 0, male or ""), set()), have.get((b, 1, female or ""), set())
        return len(m | f), len(m) + len(f)
    return score


def tr_texts(rows: list, nfields: int) -> dict:
    texts: dict = {}
    for ri, (claims, fl, sub, tt) in enumerate(rows):
        for fi in range(nfields):
            t = tt[fi]
            if t:
                x = texts.get((fi, t))
                if x is None:
                    x = texts[(fi, t)] = TrText()
                x.claims |= claims
                if fl:
                    x.fl.add(fl)
                if sub and (x.sub is None or sub > x.sub):
                    x.sub = sub
                x.rows.append(ri)
    return texts


def tr_archived(name: str, stbl: str, fields: list, key: tuple, loc: str, fi: int, t: str, x: TrText, rows: list,
                reason: str, detail: str, into: dict) -> None:
    """Expected archive rows of a text written in no *_locale table (D59): one per source row carrying it."""
    tpl = fields[fi][1]
    n = TR_LEGACY.index(loc) + 1 if loc in TR_LEGACY else 0
    col = f"{stbl}.{tpl.format(n=n, s=key[1] if name == 'quest_req_goal_locale' else 0)}"
    for ri in x.rows:
        claims, fl, sub, _ = rows[ri]
        if fl:
            version, date = tr_first_level(fl)
            source = "first level"
        else:
            version, date, source = sub[2][:12], sub[4], sub[3]
        k = (fields[fi][0], key[0], key[1] if len(key) > 1 else 0, loc, version, sum(BIT[e] for e in claims))
        if k in into:
            raise RuntimeError(f"{name}: two texts of one source for {k}")
        into[k] = {"source": source, "source_date": date, "source_column": col, "reason": reason, "detail": detail, "text": t}


def spec_translations(ck: Checker):
    """Every *_locale table, value by value and expansion by expansion (D21, D54, D55), and the archive of the texts
    written nowhere (D59): see the block comment above. The rule counts are recomputed here; every source column of the
    translations is covered."""
    arch: dict = defaultdict(dict)                        # locale_table -> {archive key: row}
    cur = ck.db.conn.execute(f'SELECT * FROM "{TR_ARCHIVE}"')
    names = [d[0] for d in cur.description]
    for r in map(lambda x: dict(zip(names, x)), cur):
        arch[r["locale_table"]][(r["field_name"], r["entity_id"], r["sub_id"], r["locale"], r["source_version"],
                                 r["expansion_mask"])] = r
    sta = ck.stats[TR_ARCHIVE]
    for name, (stbl, skeys, ckeys, fields, en_table, en_cols, lineage_table, where) in TR_TABLES.items():
        counts: Counter = Counter()
        st = ck.stats[name]
        vers, exists = tr_versions(ck, en_table, en_cols, lineage_table)
        actual = {e: ck.db.keyed(name, e, (*ckeys, "locale")) for e in EXPS}
        seen = {e: set() for e in EXPS}
        absent = set(ck.db.conn.execute("SELECT column_name, expansion_bit FROM meta_absent_column WHERE table_name = ?", (name,)))
        parent = {e: set() for e in EXPS}
        if name in TR_PARENT:
            ptbl, pkey = TR_PARENT[name]
            for e in EXPS:
                parent[e] = {r[0] for r in ck.src[e].execute(f'SELECT "{pkey}" FROM "{ptbl}"')}
        goal = name == "quest_req_goal_locale"
        want_arch: dict = {}
        nf = len(fields)
        for (key, loc), rows in tr_sources(ck, name, counts).items():
            texts = tr_texts(rows, nf)
            vs = vers.get(key)
            tr_anchor(vs, texts, rows, nf)
            win: dict = {}
            for e in exists.get(key, ()):
                for fi in range(nf):
                    v_e = next((v for v, es in vs[fi].items() if e in es), None) if vs else None
                    if v_e is None:
                        continue
                    best = min(((tr_order(x, t, e, v_e[1], loc), t) for (fj, t), x in texts.items()
                                if fj == fi and x.version == v_e), default=None)
                    if best:
                        win[(fi, e)] = best
            # D58: a first-level text of e over an English text empty for the core of e (version '' there, or a quest
            # objective whose goal row is absent from e while the quest exists) is what that core shows: e's value
            shown: dict = {}                              # (field, exp) -> text (R-LOC-GOAL-KEPT, R-LOC-FL-SHOWN)
            for (fi, t), x in texts.items():
                if (name, fields[fi][0]) in TR_NOT_SHOWN:
                    continue
                for e in x.fl:
                    if win.get((fi, e), (None, None))[1] == t:
                        continue
                    v_e = next((v for v, es in vs[fi].items() if e in es), None) if vs else None
                    if (v_e is not None and v_e[1] == "") or (v_e is None and goal and key[0] in parent[e]):
                        if (fi, e) in shown:
                            ck.error(name, "two first-level texts of one field and expansion", e, f"{key} {loc}")
                        shown[(fi, e)] = t
            for (fi, e), t in shown.items():
                win[(fi, e)] = (None, t)
            written = {w for _, w in win.values()}
            for (fi, t), x in texts.items():
                st["values"] += 1
                if x.version is None:
                    for e in x.claims:
                        counts[("R-LOC-GOAL-KEPT" if shown.get((fi, e)) == t else "R-LOC-ORPHAN", e, name)] += 1
                    if t not in written:
                        if key in exists:
                            why = f"{en_table}.{en_cols[fi]} absent"
                        elif any(key[0] in parent[e] for e in EXPS):
                            why = f"no {en_table} row"
                        else:
                            why = f"no {lineage_table or en_table} row"
                        tr_archived(name, stbl, fields, key, loc, fi, t, x, rows, "R-LOC-ORPHAN", why, want_arch)
                    continue
                for e in x.claims:
                    if (vs and any(e in es for es in vs[fi].values()) and e not in vs[fi][x.version]
                            and shown.get((fi, e)) != t):
                        counts[("R-LOC-ANCHOR", e, f"{name}: {x.how}")] += 1
                lost = {}
                for e in EXPS:
                    if shown.get((fi, e)) == t:
                        counts[("R-LOC-FL-SHOWN", e, name)] += 1
                        continue
                    if e not in vs[fi][x.version]:
                        continue
                    k, w = win[(fi, e)]
                    if w != t:
                        if (fi, e) in shown:
                            why = TR_SHOWN_CRITERION
                        else:
                            mine = tr_order(x, t, e, x.version[1], loc)
                            why = next((c for i, c in enumerate(TR_CRITERIA) if k[i] != mine[i]), "text")
                        counts[("R-LOC-PRIORITY", e, f"{name}: {why}")] += 1
                        lost[e] = why
                    elif e not in x.claims:
                        counts[("R-LOC-PROPAGATED", e, name)] += 1
                if t not in written:                         # beaten in every expansion of its English text
                    why = (next(iter(lost.values())) if len(set(lost.values())) == 1
                           else "; ".join(f"{e}: {lost[e]}" for e in EXPS if e in lost))
                    tr_archived(name, stbl, fields, key, loc, fi, t, x, rows, "R-LOC-PRIORITY", why, want_arch)
            # the value each core reads, field by field
            for e in EXPS:
                k = (*key, loc)
                if not any((fi, e) in win for fi in range(nf)):
                    continue
                a = actual[e].get(k)
                seen[e].add(k)
                if a is None:
                    if any((fi, e) in shown for fi in range(nf)):
                        ck.error(name, TR_SHOWN_MISSING, e, f"{dict(zip(ckeys, key))} {loc}")
                    else:
                        ck.error(name, "translation lost", e, f"{dict(zip(ckeys, key))} {loc}")
                    continue
                for fi, (col, _) in enumerate(fields):
                    if (col, BIT[e]) in absent:
                        continue
                    want = win[(fi, e)][1] if (fi, e) in win else None
                    if a[col] != want:
                        ck.error(name, f"{TR_SHOWN_MISSING}: {col}" if (fi, e) in shown else
                                 f"value differs: {col} (D54 anchor, D55 choice)", e,
                                 f"{dict(zip(ckeys, key))} {loc}: expected {want!r:.60}, cmdb {a[col]!r:.60}")
        for e in EXPS:
            for k in set(actual[e]) - seen[e]:
                ck.error(name, "translation invented (no source text anchored to this English text)", e, f"key {k}")
        # the archive of this table: every text written nowhere, exactly, and nothing else (D59)
        have = arch.pop(name, {})
        for k, want in want_arch.items():
            sta["values"] += len(TR_ARCHIVE_COLS)
            exps = "".join(e for e in EXPS if k[5] & BIT[e])
            a = have.get(k)
            if a is None:
                ck.error(TR_ARCHIVE, "text lost: neither loaded nor archived", exps, f"{name} {k[:5]}: {want['text']!r:.50}")
                continue
            sta["rows"] += 1
            for c in TR_ARCHIVE_COLS:
                if a[c] != want[c]:
                    ck.error(TR_ARCHIVE, f"archive value differs: {c}", exps, f"{name} {k[:5]}: expected {want[c]!r:.50}, cmdb {a[c]!r:.50}")
        for k in set(have) - set(want_arch):
            ck.error(TR_ARCHIVE, "archive row invented (text loaded, or in no source)", "".join(e for e in EXPS if k[5] & BIT[e]),
                     f"{name} {k[:5]}")
        for (r, e, d), n in counts.items():
            ck.count(r, e, d, n)
        for _, tpl in fields:
            if name == "broadcast_text_locale":
                ck.cover(f"{stbl}.{tpl}")
            for n in range(1, 9):
                for s in (1, 2, 3, 4):
                    ck.cover(f"{stbl}.{tpl.format(n=n, s=s)}")
        ck.cover(*(f"{stbl}.{k}" for k in skeys))
    ck.cover("broadcast_text_locale.Locale")
    for t, rows in arch.items():
        for k in rows:
            ck.error(TR_ARCHIVE, "archive row of a table without translations", "".join(e for e in EXPS if k[5] & BIT[e]), f"{t} {k[:5]}")


PATRON_A = ("creature_template", "gameobject_template", "item_template", "quest_template", "spell", "creature", "gameobject")


SG_REFS = (("spawn_group_spawn", "Guid", "guid", ("creature", "gameobject")),
           ("spawn_group_entry", "Entry", "entry", ("creature_template", "gameobject_template")),
           ("spawn_group_squad", "Guid", "guid", ("creature", "gameobject")),
           ("spawn_group_squad", "Entry", "entry", ("creature_template", "gameobject_template")))
SG_TARGET_KEY = {"creature": "guid", "gameobject": "guid", "creature_template": "Entry", "gameobject_template": "entry"}


def spec_spawn_group_orphans(ck: Checker):
    """R-ORPHAN-KEPT (D49) for spawn groups: a member / entry of the source whose target (creature or gameobject by the
    group's Type) is absent from the same expansion of the source is kept, and its target must stay absent from that
    expansion in cmdb (the core skips it: 'Invalid spawn_group_spawn guid. Skipping.'). The row itself is compared
    by spec_simple."""
    for e in EXPS:
        if not ck.has(e, "spawn_group"):
            continue
        gtype = {r["Id"]: r["Type"] for r in ck.fetch(e, "spawn_group")}
        have = {t: {r[k] for r in ck.fetch(e, t)} for t, k in SG_TARGET_KEY.items()}
        mine = {t: set(ck.db.keyed(t, e, (k.lower(),))) for t, k in SG_TARGET_KEY.items()}
        for table, scol, col, targets in SG_REFS:
            if not ck.has(e, table, scol):
                continue
            for r in ck.fetch(e, table):
                v = r[scol]
                if not v or r["Id"] not in gtype:
                    continue
                target = targets[0] if gtype[r["Id"]] == 0 else targets[1]
                if v in have[target]:
                    continue
                ck.count("R-ORPHAN-KEPT", e, f"{table}.{col}")
                ck.stats[table]["values"] += 1
                if (v,) in mine[target]:
                    ck.error(table, "orphan target of the source present in cmdb", e, f"group {r['Id']} {col} {v}")


def spec_absent_columns(ck: Checker):
    """D48, D71: meta_absent_column = the cmdb columns that no source column of the expansion read by its core feeds,
    recomputed here from the column lists of the sources (not from the presence column of the coverage matrix) and the
    tables the core never reads (schema/capability.UNREAD_TABLES, proven against the C++ by tools/capability_check)."""
    from schema import capability as CAP
    feed: dict = defaultdict(int)
    for sc, (_, _, tgt) in ck.cov.items():
        st, scol = sc.split(".", 1)
        unread = CAP.UNREAD_TABLES.get(st, "")
        bits = sum(BIT[e] for e in EXPS if ck.has(e, st, scol) and e[0] not in unread)
        for t in tgt.split(", "):
            feed[t] |= bits
    want = {(*t.split(".", 1), BIT[e]) for t, b in feed.items() for e in EXPS if not b & BIT[e]}
    got = set(ck.db.conn.execute("SELECT table_name, column_name, expansion_bit FROM meta_absent_column"))
    ck.stats["meta_absent_column"]["values"] += len(want | got)
    for r in sorted(want - got):
        ck.error("meta_absent_column", "column without object missing", "-", str(r))
    for r in sorted(got - want):
        ck.error("meta_absent_column", "column listed without object although a source column feeds it", "-", str(r))


def spec_override_scope(ck: Checker):
    """D24: a column absent from the source of every expansion of an override is 'does not apply' there:
    its override bit must never be set."""
    presence: dict = defaultdict(int)
    for sc, (pres, _, tgt) in ck.cov.items():
        bits = sum(BIT[x] for x in pres if x in BIT)
        for t in tgt.split(", "):
            presence[t] |= bits
    for table in PATRON_A:
        bits = ck.db.override_bits(table)
        cols = ck.db.columns(table + "_override")
        q = f'SELECT {", ".join(cols)} FROM "{table}_override"'
        (key,) = ck.db.primary_key(table)
        for row in ck.db.conn.execute(q):
            o = dict(zip(cols, row))
            for c, (w, b) in bits.items():
                m = o["override_mask"] if w == 1 else o.get("override_mask_2") or 0
                p = presence.get(f"{table}.{c}")
                if p is None or not (m >> b) & 1:
                    continue
                ck.stats[table + "_override"]["values"] += 1
                if not p & o["expansion_mask"]:
                    ck.error(table + "_override", "column overridden for expansions that do not have it (D24)", "-",
                             f"{key} {o[key]} mask {o['expansion_mask']}: {c}")


# ============================================================================================== driver and report

# ----------------------------------------------------------------- D44: fallbacks of the source kept as overrides
CLS_MAX_EXP = {"t": 1, "w": 2}
CLS_MAX_LEVEL = {"v": 70, "t": 75, "w": 85}


def _f(x):
    return struct.unpack("<f", struct.pack("<f", x))[0]


def _round_away(x):
    return int(x + 0.5) if x >= 0 else -int(-x + 0.5)


def _trunc_i32(x):
    v = int(x) % (1 << 32)                      # (uint32) of a float stored in an int32 field
    return v - (1 << 32) if v >= 1 << 31 else v


def spec_cls_override(ck: Checker):
    """creature_cls_override (D42, D44): its only generated rows are the creatures whose source selects the pre-CLS
    fallback of its core (R-CLS-FALLBACK-KEPT), holding the final stats that core computes from the old columns.
    Re-derived HERE from the C++ (ObjectMgr::LoadCreatureTemplates / GetCreatureClassLvlStats, Creature::SelectLevel
    fallback, StatSystem.cpp), independently of tools/cls.py: no CLS at all = attributes 0, multipliers of health and
    power 1, DamageMultiplier applied to the weapon twice (SelectLevel then UpdateDamagePhysical) and to the AP once.
    A fallback this check cannot re-derive (CLS kept for some groups) is an error, as is any other row (invented).
    1.12 (no Expansion column), re-derived from v:Globals/ObjectMgr.cpp (LoadCreatureTemplates: MinLevel 0 -> 1, MaxLevel
    >= MinLevel, both capped to DEFAULT_MAX_CREATURE_LEVEL 70, an invalid UnitClass becomes a warrior;
    GetCreatureClassLvlStats: (BaseHealthExp0 != 0 or Stamina > 0) and BaseDamageExp0 > 0.1f) and v:Entities/Creature.cpp
    (SelectLevel: a negative Health / Power / Damage / Armor multiplier, or a level without CLS, takes fields from the old
    columns): a creature of the 1.12 source reaching it at any level is an error (partial, level-dependent fallback: no
    override could hold it); on the snapshot none does, and creature_cls_override has no v row."""
    for e in EXPS:
        T = Target(ck, "creature_cls_override", e, ("creature_id",))
        if e == "v":
            clsrow = {(r["Class"], r["Level"]): r for r in ck.fetch(e, "creature_template_classlevelstats")}

            def valid_v(cl, lv):
                r = clsrow.get((cl, lv))
                return (r is not None and 1 <= lv <= CLS_MAX_LEVEL["v"] and (r["BaseHealthExp0"] != 0 or r["Stamina"] > 0)
                        and _f(r["BaseDamageExp0"]) > _f(0.1))
            n = 0
            for r in ck.fetch(e, "creature_template"):
                lo = r["MinLevel"] or 1
                hi = max(r["MaxLevel"], lo)
                lo, hi = min(lo, CLS_MAX_LEVEL["v"]), min(hi, CLS_MAX_LEVEL["v"])
                cl = r["UnitClass"] if r["UnitClass"] in (1, 2, 4, 8) else 1
                neg = [m for m in ("HealthMultiplier", "PowerMultiplier", "DamageMultiplier", "ArmorMultiplier") if r[m] < 0]
                miss = [lv for lv in range(lo, hi + 1) if not valid_v(cl, lv)]
                n += 1
                if neg or miss:
                    ck.error("creature_cls_override", "1.12 source reaches the pre-CLS fallback (not re-derivable here)", e,
                             f"creature {r['Entry']}: negative {neg}, levels without CLS {miss[:5]}")
            ck.stats["creature_cls_override"]["values"] += n
            T.finish()
            continue
        x_of = lambda exp: exp
        clsrow = {(r["Class"], r["Level"]): r for r in ck.fetch(e, "creature_template_classlevelstats")}

        def valid(cl, lv, x):
            r = clsrow.get((cl, lv))
            if r is None or not 1 <= lv <= CLS_MAX_LEVEL[e] or cl not in (1, 2, 4, 8):
                return False
            return (r[f"BaseHealthExp{x}"] != 0 or r["Stamina"] > 0) and _f(r[f"BaseDamageExp{x}"]) > _f(0.1)
        for r in ck.fetch(e, "creature_template"):
            lo = r["MinLevel"] or 1
            hi = max(r["MaxLevel"], lo)
            lo, hi = min(lo, CLS_MAX_LEVEL[e]), min(hi, CLS_MAX_LEVEL[e])
            x = r["Expansion"]
            no_cls = x > CLS_MAX_EXP[e] or x < 0 or r["UnitClass"] not in (1, 2, 4, 8) or any(
                not valid(r["UnitClass"], lv, x) for lv in range(lo, hi + 1))
            neg = [m for m in ("HealthMultiplier", "PowerMultiplier", "DamageMultiplier", "ArmorMultiplier") if r[m] < 0]
            if not no_cls:
                if neg:
                    ck.error("creature_cls_override", "source fallback by a multiplier not re-derived here", e,
                             f"creature {r['Entry']}: {neg}")
                continue
            dm = _f(r["DamageMultiplier"])

            def ends(a, b):
                a, b = sorted((a, b))
                return a, (b if hi != lo else a)
            h = ends(r["MinLevelHealth"], r["MaxLevelHealth"])
            m = ends(r["MinLevelMana"], r["MaxLevelMana"])
            ap = _trunc_i32(_f(0.0 + _f(float(r["MeleeAttackPower"]) * dm)))
            rap = _trunc_i32(_f(0.0 + _f(float(r["RangedAttackPower"]) * dm)))

            def hit(a, w):
                base = _f(0.0 + _f((0.0 if a < 0 else float(a)) / 14.0))
                return F(shortest_f32(_f(base + _f(_f(_f(w) * dm) * dm))))
            exp = {"health_min": _round_away(_f(float(h[0]))), "health_max": _round_away(_f(float(h[1]))),
                   "mana_min": _round_away(_f(float(m[0]))), "mana_max": _round_away(_f(float(m[1]))),
                   "armor": _trunc_i32(_f(float(r["Armor"]))), "melee_attack_power": ap, "ranged_attack_power": rap,
                   "melee_damage_min": hit(ap, r["MinMeleeDmg"]), "melee_damage_max": hit(ap, r["MaxMeleeDmg"]),
                   "ranged_damage_min": hit(rap, r["MinRangedDmg"]), "ranged_damage_max": hit(rap, r["MaxRangedDmg"])}
            T.check((r["Entry"],), r, [(c, (lambda _, v=v: v), "creature_template (fallback of the source)")
                                       for c, v in exp.items()], "creature_template")
            ck.count("R-CLS-FALLBACK-KEPT", e, "creature_cls_override")
        T.finish()


SPECS: list = []          # filled below: (name, function)


def rules_declared(path: Path) -> Counter:
    out: Counter = Counter()
    with open(path, encoding="utf-8") as fh:
        next(fh)
        for line in fh:
            r, e, d, n = line.rstrip("\n").split("\t")
            out[(r, e, d)] += int(n)
    return out


def compare_rules(ck: Checker, declared: Counter):
    """Rule counts found by the value check vs out/rules.tsv: per (rule, exp, detail) after the detail aliases;
    a rule the check cannot recount (no value to see) is compared on its total only (RECOUNT_TOTAL)."""
    mine: Counter = Counter()
    for (r, e, d), n in ck.counts.items():
        if r.startswith("R-") or r == UNDECLARED:
            mine[(*canon(ck, r, d), e)] += n
    decl: Counter = Counter()
    for (r, e, d), n in declared.items():
        decl[(*canon(ck, r, d), e)] += n
    diffs = []
    for k in sorted(set(mine) | set(decl)):
        if mine[k] != decl[k]:
            r, d, e = k
            diffs.append(((r, e, d), decl[k], mine[k]))
    return diffs


# Detail names of out/rules.tsv -> source "table.column" (both sides are mapped by canon()).
PREFIX = {"at.": "areatrigger_teleport.", "go.": "gameobject_template.", "ar.": "achievement_reward.",
          "bg.": "battleground_template.", "gecd.": "game_event_creature_data.", "lfg.": "lfg_dungeon_rewards.",
          "conditional.": "creature_conditional_spawn.", "spellclick.": "npc_spellclick_spells.",
          "spawn_template.": "creature_spawn_data_template.", "spell.": "spell_template."}
ALIAS = {
    "quest ReqSpellCast": "quest_template.ReqSpellCast*", "quest ObjectiveText": "quest_template.ObjectiveText*",
    "onkill.faction": "creature_onkill_reputation.RewOnKillRepFaction*",
    "item_template.AllowableClass -1": "item_template.AllowableClass", "item_template.AllowableRace -1": "item_template.AllowableRace",
    "quest_template.gameobject_id": "quest ReqCreatureOrGOId < 0",
    "IsTeamAward1": "creature_onkill_reputation.IsTeamAward1", "IsTeamAward2": "creature_onkill_reputation.IsTeamAward2",
    "quest_poi": "quest_poi + quest_poi_points", "quest_poi_points": "quest_poi + quest_poi_points",
    "creature_spawn_data_template.EquipmentId|spawn_template.EquipmentId": "creature_spawn_data_template.EquipmentId",
    "creature.id = 0 (spawn_entry / group)": "creature.id", "gameobject.id = 0": "gameobject.id",
    "creature_equip_template.equipentry": "creature_equip_template.equipentry*",
    "quest_template.value": "quest_template.RewRepValue",
}


def canon(ck: Checker, rule: str, d: str) -> tuple[str, str]:
    """(rule, detail) in one naming for both the rules report and this check."""
    if rule == "R-AUTOCLOSE" and d.startswith("rounded"):
        return rule, "rounded"
    d = ALIAS.get(d, d)
    for p, full in PREFIX.items():
        if d.startswith(p) and rule in ("R-NULL0", "R-EMPTY", "R-ORPHAN-REF"):
            d = full + d[len(p):]
    d = ALIAS.get(d, d)
    if rule in ("R-NULL0", "R-EMPTY", "R-ORPHAN-REF") and d in ck.target_source:
        d = ck.target_source[d]
    d = re.sub(r"^(quest_template\.(?:ReqSpellCast|ObjectiveText)|creature_onkill_reputation\.RewOnKillRepFaction)\d$", r"\1*", d)
    return rule, ALIAS.get(d, d)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="value_check", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("base", nargs="?", type=Path, default=ROOT / "out/cmdb.sqlite")
    ap.add_argument("--rules", type=Path, default=None, help="rules report (default: rules.tsv next to the base)")
    ap.add_argument("-n", type=int, default=3, help="examples per error kind")
    ap.add_argument("--spec", action="append", help="run only these specs (names as printed)")
    ap.add_argument("--table", action="append", help="spec 'simple' only: restrict it to these cmdb tables")
    args = ap.parse_args(argv)
    t0 = time.time()
    ck = Checker(args.base, args.n, set(args.table) if args.table else None)
    timing = []
    prove_bijections(ck)
    for name, fn in SPECS:
        if args.spec and name not in args.spec:
            continue
        s = time.time()
        try:
            fn(ck)
        except CmdbReadError as exc:
            ck.error(name, "unreadable as a core would read it", "-", str(exc))
        timing.append((name, time.time() - s))
    partial = bool(args.spec or args.table)
    if not partial:                    # every filled cmdb table must have been read by some spec
        for t in sorted(ck.db.tables):
            if t.startswith("meta_") or (t.endswith("_override") and t[:-9] in ck.db.tables) or t in ck.stats:
                continue
            if ck.db.conn.execute(f'SELECT 1 FROM "{t}" LIMIT 1').fetchone():
                ck.error(t, "cmdb table with rows checked by no spec", "-", "add a spec")
    rules_path = args.rules or args.base.parent / "rules.tsv"
    diffs = compare_rules(ck, rules_declared(rules_path)) if rules_path.exists() and not partial else []
    report(ck, diffs, partial, timing, time.time() - t0)
    n_err = sum(v[0] for v in ck.errors.values()) + len(diffs) + (0 if partial else len(uncovered(ck)))
    return 1 if n_err else 0


def uncovered(ck: Checker) -> list:
    return sorted(c for c in ck.cov if c not in ck.covered and c not in ck.pending)


def report(ck: Checker, diffs, partial: bool, timing, elapsed: float):
    for (t, c, e, r), v in sorted(ck.branch.items()):
        if len(v) > 1:
            ck.error(t, f"{r} applied to part of the equal values only: {c}", e, "same source value kept and changed")
    tables = sorted(ck.stats)
    print(f"{'cmdb table':34s} {'values':>10s} {'by rule':>9s} {'errors':>7s}  rules")
    tot = Counter()
    for t in tables:
        st = ck.stats[t]
        ruled = sum(n for k, n in st.items() if k.startswith("R-"))
        rules = " ".join(f"{k}={n}" for k, n in sorted(st.items()) if k.startswith("R-"))
        extra = " ".join(f"{k}={n}" for k, n in st.items() if not k.startswith("R-") and k not in ("values", "errors"))
        print(f"{t:34s} {st['values']:10d} {ruled:9d} {st['errors']:7d}  {rules} {extra}".rstrip())
        tot["values"] += st["values"]
        tot["ruled"] += ruled
        tot["errors"] += st["errors"]
    print(f"{'total':34s} {tot['values']:10d} {tot['ruled']:9d} {tot['errors']:7d}")
    if ck.errors:
        print("\nerrors:")
        for (t, kind), (n, ex) in sorted(ck.errors.items()):
            print(f"  {t}: {kind}: {n}")
            for x in ex:
                print(f"      {x}")
    if ck.warnings:
        print("\nwarnings (no value read by a core changes; not blocking):")
        for (t, kind), (n, ex) in sorted(ck.warnings.items()):
            print(f"  {t}: {kind}: {n}")
            for x in ex:
                print(f"      {x}")
    if diffs:
        print("\nrule counts differing from the rules report (rule exp detail: declared / found):")
        for (r, e, d), a, b in diffs:
            print(f"  {r} {e} {d}: {a} / {b}")
    unc = uncovered(ck)
    if not partial:
        if ck.pending:
            print(f"\npending columns (not checked yet, with reason): {len(ck.pending)}")
            for reason, n in Counter(ck.pending.values()).most_common():
                print(f"  {n:5d}  {reason}")
        if unc:
            print(f"\nkept columns of the coverage matrix checked by nothing: {len(unc)}")
            for c in unc[: max(ck.examples * 10, 30)]:
                print(f"  {c}")
    slow = ", ".join(f"{n} {s:.0f}s" for n, s in sorted(timing, key=lambda x: -x[1])[:4])
    n_err = sum(v[0] for v in ck.errors.values())
    checked = len([c for c in ck.cov if c in ck.covered])
    status = "OK" if not (n_err or diffs or (unc and not partial)) else "FAILED"
    print(f"\nvalue check {status}: {tot['values']} values, {tot['ruled']} explained by a rule, {n_err} errors, "
          f"{len(diffs)} rule counts off, {sum(v[0] for v in ck.warnings.values())} warnings, {checked}/{len(ck.cov)} kept columns checked"
          f"{'' if partial else f', {len(ck.pending)} pending, {len(unc)} uncovered'} ({elapsed:.0f}s; {slow})")


SPECS += [
    ("conditions", spec_conditions),
    ("equipment", spec_equipment),
    ("spawn_template", spec_spawn_template),
    ("gossip_option", spec_gossip_option),
    ("orphans", spec_orphans),
    ("quest_poi_points", spec_quest_poi_points),
    ("unpivots_small", spec_unpivots_small),
    ("merged_pairs", spec_merged_pairs),
    ("merged_columns", spec_merged_columns),
    ("creature_addon", spec_creature_addon),
    ("spell_proc", spec_spell_proc),
    ("technical_keys", spec_technical_keys),
    ("pet_auras", spec_pet_auras),
    ("creature_template", spec_creature_template),
    ("gameobject_template", spec_gameobject_template),
    ("item_template", spec_item_template),
    ("quest_template", spec_quest_template),
    ("spell", spec_spell),
    ("spawns", spec_spawns),
    ("loot", spec_loot),
    ("vendors", spec_vendors),
    ("texts", spec_texts),
    ("gossip_menu", spec_gossip_menu),
    ("identities", spec_identities),
    ("game_event_creature_data", spec_game_event_creature_data),
    ("recycled", spec_recycled),
    ("translations", spec_translations),
    ("override_scope", spec_override_scope),
    ("absent_columns", spec_absent_columns),
    ("spawn_group_orphans", spec_spawn_group_orphans),
    ("simple", spec_simple),
    ("onkill", spec_onkill), ("achievement_criteria_requirement", spec_achievement_requirement),
    ("faction_locale", spec_faction_locale), ("instance_ghost_entrance", spec_instance_ghost_entrance),
    ("game_event_spawns", spec_signed_event),
    ("masked_keys", spec_masked_keys),
    ("cls_override", spec_cls_override),
]

if __name__ == "__main__":
    sys.exit(main())
