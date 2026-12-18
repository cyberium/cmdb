"""Bit census of the legacy flag columns in the sources (out/sources, read-only).

    bit_counts("w", "creature_template", "UnitFlags")   # -> {bit: rows having it set}
    rows("w", "creature_template", ["Entry", "UnitFlags"])  # iterator over source rows
"""
from __future__ import annotations

import sqlite3
import sys
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import sources as src  # noqa: E402


@lru_cache(maxsize=None)
def conn(exp: str) -> sqlite3.Connection:
    return src.connect(exp)


@lru_cache(maxsize=None)
def has_column(exp: str, table: str, column: str) -> bool:
    return column in src.columns(conn(exp), table)


def _qualified(table: str) -> str:
    schema, tbl = src.split_table(table)
    return f'"{schema}"."{tbl}"'


@lru_cache(maxsize=None)
def bit_counts(exp: str, table: str, column: str, where: str | None = None) -> dict[int, int]:
    """Rows having each bit (0..63) set; negative values are read as 64-bit two's complement."""
    if not has_column(exp, table, column):
        return {}
    sums = ", ".join(f'SUM(("{column}" >> {b}) & 1)' for b in range(64))
    cond = f" WHERE {where}" if where else ""
    row = conn(exp).execute(f"SELECT {sums} FROM {_qualified(table)}{cond}").fetchone()
    return {b: int(n) for b, n in enumerate(row) if n}


@lru_cache(maxsize=None)
def value_counts(exp: str, table: str, column: str) -> dict[int, int]:
    """Distinct values -> rows (for enum-like columns and sentinels)."""
    if not has_column(exp, table, column):
        return {}
    q = f'SELECT "{column}", COUNT(*) FROM {_qualified(table)} GROUP BY 1'
    return {v: n for v, n in conn(exp).execute(q)}


def row_count(exp: str, table: str) -> int:
    schema, tbl = src.split_table(table)
    if not src.columns(conn(exp), table):
        return 0
    return conn(exp).execute(f"SELECT COUNT(*) FROM {_qualified(table)}").fetchone()[0]


def rows(exp: str, table: str, columns: list[str], where: str | None = None):
    """Source rows (tuples in `columns` order); missing columns read as None."""
    present = [c for c in columns if has_column(exp, table, c)]
    if not present:
        return
    cond = f" WHERE {where}" if where else ""
    q = f"SELECT {', '.join(chr(34) + c + chr(34) for c in present)} FROM {_qualified(table)}{cond}"
    pos = {c: i for i, c in enumerate(present)}
    for r in conn(exp).execute(q):
        yield tuple(r[pos[c]] if c in pos else None for c in columns)
