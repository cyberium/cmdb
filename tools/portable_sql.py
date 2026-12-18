"""Static portability lint of cmdb SQL (D2, D47): types and expressions that do not mean the same thing in SQLite,
MariaDB / MySQL and PostgreSQL are refused.

    from portable_sql import lint_types, lint_expr
    lint_types(ddl_text)  -> [(line, token)]   column types outside the portable set
    lint_expr(sql_text)   -> [(line, token)]   non-portable expressions (CHECKs of the DDL, SQL blocks of GUIDE.md)

Portable types: INTEGER (32-bit), BIGINT, DOUBLE PRECISION (a double everywhere; REAL is float4 in PostgreSQL), TEXT
(LONGTEXT in MariaDB, D40), VARCHAR(n). Refused expressions, with the portable form:
  `1 << n` / `x >> n`   PostgreSQL shifts an int4 literal modulo 32 (wrong from bit 31): use the precomputed
                        `bit_value` / `legacy_value` columns of the meta tables and `(x & bit_value) <> 0`
  `x::type`, CAST(.. AS INTEGER | BIGINT | REAL | FLOAT | DOUBLE | SIGNED)   cast names differ: avoid casts
  `||`                  string concatenation is OR in MySQL by default: no portable form, avoid
  PRAGMA / pragma_*, IFNULL, IIF, GROUP_CONCAT, printf, INSTR, INSERT OR, REPLACE INTO, ON CONFLICT, ON DUPLICATE,
  AUTOINCREMENT / AUTO_INCREMENT, backquotes, LIMIT a, b   one dialect only
Found on the real servers (tools/server_check.py, D60):
  LIKE                  case-insensitive for ASCII in SQLite only: compare exactly
  length()              counts bytes in MariaDB (characters elsewhere)
  sqlite_master, information_schema, pg_catalog...   catalogue of one engine: use the contract tables meta_*
  CREATE TEMP           MariaDB knows only CREATE TEMPORARY
  DROP TABLE            commits the open transaction in MariaDB (DROP TEMPORARY TABLE is MariaDB / MySQL only):
                        a temporary table vanishes at the end of the session
Not lintable, written in GUIDE.md § 8 rule 7: test a bit with `(x & m) <> 0` only (MariaDB's & | ~ return UNSIGNED
64-bit values: -1 & -1 = 18446744073709551615); order a nullable column with `CASE WHEN c IS NULL THEN 0 ELSE 1 END, c`
(PostgreSQL sorts NULLs last).
A block that is meant for one dialect (SQLite maintenance) is marked `dialect=sqlite` in GUIDE.md and not linted.
Used by tools/cmdb.py ddl (DDL) and tools/spec.py --check (GUIDE.md).
"""
from __future__ import annotations

import re

TYPE = re.compile(r"^\s+\w+ ((?:[A-Z]+)(?: PRECISION)?(?:\(\d+\))?)(?:\s|,|$)")
PORTABLE_TYPES = re.compile(r"^(INTEGER|BIGINT|DOUBLE PRECISION|TEXT|VARCHAR\(\d+\))$")
NON_PORTABLE = [
    (re.compile(r"<<|>>"), "bit shift (use bit_value / legacy_value)"),
    (re.compile(r"::"), "PostgreSQL cast"),
    (re.compile(r"\bCAST\s*\([^()]*\bAS\s+(INTEGER|INT|BIGINT|REAL|FLOAT|DOUBLE|SIGNED|UNSIGNED)\b", re.I), "cast to a dialect type"),
    (re.compile(r"\|\|"), "|| (OR in MySQL)"),
    (re.compile(r"\bpragma", re.I), "PRAGMA (SQLite)"),
    (re.compile(r"\b(IFNULL|IIF|GROUP_CONCAT|printf|INSTR)\s*\(", re.I), "function of one dialect"),
    (re.compile(r"\bINSERT\s+OR\b|\bREPLACE\s+INTO\b|\bON\s+CONFLICT\b|\bON\s+DUPLICATE\b", re.I), "upsert of one dialect"),
    (re.compile(r"\bAUTO_?INCREMENT\b", re.I), "auto-increment"),
    (re.compile(r"`"), "backquote"),
    (re.compile(r"\bLIMIT\s+\d+\s*,", re.I), "LIMIT a, b (MySQL)"),
    (re.compile(r"\bLIKE\b", re.I), "LIKE (case-insensitive in SQLite only)"),
    (re.compile(r"\blength\s*\(", re.I), "length() (bytes in MariaDB)"),
    (re.compile(r"\b(sqlite_master|sqlite_schema|sqlite_temp_master|information_schema|pg_catalog|pg_class)\b", re.I),
     "catalogue of one engine (use the meta_* contract tables)"),
    (re.compile(r"\bCREATE\s+TEMP\s", re.I), "CREATE TEMP (MariaDB: CREATE TEMPORARY)"),
    (re.compile(r"\bDROP\s+TABLE\b", re.I), "DROP TABLE (commits the transaction in MariaDB)"),
]


def _strip_comments(text: str) -> str:
    """SQL text with -- comments and string literals blanked (same length, so line numbers hold)."""
    out = re.sub(r"'(?:[^']|'')*'", lambda m: "'" + " " * (len(m.group(0)) - 2) + "'", text)
    return re.sub(r"--[^\n]*", lambda m: " " * len(m.group(0)), out)


def lint_types(ddl: str) -> list[tuple[int, str]]:
    """Column types of CREATE TABLE bodies outside the portable set."""
    bad, inside = [], False
    for n, line in enumerate(ddl.splitlines(), 1):
        if line.startswith("CREATE TABLE"):
            inside = True
            continue
        if line.startswith(");"):
            inside = False
            continue
        code = _strip_comments(line)
        if not inside or re.match(r"\s+(PRIMARY|UNIQUE|FOREIGN|CHECK)\b", code):
            continue
        m = TYPE.match(code)
        if m and not PORTABLE_TYPES.match(m.group(1)):
            bad.append((n, m.group(1)))
    return bad


def lint_expr(sql: str, first_line: int = 1) -> list[tuple[int, str]]:
    """Non-portable expressions of a SQL text (comments and string literals ignored)."""
    code = _strip_comments(sql)
    bad = []
    for rx, why in NON_PORTABLE:
        for m in rx.finditer(code):
            bad.append((first_line + code.count("\n", 0, m.start()), f"{m.group(0).strip()} ({why})"))
    return sorted(bad)
