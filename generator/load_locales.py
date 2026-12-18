#!/usr/bin/env python3
"""Stage 1, translations that InstallFullDB.sh does not install: the sub-folders `locales/<Language>/` of the three DB
repositories (German, Russian, Chinese), read at the snapshot commits (tools/sources.LOCALES, extracted with
`git archive` into out/trees/), never in the working copies of cmangos-review.

Each file is executed ALONE by the loader's MySQL engine (generator/load_sources.Engine), on the `locales_*` tables of
the installed world database of its own expansion (columns, types, defaults and keys read back from
out/sources/<exp>-world.sqlite `_mysql_columns` / `_mysql_keys` / `_mysql_tables`), emptied: what a user gets who
loads that file by hand after the official install, without the rows of the other files. A statement MySQL would
reject is reported (manifest), never patched.

    out/sources/locales-subdirs.sqlite
        subdir_file      one row per (expansion, file): SHA-256 of its bytes, date and commit of that version
                         (VERSION_DATES), statements executed / failed, report (rows per table, failures)
        <locales_table>  rows left by each file, with its file_id (union of the columns of the 3 expansions;
                         a column absent from the table of that expansion is NULL)

Run: python3 -I generator/load_locales.py [--out out/sources/locales-subdirs.sqlite]   (~30 s; test in
tests/test_load_sources.py). --check: the output is the load of the snapshot files by this version of the loader.
The first-level translations (BroadcastTextLocales.sql, tbc OtherLocales.sql, OtherLocales_cmangos_fixes.sql) are
installed by generator/load_sources.py into the world databases.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
import sources as src  # noqa: E402
from generator.load_sources import Engine  # noqa: E402

OUT = src.LOCALES_DB
LANG_DIRS = ("German", "Russian", "Chinese")
# Date of each version of a sub-folder file (SHA-256 of its bytes): the commit that produced these bytes, found in the
# history of the DB repositories (our clones out/repos/classic-db and tbc-db, `git log` of the path at the snapshot; the
# wotlk files are byte-identical to versions of that history). Used to rank two versions of one file (D55: newest
# first). A file of the snapshot missing here stops the loader: date it the same way, then add it.
VERSION_DATES = {
    "6583930dc1be": ("2025-07-24", "classic-db 98eb4fab [WDB] Localization for Chinese Language (cherry-pick of wotlk-db)"),
    "bbee8c3ca416": ("2025-07-24", "classic-db 98eb4fab"),
    "e1a5f654c2ba": ("2025-07-24", "classic-db 98eb4fab"),
    "261b1dbd7dde": ("2025-07-24", "classic-db 98eb4fab"),
    "22799e4cdac3": ("2025-07-24", "classic-db 98eb4fab (wotlk: CompletedText kept)"),
    "f26693a0989a": ("2026-12-10", "classic-db 14bd34d9 Remove CompletedText from the Chinese and Russian quest files"),
    "87d61c7775da": ("2025-10-21", "classic-db 10933108 Improve locales_creature_german.sql with OtherLocales.sql"),
    "cbb2e09447c8": ("2023-06-25", "classic-db 5626b880 Add German Subfolder and Translations (#302)"),
    "1d9a032e1ee3": ("2023-06-25", "classic-db 5626b880"),
    "e2e895e69617": ("2023-06-25", "classic-db 5626b880"),
    "6d7e1e35dc85": ("2023-06-25", "classic-db 5626b880"),
    "c7936f750807": ("2026-12-10", "classic-db c08c98c7 Remove duplicate German page texts 365 and 458"),
    "0669ed33fb2f": ("2023-06-25", "classic-db 5626b880"),
    "5102c0ebc044": ("2025-12-05", "classic-db 6ad67f27 Update locales_quest german translations"),
    "7011c26cdc68": ("2025-10-02", "classic-db 4abbc9fe add locales_trainer_greeting_german"),
    "250b113298bc": ("2025-12-06", "classic-db 4b73e3dc add more gameobject translation_loc8"),
    "c7d7f32f5154": ("2025-12-06", "classic-db 4b73e3dc"),
    "7679402d48d2": ("2025-12-06", "tbc-db 3f4ecedf (with tbc-db a9d5993f Loc Russian fixes, 2024-02-28)"),
    "ed64653c35b9": ("2025-12-06", "classic-db 4b73e3dc (without the tbc-db fixes)"),
    "c17b7772cf62": ("2025-12-06", "classic-db 4b73e3dc"),
    "9161b9bef1dc": ("2026-11-19", "classic-db 345458ba small fix (wotlk: CompletedText kept)"),
    "e38a50bc23a0": ("2026-12-10", "classic-db 14bd34d9 Remove CompletedText from the Chinese and Russian quest files"),
}


def mysql_ddl(conn: sqlite3.Connection, table: str) -> str:
    """CREATE TABLE of `table` as the install left it (metadata of the world database), in MySQL syntax."""
    cols = []
    for name, typ, nullable, default, extra, charset in conn.execute(
            "SELECT column_name, column_type, nullable, column_default, extra, charset FROM _mysql_columns "
            "WHERE table_name = ? ORDER BY ordinal", (table,)):
        d = f"`{name}` {typ}"
        if charset and any(k in typ for k in ("char", "text")):
            d += f" CHARACTER SET {charset}"
        d += "" if nullable else " NOT NULL"
        if default is not None:
            d += " DEFAULT NULL" if default == "NULL" else " DEFAULT '" + default.replace("'", "''") + "'"
        if extra:
            d += f" {extra}"
        cols.append(d)
    for kname, kind, kcols in conn.execute("SELECT key_name, kind, columns FROM _mysql_keys WHERE table_name = ?", (table,)):
        k = ", ".join(f"`{c}`" for c in kcols.split(","))
        cols.append(f"PRIMARY KEY ({k})" if kind == "PRIMARY" else f"{'UNIQUE ' if kind == 'UNIQUE' else ''}KEY `{kname}` ({k})")
    engine, charset = conn.execute("SELECT engine, charset FROM _mysql_tables WHERE table_name = ?", (table,)).fetchone()
    return f"CREATE TABLE `{table}` (\n  " + ",\n  ".join(cols) + f"\n) ENGINE={engine} DEFAULT CHARSET={charset};\n"


def locale_tables(conn: sqlite3.Connection) -> list[str]:
    return [r[0] for r in conn.execute(
        "SELECT table_name FROM _mysql_tables WHERE table_name LIKE 'locales\\_%' ESCAPE '\\' ORDER BY table_name")]


def build(out: Path) -> dict:
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        out.unlink()
    db = sqlite3.connect(out)
    db.execute("CREATE TABLE subdir_file (file_id INTEGER PRIMARY KEY, exp TEXT NOT NULL, lang_dir TEXT NOT NULL, "
               "path TEXT NOT NULL, sha256 TEXT NOT NULL, bytes INTEGER NOT NULL, version_date TEXT NOT NULL, "
               "version_commit TEXT NOT NULL, statements INTEGER, executed INTEGER, failed INTEGER, report TEXT)")
    union: dict[str, list[str]] = {}
    report = {"generator": "generator/load_locales.py",
              "generator_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "generated": time.strftime("%Y-%m-%d %H:%M:%S"), "snapshot": src.SNAPSHOT, "files": []}
    ddls = {}
    for e in src.EXPANSIONS:                 # union of the columns of the 3 expansions, first
        world = src.open_ro(src.WORLD_DB[e])
        tables = locale_tables(world)
        ddls[e] = tables, "".join(mysql_ddl(world, t) for t in tables)
        for t in tables:
            have = union.setdefault(t, [])
            have += [r[0] for r in world.execute("SELECT column_name FROM _mysql_columns WHERE table_name = ? "
                                                 "ORDER BY ordinal", (t,)) if r[0] not in have]
        world.close()
    file_id = 0
    with tempfile.TemporaryDirectory() as tmp:
        for e in src.EXPANSIONS:
            tables, ddl = ddls[e]
            eng = Engine(Path(tmp) / f"{e}.sqlite", Path(tmp) / f"{e}-spell.sqlite", "2026-12-14 00:00:00")
            rep: dict = {}
            eng.run_file(ddl.encode(), "locales tables of the installed world database", rep)
            if rep["failed"]:
                raise RuntimeError(f"{e}: locales DDL failed: {rep['failed'][:2]}")
            base = src.LOCALES[e]
            for lang in LANG_DIRS:
                for path in sorted((base / lang).glob("*.sql")):
                    data = path.read_bytes()
                    eng.run_file(b"".join(f"TRUNCATE TABLE `{t}`;\n".encode() for t in tables), "reset", {})
                    rep = {}
                    eng.run_file(data, f"{lang}/{path.name}", rep)
                    file_id += 1
                    rows = {}
                    for t in tables:
                        n = eng.db.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
                        if not n:
                            continue
                        rows[t] = n
                        cols = [r[1] for r in eng.db.execute(f'PRAGMA table_info("{t}")')]
                        _ensure(db, t, union[t])
                        q = (f'INSERT INTO "{t}" (file_id, {", ".join(f"[{c}]" for c in cols)}) '
                             f'VALUES (?, {", ".join("?" * len(cols))})')
                        db.executemany(q, ((file_id, *r) for r in eng.db.execute(f'SELECT * FROM "{t}" ORDER BY rowid')))
                    rel = f"locales/{lang}/{path.name}"
                    sha = hashlib.sha256(data).hexdigest()
                    if sha[:12] not in VERSION_DATES:
                        raise RuntimeError(f"{e} {rel}: version {sha[:12]} not dated in VERSION_DATES (see its comment)")
                    date, commit = VERSION_DATES[sha[:12]]
                    info = {"statements": rep["statements"], "executed": rep["executed"], "failed": len(rep["failed"]),
                            "ignored": rep["ignored"], "failed_examples": rep["failed"][:5], "rows": rows,
                            "values_adjusted": rep.get("values_adjusted", {})}
                    db.execute("INSERT INTO subdir_file VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                               (file_id, e, lang, rel, sha, len(data), date, commit, rep["statements"],
                                rep["executed"], len(rep["failed"]), json.dumps(info, ensure_ascii=False)))
                    report["files"].append({"exp": e, "path": rel, "sha256": sha, "version_date": date, **info})
            eng.db.close()
    db.commit()
    db.close()
    return report


def _ensure(db: sqlite3.Connection, table: str, cols: list[str]) -> None:
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name = ?", (table,)).fetchone():
        db.execute(f'CREATE TABLE "{table}" (file_id INTEGER NOT NULL, {", ".join(f"[{c}]" for c in cols)})')
        db.execute(f'CREATE INDEX "{table}_file" ON "{table}" (file_id)')


def check(out: Path) -> list[str]:
    """Is `out` the load of the files of the snapshot by this loader? (no extraction: reads out/trees as it is)"""
    problems = []
    if not out.exists():
        return [f"{out} missing: run python3 -I generator/load_locales.py"]
    db = src.open_ro(out)
    have = {(e, p): sha for e, p, sha in db.execute("SELECT exp, path, sha256 FROM subdir_file")}
    db.close()
    want = {}
    for e in src.EXPANSIONS:
        base = src.LOCALES[e]
        for lang in LANG_DIRS:
            for path in sorted((base / lang).glob("*.sql")):
                want[(e, f"locales/{lang}/{path.name}")] = hashlib.sha256(path.read_bytes()).hexdigest()
    for k in sorted(set(have) | set(want)):
        if have.get(k) != want.get(k):
            problems.append(f"{k[0]} {k[1]}: loaded {str(have.get(k))[:12]}, snapshot {str(want.get(k))[:12]}")
    rep = out.with_suffix(".json")
    me = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    if not rep.exists() or json.loads(rep.read_text()).get("generator_sha256") != me:
        problems.append("loaded by another version of generator/load_locales.py")
    return problems


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--check", action="store_true", help="only check that --out is up to date (exit 1 if not)")
    a = ap.parse_args(argv)
    if a.check:
        problems = check(a.out)
        for x in problems[:20]:
            print(x)
        print(f"{'OK' if not problems else 'STALE'}: {a.out.name} ({len(problems)} problem(s))")
        return 1 if problems else 0
    t0 = time.time()
    for e in src.EXPANSIONS:  # DB snapshot commits missing locally are fetched from GitHub into out/repos/
        src.fetch_commit(e, "db", src.SNAPSHOT_FULL[e]["db"])
    rep = build(a.out)
    a.out.with_suffix(".json").write_text(json.dumps(rep, indent=1, ensure_ascii=False) + "\n")
    bad = 0
    for f in rep["files"]:
        bad += f["failed"]
        print(f"{f['exp']} {f['path']:52s} statements {f['statements']:6d} failed {f['failed']:3d}  "
              + " ".join(f"{t} {n}" for t, n in f["rows"].items()))
    print(f"{len(rep['files'])} files, {bad} failed statements, {time.time() - t0:.0f}s -> {a.out}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
