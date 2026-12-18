"""Write an update of a Pattern A table (creature_template, gameobject_template, item_template, quest_template, spell,
creature, gameobject) from the values wanted per expansion, in the canonical form of the format.

    from pattern_a import rewrite
    sql = rewrite("out/db.sqlite", "creature_template", {(448, "w"): {"unit_flags": lambda old: old & ~32768}})
    # -> list of SQL statements; a value may be a function of the current value

A change is stated as the core of one expansion reads it: (key, expansion) -> {column: new value, or a function of
the current value}. The tool reads the
current values of the touched entities in every expansion (tools/cmdb_read.py), applies the changes, recomputes the
canonical storage with the generator's own merge (generator/merge_entities.py: base = values of the most recent
expansion, one override per group of expansions that differ, columns without object never overridden), and writes
the smallest SQL that goes from the stored rows to that storage: UPDATE of the base columns that change; DELETE,
INSERT or UPDATE of override rows. Checked by `tools/updates.py check` (audit, canonical form) and
`tools/updates.py effect` (what each core reads before and after).
"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT)]
import export_sql  # noqa: E402
from cmdb_read import CmdbReader  # noqa: E402
from generator.merge_entities import merge, same_value  # noqa: E402
from generator.reader import ABSENT  # noqa: E402

EXPS = ("v", "t", "w")
BIT = {"v": 1, "t": 2, "w": 4}
BOOK = ("expansion_mask", "override_mask", "override_mask_2")


def _lit(v, typ: str = "", where: str = "value") -> str:
    """SQL literal of a value; with the declared type of its column, a value of another type is refused (TypeError)
    instead of being converted by SQLite (a number written into a text column...)."""
    if v is None:
        return "NULL"
    kind = export_sql._kind(typ) if typ else ("text" if isinstance(v, str) else "double" if isinstance(v, float)
                                              else "int")
    return export_sql.formatter(kind, "postgresql", where)(v)


def rewrite(base: Path | str, table: str, changes: dict) -> list[str]:
    db = CmdbReader(base)
    conn = db.conn
    if db.kind(table) != "A":
        raise ValueError(f"{table} is not a Pattern A table")
    (pk,) = db.primary_key(table)
    cols = [c for c in db.columns(table) if c != "expansion_mask"]
    keys = sorted({k for k, _ in changes})
    absent = {}
    for c, b in conn.execute("SELECT column_name, expansion_bit FROM meta_absent_column WHERE table_name = ?", (table,)):
        absent.setdefault(c, set()).add(b)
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
    for e in EXPS:                                       # columns without object: never overridden (D24)
        for r in per_exp[e].values():
            for c, bits in absent.items():
                if BIT[e] in bits:
                    r[c] = ABSENT
    base_new, ovr_new = merge(per_exp, cols, pk, lambda *a, **k: None, table)
    bits = db.override_bits(table)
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
        diff = [c for c in cols if c != pk and not (same_value(b[c], old[c]) and type(b[c]) is type(old[c]))]
        if diff:
            out.append(f'UPDATE {table} SET {", ".join(f"{c} = {lit(c, b[c])}" for c in diff)} WHERE {pk} = {b[pk]};')
    stored_ovr = {}
    for r in conn.execute(f'SELECT * FROM "{table}_override" WHERE "{pk}" IN ({", ".join(map(str, keys))})'):
        d = dict(zip(ocols, r))
        stored_ovr[(d[pk], d["expansion_mask"])] = d
    new_ovr = {}
    for o in ovr_new:
        words = [0, 0]
        for c in o["_diff"]:
            w, bit = bits[c]
            words[w - 1] |= 1 << bit
        row = {c: None for c in ocols}
        row.update({pk: o[pk], "expansion_mask": o["expansion_mask"], "override_mask": words[0]})
        if "override_mask_2" in ocols:
            row["override_mask_2"] = words[1]
        row.update(o["_diff"])
        new_ovr[(o[pk], o["expansion_mask"])] = row
    for key in sorted(stored_ovr.keys() - new_ovr.keys()):
        out.append(f"DELETE FROM {table}_override WHERE {pk} = {key[0]} AND expansion_mask = {key[1]};")
    for key in sorted(new_ovr.keys() & stored_ovr.keys()):
        old, new = stored_ovr[key], new_ovr[key]
        diff = [c for c in ocols if c not in (pk, "expansion_mask") and not (old[c] == new[c] and type(old[c]) is type(new[c]))]
        if diff:
            out.append(f'UPDATE {table}_override SET {", ".join(f"{c} = {lit(c, new[c])}" for c in diff)} '
                       f"WHERE {pk} = {key[0]} AND expansion_mask = {key[1]};")
    for key in sorted(new_ovr.keys() - stored_ovr.keys()):
        row = {c: v for c, v in new_ovr[key].items() if v is not None or c in BOOK}
        out.append(f'INSERT INTO {table}_override ({", ".join(row)}) VALUES '
                   f'({", ".join(lit(c, v) for c, v in row.items())});')
    return out
