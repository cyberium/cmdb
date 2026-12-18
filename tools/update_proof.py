"""Independent proof of the normalization of an update (D66, D33), and the effect of an update as each core reads it.
It imports the reference reader only (tools/cmdb_read.py), never the normalization it checks (tools/canonical.py,
tools/pattern_a.py, generator/).

    from update_proof import prove, effect
    problems = prove(after_sql, normalized, views)   # [] when every core reads the same thing in both bases
    changes = effect(before, after, tables)          # what changes, per table, expansion and column

prove(after_sql, normalized, views):
  1. every table of the two bases compared row by row (SQL EXCEPT, both ways): the rows the normalization changed;
  2. a changed row of a table without expansion_mask or of a meta_* table is a failure: the normalization never
     writes there;
  3. for every other changed table, the keys of the changed rows are read as each core reads them, in both bases:
     Pattern A base + overrides by key; a table whose primary key holds expansion_mask by its key without the mask;
     a set (expansion_mask outside a primary key that is the whole row) by its rows; a table with a technical `id` as
     primary key by its contents (the id is not read). Same keys, same values: floating-point values compared as
     float32 (what the cores hold, D30), a Pattern A column without object in an expansion (meta_absent_column) not
     compared there. A base that cmdb_read refuses (overlapping versions or overrides...) is a failure;
  4. each view <table>_by_expansion of `views` (written by the update, column expansion_code = meta_expansion.code)
     equals the whole table read as each core reads it after the normalization;
  5. origin (the base before the update): the meta_* tables of both bases equal its own (an update never changes the
     data of the format), and the columns without object are read from it.
"""
from __future__ import annotations

import mmap
import sqlite3
import struct
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from cmdb_read import CmdbReader, CmdbReadError  # noqa: E402

VIEW = "_by_expansion"
VIEW_COLUMN = "expansion_code"
CHUNK = 500
EXAMPLES = 3
_F = struct.Struct("<f")


def _f32(x: float) -> float:
    try:
        return _F.unpack(_F.pack(x))[0]
    except OverflowError:
        return x


def same(a, b) -> bool:
    """Equal for a core: floating-point values as float32, everything else by value and type."""
    if type(a) is float or type(b) is float:
        if a is None or b is None or isinstance(a, str) or isinstance(b, str):
            return False
        return _f32(float(a)) == _f32(float(b))
    return a == b and type(a) is type(b)


def _sig(v):
    return ("f", _f32(v)) if type(v) is float else (type(v).__name__, v)


class Layout:
    """How a core reads a table, from the schema alone."""

    def __init__(self, db: CmdbReader, table: str, meta: CmdbReader | None = None) -> None:
        self.table = table
        self.base = table
        if table.endswith("_override") and table[:-9] in db.tables and db.kind(table[:-9]) == "A":
            self.base = table[:-9]                         # an override row is read with its base row
        kind = db.kind(self.base)
        pk = db.primary_key(self.base)
        cols = db.columns(self.base)
        if self.base.startswith("meta_") or kind == "plain":
            self.kind, self.key = "untouchable", tuple(pk)
        elif kind == "A":
            self.kind, self.key = "A", tuple(pk)
        elif "expansion_mask" in pk:
            self.kind, self.key = "keyed", tuple(c for c in pk if c != "expansion_mask")
        elif pk == ["id"]:
            self.kind, self.key = "content", tuple(c for c in cols if c not in ("id", "expansion_mask"))
        else:
            self.kind, self.key = "keyed", tuple(pk)
        self.values = tuple(c for c in cols if c != "expansion_mask" and not (self.kind == "content" and c == "id"))
        self.absent: set = set()
        if self.kind == "A":
            self.absent = {(c, b) for c, b in (meta or db).conn.execute(
                "SELECT column_name, expansion_bit FROM meta_absent_column WHERE table_name = ?", (self.base,))}


def read(db: CmdbReader, lay: Layout, bit: int, firsts=None) -> dict:
    """{key: row} of the table as the core of `bit` reads it (content tables: {content signature: count}); firsts:
    only the rows whose first key column is in it."""
    rows = []
    if firsts is None:
        rows = db.rows(lay.base, bit)
    else:
        firsts = sorted(firsts, key=repr)
        for i in range(0, len(firsts), CHUNK):
            part = firsts[i:i + CHUNK]
            rows += db.rows(lay.base, bit, f'"{lay.key[0]}" IN ({", ".join("?" * len(part))})', part)
    if lay.kind == "content":
        return dict(Counter(tuple(_sig(r[c]) for c in lay.key) for r in rows))
    out = {}
    for r in rows:
        k = tuple(r[c] for c in lay.key)
        if k in out:
            raise CmdbReadError(f"{lay.base}: two rows for {dict(zip(lay.key, k))} in expansion bit {bit}")
        out[k] = r
    return out


def compare(lay: Layout, bit: int, a: dict, b: dict) -> tuple[Counter, Counter, dict]:
    """(changed columns {col: n}, {'added': n, 'removed': n}, examples) between two readings of one expansion."""
    cols, pres, ex = Counter(), Counter(), {}
    if lay.kind == "content":
        for k in a.keys() | b.keys():
            d = b.get(k, 0) - a.get(k, 0)
            if d:
                pres["added" if d > 0 else "removed"] += abs(d)
                ex.setdefault("added" if d > 0 else "removed", []).append(tuple(v for _, v in k))
        return cols, pres, ex
    for k in a.keys() - b.keys():
        pres["removed"] += 1
        ex.setdefault("removed", []).append(k)
    for k in b.keys() - a.keys():
        pres["added"] += 1
        ex.setdefault("added", []).append(k)
    for k in a.keys() & b.keys():
        ra, rb = a[k], b[k]
        for c in lay.values:
            x, y = ra[c], rb[c]
            if (x == y and type(x) is type(y)) or (c, bit) in lay.absent or same(x, y):
                continue
            cols[c] += 1
            if len(ex.setdefault(c, [])) < EXAMPLES:
                ex[c].append((k, x, y))
    return cols, pres, ex


def _pages(conn, schema: str) -> dict[str, list[int]]:
    out: dict[str, list[int]] = {}
    for name, page in conn.execute(f"SELECT name, pageno FROM dbstat(?) ORDER BY name, path", (schema,)):
        out.setdefault(name, []).append(page)
    return out


def same_pages(conn, a: Path, b: Path) -> set[str]:
    """Tables whose b-tree is the same pages with the same bytes in both files (copies of one base written in
    place): their content is identical, no need to compare their rows. Any doubt: not in the set."""
    pa, pb = _pages(conn, "main"), _pages(conn, "other")
    size = conn.execute("PRAGMA main.page_size").fetchone()[0]
    if size != conn.execute("PRAGMA other.page_size").fetchone()[0]:
        return set()
    out = set()
    with open(a, "rb") as fa, open(b, "rb") as fb, mmap.mmap(fa.fileno(), 0, access=mmap.ACCESS_READ) as ma, \
            mmap.mmap(fb.fileno(), 0, access=mmap.ACCESS_READ) as mb:
        for name, pages in pa.items():
            if pb.get(name) == pages and all(ma[(p - 1) * size:p * size] == mb[(p - 1) * size:p * size]
                                             for p in pages):
                out.add(name)
    return out


def changed_rows(a: Path, b: Path, tables=None) -> dict[str, tuple[list[dict], list[dict]]]:
    """{table: (rows of `a` that `b` does not hold, rows of `b` that `a` does not hold)} (SQL EXCEPT, both ways, on
    the tables whose pages differ)."""
    conn = sqlite3.connect(f"file:{a}?mode=ro", uri=True)
    conn.execute("ATTACH DATABASE ? AS other", (f"file:{b}?mode=ro",))
    names = tables or [r[0] for r in conn.execute("SELECT name FROM main.sqlite_master WHERE type = 'table' AND "
                                                  "name NOT LIKE 'sqlite_%' AND name != 'meta_release'")]
    same = same_pages(conn, a, b)
    out = {}
    for t in names:
        if t in same:
            continue
        cols = [r[1] for r in conn.execute(f'PRAGMA main.table_info("{t}")')]
        if [r[1] for r in conn.execute(f'PRAGMA other.table_info("{t}")')] != cols:
            raise ValueError(f"{t}: columns differ between the two bases")
        sel = ", ".join(f'"{c}"' for c in cols)
        old = [dict(zip(cols, r)) for r in conn.execute(
            f'SELECT {sel} FROM main."{t}" EXCEPT SELECT {sel} FROM other."{t}"')]
        new = [dict(zip(cols, r)) for r in conn.execute(
            f'SELECT {sel} FROM other."{t}" EXCEPT SELECT {sel} FROM main."{t}"')]
        if old or new:
            out[t] = (old, new)
    conn.close()
    return out


def _by_base(da: CmdbReader, changes: dict, meta: CmdbReader | None = None) -> dict[str, tuple[Layout, set]]:
    """{read table: (layout, first key values of the changed rows)}."""
    out: dict[str, tuple[Layout, set]] = {}
    for t, (old, new) in changes.items():
        rows = old + new
        lay = Layout(da, t, meta)
        firsts = {r[lay.key[0]] for r in rows} if lay.kind != "untouchable" else set()
        if lay.base in out:
            out[lay.base][1].update(firsts)
        else:
            out[lay.base] = (lay, firsts)
    return out


def _metas(path: Path) -> list[str]:
    with sqlite3.connect(f"file:{path}?mode=ro", uri=True) as conn:
        return [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name LIKE 'meta%'")
                if r[0].startswith("meta_")]


def prove(after_sql: Path, normalized: Path, views: Path | None = None, view_tables=(),
          origin: Path | None = None) -> list[str]:
    """[] when every core reads the same thing after the SQL of the update and after its normalization."""
    problems = []
    if origin:
        for other in (after_sql, normalized):
            for t in changed_rows(origin, other, _metas(origin)):
                problems.append(f"{t}: a meta_* table differs from the base before the update ({other.name})")
        if problems:
            return problems
    changes = changed_rows(after_sql, normalized)
    with CmdbReader(after_sql) as da, CmdbReader(normalized) as db, CmdbReader(origin or after_sql) as meta:
        bits = sorted(meta.expansions().values())
        for base, (lay, firsts) in sorted(_by_base(da, changes, meta).items()):
            if lay.kind == "untouchable":
                problems.append(f"{base}: rows changed by the normalization ({sum(map(len, changes[base]))}), which "
                                "never writes a table without expansion_mask or a meta_* table")
                continue
            if base + VIEW in view_tables:
                continue                                   # compared whole with its view below
            for bit in bits:
                try:
                    a, b = read(da, lay, bit, firsts), read(db, lay, bit, firsts)
                except CmdbReadError as ex:
                    problems.append(f"{base} [bit {bit}]: not readable as a core reads it: {ex}")
                    continue
                cols, pres, ex = compare(lay, bit, a, b)
                for c, n in sorted(cols.items()):
                    problems.append(f"{base} [bit {bit}] {c}: {n} value(s) read differently after the normalization, "
                                    f"e.g. {ex[c][:EXAMPLES]}")
                for p, n in sorted(pres.items()):
                    problems.append(f"{base} [bit {bit}]: {n} row(s) {p} by the normalization, "
                                    f"e.g. {ex[p][:EXAMPLES]}")
        if view_tables:
            vconn = sqlite3.connect(f"file:{views}?mode=ro", uri=True)
            codes = meta.expansions()
            for name in sorted(view_tables):
                base = name[:-len(VIEW)]
                lay = Layout(db, base, meta)
                vcols = [r[1] for r in vconn.execute(f'PRAGMA table_info("{name}")')]
                if sorted(vcols) != sorted((VIEW_COLUMN, *lay.values)):
                    problems.append(f"{name}: columns {vcols} are not the columns read from {base}")
                    continue
                for code, bit in codes.items():
                    rows = [dict(zip(vcols, r)) for r in vconn.execute(
                        f'SELECT * FROM "{name}" WHERE {VIEW_COLUMN} = ?', (code,))]
                    if lay.kind == "content":
                        view = dict(Counter(tuple(_sig(r[c]) for c in lay.key) for r in rows))
                    else:
                        view = {}
                        for r in rows:
                            k = tuple(r[c] for c in lay.key)
                            if k in view:
                                problems.append(f"{name} [{code}]: two rows for {k}")
                            view[k] = r
                    try:
                        got = read(db, lay, bit)
                    except CmdbReadError as ex:
                        problems.append(f"{base} [{code}]: not readable as a core reads it: {ex}")
                        continue
                    cols, pres, ex = compare(lay, bit, view, got)
                    for c, n in sorted(cols.items()):
                        problems.append(f"{name} [{code}] {c}: {n} value(s) of the view read otherwise after the "
                                        f"normalization, e.g. {ex[c][:EXAMPLES]}")
                    for p, n in sorted(pres.items()):
                        problems.append(f"{name} [{code}]: {n} row(s) of the view "
                                        f"{'missing' if p == 'removed' else 'not in the view'} after the "
                                        f"normalization, e.g. {ex[p][:EXAMPLES]}")
            vconn.close()
    return problems


def effect(before: Path, after: Path, tables=None, changes=None) -> list[dict]:
    """What changes between two bases, read as each core reads them: [{table, expansion, column or None, change,
    count, examples}], change = 'changed' (a column of `count` keys), 'added' or 'removed' (keys or rows); tables
    without expansion_mask: rows by primary key (expansion None). changes: changed_rows(before, after, tables)."""
    out = []
    changes = changes if changes is not None else changed_rows(before, after, tables)
    with CmdbReader(before) as da, CmdbReader(after) as db:
        codes = db.expansions()
        for base, (lay, firsts) in sorted(_by_base(da, changes).items()):
            if lay.kind == "untouchable":
                pk = da.primary_key(base) or da.columns(base)
                keys = {tuple(r[c] for c in pk) for r in changes[base][0] + changes[base][1]}
                sel = ", ".join(f'"{c}"' for c in pk)
                old = {tuple(r) for r in da.conn.execute(f'SELECT {sel} FROM "{base}"')} & keys
                new = {tuple(r) for r in db.conn.execute(f'SELECT {sel} FROM "{base}"')} & keys
                for change, n in (("added", len(new - old)), ("removed", len(old - new)), ("changed", len(old & new))):
                    if n:
                        out.append({"table": base, "expansion": None, "column": None, "change": change, "count": n,
                                    "examples": [list(k) for k in sorted((new - old) if change == "added" else
                                                                         (old - new) if change == "removed" else
                                                                         (old & new), key=repr)[:EXAMPLES]]})
                continue
            for code, bit in codes.items():
                cols, pres, ex = compare(lay, bit, read(da, lay, bit, firsts), read(db, lay, bit, firsts))
                for c, n in sorted(cols.items()):
                    out.append({"table": base, "expansion": code, "column": c, "change": "changed", "count": n,
                                "examples": [[list(k), x, y] for k, x, y in ex[c][:EXAMPLES]]})
                for p, n in sorted(pres.items()):
                    out.append({"table": base, "expansion": code, "column": None, "change": p, "count": n,
                                "examples": [list(k) for k in ex[p][:EXAMPLES]]})
    return out


def effect_lines(rows: list[dict]) -> list[str]:
    """`creature_template [v] scale: 5068 changed (e.g. ...)`, one line per entry of effect()."""
    out = []
    for r in rows:
        exp = f" [{r['expansion'][0]}]" if r["expansion"] else ""
        what = f" {r['column']}" if r["column"] else ""
        eg = f" (e.g. {r['examples']})" if r["examples"] else ""
        out.append(f"{r['table']}{exp}{what}: {r['count']} {r['change']}{eg}")
    return out
