#!/usr/bin/env python3
"""Proof of tools/diffs.py: what it reports is exactly what differs, nothing more, nothing less.

    python3 -I tests/test_diffs.py        # also under pytest (needs out/db.sqlite: tools/db.py build)

1. Independent check, the 7 Pattern A tables of the real base: the set of (entity, column) differences the report finds
   must equal the set read directly, in plain SQL, from the stored overrides (meta_override_column bits of every
   *_override row; spawn positions as one `position`). An override is never equal to its base value (canonical form,
   audit [12]), so every override bit is a difference and every difference is an override bit.
2. Counter-proof on a copy of the base: differences injected (the scale of a creature for Vanilla, a page text
   changed for WotLK only) must be reported exactly, with the right odd one; a value changed only in an expansion where
   the column has no object (meta_absent_column) must not be reported; two versions of one key in one expansion must
   stop the report (CmdbReadError), never be overwritten silently.
"""
from __future__ import annotations

import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import diffs  # noqa: E402
from cmdb_read import CmdbReader, CmdbReadError  # noqa: E402

BASE = ROOT / "out/db.sqlite"
PATTERN_A = ("creature_template", "gameobject_template", "item_template", "quest_template", "spell", "creature",
             "gameobject")


def overrides_raw(conn: sqlite3.Connection, table: str) -> set:
    """{((key,), column)} set by some override row, read in plain SQL (not through cmdb_read)."""
    key = conn.execute(f"SELECT name FROM pragma_table_info('{table}') WHERE pk = 1").fetchone()[0]
    bits = conn.execute("SELECT column_name, mask_word, bit_index FROM meta_override_column WHERE table_name = ?",
                        (table,)).fetchall()
    out = set()
    ocols = {r[1] for r in conn.execute(f"PRAGMA table_info('{table}_override')")}
    m2col = "override_mask_2" if "override_mask_2" in ocols else "0"
    for k, m1, m2 in conn.execute(f'SELECT "{key}", override_mask, {m2col} FROM "{table}_override"'):
        for col, w, b in bits:
            if ((m1 or 0) if w == 1 else (m2 or 0)) >> b & 1:
                out.add(((k,), "position" if table in diffs.SPAWNS and col in diffs.POSITION else col))
    return out


def report(base: Path, tables, tmp: Path) -> dict:
    out = Path(tempfile.mkdtemp(dir=tmp))
    with CmdbReader(base) as db:
        r = diffs.Report(db, out)
        for t in tables:
            r.table(t)
        return r.found


def check_pattern_a(tmp: Path) -> list[str]:
    problems = []
    found = report(BASE, PATTERN_A, tmp)
    conn = sqlite3.connect(f"file:{BASE}?mode=ro", uri=True)
    for t in PATTERN_A:
        want, got = overrides_raw(conn, t), found.get(t, set())
        if want != got:
            problems.append(f"{t}: {len(want - got)} override differences not reported (e.g. {sorted(want - got)[:2]}), "
                            f"{len(got - want)} reported without override (e.g. {sorted(got - want)[:2]})")
    return problems


def check_injections(tmp: Path) -> list[str]:
    problems = []
    copy = tmp / "diffs.sqlite"
    shutil.copyfile(BASE, copy)
    c = sqlite3.connect(copy)
    tables = ["creature_template", "page_text_version"]
    # a versioned table with a column absent from Vanilla, and a row of all three expansions
    absent = None
    for t, col in c.execute("SELECT table_name, column_name FROM meta_absent_column WHERE expansion_bit = 1"):
        cols = [r[1] for r in c.execute(f'PRAGMA table_info("{t}")')]
        if "expansion_mask" not in cols or c.execute(f"SELECT 1 FROM sqlite_master WHERE name = '{t}_override'").fetchone():
            continue
        if c.execute(f'SELECT COUNT(*) FROM meta_absent_column WHERE table_name = ? AND column_name = ? '
                     f'AND expansion_bit IN (2, 4)', (t, col)).fetchone()[0]:
            continue
        row = c.execute(f'SELECT rowid FROM "{t}" WHERE expansion_mask = 7 AND "{col}" IS NOT NULL LIMIT 1').fetchone()
        if row:
            absent = (t, col, row[0])
            break
    if absent:
        tables.append(absent[0])
    before = report(copy, tables, tmp)
    # 1. a creature present in all three expansions, without override: an override of `scale` for Vanilla
    w, b = c.execute("SELECT mask_word, bit_index FROM meta_override_column WHERE table_name = 'creature_template' "
                     "AND column_name = 'scale'").fetchone()
    mcol = "override_mask" if w == 1 else "override_mask_2"
    # every creature of the three expansions has an override covering Vanilla (conventions, e.g. detection_range):
    # one that does not touch `scale` (in any of its overrides) gets scale = 3.5 for Vanilla in that override
    (entry, emask) = c.execute(f"SELECT entry, expansion_mask FROM creature_template_override o WHERE "
                               f"(expansion_mask & 1) != 0 AND entry IN (SELECT entry FROM creature_template WHERE "
                               f"expansion_mask = 7) AND entry NOT IN (SELECT entry FROM creature_template_override "
                               f"WHERE ({mcol} >> {b}) & 1) ORDER BY entry LIMIT 1").fetchone()
    c.execute(f"UPDATE creature_template_override SET scale = 3.5, {mcol} = {mcol} | {1 << b} "
              f"WHERE entry = ? AND expansion_mask = ?", (entry, emask))
    # 2. a page text of all three expansions: WotLK gets another text
    (pid,) = c.execute("SELECT page_text_id FROM page_text_version WHERE expansion_mask = 7 ORDER BY page_text_id "
                       "LIMIT 1").fetchone()
    c.execute("UPDATE page_text_version SET expansion_mask = 3 WHERE page_text_id = ? AND expansion_mask = 7", (pid,))
    c.execute("INSERT INTO page_text_version SELECT page_text_id, 4, text || ' (changed)', next_page_id "
              "FROM page_text_version WHERE page_text_id = ? AND expansion_mask = 3", (pid,))
    # 3. a value changed only in Vanilla, where the column has no object: never a difference
    if absent:
        t, col, rid = absent
        cols = [r[1] for r in c.execute(f'PRAGMA table_info("{t}")')]
        c.execute(f'INSERT INTO "{t}" SELECT ' + ", ".join("1" if x == "expansion_mask" else
                                                          (f'"{x}" || \'#\'' if x == col else f'"{x}"') for x in cols)
                  + f' FROM "{t}" WHERE rowid = ?', (rid,))
        c.execute(f'UPDATE "{t}" SET expansion_mask = 6 WHERE rowid = ?', (rid,))
    c.commit()
    after = report(copy, tables, tmp)
    added = {t: after.get(t, set()) - before.get(t, set()) for t in tables}
    removed = {t: before.get(t, set()) - after.get(t, set()) for t in tables}
    if added["creature_template"] != {((entry,), "scale")}:
        problems.append(f"injected creature override: reported {added['creature_template']}")
    if added["page_text_version"] != {((pid,), "text")}:
        problems.append(f"injected page text: reported {added['page_text_version']}")
    if absent and added.get(absent[0]):
        problems.append(f"value of a column without object reported as a difference: {added[absent[0]]}")
    if not absent:
        problems.append("no versioned table with a column absent from Vanilla found for the test")
    if any(removed.values()):
        problems.append(f"differences lost after the injections: {removed}")
    # 4. two versions of one key in one expansion: the report must stop
    c.execute("INSERT INTO page_text_version SELECT page_text_id, 1, text, next_page_id FROM page_text_version "
              "WHERE page_text_id = ? AND expansion_mask = 3", (pid,))
    c.commit()
    c.close()
    try:
        report(copy, ["page_text_version"], tmp)
        problems.append("two versions of one key in one expansion: not refused")
    except CmdbReadError:
        pass
    return problems


def run() -> list[str]:
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        return check_pattern_a(tmp) + check_injections(tmp)


def test_diffs():
    assert run() == []


if __name__ == "__main__":
    probs = run()
    print("\n".join(probs) if probs else "diffs: the 7 Pattern A tables report exactly their override bits; injected "
          "differences found, a column without object ignored, overlapping versions refused")
    sys.exit(1 if probs else 0)
