"""Stage 3, versioned tables (Pattern B, D19): identical rows of several expansions become
one row with their expansion_mask; rows that differ are different versions.

Floats are compared as float32 (D20); the kept writing is the one of the most recent
expansion (R-F32-EQ when the writings differ, only possible for DOUBLE / DECIMAL sources:
FLOAT values are already written one way, D30).
"""
from __future__ import annotations

from .floats import f32_key
from .reader import ABSENT, BIT, EXPS


def fill_absent(rows: list[dict], defaults: dict) -> None:
    """A column the source of this expansion does not have takes its default (0 unless given)."""
    for r in rows:
        for c, v in r.items():
            if v is ABSENT:
                r[c] = defaults.get(c, 0)


def _key(values: tuple) -> tuple:
    return tuple(f32_key(v) for v in values) if any(type(v) is float for v in values) else values


def merge_rows(per_exp: dict[str, list[dict]], cols: list[str], rule) -> list[dict]:
    """Rows equal on `cols` (floats as float32) across expansions -> one row with an expansion_mask."""
    mask: dict[tuple, int] = {}
    kept: dict[tuple, tuple] = {}
    for e in EXPS:
        seen = set()
        for r in per_exp.get(e, []):
            values = tuple(r[c] for c in cols)
            key = _key(values)
            if key in seen:
                rule("R-DUP", e, 1, "merge")
                continue
            seen.add(key)
            mask[key] = mask.get(key, 0) | BIT[e]
            old = kept.get(key)
            if old is not None and old != values:
                rule("R-F32-EQ", e, 1, "versioned row")
            kept[key] = values               # the most recent expansion's writing wins
    out = []
    for key, m in mask.items():
        d = dict(zip(cols, kept[key]))
        d["expansion_mask"] = m
        out.append(d)
    return out


def write(ctx, table: str, per_exp: dict[str, list[dict]], defaults: dict | None = None) -> int:
    """Fill absent columns, merge across expansions, insert into `table`."""
    for e in EXPS:
        fill_absent(per_exp[e], defaults or {})
    cols = [c for c in ctx.out.cols[table] if c != "expansion_mask"]
    return ctx.out.insert(table, merge_rows(per_exp, cols, ctx.rule))


def identity(ctx, table: str, key_set: str) -> int:
    """Identity table (PK only, target of the FKs): every key of `key_set`, all expansions."""
    return ctx.out.insert(table, [{ctx.out.cols[table][0]: i} for i in ctx.keys.union(key_set)])
