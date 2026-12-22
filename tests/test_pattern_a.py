#!/usr/bin/env python3
"""Proof of tools/pattern_a.py: the SQL it writes changes exactly the values asked, in the canonical form.

    python3 -I tests/test_pattern_a.py        # also under pytest (needs out/db.sqlite: tools/db.py build)

For each of the 7 Pattern A tables, random changes (seeded) on entities present in several expansions: a column of
one expansion set to the value of another expansion (an override disappears or appears), to a new value, or the same
change in every expansion (the base moves, overrides may merge). The statements are checked as an update
(tools/updates.py check: every statement changes a row, foreign keys, independent proof of the normalization), which
must find nothing to normalize (the SQL of rewrite() is canonical already); then, read as each core reads the base, the
values that changed must be exactly the ones asked, and tools/audit.py --invariants must pass (canonical form: no
override equal to its base, no two equal overrides).
"""
from __future__ import annotations

import random
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import updates as UP  # noqa: E402
from cmdb_read import CmdbReader, CmdbReadError  # noqa: E402
from pattern_a import rewrite  # noqa: E402

BASE = ROOT / "out/db.sqlite"
TABLES = {"creature_template": ("faction", "unit_flags", "min_level", "speed_run", "subname"),
          "gameobject_template": ("faction", "size", "name"), "item_template": ("buy_price", "quality", "name"),
          "quest_template": ("quest_level", "reward_money", "title"), "spell": ("mana_cost", "speed"),
          "creature": ("pos_x", "respawn_min_sec", "orientation"), "gameobject": ("pos_z", "rotation_2")}
EXPS = ("v", "t", "w")


def changes_for(db: CmdbReader, table: str, rnd: random.Random) -> dict:
    (pk,) = db.primary_key(table)
    absent = {(c, b) for c, b in db.conn.execute(
        "SELECT column_name, expansion_bit FROM meta_absent_column WHERE table_name = ?", (table,))}
    bit = {"v": 1, "t": 2, "w": 4}
    keys = [r[0] for r in db.conn.execute(f'SELECT "{pk}" FROM "{table}" WHERE expansion_mask IN (3, 5, 6, 7) '
                                          f'ORDER BY "{pk}" LIMIT 4000')]
    rows = {e: {r[pk]: r for r in db.rows(table, e, f'"{pk}" IN ({", ".join(map(str, keys))})')} for e in EXPS}
    out = {}
    cols = [c for c in TABLES[table] if c in db.columns(table)]
    types = {r[1]: r[2].upper() for r in db.conn.execute(f'PRAGMA table_info("{table}")')}
    for k in rnd.sample(keys, min(60, len(keys))):
        present = [e for e in EXPS if k in rows[e]]
        col = rnd.choice(cols)
        present = [e for e in present if (col, bit[e]) not in absent]
        if len(present) < 2:
            continue
        cur = {e: rows[e][k][col] for e in present}
        kind = rnd.choice(("copy", "new", "all"))
        sample = cur[present[0]]
        typ = types[col]
        new = (f"{sample or ''} (x)" if "CHAR" in typ or "TEXT" in typ else (sample or 0) + 7 if "INT" in typ
               else (sample or 0.0) + 0.5)
        if kind == "copy":
            a, b = rnd.sample(present, 2)
            out[(k, a)] = {col: cur[b]}
        elif kind == "new":
            out[(k, rnd.choice(present))] = {col: new}
        else:
            for e in present:
                out[(k, e)] = {col: new}
    return out


def run(seed: int = 1764) -> list[str]:
    problems = []
    rnd = random.Random(seed)
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        work = tmp / "work.sqlite"
        shutil.copyfile(BASE, work)
        for table in TABLES:
            before = tmp / "before.sqlite"
            shutil.copyfile(work, before)
            db = CmdbReader(before)
            changes = changes_for(db, table, rnd)
            want = {}                                  # (key, exp, column) -> value, only real changes
            (pk,) = db.primary_key(table)
            for (k, e), cv in changes.items():
                old = db.rows(table, e, f'"{pk}" = {k}')[0]
                for c, v in cv.items():
                    if not (old[c] == v and type(old[c]) is type(v)):
                        want[(k, e, c)] = v
            sql = rewrite(before, table, changes)
            if sql:
                f = tmp / f"test_{table}.sql"
                f.write_text("\n".join(sql) + "\n", encoding="utf-8")
                res = UP.check(f, before, out_base=work, audit=False, verbose=False, rules=False)   # invented values: the storage is tested
                if not res["accepted"]:
                    problems.append(f"{table}: the statements are refused: {res['reasons']}")
                    continue
                if res["normalized"]:
                    problems.append(f"{table}: the SQL of rewrite() is not canonical: normalized {res['normalized']}")
            a, b = CmdbReader(before), CmdbReader(work)
            got = {}
            try:
                after = {e: {r[pk]: r for r in b.rows(table, e)} for e in EXPS}
            except CmdbReadError as ex:                  # overlapping overrides, unknown bits...: not readable
                problems.append(f"{table}: the result is not readable as a core reads it: {ex}")
                continue
            for e in EXPS:
                ra = {r[pk]: r for r in a.rows(table, e)}
                rb = after[e]
                if ra.keys() != rb.keys():
                    problems.append(f"{table} [{e}]: entities added or removed")
                for k in ra:
                    for c in ra[k]:
                        if c != "expansion_mask" and not (ra[k][c] == rb[k][c] and type(ra[k][c]) is type(rb[k][c])):
                            got[(k, e, c)] = rb[k][c]
            if got != want:
                miss = {x: v for x, v in want.items() if got.get(x, object()) != v}
                extra = {x: v for x, v in got.items() if x not in want}
                problems.append(f"{table}: {len(want)} changes asked; missing or wrong {list(miss.items())[:3]}, "
                                f"unasked {list(extra.items())[:3]}")
        r = subprocess.run([sys.executable, "-I", str(ROOT / "tools/audit.py"), "--invariants", str(work)],
                           capture_output=True, text=True)
        if r.returncode:
            problems.append("audit after the rewrites: " + " | ".join(l for l in r.stdout.splitlines()
                                                                     if "violation" in l and " 0 violation" not in l)[:400])
    return problems


def test_pattern_a():
    assert run() == []


if __name__ == "__main__":
    probs = run()
    print("\n".join(probs) if probs else "pattern_a: random changes of the 7 Pattern A tables give exactly the values "
          "asked, in the canonical form (audit OK)")
    sys.exit(1 if probs else 0)
