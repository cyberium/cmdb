"""Stage 2: normalization rules on values, and the column mapping of a source table.

Value rules (each one counted, D26): 0 -> NULL (R-NULL0), '' -> NULL (R-EMPTY),
non-zero boolean -> 1 (R-BOOL), reference to a key absent from the same expansion ->
NULL (R-ORPHAN-REF) or row dropped (R-ORPHAN-ROW). Condition and equipment ids go
through the content-addressed remaps (remap.py).

`rows(table, mapping)` reads one source table in every expansion and maps it:
mapping = {target column: (source column or None, fn(value, exp, source row))};
a fn returning DROP drops the row.
"""
from __future__ import annotations

from .reader import ABSENT, EXPS

DROP = object()            # returned by a mapping fn: the row is not kept


def same(v, e, r):
    return v


class Normalizer:
    def __init__(self, sources, keys, rule) -> None:
        self.src = sources
        self.keys = keys
        self.rule = rule
        self.ids = None                    # remap.IdRemap, set once conditions and equipment are built

    # ------------------------------------------------------------ value rules

    def z(self, v, e, detail):
        """0 -> NULL for an optional reference or a 'no restriction' mask."""
        if v is ABSENT:
            return ABSENT
        if v in (0, None):
            if v == 0:
                self.rule("R-NULL0", e, 1, detail)
            return None
        return v

    def txt(self, v, e, detail, nullable=True):
        if v is ABSENT or v is None:
            return v
        if v == "" and nullable:
            self.rule("R-EMPTY", e, 1, detail)
            return None
        return v

    def ref(self, v, name, e, detail):
        """Optional reference: NULL if 0; NULL (counted) if absent from this expansion."""
        if v is ABSENT or v is None:
            return v
        if v == 0:
            self.rule("R-NULL0", e, 1, detail)
            return None
        if v not in self.keys[name][e]:
            self.rule("R-ORPHAN-REF", e, 1, detail)
            return None
        return v

    def cond(self, v, e, detail):
        return self.ids.cond(v, e, detail)

    def equip(self, v, e, detail):
        return self.ids.equip(v, e, detail)

    # ------------------------------------------------------------ mapping fns: fn(value, exp, row)

    def need(self, name, detail):
        """Mandatory reference: drop the row if the key is absent from the same expansion."""
        def fn(v, e, r):
            if v not in self.keys[name][e]:
                self.rule("R-ORPHAN-ROW", e, 1, detail)
                return DROP
            return v
        return fn

    def opt(self, name, detail):
        return lambda v, e, r: self.ref(v, name, e, detail)

    def nullz(self, detail):
        return lambda v, e, r: self.z(v, e, detail)

    def ntext(self, detail):
        return lambda v, e, r: self.txt(v, e, detail)

    def boolv(self, detail, positive=True):
        """R-BOOL: a value read as a boolean stored as 0 / 1. `positive`: read with Field::GetBool() (`x > 0`, a
        negative value reads false); else read as `x != 0` (SQLStorage 'l' = GetUInt32() > 0, `!!GetUInt8()`)."""
        def fn(v, e, r):
            if v in (0, 1, ABSENT, None):
                return v
            self.rule("R-BOOL", e, 1, detail)
            return int(v > 0) if positive else int(v != 0)
        return fn

    def condition(self, detail):
        return lambda v, e, r: self.cond(v, e, detail)

    # ------------------------------------------------------------ one source table

    def rows(self, src_table, mapping, where="", unread=()):
        """Per-expansion mapped rows of a source table ({exp: [dict]}).
        `unread`: expansions whose core never reads this table (rows counted R-UNREAD, not kept)."""
        per = {}
        srccols = sorted({s for s, _ in mapping.values() if s})
        for e in EXPS:
            if e in unread:
                self.rule("R-UNREAD", e, self.src.count(e, src_table), src_table)
                per[e] = []
                continue
            out = []
            for r in self.src.fetch(e, src_table, srccols, where):
                d = {}
                for tcol, (scol, fn) in mapping.items():
                    v = r[scol] if scol else None
                    if fn:
                        v = fn(v, e, r)
                    if v is DROP:
                        break
                    d[tcol] = v
                else:
                    out.append(d)
            per[e] = out
        return per
