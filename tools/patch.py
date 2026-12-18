"""Diffs between two states of cmdb (D66): what a server downloads instead of the whole base.

    python3 -I tools/patch.py make FROM.sqlite TO.sqlite --out DIR [--stem S] [--dialect sqlite mariadb mysql postgresql]
    python3 -I tools/patch.py prove FROM.sqlite TO.sqlite FILE.sql[.gz] ...

make writes <stem>-<dialect>.sql for each dialect (default: the four; default stem <to>-from-<from>, the names of
schema/version.py, e.g. cmdb-02.00-from-01.00, cmdb-02.00-2653.0003-from-02.00-2653.0002). Applied to a base whose content is FROM, a file
gives TO cell for cell, meta_release included. The diff is computed between the two bases (never from the SQL of an
update). Two bases whose schemas differ have no diff: make stops, and a server takes the full base.

A diff file, in this order:
    header        `-- cmdb diff (format 1): <dialect>`, `-- from: <name> content_sha256 <sha>`, `-- to: ...`,
                  the counts, how to apply it
    session       SQLite: PRAGMA foreign_keys = ON. MariaDB / MySQL: character set and collation of the generated
                  dialect, strict sql_mode, unique, CHECK and foreign key checks on. PostgreSQL: client encoding,
                  standard strings. Then BEGIN (START TRANSACTION): the whole file is one transaction.
    guard         INSERT INTO meta_release ... SELECT 2, ... WHERE NOT EXISTS (a meta_release row holding the origin's
                  content_sha256): on any other base it inserts release_id = 2, refused by CHECK (release_id = 1), and
                  the file stops before any change (the mariadb / mysql client stops by itself; sqlite3 needs -bail;
                  psql: ON_ERROR_STOP=1, and an aborted transaction never commits anyway).
    changes       one statement per row, by primary key: DELETE, UPDATE (the changed columns only), INSERT (every column)
    meta_release  the row of the target replaces the row of the origin
    COMMIT
A diff between bases with the same content holds the guard and meta_release only.

Order: DELETE (children first), UPDATE, INSERT (parents first), as far as the constraints allow; the constraints are
checked one row at a time (as InnoDB does: immediately, not at the end of the statement), and they move a statement
when they need it: a row is inserted before the rows that reference it, a kept row stops referencing a row before
that row is deleted (an UPDATE before a DELETE, an INSERT before that UPDATE when the new reference is a new row), a
UNIQUE value is freed before another row takes it. Rows in a cycle (rows that reference each other; a row that
references itself, which InnoDB cannot delete in one statement) go through a nullable foreign key column: NULL first,
the value set by a second UPDATE once the row it references exists (before a DELETE: an UPDATE to NULL). A cycle
without such a column (two rows swapping UNIQUE values) cannot be ordered: make stops. Foreign key checks are never
disabled.

Values: integers as they are; text quoted like the release files (tools/export_sql.py: MariaDB / MySQL with backslash
escapes, PostgreSQL and SQLite with standard strings, quotes doubled, line breaks kept). Doubles (D30, D47): MariaDB,
MySQL and PostgreSQL read the shortest decimal back to the same double, so it is written as such; SQLite does not
(D64: `3.60524` gives 3.6052400000000002), so the SQLite file writes an integer-valued double below 2^53 as an integer
(the REAL affinity of the column converts it exactly) and any other double as an exact product or quotient by powers
of two, `CAST(<odd integer> AS REAL) / 1099511627776`: every step is exact in IEEE arithmetic. Tables without a
primary key are compared as multisets of rows: a row whose number of copies drops is deleted (every copy, WHERE on
every column, `IS NULL` for NULL) then inserted again as many times as the target holds it.

prove: each file applied to a copy of FROM must give TO: the same content_sha256 (tools/release.py) and the same cells
(the tables the file touches compared both ways, meta_release included; every table's row count). The SQLite file is
executed by SQLite itself, statement by statement. The MariaDB, MySQL and PostgreSQL files are read by a parser of their
own (tokens, MariaDB / MySQL backslash escapes or PostgreSQL standard strings, numbers read as the servers read them),
independent of the writer, then applied to an in-memory copy with bound values. Both check: the header (origin and
target fingerprints), the session (foreign key checks on), one transaction, the guard first (and that it stops a base
that is not the origin), one row per statement (UPDATE and DELETE by primary key change exactly one row), every value
of the type of its column, no statement on meta_release besides the guard and the final row, foreign keys and UNIQUE
checked after every statement, and (MariaDB, MySQL) no INSERT or DELETE of a row that references itself.
Counter-proof: tests/test_patch.py.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import graphlib
import gzip
import heapq
import math
import multiprocessing
import re
import sqlite3
import sys
import time
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "schema")]
import dump_check  # noqa: E402  (string literals read back, cells compared bit for bit)
import export_sql  # noqa: E402  (value literals of the server dialects)
import release  # noqa: E402  (content_sha256)
import version as VER  # noqa: E402  (names of the states)

DIFF_FORMAT = 1
DIALECTS = ("sqlite",) + export_sql.DIALECTS
SKIP = {"meta_release"}                 # replaced whole at the end of the file
HEADER = re.compile(r"^-- cmdb diff \(format (\d+)\): (\w+)\.")
STATE_LINE = re.compile(r"^-- (from|to): +(\S+) +content_sha256 ([0-9a-f]{64})$", re.M)
GUARD_COLS = "release_id, version_major, version_minor, channel, title, pending_updates"
APPLY = {
    "sqlite": "sqlite3 -bail cmdb.sqlite < FILE   (a core applies it itself, see its update client)",
    "mariadb": "mariadb cmdb < FILE                (or: gunzip -c FILE.gz | mariadb cmdb)",
    "mysql": "mysql cmdb < FILE                  (or: gunzip -c FILE.gz | mysql cmdb)",
    "postgresql": "psql -d cmdb -v ON_ERROR_STOP=1 -f FILE   (or: gunzip -c FILE.gz | psql -d cmdb -v ON_ERROR_STOP=1)",
}


class DiffError(Exception):
    """Two bases that have no diff: different schemas, or changes that cannot be ordered."""


# ================================================================== states

def make_state(channel: str, ss: int, rr: int, week: int | None, updates: int, sha: str | None) -> dict:
    """A state as manifests and diff headers describe it (D67): its name (schema/version.py), its numbers, its
    channel and its content fingerprint."""
    parts = VER.channel_parts(channel, ss, rr, week, updates)
    return {"name": VER.name(*parts), "channel": channel, "version_major": ss, "version_minor": rr,
            "prerelease_week": parts[2], "pending_updates": parts[3] or 0, "content_sha256": sha}


def state(conn: sqlite3.Connection) -> dict:
    """The state of a base, read from meta_release (the fingerprint computed, never trusted)."""
    row = conn.execute("SELECT channel, version_major, version_minor, prerelease_week, pending_updates, content_sha256 "
                       "FROM meta_release").fetchall()
    if len(row) != 1:
        raise DiffError(f"meta_release must hold one row, not {len(row)}")
    channel, major, minor, week, pending, stored = row[0]
    sha = release.content_sha256(conn)
    if stored and stored != sha:
        raise DiffError(f"meta_release.content_sha256 {stored} but the content is {sha}: base changed after its release")
    return make_state(channel, major, minor, week, pending, sha)


def _uri(path: Path) -> str:
    return Path(path).resolve().as_uri() + "?mode=ro"


def base_state(path: Path) -> dict:
    conn = sqlite3.connect(_uri(path), uri=True)
    try:
        return state(conn)
    finally:
        conn.close()


def diff_stem(a: dict, b: dict) -> str:
    """<file name of the target>-from-<short name of the origin>, e.g. cmdb-02.00-2653.0003-from-02.00-2653.0002."""
    def parts(s):
        return VER.channel_parts(s["channel"], s["version_major"], s["version_minor"], s["prerelease_week"],
                                 s["pending_updates"])
    return VER.name(*parts(b), form="file") + "-from-" + VER.name(*parts(a), form="short")


def _parallel(fn, items: list, jobs: int) -> list:
    """fn over items, in forked processes when there are several (the fingerprint is pure Python: one core each)."""
    if jobs < 2 or len(items) < 2 or "fork" not in multiprocessing.get_all_start_methods():
        return [fn(x) for x in items]
    ctx = multiprocessing.get_context("fork")
    with concurrent.futures.ProcessPoolExecutor(min(jobs, len(items)), mp_context=ctx) as pool:
        return list(pool.map(fn, items))


def base_states(src: Path, dst: Path, jobs: int = 2) -> tuple[dict, dict]:
    a, b = _parallel(base_state, [src, dst], jobs)
    return a, b


# ================================================================== schema

@dataclass
class FK:
    cols: tuple[int, ...]       # child columns, in the order of the parent's primary key
    parent: str


@dataclass
class Table:
    name: str
    cols: list[str]
    types: list[str]
    notnull: set[int]
    pk: tuple[int, ...]         # primary key columns, key order; () = no primary key
    fks: list[FK] = field(default_factory=list)
    uniques: list[tuple[int, ...]] = field(default_factory=list)

    @property
    def ident(self) -> tuple[int, ...]:
        """Columns that identify a row: the primary key, or every column (multiset)."""
        return self.pk or tuple(range(len(self.cols)))


def read_schema(conn: sqlite3.Connection, schema: str = "main") -> dict[str, Table]:
    names = [r[0] for r in conn.execute(f"SELECT name FROM {schema}.sqlite_master WHERE type = 'table' "
                                        "AND name NOT LIKE 'sqlite_%' ORDER BY name")]
    tables = {}
    for n in names:
        info = conn.execute(f'PRAGMA {schema}.table_info("{n}")').fetchall()
        cols = [r[1] for r in info]
        tables[n] = Table(n, cols, [r[2].upper() for r in info], {r[0] for r in info if r[3]},
                          tuple(r[0] for r in sorted((r for r in info if r[5]), key=lambda r: r[5])))
    for t in tables.values():
        groups = defaultdict(list)
        for fk in conn.execute(f'PRAGMA {schema}.foreign_key_list("{t.name}")'):
            groups[fk[0]].append(fk)
        for rows in groups.values():
            rows.sort(key=lambda r: r[1])
            parent = tables[rows[0][2]]
            pcols = [parent.cols[i] for i in parent.pk]
            to = [r[4] if r[4] is not None else pcols[k] for k, r in enumerate(rows)]
            if sorted(to) != sorted(pcols):
                raise DiffError(f"{t.name}: foreign key to {parent.name}({', '.join(to)}) is not its primary key")
            by_parent = {c: t.cols.index(r[3]) for c, r in zip(to, rows)}
            t.fks.append(FK(tuple(by_parent[c] for c in pcols), parent.name))
        for idx in conn.execute(f'PRAGMA {schema}.index_list("{t.name}")'):
            if idx[2] and idx[3] != "pk":
                cids = [r[1] for r in conn.execute(f'PRAGMA {schema}.index_info("{idx[1]}")')]
                if any(c < 0 for c in cids):
                    raise DiffError(f"{t.name}: UNIQUE index {idx[1]} on an expression is not supported")
                t.uniques.append(tuple(cids))
    return tables


def parents_first(tables: dict[str, Table]) -> list[str]:
    return list(graphlib.TopologicalSorter(
        {t.name: {fk.parent for fk in t.fks if fk.parent != t.name} for t in tables.values()}).static_order())


# ================================================================== differences

@dataclass
class RowChange:
    t: Table
    ident: tuple                # (table name, key): rows of a multiset share it with their copies
    before: tuple | None
    after: tuple | None
    rank: int


def _sort_key(values: tuple):
    return tuple((0, v) if isinstance(v, (int, float)) else (1, v) if isinstance(v, str) else (-1, 0) for v in values)


def differences(conn: sqlite3.Connection, tables: dict[str, Table]) -> list[RowChange]:
    """Rows that differ between the schemas `a` (origin) and `b` (target) attached to conn."""
    out = []
    for name in sorted(tables):
        if name in SKIP:
            continue
        t = tables[name]
        cols = ", ".join(f'"{c}"' for c in t.cols)
        if t.pk:
            added = conn.execute(f'SELECT {cols} FROM b."{name}" EXCEPT SELECT {cols} FROM a."{name}"').fetchall()
            gone = conn.execute(f'SELECT {cols} FROM a."{name}" EXCEPT SELECT {cols} FROM b."{name}"').fetchall()
            key = lambda r: tuple(r[i] for i in t.pk)  # noqa: E731
            new, old = {key(r): r for r in added}, {key(r): r for r in gone}
            if len(new) != len(added) or len(old) != len(gone):
                raise DiffError(f"{name}: duplicate primary keys")
            for rank, k in enumerate(sorted(new.keys() | old.keys(), key=_sort_key)):
                out.append(RowChange(t, (name, k), old.get(k), new.get(k), rank))
        else:
            q = f'SELECT {cols}, COUNT(*) FROM {{}}."{name}" GROUP BY {cols}'
            ca = {r[:-1]: r[-1] for r in conn.execute(q.format("a"))}
            cb = {r[:-1]: r[-1] for r in conn.execute(q.format("b"))}
            for rank, row in enumerate(sorted(ca.keys() | cb.keys(), key=_sort_key)):
                na, nb = ca.get(row, 0), cb.get(row, 0)
                if nb < na:
                    out.append(RowChange(t, (name, row), row, None, rank))
                    out += [RowChange(t, (name, row), None, row, rank) for _ in range(nb)]
                elif nb > na:
                    out += [RowChange(t, (name, row), None, row, rank) for _ in range(nb - na)]
    return out


# ================================================================== operations and their order

@dataclass(eq=False)
class Op:
    kind: str                   # D delete, N set to NULL before a delete, U update, I insert, F follow-up update
    t: Table
    ident: tuple
    before: tuple | None
    after: tuple | None
    rank: int

    def key(self) -> tuple:
        return self.ident[1] if self.t.pk else ()


def _with_null(row: tuple, cols: set[int]) -> tuple:
    return tuple(None if i in cols else v for i, v in enumerate(row))


def make_ops(changes: list[RowChange], deferred: dict[tuple, set[int]]) -> list[Op]:
    """Operations of the changes; a row with deferred columns writes them NULL first, then (insert, update) its value
    in a follow-up UPDATE, or (delete) is set to NULL before it is deleted."""
    ops = []
    for c in changes:
        d = deferred.get(c.ident, set())
        if c.after is None:
            if d:
                mid = _with_null(c.before, d)
                ops.append(Op("N", c.t, c.ident, c.before, mid, c.rank))
                ops.append(Op("D", c.t, c.ident, mid, None, c.rank))
            else:
                ops.append(Op("D", c.t, c.ident, c.before, None, c.rank))
        elif not d:
            ops.append(Op("I" if c.before is None else "U", c.t, c.ident, c.before, c.after, c.rank))
        else:
            first = _with_null(c.after, d)
            if c.before is None:
                ops.append(Op("I", c.t, c.ident, None, first, c.rank))
            elif first != c.before:
                ops.append(Op("U", c.t, c.ident, c.before, first, c.rank))
            ops.append(Op("F", c.t, c.ident, first if c.before is None or first != c.before else c.before,
                          c.after, c.rank))
    return ops


def _ref(row: tuple | None, cols: tuple[int, ...]) -> tuple | None:
    if row is None:
        return None
    v = tuple(row[i] for i in cols)
    return None if any(x is None for x in v) else v


def graph(ops: list[Op]) -> dict[Op, dict[Op, tuple]]:
    """{op: {prerequisite op: reason}}; reasons: ('chain',), ('take', fk), ('free', fk), ('unique', cols)."""
    pre: dict[Op, dict[Op, tuple]] = {op: {} for op in ops}
    creators, deleters, by_ident = {}, {}, defaultdict(list)
    for op in ops:
        by_ident[op.ident].append(op)
        if op.t.pk and op.kind == "I":
            creators[(op.t.name, op.key())] = op
        if op.t.pk and op.kind == "D":
            deleters[(op.t.name, op.key())] = op
    for seq in by_ident.values():
        for a, b in zip(seq, seq[1:]):
            pre[b][a] = ("chain",)
    freers = defaultdict(list)
    for op in ops:
        for fk in op.t.fks:
            new, old = _ref(op.after, fk.cols), _ref(op.before, fk.cols)
            if new is not None and new != old and (c := creators.get((fk.parent, new))) is not None:
                pre[op].setdefault(c, ("take", fk))
            if old is not None and old != new and (d := deleters.get((fk.parent, old))) is not None:
                pre[d].setdefault(op, ("free", fk))
        for u in op.t.uniques:
            old, new = _ref(op.before, u), _ref(op.after, u)
            if old is not None and old != new:
                freers[(op.t.name, u, old)].append(op)
    for op in ops:
        for u in op.t.uniques:
            old, new = _ref(op.before, u), _ref(op.after, u)
            if new is not None and new != old:
                for f in freers.get((op.t.name, u, new), ()):
                    if f.ident != op.ident:
                        pre[op].setdefault(f, ("unique", u))
    return pre


def _sccs(nodes: list[Op], pre: dict[Op, dict[Op, tuple]]) -> list[list[Op]]:
    """Strongly connected components (iterative Tarjan) of the prerequisite graph restricted to nodes."""
    inside = set(nodes)
    index, low, on, stack, out, counter = {}, {}, set(), [], [], [0]
    for root in nodes:
        if root in index:
            continue
        work = [(root, iter([p for p in pre[root] if p in inside]))]
        index[root] = low[root] = counter[0]
        counter[0] += 1
        stack.append(root)
        on.add(root)
        while work:
            v, it = work[-1]
            for w in it:
                if w not in index:
                    index[w] = low[w] = counter[0]
                    counter[0] += 1
                    stack.append(w)
                    on.add(w)
                    work.append((w, iter([p for p in pre[w] if p in inside])))
                    break
                if w in on:
                    low[v] = min(low[v], index[w])
            else:
                work.pop()
                if work:
                    low[work[-1][0]] = min(low[work[-1][0]], low[v])
                if low[v] == index[v]:
                    comp = []
                    while True:
                        w = stack.pop()
                        on.discard(w)
                        comp.append(w)
                        if w is v:
                            break
                    out.append(comp)
    return out


def ordered(changes: list[RowChange], tables: dict[str, Table]) -> list[Op]:
    """The operations in an order that every constraint accepts row by row (see the module docstring)."""
    topo = parents_first(tables)
    up = {n: i for i, n in enumerate(topo)}
    down = {n: len(topo) - i for i, n in enumerate(topo)}
    phase = {"N": 0, "D": 0, "U": 1, "I": 2, "F": 3}
    deferred: dict[tuple, set[int]] = {}
    for _ in range(20):
        ops = make_ops(changes, deferred)
        pre = graph(ops)
        succ = defaultdict(list)
        for op, ps in pre.items():
            for p in ps:
                succ[p].append(op)
        need = {op: len(ps) for op, ps in pre.items()}
        prio = lambda op: (phase[op.kind], down[op.t.name] if op.kind in "ND" else up[op.t.name],  # noqa: E731
                           op.rank, op.kind != "N")
        heap = [(prio(op), i, op) for i, op in enumerate(ops) if not need[op]]
        heapq.heapify(heap)
        seq = {op: i for i, op in enumerate(ops)}
        out = []
        while heap:
            _, _, op = heapq.heappop(heap)
            out.append(op)
            for s in succ[op]:
                need[s] -= 1
                if not need[s]:
                    heapq.heappush(heap, (prio(s), seq[s], s))
        if len(out) == len(ops):
            return out
        left = [op for op in ops if need[op]]
        grew = False
        for comp in _sccs(left, pre):
            inside = set(comp)
            if len(comp) == 1 and comp[0] not in pre[comp[0]]:
                continue
            for op in comp:
                for p, why in pre[op].items():
                    if p not in inside:
                        continue
                    if why[0] == "take":
                        target = op                 # write NULL first, the reference once the row exists
                    elif why[0] == "free" and p.kind == "D":
                        target = p                  # a deleted child: NULL before its delete
                    else:
                        continue
                    cols = set(why[1].cols)
                    if not target.t.pk or cols & target.t.notnull:
                        continue
                    have = deferred.setdefault(target.ident, set())
                    if not cols <= have:
                        have |= cols
                        grew = True
        if not grew:
            sample = sorted({f"{op.kind} {op.t.name} {op.key()}" for op in left})[:6]
            raise DiffError(f"{len(left)} changes cannot be ordered under the constraints (a cycle without a nullable "
                            f"foreign key column, e.g. rows swapping UNIQUE values): {sample}")
    raise DiffError("changes cannot be ordered: too many cycles")


# ================================================================== writing

def sqlite_double(v) -> str:
    """A double as SQLite evaluates it exactly: SQLite's own decimal-to-double conversion is not correctly rounded."""
    if v is None:
        return "NULL"
    if type(v) is int:
        return str(v)
    if type(v) is not float or not math.isfinite(v):
        raise TypeError(f"{v!r} in a DOUBLE PRECISION column")
    if v.is_integer() and abs(v) < 2 ** 53:
        return str(int(v))                       # REAL affinity: (double) of an int64 below 2^53 is exact
    p, q = v.as_integer_ratio()
    if q == 1:                                   # integer-valued, 2^53 or more: odd part times a power of two
        k = (p & -p).bit_length() - 1
        p >>= k
        op = "*"
    else:
        k = q.bit_length() - 1
        op = "/"
    parts = [f"CAST({p} AS REAL)"]
    while k:
        step = min(k, 62)
        parts.append(str(1 << step))
        k -= step
    return f" {op} ".join(parts)


def formatters(t: Table, dialect: str) -> list:
    kinds = [export_sql._kind(ty) for ty in t.types]
    if dialect == "sqlite":
        return [sqlite_double if k == "double" else export_sql.formatter(k, "postgresql", f"{t.name}.{c}")
                for k, c in zip(kinds, t.cols)]
    return [export_sql.formatter(k, dialect, f"{t.name}.{c}") for k, c in zip(kinds, t.cols)]


def _where(t: Table, row: tuple, fmt: list) -> str:
    return " AND ".join(f"{t.cols[i]} IS NULL" if row[i] is None else f"{t.cols[i]} = {fmt[i](row[i])}"
                        for i in t.ident)


def _changed(a: tuple, b: tuple) -> list[int]:
    return [i for i, (x, y) in enumerate(zip(a, b)) if x != y or type(x) is not type(y)]


def statement(op: Op, fmt: list) -> str:
    t = op.t
    if op.kind == "D":
        return f"DELETE FROM {t.name} WHERE {_where(t, op.before, fmt)};"
    if op.kind == "I":
        return (f"INSERT INTO {t.name} ({', '.join(t.cols)}) VALUES ("
                + ", ".join(f(v) for f, v in zip(fmt, op.after)) + ");")
    sets = ", ".join(f"{t.cols[i]} = {fmt[i](op.after[i])}" for i in _changed(op.before, op.after))
    return f"UPDATE {t.name} SET {sets} WHERE {_where(t, op.before, fmt)};"


def prologue(dialect: str) -> list[str]:
    """Session settings and the start of the transaction, shared by the writer and the reader of the diff files."""
    if dialect == "sqlite":
        return ["PRAGMA foreign_keys = ON;", "BEGIN;"]
    sec = export_sql.ddl_sections(dialect)["session"]
    if dialect == "postgresql":
        return [s + ";" for s in sec] + ["SET standard_conforming_strings = on;", "SET client_min_messages = warning;",
                                         "BEGIN;"]
    return ([s + ";" for s in sec] + [f"SET SESSION sql_mode = '{export_sql.SQL_MODE}';",
                                      "SET SESSION unique_checks = 1;"]
            + (["SET SESSION check_constraint_checks = 1;"] if dialect == "mariadb" else [])
            + ["SET SESSION foreign_key_checks = 1;", "START TRANSACTION;"])


def guard(sha: str) -> str:
    return (f"INSERT INTO meta_release ({GUARD_COLS}) SELECT 2, 1, 0, 'dev', 'not the origin of this diff', 0 "
            f"FROM meta_expansion WHERE expansion_bit = 1 AND NOT EXISTS "
            f"(SELECT 1 FROM meta_release WHERE content_sha256 = '{sha}');")


def make(src: Path, dst: Path, out: Path, stem: str | None = None, dialects=DIALECTS,
         states: tuple[dict, dict] | None = None) -> dict:
    """Write the diff files from src to dst; returns {'from', 'to', 'rows', 'statements', 'files', 'seconds'}.
    states: base_states(src, dst) when already known."""
    t0 = time.time()
    a, b = states or base_states(src, dst)
    conn = sqlite3.connect(":memory:", uri=True)
    conn.execute("ATTACH DATABASE ? AS a", (_uri(src),))
    conn.execute("ATTACH DATABASE ? AS b", (_uri(dst),))
    q = "SELECT type, name, tbl_name, sql FROM {}.sqlite_master WHERE name NOT LIKE 'sqlite_stat%' ORDER BY type, name"
    if conn.execute(q.format("a")).fetchall() != conn.execute(q.format("b")).fetchall():
        raise DiffError(f"the schemas of {src.name} and {dst.name} differ: no diff, a server takes the full base")
    tables = read_schema(conn, "a")
    changes = differences(conn, tables)
    ops = ordered(changes, tables)
    meta_cols = tables["meta_release"].cols
    meta_row = conn.execute(f'SELECT {", ".join(meta_cols)} FROM b.meta_release').fetchall()
    conn.close()
    if len(meta_row) != 1:
        raise DiffError(f"{dst}: meta_release must hold one row")
    rows = {"inserted": sum(c.before is None for c in changes), "deleted": sum(c.after is None for c in changes),
            "updated": sum(c.before is not None and c.after is not None for c in changes)}
    stem = stem or diff_stem(a, b)
    out.mkdir(parents=True, exist_ok=True)
    files = {}
    for d in dialects:
        fmt = {n: formatters(t, d) for n, t in tables.items()}
        path = out / f"{stem}-{d}.sql"
        meta_fmt = fmt["meta_release"]
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            w = lambda *lines: fh.write("\n".join(lines) + "\n")  # noqa: E731
            w(f"-- cmdb diff (format {DIFF_FORMAT}): {d}. GENERATED by tools/patch.py from two states of cmdb: "
              "do not edit.",
              f"-- from: {a['name']}  content_sha256 {a['content_sha256']}",
              f"-- to: {b['name']}  content_sha256 {b['content_sha256']}",
              f"-- rows: {rows['inserted']} inserted, {rows['updated']} updated, {rows['deleted']} deleted "
              f"({len(ops)} statements)",
              "-- Apply it, in one go, to a base whose content is the origin (the guard stops the file otherwise):",
              f"--   {APPLY[d]}",
              "-- The base then holds the target, meta_release included.",
              "", "-- @section session", *prologue(d),
              "", "-- @section guard", guard(a["content_sha256"]),
              "", "-- @section changes")
            for op in ops:
                w(statement(op, fmt[op.t.name]))
            w("", "-- @section meta_release", "DELETE FROM meta_release WHERE release_id = 1;",
              f"INSERT INTO meta_release ({', '.join(meta_cols)}) VALUES ("
              + ", ".join(f(v) for f, v in zip(meta_fmt, meta_row[0])) + ");",
              "COMMIT;")
        files[d] = path
    return {"from": a, "to": b,
            "rows": rows, "statements": len(ops), "files": files, "seconds": round(time.time() - t0, 1)}


# ================================================================== proof (independent of the writer above)

_TOKEN = {
    "my": re.compile(r"\s*(?:(?P<c>--[^\n]*)|(?P<s>'(?:[^'\\]|\\.)*')|(?P<n>-?[0-9]+(?:\.[0-9]*)?(?:[eE][+-]?[0-9]+)?)"
                     r"|(?P<w>[A-Za-z_][A-Za-z_0-9]*)|(?P<p>[(),;=]))", re.S),
    "pg": re.compile(r"\s*(?:(?P<c>--[^\n]*)|(?P<s>'(?:[^']|'')*')|(?P<n>-?[0-9]+(?:\.[0-9]*)?(?:[eE][+-]?[0-9]+)?)"
                     r"|(?P<w>[A-Za-z_][A-Za-z_0-9]*)|(?P<p>[(),;=]))", re.S),
}


class ProofError(Exception):
    pass


def _read_text(path: Path) -> str:
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8", newline="") as fh:
        return fh.read()


def _tokens(text: str, my: bool, start: int):
    """(kind, value, text) tokens from `start`; kind s (string, unquoted), n (number), w (word), p (punctuation)."""
    tok = _TOKEN["my" if my else "pg"]
    pos, n = start, len(text)
    while True:
        m = tok.match(text, pos)
        if not m:
            if text[pos:].strip():
                raise ProofError(f"cannot read the file at offset {pos}: {text[pos:pos + 60]!r}")
            return
        pos = m.end()
        if m.group("c") is not None:
            continue
        if m.group("s") is not None:
            yield "s", dump_check.unquote(m.group("s"), my), m.group("s")
        elif m.group("n") is not None:
            x = m.group("n")
            yield "n", (float(x) if any(c in x for c in ".eE") else int(x)), x
        elif m.group("w") is not None:
            yield ("v", None, "NULL") if m.group("w").upper() == "NULL" else ("w", m.group("w"), m.group("w"))
        else:
            yield "p", m.group("p"), m.group("p")
        if pos >= n:
            return


def _statements(text: str, my: bool, start: int) -> list[list[tuple]]:
    out, cur = [], []
    for tok in _tokens(text, my, start):
        cur.append(tok)
        if tok == ("p", ";", ";"):
            out.append(cur)
            cur = []
    if cur:
        raise ProofError(f"statement without its final ';': {' '.join(t[2] for t in cur)[:80]}")
    return out


class _Parser:
    def __init__(self, toks: list[tuple]):
        self.toks, self.i = toks, 0

    def peek(self):
        return self.toks[self.i] if self.i < len(self.toks) else ("p", None, "")

    def take(self):
        tok = self.peek()
        self.i += 1
        return tok

    def word(self, *expect):
        k, v, txt = self.take()
        if k != "w" or (expect and v.upper() not in expect):
            raise ProofError(f"expected {'/'.join(expect) or 'a name'}, read {txt!r}")
        return v

    def punct(self, p):
        tok = self.take()
        if tok[:2] != ("p", p):
            raise ProofError(f"expected {p!r}, read {tok[2]!r}")

    def value(self):
        k, v, txt = self.take()
        if k not in ("s", "n", "v"):
            raise ProofError(f"expected a value, read {txt!r}")
        return v

    def end(self):
        self.punct(";")
        if self.i != len(self.toks):
            raise ProofError("tokens after ';'")


def _parse_change(toks: list[tuple]) -> tuple:
    """('insert', table, cols, values) | ('update', table, {col: value}, [(col, value)]) | ('delete', table, None,
    [(col, value)]); a WHERE condition `c IS NULL` has the value None."""
    p = _Parser(toks)
    verb = p.word("INSERT", "UPDATE", "DELETE")
    if verb.upper() == "INSERT":
        p.word("INTO")
        table = p.word()
        p.punct("(")
        cols = [p.word()]
        while p.peek()[:2] == ("p", ","):
            p.take()
            cols.append(p.word())
        p.punct(")")
        p.word("VALUES")
        p.punct("(")
        vals = [p.value()]
        while p.peek()[:2] == ("p", ","):
            p.take()
            vals.append(p.value())
        p.punct(")")
        p.end()
        if len(vals) != len(cols):
            raise ProofError(f"INSERT INTO {table}: {len(cols)} columns, {len(vals)} values")
        return "insert", table, cols, vals
    if verb.upper() == "UPDATE":
        table = p.word()
        p.word("SET")
        sets = {}
        while True:
            c = p.word()
            p.punct("=")
            if c in sets:
                raise ProofError(f"UPDATE {table}: column {c} set twice")
            sets[c] = p.value()
            if p.peek()[:2] != ("p", ","):
                break
            p.take()
    else:
        p.word("FROM")
        table, sets = p.word(), None
    p.word("WHERE")
    where = []
    while True:
        c = p.word()
        if p.peek()[:2] == ("w", "IS"):
            p.take()
            k, _, txt = p.take()
            if k != "v":
                raise ProofError(f"expected NULL after IS, read {txt!r}")
            where.append((c, None))
        else:
            p.punct("=")
            v = p.value()
            if v is None:
                raise ProofError(f"{table}: `{c} = NULL` never matches")
            where.append((c, v))
        if p.peek()[:2] != ("w", "AND"):
            break
        p.take()
    p.end()
    return ("update" if sets is not None else "delete"), table, sets, where


def _kind_ok(kind: str, v) -> bool:
    if v is None:
        return True
    if kind == "int":
        return type(v) is int
    if kind == "double":
        return type(v) in (int, float)
    return type(v) is str


def _header(text: str) -> tuple[str, dict]:
    m = HEADER.match(text)
    if not m or int(m.group(1)) != DIFF_FORMAT:
        raise ProofError(f"first line is not `-- cmdb diff (format {DIFF_FORMAT}): <dialect>.`")
    states = {s.group(1): s for s in STATE_LINE.finditer(text[:2000])}
    if set(states) != {"from", "to"}:
        raise ProofError("header without its `-- from:` and `-- to:` lines")
    return m.group(2), {k: s.group(3) for k, s in states.items()}


def _check_result(conn: sqlite3.Connection, dst: Path, to_sha: str, touched: set[str]) -> list[str]:
    errs = []
    sha = release.content_sha256(conn)
    if sha != to_sha:
        errs.append(f"result content_sha256 {sha}, target {to_sha}")
    conn.execute("ATTACH DATABASE ? AS tgt", (_uri(dst),))
    names = [r[0] for r in conn.execute("SELECT name FROM tgt.sqlite_master WHERE type = 'table' "
                                        "AND name NOT LIKE 'sqlite_%' ORDER BY name")]
    for t in names:
        a = conn.execute(f'SELECT COUNT(*) FROM main."{t}"').fetchone()[0]
        b = conn.execute(f'SELECT COUNT(*) FROM tgt."{t}"').fetchone()[0]
        if a != b:
            errs.append(f"{t}: {a} rows, target {b}")
    for t in sorted(touched | {"meta_release"}):
        for x, y, what in (("main", "tgt", "not in the target"), ("tgt", "main", "missing from the result")):
            r = conn.execute(f'SELECT * FROM {x}."{t}" EXCEPT SELECT * FROM {y}."{t}" LIMIT 1').fetchone()
            if r is not None:
                errs.append(f"{t}: row {what}: {r!r:.160}")
    mr = conn.execute("SELECT * FROM main.meta_release").fetchall()
    mt = conn.execute("SELECT * FROM tgt.meta_release").fetchall()
    if len(mr) != len(mt) or not all(len(x) == len(y) and all(dump_check.same(p, q) for p, q in zip(x, y))
                                     for x, y in zip(mr, mt)):
        errs.append(f"meta_release {mr} instead of {mt}")
    conn.execute("DETACH DATABASE tgt")
    return errs


def _copy(src: Path, from_sha: str) -> sqlite3.Connection:
    """An in-memory copy of the origin; a local build (no fingerprint in meta_release) gets the one it would have as
    a release, so that the guard can recognize it."""
    disk = sqlite3.connect(_uri(src), uri=True)
    mem = sqlite3.connect(":memory:", isolation_level=None, uri=True)
    disk.backup(mem)
    disk.close()
    mem.execute("UPDATE meta_release SET content_sha256 = ? WHERE content_sha256 IS NULL", (from_sha,))
    return mem


def _schema_rows(conn: sqlite3.Connection) -> tuple[dict, dict]:
    """{table: [columns]}, {table: (primary key columns, self-referencing foreign keys [(cols, pk cols)])}."""
    cols, keys = {}, {}
    for (t,) in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"):
        info = conn.execute(f'PRAGMA table_info("{t}")').fetchall()
        cols[t] = {r[1]: export_sql._kind(r[2].upper()) for r in info}
        pk = [r[1] for r in sorted((r for r in info if r[5]), key=lambda r: r[5])]
        selfs = defaultdict(list)
        for fk in conn.execute(f'PRAGMA foreign_key_list("{t}")'):
            if fk[2] == t:
                selfs[fk[0]].append((fk[3], fk[4]))
        keys[t] = (pk, [([c for c, _ in v], [p for _, p in v]) for v in selfs.values()])
    return cols, keys


def _self_ref(conn, table: str, keys: dict, row: dict | None, where: list | None) -> bool:
    """A row (given, or the rows matched by `where`) that references itself through a foreign key."""
    pk, selfs = keys[table]
    if not selfs:
        return False
    if row is None:
        cond = " AND ".join(f'"{c}" IS NULL' if v is None else f'"{c}" = ?' for c, v in where)
        cur = conn.execute(f'SELECT * FROM "{table}" WHERE {cond}', [v for _, v in where if v is not None])
        names = [d[0] for d in cur.description]
        rows = [dict(zip(names, r)) for r in cur.fetchall()]
    else:
        rows = [row]
    return any(all(r.get(c) is not None and r.get(c) == r.get(p) for c, p in zip(cs, ps))
               for r in rows for cs, ps in selfs)


def prove_sqlite(text: str, src: Path, dst: Path, from_sha: str, to_sha: str) -> list[str]:
    """The SQLite file executed by SQLite, statement by statement, on an in-memory copy of the origin."""
    stmts, buf = [], []
    for line in text.splitlines(keepends=True):
        if not buf and (not line.strip() or line.startswith("--")):
            continue
        buf.append(line)
        if line.rstrip().endswith(";") and sqlite3.complete_statement("".join(buf)):
            stmts.append("".join(buf).strip())
            buf = []
    if buf:
        return [f"statement without its final ';': {''.join(buf)[:80]!r}"]
    head = prologue("sqlite")
    if stmts[:len(head)] != head:
        return [f"session {stmts[:len(head)]} instead of {head}"]
    body = stmts[len(head):]
    if not body or body[-1] != "COMMIT;":
        return ["the file does not end with COMMIT"]
    if len(body) < 4 or body[0] != guard(from_sha):
        return [f"the first statement is not the guard of the origin {from_sha}: {body[0][:120] if body else ''!r}"]
    if body[-3] != "DELETE FROM meta_release WHERE release_id = 1;" or not body[-2].startswith(
            "INSERT INTO meta_release ("):
        return ["the file does not end with the meta_release row of the target"]
    conn = _copy(src, from_sha)
    _, keys = _schema_rows(conn)
    touched = set()
    try:
        for st in head:
            conn.execute(st)
        for i, st in enumerate(body[:-1]):
            m = re.match(r"(INSERT INTO|UPDATE|DELETE FROM) (\w+)[ (]", st)
            if not m:
                return [f"statement #{i + 1} is not an INSERT, UPDATE or DELETE: {st[:80]!r}"]
            table = m.group(2)
            if table not in keys:
                return [f"statement #{i + 1}: unknown table {table}"]
            if table == "meta_release" and 0 < i < len(body) - 3:
                return [f"statement #{i + 1} writes meta_release among the changes"]
            touched.add(table)
            try:
                cur = conn.execute(st)
            except sqlite3.Error as ex:
                return [f"statement #{i + 1} refused ({'the guard: the base is not the origin' if i == 0 else ex}): "
                        f"{st[:120]!r}"]
            n = cur.rowcount
            expect = 0 if i == 0 else (1 if (keys[table][0] or m.group(1) == "INSERT INTO") else None)
            if (expect is not None and n != expect) or (expect is None and n < 1):
                return [f"statement #{i + 1} changed {n} rows: {st[:120]!r}"]
        conn.execute("COMMIT")
        errs = _check_result(conn, dst, to_sha, touched - {"meta_release"})
        other = "0" * 64 if from_sha != "0" * 64 else "1" * 64
        for stored, stop in ((other, True), (None, True), (from_sha, False)):
            conn.execute("BEGIN")
            try:
                conn.execute("UPDATE meta_release SET content_sha256 = ?", (stored,))
                conn.execute(body[0])
                stopped = False
            except sqlite3.IntegrityError:
                stopped = True
            finally:
                conn.execute("ROLLBACK")
            if stopped != stop:
                errs.append(f"the guard {'lets' if stop else 'stops'} a base whose content_sha256 is {stored}")
        return errs
    finally:
        conn.close()


def prove_server(text: str, dialect: str, src: Path, dst: Path, from_sha: str, to_sha: str) -> list[str]:
    """A MariaDB, MySQL or PostgreSQL file read by its own parser and applied to an in-memory copy with bound values."""
    my = dialect != "postgresql"
    first = text.find("\n-- @section session")
    if first < 0:
        return ["no session section"]
    stmts = _statements(text, my, first)
    head = [list(_tokens(s, my, 0)) for s in prologue(dialect)]
    if stmts[:len(head)] != head:
        got = [" ".join(t[2] for t in s) for s in stmts[:len(head)]]
        return [f"session {got} instead of {prologue(dialect)}"]
    body = stmts[len(head):]
    if not body or [t[:2] for t in body[-1]] != [("w", "COMMIT"), ("p", ";")]:
        return ["the file does not end with COMMIT"]
    expected_guard = list(_tokens(guard(from_sha), my, 0))
    if len(body) < 4 or body[0] != expected_guard:
        return [f"the first statement is not the guard of the origin {from_sha}"]
    conn = _copy(src, from_sha)
    cols, keys = _schema_rows(conn)
    touched = set()
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("BEGIN")
        stopped = conn.execute("SELECT NOT EXISTS (SELECT 1 FROM meta_release WHERE content_sha256 = ?)",
                               (from_sha,)).fetchone()[0]
        if stopped:
            return ["the guard stops the file: the base is not the origin"]
        changes = body[1:-1]
        for i, toks in enumerate(changes):
            try:
                verb, table, a, b = _parse_change(toks)
            except ProofError as ex:
                return [f"statement #{i + 2}: {ex}"]
            if table not in cols:
                return [f"statement #{i + 2}: unknown table {table}"]
            last = i >= len(changes) - 2
            if (table == "meta_release") != last or (last and verb != ("delete", "insert")[i - len(changes) + 2]):
                return [f"statement #{i + 2}: meta_release must be written last, once (DELETE then INSERT)"]
            kinds = cols[table]
            names = (a if verb == "insert" else list(a or {}) + [c for c, _ in b])
            bad = [c for c in names if c not in kinds]
            if bad:
                return [f"statement #{i + 2}: {table} has no column {bad}"]
            vals = (list(zip(a, b)) if verb == "insert" else list((a or {}).items()) + b)
            wrong = [(c, v) for c, v in vals if not _kind_ok(kinds[c], v)]
            if wrong:
                return [f"statement #{i + 2}: {table}: value of the wrong type {wrong[0]}"]
            touched.add(table)
            pk = keys[table][0]
            try:
                if verb == "insert":
                    if len(set(a)) != len(a) or set(a) != set(kinds):
                        return [f"statement #{i + 2}: INSERT INTO {table} must name every column once"]
                    if my and _self_ref(conn, table, keys, dict(zip(a, b)), None):
                        return [f"statement #{i + 2}: INSERT of a row of {table} that references itself (InnoDB)"]
                    n = conn.execute(f'INSERT INTO "{table}" ({", ".join(chr(34) + c + chr(34) for c in a)}) '
                                     f'VALUES ({", ".join("?" * len(b))})', b).rowcount
                    expect = 1
                else:
                    wcols = [c for c, _ in b]
                    if len(set(wcols)) != len(wcols) or (pk and sorted(wcols) != sorted(pk)) or (
                            not pk and sorted(wcols) != sorted(kinds)):
                        return [f"statement #{i + 2}: the WHERE of {table} must name its primary key (every column "
                                "without one), each once"]
                    cond = " AND ".join(f'"{c}" IS NULL' if v is None else f'"{c}" = ?' for c, v in b)
                    params = [v for _, v in b if v is not None]
                    if verb == "update":
                        n = conn.execute(f'UPDATE "{table}" SET {", ".join(chr(34) + c + chr(34) + " = ?" for c in a)} '
                                         f'WHERE {cond}', list(a.values()) + params).rowcount
                    else:
                        if my and _self_ref(conn, table, keys, None, b):
                            return [f"statement #{i + 2}: DELETE of a row of {table} that references itself (InnoDB)"]
                        n = conn.execute(f'DELETE FROM "{table}" WHERE {cond}', params).rowcount
                    expect = 1 if pk else None
            except sqlite3.Error as ex:
                return [f"statement #{i + 2} refused: {ex}: {' '.join(t[2] for t in toks)[:120]!r}"]
            if (expect is not None and n != expect) or n < 1:
                return [f"statement #{i + 2} changed {n} rows: {' '.join(t[2] for t in toks)[:120]!r}"]
        conn.execute("COMMIT")
        return _check_result(conn, dst, to_sha, touched - {"meta_release"})
    finally:
        conn.close()


def _prove_one(job: tuple) -> list[str]:
    f, src, dst, from_sha, to_sha = job
    try:
        text = _read_text(f)
        dialect, shas = _header(text)
        if dialect not in DIALECTS:
            raise ProofError(f"unknown dialect {dialect}")
        if shas != {"from": from_sha, "to": to_sha}:
            raise ProofError(f"header from {shas['from']} to {shas['to']}, bases {from_sha} to {to_sha}")
        return (prove_sqlite(text, src, dst, from_sha, to_sha) if dialect == "sqlite"
                else prove_server(text, dialect, src, dst, from_sha, to_sha))
    except (ProofError, ValueError, UnicodeDecodeError, OSError) as ex:
        return [str(ex)]


def prove(src: Path, dst: Path, files: list[Path], states: tuple[dict, dict] | None = None,
          jobs: int = 4) -> dict[Path, list[str]]:
    """{file: problems} (empty list: proven), one process per file up to `jobs`. states: base_states(src, dst) when
    already known."""
    a, b = states or base_states(src, dst)
    jobs_ = [(Path(f), Path(src), Path(dst), a["content_sha256"], b["content_sha256"]) for f in files]
    return dict(zip(files, _parallel(_prove_one, jobs_, jobs)))


# ================================================================== CLI

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("make", help="write the diff files")
    m.add_argument("src", type=Path, metavar="FROM")
    m.add_argument("dst", type=Path, metavar="TO")
    m.add_argument("--out", type=Path, required=True)
    m.add_argument("--stem")
    m.add_argument("--dialect", nargs="+", choices=DIALECTS, default=list(DIALECTS))
    p = sub.add_parser("prove", help="apply each file to a copy of FROM and compare with TO")
    p.add_argument("src", type=Path, metavar="FROM")
    p.add_argument("dst", type=Path, metavar="TO")
    p.add_argument("files", type=Path, nargs="+")
    args = ap.parse_args(argv)
    try:
        if args.cmd == "make":
            r = make(args.src, args.dst, args.out, args.stem, args.dialect)
            print(f"diff {r['from']['name']} -> {r['to']['name']}: {r['rows']['inserted']} inserted, "
                  f"{r['rows']['updated']} updated, {r['rows']['deleted']} deleted, {r['statements']} statements "
                  f"({r['seconds']} s)")
            for d, f in r["files"].items():
                print(f"  {d:10} {f.stat().st_size:>12,} bytes  {f}")
            return 0
        res = prove(args.src, args.dst, args.files)
    except DiffError as ex:
        print(f"no diff: {ex}")
        return 1
    rc = 0
    for f, errs in res.items():
        print(f"{f.name}: " + ("origin + diff = target (content_sha256 and every cell)" if not errs else
                               f"{len(errs)} PROBLEM(S)\n  " + "\n  ".join(errs[:10])))
        rc |= bool(errs)
    return rc


if __name__ == "__main__":
    sys.exit(main())
