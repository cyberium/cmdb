#!/usr/bin/env python3
"""Counter-proof of db/ and the release files (D64): tools/db.py and tools/dump_check.py must catch errors (the
updates: tests/test_updates.py).

    python3 -I tests/test_release.py        # also under pytest (needs out/cmdb.sqlite)

SQL files: a small base is cut from out/cmdb.sqlite (every table, a few rows each, chosen to hold quotes,
backslashes, line breaks, non-ASCII text, NULLs, doubles and 64-bit integers), exported in the three dialects by
tools/export_sql.py and proven identical by tools/dump_check.py; then each file is altered once per mutation (one
character of a text, the last digit of a double, NULL -> '', a lost escape, a lost row, two rows swapped, a changed
CHECK, a dropped index, a dropped foreign key, a table missing from the drop list, a broken quote) and every mutation
must be reported. db/: a small db/ folder dumped from the small base builds back to the same content and is
canonical; altered (two rows swapped, a double written another way, an extra statement, a header that differs from
the schema), it is reported. Fingerprint: one changed cell changes content_sha256, the file layout does not.
"""
from __future__ import annotations

import re
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "schema")]
import dump_check  # noqa: E402
import export_sql  # noqa: E402
import release  # noqa: E402

BASE = ROOT / "out/db.sqlite"      # a build of db/ (tools/db.py build)
SPECIAL = ("'", "\\", "\n", "\r", "é", "ё", "中")
CONTRACT = set(re.findall(r"^INSERT INTO (\w+) ", (ROOT / "db/schema.sql").read_text(encoding="utf-8"), re.M))


def small_base(dest: Path) -> Path:
    """Every table of the base with a few rows each, the rows holding special characters preferred."""
    full = sqlite3.connect(f"file:{BASE}?mode=ro", uri=True)
    out = sqlite3.connect(dest)
    for name, sql in full.execute("SELECT name, sql FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"):
        out.execute(sql)
        info = full.execute(f'PRAGMA table_info("{name}")').fetchall()
        texts = [r[1] for r in info if "CHAR" in r[2].upper() or "TEXT" in r[2].upper()]
        if name in CONTRACT:                       # rows of the schema itself: all of them (tools/db.py)
            out.executemany(f'INSERT INTO "{name}" VALUES ({", ".join("?" * len(full.execute(f"PRAGMA table_info({name})").fetchall()))})',
                            full.execute(f'SELECT * FROM "{name}"'))
            continue
        rows = list(full.execute(f'SELECT * FROM "{name}" LIMIT 3'))
        for ch in SPECIAL:
            if texts:
                cond = " OR ".join(f'instr("{c}", ?) > 0' for c in texts)
                rows += list(full.execute(f'SELECT * FROM "{name}" WHERE {cond} LIMIT 2', [ch] * len(texts)))
        reals = [r[1] for r in info if r[2].upper().startswith("DOUBLE")]
        for c in reals[:2]:
            rows += list(full.execute(f'SELECT * FROM "{name}" WHERE "{c}" != CAST("{c}" AS INTEGER) LIMIT 2'))
        big = [r[1] for r in info if r[2].upper() == "BIGINT"]
        for c in big[:2]:
            rows += list(full.execute(f'SELECT * FROM "{name}" WHERE abs("{c}") > 2147483647 LIMIT 2'))
        marks = ", ".join("?" * len(info))
        out.executemany(f'INSERT OR IGNORE INTO "{name}" VALUES ({marks})', rows)
    for (sql,) in full.execute("SELECT sql FROM sqlite_master WHERE type = 'index' AND sql IS NOT NULL"):
        out.execute(sql)
    out.commit()
    out.close()
    return dest


def first(text: str, pattern: str, start: int = 0) -> re.Match:
    m = re.compile(pattern, re.M).search(text, start)
    if not m:
        raise RuntimeError(f"anchor {pattern!r} not found")
    return m


def mutations(text: str, dialect: str) -> dict[str, str]:
    data = text.index("-- @section data")
    out = {}
    m = first(text, r"'[A-Za-z][^'\\\n]{3,}'", data)
    out["one character of a text"] = text[:m.start() + 1] + ("X" if text[m.start() + 1] != "X" else "Y") + text[m.start() + 2:]
    m = first(text, r"(?<=[ (])-?\d+\.\d*[1-8](?=[,)])", data)
    d = m.group()
    out["last digit of a double"] = text[:m.start()] + d[:-1] + str(int(d[-1]) + 1) + text[m.end():]
    m = first(text, r"(?<=[ (])NULL(?=[,)])", data)
    out["NULL -> ''"] = text[:m.start()] + "''" + text[m.end():]
    m = first(text, r"\),\n\(", data)
    end = text.index("\n", m.end())
    out["a row lost"] = text[:m.start() + 1] + text[end:]
    m = first(text, r"^\(.*\),\n(\(.*\))[,;]$", data)
    line1_end = text.index("\n", m.start())
    r1, r2 = text[m.start():line1_end - 1], m.group(1)
    if r1 != r2:
        out["two rows swapped"] = text[:m.start()] + r2 + "," + text[line1_end:m.start(1)] + r1 + text[m.end(1):]
    m = first(text, r"CHECK \(", text.index("-- @section tables"))
    out["a CHECK changed"] = text[:m.end()] + "1 = 1 OR " + text[m.end():]
    m = first(text, r"^CREATE INDEX .*;\n", text.index("-- @section indexes"))
    out["an index dropped"] = text[:m.start()] + text[m.end():]
    m = first(text, r"^ALTER TABLE .* FOREIGN KEY .*;\n", text.index("-- @section foreign_keys"))
    out["a foreign key dropped"] = text[:m.start()] + text[m.end():]
    m = first(text, r"^DROP TABLE IF EXISTS (\w+), ", text.index("-- @section drop"))
    out["a table missing from the drop list"] = text[:m.start(1)] + text[m.end():]
    if dialect == "postgresql":
        m = first(text, r"''", data)
        out["a doubled quote made single"] = text[:m.start()] + "'" + text[m.end():]
    else:
        m = first(text, r"\\[n'\\]", data)
        out["an escape lost"] = text[:m.start()] + text[m.start() + 1:]
    return out


def check_sql_files(tmp: Path) -> list[str]:
    base = small_base(tmp / "small.sqlite")
    problems = []
    for d in export_sql.DIALECTS:
        path = tmp / f"cmdb-{d}.sql"
        export_sql.export(base, path, d)
        errs = dump_check.check_file(path, base)
        if errs:
            problems.append(f"{d}: clean export reported: {errs[:2]}")
            continue
        text = path.read_text(encoding="utf-8")
        for name, bad in mutations(text, d).items():
            alt = tmp / f"mut-{d}.sql"
            alt.write_text(bad, encoding="utf-8")
            try:
                errs = dump_check.check_file(alt, base)
            except Exception as ex:          # noqa: BLE001  an unreadable file is caught too
                errs = [str(ex)]
            if not errs:
                problems.append(f"{d}: mutation not caught: {name}")
    return problems


CT = "(SELECT MIN(entry) FROM creature_template)"
IT = "(SELECT MIN(entry) FROM item_template)"
CHANGES = (f"UPDATE creature_template SET scale = 2.5 WHERE entry = {CT}",
           f"UPDATE item_template SET buy_price = buy_price + 1 WHERE entry = {IT}")
DB_MUTATIONS = {   # {case: function(text of the first data file with >= 2 rows) -> altered text}
    "two rows swapped": lambda t: _swap(t),
    "double written another way": lambda t: t,          # replaced below on a file with a double
    "extra statement": lambda t: t + "DELETE FROM creature_template;\n",
    "header columns differ": lambda t: t.replace(", ", ",  ", 1),
}


def _swap(text: str) -> str:
    head, *rows = text.split("\nINSERT INTO ")
    rows[0], rows[1] = rows[1], rows[0]
    return "\nINSERT INTO ".join([head] + rows)


def check_db(tmp: Path) -> list[str]:
    import db as DBT
    import version as VER
    problems = []
    base = tmp / "upd.sqlite"
    shutil.copyfile(tmp / "small.sqlite", base)
    conn = sqlite3.connect(base, isolation_level=None)
    while bad := conn.execute("PRAGMA foreign_key_check").fetchall():   # the cut base: drop its dangling rows
        for table, rowid, _, _ in bad:
            conn.execute(f'DELETE FROM "{table}" WHERE rowid = ?', (rowid,))
    conn.close()
    # a db/ folder of the small base: schema, version, data
    db = tmp / "db"
    (db / "data").mkdir(parents=True)
    shutil.copyfile(ROOT / "db/schema.sql", db / "schema.sql")
    VER.write(1, 4, path=db / "VERSION")
    DBT.dump(base, db)
    if DBT.check(db):
        problems.append(f"clean db/ reported: {DBT.check(db)[:2]}")
    built = DBT.build(tmp / "built.sqlite", db)
    before = release.content_sha256(sqlite3.connect(built))
    if before != release.content_sha256(sqlite3.connect(base)):
        problems.append("db/ dump then build changes the content")
    # db/ files altered: never canonical
    files = sorted((db / "data").glob("*.sql"), key=lambda p: -p.stat().st_size)
    many = next(p for p in files if p.read_text(encoding="utf-8").count("\nINSERT INTO ") >= 2)
    dbl = next(p for p in files if re.search(r"[(, ]-?\d+\.\d*[1-9](?=[,)])", p.read_text(encoding="utf-8")))
    for case, fn in DB_MUTATIONS.items():
        target = dbl if case.startswith("double") else many
        original = target.read_bytes()
        text = original.decode("utf-8")
        if case.startswith("double"):
            m = re.search(r"(?<=[(, ])(-?\d+\.\d*[1-9])(?=[,)])", text)
            text = text[:m.end()] + "0" + text[m.end():]         # 1.25 -> 1.250: same value, not canonical
        else:
            text = fn(text)
        target.write_text(text, encoding="utf-8", newline="\n")
        if not DBT.check(db):
            problems.append(f"db/ mutation not caught: {case}")
        target.write_bytes(original)
    # fingerprint: a changed cell changes it, the file layout does not
    work = tmp / "upd-work.sqlite"
    shutil.copyfile(built, work)
    conn = sqlite3.connect(work, isolation_level=None)
    for st in CHANGES:
        if conn.execute(st).rowcount != 1:
            problems.append(f"fingerprint: {st} changes no row in the small base")
    updated = release.content_sha256(conn)
    if updated == before:
        problems.append("fingerprint unchanged by changed cells")
    conn.execute("VACUUM")
    if release.content_sha256(conn) != updated:
        problems.append("fingerprint changed by VACUUM (file layout)")
    conn.close()
    return problems


def run() -> list[str]:
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        return check_sql_files(tmp) + check_db(tmp)


def test_release():
    assert run() == []


if __name__ == "__main__":
    probs = run()
    print("\n".join(probs) if probs else "release counter-proof: every SQL file and db/ file error caught; clean exports "
          "identical; fingerprint stable")
    sys.exit(1 if probs else 0)
