"""Updates of cmdb (D66): one update per pull request, a free SQL file, normalized and checked without a model.

    python3 -I tools/updates.py check <file.sql> [--base out/db.sqlite] [--out-base B] [--json J]
    python3 -I tools/updates.py apply updates/pending/<name>.sql [--json J]
    python3 -I tools/updates.py list                    # pending, applied since the anchor, archived; layout checked

Life of an update: a pull request adds `updates/pending/<name>.sql` and nothing else; the maintainer puts the label
`apply`; the workflow runs `apply` on the current main: check on the base built from db/, db/data/ rewritten
(tools/db.py dump), the file moved to `updates/applied/<NNNN>_<name>.sql` (NNNN = global order of application, 4
digits, continued from anchor to anchor). An anchor (`tools/db.py release` or `prerelease`, D67) moves
updates/applied/ to `updates/<its name>/` (schema/version.py, e.g. `updates/CMDB-02.00-2653/`). The number of files
in updates/applied/ is the NNNN of the nightly state CMDB-SS.RR-AASS.NNNN (meta_release.pending_updates).

check, on a copy of the base:
  1. shape: file name <lower_snake_case>.sql; statements INSERT, UPDATE or DELETE only, run under an SQLite authorizer
     (no schema, no ATTACH, PRAGMA, transaction or anything else; deterministic SQL functions only, never a file,
     an extension or a blob), with a time limit and size limits, never on a meta_* table (the contract tables,
     meta_release, the registries of the format); every statement changes at least one row;
  2. view <table>_by_expansion, created only when the SQL names it (Pattern A, versioned and set tables,
     tools/canonical.py): one row per key and expansion, column expansion_code = meta_expansion.code ('vanilla',
     'tbc', 'wotlk'), the values as that core reads them; a table is written through its view or directly, not both;
  3. foreign keys after the SQL; every written cell inside the domain of its column, as the servers accept it
     (tools/audit.py [16]); the meta_* tables unchanged (they cannot be written: data of the format);
  4. normalization (tools/canonical.py): the storage of every touched entity or row recomputed in canonical form from
     what each core reads; a state with no single meaning (overlapping versions or overrides...) is refused;
  5. independent proof (tools/update_proof.py, which does not import the normalization, D33): every core reads the
     same thing after the SQL and after the normalization;
  6. tools/audit.py --invariants on the result (every invariant of the format, canonical form included);
  7. tools/content_rules.py: the values the update writes are possible for the cores that read them (closed lists,
     minimum and maximum, positions, loot ids); impossible: refused; unusual: a warning for the reviewer. What the base
     already held is not reported;
  8. effect: what changes for each core, per table, expansion and column (before -> after).
--out-base writes the resulting base (accepted updates only); --json a result for machines: accepted, reasons,
warnings, statements and rows per table, normalized rows, stored rows per table, effect.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "schema")]
import audit  # noqa: E402  (domain_condition: the invariant [16] of the format)
import canonical  # noqa: E402
import content_rules  # noqa: E402
import update_proof  # noqa: E402
import version as VER  # noqa: E402
from cmdb_read import CmdbReader  # noqa: E402

UPDATES = ROOT / "updates"
NAME = re.compile(r"[a-z0-9]+(?:_[a-z0-9]+)*")
APPLIED = re.compile(r"(\d{4})_([a-z0-9]+(?:_[a-z0-9]+)*)\.sql")
KEEP = {".gitkeep", "README.md"}
FIRST = re.compile(r"(INSERT|UPDATE|DELETE)\b", re.I)
VIEW_NAME = re.compile(r"\b(\w+)" + canonical.VIEW_SUFFIX + r"\b", re.I)
TRACK = "cmdb_track_"
ACTIONS = {getattr(sqlite3, n): n[7:].lower() for n in (
    "SQLITE_CREATE_INDEX", "SQLITE_CREATE_TABLE", "SQLITE_CREATE_TEMP_INDEX", "SQLITE_CREATE_TEMP_TABLE",
    "SQLITE_CREATE_TEMP_TRIGGER", "SQLITE_CREATE_TEMP_VIEW", "SQLITE_CREATE_TRIGGER", "SQLITE_CREATE_VIEW",
    "SQLITE_DELETE", "SQLITE_DROP_INDEX", "SQLITE_DROP_TABLE", "SQLITE_DROP_TEMP_INDEX", "SQLITE_DROP_TEMP_TABLE",
    "SQLITE_DROP_TEMP_TRIGGER", "SQLITE_DROP_TEMP_VIEW", "SQLITE_DROP_TRIGGER", "SQLITE_DROP_VIEW", "SQLITE_INSERT",
    "SQLITE_PRAGMA", "SQLITE_READ", "SQLITE_SELECT", "SQLITE_TRANSACTION", "SQLITE_UPDATE", "SQLITE_ATTACH",
    "SQLITE_DETACH", "SQLITE_ALTER_TABLE", "SQLITE_REINDEX", "SQLITE_ANALYZE", "SQLITE_CREATE_VTABLE",
    "SQLITE_DROP_VTABLE", "SQLITE_FUNCTION", "SQLITE_SAVEPOINT", "SQLITE_RECURSIVE")}
READS = {sqlite3.SQLITE_READ, sqlite3.SQLITE_SELECT, sqlite3.SQLITE_RECURSIVE}
WRITES = {sqlite3.SQLITE_INSERT: "insert", sqlite3.SQLITE_UPDATE: "update", sqlite3.SQLITE_DELETE: "delete"}
# SQL functions an update may call: deterministic, no file, no extension, no blob (an update gives the same result when
# checked and when applied). Refused: load_extension, fts3_tokenizer and the other FTS / R-tree internals, random,
# randomblob, zeroblob, jsonb*, current_date / time / timestamp, changes, sqlite_*...
FUNCTIONS = frozenset("""
    -> ->> abs acos acosh asin asinh atan atan2 atanh avg ceil ceiling char coalesce concat concat_ws cos cosh count
    cume_dist date datetime degrees dense_rank exp first_value floor format glob group_concat hex ifnull iif instr json
    json_array json_array_length json_error_position json_extract json_group_array json_group_object json_insert
    json_object json_patch json_quote json_remove json_replace json_set json_type json_valid julianday lag last_value
    lead length like likelihood likely ln log log10 log2 lower ltrim max min mod nth_value ntile nullif octet_length
    percent_rank pi pow power printf quote radians rank replace round row_number rtrim sign sin sinh soundex sqrt
    strftime string_agg substr substring sum tan tanh time timediff total trim trunc typeof unhex unicode unixepoch
    unlikely upper""".split())
TIME_LIMIT = 600.0                  # seconds for all the statements of one update (a recursive CTE without end...)
LIMITS = {sqlite3.SQLITE_LIMIT_LENGTH: 16 << 20, sqlite3.SQLITE_LIMIT_SQL_LENGTH: 64 << 20,
          sqlite3.SQLITE_LIMIT_ATTACHED: 1, sqlite3.SQLITE_LIMIT_TRIGGER_DEPTH: 10,
          sqlite3.SQLITE_LIMIT_EXPR_DEPTH: 1000, sqlite3.SQLITE_LIMIT_COMPOUND_SELECT: 500}
# what a `;` may hide: strings, quoted identifiers, comments (an unclosed one runs to the end of the text), then `;`
TOKEN = re.compile(r"'[^']*(?:''[^']*)*(?:'|\Z)|\"[^\"]*(?:\"\"[^\"]*)*(?:\"|\Z)|`[^`]*(?:`|\Z)|\[[^\]]*(?:\]|\Z)"
                   r"|--[^\n]*|/\*.*?(?:\*/|\Z)|;", re.S)
LEADING = re.compile(r"(?:\s+|--[^\n]*|/\*.*?\*/)*", re.S)


class UpdateError(ValueError):
    pass


_PROTECTED: set[str] = set()


def protected_tables() -> set[str]:
    """Tables an update may not change: the contract tables of db/schema.sql (their rows are part of the schema, not of
    db/data) and meta_release (written by every build)."""
    if not _PROTECTED:
        schema = (ROOT / "db/schema.sql").read_text(encoding="utf-8")
        _PROTECTED.update({"meta_release"} | set(re.findall(r"^INSERT INTO (\w+) ", schema, re.M)))
    return _PROTECTED


def split_statements(sql: str) -> list[str]:
    """The statements of an SQL text, comments before each one removed (two statements on one line are two), in
    linear time: `;` ends a statement outside strings, quoted identifiers and comments."""
    out, start = [], 0
    for m in TOKEN.finditer(sql):
        if m.group() != ";":
            continue
        body = sql[LEADING.match(sql, start).end():m.end()].strip()
        if body != ";":
            out.append(body)
        start = m.end()
    rest = sql[start:]
    if _code_only(rest).strip():
        raise UpdateError(f"incomplete statement at the end: {rest.strip()[:80]!r}")
    return out


def _code_only(sql: str) -> str:
    """The SQL without its comments and string literals (to find the views it names)."""
    return re.sub(r"'[^']*(?:''[^']*)*'|--[^\n]*|/\*.*?\*/", " ", sql, flags=re.S)


def _plain(x):
    """A value JSON can hold: a BLOB as x'..', an infinite or NaN number as its text."""
    if isinstance(x, dict):
        return {k: _plain(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_plain(v) for v in x]
    if isinstance(x, bytes):
        return f"x'{x.hex()}'"
    if isinstance(x, float) and (x != x or x in (float("inf"), float("-inf"))):
        return repr(x)
    return x


# ---------------------------------------------------------------------------------------------- layout of updates/

def pending(root: Path = UPDATES) -> list[Path]:
    return sorted(p for p in (root / "pending").glob("*.sql"))


def applied(root: Path = UPDATES) -> list[Path]:
    """The updates applied since the latest anchor, in order: their number is the NNNN of the nightly state."""
    return sorted(p for p in (root / "applied").glob("*.sql"))


def anchor_name(name: str) -> tuple | None:
    """The order (schema/version.py key) of the name of an anchor (release or prerelease), None otherwise."""
    v = VER.parse(name)
    return VER.key(*v) if v and v[3] is None and VER.name(*v[:3]) == name else None


def versions(root: Path = UPDATES) -> list[tuple[tuple, Path]]:
    """[(order, folder)] of the archived anchors (updates/<anchor name>/, schema/version.py), oldest first."""
    out = []
    for p in root.iterdir() if root.exists() else []:
        v = anchor_name(p.name)
        if v and p.is_dir():
            out.append((v, p))
    return sorted(out)


def layout_problems(root: Path = UPDATES) -> list[str]:
    """updates/: README.md, pending/<name>.sql, applied/<NNNN>_<name>.sql, <anchor name>/<NNNN>_<name>.sql only; the
    numbers unique and contiguous from 0001, those of applied/ after the archived ones."""
    bad = []
    for p in sorted(root.iterdir()) if root.exists() else []:
        if p.name in KEEP or (p.is_dir() and (p.name in ("pending", "applied") or anchor_name(p.name))):
            continue
        bad.append(f"updates/{p.name}: not part of the layout (README.md, pending/, applied/, "
                   f"anchor folders like {VER.name(2, 0)}/ or {VER.name(2, 0, 2653)}/)")
    for p in sorted((root / "pending").iterdir()) if (root / "pending").exists() else []:
        if p.name not in KEEP and not (p.suffix == ".sql" and NAME.fullmatch(p.stem) and p.is_file()):
            bad.append(f"updates/pending/{p.name}: not <lower_snake_case>.sql")
    numbers: dict[int, str] = {}
    archived = 0
    for folder in [p for _, p in versions(root)] + [root / "applied"]:
        for p in sorted(folder.iterdir()) if folder.exists() else []:
            if p.name in KEEP and folder.name == "applied":
                continue
            m = APPLIED.fullmatch(p.name)
            if not m or not p.is_file():
                bad.append(f"updates/{folder.name}/{p.name}: not <NNNN>_<lower_snake_case>.sql")
                continue
            n = int(m.group(1))
            if n in numbers:
                bad.append(f"update number {n:04d} twice: {numbers[n]} and {folder.name}/{p.name}")
            numbers[n] = f"{folder.name}/{p.name}"
            if folder.name == "applied" and n <= archived:
                bad.append(f"updates/applied/{p.name}: number not after the archived updates ({archived:04d})")
        if folder.name != "applied" and numbers:
            archived = max(numbers)
    if numbers and sorted(numbers) != list(range(1, max(numbers) + 1)):
        missing = sorted(set(range(1, max(numbers) + 1)) - set(numbers))
        bad.append(f"update numbers not contiguous from 0001: missing {', '.join(f'{n:04d}' for n in missing[:5])}")
    return bad


def next_number(root: Path = UPDATES) -> int:
    nums = [int(m.group(1)) for folder in [p for _, p in versions(root)] + [root / "applied"]
            for p in (folder.glob("*.sql") if folder.exists() else []) if (m := APPLIED.fullmatch(p.name))]
    return max(nums, default=0) + 1


# ---------------------------------------------------------------------------------------------- check

def _track(conn: sqlite3.Connection, schema: str, table: str, keycols) -> None:
    """Temporary triggers logging the key (keycols) of every row of schema.table inserted, updated or deleted."""
    conn.execute(f'CREATE TEMP TRIGGER IF NOT EXISTS "{TRACK}i_{schema}_{table}" AFTER INSERT ON {schema}."{table}" '
                 f"BEGIN {_log(schema, table, keycols, 'NEW')} END")
    conn.execute(f'CREATE TEMP TRIGGER IF NOT EXISTS "{TRACK}u_{schema}_{table}" AFTER UPDATE ON {schema}."{table}" '
                 f"BEGIN {_log(schema, table, keycols, 'OLD')} {_log(schema, table, keycols, 'NEW')} END")
    conn.execute(f'CREATE TEMP TRIGGER IF NOT EXISTS "{TRACK}d_{schema}_{table}" AFTER DELETE ON {schema}."{table}" '
                 f"BEGIN {_log(schema, table, keycols, 'OLD')} END")


def _log(schema: str, table: str, keycols, row: str) -> str:
    key = (", ".join(f"CASE WHEN typeof({row}.\"{c}\") = 'blob' THEN 'blob ' || hex({row}.\"{c}\") "
                     f'ELSE {row}."{c}" END' for c in keycols) if keycols else f"{row}.rowid")
    return f"INSERT INTO cmdb_touched VALUES ('{schema}', '{table}', json_array({key}));"


def domain_problems(conn: sqlite3.Connection, schema: str, tables) -> list[str]:
    """Cells of `tables` outside the domain of their declared type, as MariaDB (strict) and PostgreSQL accept them
    (tools/audit.py domain_condition, the invariant [16]): an integer in its range, a finite number, a text without NUL
    of at most n characters, never a BLOB, NULL only where the column accepts it."""
    out = []
    for t in sorted(tables):
        info = list(conn.execute(f'PRAGMA {schema}.table_info("{t}")'))
        key = [r[1] for r in sorted((r for r in info if r[5]), key=lambda r: r[5])] or ["rowid"]
        conds = [(r[1], r[2] + (" NOT NULL" if r[3] else ""), audit.domain_condition(r[2], r[1], bool(r[3])))
                 for r in info]
        for name, typ, cond in conds:
            if cond is None:
                out.append(f"{t}.{name}: type {typ} outside the portable set")
        conds = [x for x in conds if x[2]]
        counts = conn.execute("SELECT " + ", ".join(f"SUM(CASE WHEN {c} THEN 1 ELSE 0 END)" for _, _, c in conds)
                              + f' FROM {schema}."{t}"').fetchone() if conds else ()
        for (name, typ, cond), n in zip(conds, counts):
            if n:
                q = f'"{name}"'
                eg = [f"{', '.join(f'{k}={v!r}' for k, v in zip(key, r[:-5]))}: {r[-5]}"
                      + (f", {r[-4]} characters{', holds NUL' if r[-2] else ''}" if r[-5] == "text" else "")
                      + f" {r[-1]}"
                      for r in conn.execute(
                          f'SELECT {", ".join(chr(34) + k + chr(34) for k in key)}, typeof({q}), length({q}), '
                          f"length(CAST({q} AS BLOB)), instr(CAST({q} AS BLOB), x'00') > 0, substr(quote({q}), 1, 30) "
                          f'FROM {schema}."{t}" WHERE {cond} LIMIT 2')]
                out.append(f"{t}.{name} ({typ}): {n} value(s) outside the domain the servers accept (integer range, "
                           f"finite number, text length, NUL, BLOB, NULL), e.g. {'; '.join(eg)}")
    return out


def _rollback(conn: sqlite3.Connection) -> None:
    if conn.in_transaction:                         # an interrupted statement already rolled its transaction back
        conn.execute("ROLLBACK")


def _untrack(conn: sqlite3.Connection) -> None:
    for (n,) in conn.execute("SELECT name FROM sqlite_temp_master WHERE type = 'trigger'").fetchall():
        conn.execute(f'DROP TRIGGER temp."{n}"')


def _summary(res: dict) -> list[str]:
    out = [f"update {res['update']}: {'ACCEPTED' if res['accepted'] else 'REFUSED'}"]
    out += [f"  refused: {r}" for r in res["reasons"]]
    out += [f"  warning: {w}" for w in res["warnings"]]
    if res["statements"]:
        out.append(f"  {len(res['statements'])} statement(s): " + "; ".join(
            f"{t} {op} {n}" for t, ops in res["rows"].items() for op, n in ops.items()))
    if res["views"]:
        out.append(f"  views: {', '.join(res['views'])}")
    if res["accepted"]:
        norm = "; ".join(f"{t} {op} {n}" for t, ops in res["normalized"].items() for op, n in ops.items())
        out.append(f"  normalized: {norm or 'nothing to change, already canonical'}")
        out.append("  stored rows: " + ("; ".join(f"{t} {', '.join(f'{k} {v}' for k, v in d.items())}"
                                                  for t, d in res["stored"].items()) or "none"))
        out.append("  checks: " + ", ".join(f"{k} {v}" for k, v in res["checks"].items()))
        out.append("  effect, as each core reads the base:")
        out += [f"    {line}" for line in update_proof.effect_lines(res["effect"])] or ["    nothing a core reads"]
    return out


def check(sql_file: Path, base: Path, out_base: Path | None = None, json_out: Path | None = None,
          audit: bool = True, verbose: bool = True, time_limit: float = TIME_LIMIT,
          rules: bool = True) -> dict:
    """Check one update on a copy of `base` (a build of db/); the result dict (see the module docstring). time_limit:
    seconds for all its statements."""
    sql_file, base = Path(sql_file), Path(base)
    res: dict = {"update": sql_file.stem, "file": str(sql_file), "accepted": False, "reasons": [], "warnings": [],
                 "statements": [], "rows": {}, "views": [], "normalized": {}, "stored": {}, "checks": {},
                 "effect": []}

    def done() -> dict:
        res["accepted"] = not res["reasons"]
        if json_out:
            Path(json_out).write_text(json.dumps(_plain(res), indent=1, ensure_ascii=False, allow_nan=False) + "\n",
                                      encoding="utf-8")
        if verbose:
            print("\n".join(_summary(res)))
        return res

    if sql_file.suffix != ".sql" or not NAME.fullmatch(sql_file.stem):
        res["reasons"].append(f"{sql_file.name}: the file name must be <lower_snake_case>.sql")
        return done()
    text = sql_file.read_text(encoding="utf-8")
    try:
        statements = split_statements(text)
    except UpdateError as ex:
        res["reasons"].append(str(ex))
        return done()
    if not statements:
        res["reasons"].append("no statement")
        return done()
    for i, st in enumerate(statements, 1):
        if not FIRST.match(_code_only(st).strip()):
            res["reasons"].append(f"statement {i}: only INSERT, UPDATE and DELETE are allowed (the schema changes "
                                  f"through the model schema/): {st[:80]!r}")
    if res["reasons"]:
        return done()
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        work, after_sql, views_db = tmp / "work.sqlite", tmp / "after-sql.sqlite", tmp / "views.sqlite"
        shutil.copyfile(base, work)
        conn = sqlite3.connect(work, isolation_level=None)
        try:
            _check(conn, res, statements, text, base, work, after_sql, views_db, audit, time_limit, rules)
        finally:
            conn.close()
        if not res["reasons"] and out_base:
            shutil.copyfile(work, out_base)
    return done()


def _check(conn, res, statements, text, base, work, after_sql, views_db, audit, time_limit, rules) -> None:
    refuse = res["reasons"].append
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA recursive_triggers = ON")     # rows deleted by INSERT OR REPLACE are tracked too
    conn.execute("PRAGMA synchronous = OFF")
    groups = canonical.classify(conn)
    member = canonical.members(groups)
    protected = protected_tables()
    named = sorted({m.lower() for m in VIEW_NAME.findall(_code_only(text))})
    views = set()
    if named:
        conn.execute("ATTACH DATABASE ? AS upd", (str(views_db),))
        conn.execute("PRAGMA upd.synchronous = OFF")
        with CmdbReader(work) as rd:
            for t in named:
                if t in member and member[t][0].kind == "unit":
                    t = member[t][0].table                 # a child row of a list: the message of its header
                if t not in groups:
                    refuse(f"no view {t}{canonical.VIEW_SUFFIX}: {t} is not a table versioned by expansion_mask "
                           "(a Pattern A, versioned or set table)")
                    return
                conn.execute("BEGIN")
                try:
                    canonical.materialize_view(conn, "upd", rd, groups[t])
                except canonical.NormalizeError as ex:
                    _rollback(conn)
                    refuse(str(ex))
                    return
                conn.execute("COMMIT")
                views.add(t + canonical.VIEW_SUFFIX)
        res["views"] = sorted(views)
    conn.execute("CREATE TEMP TABLE cmdb_touched (schema_name TEXT, table_name TEXT, row_key TEXT)")
    for (t,) in conn.execute("SELECT name FROM main.sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
                             ).fetchall():
        keycols = member[t][1] if t in member else [r[1] for r in sorted(
            (r for r in conn.execute(f'PRAGMA table_info("{t}")') if r[5]), key=lambda r: r[5])]
        _track(conn, "main", t, keycols)
    for v in views:
        _track(conn, "upd", v, groups[v[:-len(canonical.VIEW_SUFFIX)]].key)

    denied: list[str] = []
    writes: list[tuple[str, str, str]] = []

    def authorize(action, arg1, arg2, schema, source):
        if action in READS:
            return sqlite3.SQLITE_OK
        if action == sqlite3.SQLITE_FUNCTION:
            if (arg2 or "").lower() in FUNCTIONS:
                return sqlite3.SQLITE_OK
            denied.append(f"function {arg2}() (allowed: deterministic SQL functions, without file, extension or blob)")
            return sqlite3.SQLITE_DENY
        if action in WRITES:
            if source and source.startswith(TRACK):
                return sqlite3.SQLITE_OK if (schema, arg1) == ("temp", "cmdb_touched") else sqlite3.SQLITE_DENY
            if source is None and ((schema == "main" and not arg1.startswith(("meta_", "sqlite_")))
                                   or (schema == "upd" and arg1 in views)):
                writes.append((schema, arg1, WRITES[action]))
                return sqlite3.SQLITE_OK
            denied.append(f"{WRITES[action]} on {arg1}" + (
                " (belongs to the schema: contract rows or meta_release)" if arg1 in protected else
                " (a meta_* table is data of the format: it changes with the model schema/, never by an update)"
                if arg1.startswith("meta_") else ""))
            return sqlite3.SQLITE_DENY
        denied.append(ACTIONS.get(action, f"action {action}") + (f" {arg1}" if arg1 else ""))
        return sqlite3.SQLITE_DENY

    deadline = time.monotonic() + time_limit
    stopped: list[bool] = []

    def progress():
        if time.monotonic() > deadline:
            stopped.append(True)
            return 1                                    # interrupts the statement
        return 0

    for limit, value in LIMITS.items():
        conn.setlimit(limit, value)

    conn.execute("BEGIN")
    for i, st in enumerate(statements, 1):
        denied.clear()
        writes.clear()
        conn.set_authorizer(authorize)
        conn.set_progress_handler(progress, 10000)
        try:
            cur = conn.execute(st)
            cur.fetchall()                              # a RETURNING clause runs to its end
            n = cur.rowcount
        except sqlite3.Error as ex:
            conn.set_authorizer(None)
            conn.set_progress_handler(None, 0)
            _rollback(conn)
            why = (f"not allowed: {', '.join(dict.fromkeys(denied))}" if denied else
                   f"stopped by the time limit of an update ({time_limit:g} s for all its statements)" if stopped else
                   str(ex))
            refuse(f"statement {i}: {why}: {st[:100]!r}")
            return
        conn.set_authorizer(None)
        conn.set_progress_handler(None, 0)
        target = writes[0] if writes else ("main", "?", "?")
        res["statements"].append({"table": target[1], "op": target[2], "rows": n})
        ops = res["rows"].setdefault(target[1], {})
        ops[target[2]] = ops.get(target[2], 0) + max(n, 0)
        if n < 1:
            _rollback(conn)
            refuse(f"statement {i} changes no row: {st[:100]!r}")
            return
    bad = conn.execute("PRAGMA foreign_key_check").fetchall()
    if bad:
        _rollback(conn)
        refuse(f"{len(bad)} foreign key violation(s) after the SQL, e.g. {bad[:3]}")
        return
    conn.execute("COMMIT")
    res["checks"]["foreign keys"] = "OK"
    metas = [t for (t,) in conn.execute("SELECT name FROM main.sqlite_master WHERE type = 'table' "
                                        "AND name LIKE 'meta\\_%' ESCAPE '\\'")]
    if update_proof.changed_rows(base, work, metas):                    # never: the authorizer refuses it
        refuse("a meta_* table changed: the data of the format changes with the model schema/, never by an update")
        return

    raw: dict[str, set] = {}
    via_view: dict[str, set] = {}
    written: set[str] = set()
    for schema, t, key in conn.execute("SELECT schema_name, table_name, row_key FROM temp.cmdb_touched").fetchall():
        k = tuple(json.loads(key))
        if schema == "main":
            written.add(t)
        if schema == "upd":
            via_view.setdefault(t[:-len(canonical.VIEW_SUFFIX)], set()).add(k)
        elif t in member:
            raw.setdefault(member[t][0].table, set()).add(k)
    bad = domain_problems(conn, "main", written) + domain_problems(
        conn, "upd", {t + canonical.VIEW_SUFFIX for t in via_view})
    if bad:
        refuse(" | ".join(bad))
        return
    res["checks"]["domains"] = "OK"
    _untrack(conn)
    conn.execute("DROP TABLE temp.cmdb_touched")
    both = sorted(raw.keys() & via_view.keys())
    if both:
        refuse(f"{', '.join(both)}: written both through the view and directly; use one of them")
        return
    shutil.copyfile(work, after_sql)

    try:
        norm = canonical.Normalizer(conn, work, groups, original=base)
        counts = norm.normalize(raw | via_view, views=set(via_view))
    except canonical.NormalizeError as ex:
        refuse(str(ex))
        return
    except sqlite3.Error as ex:
        refuse(f"the normalized rows are refused by the schema: {ex}")
        return
    res["warnings"] += norm.warnings
    res["normalized"] = {t: dict(sorted(c.items())) for t, c in sorted(counts.items())}
    if named:
        conn.execute("DETACH DATABASE upd")

    problems = update_proof.prove(after_sql, work, views_db if via_view else None,
                                  {t + canonical.VIEW_SUFFIX for t in via_view}, origin=base)
    if problems:
        refuse("the normalization changes what a core reads (independent proof): " + " | ".join(problems[:8]))
        return
    res["checks"]["proof"] = "OK (every core reads the same after the SQL and after the normalization)"
    if audit:
        r = subprocess.run([sys.executable, "-I", str(ROOT / "tools/audit.py"), "--invariants", str(work)],
                           capture_output=True, text=True)
        if r.returncode:
            lines = [ln for ln in r.stdout.splitlines() if "e.g." in ln or ln.startswith("RESULT")
                     or re.match(r"\[[12]\][^:]*: [1-9]", ln)] or [r.stdout[-1500:] or r.stderr[-1500:]]
            refuse("tools/audit.py --invariants fails on the result: " + " | ".join(lines)[:3000])
            return
        res["checks"]["audit --invariants"] = "OK"
    tables = sorted(written | set(counts))
    changes = update_proof.changed_rows(base, work, tables)
    if rules:
        with CmdbReader(base) as old, CmdbReader(work) as new:
            found = content_rules.new_findings(old, new, content_rules.touched_keys(new, changes))
        impossible = [f for f in found if f.level == content_rules.REFUSE]
        res["notes"] = content_rules.grouped([f for f in found if f.level == content_rules.WARN])
        res["warnings"] += res["notes"]
        if impossible:
            for line in content_rules.grouped(impossible):
                refuse(line)
            return
        res["checks"]["values"] = "OK"
    res["effect"] = update_proof.effect(base, work, changes=changes)
    res["effect_sha256"] = effect_sha256(changes, work)
    with CmdbReader(work) as rd:
        for t, (old, new) in sorted(changes.items()):
            pk = rd.primary_key(t) or rd.columns(t)
            a, b = {tuple(r[c] for c in pk) for r in old}, {tuple(r[c] for c in pk) for r in new}
            res["stored"][t] = {k: v for k, v in (("insert", len(b - a)), ("update", len(a & b)),
                                                  ("delete", len(a - b))) if v}
    if not any(e for e in res["effect"]):
        res["warnings"].append("no core reads anything different after this update")


def effect_sha256(changes: dict, base: Path) -> str:
    """Fingerprint of the stored change of an update: every row removed and added, per table, in a fixed order. The
    same SQL gives the same fingerprint on two states of main only when it changes the same rows the same way: the
    robot binds `/apply` to the effect the maintainer read (tools/robot.py)."""
    import hashlib
    h = hashlib.sha256()
    with CmdbReader(base) as rd:
        for t, (old, new) in sorted(changes.items()):
            cols = rd.columns(t)
            h.update(f"T{t}({','.join(cols)})\n".encode())
            for tag, rows in (("-", old), ("+", new)):
                for line in sorted(repr(tuple(r[c] for c in cols)) for r in rows):
                    h.update(f"{tag}{line}\n".encode("utf-8", "surrogatepass"))
    return h.hexdigest()


# ---------------------------------------------------------------------------------------------- apply

def apply(path: Path, root: Path = UPDATES, db: Path | None = None, json_out: Path | None = None,
          audit: bool = True, verbose: bool = True, built: Path | None = None) -> dict:
    """Check updates/pending/<name>.sql on the base built from db/, rewrite db/data/, move the file to
    updates/applied/<NNNN>_<name>.sql. No git operation: the workflow commits. built: a build of this very db/
    (tests: saves the build), else db/ is built here."""
    import db as DBT
    db = Path(db) if db else DBT.DB
    path, root = Path(path).resolve(), Path(root).resolve()
    if path.parent != root / "pending" or path.suffix != ".sql" or not path.is_file():
        raise UpdateError(f"{path}: not a file of updates/pending/")
    bad = layout_problems(root)
    if bad:
        raise UpdateError("updates/ is not in order: " + "; ".join(bad))
    with tempfile.TemporaryDirectory() as tmp:
        built = Path(built) if built else DBT.build(Path(tmp) / "db.sqlite", db)
        after = Path(tmp) / "after.sqlite"
        res = check(path, built, out_base=after, audit=audit, verbose=verbose)
        if res["accepted"]:
            DBT.dump(after, db)
            dest = root / "applied" / f"{next_number(root):04d}_{path.stem}.sql"
            dest.parent.mkdir(exist_ok=True)
            shutil.move(path, dest)
            res["applied"] = f"updates/applied/{dest.name}"
            if verbose:
                print(f"applied: db/data rewritten, {path.name} -> {res['applied']}")
    if json_out:
        Path(json_out).write_text(json.dumps(_plain(res), indent=1, ensure_ascii=False, allow_nan=False) + "\n",
                                  encoding="utf-8")
    return res


def _check_command(a) -> int:
    """`check`, then the local check against the game client (tools/client_check.py), only when a client database is
    there; its findings never refuse an update."""
    import client_check
    with tempfile.TemporaryDirectory() as tmp:
        after = Path(a.out_base or Path(tmp) / "after.sqlite")
        if not check(a.file, a.base, after, a.json)["accepted"]:
            return 1
        try:
            client = client_check.find()
            if client is None:
                print(client_check.NO_CLIENT)
                return 0
            found = client_check.compare(client, a.base, after)
        except client_check.ClientError as ex:
            print(f"client check: not done: {ex}")
            return 0
    print(f"client check: {len(found)} value(s) unknown to the client")
    for line in content_rules.grouped(found):
        print(f"  to look at: {line}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="pending, applied since the anchor, archived; exit 1 if updates/ is not in order")
    c = sub.add_parser("check", help="check one update on a copy of a base")
    c.add_argument("file", type=Path)
    c.add_argument("--base", type=Path, default=ROOT / "out/db.sqlite", help="a build of db/ (tools/db.py build)")
    c.add_argument("--out-base", type=Path, help="write the resulting base here (accepted updates only)")
    c.add_argument("--json", type=Path, help="write the result as JSON here")
    a_ = sub.add_parser("apply", help="check on db/, rewrite db/data, move the file to updates/applied/")
    a_.add_argument("file", type=Path)
    a_.add_argument("--json", type=Path, help="write the result as JSON here")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "list":
            bad = layout_problems()
            for p in pending():
                print(f"pending  updates/pending/{p.name}")
            for p in applied():
                print(f"applied  updates/applied/{p.name}")
            arch = versions()
            print(f"{len(pending())} pending, {len(applied())} applied since the latest anchor (NNNN of the nightly), "
                  f"{sum(len(list(p.glob('*.sql'))) for _, p in arch)} archived in {len(arch)} version folder(s)")
            print("\n".join(bad) if bad else "updates/ layout OK")
            return 1 if bad else 0
        if a.cmd == "apply":
            return 0 if apply(a.file, json_out=a.json)["accepted"] else 1
        return _check_command(a)
    except UpdateError as ex:
        print(f"UPDATES FAILED: {ex}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
