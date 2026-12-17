"""Tests of the semantic flag registry (schema/flags), on the real sources (out/sources, read-only).

    python3 -I tests/test_flags.py        # summary per domain and expansion, exit 1 on failure
    python3 -m pytest tests/test_flags.py

1. the registry is consistent (bits 0..62, one line per legacy bit, stored flags have a bit);
2. the enumerator names quoted by the registry exist in each core at the declared bit, and every
   single-bit enumerator of a registered enum is quoted (a new enumerator in a core fails here);
3. a flag absent from an expansion is never projected into it;
4. round trip on 100 % of the source rows of every domain and expansion:
   to_legacy(to_semantic(x)) == x, except the bits of deprecated_noop flags (declared rule
   R-FLAG-NOOP, counted per flag) and the D20 "no restriction" form of race / class masks (R-MASK-ALL),
   and every semantic value is valid for its expansion (Domain.round_trip_problems: the generator runs
   the same check on every value it writes).
5. a legacy column shared by two domains (UnitFlags 0x1000 = pvp_flags.pvp in v/t, D31 Q2) is split
   without overlap or gap; a domain absent from an expansion is inert there unless declared exact (D31 Q1).
6. the non-injective rules carry their proof (D34, schema/capability_flags): R-FLAG-NOOP only in server-only
   fields, each with FLAG_NOOP_PROOF; each D20 canonical form with MASK_ALL_PROOF; every pinned line still holds.
"""
from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from schema import flags as F  # noqa: E402
from schema.flags import census, cpp  # noqa: E402
from schema.flags.model import EXPANSIONS, MAX_BIT, FlagError  # noqa: E402


# --- 1. consistency ---------------------------------------------------------------------------------

def test_registry_consistency():
    problems = []
    for d in F.DOMAIN_LIST:
        for fl in d.flags:
            if fl.sem is not None and not 0 <= fl.sem <= MAX_BIT:
                problems.append(f"{d.name}.{fl.name}: bit {fl.sem}")
            for e in EXPANSIONS:
                if fl.proj.get(e) and e in fl.inert:
                    problems.append(f"{d.name}.{fl.name}: projected and inert in {e}")
        for e, fields in d.fields.items():
            tables = {f.table for f in fields.values()}
            if len(tables) != 1:
                problems.append(f"{d.name}: {e} fields from several tables {tables}")
    assert not problems, problems


def test_shared_columns_and_absence():
    """Shared legacy columns: disjoint masks covering 32 bits, each side naming the other; absence policies."""
    problems = []
    for d in F.DOMAIN_LIST:
        for e, fields in d.fields.items():
            for c, f in fields.items():
                if f.mask is None:
                    continue
                other = F.REGISTRY.get(f.shared or "")
                g = other.fields.get(e, {}).get(c) if other else None
                if g is None or g.table != f.table or g.shared != d.name or g.mask is None:
                    problems.append(f"{d.name}: {e}.{c} shared with {f.shared!r}, not reciprocal")
                elif f.mask & g.mask or (f.mask | g.mask) != 0xFFFFFFFF:
                    problems.append(f"{d.name}: {e}.{c} masks {f.mask:#x} / {g.mask:#x} overlap or leave a gap")
        for e in EXPANSIONS:
            if e not in d.fields and d.absent == "inert" and not d.inert_in(e):
                problems.append(f"{d.name}: {e} should be inert")
    # D31 Q1 / Q2: pvp_flags exact everywhere, unit_flags_2 / item_flags_2 / attributes_ex_5..7 inert where absent
    assert F.domain("creature_template.pvp_flags").applies("v") and F.domain("creature_spawn_addon.pvp_flags").applies("t")
    assert F.domain("creature_template.unit_flags_2").inert_in("t") and F.domain("spell.attributes_ex_7").inert_in("v")
    assert not problems, problems


# --- 2. enumerator names and coverage --------------------------------------------------------------

def _enum_index(d, e: str) -> dict[int, set[str]]:
    """Legacy key (bit, or value for enum fields) -> enumerator names of the domain's enums in core e."""
    main = d.fields[e][d.main_field(e)]
    at: dict[int, set[str]] = {}
    for en in d.enums.get(e, ()):
        if main.kind in ("enum", "enum0"):
            items = cpp.enum_values(e, en).items()
            items = [(v, n) for v, n in items if v != 0 or main.kind == "enum0"]
        elif d.id_offset is not None:
            items = [(v - d.id_offset, n) for v, n in cpp.enum_values(e, en).items() if 0 <= v - d.id_offset < 64]
        else:
            items = cpp.single_bits(e, en).items()
        for k, names in items:
            names = [n for n in names if not n.endswith("_NONE") and not n.startswith(("MAX_", "TOTAL_"))]
            if names:
                at.setdefault(k, set()).update(names)
    return at


def _declared(d, fl, e: str) -> tuple[str, ...]:
    if fl.enum_names is None:
        return (d.prefix + fl.name.upper(),)
    if fl.enum_names == {}:
        return ()
    return fl.enum_names.get(e, (d.prefix + fl.name.upper(),))


def enum_problems() -> list[str]:
    problems = []
    for d in F.DOMAIN_LIST:
        for e in d.fields:
            if not d.enums.get(e):
                continue
            missing = [en for en in d.enums[e] if cpp.enum_header(e, en) is None]
            if missing:
                problems.append(f"{d.name}: enum {missing} not found in core {e}")
                continue
            main = d.main_field(e)
            at = _enum_index(d, e)
            for fl in d.flags:
                for p in fl.proj.get(e, ()):
                    if p.field != main:
                        continue
                    found = at.get(p.bit, set())
                    declared = _declared(d, fl, e)
                    for n in declared:
                        if n not in found and d.prefix + n not in found:
                            problems.append(f"{d.name}.{fl.name}: {e} bit {p.bit}: {n} not in core ({sorted(found) or 'nothing'})")
                    if not declared and found and d.coverage:
                        problems.append(f"{d.name}.{fl.name}: {e} bit {p.bit} declared unnamed, core has {sorted(found)}")
            if d.coverage:
                mf = d.fields[e][main]
                for k, names in at.items():
                    if mf.kind == "bits" and mf.mask is not None and not mf.mask >> k & 1:
                        continue          # bit owned by the domain sharing the column
                    if (e, main, k) not in d.legacy_map:
                        problems.append(f"{d.name}: {e} enumerator {sorted(names)} (bit/value {k}) has no line")
    return problems


def test_enum_names_and_coverage():
    problems = enum_problems()
    assert not problems, "\n".join(problems[:40])


# --- 3. absent flags are never projected ----------------------------------------------------------------

def test_absent_never_projected():
    problems = []
    for d in F.DOMAIN_LIST:
        for e, fields in d.fields.items():
            if any(f.kind == "enum0" for f in fields.values()):
                continue
            absent = sum(1 << fl.sem for fl in d.flags if fl.sem is not None and not fl.stored_in(e))
            out = d.to_legacy(e, absent)
            if any(v for v in out.values()):
                problems.append(f"{d.name}: {e}: absent flags projected to {out}")
            refused = absent & ~d.allowed_mask(e)  # absent and not inert: validate must refuse them
            if refused and not d.validate(e, refused):
                problems.append(f"{d.name}: {e}: absent flags accepted by validate")
    assert not problems, problems


# --- 4. round trip on the sources ---------------------------------------------------------------------

def roundtrip(d, e: str) -> dict:
    """Converts every distinct legacy value tuple of the domain's source rows (weighted by row count)."""
    fields = d.fields[e]
    cols = list(fields)
    table = next(iter(fields.values())).table
    res = {"rows": 0, "exact": 0, "rules": Counter(), "errors": Counter(), "invalid": Counter(), "examples": []}
    if not all(census.has_column(e, table, c) for c in cols):
        res["errors"]["legacy column missing in the source"] += 1
        return res
    q = (f"SELECT {', '.join(chr(34) + c + chr(34) for c in cols)}, COUNT(*) "
         f"FROM {census._qualified(table)} GROUP BY {', '.join(str(i + 1) for i in range(len(cols)))}")
    for *vals, n in census.conn(e).execute(q):
        res["rows"] += n
        legacy = dict(zip(cols, vals))
        dropped: Counter = Counter()
        try:
            sem = d.to_semantic(e, legacy, dropped)
            problems = d.round_trip_problems(e, legacy)
        except FlagError as exc:
            res["errors"][str(exc)] += n
            continue
        for p in d.validate(e, sem):
            res["invalid"][p] += n
        if problems:
            res["errors"][f"round trip differs: {legacy}: {problems[0]}"] += n
            continue
        if not dropped:
            res["exact"] += n
        for (_, _, name), k in dropped.items():
            res["rules"][("R-MASK-ALL " if name.startswith(":") else "R-FLAG-NOOP ") + name] += n
    return res


def roundtrip_all() -> dict[tuple[str, str], dict]:
    return {(d.name, e): roundtrip(d, e) for d in F.DOMAIN_LIST for e in EXPANSIONS if e in d.fields}


def test_roundtrip_sources():
    failures = []
    for (name, e), r in roundtrip_all().items():
        for msg, n in list(r["errors"].items())[:3] + list(r["invalid"].items())[:3]:
            failures.append(f"{name} [{e}] {n} rows: {msg}")
    assert not failures, "\n".join(failures[:40])


# --- 6. non-injective rules carry their proof (D34) -----------------------------------------------------

def _client_visible(d) -> bool:
    """Same criterion as tools/capability_check.client_visible (a control does not import another one)."""
    c = d.client.lower()
    return not (c.startswith(("server only", "none", "spell.dbc", "t/w: spell.dbc")) or "client reads its own dbc" in c)


def _pin_problem(pin) -> str | None:
    sys.path.insert(0, str(ROOT / "tools"))
    import sources as src
    p = (src.CORE_SRC[pin.exp] / pin.path).resolve()
    if not p.exists():
        return f"{pin.exp}:{pin.path} missing"
    lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
    if not 0 < pin.line <= len(lines) or pin.text not in lines[pin.line - 1]:
        return f"{pin.exp}:{pin.path}:{pin.line} no longer contains {pin.text!r}"
    return None


def proof_problems() -> list[str]:
    """R-FLAG-NOOP only on server-only fields, each with its proof (schema/capability_flags.FLAG_NOOP_PROOF); every D20
    canonical form (full_null / empty_null) with its proof (MASK_ALL_PROOF); no stale proof; every pin holds."""
    from schema import capability_flags as CAPF
    problems = []
    noop = {d.name for d in F.DOMAIN_LIST for fl in d.flags for e in EXPANSIONS
            if fl.proj.get(e) and fl.status_in(e) == "deprecated_noop"}
    for name in sorted(noop):
        if _client_visible(F.domain(name)):
            problems.append(f"{name}: deprecated_noop bit in a field reaching the client")
        if name not in CAPF.FLAG_NOOP_PROOF:
            problems.append(f"{name}: deprecated_noop bit without FLAG_NOOP_PROOF")
    problems += [f"{n}: FLAG_NOOP_PROOF without deprecated_noop bit" for n in CAPF.FLAG_NOOP_PROOF if n not in noop]
    canon = {d.name for d in F.DOMAIN_LIST if d.full_null or d.empty_null}
    problems += [f"{n}: D20 canonical form without MASK_ALL_PROOF" for n in sorted(canon - set(CAPF.MASK_ALL_PROOF))]
    problems += [f"{n}: MASK_ALL_PROOF without canonical form" for n in sorted(set(CAPF.MASK_ALL_PROOF) - canon)]
    for label, proofs in (("FLAG_NOOP_PROOF", CAPF.FLAG_NOOP_PROOF), ("MASK_ALL_PROOF", CAPF.MASK_ALL_PROOF),
                          ("SPELL_AREA_NOTE", {"spell_area.race_mask": CAPF.SPELL_AREA_NOTE})):
        for name, pr in proofs.items():
            if not pr.pins:
                problems.append(f"{label} {name}: no pinned line")
            problems += [f"{label} {name}: {bad}" for bad in map(_pin_problem, pr.pins) if bad]
    return problems


def test_non_injective_rules_proven():
    problems = proof_problems()
    assert not problems, "\n".join(problems[:40])


# --- standalone run ---------------------------------------------------------------------------------

def main() -> int:
    ok = True
    for test in (test_registry_consistency, test_shared_columns_and_absence, test_absent_never_projected,
                 test_non_injective_rules_proven):
        try:
            test()
            print(f"ok   {test.__name__}")
        except AssertionError as exc:
            ok = False
            print(f"FAIL {test.__name__}: {exc}")
    problems = enum_problems()
    print(f"{'ok  ' if not problems else 'FAIL'} enum names and coverage ({len(problems)} problems)")
    for p in problems[:30]:
        print("     " + p)
    ok = ok and not problems
    results = roundtrip_all()
    total = Counter()
    print(f"\n{'domain':48s} exp  {'rows':>9s} {'exact':>9s}  rules / errors")
    for (name, e), r in results.items():
        total[e, "rows"] += r["rows"]
        total[e, "exact"] += r["exact"]
        bad = sum(r["errors"].values()) + sum(r["invalid"].values())
        total[e, "bad"] += bad
        rules = ", ".join(f"{k.split(' ', 1)[1]} {v}" for k, v in sorted(r["rules"].items()))
        total[e, "ruled"] += sum(r["rules"].values())
        if r["rows"] != r["exact"] or bad:
            print(f"{name:48s} {e}   {r['rows']:9d} {r['exact']:9d}  {rules}"
                  + (f"  ERRORS {bad}: {list(r['errors'])[:2]} {list(r['invalid'])[:2]}" if bad else ""))
        ok = ok and not bad
    print()
    for e in EXPANSIONS:
        print(f"round trip {e}: {total[e, 'rows']} rows x domains, {total[e, 'exact']} exact, "
              f"{total[e, 'ruled']} under R-FLAG-NOOP / R-MASK-ALL, {total[e, 'bad']} errors")
    print("OK" if ok else "FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
