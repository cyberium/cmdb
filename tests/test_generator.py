#!/usr/bin/env python3
"""Generator building blocks on small inputs (no source database needed): D30 writing of floats,
merges of versioned rows and of Pattern A entities, rule counting, the flag registry bridge (flagmap).

Compatible with pytest; without pytest:  python3 -I tests/test_generator.py
"""
from __future__ import annotations

import random
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from generator import merge_entities, merge_sets  # noqa: E402
from generator.floats import f32, shortest_f32  # noqa: E402
from generator.reader import ABSENT  # noqa: E402
from generator.flagmap import Flags, FlagError  # noqa: E402
from generator.rules import RuleCounter  # noqa: E402

V, T, W = 1, 2, 4


def test_d30_shortest_writing():
    assert shortest_f32(-7710.24560546875) == -7710.2456
    assert shortest_f32(f32(0.1)) == 0.1
    assert shortest_f32(f32(1 / 3)) == 0.33333334
    assert shortest_f32(25) == 25.0 and shortest_f32(0.5) == 0.5
    assert shortest_f32(2.0 ** -126) == 1.1754944e-38            # power of two: asymmetric rounding interval
    assert shortest_f32(f32(1.4e-45)) == 1e-45                    # smallest subnormal
    assert str(shortest_f32(-0.0)) == "-0.0"


def test_d30_round_trip_and_length():
    """Same float32 back, and no shorter writing exists (checked against every shorter length)."""
    rnd = random.Random(30)
    for _ in range(5000):
        x = struct.unpack("<f", struct.pack("<I", rnd.getrandbits(31)))[0]
        if x != x or x in (float("inf"), 0.0):
            continue
        y = shortest_f32(x)
        assert f32(y) == x
        digits = len(f"{y:.9e}".split("e")[0].replace(".", "").replace("-", "").rstrip("0"))
        for p in range(1, digits):
            assert f32(float(f"{x:.{p - 1}e}")) != x


def test_merge_rows_float32_equal():
    """Rows equal in float32 are one version; the most recent writing is kept and counted (R-F32-EQ)."""
    rule = RuleCounter()
    per = {"v": [{"k": 1, "x": -7710.24560546875}], "t": [{"k": 1, "x": -7710.2456}], "w": [{"k": 1, "x": 1.5}]}
    rows = merge_sets.merge_rows(per, ["k", "x"], rule)
    assert sorted((r["expansion_mask"], r["x"]) for r in rows) == [(V | T, -7710.2456), (W, 1.5)]
    assert rule.total("R-F32-EQ") == 1


def test_merge_rows_duplicates():
    rule = RuleCounter()
    rows = merge_sets.merge_rows({"v": [{"k": 1}, {"k": 1}], "t": [], "w": [{"k": 1}]}, ["k"], rule)
    assert rows == [{"k": 1, "expansion_mask": V | W}]
    assert rule.total("R-DUP") == 1


def test_pattern_a_base_is_most_recent_and_overrides_minimal():
    rule = RuleCounter()
    per = {"v": {7: {"id": 7, "a": 1, "b": "x", "c": ABSENT}},
           "t": {7: {"id": 7, "a": 1, "b": "x", "c": ABSENT}},
           "w": {7: {"id": 7, "a": 2, "b": "x", "c": 0.25}}}
    base, ovr = merge_entities.merge(per, ["id", "a", "b", "c"], "id", rule, "t")
    assert base == [{"id": 7, "a": 2, "b": "x", "c": 0.25, "expansion_mask": V | T | W}]
    assert ovr == [{"id": 7, "expansion_mask": V | T, "_diff": {"a": 1}}]    # absent column c: never overridden


def test_pattern_a_float32_equal_is_no_override():
    rule = RuleCounter()
    per = {"v": {}, "t": {3: {"id": 3, "x": -14467.7998046875}}, "w": {3: {"id": 3, "x": -14467.8}}}
    base, ovr = merge_entities.merge(per, ["id", "x"], "id", rule, "creature")
    assert base[0]["x"] == -14467.8 and base[0]["expansion_mask"] == T | W and ovr == []
    assert rule.total("R-F32-EQ") == 1


def test_override_row_masks():
    bits = {("t", "a"): (1, 3), ("t", "b"): (2, 0)}
    row = merge_entities.override_row("t", ["id", "a", "b", "c"], {"id": 7, "expansion_mask": V, "_diff": {"a": None, "b": 5}}, bits)
    assert row == {"id": 7, "a": None, "b": 5, "c": None, "expansion_mask": V, "override_mask": 1 << 3, "override_mask_2": 1}


def test_flags_semantic_value_and_rules():
    """Vendor 0x4 (1.12) and 0x80 (2.4.3) give the same semantic bit; dropped and canonical forms are counted."""
    rule = RuleCounter()
    fl = Flags(None, rule)
    assert fl.value("creature_template.npc_flags", "v", {"NpcFlags": 0x4}) == fl.value("creature_template.npc_flags", "t", {"NpcFlags": 0x80}) == 0x80
    assert rule.total("R-FLAG") == 1                                   # t is the identity: not counted
    # old guard flag of 1.12: UNIT_NPC_FLAGS reaches the client, so the bit is stored (client_only, D34)
    assert fl.value("creature_template.npc_flags", "v", {"NpcFlags": 0x10000000}) == 1 << 45
    # a bit no core reads in a server-only field is still dropped and counted (R-FLAG-NOOP)
    assert fl.value("creature_template.creature_flags", "v", {"ExtraFlags": 0x40, "Civilian": 0}) == 0
    assert rule.total("R-FLAG-NOOP") == 1
    assert fl.value("quest_template.race_mask", "v", {"RequiredRaces": 0x600}) is None   # no 1.12 race: the core resets to all
    assert fl.value("item_template.class_mask", "w", {"AllowableClass": 32767}) is None  # every playable class (D20)
    assert rule.total("R-MASK-ALL") == 2


def test_flags_absence_and_pvp():
    """D31 Q1: inert column -> ABSENT (no override); exact column -> 0. Q2: one PvP flag in pvp_flags."""
    fl = Flags(None, RuleCounter())
    assert fl.value("item_template.item_flags_2", "v", {}) is ABSENT
    assert fl.value("creature_spawn_addon.pvp_flags", "t", {}) == 0
    row = {"UnitFlags": 0x1000 | 0x2, "pvp_flags": ABSENT}
    assert fl.value("creature_template.pvp_flags", "t", row) == 1
    assert fl.value("creature_template.unit_flags", "t", row) == 0x2      # 0x1000 belongs to pvp_flags
    assert fl.value("creature_template.pvp_flags", "w", {"pvp_flags": 1}) == 1


def test_flags_unknown_bit_stops_the_build():
    fl = Flags(None, RuleCounter())
    for name, e, row in (("creature_template.regen_flags", "v", {"RegenerateStats": 0x10}),    # absent from 1.12
                         ("creature_template.npc_flags", "w", {"NpcFlags": 1 << 24})):          # derived (spellclick)
        try:
            fl.value(name, e, row)
        except FlagError:
            continue
        raise AssertionError(f"{name} {e} {row} accepted")


def test_go_layout_first_union(tmp_path=None):
    """GameObject.h: the data0..23 union comes first; a second union redeclares types 6 and 18 with custom fields
    (trapCustom.triggerOn). A type comment may end with a remark. The first declaration wins."""
    import tempfile
    from generator.tables import gameobjects as go
    header = """
    union
    {
        //6 GAMEOBJECT_TYPE_TRAP
        struct
        {
            uint32 lockId;                                  //0
            uint32 level;                                   //1
        } trap;
        //33 GAMEOBJECT_TYPE_DESTRUCTIBLE_BUILDING          // Much guesswork
        struct
        {
            uint32 intactNumHits;                           //0
        } destructibleBuilding;
    };
    union
    {
        //6 GAMEOBJECT_TYPE_TRAP
        struct
        {
            uint32 triggerOn;
        } trapCustom;
    };
"""
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "Entities").mkdir()
        (Path(d) / "Entities/GameObject.h").write_text(header)
        saved = dict(go.src.CORE_SRC)
        go.src.CORE_SRC["x"] = Path(d)
        try:
            lay = go.go_layout("x")
        finally:
            go.src.CORE_SRC.clear()
            go.src.CORE_SRC.update(saved)
    assert lay == {6: {0: "lockId", 1: "level"}, 33: {0: "intactNumHits"}}, lay


def test_undeclared_rule_rejected():
    try:
        RuleCounter()("R-NOPE", "v")
    except KeyError:
        return
    raise AssertionError("undeclared rule accepted")


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    failed = 0
    for t in tests:
        try:
            t()
            print(f"ok    {t.__name__}")
        except Exception as e:                     # report and continue
            failed += 1
            print(f"FAIL  {t.__name__}: {type(e).__name__}: {e}")
    print(f"{len(tests) - failed}/{len(tests)} passed")
    sys.exit(1 if failed else 0)
