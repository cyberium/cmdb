"""Offline proof that the SQL release files hold exactly the base, without any server.

    python3 -I tools/dump_check.py [--base out/cmdb.sqlite] FILE.sql[.gz] ...

For each file (dialect read from its name: mariadb, mysql or postgresql):
  - DDL: every statement of the sections session, tables, contract, indexes and foreign_keys equals the generated
    dialect file db/schema.<dialect>.sql (MySQL: with its collation name), in the same order; the drop section
    names every table once;
  - data: every INSERT is tokenized by its own reader (MariaDB / MySQL backslash escapes, PostgreSQL standard strings),
    independent of tools/export_sql.py, and compared row by row with the base read in primary-key order: same tables,
    same rows in the same order, integers exact, doubles bit for bit, text character for character, NULL as NULL;
    tables of the contract section must not be in the data.
Exit 1 at the first file that differs. On real servers: tools/server_check.py --load-dump (CI).
"""
from __future__ import annotations

import argparse
import gzip
import re
import sqlite3
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from server_check import ddl_path, sections  # noqa: E402

MY_UNESCAPE = {"0": "\0", "'": "'", '"': '"', "b": "\b", "n": "\n", "r": "\r", "t": "\t", "Z": "\x1a", "\\": "\\"}
TOKEN = {
    "my": re.compile(r"\s*(?:(?P<s>'(?:[^'\\]|\\.)*')|(?P<n>NULL)|(?P<x>-?[0-9][0-9.eE+-]*)|(?P<p>[(),;]))", re.S),
    "pg": re.compile(r"\s*(?:(?P<s>'(?:[^']|'')*')|(?P<n>NULL)|(?P<x>-?[0-9][0-9.eE+-]*)|(?P<p>[(),;]))", re.S),
}
INSERT = re.compile(r"INSERT INTO (\w+) \(([^)]*)\) VALUES\n")


def dialect_of(path: Path) -> str:
    for d in ("mariadb", "mysql", "postgresql"):
        if f"-{d}." in path.name or path.name.startswith(f"{d}."):
            return d
    raise SystemExit(f"{path}: cannot tell the dialect from the name (mariadb, mysql, postgresql)")


def expected_ddl(dialect: str) -> dict[str, list[str]]:
    sec = sections(ddl_path("postgresql" if dialect == "postgresql" else "mariadb"))
    if dialect == "mysql":
        sec = {k: [s.replace("utf8mb4_nopad_bin", "utf8mb4_0900_bin") for s in v] for k, v in sec.items()}
    return sec


def unquote(lit: str, my: bool) -> str:
    body = lit[1:-1]
    if not my:
        return body.replace("''", "'")
    return re.sub(r"\\(.)", lambda m: MY_UNESCAPE.get(m.group(1), m.group(1)), body, flags=re.S)


def parse_rows(text: str, pos: int, my: bool):
    """Rows of one VALUES list starting at `pos`; returns (rows, position after the final ';')."""
    tok = TOKEN["my" if my else "pg"]
    rows, row = [], None
    while True:
        m = tok.match(text, pos)
        if not m:
            raise ValueError(f"cannot read the data at offset {pos}: {text[pos:pos + 80]!r}")
        pos = m.end()
        if m.group("p"):
            p = m.group("p")
            if p == "(":
                row = []
            elif p == ")":
                rows.append(tuple(row))
                row = None
            elif p == ";":
                return rows, pos
        elif row is None:
            raise ValueError(f"value outside a row at offset {m.start()}")
        elif m.group("s") is not None:
            row.append(unquote(m.group("s"), my))
        elif m.group("n"):
            row.append(None)
        else:
            x = m.group("x")
            row.append(float(x) if any(c in x for c in ".eE") else int(x))


def same(a, b) -> bool:
    if a is None or b is None:
        return a is None and b is None
    if isinstance(a, float) or isinstance(b, float):
        if isinstance(a, str) or isinstance(b, str):
            return False
        return struct.pack("<d", float(a)) == struct.pack("<d", float(b))
    return type(a) is type(b) and a == b


def statements_of(text: str, start: int, end: int) -> list[str]:
    """Non-comment statements between two offsets (DDL parts: one statement ends with ';' at a line end)."""
    out, buf = [], []
    for line in text[start:end].splitlines():
        if not buf and (not line.strip() or line.startswith("--")):
            continue
        buf.append(line)
        if line.rstrip().endswith(";"):
            out.append("\n".join(buf).rstrip().rstrip(";"))
            buf = []
    return out


def check_file(path: Path, base: Path) -> list[str]:
    dialect = dialect_of(path)
    my = dialect != "postgresql"
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8", newline="") as fh:
        text = fh.read()
    marks = {m.group(1): m.start() for m in re.finditer(r"^-- @section (\w+)$", text, re.M)}
    order = ["session", "drop", "tables", "contract", "data", "indexes", "foreign_keys"]
    if list(marks) != order:
        return [f"sections {list(marks)} instead of {order}"]
    bounds = {s: (text.index("\n", marks[s]) + 1, marks[order[i + 1]] if i + 1 < len(order) else len(text))
              for i, s in enumerate(order)}
    errs = []
    exp = expected_ddl(dialect)
    for s in ("session", "tables", "contract", "indexes", "foreign_keys"):
        got = [x for x in statements_of(text, *bounds[s])
               if not re.match(r"(SET SESSION|SET standard_conforming_strings|SET client_min_messages|BEGIN|COMMIT)\b",
                               x)]
        if got != exp[s]:
            n = next((i for i, (a, b) in enumerate(zip(got, exp[s])) if a != b), min(len(got), len(exp[s])))
            errs.append(f"{s}: {len(got)} statements, {len(exp[s])} expected; first difference at #{n}: "
                        f"{(got[n] if n < len(got) else None)!r:.120} vs {(exp[s][n] if n < len(exp[s]) else None)!r:.120}")
    tables = [re.match(r"CREATE TABLE (\w+) \(", s).group(1) for s in exp["tables"]]
    dropped = [t for st in statements_of(text, *bounds["drop"])
               for t in re.match(r"DROP TABLE IF EXISTS (.*?)( CASCADE)?$", st).group(1).split(", ")]
    if sorted(dropped) != sorted(tables):
        errs.append(f"drop: {len(dropped)} tables named, {len(tables)} expected")
    contract = {re.match(r"INSERT INTO (\w+) ", s).group(1) for s in exp["contract"]}
    # data, compared with the base
    conn = sqlite3.connect(f"file:{base}?mode=ro", uri=True)
    data_start, data_end = bounds["data"]
    seen: dict[str, int] = {}
    cursor = {}
    pos = data_start
    for m in INSERT.finditer(text, data_start, data_end):
        if m.start() < pos:
            continue
        t, cols = m.group(1), m.group(2).split(", ")
        if t in contract:
            errs.append(f"data: contract table {t} must not be in the data")
            break
        if t not in cursor:
            info = conn.execute(f'PRAGMA table_info("{t}")').fetchall()
            if [r[1] for r in info] != cols:
                errs.append(f"data: {t}: columns {cols} differ from the base")
                break
            pk = [r[1] for r in sorted((r for r in info if r[5]), key=lambda r: r[5])] or cols
            cursor[t] = conn.execute(f'SELECT * FROM "{t}" ORDER BY {", ".join(chr(34) + c + chr(34) for c in pk)}')
            seen[t] = 0
        try:
            rows, pos = parse_rows(text, m.end(), my)
        except ValueError as ex:
            errs.append(f"data: {t}: {ex}")
            return errs
        for r in rows:
            b = cursor[t].fetchone()
            seen[t] += 1
            if b is None or len(b) != len(r) or not all(same(x, y) for x, y in zip(r, b)):
                errs.append(f"data: {t} row {seen[t]}: file {r!r:.160} vs base {b!r:.160}")
                return errs
    for t in tables:
        if t in contract:
            continue
        n = conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
        if seen.get(t, 0) != n:
            errs.append(f"data: {t}: {seen.get(t, 0)} rows in the file, {n} in the base")
    conn.close()
    return errs


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("files", nargs="+", type=Path)
    ap.add_argument("--base", type=Path, default=ROOT / "out/cmdb.sqlite")
    a = ap.parse_args(argv)
    rc = 0
    for f in a.files:
        errs = check_file(f, a.base)
        print(f"{f.name}: " + ("identical to the base (DDL as generated, every cell)" if not errs else
                               f"{len(errs)} DIFFERENCE(S)\n  " + "\n  ".join(errs[:10])))
        rc |= bool(errs)
    return rc


if __name__ == "__main__":
    sys.exit(main())
