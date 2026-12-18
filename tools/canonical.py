"""Normalization of an update (D66 point 2): the storage of every entity or row an update touches, recomputed in the
canonical form of the format from what each core reads, so a contributor never handles override_mask or
expansion_mask. Used by tools/updates.py; proven by tools/update_proof.py, which does not import this module (D33).

    from canonical import classify, Normalizer
    groups = classify(conn)                                    # how each table is versioned (schema alone)
    n = Normalizer(conn, path, groups)                         # conn: read-write connection on the base `path`
    counts, warnings = n.normalize({"creature_template": {(448,)}}, views={"creature_template"})

Kinds of tables, told apart by the schema (as tools/audit.py and tools/cmdb_read.py do):
  A          the 7 wide tables, <t> + <t>_override: tools/pattern_a.storage (the generator's merge: base = the most
             recent expansion, one override per group of expansions that differ)
  versioned  primary key = logical key + expansion_mask, at most one row per key and expansion: rows equal in every
             column of several expansions are one row (generator/merge_sets.merge_rows)
  unit       a versioned header and its child rows (composite foreign key with expansion_mask: npc_text_option,
             quest_poi_point), versioned as a whole (D25): expansions share rows when header and children are equal
  set        expansion_mask outside the primary key, which is the whole row: one row per fact, its mask = the
             expansions that have it
  set_id     a technical id as primary key and expansion_mask (npc_spellclick_spell, spell_area): the content is the
             key; equal contents of several expansions are one row (smallest id kept; a new content gets the next id)
The own data of a recycled id (meta_recycled_id: overrides, child rows, translations of the entity) is cut along its
lineages (D49). Tables without expansion_mask and the meta_* tables are never normalized: the audit checks them.

The intent of the update, per group and key, is what each core reads: either the stored rows after its SQL (read
like tools/cmdb_read.py, which refuses a state with no single meaning: two overrides or two versions of one key for
one expansion, an override outside its base, unknown bits), or the rows of the view <table>_by_expansion when the
update writes through it (materialize_view: one row per key and expansion, column expansion_code = meta_expansion.code).
"""
from __future__ import annotations

import sqlite3
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT)]
import pattern_a  # noqa: E402
from cmdb_read import CmdbReader, CmdbReadError  # noqa: E402
from generator.floats import f32_key  # noqa: E402
from generator.merge_sets import merge_rows  # noqa: E402
from generator.reader import BIT, EXPS  # noqa: E402

VIEW_SUFFIX = "_by_expansion"
VIEW_COLUMN = "expansion_code"
CHUNK = 500


class NormalizeError(ValueError):
    """The rows written by an update have no single meaning, or cannot be stored canonically."""


@dataclass
class Child:
    table: str
    cols: tuple[str, ...]              # every column but expansion_mask
    pk: tuple[str, ...]
    key: tuple[str, ...]               # logical key: primary key without expansion_mask
    link: dict[str, str]               # child column -> header column (expansion_mask excluded)


@dataclass
class Group:
    kind: str                          # A, versioned, unit, set, set_id
    table: str                         # the base, header or table
    key: tuple[str, ...]               # logical key columns of `table` (set_id: the content columns)
    cols: tuple[str, ...]              # columns of `table` but expansion_mask
    pk: tuple[str, ...]
    owner: str | None = None           # Pattern A table whose own data these rows are (lineages, D49)
    children: list[Child] = field(default_factory=list)
    members: dict[str, tuple[str, ...]] = field(default_factory=dict)   # storage table -> its columns giving the key


def _info(conn, t):
    info = list(conn.execute(f'PRAGMA table_info("{t}")'))
    cols = tuple(r[1] for r in info)
    pk = tuple(r[1] for r in sorted((r for r in info if r[5]), key=lambda r: r[5]))
    fks: dict[int, list] = {}
    for fk in conn.execute(f'PRAGMA foreign_key_list("{t}")'):
        fks.setdefault(fk[0], []).append((fk[2], fk[3], fk[4]))
    return cols, pk, list(fks.values())


def classify(conn: sqlite3.Connection, schema: str = "main") -> dict[str, Group]:
    """{group table: Group} of every table an update can touch that the normalization recomputes."""
    tables = sorted(r[0] for r in conn.execute(f"SELECT name FROM {schema}.sqlite_master WHERE type = 'table' "
                                               "AND name NOT LIKE 'sqlite_%'"))
    every = set(tables)
    info = {t: _info(conn, t) for t in tables}
    pattern = {t: info[t][1][0] for t in tables if t + "_override" in every}
    links: dict[str, list] = {}                         # header -> [(child, {child col: header col})]
    for t in tables:
        for fk in info[t][2]:
            if any(c == "expansion_mask" for _, c, _ in fk):
                links.setdefault(fk[0][0], []).append((t, {c: h for _, c, h in fk if c != "expansion_mask"}))
    child_of = {c: h for h, lst in links.items() for c, _ in lst}

    def owner(t):
        cols, pk, fks = info[t]
        if t.endswith("_override") and t[:-9] in pattern:
            return t[:-9]
        for fk in fks:
            if len(fk) == 1 and fk[0][1] == pk[0] and fk[0][0] in pattern and fk[0][2] == pattern[fk[0][0]]:
                return fk[0][0]
        return None

    groups: dict[str, Group] = {}
    for t, k in pattern.items():
        cols, pk, _ = info[t]
        groups[t] = Group("A", t, (k,), tuple(c for c in cols if c != "expansion_mask"), pk,
                          members={t: (k,), t + "_override": (k,)})
    for t in tables:
        cols, pk, _ = info[t]
        if t in groups or t.startswith("meta_") or "expansion_mask" not in cols or t in child_of or (
                t.endswith("_override") and t[:-9] in pattern):
            continue
        rest = tuple(c for c in cols if c != "expansion_mask")
        if t in links:
            key = tuple(c for c in pk if c != "expansion_mask")
            g = Group("unit", t, key, rest, pk, owner(t), members={t: key})
            for c, link in links[t]:
                ccols, cpk, _ = info[c]
                if set(link.values()) != set(key):
                    raise ValueError(f"{c}: its link to {t} is not the logical key of {t}")
                back = {h: cc for cc, h in link.items()}
                g.children.append(Child(c, tuple(x for x in ccols if x != "expansion_mask"), cpk,
                                        tuple(x for x in cpk if x != "expansion_mask"), link))
                g.members[c] = tuple(back[h] for h in key)
            groups[t] = g
        elif "expansion_mask" in pk:
            key = tuple(c for c in pk if c != "expansion_mask")
            groups[t] = Group("versioned", t, key, rest, pk, owner(t), members={t: key})
        elif pk == ("id",):
            key = tuple(c for c in rest if c != "id")
            groups[t] = Group("set_id", t, key, rest, pk, owner(t), members={t: key})
        else:
            if set(rest) != set(pk):
                raise ValueError(f"{t}: expansion_mask outside a primary key that is not the whole row")
            groups[t] = Group("set", t, pk, rest, pk, owner(t), members={t: pk})
    return groups


def members(groups: dict[str, Group]) -> dict[str, tuple[Group, tuple[str, ...]]]:
    """{storage table: (its group, its columns giving the group key)}."""
    return {t: (g, cols) for g in groups.values() for t, cols in g.members.items()}


def view_columns(conn, g: Group) -> list[tuple[str, str, bool]]:
    """(name, declared type, NOT NULL) of the columns of the view of a group, expansion_code excluded."""
    if g.kind == "unit":
        raise NormalizeError(f"no view {g.table}{VIEW_SUFFIX}: {g.table} and its child rows "
                             f"({', '.join(c.table for c in g.children)}) are versioned as a whole; write their rows")
    keep = set(g.key) if g.kind in ("set", "set_id") else set(g.cols)
    return [(r[1], r[2], bool(r[3])) for r in conn.execute(f'PRAGMA table_info("{g.table}")') if r[1] in keep]


def materialize_view(conn, schema: str, db: CmdbReader, g: Group) -> int:
    """Create <schema>.<table>_by_expansion: one row per key and expansion, the values as that core reads them."""
    cols = view_columns(conn, g)
    codes = db.expansions()
    defs = [f'{VIEW_COLUMN} TEXT NOT NULL CHECK ({VIEW_COLUMN} IN ({", ".join(repr(c) for c in codes)}))']
    defs += [f'"{c}" {typ}' + (" NOT NULL" if nn else "") for c, typ, nn in cols]
    if g.kind != "set_id":
        defs.append(f'PRIMARY KEY ({VIEW_COLUMN}, {", ".join(chr(34) + k + chr(34) for k in g.key)})')
    name = g.table + VIEW_SUFFIX
    conn.execute(f'CREATE TABLE {schema}."{name}" ({", ".join(defs)})')
    names = [c for c, _, _ in cols]
    n = 0
    for code, bit in codes.items():
        rows = [(code,) + tuple(r[c] for c in names) for r in db.rows(g.table, bit)]
        conn.executemany(f'INSERT INTO {schema}."{name}" VALUES ({", ".join("?" * (len(names) + 1))})', rows)
        n += len(rows)
    return n


def _same(a, b) -> bool:
    return a == b and type(a) is type(b)


class Normalizer:
    def __init__(self, conn: sqlite3.Connection, path: Path | str, groups: dict[str, Group],
                 original: Path | str | None = None, view_schema: str = "upd") -> None:
        """conn: read-write connection on the base `path`, no transaction open, the SQL of the update committed;
        original: the base before the update, whose meta_* tables (expansions, override bits, columns without object,
        lineages) the normalization reads, and against which values written where a column has no object are
        counted."""
        self.conn, self.path, self.groups = conn, Path(path), groups
        self.original = Path(original) if original else None
        self.view_schema = view_schema
        self.db = CmdbReader(self.path)
        self.meta = CmdbReader(self.original or self.path)       # meta_* tables: those of the original base
        self.letter = {}
        for code, bit in self.meta.expansions().items():
            e = next((x for x, b in BIT.items() if b == bit), None)
            if e is None:
                raise NormalizeError(f"expansion {code} (bit {bit}) is unknown to the normalization")
            self.letter[bit] = e
        self.codes = {code: self.letter[bit] for code, bit in self.meta.expansions().items()}
        self.warnings: list[str] = []

    # ------------------------------------------------------------------ reading

    def _rows(self, table: str, keycols, keys, exp=None, schema: str = "main") -> list[dict]:
        """Rows of `table` whose key (keycols) is in `keys`: stored rows (exp None), or as the core of `exp` reads
        them (CmdbReader)."""
        keys = set(keys)
        firsts = sorted({k[0] for k in keys}, key=repr)
        out = []
        for i in range(0, len(firsts), CHUNK):
            part = firsts[i:i + CHUNK]
            where = f'"{keycols[0]}" IN ({", ".join("?" * len(part))})'
            if exp is None:
                cur = self.conn.execute(f'SELECT * FROM {schema}."{table}" WHERE {where}', part)
                names = [d[0] for d in cur.description]
                got = [dict(zip(names, r)) for r in cur]
            else:
                got = self.db.rows(table, exp, where, part)
            out += [r for r in got if tuple(r[c] for c in keycols) in keys]
        return out

    def _all(self, table: str, exp=None) -> list[dict]:
        if exp is not None:
            return self.db.rows(table, exp)
        cur = self.conn.execute(f'SELECT * FROM "{table}"')
        names = [d[0] for d in cur.description]
        return [dict(zip(names, r)) for r in cur]

    def _keyed(self, rows, keycols, where: str) -> dict:
        out = {}
        for r in rows:
            k = tuple(r[c] for c in keycols)
            if k in out:
                raise NormalizeError(f"{where}: two rows for {dict(zip(keycols, k))} in one expansion (overlapping "
                                     "versions: no single meaning)")
            out[k] = r
        return out

    def intent_storage(self, g: Group, keys) -> dict[str, dict]:
        """{expansion initial: {key: what the core reads}} from the stored rows, read like a core."""
        out = {}
        try:
            for bit, e in self.letter.items():
                if g.kind == "set_id":
                    n = Counter(tuple(r[c] for c in g.key) for r in self._all(g.table, bit))
                    dup = [k for k in keys if n[k] > 1]
                    if dup:
                        raise NormalizeError(f"{g.table}: the same content twice in expansion {e} (overlapping "
                                             f"rows: no single meaning): {dict(zip(g.key, dup[0]))}")
                    out[e] = {k: True for k in keys if n[k]}
                    continue
                rows = self._keyed(self._rows(g.table, g.key, keys, bit), g.key, g.table)
                if g.kind == "set":
                    out[e] = {k: True for k in rows}
                elif g.kind == "unit":
                    unit = {k: (r, {}) for k, r in rows.items()}
                    for c in g.children:
                        ccols = g.members[c.table]
                        crows = self._keyed(self._rows(c.table, ccols, keys, bit), c.key, c.table)
                        for ck, r in crows.items():
                            k = tuple(r[cc] for cc in ccols)
                            if k not in unit:
                                raise NormalizeError(f"{c.table}: rows of {dict(zip(g.key, k))} in expansion {e} "
                                                     f"without their {g.table} row")
                            unit[k][1].setdefault(c.table, {})[ck] = r
                    out[e] = unit
                else:
                    out[e] = rows
        except CmdbReadError as ex:
            raise NormalizeError(f"no single meaning: {ex}") from ex
        return out

    def intent_view(self, g: Group, keys) -> dict[str, dict]:
        """{expansion initial: {key: row}} from the view <table>_by_expansion."""
        name = g.table + VIEW_SUFFIX
        out = {e: {} for e in self.letter.values()}
        for r in self._rows(name, g.key, keys, schema=self.view_schema):
            e = self.codes[r.pop(VIEW_COLUMN)]
            k = tuple(r[c] for c in g.key)
            if g.kind == "set_id" and k in out[e]:
                raise NormalizeError(f"{name}: the same content twice in expansion {e}: {k}")
            out[e][k] = True if g.kind in ("set", "set_id") else r
        return out

    # ------------------------------------------------------------------ canonical rows

    def _lineages(self, g: Group) -> dict:
        return pattern_a.lineages(self.meta.conn, g.owner) if g.owner else {}

    def _split(self, g: Group, lin: dict, row: dict, col: str) -> list[int]:
        return pattern_a.split_mask(row["expansion_mask"], lin.get(row[col])) if g.owner else [row["expansion_mask"]]

    def canonical(self, g: Group, intent: dict[str, dict]) -> dict[str, list[dict]]:
        """{storage table: canonical rows} of the keys of `intent`."""
        lin = self._lineages(g)
        if g.kind == "A":
            per_exp = {e: {k[0]: r for k, r in intent.get(e, {}).items()} for e in EXPS}
            base, ovr = pattern_a.storage(self.meta, g.table, per_exp)
            return {g.table: base, g.table + "_override": ovr}
        if g.kind == "versioned":
            rows = merge_rows({e: list(intent.get(e, {}).values()) for e in EXPS}, list(g.cols),
                              lambda *a, **k: None)
            return {g.table: [{**r, "expansion_mask": m} for r in rows for m in self._split(g, lin, r, g.key[0])]}
        if g.kind in ("set", "set_id"):                  # one row per fact (content), its mask = where it is
            masks: dict = {}
            for e in EXPS:
                for k in intent.get(e, {}):
                    masks[k] = masks.get(k, 0) | BIT[e]
            return {g.table: [{**dict(zip(g.key, k)), "expansion_mask": m} for k, m in masks.items()]}
        # unit: header + children equal (floats as float32) -> one version
        out = {g.table: []} | {c.table: [] for c in g.children}
        keys = sorted({k for e in EXPS for k in intent.get(e, {})}, key=repr)
        for k in keys:
            groups: dict = {}
            for e in EXPS:
                if k not in intent.get(e, {}):
                    continue
                head, kids = intent[e][k]
                sig = (tuple(f32_key(head[c]) for c in g.cols),
                       tuple(tuple(sorted((tuple(f32_key(r[cc]) for cc in c.cols) for r in kids.get(c.table, {}).values()),
                                          key=repr)) for c in g.children))
                m, _ = groups.get(sig, (0, None))
                groups[sig] = (m | BIT[e], (head, kids))      # the most recent expansion's writing is kept
            for m, (head, kids) in groups.values():
                for part in (pattern_a.split_mask(m, lin.get(head[g.key[0]])) if g.owner else [m]):
                    out[g.table].append({**{c: head[c] for c in g.cols}, "expansion_mask": part})
                    for c in g.children:
                        for r in kids.get(c.table, {}).values():
                            out[c.table].append({**{cc: r[cc] for cc in c.cols}, "expansion_mask": part})
        return out

    # ------------------------------------------------------------------ writing

    def _sync(self, table: str, old: list[dict], new: list[dict], counts: Counter) -> None:
        """Write `new` in place of `old` (rows of the same keys), by primary key: the rows that change only."""
        pk = [r[1] for r in sorted((r for r in self.conn.execute(f'PRAGMA table_info("{table}")') if r[5]),
                                   key=lambda r: r[5])]
        cols = [r[1] for r in self.conn.execute(f'PRAGMA table_info("{table}")')]
        a = {tuple(r[c] for c in pk): r for r in old}
        b = {tuple(r[c] for c in pk): r for r in new}
        if len(b) != len(new):
            raise NormalizeError(f"{table}: two canonical rows share a primary key")
        where = " AND ".join(f'"{c}" = ?' for c in pk)
        for k in sorted(a.keys() - b.keys(), key=repr):
            self.conn.execute(f'DELETE FROM "{table}" WHERE {where}', k)
            counts["delete"] += 1
        for k in sorted(a.keys() & b.keys(), key=repr):
            diff = [c for c in cols if not _same(a[k].get(c), b[k].get(c))]
            if diff:
                self.conn.execute(f'UPDATE "{table}" SET {", ".join(chr(34) + c + chr(34) + " = ?" for c in diff)} '
                                  f"WHERE {where}", [b[k].get(c) for c in diff] + list(k))
                counts["update"] += 1
        for k in sorted(b.keys() - a.keys(), key=repr):
            row = b[k]
            names = [c for c in cols if c in row]
            self.conn.execute(f'INSERT INTO "{table}" ({", ".join(chr(34) + c + chr(34) for c in names)}) '
                              f'VALUES ({", ".join("?" * len(names))})', [row[c] for c in names])
            counts["insert"] += 1

    def _stored(self, g: Group, keys) -> dict[str, list[dict]]:
        if g.kind == "set_id":
            return {g.table: [r for r in self._all(g.table) if tuple(r[c] for c in g.key) in keys]}
        return {t: self._rows(t, cols, keys) for t, cols in g.members.items()}

    def _ids(self, g: Group, stored: list[dict], new: list[dict]) -> None:
        """set_id: the smallest stored id of each content, the next free ids for new contents."""
        have: dict = {}
        for r in stored:
            k = tuple(r[c] for c in g.key)
            have[k] = min(have.get(k, r["id"]), r["id"])
        nxt = (self.conn.execute(f'SELECT MAX(id) FROM "{g.table}"').fetchone()[0] or 0) + 1
        for r in sorted(new, key=lambda r: repr(tuple(r[c] for c in g.key))):
            k = tuple(r[c] for c in g.key)
            if k in have:
                r["id"] = have[k]
            else:
                r["id"], nxt = nxt, nxt + 1

    def warn_absent(self, g: Group, keys, intent) -> None:
        """Values written through a view in a column without object for that expansion: ignored, counted."""
        if g.kind != "A" or not self.original:
            return
        absent = pattern_a.absent_columns(self.meta.conn, g.table)
        if not absent:
            return
        ordered = sorted(keys)
        with CmdbReader(self.original) as before:
            n = 0
            for bit, e in self.letter.items():
                cols = [c for c, bits in absent.items() if bit in bits]
                if not cols:
                    continue
                old = {}
                for i in range(0, len(ordered), CHUNK):
                    part = [k[0] for k in ordered[i:i + CHUNK]]
                    for r in before.rows(g.table, bit, f'"{g.key[0]}" IN ({", ".join("?" * len(part))})', part):
                        old[(r[g.key[0]],)] = r
                for k, r in intent.get(e, {}).items():
                    if k in old:
                        n += sum(1 for c in cols if not _same(r[c], old[k][c]))
        if n:
            self.warnings.append(f"{g.table}{VIEW_SUFFIX}: {n} value(s) written in columns without object in their "
                                 "expansion (meta_absent_column): no core reads them, ignored")

    def normalize(self, touched: dict[str, set], views: set[str] = frozenset()) -> dict[str, Counter]:
        """Recompute the canonical storage of the touched keys ({group table: {key tuple}}); the groups in `views`
        read their intent from their view. One transaction; foreign keys checked at its end."""
        try:
            return self._normalize(touched, views)
        finally:
            self.db.close()
            self.meta.close()

    def _normalize(self, touched: dict[str, set], views) -> dict[str, Counter]:
        plan = []
        for t in sorted(touched):
            g, keys = self.groups[t], set(touched[t])
            if not keys:
                continue
            intent = self.intent_view(g, keys) if t in views else self.intent_storage(g, keys)
            if t in views:
                self.warn_absent(g, keys, intent)
            new = self.canonical(g, intent)
            old = self._stored(g, keys)
            if g.kind == "set_id":
                self._ids(g, old[g.table], new[g.table])
            plan.append((g, old, new))
        counts: dict[str, Counter] = {}
        self.conn.execute("BEGIN")
        try:
            self.conn.execute("PRAGMA defer_foreign_keys = ON")
            for g, old, new in plan:
                for t, rows in new.items():
                    self._sync(t, old.get(t, []), rows, counts.setdefault(t, Counter()))
            bad = self.conn.execute("PRAGMA foreign_key_check").fetchall()
            if bad:
                raise NormalizeError(f"the normalized rows break {len(bad)} foreign key(s), e.g. {bad[:3]}")
            self.conn.execute("COMMIT")
        except BaseException:
            self.conn.execute("ROLLBACK")
            raise
        return {t: c for t, c in counts.items() if c}
