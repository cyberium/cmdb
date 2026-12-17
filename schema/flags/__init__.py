"""Semantic flag registry of cmdb (D7, D20): one semantic bit = one meaning, projected per expansion.

The registry is declarative data (creature.py, objects.py, misc.py, spell.py, masks.py; format in
model.py). This module gathers it and exposes the API the generator plugs into:

    from schema.flags import to_semantic, to_legacy, validate, REGISTRY
    sem = to_semantic("creature_template.npc_flags", "v", {"NpcFlags": 0x4})    # vendor -> bit 7
    to_legacy("creature_template.npc_flags", "w", sem)                         # {'NpcFlags': 0x80}
    validate("creature_template.npc_flags", "v", sem)                          # [] when valid for 1.12

    row_to_semantic("creature_template", "w", legacy_row)   # every flag column of a cmdb table at once

Semantic values are Python ints (bits 0..62, stored as BIGINT); None stands for a legacy "inherit"
sentinel (spawn templates: -1). Legacy values are dicts {legacy column: int}.
Docs and census: docs/FLAGS.md (python3 -I schema/flags/report.py). Tests: tests/test_flags.py.
"""
from __future__ import annotations

from collections import Counter

from . import creature, masks, misc, objects, spell
from .creature import RUNTIME_STATES, STATIC_DUPLICATES  # noqa: F401  (audit lists, D31 Q4 / Q7)
from .model import EXPANSIONS, MAX_BIT, STATUSES, STORED, Domain, Field, Flag, FlagError, Proj  # noqa: F401

DOMAIN_LIST: list[Domain] = [*creature.DOMAINS, *objects.DOMAINS, *misc.DOMAINS, *spell.DOMAINS, *masks.DOMAINS]
REGISTRY: dict[str, Domain] = {}
for _d in DOMAIN_LIST:
    if _d.name in REGISTRY:
        raise ValueError(f"duplicate domain {_d.name}")
    REGISTRY[_d.name] = _d

# Domains whose semantic value differs from the legacy value in at least one expansion (the others
# are stored as is: identity on every stored bit). The generator must convert these.
REMAPPED = sorted(n for n, d in REGISTRY.items()
                  if any(p.bit != fl.sem or d.fields[e][p.field].kind != "bits" or p.field != d.main_field(e)
                         for fl in d.flags if fl.sem is not None for e, ps in fl.proj.items() for p in ps
                         if fl.stored_in(e)))


def domain(name: str) -> Domain:
    try:
        return REGISTRY[name]
    except KeyError:
        raise KeyError(f"unknown flag domain {name!r}; known: {', '.join(sorted(REGISTRY))}") from None


def to_semantic(name: str, exp: str, legacy: dict[str, int | None], dropped: Counter | None = None) -> int | None:
    """Legacy values of one expansion -> semantic value. Raises FlagError on a bit without status
    (D7). Bits of deprecated_noop flags are dropped and counted in `dropped` (domain, exp, flag)."""
    return domain(name).to_semantic(exp, legacy, dropped)


def to_legacy(name: str, exp: str, value: int | None) -> dict[str, int | None]:
    """Semantic value -> legacy values of one expansion (flags absent from it are not projected)."""
    return domain(name).to_legacy(exp, value)


def validate(name: str, exp: str, value: int | None) -> list[str]:
    """Problems of a semantic value for one expansion: undefined bit, flag absent from the expansion
    (unless inert), several flags in a single-value legacy field. Empty list = valid."""
    return domain(name).validate(exp, value)


def relevant_mask(name: str, exp: str) -> int:
    """Semantic bits projected into this expansion: compare two expansions' values on these bits only."""
    return domain(name).relevant_mask(exp)


def domains_of_table(table: str) -> list[Domain]:
    """Flag domains of one cmdb table (by the cmdb table name: 'creature_template', 'spell'...)."""
    return [d for d in DOMAIN_LIST if d.name.rsplit(".", 1)[0] == table]


def row_to_semantic(table: str, exp: str, legacy_row: dict[str, int | None],
                    dropped: Counter | None = None) -> dict[str, int | None]:
    """Every flag column of a cmdb table from one legacy row {legacy column: value} -> {cmdb column: value}.
    Domains whose legacy columns are all missing from the row are skipped."""
    out = {}
    for d in domains_of_table(table):
        cols = d.fields.get(exp, {})
        if cols and any(c in legacy_row for c in cols):
            out[d.name.rsplit(".", 1)[1]] = d.to_semantic(exp, {c: legacy_row.get(c) for c in cols}, dropped)
    return out


def row_to_legacy(table: str, exp: str, semantic_row: dict[str, int | None]) -> dict[str, int | None]:
    """Inverse of row_to_semantic: {cmdb column: value} -> {legacy column: value}."""
    out: dict[str, int | None] = {}
    for d in domains_of_table(table):
        col = d.name.rsplit(".", 1)[1]
        if col in semantic_row:
            out.update(d.to_legacy(exp, semantic_row[col]))
    return out


LEGACY_KIND = {"bits": "bit", "bool": "bool", "enum": "value", "enum0": "value"}


def legacy_value(kind: str, bit: int) -> int:
    """meta_flag_legacy.legacy_value: what the flag adds to its legacy column (D47: no shift in SQL); bit 63 in two's
    complement (signed BIGINT, the out/sources convention for BIGINT UNSIGNED)."""
    v = 1 << bit if kind == "bit" else 1 if kind == "bool" else bit
    return v - (1 << 64) if v >= 1 << 63 else v
EXP_BIT = {"v": 1, "t": 2, "w": 4}


def meta_rows(names=None) -> dict[str, list[dict]]:
    """Rows of the registry tables of the DDL (meta_flag_bit, meta_flag_legacy, meta_flag_absence), for the
    domains in `names` (default: all):
      meta_flag_bit      one row per numbered semantic flag: bit, name, default status, meaning;
      meta_flag_legacy   one row per projection (legacy column, kind bit/value/bool, legacy bit or value) with
                         the status of the flag in that expansion; bit_index NULL for flags never stored
                         (deprecated_noop / reserved: traces R-FLAG-NOOP);
      meta_flag_absence  one row per numbered flag and expansion it is absent from: 'reject' (a value of that
                         expansion holding it is invalid) or 'inert' (column absent from the expansion, D31 Q1)."""
    out: dict[str, list[dict]] = {"meta_flag_bit": [], "meta_flag_legacy": [], "meta_flag_absence": []}
    for d in DOMAIN_LIST:
        if names is not None and d.name not in names:
            continue
        table, column = d.name.rsplit(".", 1)
        key = {"table_name": table, "column_name": column}
        for fl in d.flags:
            if fl.sem is not None:
                out["meta_flag_bit"].append({**key, "bit_index": fl.sem, "flag_name": fl.name, "bit_value": 1 << fl.sem,
                                             "status": fl.status, "meaning": fl.meaning})
                for e in EXPANSIONS:
                    policy = d.absent_policy(fl, e)
                    if policy:
                        out["meta_flag_absence"].append({**key, "bit_index": fl.sem, "expansion_bit": EXP_BIT[e],
                                                         "absent_policy": policy})
            for e, ps in fl.proj.items():
                for p in ps:
                    f = d.fields[e][p.field]
                    kind = LEGACY_KIND[f.kind]
                    out["meta_flag_legacy"].append({**key, "expansion_bit": EXP_BIT[e], "legacy_column": f"{f.table}.{f.column}",
                                                    "legacy_kind": kind, "legacy_bit": p.bit, "legacy_value": legacy_value(kind, p.bit),
                                                    "flag_name": fl.name, "bit_index": fl.sem,
                                                    "bit_value": None if fl.sem is None else 1 << fl.sem, "status": fl.status_in(e)})
    return out
