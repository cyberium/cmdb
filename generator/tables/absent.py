"""meta_absent_column (D24, D48): the cmdb columns "without object" for an expansion, machine-readable.

A column is without object for expansion e when no source column that the core of e reads feeds it: every source
column that the coverage matrix (generator/data/column-coverage.tsv, kept up to date with the DDL and the sources by
tools/coverage.py, a step of tools/check.py) maps to it, as kept (`kept`) or as a flag (`flag`), is absent from the
source of e, or belongs to a table that the core of e never reads (schema/capability.UNREAD_TABLES, D71). Columns
fed by no source column (keys made by cmdb, masks, ids) are not listed. The core of e has nothing to read there; such
a column is never overridden for e (D24, value_check.spec_override_scope).
"""
from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path

from schema import capability as CAP

from ..reader import BIT, EXPS

COVERAGE = Path(__file__).resolve().parent.parent.parent / "generator/data/column-coverage.tsv"


def build(ctx) -> None:
    presence: dict[str, int] = defaultdict(int)
    with COVERAGE.open(encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            if r["status"] not in ("kept", "flag"):
                continue
            unread = CAP.UNREAD_TABLES.get(r["source_table"], "")
            bits = sum(BIT[e] for e, ch in zip(EXPS, r["presence_vtw"]) if ch == e[0] and e[0] not in unread)
            for target in r["target_or_reason"].split(", "):
                presence[target] |= bits
    rows = []
    for target, bits in sorted(presence.items()):
        table, _, column = target.partition(".")
        if column not in ctx.out.cols.get(table, ()):
            raise ValueError(f"coverage matrix target {target} is not a column of the schema")
        rows += [{"table_name": table, "column_name": column, "expansion_bit": BIT[e]} for e in EXPS if not bits & BIT[e]]
    ctx.out.insert("meta_absent_column", rows)
