"""The database itself: db/ (D64). The repository is the database; updates/ holds the pending changes.

    python3 -I tools/db.py build [--out out/db.sqlite]    # db/ -> a SQLite base (a local build of db/VERSION)
    python3 -I tools/db.py check [--conversion BASE]      # db/ canonical; versions of the conversion alone: equal to it
    python3 -I tools/db.py consolidate [--major] [--allow-empty]   # apply updates/ into db/, next version
    python3 -I tools/db.py dump --from BASE               # rewrite db/data/ from a SQLite base (used once, v1.0)

db/:
    VERSION                MAJOR.MINOR of the base (schema/version.py)
    schema.sql             SQLite DDL, generated from the model schema/ by schema/build.py (with its contract rows),
                           and its dialects schema.mariadb.sql / schema.postgresql.sql
    data/<table>.sql       one file per non-empty table; the *_locale tables have one file per locale,
                           data/<table>.<locale>.sql (smaller files, a translation change touches one language)
A data file starts with `-- cmdb data: <table> (<col>, <col>, ...)` (the loader refuses a list that differs from the
schema), then one `INSERT INTO <table> VALUES (...);` per row, rows in primary-key order. Values: NULL; integers;
doubles as the shortest text that reads back to the same double; text in single quotes, quotes doubled, line breaks
kept as they are. Not in data/: meta_release (written by every build) and the contract tables, whose rows are part of
the schema (meta_expansion, meta_id_range, meta_override_column). Each file is valid SQL, but load db/ with
`tools/db.py build`: it parses the values itself, because SQLite's own text-to-double conversion is not always
correctly rounded (3.60524 is read as 3.6052400000000002; Python, MariaDB and PostgreSQL read it exactly).

Consolidation (every week by the workflow `weekly`, or by hand): build db/, apply the queue (tools/updates.py: content
only, every statement changes rows, foreign keys intact, independent updates), audit the result, rewrite db/data/,
delete the applied updates, and raise db/VERSION (minor; --major: next major, chosen by the maintainer). The commit
that follows is the release; the commits that added the updates are its change log.
"""
from __future__ import annotations

import argparse
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "schema")]
import export_sql  # noqa: E402  (value formatting, PostgreSQL-style literals = SQLite literals)
import version as VER  # noqa: E402

DB = ROOT / "db"
UPDATES = ROOT / "updates"
HEADER = re.compile(r"^-- cmdb data: (\w+) \(([^)]*)\)$")
NOT_DUMPED = {"meta_release"}
# Versions whose content is the conversion of the three source databases alone (generator/), no update consolidated.
# The step "db/ equal to the conversion" checks them.
CONVERSION_VERSIONS = {(1, 0)}


def _read(path: Path) -> str:
    """A data file exactly as written: no newline translation (texts may hold carriage returns)."""
    with open(path, encoding="utf-8", newline="") as fh:
        return fh.read()


def contract_tables(schema_sql: str) -> set[str]:
    return set(re.findall(r"^INSERT INTO (\w+) ", schema_sql, re.M))


def _layout(conn: sqlite3.Connection, table: str) -> tuple[list[str], list[str], list[str]]:
    return export_sql.table_layout(conn, table)


def data_files(conn: sqlite3.Connection, schema_sql: str):
    """Yield (file name, text) of every data file of the base, in name order."""
    skip = NOT_DUMPED | contract_tables(schema_sql)
    tables = sorted(r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table' "
                                               "AND name NOT LIKE 'sqlite_%'") if r[0] not in skip)
    for t in tables:
        cols, types, pk = _layout(conn, t)
        fmts = [export_sql.formatter(export_sql._kind(ty), "postgresql", f"{t}.{c}") for c, ty in zip(cols, types)]
        order = ", ".join(f'"{c}"' for c in (pk or cols))
        head = f"-- cmdb data: {t} ({', '.join(cols)})\n"
        sel = f'SELECT {", ".join(chr(34) + c + chr(34) for c in cols)} FROM "{t}"'
        split = t.endswith("_locale") and "locale" in cols
        groups = [r[0] for r in conn.execute(f'SELECT DISTINCT locale FROM "{t}" ORDER BY locale')] if split else [None]
        for g in groups:
            q = sel + (" WHERE locale = ?" if split else "") + f" ORDER BY {order}"
            lines = [f"INSERT INTO {t} VALUES (" + ", ".join(f(v) for f, v in zip(fmts, r)) + ");\n"
                     for r in conn.execute(q, (g,) if split else ())]
            if lines:
                yield (f"{t}.{g}.sql" if split else f"{t}.sql"), head + "".join(lines)


def dump(base: Path, db: Path = DB) -> dict:
    """Rewrite db/data/ from a SQLite base: canonical files, stale files removed. {'written', 'unchanged', 'removed'}."""
    conn = sqlite3.connect(f"file:{base}?mode=ro", uri=True)
    schema_sql = (db / "schema.sql").read_text(encoding="utf-8")
    out = db / "data"
    out.mkdir(parents=True, exist_ok=True)
    seen, stats = set(), {"written": 0, "unchanged": 0, "removed": 0}
    for name, text in data_files(conn, schema_sql):
        seen.add(name)
        p = out / name
        if p.exists() and _read(p) == text:
            stats["unchanged"] += 1
            continue
        p.write_text(text, encoding="utf-8", newline="\n")
        stats["written"] += 1
    for p in out.glob("*.sql"):
        if p.name not in seen:
            p.unlink()
            stats["removed"] += 1
    conn.close()
    return stats


def build(out: Path, db: Path = DB, title: str | None = None) -> Path:
    """db/schema.sql + db/data/*.sql -> a SQLite base with a local-build meta_release row (channel 'dev')."""
    major, minor = VER.read(db / "VERSION")
    if out.exists():
        out.unlink()
    out.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(out, isolation_level=None)
    conn.execute("PRAGMA foreign_keys = OFF")
    conn.execute("PRAGMA journal_mode = MEMORY")
    conn.execute("PRAGMA synchronous = OFF")
    conn.executescript((db / "schema.sql").read_text(encoding="utf-8"))
    conn.execute("PRAGMA foreign_keys = OFF")          # schema.sql turns them on: load in any order, check at the end
    for p in sorted((db / "data").glob("*.sql")):
        text = _read(p)
        first, _, body = text.partition("\n")
        m = HEADER.match(first)
        if not m:
            raise ValueError(f"{p}: first line must be `-- cmdb data: <table> (<columns>)`")
        table, cols = m.group(1), m.group(2).split(", ")
        want = [r[1] for r in conn.execute(f'PRAGMA table_info("{table}")')]
        if cols != want:
            raise ValueError(f"{p}: columns {cols} differ from the schema {want}")
        rows = parse_rows(body, table, p)
        conn.execute("BEGIN")
        try:
            conn.executemany(f'INSERT INTO "{table}" VALUES ({", ".join("?" * len(cols))})', rows)
        except sqlite3.Error as ex:
            raise ValueError(f"{p}: {ex}") from ex
        conn.execute("COMMIT")
    conn.execute("BEGIN")
    conn.execute("INSERT INTO meta_release (release_id, version_major, version_minor, channel, build_date, title, "
                 "pending_updates, content_sha256, commit_sha) VALUES (1, ?, ?, 'dev', NULL, ?, 0, NULL, NULL)",
                 (major, minor, title or f"cmdb v{VER.text(major, minor)} (local build)"))
    conn.execute("COMMIT")
    bad = conn.execute("PRAGMA foreign_key_check").fetchall()
    if bad:
        raise ValueError(f"db/ violates {len(bad)} foreign keys, e.g. {bad[:3]}")
    conn.close()
    return out


_VALUE = re.compile(r"'((?:[^']|'')*)'|(NULL)|(-?[0-9][0-9.eE+-]*)")


def parse_rows(body: str, table: str, where: Path) -> list[tuple]:
    """The rows of a data file, values parsed here: SQLite's own text-to-double conversion is not always correctly
    rounded (e.g. 3.60524 -> 3.6052400000000002), Python's float() is. Only `INSERT INTO <table> VALUES (...);`
    statements, one value list each, are accepted."""
    head = f"INSERT INTO {table} VALUES ("
    rows, pos, n = [], 0, len(body)
    while pos < n:
        if not body.startswith(head, pos):
            raise ValueError(f"{where}: only `{head}...);` statements are allowed, at offset {pos}: "
                             f"{body[pos:pos + 60]!r}")
        pos += len(head)
        row = []
        while True:
            m = _VALUE.match(body, pos)
            if not m:
                raise ValueError(f"{where}: cannot read a value at offset {pos}: {body[pos:pos + 60]!r}")
            if m.group(1) is not None:
                row.append(m.group(1).replace("''", "'"))
            elif m.group(2):
                row.append(None)
            else:
                x = m.group(3)
                row.append(float(x) if any(c in x for c in ".eE") else int(x))
            pos = m.end()
            if body.startswith(", ", pos):
                pos += 2
            elif body.startswith(");\n", pos):
                pos += 3
                break
            else:
                raise ValueError(f"{where}: expected `, ` or `);` at offset {pos}: {body[pos:pos + 60]!r}")
        rows.append(tuple(row))
    return rows


def check(db: Path = DB, conversion: Path | None = None) -> list[str]:
    """db/ canonical (build then dump gives the same bytes); while db/VERSION is the conversion version, the build has
    the content of the conversion (`conversion` = the generator output)."""
    sys.path.insert(0, str(ROOT / "tools"))
    import release                                       # content_sha256
    problems = []
    with tempfile.TemporaryDirectory() as tmp:
        try:
            base = build(Path(tmp) / "db.sqlite", db)
        except (ValueError, sqlite3.Error) as ex:
            return [f"db/ does not build: {ex}"]
        copy = Path(tmp) / "db"
        shutil.copytree(db, copy, ignore=shutil.ignore_patterns("data"))
        dump(base, copy)
        a = {p.name: p.read_bytes() for p in (db / "data").glob("*.sql")}
        b = {p.name: p.read_bytes() for p in (copy / "data").glob("*.sql")}
        diff = sorted(n for n in a.keys() | b.keys() if a.get(n) != b.get(n))
        if diff:
            problems.append(f"db/data is not canonical (build then dump differs): {diff[:5]}")
        if conversion and VER.read(db / "VERSION") in CONVERSION_VERSIONS:
            fa = release.content_sha256(sqlite3.connect(f"file:{base}?mode=ro", uri=True))
            fb = release.content_sha256(sqlite3.connect(f"file:{conversion}?mode=ro", uri=True))
            if fa != fb:
                problems.append(f"db/ at v{VER.text(*VER.read(db / 'VERSION'))} differs from the conversion {conversion}")
    return problems


def consolidate(major: bool = False, db: Path = DB, updates: Path = UPDATES, audit: bool = True,
                allow_empty: bool = False) -> str | None:
    """Apply the queue into db/ and raise the version; returns the new version, or None if there was nothing to do.
    allow_empty: a new version even without update (a change of the schema, decided by the maintainer)."""
    import updates as UP
    queue = UP.load(updates)
    if not queue and not major and not allow_empty:
        return None
    old = VER.read(db / "VERSION")
    with tempfile.TemporaryDirectory() as tmp:
        base = build(Path(tmp) / "db.sqlite", db)
        conn = sqlite3.connect(base, isolation_level=None)
        conn.execute("PRAGMA foreign_keys = ON")
        UP.apply_all(conn, updates)
        conn.close()
        if audit:
            r = subprocess.run([sys.executable, "-I", str(ROOT / "tools/audit.py"), "--invariants", str(base)],
                               capture_output=True, text=True)
            if r.returncode:
                raise SystemExit(f"audit of the consolidated base FAILED, db/ unchanged:\n{r.stdout[-3000:]}")
        dump(base, db)
    for u in queue:
        (updates / f"{u.name}.sql").unlink()
    new = (old[0] + 1, 0) if major else (old[0], old[1] + 1)
    VER.write(*new, db / "VERSION")
    return VER.text(*new)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--out", type=Path, default=ROOT / "out/db.sqlite")
    c = sub.add_parser("check")
    c.add_argument("--conversion", type=Path, help="generator output to compare with while db/ is at v1.0")
    k = sub.add_parser("consolidate")
    k.add_argument("--major", action="store_true", help="next major version (the maintainer's call)")
    k.add_argument("--allow-empty", action="store_true",
                   help="a new version even when no update waits (e.g. after a change of the schema)")
    d = sub.add_parser("dump")
    d.add_argument("--from", dest="base", type=Path, required=True)
    a = ap.parse_args(argv)
    if a.cmd == "build":
        build(a.out)
        print(f"db/ v{VER.text(*VER.read())} -> {a.out}")
        return 0
    if a.cmd == "check":
        problems = check(conversion=a.conversion)
        v = VER.text(*VER.read())
        conv = ("; equal to the conversion" if a.conversion and VER.read() in CONVERSION_VERSIONS else
                ("; not a version of the conversion alone, not compared" if a.conversion else ""))
        print("\n".join(problems) if problems else f"db/ v{v} OK: canonical files, foreign keys intact{conv}")
        return 1 if problems else 0
    if a.cmd == "consolidate":
        v = consolidate(a.major, allow_empty=a.allow_empty)
        print(f"db/ consolidated: v{v}" if v else "no pending update: nothing to consolidate")
        return 0
    st = dump(a.base)
    print(f"db/data from {a.base}: {st}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
