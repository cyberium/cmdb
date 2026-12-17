"""Export a cmdb SQLite base as SQL files for MariaDB, MySQL 8 and PostgreSQL (release files, D62).

    python3 -I tools/export_sql.py [--base out/cmdb.sqlite] [--out-dir out/release] [--dialect mariadb ...]

Each file recreates every cmdb table in an existing database (a dedicated one: the cmdb tables of a previous import
are dropped first), in this order:
    header        what the file holds and how to import it (CREATE DATABASE with the right collation)
    session       client settings (character set, strict mode; PostgreSQL: one transaction for the whole file)
    drop          DROP TABLE IF EXISTS for every cmdb table
    tables        CREATE TABLE: keys, UNIQUE and CHECK are active during the load
    contract      the contract rows (part of the schema)
    data          multi-row INSERT, rows in primary-key order
    indexes       CREATE INDEX
    foreign_keys  ALTER TABLE .. ADD CONSTRAINT .. FOREIGN KEY, validated by the server against the data
The DDL statements are those of the generated dialect files db/schema.<mariadb|postgresql>.sql
(schema/dialects.py, D60), unchanged. The MySQL file is the MariaDB one where the collation is spelled the MySQL 8 way:
utf8mb4_0900_bin is MySQL's code-point-order NO PAD collation, the exact equivalent of MariaDB's utf8mb4_nopad_bin
(text compared byte for byte, as SQLite does: case, accents and trailing spaces significant).

Values: integers as they are; DOUBLE PRECISION as the shortest text that reads back to the same double (Python repr,
D30); text quoted, MariaDB / MySQL with backslash escapes (the file sets a sql_mode without NO_BACKSLASH_ESCAPES),
PostgreSQL with standard_conforming_strings on (quotes doubled, nothing else escaped). A value whose type does not match
its column, a non-finite double or a NUL character in text (refused by PostgreSQL) stops the export: nothing is ever
converted silently. The output is deterministic: the same base gives the same bytes.

Proofs: tools/dump_check.py (offline: every INSERT parsed back and compared cell by cell with the base, DDL equal to the
generated dialect files); tools/server_check.py --load-dump (real MariaDB and PostgreSQL servers, in CI).
"""
from __future__ import annotations

import argparse
import math
import re
import sqlite3
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from server_check import ddl_path, sections  # noqa: E402  (no driver imported)

DIALECTS = ("mariadb", "mysql", "postgresql")
FILE_NAME = {d: f"cmdb-{d}.sql" for d in DIALECTS}
STATEMENT_BYTES = 1 << 20            # one INSERT stays under 1 MiB (MariaDB max_allowed_packet: 16 MiB by default)
MY_NOPAD = "utf8mb4_nopad_bin"       # MariaDB
MYSQL_NOPAD = "utf8mb4_0900_bin"     # MySQL 8.0+
SQL_MODE = "STRICT_ALL_TABLES,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION"
CREATE_DB = {
    "mariadb": f"CREATE DATABASE cmdb CHARACTER SET utf8mb4 COLLATE {MY_NOPAD};",
    "mysql": f"CREATE DATABASE cmdb CHARACTER SET utf8mb4 COLLATE {MYSQL_NOPAD};",
    "postgresql": "CREATE DATABASE cmdb ENCODING 'UTF8' LC_COLLATE 'C' LC_CTYPE 'C' TEMPLATE template0;",
}
IMPORT = {
    "mariadb": "mariadb cmdb < cmdb-mariadb.sql      (or: gunzip -c cmdb-...-mariadb.sql.gz | mariadb cmdb)",
    "mysql": "mysql cmdb < cmdb-mysql.sql          (or: gunzip -c cmdb-...-mysql.sql.gz | mysql cmdb)",
    "postgresql": "psql -d cmdb -v ON_ERROR_STOP=1 -f cmdb-postgresql.sql   (or: gunzip -c ... | psql -d cmdb "
                  "-v ON_ERROR_STOP=1)",
}
SERVER = {"mariadb": "MariaDB 10.2+", "mysql": "MySQL 8.0.16+ (not tested by cmdb)", "postgresql": "PostgreSQL 12+"}
_MY_ESCAPES = str.maketrans({"\\": "\\\\", "'": "\\'", "\0": "\\0", "\n": "\\n", "\r": "\\r", "\x1a": "\\Z"})


def ddl_sections(dialect: str) -> dict[str, list[str]]:
    """Statements (without the final ';') of the generated dialect file, by section; MySQL = MariaDB with its
    collation name."""
    sec = sections(ddl_path("postgresql" if dialect == "postgresql" else "mariadb"))
    if dialect == "mysql":
        sec = {k: [s.replace(MY_NOPAD, MYSQL_NOPAD) for s in v] for k, v in sec.items()}
        if any(MY_NOPAD in s for v in sec.values() for s in v):
            raise RuntimeError("MySQL DDL still names a MariaDB collation")
    return sec


def table_names(create_statements: list[str]) -> list[str]:
    return [re.match(r"CREATE TABLE (\w+) \(", s).group(1) for s in create_statements]


def contract_tables(contract: list[str]) -> set[str]:
    return {re.match(r"INSERT INTO (\w+) ", s).group(1) for s in contract}


def table_layout(conn: sqlite3.Connection, table: str) -> tuple[list[str], list[str], list[str]]:
    """(columns, declared types, primary key columns in key order) of a table of the base."""
    info = conn.execute(f'PRAGMA table_info("{table}")').fetchall()
    cols = [r[1] for r in info]
    types = [r[2].upper() for r in info]
    pk = [r[1] for r in sorted((r for r in info if r[5]), key=lambda r: r[5])]
    return cols, types, pk


def _kind(typ: str) -> str:
    if typ in ("INTEGER", "BIGINT"):
        return "int"
    if typ in ("DOUBLE PRECISION", "DOUBLE", "REAL"):
        return "double"
    if typ == "TEXT" or re.fullmatch(r"VARCHAR\(\d+\)", typ):
        return "text"
    raise ValueError(f"type {typ!r} outside the portable set")


def formatter(kind: str, dialect: str, where: str):
    """Function value -> SQL literal for a column of `kind`; raises on any value it cannot write exactly."""
    my = dialect != "postgresql"

    def fmt_int(v):
        if v is None:
            return "NULL"
        if type(v) is not int:
            raise TypeError(f"{where}: {v!r} in an integer column")
        return str(v)

    def fmt_double(v):
        if v is None:
            return "NULL"
        if type(v) is int:
            return str(v)
        if type(v) is not float or not math.isfinite(v):
            raise TypeError(f"{where}: {v!r} in a DOUBLE PRECISION column")
        return repr(v)

    def fmt_text(v):
        if v is None:
            return "NULL"
        if type(v) is not str:
            raise TypeError(f"{where}: {v!r} in a text column")
        if my:
            return "'" + v.translate(_MY_ESCAPES) + "'"
        if "\0" in v:
            raise ValueError(f"{where}: NUL character in text (PostgreSQL refuses it)")
        return "'" + v.replace("'", "''") + "'"

    return {"int": fmt_int, "double": fmt_double, "text": fmt_text}[kind]


def header(dialect: str, meta: dict) -> list[str]:
    lines = ["-- " + "=" * 100,
             f"-- cmdb: unified CMaNGOS world database (Vanilla 1.12.1, TBC 2.4.3, WotLK 3.3.5a), {SERVER[dialect]}.",
             "-- GENERATED by tools/export_sql.py from the SQLite release base: do not edit.",
             "-- License: GPL-3.0-or-later (derived from cmangos classic-db, tbc-db and wotlk-db).",
             "-- Format specification: docs/format/ of the cmdb repository."]
    for k in ("title", "content_version", "schema_version", "release_date", "content_sha256"):
        if meta.get(k):
            lines.append(f"-- {k}: {meta[k]}")
    lines += ["--",
              "-- Import into a dedicated database (the cmdb tables of a previous import are dropped first):",
              f"--   {CREATE_DB[dialect]}",
              f"--   {IMPORT[dialect]}",
              "-- " + "=" * 100]
    return lines


def session(dialect: str, sec: dict) -> list[str]:
    if dialect == "postgresql":
        return [s + ";" for s in sec["session"]] + ["SET standard_conforming_strings = on;",
                                                    "SET client_min_messages = warning;", "BEGIN;"]
    out = [s + ";" for s in sec["session"]] + [f"SET SESSION sql_mode = '{SQL_MODE}';", "SET SESSION unique_checks = 1;"]
    if dialect == "mariadb":
        out.append("SET SESSION check_constraint_checks = 1;")
    return out + ["SET SESSION foreign_key_checks = 0;"]


def drop(dialect: str, tables: list[str]) -> list[str]:
    out = []
    for i in range(0, len(tables), 20):
        names = ", ".join(tables[i:i + 20])
        out.append(f"DROP TABLE IF EXISTS {names}{' CASCADE' if dialect == 'postgresql' else ''};")
    return out


def data_statements(conn: sqlite3.Connection, table: str, dialect: str):
    """Multi-row INSERT statements of a table (rows in primary-key order), each under STATEMENT_BYTES."""
    cols, types, pk = table_layout(conn, table)
    fmts = [formatter(_kind(t), dialect, f"{table}.{c}") for c, t in zip(cols, types)]
    order = ", ".join(f'"{c}"' for c in (pk or cols))
    head = f"INSERT INTO {table} ({', '.join(cols)}) VALUES\n"
    rows, size, n = [], 0, 0
    for r in conn.execute(f'SELECT {", ".join(chr(34) + c + chr(34) for c in cols)} FROM "{table}" ORDER BY {order}'):
        lit = "(" + ", ".join(f(v) for f, v in zip(fmts, r)) + ")"
        rows.append(lit)
        size += len(lit) + 2
        n += 1
        if size >= STATEMENT_BYTES:
            yield head + ",\n".join(rows) + ";"
            rows, size = [], 0
    if rows:
        yield head + ",\n".join(rows) + ";"


def export(base: Path, out: Path, dialect: str, meta: dict | None = None) -> dict:
    """Write the SQL file of `dialect` for the base; returns {rows, tables, bytes, seconds}."""
    t0 = time.time()
    sec = ddl_sections(dialect)
    tables = table_names(sec["tables"])
    conn = sqlite3.connect(f"file:{base}?mode=ro", uri=True)
    in_base = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table' "
                                          "AND name NOT LIKE 'sqlite_%'")}
    if in_base != set(tables):
        raise RuntimeError(f"tables of the base and of the dialect DDL differ: only base {sorted(in_base - set(tables))}, "
                           f"only DDL {sorted(set(tables) - in_base)}")
    fixed = contract_tables(sec["contract"])
    rows = 0
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        w = lambda *lines: fh.write("\n".join(lines) + "\n")   # noqa: E731
        w(*header(dialect, meta or {}))
        w("", "-- @section session", *session(dialect, sec))
        w("", "-- @section drop", *drop(dialect, tables))
        w("", "-- @section tables", *(s + ";" for s in sec["tables"]))
        w("", "-- @section contract", *(s + ";" for s in sec["contract"]))
        w("", "-- @section data")
        for t in tables:
            if t in fixed:
                continue
            n = conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
            if not n:
                continue
            rows += n
            if dialect != "postgresql":
                w("START TRANSACTION;")
            for st in data_statements(conn, t, dialect):
                w(st)
            if dialect != "postgresql":
                w("COMMIT;")
        w("", "-- @section indexes", *(s + ";" for s in sec["indexes"]))
        tail = [] if dialect == "postgresql" else ["SET SESSION foreign_key_checks = 1;"]
        w("", "-- @section foreign_keys", *tail, *(s + ";" for s in sec["foreign_keys"]))
        w("", "COMMIT;" if dialect == "postgresql" else "-- end of file")
    conn.close()
    return {"rows": rows, "tables": len(tables), "bytes": out.stat().st_size, "seconds": round(time.time() - t0, 1)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--base", type=Path, default=ROOT / "out/cmdb.sqlite")
    ap.add_argument("--out-dir", type=Path, default=ROOT / "out/release")
    ap.add_argument("--dialect", nargs="+", choices=DIALECTS, default=list(DIALECTS))
    a = ap.parse_args(argv)
    for d in a.dialect:
        r = export(a.base, a.out_dir / FILE_NAME[d], d)
        print(f"{d:10} {r['tables']} tables, {r['rows']} rows, {r['bytes'] / 2**20:.0f} MiB, {r['seconds']} s "
              f"-> {a.out_dir / FILE_NAME[d]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
