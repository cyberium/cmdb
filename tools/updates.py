"""The pending updates (D64): updates/<name>.sql, SQL applied over db/ by the nightly and by the consolidation.

    python3 -I tools/updates.py list                    # the queue
    python3 -I tools/updates.py check [--base B]        # apply the queue to a copy of the db/ build and prove the rules
    python3 -I tools/updates.py effect [--base B]       # what the queue changes, as the core of each expansion reads it

An update is a plain SQL file (no header, no comment needed): its explanation is the message of the commit that adds
it, and the commits of a version are its change log. Rules, checked on every push (a step of tools/check.py):
  - content only: INSERT, UPDATE, DELETE (a schema change goes through the model schema/, never through an update),
    never on the contract tables of the schema nor meta_release;
  - every statement changes at least one row (a wrong key that matches nothing is refused);
  - each update runs in its own transaction; the foreign keys stay intact (PRAGMA foreign_key_check);
  - the queue has no order, so its updates must be independent: no two of them change the same row (table + primary
    key, logged by temporary triggers), and the queue applied in reverse order gives the same content. A change that
    depends on a pending update goes into that update's file; once consolidated into db/, anything can build on it;
  - tools/audit.py --invariants on the result (every invariant of the format).
The file name, lower-case snake_case, is the update's identifier.
"""
from __future__ import annotations

import argparse
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UPDATES = ROOT / "updates"
NAME = re.compile(r"([a-z0-9]+(?:_[a-z0-9]+)*)\.sql")
DML = re.compile(r"\s*(?:(INSERT|REPLACE)(?:\s+OR\s+\w+)?\s+INTO|(UPDATE)(?:\s+OR\s+\w+)?|(DELETE)\s+FROM)\s+\"?(\w+)\"?",
                 re.I)
IGNORED = {".gitkeep", "README.md"}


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


@dataclass
class Update:
    name: str
    text: str


def load(root: Path = UPDATES) -> list[Update]:
    """The queue, by name; a file that is not `<lower_snake_case>.sql` is refused."""
    out, bad = [], []
    for p in sorted(root.iterdir()) if root.exists() else []:
        if p.name in IGNORED:
            continue
        m = NAME.fullmatch(p.name)
        if not m or not p.is_file():
            bad.append(p.name)
            continue
        out.append(Update(m.group(1), p.read_text(encoding="utf-8")))
    if bad:
        raise UpdateError(f"updates/: not an update file name (<lower_snake_case>.sql): {bad}")
    return out


def split_statements(sql: str) -> list[str]:
    out, buf = [], ""
    for line in sql.splitlines(keepends=True):
        buf += line
        if sqlite3.complete_statement(buf):
            body = re.sub(r"^(\s*--[^\n]*\n)+", "", buf + "\n").strip()
            if body:
                out.append(body)
            buf = ""
    if re.sub(r"--[^\n]*", "", buf).strip():
        raise UpdateError(f"incomplete statement at the end: {buf.strip()[:80]!r}")
    return out


def apply_update(conn: sqlite3.Connection, u: Update) -> dict:
    """Apply one update in its own transaction (conn in autocommit mode, foreign keys on); {(table, op): rows}."""
    got: dict[tuple[str, str], int] = {}
    where = f"updates/{u.name}.sql"
    statements = split_statements(u.text)
    if not statements:
        raise UpdateError(f"{where}: no statement")
    conn.execute("BEGIN")
    try:
        for st in statements:
            m = DML.match(st)
            if not m:
                raise UpdateError(f"{where}: only INSERT, UPDATE and DELETE are allowed (a schema change goes through "
                                  f"the model schema/): {st[:80]!r}")
            op = "insert" if m.group(1) else "update" if m.group(2) else "delete"
            if m.group(4) in protected_tables():
                raise UpdateError(f"{where}: {m.group(4)} belongs to the schema (contract rows or meta_release), an "
                                  "update cannot change it")
            try:
                n = conn.execute(st).rowcount   # sqlite3_changes(): rows of the statement itself, not of triggers
            except sqlite3.Error as ex:
                raise UpdateError(f"{where}: {ex} in {st[:80]!r}") from ex
            if n < 1:
                raise UpdateError(f"{where}: this statement changes no row: {st[:100]!r}")
            got[(m.group(4), op)] = got.get((m.group(4), op), 0) + n
        bad = conn.execute("PRAGMA foreign_key_check").fetchall()
        if bad:
            raise UpdateError(f"{where}: {len(bad)} foreign key violations, e.g. {bad[:3]}")
        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise
    return got


def _track_rows(conn: sqlite3.Connection) -> None:
    """Temporary triggers logging the key of every row inserted, updated or deleted into temp.update_touched."""
    conn.execute("CREATE TEMP TABLE update_touched (table_name TEXT, row_key TEXT)")
    for (t,) in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'").fetchall():
        info = conn.execute(f'PRAGMA table_info("{t}")').fetchall()
        key = [r[1] for r in sorted(info, key=lambda r: r[5]) if r[5]]
        expr = lambda row: (" || '|' || ".join(f'quote({row}."{c}")' for c in key) if key else f"{row}.rowid")  # noqa
        log = lambda row: f"INSERT INTO update_touched VALUES ('{t}', {expr(row)});"  # noqa: E731  (temp table)
        conn.execute(f'CREATE TEMP TRIGGER "upd_i_{t}" AFTER INSERT ON main."{t}" BEGIN {log("NEW")} END')
        conn.execute(f'CREATE TEMP TRIGGER "upd_u_{t}" AFTER UPDATE ON main."{t}" BEGIN {log("OLD")} {log("NEW")} END')
        conn.execute(f'CREATE TEMP TRIGGER "upd_d_{t}" AFTER DELETE ON main."{t}" BEGIN {log("OLD")} END')


def _drop_tracking(conn: sqlite3.Connection) -> None:
    for (n,) in conn.execute("SELECT name FROM sqlite_temp_master WHERE type = 'trigger'").fetchall():
        conn.execute(f'DROP TRIGGER temp."{n}"')
    conn.execute("DROP TABLE temp.update_touched")


def apply_all(conn: sqlite3.Connection, root: Path = UPDATES, reverse: bool = False) -> list[dict]:
    """Apply the queue (name order, or reverse) and prove its updates touch disjoint rows; [{'update', 'rows'}]."""
    queue = load(root)
    out = []
    if not queue:
        return out
    _track_rows(conn)
    owner: dict[tuple[str, str], str] = {}
    for u in (reversed(queue) if reverse else queue):
        conn.execute("DELETE FROM update_touched")
        rows = apply_update(conn, u)
        for k in conn.execute("SELECT DISTINCT table_name, row_key FROM update_touched").fetchall():
            if k in owner:
                raise UpdateError(f"pending updates {owner[k]} and {u.name} both change {k[0]} {k[1]}: merge them "
                                  "into one update (or consolidate the first one before adding the second)")
            owner[k] = u.name
        out.append({"update": u.name, "rows": {f"{t} {op}": n for (t, op), n in sorted(rows.items())}})
    _drop_tracking(conn)
    return out


def check(base: Path, root: Path = UPDATES, audit: bool = True, verbose: bool = True) -> int:
    """The queue applied to a copy of the base (rules above), in reverse order on a second copy (same content), then
    tools/audit.py on the result."""
    sys.path.insert(0, str(ROOT / "tools"))
    import release                                      # content_sha256
    say = print if verbose else (lambda *a, **k: None)
    with tempfile.TemporaryDirectory() as tmp:
        fps, res = [], None
        for reverse in (False, True):
            copy = Path(tmp) / f"cmdb-{int(reverse)}.sqlite"
            shutil.copyfile(base, copy)
            conn = sqlite3.connect(copy, isolation_level=None)
            conn.execute("PRAGMA foreign_keys = ON")
            try:
                r = apply_all(conn, root, reverse=reverse)
            except UpdateError as ex:
                say(f"UPDATES FAILED{' (queue in reverse order: an update depends on another one)' if reverse else ''}"
                    f": {ex}")
                return 1
            res = r if res is None else res
            if len(r) < 2:
                conn.close()
                break
            fps.append(release.content_sha256(conn))
            conn.close()
        if len(fps) == 2 and fps[0] != fps[1]:
            say("UPDATES FAILED: the queue gives another content in reverse order: an update depends on another one "
                "(merge them)")
            return 1
        line = (f"updates OK: {len(res)} pending" + (" (independent: disjoint rows, same content in reverse order)"
                                                    if len(res) > 1 else "")
                + (", every statement changes rows, foreign keys intact" if res else ""))
        if audit and res:
            r = subprocess.run([sys.executable, "-I", str(ROOT / "tools/audit.py"), "--invariants",
                                str(Path(tmp) / "cmdb-0.sqlite")],
                               capture_output=True, text=True)
            if r.returncode:
                say(f"UPDATES FAILED: audit of the updated base\n{r.stdout[-3000:]}")
                return 1
            line += "; audit of the updated base OK"
        say(line)
        return 0


def effect(base: Path, root: Path = UPDATES, examples: int = 3) -> list[str]:
    """What the queue changes, read as the core of each expansion reads the base (tools/cmdb_read.py), before and after:
    per table, expansion and column, the number of entities whose value changes, plus entities added or removed."""
    sys.path.insert(0, str(ROOT / "tools"))
    from cmdb_read import CmdbReader
    queue = load(root)
    tables = set()
    for u in queue:
        for st in split_statements(u.text):
            m = DML.match(st)
            if m:
                tables.add(m.group(4).removesuffix("_override"))
    with tempfile.TemporaryDirectory() as tmp:
        after = Path(tmp) / "after.sqlite"
        shutil.copyfile(base, after)
        conn = sqlite3.connect(after, isolation_level=None)
        conn.execute("PRAGMA foreign_keys = ON")
        apply_all(conn, root)
        conn.close()
        a, b = CmdbReader(base), CmdbReader(after)
        out = []
        for t in sorted(tables):
            kind = a.kind(t)
            key = [c for c in a.primary_key(t) if c != "expansion_mask"] or [c for c in a.columns(t) if c != "expansion_mask"]
            for e in ("v", "t", "w"):
                ra = a.keyed(t, e, key) if kind != "plain" else {tuple(r[c] for c in key): r for r in a.rows(t, e)}
                rb = b.keyed(t, e, key) if kind != "plain" else {tuple(r[c] for c in key): r for r in b.rows(t, e)}
                changed = {}
                for k in ra.keys() & rb.keys():
                    for c in a.columns(t):
                        if c != "expansion_mask" and (ra[k][c] != rb[k][c] or type(ra[k][c]) is not type(rb[k][c])):
                            changed.setdefault(c, []).append((k, ra[k][c], rb[k][c]))
                for c, lst in sorted(changed.items()):
                    ex = "; ".join(f"{' '.join(map(str, k))}: {x!r} -> {y!r}" for k, x, y in lst[:examples])
                    out.append(f"{t} [{e}] {c}: {len(lst)} changed (e.g. {ex})")
                if ra.keys() - rb.keys():
                    out.append(f"{t} [{e}]: {len(ra.keys() - rb.keys())} removed (e.g. {sorted(ra.keys() - rb.keys())[:examples]})")
                if rb.keys() - ra.keys():
                    out.append(f"{t} [{e}]: {len(rb.keys() - ra.keys())} added (e.g. {sorted(rb.keys() - ra.keys())[:examples]})")
        return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    c = sub.add_parser("check")
    c.add_argument("--base", type=Path, default=ROOT / "out/db.sqlite", help="a build of db/ (tools/db.py build)")
    f = sub.add_parser("effect")
    f.add_argument("--base", type=Path, default=ROOT / "out/db.sqlite", help="a build of db/ (tools/db.py build)")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "list":
            queue = load()
            for u in queue:
                print(f"updates/{u.name}.sql")
            print(f"{len(queue)} pending")
            return 0
        if a.cmd == "effect":
            lines = effect(a.base)
            print("\n".join(lines) if lines else "the queue changes nothing a core reads")
            return 0
        return check(a.base)
    except UpdateError as ex:
        print(f"UPDATES FAILED: {ex}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
