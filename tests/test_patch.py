#!/usr/bin/env python3
"""Proof and counter-proof of the server diffs (D66): tools/patch.py make, then prove, must give origin + diff = target
in the four dialects, and prove must catch every altered diff.

    python3 -I tests/test_patch.py        # also under pytest (needs out/db.sqlite: tools/db.py build)

Bases: out/db.sqlite is the origin; the target is a copy changed by `modify`, with foreign keys on: doubles SQLite
reads wrongly from their shortest decimal (3.60524), a subnormal, an integer-valued double above 2^53, text with
carriage returns, quotes, backslashes, `;` and non-ASCII characters, NULL to text and back, BIGINT extremes; a new
creature template that references itself, with a spawn, a translation and a second template referencing it (parents
first); a creature template that references itself deleted with its dependent rows (children first, NULL before the
delete); two new quests referencing each other and two deleted quests referencing each other (cycles); a condition
renumbered with the same UNIQUE values while the rows that use it move to the new one (UNIQUE and foreign keys in a
cycle, broken through the nullable referencing column). Full bases: the four files proven, the SQLite file with exact
expressions for the doubles, the size compared with the full base; an empty diff holds the guard and meta_release only.
Small bases (the same changes on a cut of the base closed under its foreign keys): every file altered once per
mutation (a character of a text, a digit of a double, a lost statement, a parent inserted after its child, a parent
deleted before its child, a reference freed after its row is deleted, a duplicated insert, the guard of another
origin, meta_release not replaced, COMMIT lost; MariaDB / MySQL: foreign key checks off, a row that references itself
inserted in one statement), each mutation must be reported; the diffs proven against a wrong origin are reported, and
the SQLite file run in one go (as a core does) on a base that is not its origin stops at its guard, the base
unchanged. Synthetic bases: a table without primary key (copies added and removed, NULLs),
cycles through a self-referencing nullable key, a UNIQUE value passed between rows in the order the constraint needs;
two rows swapping a UNIQUE value cannot be ordered (make refuses); two different schemas have no diff.
"""
from __future__ import annotations

import re
import shutil
import sqlite3
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "schema")]
import patch  # noqa: E402
import release  # noqa: E402

BASE = ROOT / "out/db.sqlite"
TEXT = "Zeile 1\r\nZeile 2 'q' \\n ; ё 中 é"
DOUBLES = {"pos_x": 3.60524, "pos_y": -1.5e-310, "pos_z": 2.0 ** 70 + 2.0 ** 18, "orientation": 0.1 + 0.2}


# ------------------------------------------------------------------ the changes

def _fks(conn):
    """{parent: [(child, child columns, parent columns, every child column nullable)]}."""
    kids = defaultdict(list)
    for (t,) in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"):
        info = {r[1]: r for r in conn.execute(f'PRAGMA table_info("{t}")')}
        groups = defaultdict(list)
        for fk in conn.execute(f'PRAGMA foreign_key_list("{t}")'):
            groups[fk[0]].append(fk)
        for rows in groups.values():
            kids[rows[0][2]].append((t, [r[3] for r in rows], [r[4] for r in rows],
                                     all(not info[r[3]][3] for r in rows)))
    return kids


def _pk(conn, t):
    return [r[1] for r in sorted((r for r in conn.execute(f'PRAGMA table_info("{t}")') if r[5]), key=lambda r: r[5])]


def delete_row(conn, kids, table: str, key: dict) -> None:
    """Delete a row: its references set to NULL where the column allows it, otherwise the referencing rows deleted."""
    for child, ccols, pcols, nullable in kids[table]:
        cond = " AND ".join(f'"{c}" = ?' for c in ccols)
        vals = [key[p] for p in pcols]
        if nullable:
            conn.execute(f'UPDATE "{child}" SET {", ".join(f"{chr(34)}{c}{chr(34)} = NULL" for c in ccols)} '
                         f'WHERE {cond}', vals)
            continue
        pk = _pk(conn, child)
        for row in conn.execute(f'SELECT {", ".join(chr(34) + c + chr(34) for c in pk)} FROM "{child}" WHERE {cond}',
                                vals).fetchall():
            delete_row(conn, kids, child, dict(zip(pk, row)))
    conn.execute(f'DELETE FROM "{table}" WHERE {" AND ".join(f"{chr(34)}{c}{chr(34)} = ?" for c in key)}',
                 list(key.values()))


def copy_row(conn, table: str, key_col: str, old, new, **values) -> None:
    cols = [r[1] for r in conn.execute(f'PRAGMA table_info("{table}")')]
    row = dict(zip(cols, conn.execute(f'SELECT * FROM "{table}" WHERE "{key_col}" = ?', (old,)).fetchone()))
    row.update({key_col: new, **values})
    conn.execute(f'INSERT INTO "{table}" ({", ".join(chr(34) + c + chr(34) for c in cols)}) VALUES '
                 f'({", ".join("?" * len(cols))})', [row[c] for c in cols])


def targets(conn) -> dict:
    """The rows `modify` changes, chosen in the full base (and kept in the small one)."""
    one = lambda q: conn.execute(q).fetchone()  # noqa: E731
    kids = _fks(conn)
    refs = defaultdict(int)
    for child, ccols, _, nullable in kids["conditions"]:
        if nullable and len(ccols) == 1:
            for cid, n in conn.execute(f'SELECT "{ccols[0]}", COUNT(*) FROM "{child}" WHERE "{ccols[0]}" IS NOT NULL '
                                       f'GROUP BY 1'):
                refs[cid] += n
    cond = min(refs, key=lambda c: (refs[c], c))
    return {
        "guid": one("SELECT MIN(guid) FROM creature")[0],
        "ct_self": one("SELECT MIN(entry) FROM creature_template WHERE kill_credit_1 = entry "
                       "AND entry IN (SELECT creature_id FROM creature_template_locale)")[0],
        "ct_model": one("SELECT MIN(entry) FROM creature_template")[0],
        "quest_pair": one("SELECT a.entry, b.entry FROM quest_template a JOIN quest_template b "
                          "ON a.next_quest_id = b.entry AND b.prev_quest_id = a.entry ORDER BY a.entry LIMIT 1"),
        "quest_model": one("SELECT MIN(entry) FROM quest_template WHERE prev_quest_id IS NULL AND next_quest_id IS NULL "
                           "AND next_quest_in_chain IS NULL AND breadcrumb_for_quest_id IS NULL")[0],
        "locale": one("SELECT creature_id, locale, expansion_mask FROM creature_template_locale "
                      "WHERE subname IS NOT NULL ORDER BY 1, 2, 3 LIMIT 1"),
        "locale_null": one("SELECT creature_id, locale, expansion_mask FROM creature_template_locale "
                           "WHERE subname IS NULL ORDER BY 1, 2, 3 LIMIT 1"),
        "condition": cond,
        "condition_big": one(f"SELECT MIN(id) FROM conditions WHERE id <> {cond}")[0],
    }


def modify(conn, tg: dict) -> None:
    """The changes of the target (foreign keys on: the target is consistent)."""
    conn.execute("PRAGMA foreign_keys = ON")
    kids = _fks(conn)
    conn.execute("BEGIN")
    # values
    conn.execute(f'UPDATE creature SET {", ".join(f"{c} = ?" for c in DOUBLES)} WHERE guid = ?',
                 [*DOUBLES.values(), tg["guid"]])
    lc = " AND ".join(f"{c} = ?" for c in ("creature_id", "locale", "expansion_mask"))
    conn.execute(f"UPDATE creature_template_locale SET name = ?, subname = NULL WHERE {lc}", (TEXT, *tg["locale"]))
    conn.execute(f"UPDATE creature_template_locale SET subname = ? WHERE {lc}", ("x\r", *tg["locale_null"]))
    conn.execute("UPDATE conditions SET value_3 = ?, value_4 = ? WHERE id = ?", (2 ** 63 - 1, -2 ** 63,
                                                                                  tg["condition_big"]))
    # new rows, parents first; the first one references itself
    new = conn.execute("SELECT MAX(entry) FROM creature_template").fetchone()[0] + 1000
    copy_row(conn, "creature_template", "entry", tg["ct_model"], new, name="Test 'new' \\ creature", kill_credit_1=new)
    copy_row(conn, "creature_template", "entry", tg["ct_model"], new + 1, name="Test child", kill_credit_1=new,
             kill_credit_2=None)
    copy_row(conn, "creature", "guid", tg["guid"], conn.execute("SELECT MAX(guid) FROM creature").fetchone()[0] + 1,
             creature_id=new, pos_x=-7710.2456)
    conn.execute("INSERT INTO creature_template_locale (creature_id, locale, expansion_mask, name, subname) "
                 "VALUES (?, 'ruRU', 7, ?, NULL)", (new, TEXT))
    # a creature template that references itself, deleted with its dependent rows
    delete_row(conn, kids, "creature_template", {"entry": tg["ct_self"]})
    # two new quests referencing each other; two quests referencing each other deleted
    q = conn.execute("SELECT MAX(entry) FROM quest_template").fetchone()[0] + 1000
    copy_row(conn, "quest_template", "entry", tg["quest_model"], q, title="Quest A")
    copy_row(conn, "quest_template", "entry", tg["quest_model"], q + 1, title="Quest B", prev_quest_id=q)
    conn.execute("UPDATE quest_template SET next_quest_id = ? WHERE entry = ?", (q + 1, q))
    for e in tg["quest_pair"]:
        delete_row(conn, kids, "quest_template", {"entry": e})
    # a condition renumbered: same UNIQUE values, the rows that used it move to the new id
    c, c2 = tg["condition"], conn.execute("SELECT MAX(id) FROM conditions").fetchone()[0] + 1
    users = [(child, ccols[0]) for child, ccols, _, nullable in kids["conditions"] if nullable and len(ccols) == 1]
    moved = {}
    for child, col in users:
        pk = _pk(conn, child)
        moved[(child, col)] = conn.execute(f'SELECT {", ".join(pk)} FROM "{child}" WHERE "{col}" = ?', (c,)).fetchall()
        conn.execute(f'UPDATE "{child}" SET "{col}" = NULL WHERE "{col}" = ?', (c,))
    row = conn.execute("SELECT * FROM conditions WHERE id = ?", (c,)).fetchone()
    conn.execute("DELETE FROM conditions WHERE id = ?", (c,))
    conn.execute(f"INSERT INTO conditions VALUES ({', '.join('?' * len(row))})", (c2, *row[1:]))
    for (child, col), keys in moved.items():
        pk = _pk(conn, child)
        for k in keys:
            conn.execute(f'UPDATE "{child}" SET "{col}" = ? WHERE {" AND ".join(f"{x} = ?" for x in pk)}', (c2, *k))
    if conn.execute("PRAGMA foreign_key_check").fetchall():
        raise RuntimeError("the changed base breaks its foreign keys")
    conn.execute("COMMIT")


def small_base(dest: Path, tg: dict) -> Path:
    """A cut of the base closed under its foreign keys: two rows of each table, the rows `modify` changes and the rows
    that use the renumbered condition, then every parent of every row kept."""
    full = sqlite3.connect(f"file:{BASE}?mode=ro", uri=True)
    tables = [r[0] for r in full.execute("SELECT name FROM sqlite_master WHERE type = 'table' "
                                         "AND name NOT LIKE 'sqlite_%'")]
    whole = {"meta_release", "meta_expansion", "meta_id_range", "meta_override_column"}
    keep = defaultdict(set)
    for t in tables:
        keep[t] |= {r[0] for r in full.execute(f'SELECT rowid FROM "{t}"' + ("" if t in whole else " LIMIT 2"))}
    seeds = [("creature", "guid = ?", (tg["guid"],)), ("creature_template", "entry IN (?, ?)", (tg["ct_self"],
                                                                                             tg["ct_model"])),
             ("quest_template", "entry IN (?, ?, ?)", (*tg["quest_pair"], tg["quest_model"])),
             ("conditions", "id IN (?, ?)", (tg["condition"], tg["condition_big"]))]
    seeds.append(("creature_template_locale", "creature_id = ?", (tg["ct_self"],)))
    for key in ("locale", "locale_null"):
        seeds.append(("creature_template_locale", "creature_id = ? AND locale = ? AND expansion_mask = ?", tg[key]))
    for child, ccols, _, nullable in _fks(full)["conditions"]:
        if nullable and len(ccols) == 1:
            seeds.append((child, f'"{ccols[0]}" = ?', (tg["condition"],)))
    for t, cond, args in seeds:
        keep[t] |= {r[0] for r in full.execute(f'SELECT rowid FROM "{t}" WHERE {cond}', args)}
    fks = {t: defaultdict(list) for t in tables}
    for t in tables:
        for fk in full.execute(f'PRAGMA foreign_key_list("{t}")'):
            fks[t][fk[0]].append(fk)
    todo = [(t, rid) for t in tables for rid in keep[t]]
    while todo:
        t, rid = todo.pop()
        for rows in fks[t].values():
            vals = full.execute(f'SELECT {", ".join(chr(34) + r[3] + chr(34) for r in rows)} FROM "{t}" WHERE rowid = ?',
                                (rid,)).fetchone()
            if any(v is None for v in vals):
                continue
            parent = rows[0][2]
            pcols = [r[4] or _pk(full, parent)[i] for i, r in enumerate(rows)]
            for (prid,) in full.execute(f'SELECT rowid FROM "{parent}" WHERE '
                                        + " AND ".join(f'"{c}" = ?' for c in pcols), vals):
                if prid not in keep[parent]:
                    keep[parent].add(prid)
                    todo.append((parent, prid))
    out = sqlite3.connect(dest)
    for name, sql in full.execute("SELECT name, sql FROM sqlite_master WHERE type = 'table' "
                                  "AND name NOT LIKE 'sqlite_%'"):
        out.execute(sql)
        ids = sorted(keep[name])
        width = len(full.execute(f'PRAGMA table_info("{name}")').fetchall())
        for i in range(0, len(ids), 500):
            part = ids[i:i + 500]
            out.executemany(f'INSERT INTO "{name}" VALUES ({", ".join("?" * width)})',
                            full.execute(f'SELECT * FROM "{name}" WHERE rowid IN ({", ".join("?" * len(part))}) '
                                         'ORDER BY rowid', part))
    for (sql,) in full.execute("SELECT sql FROM sqlite_master WHERE type = 'index' AND sql IS NOT NULL"):
        out.execute(sql)
    out.commit()
    if out.execute("PRAGMA foreign_key_check").fetchall():
        raise RuntimeError("the small base breaks its foreign keys")
    out.close()
    return dest


def changed_copy(src: Path, dest: Path, tg: dict) -> Path:
    shutil.copyfile(src, dest)
    conn = sqlite3.connect(dest, isolation_level=None)
    modify(conn, tg)
    conn.execute("UPDATE meta_release SET title = 'cmdb test target', pending_updates = 1")
    conn.close()
    return dest


# ------------------------------------------------------------------ mutations of a diff file

def _changes(text: str) -> tuple[int, int]:
    return text.index("-- @section changes\n") + len("-- @section changes\n"), text.index("\n-- @section meta_release")


def _line(text: str, pattern: str) -> re.Match:
    a, b = _changes(text)
    m = re.compile(pattern, re.M).search(text, a, b)
    if not m:
        raise RuntimeError(f"no statement {pattern!r} in the diff")
    return m


def _move_after(text: str, first: str, then: str) -> str:
    """Move the line matching `first` just after the line matching `then` (both in the changes)."""
    m = _line(text, first)
    line = text[m.start():m.end() + 1]
    rest = text[:m.start()] + text[m.end() + 1:]
    n = _line(rest, then)
    return rest[:n.end() + 1] + line + rest[n.end() + 1:]


def mutations(text: str, dialect: str, tg: dict, new_ct: int) -> dict[str, str]:
    my = dialect in ("mariadb", "mysql")
    out = {}
    m = _line(text, r"^UPDATE creature_template_locale SET name = '[^\n]*$")
    i = m.start() + m.group().index("Zeile 1") + 6
    out["one character of a text"] = text[:i] + "9" + text[i + 1:]
    m = _line(text, r"^UPDATE creature SET pos_x = .*$")
    j = m.start() + re.search(r"\d(?=[,; ])", m.group()).start()
    out["one digit of a double"] = text[:j] + str((int(text[j]) + 1) % 10) + text[j + 1:]
    m = _line(text, r"^UPDATE conditions SET value_3 = .*$")
    out["a statement lost"] = text[:m.start()] + text[m.end() + 1:]
    out["a parent inserted after its child"] = _move_after(
        text, rf"^INSERT INTO creature_template \(.*VALUES \({new_ct}, .*$", r"^INSERT INTO creature \(.*$")
    out["a parent deleted before its child"] = _move_after(
        text, rf"^DELETE FROM creature_template_locale WHERE creature_id = {tg['ct_self']} .*$",
        rf"^DELETE FROM creature_template WHERE entry = {tg['ct_self']};$")
    out["a reference freed after its row is deleted"] = _move_after(
        text, r"^UPDATE loot_item SET condition_id = NULL WHERE .*$",
        rf"^DELETE FROM conditions WHERE id = {tg['condition']};$")
    m = _line(text, r"^INSERT INTO creature \(.*$")
    out["an insert duplicated"] = text[:m.end() + 1] + text[m.start():m.end() + 1] + text[m.end() + 1:]
    sha = re.search(r"content_sha256 = '([0-9a-f]{64})'", text)
    out["the guard of another origin"] = text[:sha.start(1)] + "0" * 64 + text[sha.end(1):]
    m = re.compile(r"^INSERT INTO meta_release \(.*\n", re.M).search(text, text.index("-- @section meta_release"))
    out["meta_release not replaced"] = text[:m.start()] + text[m.end():]
    out["COMMIT lost"] = text[:text.rindex("COMMIT;")]
    if my:
        out["foreign key checks off"] = text.replace("SET SESSION foreign_key_checks = 1;",
                                                     "SET SESSION foreign_key_checks = 0;")
        # the new template that references itself inserted in one statement (InnoDB refuses it row by row)
        m = _line(text, rf"^INSERT INTO creature_template \(.*VALUES \({new_ct}, .*$")
        toks = list(patch._tokens(m.group(), True, 0))
        k = next(i for i, t in enumerate(toks) if t[:2] == ("w", "VALUES"))
        cols = [t[1] for t in toks[:k] if t[0] == "w"][3:]
        vals = [t[2] for t in toks[k:] if t[0] in "snv"]
        vals[cols.index("kill_credit_1")] = str(new_ct)
        one = m.group()[:m.group().index("VALUES (") + 8] + ", ".join(vals) + ");"
        t2 = text[:m.start()] + one + text[m.end():]
        f = _line(t2, rf"^UPDATE creature_template SET kill_credit_1 = {new_ct} WHERE entry = {new_ct};$")
        out["a row that references itself inserted in one statement"] = t2[:f.start()] + t2[f.end() + 1:]
    return out


# ------------------------------------------------------------------ synthetic bases

def _meta_ddl() -> str:
    schema = (ROOT / "db/schema.sql").read_text(encoding="utf-8")
    return "\n".join(re.search(rf"^CREATE TABLE {t} \(.*?^\);", schema, re.M | re.S).group()
                     for t in ("meta_expansion", "meta_release"))


SYNTH = """
CREATE TABLE node (
    id INTEGER NOT NULL,
    parent_id INTEGER,
    name VARCHAR(16) NOT NULL,
    weight DOUBLE PRECISION,
    PRIMARY KEY (id),
    UNIQUE (name),
    FOREIGN KEY (parent_id) REFERENCES node (id)
);
CREATE TABLE tag (
    node_id INTEGER NOT NULL,
    label TEXT,
    score DOUBLE PRECISION,
    FOREIGN KEY (node_id) REFERENCES node (id)
);
"""


def synthetic(path: Path, nodes: list[tuple], tags: list[tuple]) -> Path:
    if path.exists():
        path.unlink()
    conn = sqlite3.connect(path, isolation_level=None)
    conn.executescript(_meta_ddl() + SYNTH)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("BEGIN")
    conn.execute("INSERT INTO meta_expansion VALUES (1, 'vanilla', 5875)")
    conn.execute("INSERT INTO meta_release (release_id, version_major, version_minor, channel, build_date, title, "
                 "pending_updates, content_sha256, commit_sha) VALUES (1, 1, 0, 'dev', NULL, 'synthetic', 0, NULL, NULL)")
    conn.executemany("INSERT INTO node VALUES (?, NULL, ?, ?)", [(i, n, w) for i, _, n, w in nodes])
    conn.executemany("UPDATE node SET parent_id = ? WHERE id = ?", [(p, i) for i, p, _, _ in nodes if p is not None])
    conn.executemany("INSERT INTO tag VALUES (?, ?, ?)", tags)
    conn.execute("COMMIT")
    conn.close()
    return path


def check_synthetic(tmp: Path) -> list[str]:
    problems = []
    keep = [(1, None, "root", 1.0), (5, None, "x", None), (7, None, "w", 0.5), (8, None, "y", 2.5),
            (30, None, "r", 3.60524), (31, 30, "uses r", None)]
    a = synthetic(tmp / "syn-a.sqlite", keep + [(2, 3, "two", None), (3, 2, "three", 1e-300)],
                  [(1, "a", 0.5)] * 3 + [(1, None, None), (2, "gone", 1.0)] + [(5, "dup\r\n'", None)] * 2)
    b = synthetic(tmp / "syn-b.sqlite",
                  [(1, None, "root", 1.0), (6, None, "x", 7.0), (7, None, "y", 0.5), (8, None, "z", 2.5),
                   (32, None, "r", 3.60524), (31, 32, "uses r", None),
                   (10, 11, "ten", 1.0e300), (11, 10, "eleven", -0.0), (12, 12, "self", 5e-324)],
                  [(1, "a", 0.5)] + [(1, None, None)] * 2 + [(10, "new", 3.60524), (12, None, None)])
    r = patch.make(a, b, tmp / "syn")
    errs = patch.prove(a, b, list(r["files"].values()), jobs=1)
    for f, e in errs.items():
        if e:
            problems.append(f"synthetic diff {f.name}: {e[:2]}")
    text = r["files"]["mariadb"].read_text(encoding="utf-8")
    i_up, i_y = text.index("UPDATE node SET name = 'z' WHERE id = 8;"), text.index("UPDATE node SET name = 'y' WHERE id = 7;")
    if i_up > i_y:
        problems.append("synthetic: a UNIQUE value taken before it is freed")
    if "DELETE FROM tag WHERE node_id = 1 AND label = 'a' AND score = 0.5;" not in text:
        problems.append("synthetic: copies of a row without primary key not deleted by their whole content")
    if "UPDATE node SET parent_id = 12 WHERE id = 12;" not in text:
        problems.append("synthetic: a new row that references itself not inserted in two steps")
    # a swap of UNIQUE values cannot be ordered; two schemas have no diff
    s1 = synthetic(tmp / "swap-a.sqlite", [(20, None, "p", None), (21, None, "q", None)], [])
    s2 = synthetic(tmp / "swap-b.sqlite", [(20, None, "q", None), (21, None, "p", None)], [])
    try:
        patch.make(s1, s2, tmp / "swap")
        problems.append("synthetic: a swap of UNIQUE values was given an order")
    except patch.DiffError:
        pass
    other = tmp / "other.sqlite"
    shutil.copyfile(s1, other)
    conn = sqlite3.connect(other)
    conn.execute("CREATE INDEX node_weight ON node (weight)")
    conn.close()
    try:
        patch.make(s1, other, tmp / "other")
        problems.append("synthetic: bases with different schemas were given a diff")
    except patch.DiffError:
        pass
    return problems


# ------------------------------------------------------------------ the checks

def check_full(tmp: Path, tg: dict) -> tuple[list[str], dict]:
    problems = []
    target = changed_copy(BASE, tmp / "full-b.sqlite", tg)
    states = patch.base_states(BASE, target)
    r = patch.make(BASE, target, tmp / "full", states=states)
    for f, errs in patch.prove(BASE, target, list(r["files"].values()), states=states).items():
        if errs:
            problems.append(f"full diff {f.name}: {errs[:3]}")
    sq = r["files"]["sqlite"].read_text(encoding="utf-8")
    if f"pos_x = {patch.sqlite_double(3.60524)}" not in sq or "CAST(" not in patch.sqlite_double(3.60524):
        problems.append("SQLite file: 3.60524 not written as an exact expression")
    if "pos_x = 3.60524" not in r["files"]["mariadb"].read_text(encoding="utf-8"):
        problems.append("MariaDB file: 3.60524 not written as its shortest decimal")
    empty = patch.make(BASE, BASE, tmp / "empty", states=(states[0], states[0]))
    for f, errs in patch.prove(BASE, BASE, list(empty["files"].values()), states=(states[0], states[0])).items():
        if errs:
            problems.append(f"empty diff {f.name}: {errs[:3]}")
        a, b = _changes(f.read_text(encoding="utf-8"))
        if f.read_text(encoding="utf-8")[a:b].strip():
            problems.append(f"empty diff {f.name}: statements besides meta_release")
    sizes = {d: p.stat().st_size for d, p in r["files"].items()}
    return problems, {"rows": r["rows"], "statements": r["statements"], "sizes": sizes,
                      "full_size": BASE.stat().st_size}


def check_mutations(tmp: Path, tg: dict) -> list[str]:
    problems = []
    small = small_base(tmp / "small-a.sqlite", tg)
    target = changed_copy(small, tmp / "small-b.sqlite", tg)
    states = patch.base_states(small, target, jobs=1)
    r = patch.make(small, target, tmp / "small", states=states)
    for f, errs in patch.prove(small, target, list(r["files"].values()), states=states, jobs=1).items():
        if errs:
            problems.append(f"small diff {f.name}: {errs[:3]}")
    conn = sqlite3.connect(target)
    new_ct = conn.execute("SELECT entry FROM creature_template WHERE name = ?", ("Test 'new' \\ creature",)).fetchone()[0]
    conn.close()
    jobs = []
    for d, path in r["files"].items():
        text = path.read_text(encoding="utf-8")
        for name, bad in mutations(text, d, tg, new_ct).items():
            alt = tmp / f"mut-{len(jobs)}-{d}.sql"
            alt.write_text(bad, encoding="utf-8", newline="\n")
            jobs.append((name, d, alt))
    got = patch.prove(small, target, [j[2] for j in jobs], states=states)
    for name, d, alt in jobs:
        if not got[alt]:
            problems.append(f"{d}: mutation not caught: {name}")
    wrong = patch.prove(target, target, list(r["files"].values()), jobs=1)
    if any(not e for e in wrong.values()):
        problems.append("a diff proven against another origin was accepted")
    # the SQLite file run in one go, as a core does, on a release base that is not its origin: stopped, unchanged
    other = tmp / "other.sqlite"
    shutil.copyfile(target, other)
    conn = sqlite3.connect(other, isolation_level=None)
    conn.execute("UPDATE meta_release SET content_sha256 = ?", (states[1]["content_sha256"],))
    before = release.content_sha256(conn)
    try:
        conn.executescript(r["files"]["sqlite"].read_text(encoding="utf-8"))
        problems.append("the SQLite diff ran on a base that is not its origin")
    except sqlite3.IntegrityError:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
    if release.content_sha256(conn) != before:
        problems.append("the SQLite diff changed a base that is not its origin")
    conn.close()
    return problems


def run() -> tuple[list[str], dict]:
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        tg = targets(sqlite3.connect(f"file:{BASE}?mode=ro", uri=True))
        full, info = check_full(tmp, tg)
        return full + check_mutations(tmp, tg) + check_synthetic(tmp), info


def test_patch():
    assert run()[0] == []


if __name__ == "__main__":
    probs, info = run()
    if probs:
        print("\n".join(probs))
    else:
        sz = info["sizes"]
        print(f"diffs proven in 4 dialects (rows {info['rows']}, {info['statements']} statements, SQLite file "
              f"{sz['sqlite']:,} bytes vs base {info['full_size']:,}); every altered diff caught; multisets, cycles, "
              "UNIQUE order, swap refused, schemas compared")
    sys.exit(1 if probs else 0)
