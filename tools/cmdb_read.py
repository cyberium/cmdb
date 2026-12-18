"""Reference reader of cmdb: the rows the core of ONE expansion reads (docs/ARCHITECTURE.md § 2,
tests/format_guide.md). Shared library of the checks, and the model of the future core loaders.

    from cmdb_read import CmdbReader
    with CmdbReader("out/cmdb.sqlite") as db:
        db.expansions()                              # {'vanilla': 1, 'tbc': 2, 'wotlk': 4} (meta_expansion)
        db.rows("creature_template", "v")            # effective rows of vanilla (Pattern A: base + overrides)
        db.keyed("gameobject_template_data", "t", ("gameobject_id", "data_index"))
        db.remap("conditions", "w")                  # legacy id -> cmdb id (meta_id_remap: changed ids only)

An expansion is given as a bit (1, 2, 4...), a code of meta_expansion ('vanilla') or its initial ('v').
Three kinds of tables, told apart by the schema alone (kind()):
  Pattern A   <t> + <t>_override (the 7 wide tables). For expansion bit b: the base rows with
             expansion_mask & b, then the override row whose expansion_mask & b (at most one per key);
             each column whose bit is set in override_mask / override_mask_2 (contract: meta_override_column)
             takes the override value, NULL included. Exactly the two queries of a core loader:
                 SELECT * FROM <t> WHERE (expansion_mask & :b) != 0
                 SELECT * FROM <t>_override WHERE (expansion_mask & :b) != 0
  versioned  any other table with an expansion_mask column (identity + version, sets, ordered lists):
             the rows with expansion_mask & b; at most one row per logical key and bit (non-overlap).
  plain      no expansion_mask (registries, content-addressed `conditions` and `creature_equipment`):
             every row; the rows that reference them carry the mask.
A column absent from the source of an expansion "does not apply" there (D24): the reader returns the base
value, the core of that expansion simply has no such column to read. The reader never guesses: an override
outside its base mask, two overrides or two versions of one key for one expansion, an override column
without a bit, an override bit without a column, or an expansion bit absent from meta_expansion (D24) in a
row it reads raise CmdbReadError.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

INITIAL = {"v": "vanilla", "t": "tbc", "w": "wotlk"}


class CmdbReadError(Exception):
    """The database breaks the versioning model (overlapping overrides or versions, unknown column bit)."""


class CmdbReader:
    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)
        if not self.path.exists():
            raise FileNotFoundError(self.path)
        self.conn = sqlite3.connect(f"file:{self.path}?mode=ro", uri=True)
        self.tables = {r[0] for r in self.conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        self._cols: dict[str, list[str]] = {}
        self._notnull: dict[str, set[str]] = {}
        self._pk: dict[str, list[str]] = {}
        self._obits: dict[str, dict[str, tuple[int, int]]] = {}
        self._remap: dict = {}
        self._exp = None

    def __enter__(self) -> "CmdbReader":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def close(self) -> None:
        self.conn.close()

    # ------------------------------------------------------------------ expansions

    def expansions(self) -> dict[str, int]:
        """{code: bit} of meta_expansion (a new expansion is a new row there, D24)."""
        if self._exp is None:
            self._exp = dict(self.conn.execute("SELECT code, expansion_bit FROM meta_expansion ORDER BY expansion_bit"))
        return self._exp

    def bit(self, exp) -> int:
        """Bit of an expansion given as a bit, a code of meta_expansion or its initial."""
        if isinstance(exp, int):
            if exp not in self.expansions().values():
                raise CmdbReadError(f"unknown expansion bit {exp}")
            return exp
        code = INITIAL.get(exp, exp)
        try:
            return self.expansions()[code]
        except KeyError:
            raise CmdbReadError(f"unknown expansion {exp!r}; known: {', '.join(self.expansions())}") from None

    # ------------------------------------------------------------------ schema

    def columns(self, table: str) -> list[str]:
        if table not in self._cols:
            info = list(self.conn.execute(f'PRAGMA table_info("{table}")'))
            if not info:
                raise CmdbReadError(f"no table {table}")
            self._cols[table] = [r[1] for r in info]
            self._notnull[table] = {r[1] for r in info if r[3]}
            self._pk[table] = [r[1] for r in sorted((r for r in info if r[5]), key=lambda r: r[5])]
        return self._cols[table]

    def nullable(self, table: str, column: str) -> bool:
        self.columns(table)
        return column not in self._notnull[table]

    def primary_key(self, table: str) -> list[str]:
        self.columns(table)
        return self._pk[table]

    def kind(self, table: str) -> str:
        """'A' (Pattern A), 'versioned' (expansion_mask column) or 'plain'."""
        if table + "_override" in self.tables:
            return "A"
        return "versioned" if "expansion_mask" in self.columns(table) else "plain"

    def override_bits(self, table: str) -> dict[str, tuple[int, int]]:
        """column -> (mask word 1 or 2, bit index): the contract of meta_override_column."""
        if table not in self._obits:
            self._obits[table] = {c: (w, b) for c, w, b in self.conn.execute(
                "SELECT column_name, mask_word, bit_index FROM meta_override_column WHERE table_name = ?", (table,))}
        return self._obits[table]

    # ------------------------------------------------------------------ rows

    def rows(self, table: str, exp, where: str = "", params=()) -> list[dict]:
        """Rows of `table` as read by the core of expansion `exp`. `where` (SQL without WHERE) filters the
        rows; for a Pattern A table it applies to the base and the override alike, so use key columns only."""
        b = self.bit(exp)
        kind = self.kind(table)
        cols = self.columns(table)
        sel = ", ".join(f'"{c}"' for c in cols)
        if kind == "plain":
            q = f'SELECT {sel} FROM "{table}"' + (f" WHERE {where}" if where else "")
            return [dict(zip(cols, r)) for r in self.conn.execute(q, params)]
        cond = f"(expansion_mask & {b}) != 0" + (f" AND ({where})" if where else "")
        rows = [dict(zip(cols, r)) for r in self.conn.execute(f'SELECT {sel} FROM "{table}" WHERE {cond}', params)]
        known = sum(self.expansions().values())
        bad = [r["expansion_mask"] for r in rows if r["expansion_mask"] & ~known]
        if bad:
            raise CmdbReadError(f"{table}: expansion_mask {bad[0]} has bits absent from meta_expansion (D24)")
        if kind == "versioned":
            return rows
        return self._apply_overrides(table, b, rows, where, params)

    def _apply_overrides(self, table: str, b: int, rows: list[dict], where: str, params) -> list[dict]:
        (key,) = self.primary_key(table)
        by_key = {r[key]: r for r in rows}
        otable = table + "_override"
        ocols = self.columns(otable)
        bits = self.override_bits(table)
        unknown = [c for c in ocols if c not in bits and c not in (key, "expansion_mask", "override_mask", "override_mask_2")]
        if unknown:
            raise CmdbReadError(f"{otable}: columns without override bit {unknown}")
        sel = ", ".join(f'"{c}"' for c in ocols)
        q = f'SELECT {sel} FROM "{otable}" WHERE (expansion_mask & {b}) != 0' + (f" AND ({where})" if where else "")
        seen = set()
        for r in self.conn.execute(q, params):
            o = dict(zip(ocols, r))
            k = o[key]
            if k in seen:
                raise CmdbReadError(f"{otable}: two overrides of {key} = {k} for expansion bit {b}")
            seen.add(k)
            base = by_key.get(k)
            if base is None:
                raise CmdbReadError(f"{otable}: override of {key} = {k} for bit {b}, absent from the base mask")
            m1, m2 = o["override_mask"] or 0, o.get("override_mask_2") or 0
            declared = [0, 0]
            for w, bit in bits.values():
                declared[w - 1] |= 1 << bit
            if m1 & ~declared[0] or m2 & ~declared[1] or o["expansion_mask"] & ~sum(self.expansions().values()):
                raise CmdbReadError(f"{otable}: {key} = {k} sets override bits without a column of meta_override_column "
                                    f"or expansion bits absent from meta_expansion")
            for col, (w, bit) in bits.items():
                if ((m1 if w == 1 else m2) >> bit) & 1:
                    base[col] = o[col]
        return rows

    def keyed(self, table: str, exp, key, where: str = "", params=()) -> dict:
        """{key tuple: row} for one expansion; raises CmdbReadError if two rows share a key (overlap)."""
        key = tuple(key)
        out = {}
        for r in self.rows(table, exp, where, params):
            k = tuple(r[c] for c in key)
            if k in out:
                raise CmdbReadError(f"{table}: two rows for {dict(zip(key, k))} in expansion bit {self.bit(exp)}")
            out[k] = r
        return out

    # ------------------------------------------------------------------ ids

    def remap(self, source_table: str, exp) -> dict[int, int]:
        """Legacy id -> cmdb id for one legacy table and expansion (meta_id_remap holds changed ids only)."""
        k = (source_table, self.bit(exp))
        if k not in self._remap:
            self._remap[k] = dict(self.conn.execute(
                "SELECT source_id, target_id FROM meta_id_remap WHERE source_table = ? AND expansion_bit = ?", k))
        return self._remap[k]

    def remap_id(self, source_table: str, exp, legacy_id):
        """cmdb id of one legacy id (unchanged when absent from meta_id_remap); None stays None."""
        if legacy_id is None:
            return None
        return self.remap(source_table, exp).get(legacy_id, legacy_id)
