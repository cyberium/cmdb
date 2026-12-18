"""Detectors of tools/meaning_check.py on synthetic data, and consistency of schema/meaning.py.

    python3 -I tests/test_meaning.py        (also runs under pytest)
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT))
import meaning_check as MC  # noqa: E402
from schema import meaning as M  # noqa: E402


def test_map_finds_a_renumbered_id():
    pairs = [(8, 128)] * 50 + [(1, 1)] * 40 + [(9, 256)] * 20      # bag_family 1.12 id -> 2.x mask
    found = {(x, y) for x, y, _, _ in MC.detect_map(pairs)}
    assert found == {(8, 128), (9, 256)}


def test_map_ignores_identity_and_sparse_changes():
    pairs = [(5, 5)] * 100 + [(5, 6)] * 3 + [(7, 8)] * 4         # 4 < MAP_MIN
    assert MC.detect_map(pairs) == []


def test_bits_finds_a_moved_bit():
    pairs = [(0x4, 0x80)] * 30 + [(0x10, 0x10)] * 30              # npc_flags vendor 0x4 -> 0x80
    out = MC.detect_bits(pairs)
    assert [(i, j) for i, j, _, _ in out] == [(2, 7)]


def test_bits_finds_a_vanished_bit():
    pairs = [(0x2 | 0x4 | 0x8, 0x2)] * 6                            # warden build bits of 1.12 only
    assert {i for i, _, _, _ in MC.detect_bits(pairs)} == {2, 3}


def test_scale_finds_a_unit_change():
    pairs = [(v * 65536, v * 1000) for v in range(1, 40)]           # autoCloseTime 1/65536 s -> ms
    ratio = MC.detect_scale(pairs)[0]
    assert abs(ratio - 1000 / 65536) < 1e-4


def test_scale_ignores_scattered_revisions():
    pairs = [(v, v) for v in range(1, 100)] + [(v, v * 2) for v in range(1, 20)]
    assert MC.detect_scale(pairs) is None


def test_every_status_is_declared_with_a_proof():
    for (t, c), m in M.COLUMNS.items():
        assert m.status in M.STATUSES, (t, c, m.status)
        assert m.proof, (t, c)
        if m.status == "problem":
            assert m.fix, (t, c)
        if m.status == "converted":
            assert m.refs, (t, c)


def test_conversion_functions_are_bijective_on_the_known_values():
    f = M.CONVERT[("gameobject_template", "data2")]
    assert f(196608, "v", "type=0") == 3000 and f(196608, "w", "type=0") == 196608
    assert f(196608, "t", "type=3") == 196608                       # not an autoCloseTime slot
    assert M.CONVERT[("gameobject_template", "data6")](983040, "t", "type=6") == 15000   # trap (first union of GameObject.h)
    icon = M.CONVERT[("points_of_interest", "icon")]
    assert [icon(k, "v", None) for k in range(17)] == list(range(1, 16)) + [0, 16] and icon(6, "w", None) == 6
    assert sorted(icon(k, "t", None) for k in range(1 << 12)) == list(range(1 << 12))          # a permutation
    anim = M.CONVERT[("gameobject_addon", "animprogress")]
    assert anim(100, "v", None) == 255 and anim(255, "t", None) == 410 and anim(100, "w", None) == 100
    assert len({anim(p, "v", None) for p in range(256)}) == 256                                # injective on tinyint
    assert M.CONVERT[("quest_template", "RewRepValue3")](-250, "v", None) == -25000



def _dropped(table, column, why, presence="vtw"):
    return {"source_table": table, "source_column": column, "presence_vtw": presence, "status": "dropped", "target_or_reason": why}


def test_dropped_column_read_by_a_core_is_caught():
    """D39: the two losses of 16/12 (columns dropped as 'read by no core' that the snapshot cores read, with data) are
    caught; a decided drop (D4), a member never read and a constant column are not."""
    rows = [_dropped("creature_template", "ImmunityFlags", "0 lecture C++ dans les 3 cores"),
            _dropped("instance_template", "ghostEntranceX", "0 lecture C++ (v)", "v--"),
            _dropped("creature_template", "AIName", "D4"),
            _dropped("spell_template", "ActiveIconID", "0 lecture C++ (membre DBC jamais lu)"),
            _dropped("spell_template", "Stances2", "constante 0, 0 lecture C++", "--w")]
    found = {name for name, _ in MC.dropped_read_problems(rows)}
    assert found == {"creature_template.ImmunityFlags", "instance_template.ghostEntranceX"}, found
    assert MC.dropped_read_problems() == [], "a dropped column of the coverage matrix is read by a core"


if __name__ == "__main__":
    fails = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print(f"ok    {name}")
            except AssertionError as e:
                fails += 1
                print(f"FAIL  {name}: {e}")
    sys.exit(1 if fails else 0)
