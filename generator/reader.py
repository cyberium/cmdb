"""Stage 1, read side: the source databases of out/sources/, read-only.

`fetch` returns the rows of a source table as dicts. A requested column that the
table of this expansion does not have is ABSENT ("does not apply", never NULL).
Values of FLOAT and DECIMAL columns (types of `_mysql_columns`) are written the D30 way
when read, so every later comparison sees one writing per float32: the cores read every
non-integer column as a float (`Field::GetFloat`, `GetDouble` is never used), so the
DECIMAL(40,20) positions and rotations carry nothing beyond their float32.
"""
from __future__ import annotations

import sys
from pathlib import Path

from .floats import shortest_f32

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import sources as src  # noqa: E402  (tools/sources.py: the only list of source paths)

EXPS = src.EXPANSIONS
BIT = src.BIT
ABSENT = object()          # column absent from the source of this expansion


class Sources:
    def __init__(self, rule) -> None:
        self.rule = rule
        self.conn = {e: src.connect(e) for e in EXPS}
        self._cols: dict = {}
        self._floats: dict = {}

    def cols(self, e: str, table: str) -> list[str]:
        k = (e, table)
        if k not in self._cols:
            self._cols[k] = src.columns(self.conn[e], table)
        return self._cols[k]

    def has_table(self, e: str, table: str) -> bool:
        return bool(self.cols(e, table))

    def count(self, e: str, table: str) -> int:
        return self.conn[e].execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] if self.has_table(e, table) else 0

    def keys(self, e: str, sql: str) -> set:
        return {r[0] for r in self.conn[e].execute(sql)}

    def float_cols(self, e: str, table: str) -> set[str]:
        """Columns declared FLOAT, DOUBLE or DECIMAL in the MySQL source (read as float32 by the cores, D30)."""
        k = (e, table)
        if k not in self._floats:
            schema, tbl = src.split_table(table)
            self._floats[k] = {r[0] for r in self.conn[e].execute(
                f'SELECT column_name FROM "{schema}"._mysql_columns WHERE table_name = ? AND (column_type LIKE ? '
                f'OR column_type LIKE ? OR column_type LIKE ?)', (tbl, "float%", "double%", "decimal%"))}
        return self._floats[k]

    def defaults(self, e: str, table: str) -> dict:
        """MySQL default of each column of `table` as a Python value (None for NULL or no default)."""
        k = ("default", e, table)
        if k not in self._cols:
            schema, tbl = src.split_table(table)
            d = {}
            for c, typ, nullable, dv in self.conn[e].execute(
                    f'SELECT column_name, column_type, nullable, column_default FROM "{schema}"._mysql_columns '
                    f'WHERE table_name = ?', (tbl,)):
                numeric = typ.startswith(("float", "double", "decimal")) or "int" in typ.split("(")[0].split()[0]
                if (dv is None or dv == "NULL") and not nullable and numeric:
                    d[c] = 0                    # NOT NULL number without DEFAULT: MySQL's implicit default
                elif dv is None or dv == "NULL":
                    d[c] = None
                elif typ.startswith(("float", "double", "decimal")):
                    d[c] = float(dv)
                elif "int" in typ.split("(")[0]:
                    d[c] = int(dv)
                else:
                    d[c] = dv.strip("'")
            self._cols[k] = d
        return self._cols[k]

    def empty_slot(self, e: str, table: str, row: dict, cols) -> bool:
        """True if every present column of one array slot of `row` is at its legacy default (a TEXT column without
        default: '' or NULL); the slot is then not stored and counted under R-EMPTYSLOT ('<table> slot')."""
        dflt = self.defaults(e, table)
        for c in cols:
            v, d = row[c], dflt.get(c)
            if v is ABSENT:
                continue
            if not (v == d or (d is None and v in (None, ""))):
                return False
        self.rule("R-EMPTYSLOT", e, 1, f"{table.rpartition('.')[2]} slot")
        return True

    def fetch(self, e: str, table: str, cols: list[str], where: str = "") -> list[dict]:
        """Rows of `table` as dicts, in source order; FLOAT / DECIMAL values written the D30 way (rule R-D30)."""
        have = self.cols(e, table)
        if not have:
            return []
        present = [c for c in cols if c in have]
        absent = [c for c in cols if c not in have]
        floats = [i for i, c in enumerate(present) if c in self.float_cols(e, table)]
        schema, _, tbl = table.rpartition(".")
        sel = ", ".join(f'"{c}"' for c in present) or "1"
        q = f'SELECT {sel} FROM {schema + "." if schema else ""}"{tbl}" {where} ORDER BY rowid'
        out = []
        changed = 0
        for row in self.conn[e].execute(q):
            if floats:
                row = list(row)
                for i in floats:
                    v = row[i]
                    if v is not None:
                        w = shortest_f32(v)
                        changed += w != v
                        row[i] = w
            d = dict(zip(present, row))
            for c in absent:
                d[c] = ABSENT
            out.append(d)
        self.rule("R-D30", e, changed, tbl)
        return out
