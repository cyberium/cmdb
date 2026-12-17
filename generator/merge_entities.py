"""Stage 3, the 7 wide tables (Pattern A, D19 / D24): one canonical row + sparse overrides.

The base row holds the values of the most recent expansion having the key; every
other expansion whose values differ gets an override row (expansions with the same
differences share one row, `expansion_mask`), with the explicit mask of the
overridden columns (`override_mask`, `override_mask_2`), so an override may set NULL.
A column absent from the source of an expansion is "does not apply" for it: never
overridden. Floats are compared as float32 (D20).
"""
from __future__ import annotations

from .floats import f32_key
from .reader import ABSENT, BIT, EXPS


def same_value(a, b) -> bool:
    if type(a) is float or type(b) is float:
        if a is None or b is None:
            return a is b
        return f32_key(float(a)) == f32_key(float(b))
    return a == b


def merge(per_exp: dict[str, dict], cols: list[str], pk: str, rule, table: str = "") -> tuple[list[dict], list[dict]]:
    """per_exp: {exp: {key: row}} -> (base rows, override rows {pk, expansion_mask, _diff})."""
    base_rows, ovr_rows = [], []
    keys = set()
    for e in EXPS:
        keys |= set(per_exp[e])
    cand = [c for c in cols if c != pk]
    for k in sorted(keys):
        present = [e for e in EXPS if k in per_exp[e]]
        top = present[-1]
        base = dict(per_exp[top][k])
        for c in cols:   # absent in the base expansion: the most recent expansion that has it, else 0
            if base[c] is ABSENT:
                for e in reversed(present):
                    if per_exp[e][k][c] is not ABSENT:
                        base[c] = per_exp[e][k][c]
                        break
                else:
                    base[c] = 0
        base["expansion_mask"] = sum(BIT[e] for e in present)
        base_rows.append(base)
        groups: dict[tuple, int] = {}          # float32 view of the differences -> mask
        written: dict[tuple, tuple] = {}       # same key -> differences as written (latest expansion)
        for e in present[:-1]:
            r = per_exp[e][k]
            diff = []
            for c in cand:
                v = r[c]
                if v is ABSENT:
                    continue
                if same_value(v, base[c]):
                    if v != base[c]:
                        rule("R-F32-EQ", e, 1, table)
                    continue
                diff.append((c, v))
            if diff:
                diff = tuple(diff)
                key = tuple((c, f32_key(v)) for c, v in diff)
                if key in written and written[key] != diff:
                    rule("R-F32-EQ", e, 1, table)
                groups[key] = groups.get(key, 0) | BIT[e]
                written[key] = diff
        for key, m in groups.items():
            ovr_rows.append({pk: k, "expansion_mask": m, "_diff": dict(written[key])})
    return base_rows, ovr_rows


def override_row(table: str, base_cols: list[str], o: dict, override_bits: dict) -> dict:
    """Override row: overridden columns set, every other column NULL, masks of the overridden columns."""
    d = {c: None for c in base_cols}
    d.update({c: o[c] for c in o if c != "_diff"})
    d.update(o["_diff"])
    words = [0, 0]
    for c in o["_diff"]:
        w, b = override_bits[(table, c)]
        words[w - 1] |= 1 << b
    d["override_mask"], d["override_mask_2"] = words
    return d


def write(ctx, table: str, per_exp: dict[str, dict], pk: str) -> tuple[list[dict], list[dict]]:
    """Merge and insert `table` and `table`_override."""
    cols = [c for c in ctx.out.cols[table] if c != "expansion_mask"]
    base, ovr = merge(per_exp, cols, pk, ctx.rule, table)
    ctx.out.insert(table, base)
    ctx.out.insert(table + "_override", [override_row(table, cols, o, ctx.out.override_bits) for o in ovr])
    return base, ovr
