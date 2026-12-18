"""Canonical storage of the Pattern A tables (creature_template, gameobject_template, item_template, quest_template,
spell, creature, gameobject), computed with the generator's own merge.

    from pattern_a import storage, rewrite
    base_rows, override_rows = storage(reader, "creature_template", per_exp)   # canonical rows of these entities
    sql = rewrite("out/db.sqlite", "creature_template", {(448, "w"): {"unit_flags": lambda old: old & ~32768}})

storage(): from the values each core reads ({expansion initial: {key: row}}, tools/cmdb_read.py), the rows the format
stores: base = values of the most recent expansion having the key, one override per group of expansions that differ
(generator/merge_entities.py), columns without object for an expansion (meta_absent_column) never overridden, an
override that meets two lineages of a recycled id split into one row per lineage (D49, meta_recycled_id). It is the
Pattern A part of the normalization of updates (tools/canonical.py, D66).

rewrite(): the smallest SQL that goes from the stored rows to the canonical storage after the changes asked, stated as
the core of one expansion reads it: (key, expansion) -> {column: new value, or a function of the current value}.
Presence (expansion_mask of the base row) does not change here.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT)]
import export_sql  # noqa: E402
from cmdb_read import CmdbReader  # noqa: E402
from generator.merge_entities import merge  # noqa: E402
from generator.reader import ABSENT, BIT, EXPS  # noqa: E402

BOOK = ("expansion_mask", "override_mask", "override_mask_2")


def lineages(conn, table: str) -> dict:
    """{entity id: [expansion masks of its lineages]} of the recycled ids of `table` (meta_recycled_id)."""
    out: dict = {}
    for i, m in conn.execute("SELECT entity_id, expansion_mask FROM meta_recycled_id WHERE table_name = ? "
                             "ORDER BY entity_id, lineage", (table,)):
        out.setdefault(i, []).append(m)
    return out


def split_mask(mask: int, lineage_masks) -> list[int]:
    """A mask cut along the lineages of a recycled id (D49): one part per lineage it meets, plus the bits outside every
    lineage; [mask] when it meets at most one."""
    if not lineage_masks:
        return [mask]
    parts = [lm & mask for lm in lineage_masks if lm & mask]
    rest = mask & ~sum(set(lineage_masks))
    if rest:
        parts.append(rest)
    return parts if len(parts) > 1 else [mask]


def absent_columns(conn, table: str) -> dict[str, set[int]]:
    """{column: expansion bits where it has no object} (meta_absent_column)."""
    out: dict[str, set[int]] = {}
    for c, b in conn.execute("SELECT column_name, expansion_bit FROM meta_absent_column WHERE table_name = ?", (table,)):
        out.setdefault(c, set()).add(b)
    return out


def storage(db: CmdbReader, table: str, per_exp: dict[str, dict]) -> tuple[list[dict], list[dict]]:
    """Canonical (base rows, override rows) of the entities of per_exp = {expansion initial: {key: row}}; every row holds
    every column of the table (expansion_mask ignored). Rows are dicts of the stored columns, override rows complete
    (NULL where not overridden, override_mask / override_mask_2 set)."""
    if db.kind(table) != "A":
        raise ValueError(f"{table} is not a Pattern A table")
    (pk,) = db.primary_key(table)
    cols = [c for c in db.columns(table) if c != "expansion_mask"]
    absent = absent_columns(db.conn, table)
    data = {}
    for e in EXPS:                      # columns without object: never overridden (D24)
        data[e] = {}
        for k, r in per_exp.get(e, {}).items():
            row = {c: r[c] for c in cols}
            for c, bits in absent.items():
                if BIT[e] in bits:
                    row[c] = ABSENT
            data[e][k] = row
    base_rows, ovr = merge(data, cols, pk, lambda *a, **k: None, table)
    bits = db.override_bits(table)
    ocols = db.columns(table + "_override")
    lin = lineages(db.conn, table)
    out = []
    for o in ovr:
        words = [0, 0]
        for c in o["_diff"]:
            w, bit = bits[c]
            words[w - 1] |= 1 << bit
        for m in split_mask(o["expansion_mask"], lin.get(o[pk])):
            row = {c: None for c in ocols}
            row.update({pk: o[pk], "expansion_mask": m, "override_mask": words[0]})
            if "override_mask_2" in ocols:
                row["override_mask_2"] = words[1]
            row.update(o["_diff"])
            out.append(row)
    return base_rows, out


def _lit(v, typ: str = "", where: str = "value") -> str:
    """SQL literal of a value; with the declared type of its column, a value of another type is refused (TypeError)
    instead of being converted by SQLite (a number written into a text column...)."""
    if v is None:
        return "NULL"
    kind = export_sql._kind(typ) if typ else ("text" if isinstance(v, str) else "double" if isinstance(v, float)
                                              else "int")
    return export_sql.formatter(kind, "postgresql", where)(v)


def _same(a, b) -> bool:
    return a == b and type(a) is type(b)


def rewrite(base: Path | str, table: str, changes: dict) -> list[str]:
    db = CmdbReader(base)
    conn = db.conn
    if db.kind(table) != "A":
        raise ValueError(f"{table} is not a Pattern A table")
    (pk,) = db.primary_key(table)
    cols = [c for c in db.columns(table) if c != "expansion_mask"]
    keys = sorted({k for k, _ in changes})
    absent = absent_columns(conn, table)
    per_exp = {e: {} for e in EXPS}
    for i in range(0, len(keys), 500):
        part = keys[i:i + 500]
        where = f'"{pk}" IN ({", ".join(map(str, part))})'
        for e in EXPS:
            for r in db.rows(table, e, where):
                per_exp[e][r[pk]] = r
    for (k, e), new in changes.items():
        if k not in per_exp[e]:
            raise ValueError(f"{table} {pk} = {k} is not present in expansion {e}")
        for c, v in new.items():
            if c not in cols or c == pk:
                raise ValueError(f"{table}.{c}: not a column that can change")
            if BIT[e] in absent.get(c, ()):
                raise ValueError(f"{table}.{c} has no object in expansion {e}")
            per_exp[e][k][c] = v(per_exp[e][k][c]) if callable(v) else v
    base_new, ovr_new = storage(db, table, per_exp)
    ocols = db.columns(table + "_override")
    types = {r[1]: r[2].upper() for r in conn.execute(f'PRAGMA table_info("{table}_override")')}
    lit = lambda c, v: _lit(v, types.get(c, ""), f"{table}.{c}")  # noqa: E731
    out = []
    stored_base = {r[0]: dict(zip(db.columns(table), r)) for r in conn.execute(
        f'SELECT * FROM "{table}" WHERE "{pk}" IN ({", ".join(map(str, keys))})')}
    for b in base_new:
        old = stored_base[b[pk]]
        if b["expansion_mask"] != old["expansion_mask"]:
            raise ValueError(f"{table} {pk} = {b[pk]}: the presence changes, out of scope of this tool")
        diff = [c for c in cols if c != pk and not _same(b[c], old[c])]
        if diff:
            out.append(f'UPDATE {table} SET {", ".join(f"{c} = {lit(c, b[c])}" for c in diff)} WHERE {pk} = {b[pk]};')
    stored_ovr = {}
    for r in conn.execute(f'SELECT * FROM "{table}_override" WHERE "{pk}" IN ({", ".join(map(str, keys))})'):
        d = dict(zip(ocols, r))
        stored_ovr[(d[pk], d["expansion_mask"])] = d
    new_ovr = {(o[pk], o["expansion_mask"]): o for o in ovr_new}
    for key in sorted(stored_ovr.keys() - new_ovr.keys()):
        out.append(f"DELETE FROM {table}_override WHERE {pk} = {key[0]} AND expansion_mask = {key[1]};")
    for key in sorted(new_ovr.keys() & stored_ovr.keys()):
        old, new = stored_ovr[key], new_ovr[key]
        diff = [c for c in ocols if c not in (pk, "expansion_mask") and not _same(old[c], new[c])]
        if diff:
            out.append(f'UPDATE {table}_override SET {", ".join(f"{c} = {lit(c, new[c])}" for c in diff)} '
                       f"WHERE {pk} = {key[0]} AND expansion_mask = {key[1]};")
    for key in sorted(new_ovr.keys() - stored_ovr.keys()):
        row = {c: v for c, v in new_ovr[key].items() if v is not None or c in BOOK}
        out.append(f'INSERT INTO {table}_override ({", ".join(row)}) VALUES '
                   f'({", ".join(lit(c, v) for c, v in row.items())});')
    db.close()
    return out
