#!/usr/bin/env python3
"""cmdb on real MariaDB and PostgreSQL servers (D2, D60): the dialects generated from the model, loaded with
out/cmdb.sqlite, foreign keys validated by the server, every cell compared with SQLite, GUIDE.md replayed.

    .venv/bin/python -I tools/server_check.py                      # both servers, database cmdb_test (recreated)
    .venv/bin/python -I tools/server_check.py --server mariadb     # one server
    .venv/bin/python -I tools/server_check.py --reuse              # no reload: compare, probes, guide, counter-proof
    .venv/bin/python -I tools/server_check.py --no-timing          # skip the timed full reads of each expansion
    python3 -I tools/server_check.py --server mariadb --config c.json --load-dump out/release/cmdb-mariadb.sql.gz \
        --client "docker exec -i cmdb-mariadb mariadb -uroot -pcmdb {db}"     # a release file, imported by the client

--load-dump replaces the steps ddl / load / indexes / fk by the import of a release file (tools/export_sql.py) through
the server's own command-line client (--client, reading SQL on standard input; {db} is replaced by the database), as a
user imports it; then the catalogue must hold every table, index and foreign key of the DDL (PostgreSQL: all
validated), and every following step runs unchanged. Used by the release workflow on throw-away containers.

Servers and account: config/test_servers.local.json, or --config (never versioned; the password is never printed):
{"mariadb": {"host", "port", "user", "password"}, "postgresql": {... , "default_database"}}. Drivers: pymysql,
psycopg[binary] (project venv .venv, or requirements-ci.txt).

Safety (rule of the user): existing databases, roles and settings are never touched. The tool works only in ITS
database: the name must start with `cmdb_test` and, if it already exists, contain the marker table
`cmdb_test_marker` written by this tool when it created it; any other case stops the run (exit 2) untouched.
The database is kept at the end, loaded, for inspection.

Steps per server (sections of db/schema.<dialect>.sql, schema/dialects.py):
  ddl        session + tables + contract rows (CHECKs active from here on)
  load       every other table of the base: MariaDB multi-row INSERT, PostgreSQL COPY; a refused batch is replayed
             row by row to list the refused rows
  indexes    CREATE INDEX
  fk         ALTER TABLE .. ADD FOREIGN KEY, validated by the server (MariaDB foreign_key_checks=1, PostgreSQL VALID)
  compare    every table, rows paired by primary key (both sides ORDER BY the key, which must come back strictly
             increasing: same order of lists), cells exact: same Python type, integers and texts equal, doubles bit
             for bit (sign of zero included), NULL distinct from ''
  probes     text comparison (case, accents, trailing spaces; utf8mb4_bin PAD SPACE shown refusing), 64-bit integers
             (two's complement, bounds, bit expressions), every flag bit (0..62) counted by `(col & bit_value) <> 0`,
             order of NULLs
  guide      the ```sql check``` blocks of tests/format_guide.md on the server and on a copy of SQLite in the same
             order; writes in a transaction rolled back at the end (then the touched tables are compared again)
  proof      counter-proof: 4 cells changed on the server (trailing space, 1 ulp, NULL -> '', 64-bit) must be the
             only differences found by the comparison; rolled back, compared again
  sizes      data and index bytes per table (after ANALYZE), against SQLite (dbstat)
  timing     full read of each expansion (the statements of tools/cmdb_read.py: SELECT * ... (expansion_mask & b))
Output: one line per step; details in out/server-check.json. Exit 1 on any refusal or difference.
"""
from __future__ import annotations

import argparse
import datetime
import gzip
import json
import math
import re
import shlex
import sqlite3
import struct
import subprocess
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools")]

CONFIG = ROOT / "config/test_servers.local.json"
PREFIX = "cmdb_test"
MARKER = "cmdb_test_marker"
MARKER_TOOL = "cmdb tools/server_check.py"
SERVERS = ("mariadb", "postgresql")
CHUNK = 5000
now = time.perf_counter


class SafetyStop(Exception):
    """The database is not ours (or the name is not allowed): nothing was touched."""


# ================================================================== DDL file

def ddl_path(server: str) -> Path:
    return ROOT / f"db/schema.{server}.sql"


def sections(path: Path) -> dict[str, list[str]]:
    """{section: [statements]} of a generated dialect file (`-- @section name`, statements end with ';' at line end)."""
    out: dict[str, list[str]] = {}
    cur, buf = None, []
    for line in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"-- @section (\w+)$", line)
        if m:
            cur = out.setdefault(m.group(1), [])
            continue
        if cur is None or (not buf and (not line.strip() or line.startswith("--"))):
            continue
        buf.append(line)
        if line.rstrip().endswith(";"):
            cur.append("\n".join(buf).rstrip().rstrip(";"))
            buf = []
    return out


# ================================================================== servers

class Server:
    """Thin adapter: connections, identifiers, catalogue, database creation and the safety rule."""
    name = ""

    def __init__(self, cfg: dict) -> None:
        self.cfg = cfg

    def q(self, ident: str) -> str:
        raise NotImplementedError

    # ---------------------------------------------------------------- safety
    def prepare(self, db: str, recreate: bool) -> str:
        """Create (or recreate) OUR database; returns what was done. Raises SafetyStop otherwise."""
        if not re.fullmatch(PREFIX + r"[a-z0-9_]*", db):
            raise SafetyStop(f"database name {db!r}: must start with {PREFIX!r} (lower case, digits, _)")
        existing = self.databases()
        if db in existing:
            marker = self.marker(db)
            if marker is None:
                raise SafetyStop(f"{self.name}: database {db!r} exists without the table {MARKER} of this tool: "
                                 "not ours, left untouched")
            if not recreate:
                return f"{db} reused (marker of {marker})"
            if db not in self.databases() or self.marker(db) is None:          # re-checked just before the drop
                raise SafetyStop(f"{self.name}: {db!r} changed during the check")
            self.drop(db)
            self.create(db)
            return f"{db} recreated (marker of {marker} found)"
        if not recreate:
            raise SafetyStop(f"{self.name}: --reuse but database {db!r} does not exist")
        self.create(db)
        return f"{db} created"

    def write_marker(self, conn) -> None:
        cur = conn.cursor()
        cur.execute(f"CREATE TABLE {MARKER} (created_at VARCHAR(32) NOT NULL, tool VARCHAR(64) NOT NULL, "
                    "note VARCHAR(255) NOT NULL)")
        cur.execute(f"INSERT INTO {MARKER} (created_at, tool, note) VALUES (%s, %s, %s)",
                    (datetime.datetime.now().isoformat(timespec="seconds"), MARKER_TOOL,
                     "test database of cmdb: only tools/server_check.py may drop and recreate it"))
        conn.commit()


class MariaDB(Server):
    name = "mariadb"

    def q(self, ident: str) -> str:
        return f"`{ident}`"

    def _connect(self, db=None, autocommit=False):
        import pymysql
        c = self.cfg
        conn = pymysql.connect(host=c["host"], port=c["port"], user=c["user"], password=c["password"], database=db,
                               charset="utf8mb4", autocommit=autocommit)
        return conn

    def admin(self):
        return self._connect(autocommit=True)

    def connect(self, db):
        conn = self._connect(db)
        cur = conn.cursor()
        for st in sections(ddl_path(self.name))["session"]:
            cur.execute(st)
        # strict: a value that does not fit is refused, never truncated; every check active
        cur.execute("SET SESSION sql_mode = 'STRICT_ALL_TABLES,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION'")
        cur.execute("SET SESSION foreign_key_checks = 1, unique_checks = 1, check_constraint_checks = 1")
        conn.commit()
        return conn

    def version(self) -> str:
        with self.admin() as conn:
            cur = conn.cursor()
            cur.execute("SELECT VERSION()")
            return cur.fetchone()[0]

    def databases(self) -> list[str]:
        with self.admin() as conn:
            cur = conn.cursor()
            cur.execute("SHOW DATABASES")
            return [r[0] for r in cur.fetchall()]

    def roles(self) -> list[str]:
        with self.admin() as conn:
            cur = conn.cursor()
            cur.execute("SELECT CONCAT(user, '@', host) FROM mysql.user ORDER BY 1")
            return [r[0] for r in cur.fetchall()]

    def marker(self, db):
        with self.admin() as conn:
            cur = conn.cursor()
            cur.execute("SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s",
                        (db, MARKER))
            if cur.fetchone()[0] != 1:
                return None
            cur.execute(f"SELECT created_at FROM `{db}`.`{MARKER}` WHERE tool = %s", (MARKER_TOOL,))
            r = cur.fetchone()
            return r[0] if r else None

    def create(self, db) -> None:
        with self.admin() as conn:
            conn.cursor().execute(f"CREATE DATABASE `{db}` CHARACTER SET utf8mb4 COLLATE utf8mb4_nopad_bin")
        conn = self.connect(db)
        self.write_marker(conn)
        conn.close()

    def drop(self, db) -> None:
        with self.admin() as conn:
            conn.cursor().execute(f"DROP DATABASE `{db}`")

    def stream(self, conn, sql, params=None, size=20000):
        import pymysql.cursors
        cur = conn.cursor(pymysql.cursors.SSCursor)
        cur.execute(sql, params)
        try:
            while True:
                rows = cur.fetchmany(size)
                if not rows:
                    break
                yield from rows
        finally:
            cur.close()

    def load(self, conn, table, cols, rows_iter):
        cur = conn.cursor()
        cur.max_stmt_length = 8 << 20
        sql = (f"INSERT INTO `{table}` ({', '.join(f'`{c}`' for c in cols)}) "
               f"VALUES ({', '.join(['%s'] * len(cols))})")
        n, refused = 0, []
        while True:
            chunk = list(next(rows_iter, None) for _ in range(CHUNK))
            chunk = [r for r in chunk if r is not None]
            if not chunk:
                break
            try:
                cur.executemany(sql, chunk)
                n += len(chunk)
            except Exception:                       # the statement is rolled back alone: find the refused rows
                for r in chunk:
                    try:
                        cur.execute(sql, r)
                        n += 1
                    except Exception as ex:
                        refused.append((r, str(ex)))
        conn.commit()
        return n, refused

    def table_sizes(self, conn, db) -> dict[str, tuple[int, int]]:
        cur = conn.cursor()
        base = "TABLE_SCHEMA = %s AND TABLE_TYPE = 'BASE TABLE'"      # not the temporary tables of the session
        cur.execute(f"SELECT TABLE_NAME FROM information_schema.TABLES WHERE {base}", (db,))
        names = [r[0] for r in cur.fetchall()]
        for i in range(0, len(names), 50):
            cur.execute("ANALYZE TABLE " + ", ".join(f"`{n}`" for n in names[i:i + 50]))
            cur.fetchall()
        cur.execute(f"SELECT TABLE_NAME, DATA_LENGTH, INDEX_LENGTH FROM information_schema.TABLES WHERE {base}", (db,))
        return {t: (int(d), int(i)) for t, d, i in cur.fetchall()}


class PostgreSQL(Server):
    name = "postgresql"

    def q(self, ident: str) -> str:
        return f'"{ident}"'

    def _connect(self, db, autocommit=False):
        import psycopg
        c = self.cfg
        return psycopg.connect(host=c["host"], port=c["port"], user=c["user"], password=c["password"], dbname=db,
                               autocommit=autocommit)

    def admin(self):
        return self._connect(self.cfg.get("default_database") or "postgres", autocommit=True)

    def connect(self, db):
        conn = self._connect(db)
        for st in sections(ddl_path(self.name))["session"]:
            conn.execute(st)
        conn.commit()
        return conn

    @staticmethod
    def _s(v) -> str:
        """The admin database may be SQL_ASCII (it is on the test server): psycopg then returns bytes."""
        return v.decode("utf-8") if isinstance(v, bytes) else v

    def version(self) -> str:
        with self.admin() as conn:
            return self._s(conn.execute("SHOW server_version").fetchone()[0])

    def databases(self) -> list[str]:
        with self.admin() as conn:
            return [self._s(r[0]) for r in conn.execute("SELECT datname FROM pg_database ORDER BY 1")]

    def roles(self) -> list[str]:
        with self.admin() as conn:
            return [self._s(r[0]) for r in
                    conn.execute("SELECT rolname FROM pg_roles WHERE rolname NOT LIKE 'pg\\_%' ORDER BY 1")]

    def marker(self, db):
        with self._connect(db, autocommit=True) as conn:
            if conn.execute("SELECT to_regclass(%s)", (MARKER,)).fetchone()[0] is None:
                return None
            r = conn.execute(f"SELECT created_at FROM {MARKER} WHERE tool = %s", (MARKER_TOOL,)).fetchone()
            return r[0] if r else None

    def create(self, db) -> None:
        with self.admin() as conn:
            conn.execute(f"CREATE DATABASE \"{db}\" ENCODING 'UTF8' LC_COLLATE 'C' LC_CTYPE 'C' TEMPLATE template0")
        with self.connect(db) as conn:
            self.write_marker(conn)

    def drop(self, db) -> None:
        with self.admin() as conn:
            conn.execute(f'DROP DATABASE "{db}"')

    def stream(self, conn, sql, params=None, size=20000):
        with conn.cursor(name="cmdb_stream", binary=True) as cur:
            cur.itersize = size
            cur.execute(sql, params)
            yield from cur

    def load(self, conn, table, cols, rows_iter_factory):
        """COPY; if refused, row by row (savepoint per row) to list the refused rows."""
        clist = ", ".join(f'"{c}"' for c in cols)
        n = 0
        try:
            with conn.cursor() as cur, cur.copy(f'COPY "{table}" ({clist}) FROM STDIN') as cp:
                for r in rows_iter_factory():
                    cp.write_row(r)
                    n += 1
            conn.commit()
            return n, []
        except Exception:
            conn.rollback()
        n, refused = 0, []
        sql = f'INSERT INTO "{table}" ({clist}) VALUES ({", ".join(["%s"] * len(cols))})'
        with conn.cursor() as cur:
            for r in rows_iter_factory():
                try:
                    with conn.transaction():
                        cur.execute(sql, r)
                    n += 1
                except Exception as ex:
                    refused.append((r, str(ex).splitlines()[0]))
        conn.commit()
        return n, refused

    def table_sizes(self, conn, db) -> dict[str, tuple[int, int]]:
        conn.commit()
        conn.autocommit = True
        conn.execute("ANALYZE")
        conn.autocommit = False
        rows = conn.execute("SELECT c.relname, pg_table_size(c.oid), pg_indexes_size(c.oid) FROM pg_class c "
                            "JOIN pg_namespace n ON n.oid = c.relnamespace "
                            "WHERE n.nspname = 'public' AND c.relkind = 'r'").fetchall()
        conn.commit()
        return {t: (int(d), int(i)) for t, d, i in rows}


def make_server(name: str, cfg: dict) -> Server:
    return {"mariadb": MariaDB, "postgresql": PostgreSQL}[name](cfg[name])


# ================================================================== SQLite side

def ro(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True)


def sqlite_schema(src) -> dict[str, tuple[list[str], list[str], dict[str, str]]]:
    """{table: (columns, primary key, {column: declared type})} of the base."""
    out = {}
    for (t,) in src.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' "
                            "ORDER BY name"):
        info = list(src.execute(f'PRAGMA table_info("{t}")'))
        pk = [r[1] for r in sorted((r for r in info if r[5]), key=lambda r: r[5])]
        out[t] = ([r[1] for r in info], pk, {r[1]: r[2] for r in info})
    return out


def sqlite_sizes(src) -> dict[str, int]:
    """{table: bytes of the table and its indexes} (dbstat), {} without dbstat."""
    owner = {n: t for n, t in src.execute("SELECT name, tbl_name FROM sqlite_master WHERE type IN ('table', 'index')")}
    try:
        stats = src.execute("SELECT name, SUM(pgsize) FROM dbstat GROUP BY name").fetchall()
    except sqlite3.OperationalError:
        return {}
    out = Counter()
    for n, s in stats:
        out[owner.get(n, n)] += s
    return dict(out)


# ================================================================== comparison

def same(a, b) -> bool:
    """Exact equality of two cells: same type; doubles bit for bit (so -0.0 != 0.0); NULL is only NULL."""
    if type(a) is not type(b):
        return False
    if type(a) is float:
        return struct.pack("<d", a) == struct.pack("<d", b)
    return a == b


def compare_table(src, srv: Server, conn, table, cols, pk, examples=5) -> dict:
    """Rows paired by primary key, both sides ordered by it (each side must come back strictly increasing in Python
    order = byte / code point order); cells compared with same()."""
    pki = [cols.index(c) for c in pk]
    dq = lambda x: f'"{x}"'                                                       # noqa: E731
    a_iter = iter(src.execute(f"SELECT {', '.join(map(dq, cols))} FROM {dq(table)} ORDER BY {', '.join(map(dq, pk))}"))
    b_iter = iter(srv.stream(conn, f"SELECT {', '.join(map(srv.q, cols))} FROM {srv.q(table)} "
                                   f"ORDER BY {', '.join(map(srv.q, pk))}"))
    res = {"rows_sqlite": 0, "rows_server": 0, "cells": 0, "diff_cells": 0, "missing": 0, "extra": 0,
           "order_errors": 0, "by_column": Counter(), "examples": []}
    last = {}

    def fetch(it, side):
        r = next(it, None)
        if r is None:
            return None, None
        k = tuple(r[i] for i in pki)
        if side in last and not k > last[side]:
            res["order_errors"] += 1
        last[side] = k
        return r, k

    def example(e):
        if len(res["examples"]) < examples:
            res["examples"].append(e)

    a, ka = fetch(a_iter, "a")
    b, kb = fetch(b_iter, "b")
    while a is not None or b is not None:
        if b is None or (a is not None and ka < kb):
            res["missing"] += 1
            res["rows_sqlite"] += 1
            example(("missing on server", ka))
            a, ka = fetch(a_iter, "a")
            continue
        if a is None or kb < ka:
            res["extra"] += 1
            res["rows_server"] += 1
            example(("extra on server", kb))
            b, kb = fetch(b_iter, "b")
            continue
        res["rows_sqlite"] += 1
        res["rows_server"] += 1
        res["cells"] += len(cols)
        if a != b or any(type(x) is not type(y) or (type(x) is float and not same(x, y)) for x, y in zip(a, b)):
            for c, x, y in zip(cols, a, b):
                if not same(x, y):
                    res["diff_cells"] += 1
                    res["by_column"][c] += 1
                    example((c, ka, repr(x), repr(y)))
        a, ka = fetch(a_iter, "a")
        b, kb = fetch(b_iter, "b")
    res["by_column"] = dict(res["by_column"])
    return res


def table_ok(r: dict) -> bool:
    return not (r["diff_cells"] or r["missing"] or r["extra"] or r["order_errors"])


# ================================================================== GUIDE.md

def guide_blocks():
    import spec   # FENCE / _statements / _fmt: the same parsing and formatting as tools/spec.py --check
    text = spec.GUIDE.read_text(encoding="utf-8")
    return [(m.group(1).strip(), m.group(2), text.count("\n", 0, m.start()) + 1) for m in spec.FENCE.finditer(text)]


def to_server_sql(st: str, with_params: bool) -> str:
    """:name -> %(name)s (pymysql and psycopg); % doubled when parameters are passed."""
    if not with_params:
        return st
    return re.sub(r"(?<!:):(\w+)", r"%(\1)s", st.replace("%", "%%"))


def norm(v):
    """Decimal (SUM / COUNT of a server) -> int when integral, bool -> int; for the comparison of results."""
    from decimal import Decimal
    if isinstance(v, bool):
        return int(v)
    if isinstance(v, Decimal) and v == v.to_integral_value():
        return int(v)
    return v


def run_server(conn, sql: str, params=None) -> list[str]:
    import spec
    out = []
    for st in spec._statements(sql):
        cur = conn.cursor()
        cur.execute(to_server_sql(st, params is not None), params)
        if cur.description:
            rows = [tuple(norm(x) for x in r) for r in cur.fetchall()]
            if out:
                out.append("")
            out += spec._fmt(cur, rows)
        cur.close()
    return out


def run_sqlite(mem, sql: str, params=None) -> list[str]:
    import spec
    return spec._run(mem, sql, params)


def sqlite_session(base: Path):
    src = ro(base)
    mem = sqlite3.connect(":memory:")
    src.backup(mem)
    src.close()
    mem.isolation_level = None
    mem.execute("PRAGMA foreign_keys = ON")
    mem.execute("BEGIN")
    return mem


def server_rows(conn, sql, params):
    cur = conn.cursor()
    cur.execute(to_server_sql(sql, True), params)
    rows = [tuple(norm(x) for x in r) for r in cur.fetchall()]
    cur.close()
    return rows


def check_guide(srv: Server, conn, mem, base: Path) -> dict:
    """Every ```sql check``` block on the server and on SQLite (same order, same session); writes rolled back."""
    from cmdb_read import CmdbReader
    blocks = guide_blocks()
    res = {"blocks": 0, "skipped": [], "errors": [], "touched": set()}
    savepoint = "guide_block"
    for info, body, line in blocks:
        words = info.split()
        if not words or words[0] != "sql" or "check" not in words:
            continue
        if "dialect=sqlite" in words:
            res["skipped"].append(line)
            continue
        res["blocks"] += 1
        for m in re.finditer(r"\b(?:INSERT\s+INTO|UPDATE)\s+(\w+)", body, re.I):
            res["touched"].add(m.group(1))
        opts = dict(w.split("=", 1) for w in words if "=" in w)
        try:
            if "reader" in opts:
                with CmdbReader(base) as rd:
                    for code, b in rd.expansions().items():
                        want = Counter(tuple(norm(x) for x in r) for r in mem.execute(body, {"b": b}).fetchall())
                        got = Counter(server_rows(conn, body, {"b": b}))
                        if got != want:
                            res["errors"].append(f"GUIDE.md:{line}: reader {code}: server {sum(got.values())} rows, "
                                                 f"SQLite {sum(want.values())}")
                continue
            if "flags" in opts:
                table, column = opts["flags"].rsplit(".", 1)
                with CmdbReader(base) as rd:
                    for code, b in rd.expansions().items():
                        values = sorted({r[column] for r in rd.rows(table, b) if r[column] is not None})
                        bad = 0
                        for v in values:
                            want = sorted(tuple(norm(x) for x in r) for r in mem.execute(body, {"b": b, "value": v}))
                            got = sorted(server_rows(conn, body, {"b": b, "value": v}))
                            bad += got != want
                        if bad:
                            res["errors"].append(f"GUIDE.md:{line}: flags {code}: {bad}/{len(values)} values differ")
                continue
            if "reset" in words:
                mem.execute("ROLLBACK")
                mem.execute("BEGIN")
                conn.rollback()
            want = run_sqlite(mem, body)
            cur = conn.cursor()
            cur.execute(f"SAVEPOINT {savepoint}")
            try:
                got = run_server(conn, body)
            except Exception:
                cur.execute(f"ROLLBACK TO SAVEPOINT {savepoint}")
                raise
            if got != want:
                diff = next(((w, g) for w, g in zip(want, got) if w != g), (want[len(got):len(got) + 1], got[len(want):]))
                res["errors"].append(f"GUIDE.md:{line}: output differs from SQLite ({len(got)} / {len(want)} lines; "
                                     f"first: SQLite {diff[0]!r} server {diff[1]!r})")
        except Exception as ex:
            res["errors"].append(f"GUIDE.md:{line}: server error: {str(ex).splitlines()[0][:200]}")
    conn.rollback()
    mem.execute("ROLLBACK")
    res["touched"] = sorted(res["touched"])
    return res


# ================================================================== probes

def probe_text(srv: Server, conn, mem) -> list[str]:
    """Text keys and comparisons as in SQLite: case, accent and trailing space significant; byte (code point) order.
    The values go into reserved_name (PK VARCHAR(16)) inside a transaction rolled back."""
    errs = []
    vals = ["CmdbProbe", "cmdbprobe", "CmdbProbé", "CmdbProbe "]
    cur = conn.cursor()
    for v in vals:
        cur.execute("INSERT INTO reserved_name (name, expansion_mask) VALUES (%s, 7)", (v,))
        mem.execute("INSERT INTO reserved_name (name, expansion_mask) VALUES (?, 7)", (v,))
    q = "SELECT name FROM reserved_name WHERE name IN ('CmdbProbe', 'cmdbprobe', 'CmdbProbé', 'CmdbProbe ') ORDER BY name"
    cur.execute(q)
    got = [r[0] for r in cur.fetchall()]
    want = [r[0] for r in mem.execute(q)]
    if got != want or len(got) != 4:
        errs.append(f"text keys: server {got!r}, SQLite {want!r}")
    for v in vals:
        cur.execute("SELECT COUNT(*) FROM reserved_name WHERE name = %s", (v,))
        if cur.fetchone()[0] != 1:
            errs.append(f"text '=': {v!r} does not match exactly one row")
    # LIKE: case-insensitive for ASCII in SQLite only (known difference, refused by tools/portable_sql.py)
    q = "SELECT COUNT(*) FROM reserved_name WHERE name LIKE 'cmdbprobe'"
    cur.execute(q)
    like = (cur.fetchone()[0], mem.execute(q).fetchone()[0])
    if like != (1, 2):
        errs.append(f"LIKE 'cmdbprobe': server {like[0]} rows, SQLite {like[1]} (expected 1 and 2)")
    conn.rollback()
    mem.execute("ROLLBACK")
    mem.execute("BEGIN")
    # literals compare like columns (MariaDB: collation of the connection, set by the session section)
    q = "SELECT CASE WHEN 'ABC' = 'abc' THEN 1 ELSE 0 END, CASE WHEN 'a' = 'a ' THEN 1 ELSE 0 END"
    cur.execute(q)
    lit = tuple(norm(x) for x in cur.fetchone())
    if lit != mem.execute(q).fetchone():
        errs.append(f"literal comparison {lit}, SQLite {mem.execute(q).fetchone()}")
    if srv.name == "mariadb":
        # why utf8mb4_nopad_bin (D60): utf8mb4_bin is PAD SPACE and refuses 'a ' next to 'a'
        cur.execute("CREATE TEMPORARY TABLE cmdb_probe_pad (k VARCHAR(16) COLLATE utf8mb4_bin PRIMARY KEY)")
        cur.execute("INSERT INTO cmdb_probe_pad VALUES ('a')")
        try:
            cur.execute("INSERT INTO cmdb_probe_pad VALUES ('a ')")
            errs.append("utf8mb4_bin accepted 'a ' next to 'a' (PAD SPACE expected)")
        except Exception:
            pass
        cur.execute("DROP TEMPORARY TABLE cmdb_probe_pad")
        conn.rollback()
    return errs


def probe_int64(srv: Server, conn, mem) -> tuple[list[str], list[str]]:
    """64-bit integers: values >= 2^63 stored in two's complement (spell_effect.item_type of spell 14751 = -1),
    bounds of BIGINT, bit expressions. Returns (errors, notes)."""
    errs, notes = [], []
    q = ("SELECT item_type, CASE WHEN item_type < 0 THEN 1 ELSE 0 END, "
         "CASE WHEN (item_type & 1) <> 0 THEN 1 ELSE 0 END, "
         "CASE WHEN (item_type & 4611686018427387904) <> 0 THEN 1 ELSE 0 END, item_type & 255 "
         "FROM spell_effect WHERE item_type < 0 ORDER BY spell_id, effect_index")
    cur = conn.cursor()
    cur.execute(q)
    got = [tuple(norm(x) for x in r) for r in cur.fetchall()]
    want = mem.execute(q).fetchall()
    if got != want or not want:
        errs.append(f"two's complement: server {got[:2]}, SQLite {want[:2]}")
    # bounds round trip (rolled back)
    cur.execute("SELECT spell_id, effect_index FROM spell_effect WHERE item_type < 0 ORDER BY spell_id, effect_index")
    sid, eff = cur.fetchone()
    for v in (-(1 << 63), (1 << 63) - 1):
        cur.execute("UPDATE spell_effect SET item_type = %s WHERE spell_id = %s AND effect_index = %s", (v, sid, eff))
        cur.execute("SELECT item_type FROM spell_effect WHERE spell_id = %s AND effect_index = %s", (sid, eff))
        back = cur.fetchone()[0]
        if back != v:
            errs.append(f"BIGINT bound {v} read back {back}")
    conn.rollback()
    # documented difference: MariaDB bit operators return UNSIGNED 64 bits; only `(x & m) <> 0` is portable
    cur.execute("SELECT -1 & -1")
    v = norm(cur.fetchone()[0])
    s = mem.execute("SELECT -1 & -1").fetchone()[0]
    notes.append(f"-1 & -1 = {v} (SQLite {s})")
    if srv.name == "postgresql" and v != s:
        errs.append(f"PostgreSQL -1 & -1 = {v}, SQLite {s}")
    conn.rollback()
    return errs, notes


def probe_flags(srv: Server, conn, src) -> tuple[list[str], int, int]:
    """Every bit of every flag column (meta_flag_bit, bits 0..62, BIGINT) counted with `(col & bit_value) <> 0` on
    the base table and its override: same counts as SQLite. Returns (errors, columns, bits)."""
    errs, ncols, nbits = [], 0, 0
    spec = defaultdict(list)
    for t, c, bi, bv in src.execute("SELECT table_name, column_name, bit_index, bit_value FROM meta_flag_bit "
                                    "ORDER BY table_name, column_name, bit_index"):
        spec[(t, c)].append((bi, bv))
    tables = {r[0] for r in src.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    cur = conn.cursor()
    for (t, c), bits in spec.items():
        for tab in (t, t + "_override"):
            if tab not in tables or c not in [r[1] for r in src.execute(f'PRAGMA table_info("{tab}")')]:
                continue
            ncols += 1
            nbits += len(bits)
            exprs = ", ".join(f"SUM(CASE WHEN ({c} & {bv}) <> 0 THEN 1 ELSE 0 END)" for _, bv in bits)
            q = f"SELECT {exprs} FROM {tab}"
            want = [norm(x) or 0 for x in src.execute(q).fetchone()]
            cur.execute(q)
            got = [norm(x) or 0 for x in cur.fetchone()]
            if got != want:
                errs.append(f"flags {tab}.{c}: bits {[b for (b, _), g, w in zip(bits, got, want) if g != w][:5]} differ")
    conn.rollback()
    return errs, ncols, nbits


def probe_null_order(srv: Server, conn, src) -> tuple[list[str], str]:
    """ORDER BY a nullable column: NULLs first in SQLite and MariaDB, last in PostgreSQL (known); the portable form
    `ORDER BY CASE WHEN c IS NULL THEN 0 ELSE 1 END, c` gives the same order everywhere."""
    errs = []
    plain = "SELECT entry FROM creature_template ORDER BY subname, entry"
    port = "SELECT entry FROM creature_template ORDER BY CASE WHEN subname IS NULL THEN 0 ELSE 1 END, subname, entry"
    cur = conn.cursor()
    out = {}
    for name, q in (("plain", plain), ("portable", port)):
        cur.execute(q)
        got = [r[0] for r in cur.fetchall()]
        want = [r[0] for r in src.execute(q)]
        out[name] = got == want
    conn.rollback()
    if not out["portable"]:
        errs.append("portable NULL ordering differs from SQLite")
    expected_plain = srv.name != "postgresql"
    if out["plain"] != expected_plain:
        errs.append(f"plain ORDER BY of a nullable column: same as SQLite = {out['plain']}, expected {expected_plain}")
    return errs, ("plain ORDER BY same as SQLite" if out["plain"] else "plain ORDER BY differs (NULLS LAST)") + \
        "; CASE form identical"


def probe_constraints(srv: Server, conn, db: str, sec: dict) -> tuple[list[str], str]:
    """The constraints are really there and active: counts of PRIMARY KEY / UNIQUE / CHECK / FOREIGN KEY against the
    DDL, then a CHECK, a FOREIGN KEY and a VARCHAR(n) violation refused (SQLite does not enforce VARCHAR(n))."""
    errs = []
    tables = "\n".join(sec["tables"])
    want = {"PRIMARY KEY": tables.count("PRIMARY KEY ("), "UNIQUE": tables.count("UNIQUE ("),
            "CHECK": tables.count("CHECK ("), "FOREIGN KEY": len(sec["foreign_keys"])}
    cur = conn.cursor()
    if srv.name == "mariadb":
        cur.execute("SELECT CONSTRAINT_TYPE, COUNT(*) FROM information_schema.TABLE_CONSTRAINTS "
                    "WHERE CONSTRAINT_SCHEMA = %s GROUP BY CONSTRAINT_TYPE", (db,))
        got = dict(cur.fetchall())
    else:
        cur.execute("SELECT contype, COUNT(*) FROM pg_constraint c JOIN pg_namespace n ON n.oid = c.connamespace "
                    "WHERE n.nspname = 'public' GROUP BY contype")
        names = {"p": "PRIMARY KEY", "u": "UNIQUE", "c": "CHECK", "f": "FOREIGN KEY"}
        got = {names.get(k, k): v for k, v in cur.fetchall()}
    got = {k: int(got.get(k, 0)) for k in want}
    if got != want:
        errs.append(f"constraints on the server {got}, DDL {want}")
    conn.rollback()
    fk = re.match(r"ALTER TABLE (\w+) ADD CONSTRAINT \w+ FOREIGN KEY \((\w+)\) REFERENCES (\w+) \((\w+)\)",
                  next(st for st in sec["foreign_keys"] if st.startswith("ALTER TABLE creature ")))
    t, c, p, k = fk.groups()
    cur.execute(f"SELECT MAX({k}) + 1000 FROM {p}")
    missing = norm(cur.fetchone()[0])
    cur.execute(f"SELECT MIN(guid) FROM {t} WHERE {c} IS NOT NULL")         # creature: primary key guid
    guid = cur.fetchone()[0]
    cases = [("CHECK", "UPDATE creature_template SET expansion_mask = 0 WHERE entry = 54", ("check", "constraint")),
             ("FOREIGN KEY", f"UPDATE {t} SET {c} = {missing} WHERE guid = {guid}", ("foreign key",)),
             ("VARCHAR(8)", "UPDATE meta_expansion SET code = 'vanilla12' WHERE expansion_bit = 1", ("too long",))]
    for what, sql, words in cases:
        cur.execute("SAVEPOINT cmdb_probe")
        try:
            cur.execute(sql)
            errs.append(f"{what} violation accepted: {sql[:80]}")
        except Exception as ex:
            if not any(w in str(ex).lower() for w in words):
                errs.append(f"{what} violation refused for another reason: {str(ex)[:120]}")
            cur.execute("ROLLBACK TO SAVEPOINT cmdb_probe")
    conn.rollback()
    return errs, ", ".join(f"{v} {k}" for k, v in got.items())


# ================================================================== counter-proof

def counter_proof(srv: Server, conn, src, schema) -> tuple[list[str], int]:
    """Change 4 cells on the server (in a transaction), expect exactly those 4 differences, roll back, expect 0."""
    picks = [  # (table, column, where on SQLite, new value from old)
        ("creature_template", "name", "name IS NOT NULL AND name <> ''", lambda v: v + " "),
        ("creature", "pos_x", "pos_x IS NOT NULL AND pos_x <> 0", lambda v: math.nextafter(v, math.inf)),
        ("creature_template", "subname", "subname IS NULL", lambda v: ""),
        ("spell_effect", "item_type", "item_type < 0", lambda v: v - 1),
    ]
    errs, changed = [], defaultdict(set)
    cur = conn.cursor()
    for table, col, where, f in picks:
        cols, pk, _ = schema[table]
        row = src.execute(f'SELECT {", ".join(pk)}, "{col}" FROM "{table}" WHERE {where} ORDER BY {", ".join(pk)} '
                          f"LIMIT 8").fetchall()[-1]
        key, old = row[:-1], row[-1]
        cond = " AND ".join(f"{srv.q(c)} = %s" for c in pk)
        cur.execute(f"UPDATE {srv.q(table)} SET {srv.q(col)} = %s WHERE {cond}", (f(old), *key))
        changed[table].add((col, tuple(key)))
    found = 0
    for table, want in changed.items():
        cols, pk, _ = schema[table]
        r = compare_table(src, srv, conn, table, cols, pk, examples=100)
        got = {(c, tuple(k)) for c, k, *_ in r["examples"] if not c.startswith(("missing", "extra"))}
        found += len(got & want)
        if got != want or r["missing"] or r["extra"]:
            errs.append(f"counter-proof {table}: expected {sorted(want)}, found {sorted(got)}")
    conn.rollback()
    for table in changed:
        cols, pk, _ = schema[table]
        if not table_ok(compare_table(src, srv, conn, table, cols, pk)):
            errs.append(f"counter-proof: {table} not restored after rollback")
    conn.rollback()
    return errs, found


# ================================================================== timing

def read_statements(schema, b: int, q) -> list[str]:
    """The statements of a full load of one expansion (tools/cmdb_read.py: a Pattern A table and its override)."""
    out = []
    for t, (cols, _, _) in sorted(schema.items()):
        if t == MARKER:
            continue
        w = f" WHERE (expansion_mask & {b}) <> 0" if "expansion_mask" in cols else ""
        out.append(f"SELECT * FROM {q(t)}{w}")
    return out


def time_reads(srv: Server | None, conn, src, schema) -> dict:
    res = {}
    for code, b in (("v", 1), ("t", 2), ("w", 4)):
        t0, n = now(), 0
        for st in read_statements(schema, b, srv.q if srv else (lambda x: f'"{x}"')):
            if srv is None:
                n += len(src.execute(st).fetchall())
            else:
                cur = conn.cursor()
                cur.execute(st)
                n += len(cur.fetchall())
                cur.close()
        if srv is not None:
            conn.rollback()
        res[code] = (n, round(now() - t0, 2))
    return res


# ================================================================== one server

def load_dump(srv: Server, conn, db: str, sec: dict, args, rep: dict, say) -> int:
    """Import a release file through the server's client, then check the catalogue against the DDL."""
    t0 = now()
    cmd = shlex.split(args.client.format(db=db))
    opener = gzip.open if args.load_dump.suffix == ".gz" else open
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    with opener(args.load_dump, "rb") as fh:
        try:
            while chunk := fh.read(1 << 20):
                proc.stdin.write(chunk)
        except BrokenPipeError:
            pass
    proc.stdin.close()
    err = proc.stderr.read().decode("utf-8", "replace")
    rc = proc.wait()
    errors = [] if rc == 0 else [f"client exit {rc}: {err.strip()[-600:]}"]
    conn.rollback()
    cur = conn.cursor()
    if srv.name == "mariadb":
        cur.execute("SELECT TABLE_NAME FROM information_schema.TABLES WHERE TABLE_SCHEMA = %s", (db,))
        tables = {r[0] for r in cur.fetchall()}
        cur.execute("SELECT DISTINCT INDEX_NAME FROM information_schema.STATISTICS WHERE TABLE_SCHEMA = %s", (db,))
        indexes = {r[0] for r in cur.fetchall()}
        cur.execute("SELECT CONSTRAINT_NAME FROM information_schema.REFERENTIAL_CONSTRAINTS "
                    "WHERE CONSTRAINT_SCHEMA = %s", (db,))
        fks = {r[0] for r in cur.fetchall()}
        not_valid = 0
    else:
        tables = {r[0] for r in cur.execute("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")}
        indexes = {r[0] for r in cur.execute("SELECT indexname FROM pg_indexes WHERE schemaname = 'public'")}
        fks = {r[0] for r in cur.execute("SELECT conname FROM pg_constraint WHERE contype = 'f'")}
        not_valid = cur.execute("SELECT COUNT(*) FROM pg_constraint WHERE contype = 'f' AND NOT convalidated"
                                ).fetchone()[0]
    conn.rollback()
    want_t = {re.match(r"CREATE TABLE (\w+) \(", x).group(1) for x in sec["tables"]}
    want_i = {re.match(r"CREATE INDEX (\w+) ON", x).group(1) for x in sec["indexes"]}
    want_f = {re.search(r"ADD CONSTRAINT (\w+) FOREIGN KEY", x).group(1) for x in sec["foreign_keys"]}
    for what, want, got in (("tables", want_t, tables - {MARKER}), ("indexes", want_i, indexes),
                            ("foreign keys", want_f, fks)):
        if want - got:
            errors.append(f"{len(want - got)} {what} of the DDL missing after the import, e.g. {sorted(want - got)[:3]}")
    if (tables - {MARKER}) - want_t:
        errors.append(f"tables not in the DDL: {sorted((tables - {MARKER}) - want_t)[:3]}")
    if not_valid:
        errors.append(f"{not_valid} foreign keys not validated")
    rep["dump"] = {"file": str(args.load_dump), "client": cmd[0], "errors": errors, "s": round(now() - t0, 1),
                   "tables": len(tables - {MARKER}), "indexes": len(want_i & indexes), "foreign_keys": len(want_f & fks)}
    say(f"import of {args.load_dump.name} by the server's client ({rep['dump']['s']} s): "
        f"{len(want_t & tables)}/{len(want_t)} tables, {len(want_i & indexes)}/{len(want_i)} indexes, "
        f"{len(want_f & fks)}/{len(want_f)} foreign keys validated by the server"
        + ("" if not errors else "\n    FAILED " + "\n    FAILED ".join(errors)))
    return bool(errors)


def run(srv: Server, db: str, base: Path, args, report: dict) -> int:
    say = lambda s: print(f"  {s}", flush=True)          # noqa: E731
    rep = report.setdefault(srv.name, {})
    fails = 0
    rep["version"] = srv.version()
    rep["databases_before"] = srv.databases()
    rep["roles"] = srv.roles()
    print(f"{srv.name} {rep['version']}: databases before: {', '.join(rep['databases_before'])}; "
          f"roles: {', '.join(rep['roles'])}", flush=True)
    rep["prepare"] = srv.prepare(db, recreate=not args.reuse)
    say(rep["prepare"])
    src = ro(base)
    schema = sqlite_schema(src)
    sec = sections(ddl_path(srv.name))
    conn = srv.connect(db)
    if args.load_dump:
        fails += load_dump(srv, conn, db, sec, args, rep, say)
    elif not args.reuse:
        t0 = now()
        cur = conn.cursor()
        errs = []
        for name in ("session", "tables", "contract"):
            for st in sec[name]:
                try:
                    cur.execute(st)
                except Exception as ex:
                    errs.append(f"{name}: {str(ex).splitlines()[0][:200]} :: {st[:80]!r}")
                    conn.rollback()
        conn.commit()
        rep["ddl"] = {"tables": len(sec["tables"]), "contract": len(sec["contract"]), "errors": errs,
                      "s": round(now() - t0, 1)}
        fails += bool(errs)
        say(f"ddl: {len(sec['tables'])} tables, {len(sec['contract'])} contract statements ({rep['ddl']['s']} s)"
            + (f", {len(errs)} REFUSED: {errs[:3]}" if errs else ""))
        contract_tables = {re.match(r"INSERT INTO (\w+)", s).group(1) for s in sec["contract"]}
        t0 = now()
        loaded, refused = {}, {}
        for t, (cols, pk, _) in schema.items():
            if t in contract_tables:
                continue
            sel = f'SELECT {", ".join(chr(34) + c + chr(34) for c in cols)} FROM "{t}"'
            t1 = now()
            if srv.name == "postgresql":
                n, bad = srv.load(conn, t, cols, lambda sel=sel: iter(src.execute(sel)))
            else:
                n, bad = srv.load(conn, t, cols, iter(src.execute(sel)))
            loaded[t] = (n, round(now() - t1, 2))
            if bad:
                pki = [cols.index(c) for c in pk]
                kinds = Counter(re.sub(r"\d+", "N", m)[:160] for _, m in bad)
                refused[t] = {"rows": len(bad), "kinds": kinds.most_common(5),
                              "examples": [(tuple(r[i] for i in pki), m[:200]) for r, m in bad[:3]]}
        rep["load"] = {"rows": sum(n for n, _ in loaded.values()), "tables": len(loaded), "s": round(now() - t0, 1),
                       "per_table": loaded, "refused": refused}
        fails += bool(refused)
        say(f"load: {rep['load']['rows']} rows in {len(loaded)} tables + {len(contract_tables)} contract tables from "
            f"the DDL ({rep['load']['s']} s), {sum(r['rows'] for r in refused.values())} rows refused"
            + "".join(f"\n    REFUSED {t}: {r['rows']} rows, {r['kinds'][:2]}, e.g. {r['examples'][:1]}"
                      for t, r in refused.items()))
        t0 = now()
        errs = []
        for st in sec["indexes"]:
            try:
                cur.execute(st)
            except Exception as ex:
                errs.append(f"{str(ex).splitlines()[0][:200]} :: {st[:80]!r}")
        conn.commit()
        rep["indexes"] = {"n": len(sec["indexes"]), "errors": errs, "s": round(now() - t0, 1)}
        fails += bool(errs)
        t0 = now()
        fk_errs = []
        if srv.name == "mariadb":
            cur.execute("SET SESSION foreign_key_checks = 1")
        for st in sec["foreign_keys"]:
            try:
                cur.execute(st)
                conn.commit()
            except Exception as ex:
                conn.rollback()
                fk_errs.append(f"{str(ex).splitlines()[0][:240]} :: {st[12:110]!r}")
        if srv.name == "postgresql":
            nv = conn.execute("SELECT COUNT(*) FROM pg_constraint WHERE contype = 'f' AND NOT convalidated").fetchone()[0]
            conn.commit()
            if nv:
                fk_errs.append(f"{nv} foreign keys not validated")
        rep["fk"] = {"n": len(sec["foreign_keys"]), "errors": fk_errs, "s": round(now() - t0, 1)}
        fails += bool(fk_errs)
        say(f"indexes: {len(sec['indexes'])} ({rep['indexes']['s']} s){', REFUSED: ' + str(errs[:3]) if errs else ''}; "
            f"foreign keys: {len(sec['foreign_keys']) - len(fk_errs)}/{len(sec['foreign_keys'])} added and validated "
            f"by the server ({rep['fk']['s']} s)"
            + "".join(f"\n    REFUSED {e}" for e in fk_errs[:10]))
    # ---------------------------------------------------------------- compare
    t0 = now()
    cmp_res, totals = {}, Counter()
    for t, (cols, pk, _) in schema.items():
        r = compare_table(src, srv, conn, t, cols, pk)
        cmp_res[t] = r
        for k in ("rows_sqlite", "rows_server", "cells", "diff_cells", "missing", "extra", "order_errors"):
            totals[k] += r[k]
    conn.rollback()
    bad = {t: r for t, r in cmp_res.items() if not table_ok(r)}
    rep["compare"] = {"totals": dict(totals), "tables": len(cmp_res), "s": round(now() - t0, 1),
                      "bad": {t: {k: r[k] for k in ("diff_cells", "missing", "extra", "order_errors", "by_column",
                                                    "examples")} for t, r in bad.items()}}
    fails += bool(bad)
    say(f"compare: {len(cmp_res)} tables, {totals['rows_sqlite']} rows SQLite / {totals['rows_server']} server, "
        f"{totals['cells']} cells: " + ("identical, same order by primary key" if not bad else
                                        f"{len(bad)} TABLES DIFFER ({totals['diff_cells']} cells, {totals['missing']} "
                                        f"missing, {totals['extra']} extra, {totals['order_errors']} order)")
        + f" ({rep['compare']['s']} s)"
        + "".join(f"\n    DIFF {t}: {dict(list(r['by_column'].items())[:4])} e.g. {r['examples'][:2]}"
                  for t, r in list(bad.items())[:8]))
    # ---------------------------------------------------------------- probes
    mem = sqlite_session(base)
    perrs = probe_text(srv, conn, mem)
    e2, notes = probe_int64(srv, conn, mem)
    e3, ncols, nbits = probe_flags(srv, conn, src)
    e4, nulls = probe_null_order(srv, conn, src)
    e5, cons = probe_constraints(srv, conn, db, sec)
    perrs += e2 + e3 + e4 + e5
    rep["probes"] = {"errors": perrs, "int64_notes": notes, "flag_columns": ncols, "flag_bits": nbits,
                     "null_order": nulls, "constraints": cons}
    fails += bool(perrs)
    say(f"probes: constraints {cons} as in the DDL, CHECK / FOREIGN KEY / VARCHAR(n) violations refused; "
        f"text keys (case, accent, trailing space) as SQLite; int64 two's complement and bounds; "
        f"{nbits} flag bits of {ncols} columns; NULL order: {nulls}; {'; '.join(notes)}: "
        + ("ok" if not perrs else f"{len(perrs)} FAILED {perrs[:4]}"))
    # ---------------------------------------------------------------- guide
    if not args.no_guide:
        g = check_guide(srv, conn, mem, base)
        residue = [t for t in g["touched"] if t in schema
                   and not table_ok(compare_table(src, srv, conn, t, *schema[t][:2]))]
        conn.rollback()
        rep["guide"] = {"blocks": g["blocks"], "skipped": g["skipped"], "errors": g["errors"], "residue": residue}
        fails += bool(g["errors"] or residue)
        say(f"guide: {g['blocks']} blocks run on the server and SQLite, {len(g['errors'])} differ or fail; "
            f"{len(g['skipped'])} dialect=sqlite skipped (lines {g['skipped']}); writes rolled back "
            f"({len(g['touched'])} tables compared again: {'unchanged' if not residue else 'CHANGED ' + str(residue)})"
            + "".join(f"\n    {e}" for e in g["errors"]))
    mem.close()
    # ---------------------------------------------------------------- counter-proof
    perr, found = counter_proof(srv, conn, src, schema)
    rep["counter_proof"] = {"found": found, "errors": perr}
    fails += bool(perr)
    say(f"counter-proof: {found}/4 changed cells found by the comparison (trailing space, 1 ulp, NULL -> '', "
        f"64-bit), rolled back and identical again" + (f": FAILED {perr}" if perr else ""))
    # ---------------------------------------------------------------- sizes and timing
    sizes = srv.table_sizes(conn, db)
    lite = sqlite_sizes(src)
    rep["sizes"] = {t: {"data": d, "index": i, "sqlite": lite.get(t)} for t, (d, i) in sizes.items() if t != MARKER}
    dsum = sum(v["data"] for v in rep["sizes"].values())
    isum = sum(v["index"] for v in rep["sizes"].values())
    say(f"sizes: data {dsum / 2**20:.0f} MiB + indexes {isum / 2**20:.0f} MiB = {(dsum + isum) / 2**20:.0f} MiB "
        f"(SQLite {sum(lite.values()) / 2**20:.0f} MiB, tables + indexes)")
    if not args.no_timing:
        rep["read"] = time_reads(srv, conn, src, schema)
        if "sqlite_read" not in report:
            report["sqlite_read"] = time_reads(None, None, src, schema)
        say("full read of one expansion (statements of tools/cmdb_read.py): "
            + ", ".join(f"{e} {n} rows {s} s" for e, (n, s) in rep["read"].items())
            + " (SQLite: " + ", ".join(f"{e} {s} s" for e, (n, s) in report["sqlite_read"].items()) + ")")
        if any(rep["read"][e][0] != report["sqlite_read"][e][0] for e in rep["read"]):
            fails += 1
            say("READ ROW COUNTS DIFFER from SQLite")
    conn.close()
    src.close()
    rep["result"] = "ok" if not fails else f"{fails} step(s) failed"
    return fails


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--server", choices=SERVERS + ("both",), default="both")
    ap.add_argument("--db", default=PREFIX, help=f"our database (must start with {PREFIX!r}); default {PREFIX}")
    ap.add_argument("--base", type=Path, default=ROOT / "out/cmdb.sqlite")
    ap.add_argument("--reuse", action="store_true", help="keep the loaded database: compare, probes, guide, proof")
    ap.add_argument("--no-guide", action="store_true")
    ap.add_argument("--no-timing", action="store_true")
    ap.add_argument("--json", type=Path, default=ROOT / "out/server-check.json")
    ap.add_argument("--config", type=Path, default=CONFIG, help="servers and account (JSON, never versioned)")
    ap.add_argument("--load-dump", type=Path, help="import this release file (tools/export_sql.py) instead of loading "
                                                   "the base through the driver; needs --server and --client")
    ap.add_argument("--client", help="command reading SQL on stdin, {db} = database, e.g. \"mariadb -h127.0.0.1 "
                                     "-uroot -pcmdb {db}\" or \"psql -v ON_ERROR_STOP=1 -q -d {db}\"")
    args = ap.parse_args()
    if args.load_dump and (args.server == "both" or not args.client or args.reuse):
        ap.error("--load-dump needs --server mariadb|postgresql and --client, and excludes --reuse")
    if not args.config.exists():
        print(f"missing {args.config} (servers and account, never versioned)")
        return 2
    cfg = json.loads(args.config.read_text(encoding="utf-8"))
    for s in SERVERS:
        if not ddl_path(s).exists():
            print(f"missing {ddl_path(s).relative_to(ROOT)}: run python3 -I schema/build.py")
            return 2
    report: dict = {"date": datetime.datetime.now().isoformat(timespec="seconds"), "base": str(args.base),
                    "db": args.db}
    fails = 0
    t_all = now()
    for name in (SERVERS if args.server == "both" else (args.server,)):
        try:
            fails += run(make_server(name, cfg), args.db, args.base, args, report)
        except SafetyStop as ex:
            print(f"STOP (safety): {ex}")
            return 2
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(report, indent=1, default=lambda o: sorted(o) if isinstance(o, set) else str(o)),
                         encoding="utf-8")
    print(f"{'SERVERS OK' if not fails else f'{fails} STEP(S) FAILED'}  ({now() - t_all:.0f}s; details: "
          f"{args.json.relative_to(ROOT) if args.json.is_relative_to(ROOT) else args.json})")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
