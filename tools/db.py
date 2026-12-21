"""The database itself: db/ (D64, D66). The repository is the database, always current; updates/ holds its history.

    python3 -I tools/db.py build [--out out/db.sqlite]    # db/ -> a SQLite base (a local build of db/VERSION)
    python3 -I tools/db.py check [--conversion BASE]      # db/ canonical; versions of the conversion alone: equal to it
    python3 -I tools/db.py release [--initial] [--date D] # a human release: SS + 1, its series opens (D67)
    python3 -I tools/db.py prerelease [--date D]          # the Sunday prerelease: a new series SS.RR-AASS
    python3 -I tools/db.py schema-revision                # RR + 1, with a change of db/schema.sql
    python3 -I tools/db.py dump --from BASE               # rewrite db/data/ from a SQLite base

db/:
    VERSION                SS.RR-AASS: the version and the week of the current series (schema/version.py)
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

db/ changes through updates applied one at a time (tools/updates.py apply: db/data rewritten, the update moved to
updates/applied/<NNNN>_<name>.sql). Its state is the nightly CMDB-SS.RR-AASS.NNNN, NNNN = the files of updates/applied/
(D67). The anchors move updates/applied/ to updates/<their name>/ (their change log) and rewrite db/VERSION:
  release          by hand (workflow `release`): SS + 1; RR = 00 when db/schema.sql is the previous release's, 01
                   otherwise (computed); its week opens the series (db/VERSION SS.RR-AASS). --initial: the first release
                   of this naming keeps SS.RR (CMDB-01.00, the published v1.0).
  prerelease       every Sunday (workflow `prerelease`) when db/ changed since the latest anchor (updates applied, or
                   data / schema changed by a commit without update file, D70): the week of the day opens a new series
                   (refused when the series of that week is already open, e.g. by a release).
  schema-revision  RR + 1, in the commit that changes db/schema.sql (tools/check.py refuses a schema that differs from
                   the published states of the same SS.RR).
A prerelease with nothing to do (db/ unchanged since the anchor, the series of the week open already) exits with 3; any
other refusal (no series yet, updates/ not in order...) with 1.
"""
from __future__ import annotations

import argparse
import datetime
import re
import shutil
import sqlite3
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
# Versions whose content is the conversion of the three source databases alone (generator/), no update applied.
# The step "db/ equal to the conversion" checks them.
CONVERSION_VERSIONS = {(1, 0)}
REFUSED = 3            # exit code of a prerelease with nothing to do (class Refused): not a failure


class Refused(ValueError):
    """Nothing to do (no update since the anchor, the series of the week open already): not an error."""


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
    ss, rr, week = VER.read_series(db / "VERSION")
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
    conn.execute("INSERT INTO meta_release (release_id, version_major, version_minor, prerelease_week, channel, "
                 "build_date, title, pending_updates, content_sha256, commit_sha) "
                 "VALUES (1, ?, ?, ?, 'dev', NULL, ?, 0, NULL, NULL)",
                 (ss, rr, week, title or VER.name(ss, rr, week) + " (local build)"))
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


def is_conversion(db: Path = DB) -> bool:
    """db/ holds the conversion alone: its version is one the conversion made, and no update was applied since."""
    applied = db.parent / "updates" / "applied"
    return VER.read(db / "VERSION") in CONVERSION_VERSIONS and not any(applied.glob("*.sql"))


def check(db: Path = DB, conversion: Path | None = None) -> list[str]:
    """db/ canonical (build then dump gives the same bytes); while db/ holds the conversion alone (is_conversion), the
    build has the content of the conversion (`conversion` = the generator output)."""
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
        if conversion and is_conversion(db):
            fa = release.content_sha256(sqlite3.connect(f"file:{base}?mode=ro", uri=True))
            fb = release.content_sha256(sqlite3.connect(f"file:{conversion}?mode=ro", uri=True))
            if fa != fb:
                problems.append(f"db/ at {VER.name(*VER.read(db / 'VERSION'))} differs from the conversion "
                                f"{conversion}")
    return problems


def _archive(updates: Path, name: str) -> int:
    """Move updates/applied/*.sql to updates/<name>/ (the change log of an anchor); the number of files moved."""
    import updates as UP
    bad = UP.layout_problems(updates)
    if bad:
        raise ValueError("updates/ is not in order: " + "; ".join(bad))
    files = UP.applied(updates)
    dest = updates / name
    if dest.exists():
        raise ValueError(f"{dest} exists already")
    if files:
        dest.mkdir(parents=True)
        for f in files:
            f.rename(dest / f.name)
    return len(files)


def _today() -> datetime.date:
    return datetime.datetime.now(datetime.timezone.utc).date()


def release(db: Path = DB, updates: Path = UPDATES, date: datetime.date | None = None,
            previous_schema: str | None = None, initial: bool = False) -> str:
    """The next human release (D67): SS + 1 and RR = 00 when db/schema.sql equals previous_schema (the schema of the
    previous release; None: there is none), 01 otherwise; the series of the week of `date` opens (db/VERSION
    SS.RR-AASS); updates/applied/ archived into updates/<name>/. initial: SS.RR kept (the first release of this
    naming). Returns the name of the release."""
    ss, rr, week = VER.read_series(db / "VERSION")
    w = VER.week_of(date or _today())
    if week is not None and w < week:
        raise ValueError(f"week {w:04d} is before the current series {week:04d}")
    if initial:
        new = (ss, rr)
    else:
        same = previous_schema is None or previous_schema == (db / "schema.sql").read_text(encoding="utf-8")
        new = (ss + 1, 0 if same else 1)
    name = VER.name(*new)
    _archive(updates, name)
    VER.write(*new, w, db / "VERSION")
    return name


def changed_since_anchor(root: Path = ROOT) -> bool | None:
    """db/data or db/schema.sql (working tree) differs from the latest published anchor of HEAD's history; None when no
    anchor is published (or no git)."""
    import subprocess
    import release as REL
    pub = REL.anchors(root)
    if not pub:
        return None
    r = subprocess.run(["git", "-C", str(root), "diff", "--quiet", pub[-1]["tag"], "--", "db/data", "db/schema.sql"],
                       capture_output=True, text=True)
    if r.returncode not in (0, 1):
        raise ValueError(f"git diff against {pub[-1]['tag']} failed: {r.stderr.strip()}")
    return r.returncode == 1


def prerelease(db: Path = DB, updates: Path = UPDATES, date: datetime.date | None = None,
               changed: bool | None = None) -> str:
    """The Sunday prerelease (D67): a new series SS.RR-AASS (the week of `date`), updates/applied/ archived into
    updates/<name>/. Refused when db/ did not change since the latest anchor (no update applied, and `changed`, the
    data or schema changed by a commit without update file (D70), false; computed with git when None), when no series
    is open yet, and when the series of that week is open already (a release earlier that week: its changes wait for
    the next Sunday)."""
    import updates as UP
    ss, rr, week = VER.read_series(db / "VERSION")
    if not UP.applied(updates):
        if changed is None:
            changed = changed_since_anchor(db.parent)
        if not changed:
            raise Refused(f"db/ unchanged since {VER.name(ss, rr, week)} (no update applied, no data or schema "
                          "changed): no prerelease this week")
    if week is None:
        raise ValueError("no series is open yet: the first release opens one (tools/db.py release --initial)")
    w = VER.week_of(date or _today())
    if w < week:
        raise ValueError(f"week {w:04d} is before the current series {week:04d}")
    if w == week:
        raise Refused(f"the series of week {w:04d} is open already ({VER.name(ss, rr, week)}): the updates wait "
                      "for the next prerelease")
    name = VER.name(ss, rr, w)
    _archive(updates, name)
    VER.write(ss, rr, w, db / "VERSION")
    return name


def schema_revision(db: Path = DB) -> str:
    """RR + 1 (D67), with a change of db/schema.sql; the series goes on. Returns the new db/VERSION."""
    ss, rr, week = VER.read_series(db / "VERSION")
    VER.write(ss, rr + 1, week, db / "VERSION")
    return VER.text(ss, rr + 1, week)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--out", type=Path, default=ROOT / "out/db.sqlite")
    c = sub.add_parser("check")
    c.add_argument("--conversion", type=Path, help="generator output to compare with while db/ is at 01.00")
    r = sub.add_parser("release", help="a human release: SS + 1 (RR computed), its series opens, applied/ archived")
    r.add_argument("--initial", action="store_true", help="keep SS.RR: the first release of this naming (CMDB-01.00)")
    r.add_argument("--date", type=datetime.date.fromisoformat, help="the day of the release (default: today, UTC)")
    pr = sub.add_parser("prerelease", help="the Sunday prerelease: a new series, applied/ archived")
    pr.add_argument("--date", type=datetime.date.fromisoformat, help="the day (default: today, UTC)")
    sub.add_parser("schema-revision", help="RR + 1, with a change of db/schema.sql")
    d = sub.add_parser("dump")
    d.add_argument("--from", dest="base", type=Path, required=True)
    a = ap.parse_args(argv)
    if a.cmd == "build":
        build(a.out)
        print(f"db/ {VER.name(*VER.read_series())} -> {a.out}")
        return 0
    if a.cmd == "check":
        problems = check(conversion=a.conversion)
        v = VER.name(*VER.read_series())
        conv = ("; equal to the conversion" if a.conversion and is_conversion(DB) else
                ("; not a version of the conversion alone, not compared" if a.conversion else ""))
        print("\n".join(problems) if problems else f"db/ {v} OK: canonical files, foreign keys intact{conv}")
        return 1 if problems else 0
    if a.cmd in ("release", "prerelease"):
        n = len(list((UPDATES / "applied").glob("*.sql")))
        try:
            if a.cmd == "release":
                import release as REL
                prev = REL.release_tags()
                schema = None if a.initial or not prev else REL.schema_at(VER.name(*prev[-1], form="tag"))
                v = release(date=a.date, previous_schema=schema, initial=a.initial)
            else:
                v = prerelease(date=a.date)
        except Refused as ex:
            print(f"{a.cmd}: nothing to do: {ex}")
            return REFUSED
        except ValueError as ex:
            print(f"{a.cmd} refused: {ex}")
            return 1
        print(f"{v}: db/VERSION {VER.text(*VER.read_series())}, {n} update(s) moved to updates/{v}/")
        return 0
    if a.cmd == "schema-revision":
        print(f"db/VERSION {schema_revision()}")
        return 0
    st = dump(a.base)
    print(f"db/data from {a.base}: {st}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
