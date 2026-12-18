#!/usr/bin/env python3
"""tools/cls.py (D42): the CLS emulation against values established elsewhere, and the projection of
creature_cls_override to each old core (counter-proof: what the old core gives back is exactly the reference,
except the documented limits of the old cores, and nothing else).

    python3 -I tests/test_cls.py [base]     # default out/cmdb.sqlite (CMDB_DB under pytest)

Creatures of each expansion: single level (Onyxia 10184, Felhunter 417 paladin, Refurbished Shredder 27496 rogue)
and level ranges (Thaurissan Firewalker 7037 53-55, Defias Ambusher 583 8-9 rogue, Kobold Geomancer 476 mage 7-8).
Cases: CLS only (identity), a health override, ONE damage field, mana, armor, and the attack power set to 0.
Documented limits of the old cores (and only them may differ):
  v    the damage group switches through ArmorMultiplier < 0 (health, mana, armor, damage together): off hand halved
       twice by its fallback (Creature.cpp:1420-1421);
  t/w  the damage fallback multiplies the attack power by the negative DamageMultiplier: AP fields 0;
  level ranges: single-valued old columns of a switched group follow CLS only at the anchor level (min_level), and
       the attribute terms (2 x agility on armor, intellect bonus on mana) move with the level;
  mana: a value below the intellect bonus is out of reach (the fallback adds the bonus to any old value > 0).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT))
import cls  # noqa: E402
from cmdb_read import CmdbReader  # noqa: E402

DB = Path(os.environ.get("CMDB_DB") or ROOT / "out/cmdb.sqlite")
CREATURES = {"v": (10184, 7037, 476, 60), "t": (10184, 7037, 23589, 417), "w": (10184, 7037, 417, 27496, 583)}
OFF = {"off_min", "off_max"}
AP = {"melee_ap", "ranged_ap"}
_CTX: dict = {}


def ctx(e: str):
    """(ClsTable, {entry: load-fixed info}, {entry: archived old columns}) of expansion e."""
    if e not in _CTX:
        with CmdbReader(str(DB)) as db:
            table = cls.ClsTable(e, db.rows("creature_classlevelstats", e))
            ct = db.keyed("creature_template", e, ("entry",))
            lg = db.keyed("legacy_creature_stats", e, ("creature_id",))
            ents = CREATURES[e] + (16510,)
            info = {k: cls.load_fix(e, cls.info_from_cmdb(e, ct[(k,)]), table) for k in ents if (k,) in ct}
            old = {k: cls.legacy_from_archive(lg.get((k,))) for k in ents}
        _CTX[e] = (table, info, old)
    return _CTX[e]


def levels(info):
    return range(info["MinLevel"], info["MaxLevel"] + 1)


# ----------------------------------------------------------------------------------- the emulation

def test_float32_helpers():
    assert cls.f(0.1) != 0.1 and cls.f(cls.f(0.1)) == cls.f(0.1)
    assert cls.cround(2.5) == 3.0 and cls.cround(-2.5) == -3.0 and cls.cround(2.4999998) == 2.0
    assert cls.to_u32(-1.5) == 0xFFFFFFFF and cls.to_i32(-1.5) == -1 and cls.to_u32(3.99) == 3
    assert cls.mana_bonus(20.0) == 20.0 and cls.mana_bonus(30.0) == 170.0 and cls.health_bonus(30.0) == 120.0
    assert cls.interpolate(100, 200, 5, 5, 7) == 100 and cls.interpolate(200, 100, 7, 5, 7) == 200
    assert cls.interpolate(100, 200, 6, 5, 7) == 150


def test_known_values_vanilla():
    """Values computed independently by the author's CLS research (cmangos-review/cls, not public: columns "now" /
    "corrected", after V304 + V305): melee hit min-max and AP field."""
    table, info, _ = ctx("v")
    s = cls.stats("v", info[10184], table, 63)                            # Onyxia: 1627.6-2204.1
    assert (round(s["melee_min"], 1), round(s["melee_max"], 1)) == (1627.6, 2204.1)
    assert s["health"] == 1099230


def test_source_fallback_tbc():
    """Argent Charger (16510), tbc-db Expansion = -1: no CLS, every group from the old columns (archive), attributes 0,
    DamageMultiplier 2 applied twice to the weapon part (SelectLevel then UpdateDamagePhysical)."""
    table, info, old = ctx("t")
    i = info[16510]
    assert i["Expansion"] == -1 and table.entry(70, i["UnitClass"], i["Expansion"]) is None
    b = cls.select_level("t", i, 70, table, old[16510])
    assert b.old == frozenset(cls.GROUPS)
    s = cls.finals("t", i, b)
    assert (s["health"], s["armor"], s["melee_ap"], s["strength"]) == (3331, 4691, 536, 0)
    assert round(s["melee_min"], 3) == round(536 / 14 + 110 * 4, 3)


def test_source_fallback_kept_gives_back_the_source():
    """D44, R-CLS-FALLBACK-KEPT: the 4 creatures of tbc-db at Expansion = -1 hold in creature_cls_override the final
    stats of the 2.4.3 fallback; projected back from cmdb alone, they give the same old columns as the source (archive),
    the same selectors, and the same stats at every level."""
    table, _, _ = ctx("t")
    with CmdbReader(str(DB)) as db:
        ct = db.keyed("creature_template", "t", ("entry",))
        arc = db.keyed("legacy_creature_stats", "t", ("creature_id",))
        ovs = db.keyed("creature_cls_override", "t", ("creature_id",))
    assert sorted(k for (k,) in ovs) == [15899, 16509, 16510, 17025]
    for (k,), ov in ovs.items():
        info = cls.load_fix("t", cls.info_from_cmdb("t", ct[(k,)]), table)
        assert cls.source_fallback("t", info, table) == frozenset(cls.GROUPS) and cls.covered(ov) == set(cls.GROUPS)
        old = cls.legacy_from_archive(arc[(k,)])
        p = cls.project("t", info, table, ov)
        assert not p.mismatches, (k, p.mismatches[:3])
        assert {c: p.columns[c] for c in cls.LEGACY} == old, k
        assert all(p.columns[s] == info[s] for s in cls.SELECTORS), k
        for lv in levels(info):
            assert cls.old_core_stats("t", info, table, p.columns, lv) == cls.stats("t", info, table, lv, old), (k, lv)


# ----------------------------------------------------------------------------------- projection counter-proof

def mismatch_fields(e, entry, override):
    table, info, old = ctx(e)
    p = cls.project(e, info[entry], table, override, old[entry])
    return p, {m[1] for m in p.mismatches}, p.mismatches


def test_cls_only_is_identity():
    """No override: the creature's own selectors (>= 0), nothing switched, the old core gives the CLS stats."""
    for e in cls.EXPS:
        table, info, old = ctx(e)
        for k in CREATURES[e]:
            p = cls.project(e, info[k], table, None, old[k])
            assert not p.groups and all(p.columns[s] == info[k][s] >= 0 for s in cls.SELECTORS), (e, k)
            for lv in levels(info[k]):
                assert cls.old_core_stats(e, info[k], table, p.columns, lv) == cls.stats(e, info[k], table, lv), (e, k, lv)


def test_health_override_exact():
    """One health end overridden: HealthMultiplier < 0 in every core (v too: health alone), every field exact at
    every level (old-format interpolation between the override and the CLS value of the other end)."""
    for e in cls.EXPS:
        table, info, _ = ctx(e)
        for k in CREATURES[e]:
            p, fields, mm = mismatch_fields(e, k, {"health_max": 123456})
            assert p.groups == {"health"} and p.columns["HealthMultiplier"] < 0, (e, k, p.groups)
            assert not mm, (e, k, mm[:3])
            hi = info[k]["MaxLevel"]
            assert cls.old_core_stats(e, info[k], table, p.columns, hi)["health"] == 123456


def test_one_damage_field_override():
    """melee_damage_max alone: the damage group switches; the overridden field is exact at every level; other fields
    differ only by the documented limits of the old core."""
    for e in cls.EXPS:
        table, info, _ = ctx(e)
        for k in CREATURES[e]:
            p, fields, mm = mismatch_fields(e, k, {"melee_damage_max": 777.5})
            want = set(cls.GROUPS) if e == "v" else {"damage"}
            assert p.groups == want, (e, k, p.groups)
            assert all(cls.old_core_stats(e, info[k], table, p.columns, lv)["melee_max"] == 777.5
                       for lv in levels(info[k])), (e, k)
            single = info[k]["MinLevel"] == info[k]["MaxLevel"]
            allowed = (OFF if e == "v" else AP)
            if single:
                assert fields <= allowed, (e, k, mm[:4])
            else:                                   # level range: also single-valued fields away from the anchor
                anchor = info[k]["MinLevel"]
                assert {m[1] for m in mm if m[0] == anchor} <= allowed, (e, k, mm[:4])
                assert not fields & {"melee_max", "strength", "agility", "stamina", "intellect", "spirit"}, (e, k)
            if e != "v":
                assert "health" not in fields and "mana" not in fields and "armor" not in fields, (e, k)


def test_damage_with_zero_attack_power_exact_in_tbc_wotlk():
    """t/w can give a fixed damage exactly when the attack power asked is 0 (their fallback negates it)."""
    for e in ("t", "w"):
        for k in (10184, 417):
            p, fields, mm = mismatch_fields(e, k, {"melee_attack_power": 0, "ranged_attack_power": 0,
                                                   "melee_damage_min": 10.0, "melee_damage_max": 20.0})
            assert not mm, (e, k, mm[:3])


def test_mana_and_armor_overrides_single_level():
    for e in cls.EXPS:
        table, info, _ = ctx(e)
        for k in CREATURES[e]:
            if info[k]["MinLevel"] != info[k]["MaxLevel"]:
                continue
            p, fields, mm = mismatch_fields(e, k, {"mana_min": 30000})     # above the intellect bonus (else 0 or more)
            assert not mm, (e, k, mm[:3])
            p, fields, mm = mismatch_fields(e, k, {"armor": 1234})
            assert fields <= (OFF if e == "v" else set()), (e, k, mm[:3])
            assert cls.old_core_stats(e, info[k], table, p.columns, info[k]["MinLevel"])["armor"] == 1234


def test_reference_semantics():
    """cmdb semantics: NULL = CLS; a value replaces the final field; off hand follows the main hand."""
    table, info, _ = ctx("w")
    i = info[10184]
    base = cls.stats("w", i, table, 83)
    ref = cls.reference("w", i, table, {"melee_damage_min": 100.0, "armor": None}, 83)
    assert ref["melee_min"] == 100.0 and ref["off_min"] == 50.0 and ref["armor"] == base["armor"]
    assert {k for k in base if base[k] != ref[k]} == {"melee_min", "off_min"}


def main() -> int:
    global DB
    if len(sys.argv) > 1:
        DB = Path(sys.argv[1])
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    failed = 0
    for name, fn in tests:
        try:
            fn()
            print(f"ok    {name}")
        except AssertionError as err:
            failed += 1
            print(f"FAIL  {name} {str(err)[:300]}")
    print(f"{len(tests) - failed}/{len(tests)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
