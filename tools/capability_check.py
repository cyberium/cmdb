#!/usr/bin/env python3
"""Capability check (D34): everything the old formats let a core express stays expressible in cmdb — blocking.

    python3 -I tools/capability_check.py              # all sections; exit 1 on any loss, last line = summary
    python3 -I tools/capability_check.py --only flags  # reads, domains, flags, rules (comma separated)
    python3 -I tools/capability_check.py -v            # every finding, not only the first ones per kind

The current data is not the reference: the domain of the old MySQL types and every value a core of the snapshot
can interpret are. Four sections, all independent of the generator (this tool never imports it):

[1] reads    every column each core reads in the old base (tools/cpp_columns.py, cores at the snapshot commit) has
             a cmdb column (coverage matrix + DDL) with a meaning status (schema/meaning.py), or is a declared
             exclusion: deferred domain (D4, D5, D13), value moved elsewhere (destination checked in the DDL), other
             database, replaced, loaded but never used (C++ use lines, array slots checked one by one), or a user
             decision awaiting arbitration (schema/capability.USER_DECISIONS, always printed).
[2] domains  for every kept source column and expansion, the domain of its MySQL type (signed / unsigned range,
             length, float32 for FLOAT / DECIMAL read as float, NULL) through its transform
             (schema/capability.TRANSFORMS) fits its cmdb column in EVERY dialect: portable type
             (schema/capability.PORTABLE_TYPES: INTEGER = 32 bits), VARCHAR length, NOT NULL (a core reads NULL
             as 0 / '' : Field.h, SQLStorage, pinned), column CHECK (evaluated by SQLite on every critical point
             of the domain), multi-column CHECK (declared), FK column (domain of the referenced key, same type).
[3] flags    every bit a core of the expansion can read is representable: bits named by its enums (server) and,
             when the value reaches the client (Domain.client), every bit of the MySQL width; deprecated_noop /
             derived / reserved / missing bits of such fields are losses.
[4] rules    every rule of generator/rules.py has a status in schema/capability.RULES: bijective (inverse checked
             here on the whole source domain), no_effect (pinned C++ proof: every line of the snapshot cores naming
             the value is listed), excluded (deferred domain). Applied rules come from out/rules.tsv.

[6] full_cls (D41, D42) the pre-CLS fallback of Creature::SelectLevel is reached only through creature_cls_override:
             exact CLS availability of each core (tools/cls.py, pinned C++), projection = identity without override,
             the declared groups with one; archives (legacy_*) never referenced; old column domains within the
             override columns. Section [1] also requires, for a read kept only in an archive, its declared capability
             (schema/capability.ARCHIVED_READS: override columns, or a dead chain checked line by line).

Counter-proof: tests/test_capability.py (losses injected, each one must be caught). Decisions D34, D40.
"""
from __future__ import annotations

import argparse
import ast
import csv
import re
import sqlite3
import struct
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

sys.dont_write_bytecode = True
TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(ROOT))
import sources as SRC  # noqa: E402
import cpp_columns as C  # noqa: E402
from schema import capability as CAP  # noqa: E402
from schema import capability_flags as CAPF  # noqa: E402
from schema import meaning as M  # noqa: E402
from schema.flags import REGISTRY, STORED  # noqa: E402

EXPS = SRC.EXPANSIONS
DDL = ROOT / "db/schema.sql"
COVERAGE = ROOT / "generator/data/column-coverage.tsv"
RULES_PY = ROOT / "generator/rules.py"
RULES_TSV = ROOT / "out/rules.tsv"
SECTIONS = ("reads", "domains", "flags", "rules", "refs", "full_cls")
WIDTH = {"tinyint": 8, "smallint": 16, "mediumint": 24, "int": 32, "integer": 32, "bigint": 64}


# =========================================================================== inputs

@dataclass
class Col:
    name: str
    typ: str
    notnull: bool
    check: str | None = None
    fk: tuple[str, str] | None = None


@dataclass
class Table:
    name: str
    cols: dict[str, Col] = field(default_factory=dict)
    pk: list[str] = field(default_factory=list)
    checks: list[str] = field(default_factory=list)


def _balanced(s: str, start: int) -> int:
    """Index just after the parenthesis closing the one at `start`."""
    depth = 0
    for i in range(start, len(s)):
        if s[i] == "(":
            depth += 1
        elif s[i] == ")":
            depth -= 1
            if depth == 0:
                return i + 1
    raise ValueError(s)


def parse_ddl(text: str) -> dict[str, Table]:
    """Tables of the DDL: column types, NOT NULL, column CHECK, FK (from SQLite), table CHECKs."""
    conn = sqlite3.connect(":memory:")
    conn.executescript(text)
    out: dict[str, Table] = {}
    for (name,) in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'"):
        t = out[name] = Table(name)
        for _, cn, typ, nn, _, pk in conn.execute(f'PRAGMA table_info("{name}")'):
            t.cols[cn] = Col(cn, typ.upper(), bool(nn))
            if pk:
                t.pk.append(cn)
        for row in conn.execute(f'PRAGMA foreign_key_list("{name}")'):
            t.cols[row[3]].fk = (row[2], row[4])
    cur = None
    for line in text.splitlines():
        m = re.match(r"CREATE TABLE (\w+) \(", line)
        if m:
            cur = out[m.group(1)]
            continue
        if line.startswith(");"):
            cur = None
            continue
        if cur is None:
            continue
        body = line.split("  --")[0].rstrip().rstrip(",")
        m = re.match(r"\s+CHECK \(", body)
        if m:
            i = body.index("(")
            cur.checks.append(body[i + 1:_balanced(body, i) - 1])
            continue
        m = re.match(r"\s+(\w+) [A-Z]", body)
        if m and m.group(1) in cur.cols and " CHECK (" in body:
            i = body.index(" CHECK (") + 7
            cur.cols[m.group(1)].check = body[i + 1:_balanced(body, i) - 1]
    return out


def load_coverage(path: Path = COVERAGE) -> list[dict]:
    with open(path, encoding="utf-8") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def source_types() -> dict[tuple[str, str, str], tuple[str, bool, str | None]]:
    """(exp, coverage table name, column) -> (MySQL type, nullable, default)."""
    out = {}
    for e in EXPS:
        conn = SRC.connect(e)
        for schema in ("main", "spell"):
            for t, c, ty, nl, dflt in conn.execute(
                    f"SELECT table_name, column_name, lower(column_type), nullable, column_default FROM {schema}._mysql_columns"):
                out[(e, t, c)] = (ty, bool(nl), dflt)
        conn.close()
    return out


def source_tables() -> dict[str, set[str]]:
    """exp -> tables of the old base (world + spell)."""
    out = {}
    for e in EXPS:
        conn = SRC.connect(e)
        out[e] = {r[0] for s in ("main", "spell") for r in conn.execute(f"SELECT table_name FROM {s}._mysql_tables")}
        conn.close()
    return out


def declared_rules(path: Path = RULES_PY) -> dict[str, str]:
    """RULES of generator/rules.py, read as data (the generator is never imported)."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "RULES" for t in node.targets):
            return ast.literal_eval(node.value)
    raise ValueError("RULES not found in generator/rules.py")


def applied_rules(path: Path = RULES_TSV) -> dict[str, Counter]:
    out: dict[str, Counter] = defaultdict(Counter)
    if path.exists():
        with open(path, encoding="utf-8") as fh:
            for r in csv.DictReader(fh, delimiter="\t"):
                out[r["rule"]][(r["exp"], r["detail"])] += int(r["count"])
    return out


# =========================================================================== report

class Report:
    def __init__(self, verbose: bool) -> None:
        self.verbose = verbose
        self.errors: dict[str, list[tuple[str, str]]] = defaultdict(list)
        self.notes: dict[str, list[str]] = defaultdict(list)
        self.stats: dict[str, Counter] = defaultdict(Counter)

    def error(self, section: str, kind: str, detail: str) -> None:
        self.errors[section].append((kind, detail))

    def note(self, section: str, text: str) -> None:
        self.notes[section].append(text)

    def print_section(self, section: str) -> None:
        st = self.stats[section]
        errs = self.errors[section]
        print(f"[{section}] " + ", ".join(f"{k} {v}" for k, v in st.items()) + f"; losses {len(errs)}")
        for n in self.notes[section]:
            print(f"    note: {n}")
        by_kind = defaultdict(list)
        for k, d in errs:
            by_kind[k].append(d)
        for k, ds in by_kind.items():
            print(f"    LOSS {k}: {len(ds)}")
            for d in ds[: (None if self.verbose else 6)]:
                print(f"        {d}")


# =========================================================================== C++ helpers

def core_file(e: str, path: str) -> Path:
    """A file of the core of the snapshot: `path` relative to src/game (or ../shared/...)."""
    return (SRC.CORE_SRC[e] / path).resolve()


def check_pin(pin: CAP.Pin) -> str | None:
    p = core_file(pin.exp, pin.path)
    if not p.exists():
        return f"{pin.exp}:{pin.path} missing"
    lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
    if not 0 < pin.line <= len(lines) or pin.text not in lines[pin.line - 1]:
        return f"{pin.exp}:{pin.path}:{pin.line} no longer contains {pin.text!r}"
    return None


_NAME_LINES: dict[tuple[str, str], list[tuple[str, int, str]]] = {}


def name_lines(e: str, name: str) -> list[tuple[str, int, str]]:
    """Every line of src/game of the core of e (comments removed) naming `name` as a member or identifier."""
    k = (e, name)
    if k not in _NAME_LINES:
        pat = re.compile(r"\b" + re.escape(name) + r"\b")
        out = []
        for p, text in C._nocomment(e).items():
            if name not in text:
                continue
            for i, ln in enumerate(text.split("\n"), 1):
                if pat.search(ln):
                    out.append((p, i, ln.strip()))
        _NAME_LINES[k] = out
    return _NAME_LINES[k]


def _rel(e: str, p: str) -> str:
    base = str(SRC.CORE_SRC[e])
    return p[len(base) + 1:] if p.startswith(base) else p


def used_lines(e: str, r) -> list[str]:
    """Use lines of one read (tools/cpp_columns), array slots checked exactly: `X[1]` is used only by a line
    indexing X with 1 or with a non-literal index, or using X whole."""
    out = []
    for name in r.names:
        m = re.search(r"(\w+)\[(\d+)\]$", name)
        for p, n, ln, leaf in C._use_lines(e, r):
            if m and leaf == m.group(1):
                idx = [x.strip() for x in re.findall(re.escape(leaf) + r"\s*\[([^\]]*)\]", ln)]
                whole = re.search(re.escape(leaf) + r"(?!\s*\[)\b", ln)
                if not (whole or any(i == m.group(2) or not i.isdigit() for i in idx)):
                    continue
            out.append(f"{_rel(e, str(p))}:{n}")
    return sorted(set(out))


# =========================================================================== [1] reads

def section_reads(rep: Report, ddl: dict[str, Table], cov: list[dict], tables_of: dict[str, set[str]]) -> None:
    S = "reads"
    by_col = {(r["source_table"], r["source_column"]): r for r in cov}
    table_reason = {}
    for r in cov:
        if r["status"] == "table dropped":
            table_reason[r["source_table"]] = r["target_or_reason"]
    st = rep.stats[S]
    decisions = Counter()
    for e in EXPS:
        for t in sorted(tables_of[e]):
            if t.startswith("_"):
                continue
            try:
                reads = C.table_reads(e, t)
            except Exception as ex:                      # a parser failure is a check failure, never a pass
                rep.error(S, "core reader not analysable", f"{e} {t}: {ex}")
                continue
            if t in table_reason and reads:
                why = table_reason[t]
                st["tables read but dropped"] += 1
                if re.search(CAP.DEFERRED, why):
                    st["  deferred domain"] += 1
                elif t in CAP.OTHER_DATABASE:
                    db, proof = CAP.OTHER_DATABASE[t]
                    texts = C._nocomment(e)
                    qs = [q for q in C.queries(e) if t in q["tables"]]
                    bad = [f'{_rel(e, str(q["file"]))}:{q["line"]}' for q in qs
                           if db not in _statement(texts[q["file"]], q["pos"])]
                    if not qs:
                        bad = ["no query found"]
                    if bad:
                        rep.error(S, "table claimed in another database is read from the world DB", f"{e} {t}: {bad[:3]}")
                    st["  other database"] += 1
                elif t in CAP.REPLACED:
                    st["  replaced"] += 1
                else:
                    unused = all(not used_lines(e, rd) and rd.loader == "storage" for rs in reads.values() for rd in rs)
                    if unused:
                        st["  loaded, never used"] += 1
                    else:
                        rep.error(S, "table read by a core but dropped",
                                  f"{e} {t} ({len(reads)} columns read; reason given: {why[:80]})")
                continue
            for c, rs in sorted(reads.items()):
                st["column reads"] += 1
                row = by_col.get((t, c))
                if row is None:
                    rep.error(S, "column read by a core, absent from the coverage matrix", f"{e} {t}.{c}")
                    continue
                status, why = row["status"], row["target_or_reason"]
                if status in ("kept", "flag"):
                    targets = [x.strip() for x in why.split(",") if "." in x]
                    missing = [x for x in targets if not _ddl_has(ddl, x)]
                    if missing:
                        rep.error(S, "column read by a core, its cmdb column is missing", f"{e} {t}.{c} -> {missing}")
                    elif (t, c) not in M.COLUMNS:
                        rep.error(S, "kept column without meaning status", f"{t}.{c}")
                    elif targets and all(x.split(".")[0].startswith(CAP.ARCHIVE_PREFIX) for x in targets):
                        archived_read(rep, ddl, e, t, c, rs)
                    else:
                        st["  kept"] += 1
                    continue
                if status != "dropped":
                    rep.error(S, "column read by a core, unknown coverage status", f"{e} {t}.{c}: {status}")
                    continue
                if re.search(CAP.DEFERRED, why):
                    st["  deferred domain"] += 1
                    continue
                if "scission" in why:                 # split by a column value: the value selects the cmdb table
                    dests = {x.strip().split(".")[0] for r2 in cov if r2["source_table"] == t and r2["status"] == "kept"
                             for x in r2["target_or_reason"].split(",") if "." in x}
                    if len({d for d in dests if d in ddl}) < 2:
                        rep.error(S, "split column without two cmdb tables", f"{e} {t}.{c}: {sorted(dests)}")
                    else:
                        st["  moved"] += 1
                    continue
                if re.search(CAP.MOVED, why):
                    dest = re.findall(r"\b([a-z_0-9]+(?:\.[a-z_0-9]+)?)\b", why.replace("->", " "))
                    dest = [d for d in dest if d.split(".")[0] in ddl]
                    if not dest or not all(_ddl_has(ddl, d) for d in dest):
                        rep.error(S, "value moved to a cmdb place that does not exist", f"{e} {t}.{c}: {why}")
                    else:
                        st["  moved"] += 1
                    continue
                dec = next((d for d in CAP.USER_DECISIONS if re.search(r"\b" + d + r"\b", why)), None)
                used = [u for rd in rs for u in used_lines(e, rd)]
                if dec:
                    st["  user decision (decided, guarded)" if dec in CAP.DECISION_GUARDS
                       else "  user decision (to arbitrate)"] += 1
                    if used:
                        decisions[dec] += 1
                    continue
                if not used:
                    st["  loaded, never used"] += 1
                    continue
                if (t, c) in CAP.UNUSED_READ_PROOFS:
                    st["  proven without effect (pinned)"] += 1
                    for pin in CAP.UNUSED_READ_PROOFS[(t, c)][1]:
                        bad = check_pin(pin)
                        if bad:
                            rep.error(S, "pinned proof no longer holds", f"{t}.{c}: {bad}")
                    continue
                rep.error(S, "column used by a core but dropped",
                          f"{e} {t}.{c} ({why[:50]}): used at {', '.join(used[:3])}")
    for d, n in decisions.items():
        if d in CAP.DECISION_GUARDS:
            rep.note(S, f"{d}: {n} column reads dropped by a decided user decision, guarded by section "
                        f"'{CAP.DECISION_GUARDS[d]}' -- {CAP.USER_DECISIONS[d]}")
        else:
            rep.note(S, f"{d}: {n} column reads still used by the cores, dropped by a user decision that D34 "
                        f"contradicts -- {CAP.USER_DECISIONS[d]}")


def archived_read(rep: Report, ddl: dict[str, Table], e: str, t: str, c: str, reads) -> None:
    """A column read by a core whose value lives only in an archive (`legacy_` table, never read by a core, D42): the
    data is kept, the capability must be rendered elsewhere (schema/capability.ARCHIVED_READS): override columns that
    exist, or a proof that the read has no effect (dead chain of variables, every line checked in the core)."""
    S = "reads"
    st = rep.stats[S]
    arc = CAP.ARCHIVED_READS.get((t, c))
    if arc is None:
        rep.error(S, "column read by a core, kept only in an archive, no capability declared", f"{e} {t}.{c}")
        return
    if arc.override:
        missing = [o for o in arc.override if not _ddl_has(ddl, f"{CAP.CAPABILITY_TABLE}.{o}")]
        if missing:
            rep.error(S, "archived column whose capability column is missing", f"{e} {t}.{c} -> {missing}")
        else:
            st["  archived (legacy_*), capability by creature_cls_override"] += 1
        return
    bad = dead_chain(e, arc.dead) + [u for rd in reads for u in used_lines(e, rd)
                                     if not _declares_chain(_line_text(e, u.removeprefix("game/")), arc.dead)]
    if bad:
        rep.error(S, "archived column claimed without effect, but used", f"{e} {t}.{c}: {sorted(set(bad))[:3]}")
    else:
        st["  archived (legacy_*), read without effect (dead chain)"] += 1


_DECL = re.compile(r"(?:\b(?:auto|float|double|int32|uint32)\s+|\.)(\w+)\s*=(?!=)")   # declaration or member store


def _declares_chain(line: str, names: tuple[str, ...]) -> bool:
    m = _DECL.search(line)
    return bool(m and m.group(1) in names)


def dead_chain(e: str, names: tuple[str, ...]) -> list[str]:
    """Lines of the core naming a member of the chain other than a member declaration (`float X;`) or the declaration
    of a chain variable: any other line would use the value."""
    bad = []
    for nm in names:
        for p, n, ln in name_lines(e, nm):
            if re.fullmatch(r"(?:float|double|u?int32)\s+" + re.escape(nm) + r"\s*;", ln) or _declares_chain(ln, names):
                continue
            bad.append(f"{_rel(e, p)}:{n}")
    return bad


def _statement(text: str, pos: int) -> str:
    """Text of the C++ statement holding `pos` (from the previous ';', '{' or '}')."""
    start = max(text.rfind(ch, 0, pos) for ch in ";{}")
    return text[start + 1:pos]


def _line_text(e: str, where: str) -> str:
    p, _, n = where.rpartition(":")
    path = Path(p) if p.startswith("/") else core_file(e, p)
    try:
        return path.read_text(encoding="utf-8", errors="replace").splitlines()[int(n) - 1]
    except (OSError, IndexError, ValueError):
        return ""


def _ddl_has(ddl: dict[str, Table], dotted: str) -> bool:
    t, _, c = dotted.partition(".")
    if t not in ddl:
        return False
    return not c or c in ddl[t].cols


# =========================================================================== domains

@dataclass(frozen=True)
class Dom:
    kind: str                    # int | float | str
    lo: float = 0                # int / float bounds (float: default the whole float32 range, see mysql_domain)
    hi: float = 0
    chars: int | None = None     # str: maximum characters (None = unbounded)
    null: bool = False

    def show(self) -> str:
        if self.kind == "int":
            return f"[{self.lo}, {self.hi}]" + (" NULL" if self.null else "")
        if self.kind == "str":
            return f"text({self.chars if self.chars is not None else 'inf'})" + (" NULL" if self.null else "")
        return self.kind + (" NULL" if self.null else "")


F32_MAX = struct.unpack("<f", b"\xff\xff\x7f\x7f")[0]
TEXT_BYTES = {"tinytext": 255, "text": 65535, "mediumtext": (1 << 24) - 1, "longtext": (1 << 32) - 1}


def mysql_domain(ty: str, nullable: bool) -> Dom:
    m = re.match(r"(tinyint|smallint|mediumint|int|integer|bigint)\b(?:\(\d+\))?( unsigned)?", ty)
    if m:
        w = WIDTH[m.group(1)]
        if m.group(2):
            return Dom("int", 0, (1 << w) - 1, null=nullable)
        return Dom("int", -(1 << (w - 1)), (1 << (w - 1)) - 1, null=nullable)
    if ty.startswith("bit("):
        n = int(re.search(r"\d+", ty).group())
        return Dom("int", 0, (1 << n) - 1, null=nullable)
    if ty.startswith(("float", "double", "decimal", "real")):
        return Dom("float", -F32_MAX, F32_MAX, null=nullable)
    m = re.match(r"(?:var)?char\((\d+)\)", ty)
    if m:
        return Dom("str", chars=int(m.group(1)), null=nullable)
    if ty in TEXT_BYTES:
        return Dom("str", chars=TEXT_BYTES[ty], null=nullable)
    if ty in ("datetime", "timestamp"):
        return Dom("str", chars=19, null=nullable)
    if ty == "date":
        return Dom("str", chars=10, null=nullable)
    raise ValueError(f"unknown MySQL type {ty!r}")


def type_domain(typ: str) -> Dom:
    if typ == "INTEGER":
        return Dom("int", *CAP.INT32)
    if typ == "BIGINT":
        return Dom("int", *CAP.INT64)
    if typ == "DOUBLE PRECISION":
        return Dom("float", -F32_MAX, F32_MAX)
    if typ == "TEXT":
        return Dom("str", chars=None)
    m = re.match(r"VARCHAR\((\d+)\)", typ)
    if m:
        return Dom("str", chars=int(m.group(1)))
    raise ValueError(typ)


def fits_type(d: Dom, typ: str) -> str | None:
    """None when every value of d is representable by the portable type, else why not."""
    td = type_domain(typ)
    if d.kind == "int":
        if td.kind == "int":
            if typ == "BIGINT" and d.lo == 0 and d.hi == (1 << 64) - 1:
                return None     # bigint unsigned: values >= 2^63 in two's complement (out/sources convention, bijective)
            return None if td.lo <= d.lo and d.hi <= td.hi else f"{d.show()} outside {typ} [{td.lo}, {td.hi}]"
        if td.kind == "float":
            return None if max(-d.lo, d.hi) <= 1 << 53 else f"{d.show()} not exact in DOUBLE PRECISION"
        return f"integer {d.show()} in {typ}"
    if d.kind == "float":
        return None if td.kind == "float" else f"float in {typ}"
    if d.kind == "str":
        if td.kind != "str":
            return f"text in {typ}"
        if td.chars is not None and (d.chars is None or d.chars > td.chars):
            return f"{d.show()} longer than {typ}"
        return None
    return f"{d.kind} in {typ}"


_LIT = re.compile(r"(?<![\w.'])-?\d+(?![\w.])")


def check_points(d: Dom, expr: str) -> list:
    """Critical points of d for a CHECK built from comparisons with literals: between two consecutive literals
    the predicate is constant, so every literal, its neighbours and the ends of d decide it."""
    if d.kind == "int":
        pts = {d.lo, d.hi, 0, 1, -1}
        for s in _LIT.findall(expr):
            v = int(s)
            pts |= {v - 1, v, v + 1}
        return sorted(p for p in pts if d.lo <= p <= d.hi)
    if d.kind == "float":
        pts = {d.lo, d.hi, 0.0, -1.0, 1.0}
        for s in re.findall(r"(?<![\w'])-?\d+(?:\.\d+)?", expr):
            v = float(s)
            pts |= {v, v - 0.5, v + 0.5}
        return sorted(p for p in pts if d.lo <= p <= d.hi)
    return []


def check_violations(col: str, expr: str, points: list) -> list:
    """Points of `points` that the CHECK `expr` on column `col` rejects (evaluated by SQLite)."""
    conn = sqlite3.connect(":memory:")
    bad = []
    for p in points:
        r = conn.execute(f"SELECT CASE WHEN ({expr}) THEN 1 WHEN NOT ({expr}) THEN 0 END FROM (SELECT ? AS {col})", (p,)).fetchone()[0]
        if r == 0:
            bad.append(p)
    return bad


# =========================================================================== [2] domains

def _read_kinds(e: str, t: str, c: str) -> set[str]:
    try:
        return {r.kind for r in C.table_reads(e, t).get(c, ())}
    except Exception:
        return set()


_TABLE_READ: dict[tuple[str, str], bool] = {}


def _table_read(e: str, t: str) -> bool:
    """True when the core of e reads table t (loader or query found by tools/cpp_columns)."""
    if (e, t) not in _TABLE_READ:
        try:
            named = any(t in q["tables"] for q in C.queries(e)) or bool(C.storages(e).get(t))
            # a `FROM %s` loader (LootStore...) reads t only if the core names the table somewhere ("t" literal)
            lit = any(f'"{t}"' in text for text in C._nocomment(e).values())
            _TABLE_READ[(e, t)] = named or (bool(C.table_reads(e, t)) and lit)
        except Exception:
            _TABLE_READ[(e, t)] = True
    return _TABLE_READ[(e, t)]


def _is_bool_check(expr: str | None) -> bool:
    return bool(expr) and re.fullmatch(r"\w+ IN \(0, 1\)", expr) is not None


def _poi(v):
    return v if v >= 16 else 0 if v == 15 else v + 1


def transform_image(tr, tg: str, tc: Col, d: Dom, e: str):
    """Image of the source domain d in the target column tg through the transform (None: target not fed)."""
    if tr is None or (tr.targets and tg not in tr.targets):
        return d
    k = tr.kind
    nul = d.null
    if k == "sign_split":
        if _is_bool_check(tc.check):
            return Dom("int", 0, 1, null=False)
        if d.kind == "float":
            return Dom("float", 0.0, d.hi, null=nul)
        name = tg.split(".")[1]
        if name in ("min_count",):
            return Dom("int", 0, max(d.hi, 0), null=nul)
        if name in ("loot_reference_id", "gameobject_id"):
            return Dom("int", 0, max(-d.lo, 0), null=nul)
        return Dom("int", 0, max(-d.lo, d.hi), null=nul)
    if k == "x100":
        return d if e == "w" else Dom("int", d.lo * 100, d.hi * 100, null=nul)
    if k == "bool":
        return Dom("int", 0, 1, null=False)
    if k == "poi_icon":
        if e == "w":
            return d
        vals = [_poi(v) for v in range(max(d.lo, 0), min(d.hi, 16) + 1)]
        return Dom("int", min(vals + [d.hi]), max(vals + [d.hi]), null=nul)
    if k == "anim_progress":
        if e == "w":
            return d
        return Dom("int", 0, max(255, d.hi + 155 if d.hi > 100 else 255), null=nul)
    if k in ("equipment_mode", "action_attack"):
        return ("enum", {"equipment_mode": ("inherit", "none", "set"), "action_attack": ("spell", "attack")}[k])
    if k == "split_u64":
        return Dom("int", 0, (1 << 32) - 1, null=nul)       # one 32-bit word of the 64-bit mask per column
    if k == "id_list":
        return d                       # one row per id: targets are FK columns (checked through the key)
    if k == "ms_real":
        return Dom("float", -F32_MAX, F32_MAX, null=nul)
    if k == "enum_str":
        return ("enum", tuple(tr.note.split()))
    raise ValueError(f"unknown transform {k}")


def section_domains(rep: Report, ddl: dict[str, Table], cov: list[dict], types) -> None:
    S = "domains"
    st = rep.stats[S]
    for row in cov:
        if row["status"] != "kept":
            continue
        t, c = row["source_table"], row["source_column"]
        tr = CAP.TRANSFORMS.get((t, c))
        tgts = [x.strip() for x in row["target_or_reason"].split(",") if "." in x]
        for e in row["presence_vtw"].replace("-", ""):
            ty = types.get((e, t, c))
            if ty is None:
                rep.error(S, "source column without MySQL type", f"{e} {t}.{c}")
                continue
            d = mysql_domain(ty[0], ty[1])
            if not _table_read(e, t):
                st["  table not read by the core of the expansion"] += 1
                continue
            kinds = _read_kinds(e, t, c)
            if (t, c) in CAP.DECIDED_NARROW:
                st["  narrowed by a decided user decision (guarded)"] += 1
                continue
            nar = CAP.READ_NARROW.get((t, c))
            if nar and e in nar.exps:
                d = Dom("int", 0, 1, null=d.null) if nar.kind == "nonzero" else Dom("int", max(d.lo, nar.lo), min(d.hi, nar.hi), null=d.null)
                st["  narrowed by the core (pinned)"] += 1
            elif kinds == {"bool"} and d.kind == "int":
                d = Dom("int", 0, 1, null=d.null)          # the core reads x > 0 (Field::GetBool, pinned)
            for tg in tgts:
                tt, _, tcn = tg.partition(".")
                tc = ddl.get(tt) and ddl[tt].cols.get(tcn)
                if not tc:
                    rep.error(S, "cmdb column missing", f"{t}.{c} -> {tg}")
                    continue
                st["mappings"] += 1
                if tg in CAP.POSITION_TARGETS:
                    st["  position of the source column"] += 1
                    continue
                if tc.fk:
                    rt, rc = tc.fk
                    ref = ddl[rt].cols[rc]
                    if ref.typ != tc.typ:
                        rep.error(S, "FK column type differs from its key (MariaDB refuses it)",
                                  f"{tg} {tc.typ} -> {rt}.{rc} {ref.typ}")
                    st["  FK (domain of the key)"] += 1
                    continue
                img = transform_image(tr, tg, tc, d, e)
                if isinstance(img, tuple):                     # enumerated text image
                    bad = [v for v in img[1] if tc.check and check_violations(tcn, tc.check, [v])]
                    why = fits_type(Dom("str", chars=max(map(len, img[1]))), tc.typ)
                    if bad or why:
                        rep.error(S, "transform image outside the cmdb column", f"{e} {t}.{c} -> {tg}: {bad or why}")
                    st["  enumerated"] += 1
                    continue
                why = fits_type(img, tc.typ)
                if why:
                    rep.error(S, "type too small", f"{e} {t}.{c} {ty[0]} -> {tg} {tc.typ}: {why}")
                    continue
                if tc.check:
                    if img.kind == "str":
                        rep.error(S, "CHECK on text narrower than the source", f"{e} {t}.{c} {ty[0]} -> {tg} CHECK ({tc.check})")
                        continue
                    bad = check_violations(tcn, tc.check, check_points(img, tc.check))
                    if bad:
                        rep.error(S, "CHECK narrower than the source", f"{e} {t}.{c} {ty[0]} {img.show()} -> {tg} "
                                                                      f"CHECK ({tc.check}) rejects {bad[:4]}")
                        continue
                    st["  CHECK covers the domain"] += 1
                if img.null and tc.notnull:
                    st["  NULL read as default (Field.h)"] += 1
                st["  fits"] += 1
    # multi-column CHECKs: each must be declared (it encodes a transform, never a restriction)
    for t in ddl.values():
        if t.name.endswith("_override") and t.name[:-9] in ddl:      # Pattern A override (generated)
            continue
        for ck in t.checks:
            st["table CHECKs"] += 1
            if (t.name, ck) not in CAP.TABLE_CHECKS:
                rep.error(S, "multi-column CHECK without justification", f"{t.name}: CHECK ({ck})")
    for (t, ck) in CAP.TABLE_CHECKS:
        if t not in ddl or ck not in ddl[t].checks:
            rep.error(S, "declared multi-column CHECK not in the DDL", f"{t}: {ck}")
    # FK portability on every table (overrides included): same type on both sides
    for t in ddl.values():
        for c in t.cols.values():
            if c.fk and c.fk[0] in ddl and ddl[c.fk[0]].cols[c.fk[1]].typ != c.typ:
                rep.error(S, "FK column type differs from its key (MariaDB refuses it)",
                          f"{t.name}.{c.name} {c.typ} -> {c.fk[0]}.{c.fk[1]} {ddl[c.fk[0]].cols[c.fk[1]].typ}")
    for pin in CAP.NULL_READ + CAP.LOCALE_PINS + tuple(p for n in CAP.READ_NARROW.values() for p in n.pins):
        bad = check_pin(pin)
        if bad:
            rep.error(S, "NULL-read proof no longer holds", bad)


# =========================================================================== [3] flags

def client_visible(d) -> bool:
    c = d.client.lower()
    return not (c.startswith(("server only", "none", "spell.dbc", "t/w: spell.dbc")) or "client reads its own dbc" in c)


def section_flags(rep: Report, types) -> None:
    S = "flags"
    st = rep.stats[S]
    for claims in (CAPF.READ_WIDTH, CAPF.NEUTRALIZED):
        for k, cl in claims.items():
            if k[0] not in REGISTRY:
                rep.error(S, "claim on an unknown flag domain", str(k))
            for pin in cl.pins:
                bad = check_pin(pin)
                if bad:
                    rep.error(S, "pinned proof no longer holds", f"{k}: {bad}")
    for name, d in REGISTRY.items():
        vis = client_visible(d)
        st["domains"] += 1
        st["  reaching the client"] += vis
        for e, fields in d.fields.items():
            for col, f in fields.items():
                ty = types.get((e, f.table.replace("spell.", ""), f.column))
                if ty is None:
                    rep.error(S, "legacy field without MySQL type", f"{name} {e} {f.table}.{f.column}")
                    continue
                dom = mysql_domain(ty[0], ty[1])
                if f.kind in ("enum", "enum0"):
                    named = [b for (ee, cc, b), fl in d.legacy_map.items() if ee == e and cc == col]
                    for b in named:
                        fl = d.legacy_map[(e, col, b)]
                        if fl.status_in(e) not in STORED and fl.status_in(e) != "deprecated_noop":
                            rep.error(S, "named value not representable", f"{name} {e} {col} = {b} ({fl.name}, {fl.status_in(e)})")
                    st["enum fields"] += 1
                    if vis:
                        rep.note(S, f"{name} {e}: enum field reaching the client; values without a registry line "
                                    f"({dom.show()}) are not representable (one semantic bit per value)")
                    continue
                if f.kind == "bool":
                    continue
                width = WIDTH[re.match(r"\w+", ty[0]).group()] if dom.kind == "int" else 0
                mask = f.mask if f.mask is not None else (1 << width) - 1
                rw = CAPF.READ_WIDTH.get((name, e, col))
                if rw:
                    mask &= rw.mask
                    st["  fields read on fewer bits (pinned)"] += 1
                neut = CAPF.NEUTRALIZED.get((name, e, col))
                st["bit fields"] += 1
                for b in range(width):
                    if not mask >> b & 1:
                        continue
                    fl = d.legacy_map.get((e, col, b))
                    status = fl.status_in(e) if fl else None
                    st["bits"] += 1
                    if status in STORED:
                        st["  stored"] += 1
                        continue
                    if neut and neut.mask >> b & 1 and status in ("derived", "reserved", "deprecated_noop", None):
                        st["  cleared by the core at load (pinned)"] += 1
                        continue
                    if status == "deprecated_noop" and not vis:
                        st["  no reader (server only)"] += 1
                        continue
                    if status is None and not vis:
                        st["  unnamed (server only)"] += 1
                        continue
                    what = "bit reaching the client" if vis else "bit named by the core"
                    rep.error(S, f"{what} not representable ({status or 'no registry line'})",
                              f"{name} {e} {col} bit {b}" + (f" ({fl.name})" if fl else ""))


# =========================================================================== [4] rules

def section_full_cls(rep: Report, db_path: Path, ddl: dict[str, Table] | None = None, types=None) -> None:
    """D41 guard (full CLS, D7), completed by D42 / D44: the pre-CLS fallback of Creature::SelectLevel is reached only
    with an explicit creature_cls_override covering every group it takes from the old columns. For each expansion and
    creature: the 4 selector multipliers >= 0; a creature_classlevelstats row of its class at every level of
    [min_level, max_level]; the EXACT availability of its core (tools/cls: expansion column, MAX_EXPANSION, class,
    BaseHealth / BaseDamage of that column, level clamps): a creature whose source still selects the fallback
    (tools/cls.source_fallback) FAILS unless an override sets every column of those groups (R-CLS-FALLBACK-KEPT);
    the projection to the old core (tools/cls.project) is the identity without override, and switches exactly the
    groups of the source fallback plus those of tools/cls.FALLBACK with one. Also: the C++ lines tools/cls.py
    transcribes (pinned), the archives isolated (no FK into a `legacy_` table), and the domain of each archived old
    column within its override column."""
    import cls as CLS
    from cmdb_read import CmdbReader
    S = "full_cls"
    st = rep.stats.setdefault(S, Counter())
    for e, path, line, text in CLS.PINS:
        bad = check_pin(CAP.Pin(e, path, line, text))
        if bad:
            rep.error(S, "C++ line transcribed by tools/cls.py changed", bad)
        else:
            st["C++ lines of the emulation (pinned)"] += 1
    kept = []
    with CmdbReader(str(db_path)) as db:
        for e in ("v", "t", "w"):
            table = CLS.ClsTable(e, db.rows("creature_classlevelstats", e))
            cls = set(table.raw)
            overrides = db.keyed("creature_cls_override", e, ("creature_id",))
            for r in db.rows("creature_template", e):
                st["creatures (per expansion)"] += 1
                neg = [m for m in ("health_multiplier", "power_multiplier", "damage_multiplier", "armor_multiplier")
                       if r[m] is None or r[m] < 0]
                if neg:
                    rep.error(S, "multiplier selects the pre-CLS fallback", f"{e} creature {r['entry']}: {neg}")
                lo, hi = sorted((r["min_level"], r["max_level"]))
                missing = [lv for lv in range(lo, hi + 1) if (r["unit_class"], lv) not in cls]
                if missing:
                    rep.error(S, "no CLS row (pre-CLS fallback)",
                              f"{e} creature {r['entry']} class {r['unit_class']} levels {missing[:5]}")
                    continue
                st["  every level covered by CLS"] += 1
                info = CLS.load_fix(e, CLS.info_from_cmdb(e, r), table)
                ov = overrides.get((r["entry"],))
                src = CLS.source_fallback(e, info, table)
                if src:
                    lacking = sorted(src - CLS.covered(ov))
                    if lacking:
                        rep.error(S, "fallback reached without an override covering its groups (exact CLS availability)",
                                  f"{e} creature {r['entry']} expansion {info['Expansion']}: groups {lacking}")
                        continue
                    kept.append(f"{e} {r['entry']}")
                    st["  source fallback kept by an override (R-CLS-FALLBACK-KEPT)"] += 1
                else:
                    st["  exact CLS availability"] += 1
                p = CLS.project(e, info, table, ov, check=False)
                if ov is None:
                    if p.groups or any(p.columns[k] != info[k] for k in CLS.SELECTORS):
                        rep.error(S, "projection reaches the fallback without override", f"{e} creature {r['entry']}")
                    continue
                st["  overrides"] += 1
                want = set()
                for k, v in ov.items():
                    if k in CLS.OVERRIDE and v is not None:
                        want.update(CLS.FALLBACK[e][CLS.OVERRIDE[k][0]][2])
                sel = {CLS.FALLBACK[e][g][0] for g in want - src}
                if p.groups != frozenset(want | src) or {k for k in CLS.SELECTORS if p.columns[k] < 0} != sel:
                    rep.error(S, "override projected to other groups than the core's fallback",
                              f"{e} creature {r['entry']}: {sorted(p.groups)} vs {sorted(want | src)}")
    if kept:
        rep.note(S, f"{len(kept)} creatures whose source selects the old fallback, kept by creature_cls_override "
                    f"(R-CLS-FALLBACK-KEPT, D44): {', '.join(kept)}")
    if ddl is not None:
        for tname, tb in ddl.items():
            for col in tb.cols.values():
                if col.fk and col.fk[0].startswith(CAP.ARCHIVE_PREFIX) and not tname.startswith(CAP.ARCHIVE_PREFIX):
                    rep.error(S, "archive referenced by the format (FK into a legacy_ table)", f"{tname}.{col.name}")
        cap = ddl.get(CAP.CAPABILITY_TABLE)
        for (t, c), arc in CAP.ARCHIVED_READS.items():
            for o in arc.override:
                oc = cap.cols.get(o) if cap else None
                if oc is None:
                    rep.error(S, "override column of an archived read missing", f"{t}.{c} -> {o}")
                    continue
                for e in EXPS:
                    ty = (types or {}).get((e, t, c))
                    if ty is None:
                        continue
                    d = mysql_domain(ty[0], False)
                    why = fits_type(d, oc.typ) or (
                        oc.check and check_violations(o, oc.check, check_points(d, oc.check)) and f"CHECK {oc.check}")
                    if why:
                        rep.error(S, "old column domain not expressible by its override column", f"{e} {t}.{c} -> {o}: {why}")
                    else:
                        st["old column domains within the override columns"] += 1


def section_rules(rep: Report, declared: dict[str, str], applied: dict[str, Counter]) -> None:
    S = "rules"
    st = rep.stats[S]
    for r in declared:
        s = CAP.RULES.get(r)
        if s is None:
            rep.error(S, "rule without capability status", f"{r} ({sum(applied.get(r, Counter()).values())} applications)")
            continue
        if s.status not in ("bijective", "no_effect", "excluded"):
            rep.error(S, "rule neither bijective nor proven without effect", f"{r}: {s.status}")
            continue
        st[s.status] += 1
        for pin in s.pins:
            bad = check_pin(pin)
            if bad:
                rep.error(S, "pinned proof no longer holds", f"{r}: {bad}")
        for e, name in s.uses:
            pinned = {(p.path, p.line) for p in s.pins if p.exp == e}
            for p, n, ln in name_lines(e, name):
                rel = _rel(e, p)
                rel = rel[5:] if rel.startswith("game/") else rel
                if (rel, n) not in pinned and not rel.endswith("DBCStructure.h") and "SQLStorages" not in rel:
                    rep.error(S, "use of the value not covered by the proof", f"{r}: {e} {rel}:{n}: {ln[:100]}")
        proof = PROOFS.get(r)
        if proof:
            for bad in proof():
                rep.error(S, "bijection fails on the source domain", f"{r}: {bad}")
        for pin in CAP.DETAIL_PINS.get(r, ()):
            bad = check_pin(pin)
            if bad:
                rep.error(S, "pinned proof no longer holds", f"{r}: {bad}")
        if s.status in ("bijective", "excluded"):
            continue
        details = CAP.DETAILS.get(r, ())
        for (e, d), n in sorted(applied.get(r, Counter()).items()):
            st["  applied details (non bijective)"] += 1
            hit = next((why for rx, why in details if re.search(rx, d)), None)
            if hit is None:
                rep.error(S, "application of a non-bijective rule without a proof for this detail", f"{r} {e} {d!r} ({n})")
            elif hit == "auto:unread":
                for t in [x.strip() for x in d.split("+")]:
                    if _table_read(e, t):
                        rep.error(S, "R-UNREAD on a table the core of the expansion reads", f"{e} {t}")
    for r in CAP.RULES:
        if r not in declared:
            rep.error(S, "status of a rule the generator no longer declares", r)
    for r in applied:
        if r not in declared:
            rep.error(S, "applied rule not declared in generator/rules.py", r)


# Bijections proven on the whole source domain (exhaustive when the domain is small, structural otherwise).
def _prove_poi():
    for x in range(0, 1 << 16):
        y = _poi(x)
        back = y if y >= 16 else 15 if y == 0 else y - 1
        if back != x:
            yield f"{x} -> {y} -> {back}"
            return


def _prove_anim():
    seen = {}
    for p in range(256):                                   # tinyint unsigned
        q = (p * 255 * 2 + 100) // 200 if p <= 100 else p + 155
        back = (q * 200 + 255) // 510 if q <= 255 else q - 155
        if back != p or q in seen:
            yield f"{p} -> {q} -> {back}"
            return
        seen[q] = p


def _prove_x100():
    lo, hi = -(1 << 23), (1 << 23) - 1                    # mediumint (v/t RewRepValue)
    for x in (lo, hi, -1, 0, 1, *range(lo, hi, 7919)):
        if (x * 100) // 100 != x or not CAP.INT32[0] <= x * 100 <= CAP.INT32[1]:
            yield f"{x} x 100 does not fit or does not return"
            return


def _prove_autoclose():
    """1/65536 s -> ms as an IEEE double: raw * 1000 / 65536 is exact (|raw| * 1000 < 2^53, division by 2^16), and
    ms * 65536 / 1000 gives raw back exactly (the true quotient is the integer raw, correctly rounded)."""
    lo, hi = -(1 << 31), (1 << 32) - 1                    # int / int unsigned data slots
    import random
    rnd = random.Random(34)
    pts = [lo, hi, -1, 0, 1, 2, 3, 65535, 65536, 65537, 179688] + [rnd.randint(lo, hi) for _ in range(200000)]
    from fractions import Fraction
    for raw in pts:
        ms = raw * 1000 / 65536
        if Fraction(ms) != Fraction(raw * 1000, 65536) or ms * 65536 / 1000 != raw:
            yield f"{raw} -> {ms!r} ms not exact"
            return


def _prove_sign():
    for lo, hi in ((-(1 << 23), (1 << 23) - 1), (-(1 << 31), (1 << 31) - 1)):
        for x in (lo, hi, -1, 0, 1):
            a, neg = abs(x), x < 0
            if (-a if neg else a) != x:
                yield f"{x} -> ({a}, {neg})"


def _prove_bool():
    for x in range(-128, 256):                             # tinyint / tinyint unsigned read with GetBool (x > 0)
        y = 1 if x > 0 else 0
        if (y > 0) != (x > 0):
            yield f"{x} -> {y}"
            return


def _prove_cls_fallback_kept(db_path: Path = ROOT / "out/cmdb.sqlite"):
    """R-CLS-FALLBACK-KEPT is bijective: for every creature whose source selects the pre-CLS fallback, the override
    projected to its core (tools/cls.project, from cmdb alone) gives back exactly the source old columns (the archive
    legacy_creature_stats, compared here only) and selectors, and the core gives the same stats at every level."""
    import cls as CLS
    from cmdb_read import CmdbReader
    bad = []
    with CmdbReader(str(db_path)) as db:
        for e in ("v", "t", "w"):
            table = CLS.ClsTable(e, db.rows("creature_classlevelstats", e))
            ct = db.keyed("creature_template", e, ("entry",))
            arc = db.keyed("legacy_creature_stats", e, ("creature_id",))
            for (k,), ov in db.keyed("creature_cls_override", e, ("creature_id",)).items():
                info = CLS.load_fix(e, CLS.info_from_cmdb(e, ct[(k,)]), table)
                if not CLS.source_fallback(e, info, table):
                    continue                              # a correction, not a kept fallback
                old = CLS.legacy_from_archive(arc.get((k,)))
                p = CLS.project(e, info, table, ov, check=False)
                diff = [c for c in CLS.LEGACY if p.columns[c] != old[c]] + [
                    c for c in CLS.SELECTORS if p.columns[c] != info[c]]
                lv_bad = [lv for lv in range(info["MinLevel"], info["MaxLevel"] + 1)
                          if CLS.old_core_stats(e, info, table, p.columns, lv) != CLS.stats(e, info, table, lv, old)]
                if diff or lv_bad:
                    bad.append(f"{e} creature {k}: columns {diff[:4]} levels {lv_bad[:3]}")
    return bad


PROOFS = {"R-CLS-FALLBACK-KEPT": _prove_cls_fallback_kept, "R-POI-ICON": _prove_poi, "R-ANIMPROGRESS": _prove_anim, "R-REP-X100": _prove_x100,
          "R-AUTOCLOSE": _prove_autoclose, "R-SIGN": _prove_sign, "R-BOOL": _prove_bool}


# =========================================================================== [5] references to re-allocated tables

def reallocated_uses(e: str, t: str, c: str) -> set[str]:
    """Re-allocated cmdb tables (schema/capability.REALLOCATED) the core of e looks the column up in: the column's C++ name
    is the last identifier of the first argument of the lookup."""
    out = set()
    try:
        rs = C.table_reads(e, t).get(c, ())
    except Exception:
        return out
    for rd in rs:
        for p, n, ln, leaf in C._use_lines(e, rd):
            for table, rx in CAP.REALLOCATED.items():
                for m in re.finditer(r"(?:\b|\.|->)(?:" + rx + r")\s*\(\s*([^,;)]*)", ln):
                    arg = re.sub(r"\[[^\]]*\]", "", m.group(1)).strip()
                    if re.search(r"(?:^|[.>\s(])" + re.escape(leaf) + r"$", arg):
                        out.add(table)
    return out


def section_refs(rep: Report, ddl: dict[str, Table], cov: list[dict]) -> None:
    S = "refs"
    st = rep.stats[S]
    for k, (table, when, proof) in CAP.LOGICAL_REFS.items():
        if not _ddl_has(ddl, k) or table not in ddl:
            rep.error(S, "declared polymorphic reference names a missing column or table", k)
    for row in cov:
        if row["status"] != "kept":
            continue
        t, c = row["source_table"], row["source_column"]
        tgts = [x.strip() for x in row["target_or_reason"].split(",") if "." in x]
        found = set()
        for e in row["presence_vtw"].replace("-", ""):
            found |= reallocated_uses(e, t, c)
        for table in sorted(found):
            st["source columns used as ids of a re-allocated table"] += 1
            ok = False
            for tg in tgts:
                tt, _, tcn = tg.partition(".")
                col = ddl.get(tt) and ddl[tt].cols.get(tcn)
                if col and col.fk and col.fk[0] == table:
                    ok = True
                elif tg in CAP.LOGICAL_REFS and CAP.LOGICAL_REFS[tg][0] == table:
                    ok = True
            if ok:
                st["  declared (FK or polymorphic)"] += 1
            else:
                rep.error(S, "column used by a core as an id of a re-allocated table, not declared as a reference "
                             "(the raw legacy id designates another row in cmdb)", f"{t}.{c} -> {tgts} uses {table}")
    for t in ddl.values():
        for c in t.cols.values():
            if c.fk and c.fk[0] in CAP.REALLOCATED and not (t.name.endswith("_override") and t.name[:-9] in ddl):
                st["cmdb FK columns to re-allocated tables (value_check: compared by content)"] += 1


def section_unread(rep: Report, cov: list[dict], tables_of: dict[str, set[str]]) -> None:
    """D71: the source tables a core never reads (CAP.UNREAD_TABLES), proven both ways. A declared table is in the
    source of its expansion and named nowhere in the code of that core (comments stripped, whole word) but at its pinned
    mentions (CAP.UNREAD_MENTIONS); a source table that feeds cmdb and that the reader of the C++ finds unread is
    declared, or read by a query built at run time whose lines are pinned (CAP.READ_DYNAMIC)."""
    S = "reads"
    st = rep.stats[S]
    for t, exps in sorted(CAP.UNREAD_TABLES.items()):
        for e in exps:
            if t not in tables_of[e]:
                rep.error(S, "table declared unread is not in the source of the expansion", f"{e} {t}")
                continue
            pins = CAP.UNREAD_MENTIONS.get((t, e), ())
            allowed = {(f"game/{q.path}", q.line) for q in pins}
            for q in pins:
                why = check_pin(q)
                if why:
                    rep.error(S, "pinned mention of an unread table moved", why)
            word = re.compile(rf"\b{re.escape(t)}\b")
            named = [f"{f}:{C._line(text, m.start())}" for f, text in C._nocomment(e).items()
                     for m in word.finditer(text) if (f, C._line(text, m.start())) not in allowed]
            if named:
                rep.error(S, "table declared unread is named by its core", f"{e} {t}: {named[:3]}")
            else:
                st["  tables never read by the core of an expansion (declared, never named)"] += 1
    fed = {r["source_table"] for r in cov if r["status"] in ("kept", "flag")}
    for e in EXPS:
        for t in sorted(fed & tables_of[e]):
            if _table_read(e, t) or e in CAP.UNREAD_TABLES.get(t, ""):
                continue
            pins = CAP.READ_DYNAMIC.get((t, e))
            if not pins:
                rep.error(S, "source table unread by the core but not declared (schema/capability.UNREAD_TABLES)",
                          f"{e} {t}")
                continue
            bad = [why for q in pins if (why := check_pin(q))]
            if bad:
                rep.error(S, "query built at run time no longer pinned", f"{e} {t}: {bad[:2]}")
            else:
                st["  read by a query built at run time (pinned)"] += 1


# =========================================================================== main

def run(only=SECTIONS, verbose=False, ddl_text: str | None = None, coverage: list[dict] | None = None,
        declared: dict | None = None) -> Report:
    rep = Report(verbose)
    ddl = parse_ddl(ddl_text if ddl_text is not None else DDL.read_text(encoding="utf-8"))
    cov = coverage if coverage is not None else load_coverage()
    types = source_types() if {"domains", "flags", "full_cls"} & set(only) else {}
    if "reads" in only:
        tables_of = source_tables()
        section_reads(rep, ddl, cov, tables_of)
        section_unread(rep, cov, tables_of)
    if "domains" in only:
        section_domains(rep, ddl, cov, types)
    if "flags" in only:
        section_flags(rep, types)
    if "refs" in only:
        section_refs(rep, ddl, cov)
    if "rules" in only:
        section_rules(rep, declared if declared is not None else declared_rules(), applied_rules())
    if "full_cls" in only:
        section_full_cls(rep, ROOT / "out/cmdb.sqlite", ddl, types)
    for d, guard in CAP.DECISION_GUARDS.items():
        if guard not in SECTIONS:
            rep.error("reads", "decided user decision without its guard section", f"{d} -> {guard}")
    return rep


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", default=",".join(SECTIONS))
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args()
    only = tuple(s.strip() for s in args.only.split(",") if s.strip())
    rep = run(only, args.verbose)
    for s in only:
        rep.print_section(s)
    n = sum(len(rep.errors[s]) for s in only)
    print(("OK" if not n else "FAIL") + f"  capability: {n} losses ({', '.join(f'{s} {len(rep.errors[s])}' for s in only)})")
    return 1 if n else 0


if __name__ == "__main__":
    sys.exit(main())
