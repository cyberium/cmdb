"""Semantic flags (D7, D20, D31): the only place the generator talks to the flag registry (schema/flags).

Every flag column of cmdb is a registry domain ("table.column", docs/FLAGS.md). Builders call:

    Flags.value(domain, e, row)      semantic value from the legacy columns of a source row (dict);
                                     ABSENT when the column does not apply to e (inert, D31 Q1)
    Flags.fn(domain)                 the same as a mapping fn (value, exp, row) for Normalizer.rows
    Flags.spell_attribute_columns()  (cmdb column, legacy column) of the spell attribute words
    Flags.write_registry(out)        meta_flag_bit / meta_flag_legacy / meta_flag_absence (meta_rows())

Every value is checked while generating: round trip to_legacy(to_semantic(x)) == x on the legacy bits the
domain owns, every difference being a dropped deprecated_noop bit (rule R-FLAG-NOOP, counted per flag) or the
D20 "no restriction" form of a race / class mask (R-MASK-ALL); then validate() for its expansion. A bit
without status, a flag absent from the expansion but set in its projection, or a failed round trip raises
FlagError: the build stops (D7). write_registry also fails if a flag column of the output database was never
converted (a column copied raw).
"""
from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

from .reader import ABSENT

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from schema import flags as F  # noqa: E402
from schema.flags import spell as F_spell  # noqa: E402
from schema.flags.model import FlagError  # noqa: E402,F401

# Registry domains without a cmdb column in V1.1 (table dropped): never written.
NOT_IN_SCHEMA = {"unit_condition.flags": "table unit_condition dropped in V1.1 (D4)"}


class Flags:
    def __init__(self, sources, rule) -> None:
        self.rule = rule
        self.used: set[str] = set()
        self.checked: Counter = Counter()          # (domain, exp) -> values converted and checked
        self._cache: dict = {}                     # (domain, exp, legacy values) -> (semantic value, rules)

    # ------------------------------------------------------------ conversion

    def value(self, name: str, e: str, row: dict):
        """Semantic value of domain `name` in expansion e, read from the legacy columns of `row`."""
        d = F.domain(name)
        self.used.add(name)
        if not d.applies(e):
            return ABSENT                          # column absent from e and inert: "does not apply" (D24, D31 Q1)
        fields = d.fields.get(e)
        if not fields:
            return 0                               # absent from e, exact (absent = reject): nothing set
        legacy = {}
        for col in fields:
            v = row.get(col, ABSENT)
            if v is ABSENT:
                raise FlagError(f"{name}: legacy column {e}.{col} missing from the source row")
            legacy[col] = v
        return self._convert(d, e, legacy)

    def _convert(self, d, e: str, legacy: dict):
        key = (d.name, e, tuple(legacy.items()))
        hit = self._cache.get(key)
        if hit is None:
            dropped: Counter = Counter()
            sem = d.to_semantic(e, legacy, dropped)
            problems = d.round_trip_problems(e, legacy) + d.validate(e, sem)
            if problems:
                raise FlagError(f"{legacy}: " + "; ".join(problems[:3]))
            rules = []
            for (dom, ex, flag), n in dropped.items():
                if flag.endswith(":mirror_mismatch"):
                    raise FlagError(f"{dom}: {ex} mirrors of {flag.split(':')[0]} differ: {legacy}")
                rules.append(("R-MASK-ALL" if flag.startswith(":") else "R-FLAG-NOOP", ex, n, f"{dom}.{flag.lstrip(':')}"))
            if sem is not None and (len(legacy) > 1 or next(iter(legacy.values())) != sem):
                rules.append(("R-FLAG", e, 1, d.name))
            hit = self._cache[key] = (sem, tuple(rules))
        sem, rules = hit
        for r in rules:                            # same value, same rules: counted per converted value
            self.rule(*r)
        self.checked[(d.name, e)] += 1
        return sem

    def fn(self, name: str):
        """Mapping fn (value, exp, source row) -> semantic value, for Normalizer.rows."""
        F.domain(name)
        self.used.add(name)
        return lambda v, e, r: self.value(name, e, r)

    def convert(self, name: str, e: str, legacy_col: str, value: int):
        """Semantic value of one legacy column value."""
        return self.value(name, e, {legacy_col: value})

    def spell_attribute_columns(self) -> list[tuple[str, str]]:
        """(cmdb column of `spell`, legacy column of spell_template) for every attribute word."""
        return list(F_spell.LEGACY.items()) + [("attributes_server", "AttributesServerside")]

    # ------------------------------------------------------------ registry tables

    def write_registry(self, out) -> None:
        """meta_flag_bit, meta_flag_legacy, meta_flag_absence for the flag columns of the output database.
        Fails if one of them was never converted by a builder (copied raw)."""
        names = []
        for d in F.DOMAIN_LIST:
            table, column = d.name.rsplit(".", 1)
            if d.name in NOT_IN_SCHEMA:
                continue
            if column not in out.cols.get(table, ()):
                raise FlagError(f"registry domain {d.name}: no such column in the schema")
            names.append(d.name)
        raw = [n for n in names if n not in self.used]
        if raw:
            raise FlagError(f"flag columns never converted by the generator (copied raw?): {raw}")
        rows = F.meta_rows(set(names))
        for r in rows["meta_flag_bit"]:
            r["meaning"] = r["meaning"] or None
        for table in ("meta_flag_bit", "meta_flag_legacy", "meta_flag_absence"):
            out.insert(table, rows[table])
