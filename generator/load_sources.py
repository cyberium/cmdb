#!/usr/bin/env python3
"""Stage 1 of the cmdb generator: the official CMaNGOS sources, read exactly as an installation puts them in MySQL.

For each expansion this reproduces InstallFullDB.sh (the world DB part, default options) from the pinned commits of the
DB repository and of the core, without MySQL, into SQLite databases of our own:

    out/sources/<exp>-world.sqlite   every table of the world DB, except spell_template
    out/sources/<exp>-spell.sqlite   spell_template (core sql/base/dbc: original_data/Spell.sql, then cmangos_fixes)
    out/sources/manifest.json        commits read, files applied in order with their SHA-256, statements executed,
                                     translated and ignored (with the reason), storage rules

The repositories are only read (git objects of the pinned commits: `git cat-file`), never checked out nor fetched.

MySQL semantics reproduced (the old caches of cmangos-review/outils/integration/loaddb.py did not):
  - the whole install order, sessions included (user variables, sql_mode and temporary tables live for one file);
  - value conversion on write as MySQL does it: integers rounded and range-checked, FLOAT columns kept in 32 bits,
    strings checked against their length, NOT NULL and AUTO_INCREMENT, strict mode in update files (server default),
    non-strict in the dumps (they set SQL_MODE='NO_AUTO_VALUE_ON_ZERO');
  - BIGINT UNSIGNED values above 2^63 - 1 are stored bit for bit: two's complement in the SQLite INTEGER (v - 2^64);
  - expressions: && || ! <=> XOR DIV, decimal division, left-to-right SET of a single-table UPDATE, UPDATE / DELETE
    with joins, ORDER BY / LIMIT, case-insensitive string comparison (utf8_general_ci) during the load;
  - DDL: column order (FIRST / AFTER), MODIFY / CHANGE with value conversion, keys and unique keys.

Run: python3 -I generator/load_sources.py [--exp vtw] [--collation en_US.UTF-8|C] [--jobs 3]
"""
from __future__ import annotations

import argparse
import functools
import gzip
import hashlib
import json
import locale
import math
import os
import re
import sqlite3
import struct
import subprocess
import sys
import time
import unicodedata
from dataclasses import dataclass, field
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal, localcontext
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import sources as src  # noqa: E402

OUT = src.SOURCES_DIR
NAME = src.NAME

# Pinned commits: the snapshot the old caches and the prototype were built from (origin/master, 13-14/12/2026).
SNAPSHOT = src.SNAPSHOT      # single table of the snapshot commits (tools/sources.py)
# Repositories: the local workspace (cmangos-review, read-only) or cmdb-owned clones in out/repos/ (tools/sources.py).
REPO_DIR = src.REPO
OFFICIAL_REPO = src.OFFICIAL_REPO
OWN_REPOS = src.OWN_REPOS
repo_path = src.repo_path

# Server default sql_mode assumed for the files that do not set it (MariaDB >= 10.2.4 and MySQL >= 5.7: strict).
SERVER_SQL_MODE = "STRICT_TRANS_TABLES,ERROR_FOR_DIVISION_BY_ZERO,NO_AUTO_CREATE_USER,NO_ENGINE_SUBSTITUTION"
# InstallFullDB.sh defaults: LOCALES=YES, AHBOT=NO, DEV_UPDATES=NO, PLAYERBOTS_DB=NO (world DB only here).
OPTIONS = {"LOCALES": "YES", "AHBOT": "NO", "DEV_UPDATES": "NO", "PLAYERBOTS_DB": "NO"}
SPELL_TABLES = {"spell_template"}        # stored in <exp>-spell.sqlite (attached as schema `spell` during the load)

# MySQL -> SQLite translations (the "rewrites" counted per file in the manifest use these names).
TRANSLATIONS = {
    "fast path": "a big INSERT of literal rows (dumps) is parsed by SQLite, its decimal literals through __n() (correct "
                 "rounding), then its rows are checked against the column types and converted as MySQL stores them",
    "exact path": "every other statement is parsed into a tree and re-emitted for SQLite, values converted in Python",
    "operators": "&& || ! -> AND OR NOT, <=> -> IS, XOR / DIV / MOD / ^ / << >> -> functions with MySQL semantics",
    "decimal division": "/ between exact values: DECIMAL quotient with the scale of the dividend + 4, rounded half up",
    "double division": "/ with an approximate operand: double, NULL on division by zero",
    "UPDATE SET left to right": "a later assignment of a single-table UPDATE sees the new value of an earlier one",
    "UPDATE with several tables": "joins / derived tables: rows and values computed first, then updated by rowid",
    "UPDATE ORDER BY/LIMIT, DELETE ORDER BY/LIMIT": "rowid IN (SELECT ... ORDER BY ... LIMIT ...)",
    "DELETE with several tables": "rowids of each target computed first, then deleted",
    "OR of equalities as IN": "(a = 1 AND b = 'x') OR ... -> (a, b) IN (VALUES ...): same rows, keeps the index",
    "INSERT ... SELECT, CREATE TABLE ... SELECT": "rows fetched, converted to the column types, inserted",
    "INSERT IGNORE, REPLACE, ON DUPLICATE KEY UPDATE": "INSERT OR IGNORE, INSERT OR REPLACE, UPSERT",
    "table rebuilt (ALTER)": "ADD/CHANGE/MODIFY/DROP COLUMN, keys: new table in MySQL column order, values converted",
    "LIKE default escape \\": "LIKE ... ESCAPE '\\' (MySQL's default escape character)",
    "functions": "IF -> iif, GREATEST/LEAST -> max/min, CONCAT, CONCAT_WS, CAST AS SIGNED/UNSIGNED, LENGTH (bytes)... "
                 "as Python functions with MySQL semantics",
    "user variables": "@v values bound per session (file); SET @v := ..., @v := inside queries",
    "collation": "text columns compared with utf8_general_ci (case and accents, trailing spaces) during the load",
}

STORAGE_RULES = {
    "bigint_unsigned": "BIGINT UNSIGNED values above 2^63-1 are stored bit for bit as the SQLite INTEGER v - 2^64 "
                       "(two's complement); read them back with v & 0xFFFFFFFFFFFFFFFF (or v + 2^64 when v < 0)",
    "float": "FLOAT columns hold their 32-bit value (the double nearest to the float32 MySQL stores)",
    "double": "DOUBLE columns hold their 64-bit value",
    "decimal": "DECIMAL(M,D) values are rounded to D decimals (half away from zero) and stored as REAL",
    "char": "CHAR(N) values are stored without trailing spaces (what MySQL returns)",
    "types": "the declared SQLite type of each column is its MySQL type (affinity follows), defaults are MySQL's",
    "collation": "string comparisons ran case- and accent-insensitive (utf8_general_ci) during the load; "
                 "the output databases use SQLite's default BINARY collation",
}


# ----------------------------------------------------------------------------------------------------------------------
# Git objects (read only)
# ----------------------------------------------------------------------------------------------------------------------

class Repo:
    """Read-only access to the objects of one commit: `git ls-tree` and a `git cat-file --batch` pipe."""

    def __init__(self, path: Path, ref: str):
        self.path = path
        self.commit = self._git("rev-parse", "--verify", f"{ref}^{{commit}}").strip()
        head = subprocess.run(["git", "-C", str(path), "rev-parse", "--verify", "-q", "HEAD"], capture_output=True,
                              text=True)
        self.head = head.stdout.strip()   # informative only (a bare clone fetched by commit has no HEAD)
        self._cat = None

    def _git(self, *args: str) -> str:
        return subprocess.run(["git", "-C", str(self.path), *args], capture_output=True, check=True,
                              text=True).stdout

    def ls(self, directory: str) -> list[tuple[str, str]]:
        """[(path, blob)] of the files directly in `directory` (no recursion), git order."""
        out = []
        for line in self._git("ls-tree", f"{self.commit}:{directory}").splitlines():
            meta, name = line.split("\t", 1)
            _, kind, blob = meta.split()
            if kind == "blob":
                out.append((f"{directory}/{name}", blob))
        return out

    def blob(self, path: str) -> str | None:
        r = subprocess.run(["git", "-C", str(self.path), "rev-parse", "--verify", "-q", f"{self.commit}:{path}"],
                           capture_output=True, text=True)
        return r.stdout.strip() or None

    def read(self, blob: str) -> bytes:
        if self._cat is None:
            self._cat = subprocess.Popen(["git", "-C", str(self.path), "cat-file", "--batch"],
                                         stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self._cat.stdin.write(blob.encode() + b"\n")
        self._cat.stdin.flush()
        header = self._cat.stdout.readline().split()
        if len(header) < 3 or header[1] != b"blob":
            raise RuntimeError(f"{self.path}: cannot read {blob}: {header}")
        size = int(header[2])
        data = self._cat.stdout.read(size)
        self._cat.stdout.read(1)
        return data

    def close(self):
        if self._cat is not None:
            self._cat.stdin.close()
            self._cat.wait()
            self._cat = None


# ----------------------------------------------------------------------------------------------------------------------
# Shell glob order (bash sorts pathname expansions with strcoll in the installer's locale)
# ----------------------------------------------------------------------------------------------------------------------

def glob_sorted(paths: list, collation: str, key=lambda p: p) -> list:
    if collation == "C":
        return sorted(paths, key=lambda p: key(p).encode())
    previous = locale.setlocale(locale.LC_COLLATE)
    try:
        locale.setlocale(locale.LC_COLLATE, collation)
        return sorted(paths, key=lambda p: locale.strxfrm(key(p)))
    finally:
        locale.setlocale(locale.LC_COLLATE, previous)


def version_key(name: str):
    """GNU `sort -V` for the names of Updates/ (digit runs compared as numbers)."""
    return [(0, int(p), "") if p.isdigit() else (1, 0, p) for p in re.findall(r"\d+|\D+", name)]


# ----------------------------------------------------------------------------------------------------------------------
# Statement splitting (what the mysql client sends to the server)
# ----------------------------------------------------------------------------------------------------------------------

# The body of one statement: strings, quoted identifiers and comments are skipped whole. Possessive and without a
# catch-all, so that it never backtracks: it stops on the delimiter, at the end, or on an unterminated quote.
RE_STMT = re.compile(rb"""(?:[^;'"`#/\-]++|'(?:[^'\\]++|\\[\s\S]|'')*+'|"(?:[^"\\]++|\\[\s\S]|"")*+"|`[^`]*+`"""
                     rb"""|--(?=[ \t\r\n])[^\n]*+|--(?=\Z)|\#[^\n]*+|/\*(?![!+]|M!)[\s\S]*?\*/|[-/#])*+""")
RE_DELIMITER = re.compile(rb"(?im)^\s*DELIMITER\s")


def split_statements(data: bytes):
    """Yield (statement bytes, 1-based line) for each statement, comments still inside, delimiter dropped."""
    if data.startswith(b"\xef\xbb\xbf"):
        data = data[3:]
    if RE_DELIMITER.search(data):
        raise NotImplementedError("DELIMITER is not supported")
    pos, line, n = 0, 1, len(data)
    while pos < n:
        end = RE_STMT.match(data, pos).end()
        if end < n and data[end] != 0x3B:
            raise SQLSyntaxError(f"unterminated quote or comment at line {line + data.count(b'\n', pos, end)}")
        stmt = data[pos:end]
        if stmt.strip():
            lead = len(stmt) - len(stmt.lstrip())
            yield stmt, line + data.count(b"\n", pos, pos + lead)
        line += data.count(b"\n", pos, end + 1)
        pos = end + 1


# ----------------------------------------------------------------------------------------------------------------------
# Tokenizer (MySQL lexical rules)
# ----------------------------------------------------------------------------------------------------------------------

RE_TOKEN = re.compile(r"""
    (?P<ws>\s+)
  | (?P<lc>(?:--(?=[ \t\r\n]|\Z)|\#)[^\n]*)
  | (?P<xo>/\*(?:!|M!)\d*)
  | (?P<bc>/\*[\s\S]*?\*/)
  | (?P<xc>\*/)
  | (?P<str>(?:_\w+\s*|[nN](?='))?'(?:[^'\\]|\\[\s\S]|'')*')
  | (?P<dstr>"(?:[^"\\]|\\[\s\S]|"")*")
  | (?P<ident>`(?:[^`]|``)*`)
  | (?P<hex>[xX]'[0-9a-fA-F]*'|0x[0-9a-fA-F]+\b)
  | (?P<bits>[bB]'[01]*'|0b[01]+\b)
  | (?P<num>(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?(?![\w$]))
  | (?P<sysvar>@@(?:(?:global|session|local)\.)?[\w$.]+)
  | (?P<var>@(?:[\w$.]+|'(?:[^'\\]|\\[\s\S]|'')*'|`(?:[^`]|``)*`))
  | (?P<word>[A-Za-z_$\d][\w$]*)
  | (?P<op><=>|>=|<=|<>|!=|:=|&&|\|\||<<|>>|[-+*/%=<>!~^&|(),.;?{}])
""", re.X)

ESCAPES = {"0": "\x00", "b": "\x08", "n": "\n", "r": "\r", "t": "\t", "Z": "\x1a", "%": "\\%", "_": "\\_"}
RE_ESC = re.compile(r"\\([\s\S])")


def unescape(body: str, quote: str) -> str:
    if "\\" in body:
        body = RE_ESC.sub(lambda m: ESCAPES.get(m.group(1), m.group(1)), body)
    # after the escapes: '' (or "") inside the literal is one quote (a \' already became ')
    return body.replace(quote + quote, quote) if quote + quote in body else body


@dataclass(slots=True)
class Tok:
    kind: str      # word ident str num hex bits var sysvar op
    text: str      # source text (word: as written; op: the operator)
    value: object = None   # str: decoded text; ident: name; num: text; var: name (upper); hex: bytes

    @property
    def up(self) -> str:
        return self.text.upper() if self.kind == "word" else ""


class SQLSyntaxError(Exception):
    pass


def tokenize(text: str) -> list[Tok]:
    """Tokens of one statement; comments dropped, executable comments (/*! ... */) inlined, adjacent strings joined."""
    out: list[Tok] = []
    pos, n, in_exec = 0, len(text), 0
    while pos < n:
        m = RE_TOKEN.match(text, pos)
        if not m:
            raise SQLSyntaxError(f"cannot tokenize near {text[pos:pos + 40]!r}")
        pos = m.end()
        kind = m.lastgroup
        t = m.group(kind)
        if kind in ("ws", "lc", "bc"):
            continue
        if kind == "xo":
            in_exec += 1
            continue
        if kind == "xc":
            if not in_exec:
                raise SQLSyntaxError("unbalanced */")
            in_exec -= 1
            continue
        if kind == "str":
            q = t.index("'")
            tok = Tok("str", t, unescape(t[q + 1:-1], "'"))
            if out and out[-1].kind == "str":         # 'a' 'b' is 'ab'
                out[-1].value += tok.value
                continue
            out.append(tok)
        elif kind == "dstr":                           # default sql_mode: "..." is a string
            tok = Tok("str", t, unescape(t[1:-1], '"'))
            if out and out[-1].kind == "str":
                out[-1].value += tok.value
                continue
            out.append(tok)
        elif kind == "ident":
            out.append(Tok("ident", t, t[1:-1].replace("``", "`")))
        elif kind == "hex":
            h = t[2:-1] if t[0] in "xX" else t[2:]
            out.append(Tok("hex", t, bytes.fromhex(h if len(h) % 2 == 0 else "0" + h)))
        elif kind == "bits":
            b = t[2:-1] if t[0] in "bB" else t[2:]
            out.append(Tok("num", t, str(int(b or "0", 2))))
        elif kind == "num":
            out.append(Tok("num", t, t))
        elif kind == "var":
            name = t[1:]
            if name[0] in "'`":
                name = unescape(name[1:-1], name[0])
            out.append(Tok("var", t, name.upper()))
        elif kind == "sysvar":
            name = t[2:].lower()
            for p in ("global.", "session.", "local."):
                if name.startswith(p):
                    name = name[len(p):]
            out.append(Tok("sysvar", t, name))
        elif kind == "word":
            if text[m.start()].isdigit() and t.isdigit():
                out.append(Tok("num", t, t))
            else:
                out.append(Tok("word", t, t))
        else:
            out.append(Tok("op", t, t))
    if in_exec:
        raise SQLSyntaxError("unterminated /*! comment")
    return out


# ----------------------------------------------------------------------------------------------------------------------
# MySQL values: types and conversion on write
# ----------------------------------------------------------------------------------------------------------------------

class MySQLError(Exception):
    """An error MySQL raises (the statement has no effect; InstallFullDB.sh would stop)."""


NO_DEFAULT = object()
INT_BITS = {"tinyint": 8, "smallint": 16, "mediumint": 24, "int": 32, "integer": 32, "bigint": 64,
            "bool": 8, "boolean": 8}
TEXT_BYTES = {"tinytext": 255, "text": 65535, "mediumtext": 16777215, "longtext": 4294967295,
              "tinyblob": 255, "blob": 65535, "mediumblob": 16777215, "longblob": 4294967295}
FLOAT32 = struct.Struct("<f")
FLT_MAX = 3.4028234663852886e38
U64 = 1 << 64
RE_NUM_PREFIX = re.compile(r"\s*([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)")


class Big(str):
    """A numeric literal too large for a SQLite INTEGER, carried as text until a column type decides."""


def to_decimal(v) -> Decimal:
    if isinstance(v, float):
        return Decimal(repr(v)) if math.isfinite(v) else Decimal(0)
    return Decimal(v)


def round_half_away(d: Decimal, places: int = 0) -> Decimal:
    return d.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


@functools.lru_cache(maxsize=1 << 16)
def ci_key(s: str) -> str:
    """utf8_general_ci weight string: accents and case folded, trailing spaces ignored (PAD SPACE)."""
    out = []
    for c in s.rstrip(" "):
        if ord(c) < 128:
            out.append(c.upper())
            continue
        d = unicodedata.normalize("NFD", c)[0]
        u = d.upper()
        out.append(u if len(u) == 1 else d)
    return "".join(out)


@dataclass
class Column:
    name: str
    base: str                     # MySQL type name, lower case (int, varchar, float, decimal...)
    unsigned: bool = False
    length: int | None = None     # char/varchar/binary/varbinary/bit length
    precision: int | None = None  # decimal M, float(M,D) M
    scale: int | None = None      # decimal D, float(M,D) D
    members: tuple = ()           # enum / set
    nullable: bool = True
    default: object = NO_DEFAULT  # already converted
    auto_inc: bool = False
    charset: str = "utf8mb3"
    binary: bool = False          # binary collation (_bin, BINARY attribute, binary types)
    comment: str = ""
    extra: str = ""               # ON UPDATE CURRENT_TIMESTAMP...
    display: str = ""             # MySQL column type as declared (for _mysql_columns)

    @property
    def kind(self) -> str:
        b = self.base
        if b in INT_BITS:
            return "int"
        if b in ("float", "double", "real", "double precision"):
            return "float" if b == "float" and not (self.precision and self.precision > 24 and self.scale is None) \
                else "double"
        if b in ("decimal", "numeric", "dec", "fixed"):
            return "decimal"
        if b in ("char", "varchar"):
            return "string"
        if b in TEXT_BYTES and not b.endswith("blob"):
            return "text"
        if b in ("binary", "varbinary") or b.endswith("blob"):
            return "blob"
        if b in ("enum", "set", "bit", "json"):
            return b
        return "temporal"         # date, datetime, timestamp, time, year

    def sqlite_type(self) -> str:
        k = self.kind
        b = self.base
        if k == "int":
            return b + (" unsigned" if self.unsigned else "")
        if k in ("float", "double"):
            t = b + (" unsigned" if self.unsigned else "")
            return t + (f"({self.precision},{self.scale})" if self.scale is not None else "")
        if k == "decimal":
            return f"decimal{' unsigned' if self.unsigned else ''}({self.precision},{self.scale})"
        if b in ("char", "varchar", "binary", "varbinary", "bit"):
            return f"{b}({self.length})"
        if k in ("enum", "set"):
            return f"{b} text"
        return b

    def implicit_default(self):
        k = self.kind
        if k in ("int", "float", "double", "decimal", "bit"):
            return 0
        if k == "enum":
            return self.members[0] if self.members else ""
        if k == "temporal":
            return {"date": "0000-00-00", "time": "00:00:00", "year": 0}.get(self.base, "0000-00-00 00:00:00")
        return ""

    def int_range(self) -> tuple[int, int]:
        bits = self.length if self.base == "bit" else INT_BITS[self.base]
        if self.unsigned or self.base == "bit":
            return 0, (1 << bits) - 1
        return -(1 << (bits - 1)), (1 << (bits - 1)) - 1


class Conv:
    """Value conversion on write, as MySQL does it for one column; counts the adjustments of non-strict mode."""

    def __init__(self):
        self.adjusted: dict[str, int] = {}
        self.examples: list[dict] = []     # a few adjustments of each kind, with where they happened
        self.origin = ""

    def adjust(self, what: str, strict: bool, msg: str):
        if strict:
            raise MySQLError(msg)
        self.count(what, msg)

    def count(self, what: str, msg: str):
        n = self.adjusted.get(what, 0)
        self.adjusted[what] = n + 1
        if sum(1 for x in self.examples if x["kind"] == what and x["at"].split(":")[0] == self.origin.split(":")[0]) < 3:
            self.examples.append({"kind": what, "at": self.origin, "detail": msg[:200]})

    def number(self, col: Column, v, strict: bool):
        """str/bytes -> int or Decimal or float, like MySQL's string to number conversion."""
        if isinstance(v, bytes):
            if col.kind in ("int", "bit", "decimal", "float", "double"):   # hex literal in numeric context
                return int.from_bytes(v, "big") if v else 0
            v = v.decode("utf-8", "replace")
        if isinstance(v, Big):
            return int(v) if re.fullmatch(r"[-+]?\d+", v) else Decimal(v)
        m = RE_NUM_PREFIX.match(v)
        if not m:
            self.adjust("string to number", strict, f"Incorrect {col.base} value: '{v[:40]}' for column '{col.name}'")
            return 0
        if v[m.end():].strip():
            self.adjust("string to number", strict, f"Data truncated for column '{col.name}' ('{v[:40]}')")
        t = m.group(1)
        if re.fullmatch(r"[-+]?\d+", t):
            return int(t)
        return Decimal(t)

    def __call__(self, col: Column, v, strict: bool, u64: bool = False, null_default: bool = False):
        """The value stored for v. null_default: NULL in a NOT NULL column becomes the implicit default
        (multi-row INSERT, UPDATE, INSERT IGNORE in non-strict mode); otherwise it is an error."""
        if v is None:
            if col.nullable:
                return None
            if null_default and not strict:
                self.count("NULL to implicit default", f"column '{col.name}'")
                return self(col, col.implicit_default(), strict)
            raise MySQLError(f"Column '{col.name}' cannot be null")
        k = col.kind
        if k in ("int", "bit"):
            if isinstance(v, bool):
                v = int(v)
            if isinstance(v, (str, bytes)):
                v = self.number(col, v, strict)
            if isinstance(v, float):
                if not math.isfinite(v):
                    self.adjust("out of range", strict, f"Out of range value for column '{col.name}'")
                    v = 0.0
                v = to_decimal(v)
            if isinstance(v, Decimal):
                v = int(round_half_away(v))
            if u64 and v < 0:
                v += U64
            lo, hi = col.int_range()
            if v < lo or v > hi:
                self.adjust("out of range", strict, f"Out of range value for column '{col.name}' ({v})")
                v = lo if v < lo else hi
            if col.base == "bigint" and col.unsigned and v >= 1 << 63:
                v -= U64                                    # stored bit for bit (two's complement)
            return v
        if k in ("float", "double", "decimal"):
            if isinstance(v, bool):
                v = int(v)
            if isinstance(v, (str, bytes)):
                v = self.number(col, v, strict)
            if u64 and isinstance(v, int) and v < 0:
                v += U64
            if k == "decimal":
                d = round_half_away(to_decimal(v), col.scale or 0)
                if col.precision is not None and abs(d) >= Decimal(10) ** (col.precision - (col.scale or 0)):
                    self.adjust("out of range", strict, f"Out of range value for column '{col.name}' ({d})")
                    lim = Decimal(10) ** (col.precision - (col.scale or 0)) - Decimal(1).scaleb(-(col.scale or 0))
                    d = lim if d > 0 else -lim
                f = float(d)
            elif col.scale is not None:
                # FLOAT(M,D) / DOUBLE(M,D), MySQL Field_real::truncate: the double is rounded with rint (half to
                # even, 2.5 -> 2), not like a DECIMAL, then clamped to 10^(M-D) - 10^-D.
                f = float(v)
                if math.isfinite(f):
                    p10 = 10.0 ** col.scale
                    fl = math.floor(f)
                    f = fl + round((f - fl) * p10) / p10
                if col.precision is not None:
                    lim = 10.0 ** (col.precision - col.scale) - 1.0 / 10.0 ** col.scale
                    if abs(f) > lim:
                        self.adjust("out of range", strict, f"Out of range value for column '{col.name}' ({f})")
                        f = math.copysign(lim, f)
            else:
                f = float(v)
            if col.unsigned and f < 0:
                self.adjust("out of range", strict, f"Out of range value for column '{col.name}' ({f})")
                f = 0.0
            if k == "float":
                if not math.isfinite(f) or abs(f) > FLT_MAX:
                    self.adjust("out of range", strict, f"Out of range value for column '{col.name}' ({f})")
                    f = math.copysign(FLT_MAX, f) if not math.isnan(f) else 0.0
                f = FLOAT32.unpack(FLOAT32.pack(f))[0]
            elif not math.isfinite(f):
                self.adjust("out of range", strict, f"Out of range value for column '{col.name}' ({f})")
                f = 0.0
            return f
        # strings and the rest
        if isinstance(v, bytes):
            v = v.decode("utf-8", "replace")
        elif isinstance(v, bool):
            v = str(int(v))
        elif isinstance(v, float):
            v = repr(v) if v != int(v) or abs(v) >= 1e15 else str(int(v))
        elif not isinstance(v, str):
            v = str(v)
        if k == "enum":
            if isinstance(v, str) and v.isdigit() and v not in col.members:
                i = int(v)
                if 1 <= i <= len(col.members):
                    return col.members[i - 1]
            for m in col.members:
                if ci_key(m) == ci_key(v):
                    return m
            self.adjust("enum", strict, f"Data truncated for column '{col.name}' (enum '{v[:40]}')")
            return ""
        if k in ("string", "text", "blob"):
            if col.charset == "latin1" and k != "blob":
                try:
                    v.encode("cp1252")
                except UnicodeEncodeError:
                    self.adjust("charset", strict, f"Incorrect string value for column '{col.name}' (latin1)")
                    v = v.encode("cp1252", "replace").decode("cp1252")
            elif col.charset in ("utf8", "utf8mb3") and k != "blob" and any(ord(c) > 0xFFFF for c in v):
                self.adjust("charset", strict, f"Incorrect string value for column '{col.name}' (utf8mb3)")
                v = "".join(c if ord(c) <= 0xFFFF else "?" for c in v)
            if k == "string" or col.base in ("binary", "varbinary"):
                if len(v) > col.length:
                    self.adjust("string too long", strict, f"Data too long for column '{col.name}'")
                    v = v[:col.length]
                if col.base == "char":
                    v = v.rstrip(" ")
            else:
                limit = TEXT_BYTES[col.base]
                size = len(v.encode("cp1252", "replace")) if col.charset == "latin1" else len(v.encode())
                if size > limit:
                    self.adjust("string too long", strict, f"Data too long for column '{col.name}'")
                    v = v.encode()[:limit].decode("utf-8", "ignore")
        return v


# ----------------------------------------------------------------------------------------------------------------------
# Schema model
# ----------------------------------------------------------------------------------------------------------------------

@dataclass
class Table:
    name: str
    columns: list[Column]
    pk: list[str] = field(default_factory=list)
    uniques: dict[str, list[str]] = field(default_factory=dict)   # key name -> columns
    indexes: dict[str, list[str]] = field(default_factory=dict)
    engine: str = "InnoDB"
    charset: str = "utf8mb3"
    comment: str = ""
    auto_inc: int = 1             # next AUTO_INCREMENT value
    schema: str = "main"          # main, spell, temp
    version: int = 0              # bumped on every physical change (caches)

    def col(self, name: str) -> Column | None:
        n = name.lower()
        for c in self.columns:
            if c.name.lower() == n:
                return c
        return None

    def col_index(self, name: str) -> int:
        n = name.lower()
        for i, c in enumerate(self.columns):
            if c.name.lower() == n:
                return i
        return -1

    @property
    def qname(self) -> str:
        return f'"{self.schema}"."{self.name}"'

    @property
    def autoinc_col(self) -> Column | None:
        for c in self.columns:
            if c.auto_inc:
                return c
        return None


def sql_literal(v) -> str:
    if v is None:
        return "NULL"
    if isinstance(v, (int, float)):
        return repr(v)
    return "'" + str(v).replace("'", "''") + "'"


def q(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


# ----------------------------------------------------------------------------------------------------------------------
# Parser (the MySQL statements the CMaNGOS files use) -> small AST of tuples
# ----------------------------------------------------------------------------------------------------------------------

COMPARE = {"=", "<=>", ">=", ">", "<=", "<", "<>", "!="}
JOIN_WORDS = {"JOIN", "INNER", "CROSS", "LEFT", "RIGHT", "STRAIGHT_JOIN", "NATURAL", "OUTER"}
CLAUSE_END = {"FROM", "WHERE", "GROUP", "HAVING", "ORDER", "LIMIT", "UNION", "ON", "USING", "SET", "INTO", "FOR",
              "LOCK", "WINDOW", "PROCEDURE", "VALUES", "VALUE", "SELECT", "DUPLICATE"} | JOIN_WORDS


class Parser:
    def __init__(self, toks: list[Tok]):
        self.t = toks
        self.i = 0
        self.tables: set[str] = set()      # every table name referenced (lower case)
        # upper-case word or operator of each token ("" for the others), "" past the end
        self.ups = [t.text.upper() if t.kind == "word" else (t.text if t.kind == "op" else "") for t in toks]
        self.ups += ["", ""]

    # -- token helpers
    def peek(self, k: int = 0) -> Tok | None:
        j = self.i + k
        return self.t[j] if j < len(self.t) else None

    def up(self, k: int = 0) -> str:
        j = self.i + k
        return self.ups[j] if j < len(self.ups) else ""

    def accept(self, *words: str) -> str | None:
        u = self.ups[self.i]
        if u and u in words:
            self.i += 1
            return u
        return None

    def expect(self, *words: str) -> str:
        r = self.accept(*words)
        if r is None:
            t = self.peek()
            raise SQLSyntaxError(f"expected {'/'.join(words)} near {t.text if t else 'end'!r}")
        return r

    def at_end(self) -> bool:
        return self.i >= len(self.t) or (self.up() == ";" and self.i == len(self.t) - 1)

    def ident(self) -> str:
        t = self.peek()
        if t is None or t.kind not in ("ident", "word"):
            raise SQLSyntaxError(f"identifier expected near {t.text if t else 'end'!r}")
        self.i += 1
        return t.value if t.kind == "ident" else t.text

    def table_name(self) -> str:
        name = self.ident()
        if self.up() == "." and self.peek(1) is not None and self.peek(1).kind in ("ident", "word"):
            self.i += 1
            name = self.ident()                     # db.table -> table
        self.tables.add(name.lower())
        return name

    def alias(self) -> str | None:
        if self.accept("AS"):
            t = self.peek()
            self.i += 1
            return t.value if t.kind in ("ident", "str") else t.text
        t = self.peek()
        if t is not None and (t.kind == "ident" or (t.kind == "word" and t.up not in CLAUSE_END
                                                     and t.up not in ("USE", "FORCE", "IGNORE"))):
            self.i += 1
            return t.value if t.kind == "ident" else t.text
        return None

    def paren_list(self, fn):
        self.expect("(")
        out = [fn()]
        while self.accept(","):
            out.append(fn())
        self.expect(")")
        return out

    def skip_parens(self):
        """Skip a balanced (...) group, returns its tokens."""
        start = self.i
        self.expect("(")
        depth = 1
        while depth:
            t = self.peek()
            if t is None:
                raise SQLSyntaxError("unbalanced parentheses")
            self.i += 1
            if t.kind == "op" and t.text == "(":
                depth += 1
            elif t.kind == "op" and t.text == ")":
                depth -= 1
        return self.t[start:self.i]

    # -- expressions
    def expr(self):
        left = self.or_()
        if self.up() == ":=":
            self.i += 1
            if left[0] != "var":
                raise SQLSyntaxError(":= needs a user variable")
            return ("assign", left[1], self.expr())
        return left

    def or_(self):
        e = self.xor_()
        if self.up() not in ("OR", "||"):
            return e
        items = [e]
        while self.accept("OR", "||"):
            items.append(self.xor_())
        return ("bool", "OR", items)

    def xor_(self):
        e = self.and_()
        while self.accept("XOR"):
            e = ("xor", e, self.and_())
        return e

    def and_(self):
        e = self.not_()
        if self.up() not in ("AND", "&&"):
            return e
        items = [e]
        while self.accept("AND", "&&"):
            items.append(self.not_())
        return ("bool", "AND", items)

    def not_(self):
        if self.accept("NOT"):
            return ("not", self.not_())
        return self.pred()

    def pred(self):
        e = self.bitor()
        while True:
            u = self.up()
            if u in COMPARE:
                self.i += 1
                if self.up() in ("ANY", "ALL", "SOME"):
                    raise SQLSyntaxError("ANY/ALL subqueries are not supported")
                e = ("cmp", u, e, self.bitor())
                continue
            if u == "IS":
                self.i += 1
                neg = bool(self.accept("NOT"))
                what = self.expect("NULL", "TRUE", "FALSE", "UNKNOWN")
                e = ("is", e, neg, what)
                continue
            neg = False
            if u == "NOT" and self.up(1) in ("IN", "BETWEEN", "LIKE", "REGEXP", "RLIKE"):
                self.i += 1
                neg = True
                u = self.up()
            if u == "IN":
                self.i += 1
                self.expect("(")
                if self.up() == "SELECT":
                    sub = self.select()
                    self.expect(")")
                    e = ("in", e, neg, ("subq", sub))
                else:
                    items = [self.expr()]
                    while self.accept(","):
                        items.append(self.expr())
                    self.expect(")")
                    e = ("in", e, neg, items)
                continue
            if u == "BETWEEN":
                self.i += 1
                lo = self.bitor()
                self.expect("AND")
                e = ("between", e, neg, lo, self.bitor())
                continue
            if u == "LIKE":
                self.i += 1
                pat = self.bitor()
                esc = self.bitor() if self.accept("ESCAPE") else None
                e = ("like", e, neg, pat, esc)
                continue
            if u in ("REGEXP", "RLIKE"):
                self.i += 1
                e = ("regexp", e, neg, self.bitor())
                continue
            if neg:
                raise SQLSyntaxError("NOT in an unexpected place")
            return e

    def bitor(self):
        e = self.bitand()
        while self.up() == "|":
            self.i += 1
            e = ("bin", "|", e, self.bitand())
        return e

    def bitand(self):
        e = self.shift()
        while self.up() == "&":
            self.i += 1
            e = ("bin", "&", e, self.shift())
        return e

    def shift(self):
        e = self.add()
        while self.up() in ("<<", ">>"):
            op = self.up()
            self.i += 1
            e = ("bin", op, e, self.add())
        return e

    def add(self):
        e = self.mul()
        while self.up() in ("+", "-"):
            op = self.up()
            self.i += 1
            e = ("bin", op, e, self.mul())
        return e

    def mul(self):
        e = self.bitxor()
        while self.up() in ("*", "/", "%", "DIV", "MOD"):
            op = self.up()
            self.i += 1
            e = ("bin", "%" if op == "MOD" else op, e, self.bitxor())
        return e

    def bitxor(self):
        e = self.unary()
        while self.up() == "^":
            self.i += 1
            e = ("bin", "^", e, self.unary())
        return e

    def unary(self):
        u = self.up()
        if u in ("-", "+", "~", "!"):
            self.i += 1
            operand = self.unary()
            if u == "+":
                return operand
            if u == "-" and operand[0] == "num":
                t = operand[1]
                return ("num", t[1:] if t.startswith("-") else "-" + t)
            return ("unary", "NOT" if u == "!" else u, operand)
        if u == "BINARY" and self.up(1) != "(":
            self.i += 1
            return ("collate", self.unary(), "binary")
        e = self.primary()
        if self.accept("COLLATE"):
            e = ("collate", e, self.ident().lower())
        return e

    def primary(self):
        t = self.peek()
        if t is None:
            raise SQLSyntaxError("unexpected end of statement")
        k = t.kind
        if k == "num":
            self.i += 1
            return ("num", t.value)
        if k == "str":
            self.i += 1
            return ("str", t.value)
        if k == "hex":
            self.i += 1
            return ("hex", t.value)
        if k == "var":
            self.i += 1
            return ("var", t.value)
        if k == "sysvar":
            self.i += 1
            return ("sysvar", t.value)
        if k == "op" and t.text == "(":
            if self.up(1) == "SELECT":
                self.i += 1
                sub = self.select()
                self.expect(")")
                return ("subq", sub)
            self.i += 1
            items = [self.expr()]
            while self.accept(","):
                items.append(self.expr())
            self.expect(")")
            return ("paren", items[0]) if len(items) == 1 else ("row", items)
        if k == "word":
            u = t.up
            if u == "NULL":
                self.i += 1
                return ("null",)
            if u in ("TRUE", "FALSE"):
                self.i += 1
                return ("num", "1" if u == "TRUE" else "0")
            if u == "EXISTS":
                self.i += 1
                self.expect("(")
                sub = self.select()
                self.expect(")")
                return ("exists", sub)
            if u == "CASE":
                self.i += 1
                base = None if self.up() == "WHEN" else self.expr()
                whens = []
                while self.accept("WHEN"):
                    w = self.expr()
                    self.expect("THEN")
                    whens.append((w, self.expr()))
                other = self.expr() if self.accept("ELSE") else None
                self.expect("END")
                return ("case", base, whens, other)
            if u in ("CAST", "CONVERT") and self.up(1) == "(":
                self.i += 2
                e = self.expr()
                if u == "CONVERT" and self.accept("USING"):
                    self.ident()
                    self.expect(")")
                    return e
                if u == "CAST":
                    self.expect("AS")
                else:
                    self.expect(",")
                typ = self.cast_type()
                self.expect(")")
                return ("cast", e, typ)
            if u == "DEFAULT":
                self.i += 1
                if self.up() == "(":
                    self.i += 1
                    c = self.ident()
                    self.expect(")")
                    return ("defaultof", c)
                return ("default",)
            if u == "VALUES" and self.up(1) == "(":
                self.i += 2
                c = self.ident()
                self.expect(")")
                return ("values", c)
            if u == "INTERVAL":
                raise SQLSyntaxError("INTERVAL is not supported")
        if k in ("word", "ident"):
            if self.up(1) == "(" and k == "word":
                return self.func()
            parts = [self.ident()]
            while self.up() == "." and self.peek(1) is not None:
                self.i += 1
                if self.up() == "*":
                    self.i += 1
                    return ("star", parts[-1])
                parts.append(self.ident())
            return ("col", parts[-2] if len(parts) >= 2 else None, parts[-1])
        if k == "op" and t.text == "*":
            self.i += 1
            return ("star", None)
        raise SQLSyntaxError(f"unexpected {t.text!r}")

    def cast_type(self):
        name = self.ident().upper()
        args = None
        if self.up() == "(":
            args = [x.text for x in self.skip_parens()[1:-1] if x.text != ","]
        if name in ("SIGNED", "UNSIGNED"):
            self.accept("INTEGER", "INT")
        if name in ("CHAR", "VARCHAR", "NCHAR", "BINARY") and self.accept("CHARACTER", "CHARSET"):
            self.accept("SET")
            self.ident()
        return (name, args)

    def func(self):
        name = self.ident().upper()
        self.expect("(")
        args, distinct, extra = [], False, {}
        if name == "TRIM":
            spec = self.accept("BOTH", "LEADING", "TRAILING")
            first = None if self.up() == "FROM" else self.expr()
            if self.accept("FROM"):
                args = [self.expr(), first]
            else:
                args = [first]
            extra["spec"] = spec or "BOTH"
            self.expect(")")
            return ("func", name, args, False, extra)
        if name in ("SUBSTRING", "SUBSTR", "MID"):
            args = [self.expr()]
            if self.accept("FROM", ","):
                args.append(self.expr())
                if self.accept("FOR", ","):
                    args.append(self.expr())
            self.expect(")")
            return ("func", "SUBSTRING", args, False, extra)
        if name == "POSITION":
            sub = self.bitor()
            self.expect("IN")
            s = self.expr()
            self.expect(")")
            return ("func", "LOCATE", [sub, s], False, extra)
        if self.up() == ")":
            self.i += 1
            return ("func", name, [], False, extra)
        if self.accept("DISTINCT"):
            distinct = True
        if self.up() == "*" and self.up(1) == ")":
            self.i += 2
            return ("func", name, [("star", None)], distinct, extra)
        args = [self.expr()]
        while self.accept(","):
            args.append(self.expr())
        if name == "GROUP_CONCAT":
            if self.accept("ORDER"):
                self.expect("BY")
                extra["order"] = self.order_list()
            if self.accept("SEPARATOR"):
                extra["sep"] = self.primary()
        self.expect(")")
        return ("func", name, args, distinct, extra)

    def order_list(self):
        out = []
        while True:
            e = self.expr()
            d = self.accept("ASC", "DESC") or "ASC"
            out.append((e, d))
            if not self.accept(","):
                return out

    # -- SELECT
    def select(self):
        if self.up() == "(":
            self.i += 1
            s = self.select()
            self.expect(")")
        else:
            s = self.select_core()
        unions = []
        while self.accept("UNION"):
            mode = self.accept("ALL", "DISTINCT") or "DISTINCT"
            if self.up() == "(":
                self.i += 1
                u = self.select()
                self.expect(")")
            else:
                u = self.select_core()
            unions.append((mode, u))
        if unions:
            s = dict(s, unions=unions)
            if self.accept("ORDER"):
                self.expect("BY")
                s["uorder"] = self.order_list()
            if self.accept("LIMIT"):
                s["ulimit"] = self.limit()
        return s

    def select_core(self):
        self.expect("SELECT")
        s = {"distinct": False, "items": [], "from": None, "where": None, "group": None, "having": None,
             "order": None, "limit": None}
        while True:
            u = self.up()
            if u in ("DISTINCT", "DISTINCTROW"):
                s["distinct"] = True
            elif u in ("ALL", "HIGH_PRIORITY", "STRAIGHT_JOIN", "SQL_SMALL_RESULT", "SQL_BIG_RESULT",
                       "SQL_BUFFER_RESULT", "SQL_NO_CACHE", "SQL_CACHE", "SQL_CALC_FOUND_ROWS"):
                pass
            else:
                break
            self.i += 1
        while True:
            e = self.expr()
            alias = None
            if e[0] != "star":
                alias = self.alias()
            s["items"].append((e, alias))
            if not self.accept(","):
                break
        if self.accept("FROM"):
            if self.accept("DUAL") is None:
                s["from"] = self.table_refs()
        if self.accept("WHERE"):
            s["where"] = self.expr()
        if self.accept("GROUP"):
            self.expect("BY")
            s["group"] = self.order_list()
            if self.accept("WITH"):
                raise SQLSyntaxError("WITH ROLLUP is not supported")
        if self.accept("HAVING"):
            s["having"] = self.expr()
        if self.accept("ORDER"):
            self.expect("BY")
            s["order"] = self.order_list()
        if self.accept("LIMIT"):
            s["limit"] = self.limit()
        if self.accept("FOR"):
            self.expect("UPDATE")
        return s

    def limit(self):
        a = self.primary()
        if self.accept(","):
            return (self.primary(), a)          # LIMIT offset, count -> (count, offset)
        if self.accept("OFFSET"):
            return (a, self.primary())
        return (a, None)

    def table_refs(self):
        left = self.table_factor()
        while True:
            u = self.up()
            if u == ",":
                self.i += 1
                left = ("join", "CROSS", left, self.table_factor(), None, None)
                continue
            kind = None
            if u in ("JOIN", "INNER", "CROSS", "STRAIGHT_JOIN"):
                self.i += 1
                if u in ("INNER", "CROSS"):
                    self.expect("JOIN")
                kind = "INNER"
            elif u in ("LEFT", "RIGHT"):
                self.i += 1
                self.accept("OUTER")
                self.expect("JOIN")
                kind = u
            elif u == "NATURAL":
                raise SQLSyntaxError("NATURAL JOIN is not supported")
            if kind is None:
                return left
            right = self.table_factor()
            on = using = None
            if self.accept("ON"):
                on = self.expr()
            elif self.accept("USING"):
                using = self.paren_list(self.ident)
            left = ("join", kind, left, right, on, using)

    def table_factor(self):
        if self.up() == "(":
            if self.up(1) == "SELECT" or self.up(1) == "(":
                self.i += 1
                sub = self.select()
                self.expect(")")
                return ("derived", sub, self.alias())
            self.i += 1
            r = self.table_refs()
            self.expect(")")
            return r
        name = self.table_name()
        alias = self.alias()
        while self.up() in ("USE", "FORCE", "IGNORE") and self.up(1) in ("INDEX", "KEY"):
            self.i += 2
            if self.accept("FOR"):
                self.accept("JOIN", "ORDER", "GROUP")
                self.accept("BY")
            self.skip_parens()
        return ("table", name, alias)

    # -- column definitions (CREATE TABLE, ALTER TABLE)
    def column_type(self) -> Column:
        base = self.ident().lower()
        if base == "double" and self.up() == "PRECISION":
            self.i += 1
        if base in ("national",):
            base = self.ident().lower()
        if base == "character" and self.up() == "VARYING":
            self.i += 1
            base = "varchar"
        base = {"integer": "int", "character": "char", "numeric": "decimal", "dec": "decimal", "fixed": "decimal",
                "bool": "tinyint", "boolean": "tinyint", "real": "double", "nchar": "char", "nvarchar": "varchar",
                "int1": "tinyint", "int2": "smallint", "int3": "mediumint", "int4": "int", "int8": "bigint",
                "middleint": "mediumint", "float4": "float", "float8": "double", "long": "mediumtext"}.get(base, base)
        col = Column("", base, charset=None)
        if self.up() == "(":
            toks = self.skip_parens()[1:-1]
            vals = [x for x in toks if not (x.kind == "op" and x.text == ",")]
            if base in ("enum", "set"):
                col.members = tuple(x.value for x in vals)
            elif base in ("decimal", "float", "double"):
                col.precision = int(vals[0].value)
                col.scale = int(vals[1].value) if len(vals) > 1 else (0 if base == "decimal" else None)
            elif base in ("char", "varchar", "binary", "varbinary", "bit"):
                col.length = int(vals[0].value)
            # integer display widths, text(n), timestamp(n): no effect on values
        if base == "decimal" and col.precision is None:
            col.precision, col.scale = 10, 0
        if base == "float" and col.precision is not None and col.scale is None:
            if col.precision > 24:
                col.base = base = "double"
            col.precision = None
        if base in ("char", "binary", "bit") and col.length is None:
            col.length = 1
        if base in ("binary", "varbinary") or base.endswith("blob"):
            col.binary = True
            col.charset = "binary"
        while True:
            u = self.up()
            if u == "UNSIGNED":
                col.unsigned = True
            elif u in ("SIGNED", "ZEROFILL"):
                col.unsigned = col.unsigned or u == "ZEROFILL"
            elif u == "BINARY":
                col.binary = True
            elif u in ("CHARACTER", "CHARSET"):
                self.i += 1
                if u == "CHARACTER":
                    self.expect("SET")
                col.charset = norm_charset(self.ident())
                continue
            elif u == "COLLATE":
                self.i += 1
                c = self.ident().lower()
                col.binary = col.binary or c.endswith("_bin") or c == "binary"
                continue
            else:
                break
            self.i += 1
        return col

    def column_def(self, name: str, conv: Conv) -> tuple[Column, list]:
        """Column definition after its name; returns (column, inline keys [(kind, name, cols)])."""
        col = self.column_type()
        col.name = name
        keys = []
        default_tok = None
        while not self.at_end() and self.up() not in (",", ")", "AFTER", "FIRST"):
            u = self.up()
            if u == "NOT":
                self.i += 1
                self.expect("NULL")
                col.nullable = False
            elif u == "NULL":
                self.i += 1
            elif u == "DEFAULT":
                self.i += 1
                if self.up() == "(":
                    default_tok = ("expr", self.skip_parens())
                else:
                    e = self.unary()
                    default_tok = ("lit", e)
                    if self.up() == "(" and e[0] == "col":      # CURRENT_TIMESTAMP()
                        self.skip_parens()
            elif u == "AUTO_INCREMENT":
                self.i += 1
                col.auto_inc = True
            elif u == "PRIMARY":
                self.i += 1
                self.expect("KEY")
                keys.append(("PRIMARY", None, [name]))
            elif u == "UNIQUE":
                self.i += 1
                self.accept("KEY", "INDEX")
                keys.append(("UNIQUE", name, [name]))
            elif u == "KEY":
                self.i += 1
                keys.append(("PRIMARY", None, [name]))
            elif u == "COMMENT":
                self.i += 1
                col.comment = self.peek().value
                self.i += 1
            elif u in ("COLLATE",):
                self.i += 1
                c = self.ident().lower()
                col.binary = col.binary or c.endswith("_bin")
            elif u in ("CHARACTER", "CHARSET"):
                self.i += 1
                if u == "CHARACTER":
                    self.expect("SET")
                col.charset = norm_charset(self.ident())
            elif u == "ON":
                self.i += 1
                self.expect("UPDATE")
                self.ident()
                if self.up() == "(":
                    self.skip_parens()
                col.extra = "on update CURRENT_TIMESTAMP"
            elif u in ("COLUMN_FORMAT", "STORAGE"):
                self.i += 2
            elif u in ("VISIBLE", "INVISIBLE"):
                self.i += 1
            else:
                raise SQLSyntaxError(f"unsupported column attribute {self.peek().text!r}")
        if col.auto_inc or any(k[0] == "PRIMARY" for k in keys):
            col.nullable = col.nullable and not any(k[0] == "PRIMARY" for k in keys)
        if default_tok is not None:
            kind, e = default_tok
            if kind == "lit":
                if e[0] == "null":
                    col.default = None
                elif e[0] == "col" and e[2].upper() in ("CURRENT_TIMESTAMP", "NOW", "LOCALTIMESTAMP"):
                    col.default = "CURRENT_TIMESTAMP"
                else:
                    v = literal_value(e)
                    col.default = conv(col, v, False) if not (col.kind == "temporal") else v
            else:
                raise SQLSyntaxError("expression defaults are not supported")
        elif col.nullable and not col.auto_inc:
            col.default = None                               # nullable without DEFAULT: DEFAULT NULL
        return col, keys


def norm_charset(cs: str) -> str:
    cs = cs.lower()
    return {"utf8": "utf8mb3", "utf8mb3": "utf8mb3"}.get(cs, cs)


def literal_value(e):
    """Python value of a literal node (num, str, hex, null, unary minus on a literal)."""
    k = e[0]
    if k == "null":
        return None
    if k == "str":
        return e[1]
    if k == "hex":
        return e[1]
    if k == "num":
        return num_value(e[1])
    if k == "paren":
        return literal_value(e[1])
    raise SQLSyntaxError(f"literal expected, got {k}")


def num_value(t: str):
    if re.fullmatch(r"[-+]?\d+", t):
        v = int(t)
        if v >= 1 << 63 or v < -(1 << 63):
            return Big(t)
        return v
    if "e" in t.lower():
        return float(t)
    return float(t) if len(t.replace("-", "").replace(".", "").lstrip("0")) <= 15 else Big(t)


def is_literal(e) -> bool:
    k = e[0]
    return k in ("num", "str", "hex", "null") or (k == "paren" and is_literal(e[1]))


# ----------------------------------------------------------------------------------------------------------------------
# Statements
# ----------------------------------------------------------------------------------------------------------------------

def parse_statement(toks: list[Tok], conv: Conv) -> tuple[dict, set[str]]:
    """Parse one statement; returns (statement dict, table names referenced)."""
    p = Parser(toks)
    st = _statement(p, conv)
    if not p.at_end():
        raise SQLSyntaxError(f"unexpected {p.peek().text!r} after the statement")
    return st, p.tables


def _statement(p: Parser, conv: Conv) -> dict:
    u = p.up()
    if u in ("INSERT", "REPLACE"):
        p.i += 1
        while p.accept("LOW_PRIORITY", "DELAYED", "HIGH_PRIORITY"):
            pass
        ignore = bool(p.accept("IGNORE"))
        p.accept("INTO")
        table = p.table_name()
        st = {"kind": "insert", "replace": u == "REPLACE", "ignore": ignore, "table": table, "cols": None,
              "rows": None, "select": None, "set": None, "dup": None}
        if p.up() == "(" and p.up(1) != "SELECT":
            st["cols"] = p.paren_list(p.ident)
        if p.accept("VALUES", "VALUE"):
            rows = []
            while True:
                p.expect("(")
                row = []
                if p.up() != ")":
                    row.append(p.expr())
                    while p.accept(","):
                        row.append(p.expr())
                p.expect(")")
                rows.append(row)
                if not p.accept(","):
                    break
            st["rows"] = rows
        elif p.accept("SET"):
            st["set"] = assignments(p)
        else:
            st["select"] = p.select()
        if p.accept("ON"):
            p.expect("DUPLICATE")
            p.expect("KEY")
            p.expect("UPDATE")
            st["dup"] = assignments(p)
        return st
    if u == "UPDATE":
        p.i += 1
        while p.accept("LOW_PRIORITY"):
            pass
        ignore = bool(p.accept("IGNORE"))
        refs = p.table_refs()
        p.expect("SET")
        st = {"kind": "update", "ignore": ignore, "refs": refs, "set": assignments(p), "where": None,
              "order": None, "limit": None}
        if p.accept("WHERE"):
            st["where"] = p.expr()
        if p.accept("ORDER"):
            p.expect("BY")
            st["order"] = p.order_list()
        if p.accept("LIMIT"):
            st["limit"] = p.limit()
        return st
    if u == "DELETE":
        p.i += 1
        while p.accept("LOW_PRIORITY", "QUICK"):
            pass
        ignore = bool(p.accept("IGNORE"))
        st = {"kind": "delete", "ignore": ignore, "targets": None, "refs": None, "where": None, "order": None,
              "limit": None}
        if p.accept("FROM"):
            name = p.table_name()
            if p.up() == "." and p.up(1) == "*":
                p.i += 2
            if p.accept("USING"):
                st["targets"] = [name]
                st["refs"] = p.table_refs()
            else:
                alias = p.alias() if p.up() not in ("WHERE", "ORDER", "LIMIT") else None
                st["refs"] = ("table", name, alias)
        else:
            targets = [p.ident()]
            if p.up() == "." and p.up(1) == "*":
                p.i += 2
            while p.accept(","):
                targets.append(p.ident())
                if p.up() == "." and p.up(1) == "*":
                    p.i += 2
            p.expect("FROM")
            st["targets"] = targets
            st["refs"] = p.table_refs()
        if p.accept("WHERE"):
            st["where"] = p.expr()
        if p.accept("ORDER"):
            p.expect("BY")
            st["order"] = p.order_list()
        if p.accept("LIMIT"):
            st["limit"] = p.limit()
        return st
    if u == "SELECT" or (u == "(" and p.up(1) == "SELECT"):
        return {"kind": "select", "select": p.select()}
    if u == "SET":
        p.i += 1
        return {"kind": "set", "items": set_items(p)}
    if u == "TRUNCATE":
        p.i += 1
        p.accept("TABLE")
        return {"kind": "truncate", "table": p.table_name()}
    if u == "CREATE":
        p.i += 1
        temp = bool(p.accept("TEMPORARY"))
        if p.accept("UNIQUE", "INDEX", "FULLTEXT", "SPATIAL"):
            unique = p.t[p.i - 1].up == "UNIQUE"
            if unique or p.t[p.i - 1].up in ("FULLTEXT", "SPATIAL"):
                p.expect("INDEX")
            name = p.ident()
            p.expect("ON")
            table = p.table_name()
            cols = p.paren_list(lambda: key_part(p))
            return {"kind": "create_index", "name": name, "table": table, "cols": cols, "unique": unique}
        p.expect("TABLE")
        if_not = False
        if p.accept("IF"):
            p.expect("NOT")
            p.expect("EXISTS")
            if_not = True
        table = p.table_name()
        st = {"kind": "create", "temp": temp, "if_not": if_not, "table": table, "like": None, "defs": None,
              "select": None, "options": {}}
        if p.accept("LIKE"):
            st["like"] = p.table_name()
            return st
        if p.up() == "(" and p.up(1) == "LIKE":
            p.i += 2
            st["like"] = p.table_name()
            p.expect(")")
            return st
        if p.up() == "(" and p.up(1) != "SELECT":
            st["defs"] = table_defs(p, conv)
        st["options"] = table_options(p)
        if p.accept("AS") or p.up() in ("SELECT", "("):
            p.accept("IGNORE", "REPLACE")
            st["select"] = p.select()
        return st
    if u == "DROP":
        p.i += 1
        temp = bool(p.accept("TEMPORARY"))
        if p.accept("INDEX"):
            name = p.ident()
            p.expect("ON")
            return {"kind": "drop_index", "name": name, "table": p.table_name()}
        p.expect("TABLE")
        if_exists = False
        if p.accept("IF"):
            p.expect("EXISTS")
            if_exists = True
        names = [p.table_name()]
        while p.accept(","):
            names.append(p.table_name())
        p.accept("RESTRICT", "CASCADE")
        return {"kind": "drop", "temp": temp, "if_exists": if_exists, "tables": names}
    if u == "ALTER":
        p.i += 1
        p.accept("IGNORE")
        p.expect("TABLE")
        table = p.table_name()
        return {"kind": "alter", "table": table, "specs": alter_specs(p, conv)}
    if u == "RENAME":
        p.i += 1
        p.expect("TABLE")
        pairs = []
        while True:
            a = p.table_name()
            p.expect("TO")
            pairs.append((a, p.table_name()))
            if not p.accept(","):
                break
        return {"kind": "rename", "pairs": pairs}
    if u in ("LOCK", "UNLOCK"):
        p.i = len(p.t)
        return {"kind": "noop", "reason": "LOCK/UNLOCK TABLES: one session, nothing to lock"}
    if u in ("OPTIMIZE", "ANALYZE", "REPAIR", "CHECK", "FLUSH"):
        p.i = len(p.t)
        return {"kind": "noop", "reason": f"{u} TABLE: no effect on the data"}
    if u in ("START", "BEGIN", "COMMIT"):
        p.i = len(p.t)
        return {"kind": "noop", "reason": "transaction control: every statement is committed"}
    raise SQLSyntaxError(f"unsupported statement {u!r}")


def assignments(p: Parser) -> list:
    out = []
    while True:
        t1 = p.ident()
        if p.up() == ".":
            p.i += 1
            col = (t1, p.ident())
        else:
            col = (None, t1)
        p.expect("=", ":=")
        out.append((col, p.expr()))
        if not p.accept(","):
            return out


def set_items(p: Parser) -> list:
    """SET items: ('var', NAME, expr) | ('sys', name, expr) | ('names', charset)."""
    out = []
    while True:
        t = p.peek()
        if t.kind == "var":
            p.i += 1
            p.expect("=", ":=")
            out.append(("var", t.value, p.expr()))
        elif t.kind == "sysvar":
            p.i += 1
            p.expect("=", ":=")
            out.append(("sys", t.value, p.expr()))
        else:
            u = p.up()
            if u in ("GLOBAL", "SESSION", "LOCAL", "PERSIST"):
                p.i += 1
                continue
            if u == "NAMES":
                p.i += 1
                cs = p.peek()
                p.i += 1
                if p.accept("COLLATE"):
                    p.i += 1
                out.append(("names", cs.value if cs.kind == "str" else cs.text))
            elif u in ("CHARACTER", "CHARSET"):
                p.i += 1
                if u == "CHARACTER":
                    p.expect("SET")
                cs = p.peek()
                p.i += 1
                out.append(("names", cs.value if cs.kind == "str" else cs.text))
            else:
                name = p.ident().lower()
                p.expect("=", ":=")
                if p.up() in ("ON", "OFF", "DEFAULT") and p.up(1) in ("", ",", ";"):
                    word = p.up()
                    p.i += 1
                    out.append(("sys", name, ("str", word)))
                else:
                    out.append(("sys", name, p.expr()))
        if not p.accept(","):
            return out


def key_part(p: Parser) -> str:
    name = p.ident()
    if p.up() == "(":
        p.skip_parens()                          # prefix length
    p.accept("ASC", "DESC")
    return name


def key_def(p: Parser) -> tuple | None:
    """PRIMARY KEY / UNIQUE / KEY / INDEX / FULLTEXT / CONSTRAINT / FOREIGN KEY / CHECK -> (kind, name, cols)."""
    if p.accept("CONSTRAINT"):
        if p.up() not in ("PRIMARY", "UNIQUE", "FOREIGN", "CHECK"):
            p.ident()
    u = p.up()
    if u == "PRIMARY":
        p.i += 1
        p.expect("KEY")
        if p.up() != "(":
            p.accept("USING") and p.ident()
            if p.up() != "(":
                p.ident()
        cols = p.paren_list(lambda: key_part(p))
        _key_tail(p)
        return ("PRIMARY", None, cols)
    if u in ("UNIQUE", "KEY", "INDEX", "FULLTEXT", "SPATIAL"):
        p.i += 1
        kind = "UNIQUE" if u == "UNIQUE" else ("FULLTEXT" if u in ("FULLTEXT", "SPATIAL") else "KEY")
        if u in ("UNIQUE", "FULLTEXT", "SPATIAL"):
            p.accept("KEY", "INDEX")
        name = None
        if p.up() != "(":
            if p.up() == "USING":
                p.i += 1
                p.ident()
            else:
                name = p.ident()
                if p.accept("USING"):
                    p.ident()
        cols = p.paren_list(lambda: key_part(p))
        _key_tail(p)
        return (kind, name, cols)
    if u in ("FOREIGN", "CHECK"):
        raise SQLSyntaxError(f"{u} constraints are not supported")
    return None


def _key_tail(p: Parser):
    while p.up() in ("USING", "COMMENT", "KEY_BLOCK_SIZE", "VISIBLE", "INVISIBLE"):
        u = p.up()
        p.i += 1
        if u in ("USING", "COMMENT"):
            p.i += 1
        elif u == "KEY_BLOCK_SIZE":
            p.accept("=")
            p.i += 1


def table_defs(p: Parser, conv: Conv) -> list:
    """( column defs and keys ) -> [('col', Column) | ('key', kind, name, cols)]."""
    p.expect("(")
    out = []
    while True:
        k = key_def(p)
        if k is not None:
            out.append(("key",) + k)
        else:
            name = p.ident()
            col, keys = p.column_def(name, conv)
            out.append(("col", col))
            for kk in keys:
                out.append(("key",) + kk)
        if not p.accept(","):
            break
    p.expect(")")
    return out


def table_options(p: Parser) -> dict:
    opts = {}
    while not p.at_end() and p.up() not in ("AS", "SELECT", "(", "IGNORE", "REPLACE"):
        u = p.up()
        if u == ",":
            p.i += 1
            continue
        p.i += 1
        if u == "DEFAULT":
            continue
        if u == "CHARACTER":
            p.expect("SET")
            u = "CHARSET"
        if u == "PARTITION":
            p.i = len(p.t)
            break
        p.accept("=")
        t = p.peek()
        p.i += 1
        opts[u] = t.value if t.kind in ("str", "ident") else t.text
    return opts


def alter_specs(p: Parser, conv: Conv) -> list:
    specs = []
    while not p.at_end():
        u = p.up()
        if u == "ADD":
            p.i += 1
            k = key_def(p)
            if k is not None:
                specs.append(("add_key",) + k)
            else:
                p.accept("COLUMN")
                if p.up() == "(":
                    p.i += 1
                    while True:
                        name = p.ident()
                        col, keys = p.column_def(name, conv)
                        specs.append(("add", col, None))
                        specs += [("add_key",) + kk for kk in keys]
                        if not p.accept(","):
                            break
                    p.expect(")")
                else:
                    name = p.ident()
                    col, keys = p.column_def(name, conv)
                    specs.append(("add", col, position(p)))
                    specs += [("add_key",) + kk for kk in keys]
        elif u in ("CHANGE", "MODIFY"):
            p.i += 1
            p.accept("COLUMN")
            old = p.ident()
            new = p.ident() if u == "CHANGE" else old
            col, keys = p.column_def(new, conv)
            specs.append(("change", old, col, position(p)))
            specs += [("add_key",) + kk for kk in keys]
        elif u == "DROP":
            p.i += 1
            if p.accept("PRIMARY"):
                p.expect("KEY")
                specs.append(("drop_pk",))
            elif p.accept("INDEX", "KEY"):
                specs.append(("drop_key", p.ident()))
            elif p.accept("FOREIGN"):
                p.expect("KEY")
                p.ident()
            else:
                p.accept("COLUMN")
                specs.append(("drop", p.ident()))
        elif u == "RENAME":
            p.i += 1
            if p.accept("COLUMN"):
                a = p.ident()
                p.expect("TO")
                specs.append(("rename_col", a, p.ident()))
            elif p.accept("INDEX", "KEY"):
                a = p.ident()
                p.expect("TO")
                specs.append(("rename_key", a, p.ident()))
            else:
                p.accept("TO", "AS")
                specs.append(("rename", p.table_name()))
        elif u == "ALTER":
            p.i += 1
            p.accept("COLUMN")
            name = p.ident()
            if p.accept("SET"):
                p.expect("DEFAULT")
                e = p.unary()
                specs.append(("set_default", name, literal_value(e)))
            else:
                p.expect("DROP")
                p.expect("DEFAULT")
                specs.append(("drop_default", name))
        elif u in ("DISABLE", "ENABLE"):
            p.i += 1
            p.expect("KEYS")
            specs.append(("keys_hint", u))
        elif u == "CONVERT":
            p.i += 1
            p.expect("TO")
            p.accept("CHARACTER")
            p.accept("SET", "CHARSET")
            cs = p.ident()
            if p.accept("COLLATE"):
                p.ident()
            specs.append(("convert", norm_charset(cs)))
        elif u == "ORDER":
            p.i += 1
            p.expect("BY")
            p.order_list()
            specs.append(("order_by",))
        elif u in ("FORCE",):
            p.i += 1
            specs.append(("option", {}))
        else:
            opts = {}
            while not p.at_end() and p.up() != ",":
                o = p.up()
                p.i += 1
                if o == "DEFAULT":
                    continue
                if o == "CHARACTER":
                    p.expect("SET")
                    o = "CHARSET"
                p.accept("=")
                t = p.peek()
                p.i += 1
                opts[o] = t.value if t.kind in ("str", "ident") else t.text
            specs.append(("option", opts))
        if not p.accept(","):
            break
    return specs


def position(p: Parser):
    if p.accept("FIRST"):
        return ("FIRST",)
    if p.accept("AFTER"):
        return ("AFTER", p.ident())
    return None


# ----------------------------------------------------------------------------------------------------------------------
# Emitter: AST -> SQLite SQL (+ parameters), with MySQL semantics
# ----------------------------------------------------------------------------------------------------------------------

NATIVE_FUNCS = {"COALESCE": "coalesce", "IFNULL": "ifnull", "NULLIF": "nullif", "ABS": "abs", "REPLACE": "replace",
                "INSTR": "instr", "CHAR_LENGTH": "length", "CHARACTER_LENGTH": "length", "COUNT": "count",
                "SUM": "sum", "AVG": "avg", "MIN": "min", "MAX": "max", "IF": "iif", "GREATEST": "max",
                "LEAST": "min", "SIGN": "sign"}
NONDETERMINISTIC = {"NOW", "CURRENT_TIMESTAMP", "SYSDATE", "UNIX_TIMESTAMP", "CURDATE", "CURRENT_DATE", "RAND",
                    "UUID", "LOCALTIMESTAMP", "UTC_TIMESTAMP"}


def adapt(v):
    """A Python value as a SQLite parameter."""
    if isinstance(v, Big):
        n = num_value(v) if not isinstance(num_value(v), Big) else None
        if n is not None:
            return n
        if re.fullmatch(r"-?\d+", v):
            i = int(v)
            if (1 << 63) <= i < U64:
                return i - U64                     # BIGINT UNSIGNED literal, bit for bit
        return float(v)
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, bool):
        return int(v)
    return v


class Emitter:
    def __init__(self, eng: "Engine", tags: dict):
        self.eng = eng
        self.params: list = []
        self.scopes: list[dict] = []        # alias (lower) -> Table | None
        self.subst_flags = 4                # flags of ('coerced', col, e) nodes (left-to-right SET)
        self.tags = tags

    def tag(self, name: str):
        self.tags[name] = self.tags.get(name, 0) + 1

    def param(self, v) -> str:
        self.params.append(adapt(v))
        return "?"

    # -- typing (for the decimal division of MySQL)
    def find_col(self, qual, name) -> Column | None:
        n = name.lower()
        for scope in reversed(self.scopes):
            if qual is not None:
                t = scope.get(qual.lower(), False)
                if t is False:
                    continue
                return t.col(name) if t is not None else None
            for t in scope.values():
                if t is not None:
                    c = t.col(n)
                    if c is not None:
                        return c
        return None

    def etype(self, e):
        """('exact', scale) | ('approx',) | ('str',) | ('null',) | ('unknown',)."""
        k = e[0]
        if k == "num":
            t = e[1].lstrip("-+")
            if "e" in t.lower():
                return ("approx",)
            return ("exact", len(t.split(".", 1)[1]) if "." in t else 0)
        if k == "str":
            return ("str",)
        if k == "hex":
            return ("exact", 0)
        if k == "null":
            return ("null",)
        if k == "paren":
            return self.etype(e[1])
        if k in ("col", "coerced"):
            c = e[1] if k == "coerced" else self.find_col(e[1], e[2])
            if c is None:
                return ("unknown",)
            ck = c.kind
            if ck in ("int", "bit"):
                return ("exact", 0)
            if ck == "decimal":
                return ("exact", c.scale or 0)
            if ck in ("float", "double"):
                return ("approx",)
            return ("str",)
        if k == "var":
            v = self.eng.sess.vars.get(e[1])
            if isinstance(v, int):
                return ("exact", 0)
            if isinstance(v, float):
                r = repr(v)
                return ("exact", len(r.split(".", 1)[1])) if "e" not in r and "." in r else ("approx",)
            if isinstance(v, Decimal):
                return ("exact", max(0, -v.as_tuple().exponent))
            return ("null",) if v is None else ("str",)
        if k == "bin":
            op = e[1]
            if op in ("|", "&", "^", "<<", ">>", "DIV"):
                return ("exact", 0)
            a, b = self.etype(e[2]), self.etype(e[3])
            if a[0] == "null" or b[0] == "null":
                return ("null",)
            if a[0] != "exact" or b[0] != "exact":
                return ("approx",) if "unknown" not in (a[0], b[0]) else ("unknown",)
            if op in ("+", "-", "%"):
                return ("exact", max(a[1], b[1]))
            if op == "*":
                return ("exact", min(30, a[1] + b[1]))
            if op == "/":
                return ("exact", min(30, a[1] + 4))
        if k == "unary":
            return ("exact", 0) if e[1] in ("~", "NOT") else self.etype(e[2])
        if k in ("cmp", "bool", "not", "is", "in", "between", "like", "regexp", "exists", "xor"):
            return ("exact", 0)
        if k == "cast":
            name = e[2][0]
            if name in ("SIGNED", "UNSIGNED"):
                return ("exact", 0)
            if name == "DECIMAL":
                return ("exact", int(e[2][1][1]) if e[2][1] and len(e[2][1]) > 1 else 0)
            if name in ("CHAR", "VARCHAR", "BINARY"):
                return ("str",)
            return ("approx",)
        if k == "func":
            name, args = e[1], e[2]
            if name in ("FLOOR", "CEIL", "CEILING", "COUNT", "LENGTH", "CHAR_LENGTH", "LOCATE", "INSTR",
                        "BIT_COUNT", "ASCII", "FIND_IN_SET"):
                return ("exact", 0)
            if name in ("ABS", "MIN", "MAX", "SUM") and args:
                return self.etype(args[0])
            if name == "ROUND":
                t = self.etype(args[0])
                d = int(args[1][1]) if len(args) > 1 and args[1][0] == "num" else 0
                return ("exact", max(0, d)) if t[0] == "exact" else t
            if name in ("IF", "IFNULL", "COALESCE", "GREATEST", "LEAST", "NULLIF"):
                branch = args[1:] if name == "IF" else args
                return combine_types([self.etype(a) for a in branch])
            if name in ("CONCAT", "CONCAT_WS", "LEFT", "RIGHT", "SUBSTRING", "REPLACE", "UPPER", "LOWER", "TRIM",
                        "LPAD", "RPAD", "REPEAT", "HEX", "GROUP_CONCAT"):
                return ("str",)
            return ("unknown",)
        if k == "case":
            return combine_types([self.etype(t) for _, t in e[2]] + ([self.etype(e[3])] if e[3] else []))
        return ("unknown",)

    def is_u64(self, e) -> bool:
        """MySQL evaluates this expression as BIGINT UNSIGNED (bit operations, BIGINT UNSIGNED columns)."""
        k = e[0]
        if k == "paren":
            return self.is_u64(e[1])
        if k == "bin" and e[1] in ("|", "&", "^", "<<", ">>"):
            return True
        if k == "unary" and e[1] == "~":
            return True
        if k in ("col", "coerced"):
            c = e[1] if k == "coerced" else self.find_col(e[1], e[2])
            return c is not None and c.base == "bigint" and c.unsigned
        if k == "num":
            return re.fullmatch(r"\d+", e[1]) is not None and int(e[1]) >= 1 << 63
        return False

    # -- expressions
    def expr(self, e) -> str:
        k = e[0]
        if k == "num":
            v = num_value(e[1])
            if isinstance(v, (Big, float)):          # SQLite's decimal parsing is not correctly rounded
                return self.param(v)
            return e[1] if not e[1].startswith("+") else e[1][1:]
        if k == "str":
            return sql_literal(e[1]) if "\x00" not in e[1] else self.param(e[1])
        if k == "hex":
            return str(int.from_bytes(e[1], "big")) if e[1] else "0"
        if k == "null":
            return "NULL"
        if k == "paren":
            return "(" + self.expr(e[1]) + ")"
        if k == "row":
            return "(" + ", ".join(self.expr(x) for x in e[1]) + ")"
        if k == "col":
            return (q(e[1]) + "." if e[1] else "") + q(e[2])
        if k == "star":
            return (q(e[1]) + ".*") if e[1] else "*"
        if k == "var":
            v = self.eng.sess.vars.get(e[1])
            if isinstance(v, int) and not isinstance(v, bool) and -(1 << 63) <= v < (1 << 63):
                return str(v) if v >= 0 else f"({v})"
            return self.param(v)
        if k == "sysvar":
            return self.param(self.eng.sess.sysvar(e[1]))
        if k == "assign":
            self.tag("user variable assigned in a query")
            return f"__setvar({self.param(e[1])}, {self.expr(e[2])})"
        if k == "bool":
            if e[1] == "OR" and len(e[2]) >= 16:
                sql = self.or_to_in(e[2])
                if sql is not None:
                    return sql
            parts = [self.expr(x) for x in e[2]]
            while len(parts) > 64:                  # balanced: SQLite limits the depth of an expression to 1000
                parts = ["(" + f" {e[1]} ".join(parts[i:i + 64]) + ")" for i in range(0, len(parts), 64)]
            return "(" + f" {e[1]} ".join(parts) + ")"
        if k == "xor":
            self.tag("XOR")
            return f"__xor({self.expr(e[1])}, {self.expr(e[2])})"
        if k == "not":
            return f"(NOT {self.expr(e[1])})"
        if k == "cmp":
            op = {"<=>": "IS", "!=": "<>"}.get(e[1], e[1])
            if e[1] == "<=>":
                self.tag("<=>")
            return f"({self.expr(e[2])} {op} {self.expr(e[3])})"
        if k == "is":
            return f"({self.expr(e[1])} IS {'NOT ' if e[2] else ''}{'NULL' if e[3] == 'UNKNOWN' else e[3]})"
        if k == "in":
            lhs = self.expr(e[1])
            if isinstance(e[3], tuple):
                rhs = "(" + self.select(e[3][1]) + ")"
            else:
                rhs = "(" + ", ".join(self.expr(x) for x in e[3]) + ")"
            return f"({lhs} {'NOT ' if e[2] else ''}IN {rhs})"
        if k == "between":
            return f"({self.expr(e[1])} {'NOT ' if e[2] else ''}BETWEEN {self.expr(e[3])} AND {self.expr(e[4])})"
        if k == "like":
            esc = self.expr(e[4]) if e[4] is not None else "'\\'"
            if e[4] is None:
                self.tag("LIKE default escape \\")
            return f"({self.expr(e[1])} {'NOT ' if e[2] else ''}LIKE {self.expr(e[3])} ESCAPE {esc})"
        if k == "regexp":
            self.tag("REGEXP")
            return f"({'NOT ' if e[2] else ''}__regexp({self.expr(e[3])}, {self.expr(e[1])}))"
        if k == "collate":
            return f"({self.expr(e[1])} COLLATE {'BINARY' if e[2] == 'binary' or e[2].endswith('_bin') else 'mysql_ci'})"
        if k == "unary":
            if e[1] == "NOT":
                return f"(NOT {self.expr(e[2])})"
            return f"({e[1]}{self.expr(e[2])})"
        if k == "bin":
            return self.binop(e)
        if k == "case":
            out = "CASE" + (" " + self.expr(e[1]) if e[1] is not None else "")
            for w, t in e[2]:
                out += f" WHEN {self.expr(w)} THEN {self.expr(t)}"
            if e[3] is not None:
                out += f" ELSE {self.expr(e[3])}"
            return out + " END"
        if k == "exists":
            return f"EXISTS ({self.select(e[1])})"
        if k == "subq":
            return f"({self.select(e[1])})"
        if k == "cast":
            return self.cast(e)
        if k == "func":
            return self.func(e)
        if k == "coerced":
            return self.coerced(e[1], e[2], getattr(self, "subst_flags", 4))
        if k == "values":
            self.tag("ON DUPLICATE KEY UPDATE VALUES()")
            return "excluded." + q(e[1])
        if k == "defaultof":
            raise SQLSyntaxError("DEFAULT(col) is not supported")
        if k == "default":
            raise SQLSyntaxError("DEFAULT in an expression is not supported")
        raise SQLSyntaxError(f"cannot emit {k}")

    def or_to_in(self, items: list) -> str | None:
        """(a = 1 AND b = 'x') OR (a = 2 AND b = 'y') OR ... -> (a, b) IN (VALUES ...): same result, and SQLite
        keeps using the index (it gives up the OR optimization past a few thousand terms)."""
        rows, cols, pairs = [], None, {}
        for it in items:
            while it[0] == "paren":
                it = it[1]
            conj = it[2] if it[0] == "bool" and it[1] == "AND" else [it]
            pairs = {}
            for c in conj:
                while c[0] == "paren":
                    c = c[1]
                if c[0] != "cmp" or c[1] != "=":
                    return None
                a, b = c[2], c[3]
                if a[0] != "col":
                    a, b = b, a
                if a[0] != "col" or not is_literal(b) or b[0] == "null":
                    return None
                key = ((a[1] or "").lower(), a[2].lower())
                if key in pairs:
                    return None
                pairs[key] = (a, b)
            k = tuple(sorted(pairs))
            if cols is None:
                cols = k
            elif k != cols:
                return None
            rows.append([pairs[x][1] for x in cols])
        self.tag("OR of equalities as IN")
        lhs = ", ".join(self.expr(pairs[x][0]) for x in cols)
        if len(cols) == 1:
            return f"({lhs} IN ({', '.join(self.expr(r[0]) for r in rows)}))"
        values = ", ".join("(" + ", ".join(self.expr(v) for v in r) + ")" for r in rows)
        return f"(({lhs}) IN (VALUES {values}))"

    def binop(self, e) -> str:
        op, a, b = e[1], e[2], e[3]
        if op == "/":
            ta, tb = self.etype(a), self.etype(b)
            if ta[0] == "exact" and tb[0] == "exact":
                self.tag("decimal division")
                return f"__div({self.expr(a)}, {self.expr(b)}, {ta[1]}, {tb[1]})"
            self.tag("double division" if "unknown" not in (ta[0], tb[0]) else "division of unknown type")
            return f"__fdiv({self.expr(a)}, {self.expr(b)})"
        if op == "DIV":
            self.tag("DIV")
            return f"__idiv({self.expr(a)}, {self.expr(b)})"
        if op == "%":
            self.tag("MOD")
            return f"__mod({self.expr(a)}, {self.expr(b)})"
        if op == "^":
            self.tag("bit XOR")
            return f"__bxor({self.expr(a)}, {self.expr(b)})"
        if op in ("<<", ">>"):
            self.tag("bit shift")
            return f"__shift({self.expr(a)}, {self.expr(b)}, {1 if op == '<<' else 0})"
        return f"({self.expr(a)} {op} {self.expr(b)})"

    def cast(self, e) -> str:
        name, args = e[2]
        x = self.expr(e[1])
        if name in ("SIGNED", "UNSIGNED", "INTEGER", "INT"):
            self.tag("CAST integer")
            return f"__cast_int({x}, {1 if name == 'UNSIGNED' else 0})"
        if name in ("CHAR", "VARCHAR", "NCHAR", "BINARY"):
            return f"CAST({x} AS TEXT)"
        if name == "DECIMAL":
            p_ = int(args[0]) if args else 10
            s_ = int(args[1]) if args and len(args) > 1 else 0
            return f"__cast_dec({x}, {p_}, {s_})"
        if name in ("DOUBLE", "FLOAT", "REAL"):
            return f"CAST({x} AS REAL)"
        return x

    def func(self, e) -> str:
        _, name, args, distinct, extra = e
        if name in NONDETERMINISTIC:
            self.tag(f"non-deterministic {name}()")
        if name == "GROUP_CONCAT":
            sep = self.expr(extra["sep"]) if "sep" in extra else "','"
            inner = ", ".join(self.expr(a) for a in args)
            if len(args) > 1:
                inner = f"__concat({inner})"
            order = ""
            if "order" in extra:
                order = " ORDER BY " + ", ".join(f"{self.expr(x)} {d}" for x, d in extra["order"])
            if distinct:
                return f"group_concat(DISTINCT {inner}{order})"
            return f"group_concat({inner}, {sep}{order})"
        if name == "ISNULL":
            return f"({self.expr(args[0])} IS NULL)"
        if name == "TRIM":
            s = self.expr(args[0])
            rem = self.expr(args[1]) if len(args) > 1 and args[1] is not None else "' '"
            return f"__f_TRIM({self.param(extra['spec'])}, {s}, {rem})"
        if name in ("BIT_AND", "BIT_OR", "BIT_XOR"):
            raise SQLSyntaxError(f"{name} is not supported")
        sql_args = ", ".join(self.expr(a) for a in args)
        if name in NATIVE_FUNCS:
            if name in ("IF", "GREATEST", "LEAST"):
                self.tag(f"{name}()")
            return f"{NATIVE_FUNCS[name]}({'DISTINCT ' if distinct else ''}{sql_args})"
        if name in PY_FUNCS:
            self.tag(f"{name}()")
            return f"__f_{name}({sql_args})"
        raise SQLSyntaxError(f"function {name}() is not supported")

    def coerced(self, col: Column, e, flags: int) -> str:
        """SQL for the value MySQL stores into col from expression e."""
        if self.is_u64(e):
            flags |= 2
        return f"__c({self.eng.col_id(col)}, {flags}, {self.expr(e)})"

    # -- SELECT
    def select(self, s: dict) -> str:
        self.scopes.append({})
        try:
            frm = ""
            if s["from"] is not None:
                frm = " FROM " + self.refs(s["from"])
            items = []
            for e, alias in s["items"]:
                x = self.expr(e)
                items.append(x + (f" AS {q(alias)}" if alias else ""))
            sql = "SELECT " + ("DISTINCT " if s["distinct"] else "") + ", ".join(items) + frm
            if s["where"] is not None:
                sql += " WHERE " + self.expr(s["where"])
            if s["group"]:
                sql += " GROUP BY " + ", ".join(self.expr(x) for x, _ in s["group"])
            if s["having"] is not None:
                sql += " HAVING " + self.expr(s["having"])
            if s["order"]:
                sql += " ORDER BY " + ", ".join(f"{self.expr(x)} {d}" for x, d in s["order"])
            if s["limit"]:
                sql += self.limit(s["limit"])
        finally:
            self.scopes.pop()
        for mode, u in s.get("unions", ()):
            sql += (" UNION ALL " if mode == "ALL" else " UNION ") + self.select(u)
        if s.get("uorder"):
            sql += " ORDER BY " + ", ".join(f"{self.expr(x)} {d}" for x, d in s["uorder"])
        if s.get("ulimit"):
            sql += self.limit(s["ulimit"])
        return sql

    def limit(self, lim) -> str:
        count, offset = lim
        return f" LIMIT {self.expr(count)}" + (f" OFFSET {self.expr(offset)}" if offset is not None else "")

    def refs(self, r) -> str:
        k = r[0]
        if k == "table":
            t = self.eng.table(r[1])
            alias = r[2] or r[1]
            self.scopes[-1][alias.lower()] = t
            return f"{t.qname} AS {q(alias)}"
        if k == "derived":
            sub = self.select(r[1])
            alias = r[2] or "derived"
            self.scopes[-1][alias.lower()] = None
            return f"({sub}) AS {q(alias)}"
        _, kind, left, right, on, using = r
        sql = self.refs(left)
        rs = self.refs(right)
        join = {"INNER": " JOIN ", "CROSS": " JOIN ", "LEFT": " LEFT JOIN ", "RIGHT": " RIGHT JOIN "}[kind]
        if kind == "CROSS" and on is None and using is None:
            join = " CROSS JOIN "
        sql += join + rs
        if on is not None:
            sql += " ON " + self.expr(on)
        elif using:
            sql += " USING (" + ", ".join(q(c) for c in using) + ")"
        return sql


def combine_types(types: list) -> tuple:
    ts = [t for t in types if t[0] != "null"]
    if not ts:
        return ("null",)
    if any(t[0] == "unknown" for t in ts):
        return ("unknown",)
    if any(t[0] == "str" for t in ts):
        return ("str",)
    if all(t[0] == "exact" for t in ts):
        return ("exact", max(t[1] for t in ts))
    return ("approx",)


# -- functions registered on the connection (MySQL semantics) ----------------------------------------------------------

def _num(v):
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return v
    if isinstance(v, bytes):
        v = v.decode("utf-8", "replace")
    m = RE_NUM_PREFIX.match(v)
    if not m:
        return 0
    t = m.group(1)
    return int(t) if re.fullmatch(r"[-+]?\d+", t) else float(t)


def _str(v):
    if v is None:
        return None
    if isinstance(v, float):
        return repr(v) if v != int(v) or abs(v) >= 1e15 else str(int(v))
    if isinstance(v, bytes):
        return v.decode("utf-8", "replace")
    return str(v)


DIG_PER_DEC1 = 9      # MySQL decimals are stored in words of 9 digits
DIV_PRECISION_INCREMENT = 4


def div_frac_digits(s1: int, s2: int, incr: int = DIV_PRECISION_INCREMENT) -> int:
    """Fraction digits MySQL computes for DECIMAL / DECIMAL (strings/decimal.cc, do_div_mod).

    The scale shown to the client is s1 + incr, but the value carried into a column or another
    expression keeps whole 9-digit words: 12/7.0 is 1.714285714, not 1.7143."""
    up = lambda n: -(-n // DIG_PER_DEC1)
    f1, f2 = up(s1) * DIG_PER_DEC1, up(s2) * DIG_PER_DEC1
    incr = max(0, incr - ((f1 - s1) + (f2 - s2)))
    return up(f1 + f2 + incr) * DIG_PER_DEC1


def f_div(a, b, s1, s2):
    a, b = _num(a), _num(b)
    if a is None or b is None or b == 0:
        return None
    with localcontext() as ctx:
        ctx.prec = 100
        qd = to_decimal(a) / to_decimal(b)
        # long division: the last word is truncated, not rounded
        qd = qd.quantize(Decimal(1).scaleb(-div_frac_digits(s1, s2)), rounding=ROUND_DOWN)
    return float(qd)


def f_fdiv(a, b):
    a, b = _num(a), _num(b)
    if a is None or b is None or b == 0:
        return None
    return float(a) / float(b)


def f_idiv(a, b):
    a, b = _num(a), _num(b)
    if a is None or b is None or b == 0:
        return None
    r = to_decimal(a) / to_decimal(b)
    return int(r)                                   # truncation toward zero


def f_mod(a, b):
    a, b = _num(a), _num(b)
    if a is None or b is None or b == 0:
        return None
    if isinstance(a, int) and isinstance(b, int):
        return int(math.fmod(a, b)) if abs(a) < 1 << 53 else a - b * int(a / b)
    return math.fmod(a, b)


def to_u64(v) -> int:
    v = int(_num(v) or 0)
    return v & (U64 - 1)


def from_u64(v: int) -> int:
    v &= U64 - 1
    return v - U64 if v >= 1 << 63 else v


def f_bxor(a, b):
    if a is None or b is None:
        return None
    return from_u64(to_u64(a) ^ to_u64(b))


def f_shift(a, n, left):
    if a is None or n is None:
        return None
    a, n = to_u64(a), int(_num(n))
    if n >= 64:
        return 0
    return from_u64(a << n if left else a >> n)


def f_xor(a, b):
    a, b = _num(a), _num(b)
    if a is None or b is None:
        return None
    return int(bool(a) != bool(b))


def f_cast_int(x, unsigned):
    if x is None:
        return None
    if isinstance(x, (str, bytes)):
        x = _str(x)
        m = re.match(r"\s*[-+]?\d+", x)
        v = int(m.group(0)) if m else 0
    elif isinstance(x, float):
        v = int(round_half_away(to_decimal(x)))
    else:
        v = x
    return from_u64(v) if unsigned else max(-(1 << 63), min((1 << 63) - 1, v))


def f_cast_dec(x, p, s):
    x = _num(x)
    if x is None:
        return None
    return float(round_half_away(to_decimal(x), s))


def f_concat(*a):
    if any(x is None for x in a):
        return None
    return "".join(_str(x) for x in a)


def f_concat_ws(sep, *a):
    if sep is None:
        return None
    return _str(sep).join(_str(x) for x in a if x is not None)


def f_regexp(pat, s):
    if pat is None or s is None:
        return None
    return int(re.search(_str(pat), _str(s), re.I) is not None)


def f_round(x, d=0):
    x = _num(x)
    if x is None or d is None:
        return None
    d = int(_num(d))
    if isinstance(x, int):
        return x if d >= 0 else int(round_half_away(Decimal(x).scaleb(d)).scaleb(-d))
    r = round_half_away(to_decimal(x), d) if d >= 0 else round_half_away(to_decimal(x).scaleb(d)).scaleb(-d)
    return float(r)


def f_trim(spec, s, rem):
    if s is None or rem is None:
        return None
    s, rem = _str(s), _str(rem)
    if not rem:
        return s
    if spec in ("BOTH", "LEADING"):
        while s.startswith(rem):
            s = s[len(rem):]
    if spec in ("BOTH", "TRAILING"):
        while s.endswith(rem):
            s = s[:-len(rem)]
    return s


def f_substring(s, pos, length=None):
    if s is None or pos is None:
        return None
    s, pos = _str(s), int(_num(pos))
    if pos == 0:
        return ""
    start = pos - 1 if pos > 0 else len(s) + pos
    if start < 0:
        return ""
    if length is None:
        return s[start:]
    n = int(_num(length))
    return s[start:start + n] if n > 0 else ""


def _nullsafe(fn):
    def g(*a):
        if any(x is None for x in a):
            return None
        return fn(*a)
    return g


PY_FUNCS = {
    "CONCAT": f_concat,
    "CONCAT_WS": f_concat_ws,
    "FLOOR": _nullsafe(lambda x: math.floor(_num(x))),
    "CEIL": _nullsafe(lambda x: math.ceil(_num(x))),
    "CEILING": _nullsafe(lambda x: math.ceil(_num(x))),
    "ROUND": f_round,
    "TRUNCATE": _nullsafe(lambda x, d: float(to_decimal(_num(x)).quantize(Decimal(1).scaleb(-int(_num(d))),
                                                                          rounding="ROUND_DOWN"))),
    "POW": _nullsafe(lambda a, b: math.pow(_num(a), _num(b))),
    "POWER": _nullsafe(lambda a, b: math.pow(_num(a), _num(b))),
    "SQRT": _nullsafe(lambda x: math.sqrt(_num(x)) if _num(x) >= 0 else None),
    "MOD": f_mod,
    "LEFT": _nullsafe(lambda s, n: _str(s)[:max(0, int(_num(n)))]),
    "RIGHT": _nullsafe(lambda s, n: _str(s)[-int(_num(n)):] if int(_num(n)) > 0 else ""),
    "SUBSTRING": f_substring,
    "LOCATE": _nullsafe(lambda sub, s, pos=1: _str(s).lower().find(_str(sub).lower(), int(_num(pos)) - 1) + 1),
    "LPAD": _nullsafe(lambda s, n, p: (_str(p) * int(_num(n)) + _str(s))[-int(_num(n)):] if len(_str(s)) < int(_num(n)) else _str(s)[:int(_num(n))]),
    "RPAD": _nullsafe(lambda s, n, p: (_str(s) + _str(p) * int(_num(n)))[:int(_num(n))]),
    "REPEAT": _nullsafe(lambda s, n: _str(s) * max(0, int(_num(n)))),
    "REVERSE": _nullsafe(lambda s: _str(s)[::-1]),
    "UPPER": _nullsafe(lambda s: _str(s).upper()),
    "UCASE": _nullsafe(lambda s: _str(s).upper()),
    "LOWER": _nullsafe(lambda s: _str(s).lower()),
    "LCASE": _nullsafe(lambda s: _str(s).lower()),
    "LTRIM": _nullsafe(lambda s: _str(s).lstrip(" ")),
    "RTRIM": _nullsafe(lambda s: _str(s).rstrip(" ")),
    "TRIM": f_trim,
    "HEX": _nullsafe(lambda x: format(to_u64(x), "X") if isinstance(x, (int, float)) else _str(x).encode().hex().upper()),
    "BIT_COUNT": _nullsafe(lambda x: bin(to_u64(x)).count("1")),
    "FIND_IN_SET": _nullsafe(lambda s, lst: (_str(lst).split(",").index(_str(s)) + 1) if _str(s) in _str(lst).split(",") else 0),
    "FIELD": lambda s, *a: next((i + 1 for i, x in enumerate(a) if s is not None and x is not None and ci_key(_str(x)) == ci_key(_str(s))), 0),
    "ELT": lambda n, *a: a[int(_num(n)) - 1] if n is not None and 1 <= int(_num(n)) <= len(a) else None,
    "ASCII": _nullsafe(lambda s: ord(_str(s)[0]) if _str(s) else 0),
    "SPACE": _nullsafe(lambda n: " " * max(0, int(_num(n)))),
    "LENGTH": _nullsafe(lambda s: len(_str(s).encode())),
    "OCTET_LENGTH": _nullsafe(lambda s: len(_str(s).encode())),
    "STRCMP": _nullsafe(lambda a, b: (ci_key(_str(a)) > ci_key(_str(b))) - (ci_key(_str(a)) < ci_key(_str(b)))),
    "DATABASE": lambda: "mangos",
    "SCHEMA": lambda: "mangos",
    "VERSION": lambda: "8.0.0-cmdb",
}



# ----------------------------------------------------------------------------------------------------------------------
# Engine: one MySQL server (world database) on SQLite
# ----------------------------------------------------------------------------------------------------------------------

DEFAULT_MARK = object()
BIG_MARK = "\x01BIG:"
LATIN1_GLOB = "*[^\x01-\xff]*"
ASTRAL_GLOB = "*[\U00010000-\U0010ffff]*"

RE_FAST_HEAD = re.compile(rb"(?:\s+|/\*(?![!+]|M!)[\s\S]*?\*/|--[ \t][^\n]*\n|\#[^\n]*\n)*"
                          rb"INSERT\s+INTO\s+`?(\w+)`?\s*(?:\(([^()]*)\))?\s*VALUES?\s*(?=\()", re.I)
RE_FAST_ROWS = re.compile(rb"""(?:\(\s*+(?:(?:'(?:[^'\\]++|\\[^0]|'')*+'|NULL|-?(?:\d++(?:\.\d*+)?|\.\d++)"""
                          rb"""(?:[eE][-+]?\d++)?)\s*+(?:,\s*+)?)*+\)\s*+(?:,\s*+)?)++""", re.I)
# Numeric literals of a fast-path INSERT, strings skipped: a non-integer goes through __n() (SQLite's own conversion
# of decimal text to double is not correctly rounded: about 1 value in 10 000 is one ulp off), an integer beyond
# 64 bits becomes a marker string converted on the exact path.
RE_FAST_NUM = re.compile(rb"""'(?:[^'\\]|\\[\s\S]|'')*'|(?<![\w.])(-?(?:\d+\.\d*|\.\d+)(?:[eE][-+]?\d+)?|-?\d+[eE][-+]?\d+)"""
                         rb"""(?![\w.])|(?<![\w.])(-?\d{19,})(?![\w.])""")
RE_BSL = re.compile(rb"\\([\s\S])")
BSL_MAP = {b"'": b"''", b"\\": b"\\", b'"': b'"', b"n": b"\n", b"r": b"\r", b"t": b"\t", b"Z": b"\x1a",
           b"b": b"\x08", b"%": b"\\%", b"_": b"\\_"}
FAST_MIN = 4096                   # statements shorter than this take the exact (parsed) path


class Session:
    """One mysql client connection: one file of InstallFullDB.sh (user variables, sql_mode, temporary tables)."""

    def __init__(self):
        self.vars: dict = {}
        self.sys: dict = {"sql_mode": SERVER_SQL_MODE, "character_set_client": "utf8mb4",
                          "character_set_results": "utf8mb4", "collation_connection": "utf8mb4_general_ci",
                          "time_zone": "SYSTEM", "unique_checks": 1, "foreign_key_checks": 1, "sql_notes": 1,
                          "sql_safe_updates": 0, "autocommit": 1}
        self.temp: dict[str, Table] = {}
        self.last_insert_id = 0

    def sysvar(self, name: str):
        return self.sys.get(name.lower())

    @property
    def mode(self) -> set:
        return {m.strip().upper() for m in str(self.sys.get("sql_mode") or "").split(",") if m.strip()}

    @property
    def strict(self) -> bool:
        m = self.mode
        return "STRICT_TRANS_TABLES" in m or "STRICT_ALL_TABLES" in m

    def strict_row(self, t: Table, row: int) -> bool:
        m = self.mode
        if "STRICT_ALL_TABLES" in m:
            return True
        if "STRICT_TRANS_TABLES" not in m:
            return False
        return t.engine.lower() != "myisam" or row == 0


# -- DDL ---------------------------------------------------------------------------------------------------------------

def _copy_table(t: Table) -> Table:
    import copy
    n = copy.copy(t)
    n.columns = [copy.copy(c) for c in t.columns]
    n.pk = list(t.pk)
    n.uniques = {k: list(v) for k, v in t.uniques.items()}
    n.indexes = {k: list(v) for k, v in t.indexes.items()}
    return n


def _key_name(t: Table, cols: list[str], name: str | None) -> str:
    if name:
        return name
    base = cols[0]
    taken = {k.lower() for k in list(t.uniques) + list(t.indexes)}
    if base.lower() not in taken:
        return base
    i = 2
    while f"{base}_{i}".lower() in taken:
        i += 1
    return f"{base}_{i}"


class DDL:
    """CREATE / DROP / ALTER / RENAME TABLE, CREATE / DROP INDEX (mixed into Engine)."""

    def schema_for(self, name: str, temp: bool) -> str:
        if temp:
            return "temp"
        return "spell" if name.lower() in SPELL_TABLES else "main"

    def build_table(self, name: str, defs: list, opts: dict, temp: bool) -> Table:
        charset = norm_charset(opts.get("CHARSET") or opts.get("CHARACTER") or "utf8")
        t = Table(name, [], engine=opts.get("ENGINE", "InnoDB"), charset=charset, comment=opts.get("COMMENT", ""),
                  schema=self.schema_for(name, temp))
        for d in defs:
            if d[0] == "col":
                c = d[1]
                if t.col(c.name) is not None:
                    raise MySQLError(f"Duplicate column name '{c.name}'")
                if c.charset is None:
                    c.charset = "binary" if c.binary and c.kind == "blob" else charset
                t.columns.append(c)
        for d in defs:
            if d[0] == "key":
                self.add_key(t, d[1], d[2], d[3])
        if "AUTO_INCREMENT" in opts:
            t.auto_inc = int(opts["AUTO_INCREMENT"])
        return t

    def add_key(self, t: Table, kind: str, name, cols: list[str]):
        for c in cols:
            if t.col(c) is None:
                raise MySQLError(f"Key column '{c}' doesn't exist in table")
        cols = [t.col(c).name for c in cols]
        if kind == "PRIMARY":
            if t.pk:
                raise MySQLError("Multiple primary key defined")
            t.pk = cols
            for c in cols:
                t.col(c).nullable = False
                if t.col(c).default is None:
                    t.col(c).default = NO_DEFAULT
        elif kind == "UNIQUE":
            t.uniques[_key_name(t, cols, name)] = cols
        elif kind == "KEY":
            t.indexes[_key_name(t, cols, name)] = cols
        else:
            self.tag("FULLTEXT/SPATIAL key ignored")

    def do_create(self, st: dict):
        name = st["table"]
        temp = st["temp"]
        if (temp and name.lower() in self.sess.temp) or (not temp and name.lower() in self.tables):
            if st["if_not"]:
                self.ignore("CREATE TABLE IF NOT EXISTS on an existing table: nothing to do")
                return
            raise MySQLError(f"Table '{name}' already exists")
        if st["like"] is not None:
            src = self.table(st["like"])
            t = _copy_table(src)
            t.name = name
            t.schema = self.schema_for(name, temp)
            t.auto_inc = 1
            t.version = 0
            self.create_physical(t)
            self.register(t)
            self.executed()
            return
        if st["defs"] is not None:
            t = self.build_table(name, st["defs"], st["options"], temp)
        else:
            t = Table(name, [], schema=self.schema_for(name, temp),
                      engine=st["options"].get("ENGINE", "InnoDB"),
                      charset=norm_charset(st["options"].get("CHARSET") or "utf8"))
        rows = None
        if st["select"] is not None:
            em = Emitter(self, self.tags)
            sql = em.select(st["select"])
            cur = self.db.execute(sql, em.params)
            names = [d[0] for d in cur.description]
            rows = cur.fetchall()
            self.tag("CREATE TABLE ... SELECT")
            extra = self.select_columns(st["select"], names, rows, t.charset)
            known = {c.name.lower() for c in t.columns}
            t.columns += [c for c in extra if c.name.lower() not in known]
        if not t.columns:
            raise MySQLError("A table must have at least 1 column")
        self.create_physical(t)
        self.register(t)
        if rows:
            order = [t.col_index(n) for n in names]
            out = []
            for r in rows:
                full = [c.default if c.default is not NO_DEFAULT else (None if c.nullable else c.implicit_default())
                        for c in t.columns]
                for i, v in zip(order, r):
                    full[i] = self.conv(t.columns[i], v, self.sess.strict, False, True)
                out.append(full)
            self.db.executemany(f"INSERT INTO {t.qname} VALUES ({', '.join('?' for _ in t.columns)})", out)
        self.executed()

    def select_columns(self, sel: dict, names: list[str], rows: list, charset: str) -> list[Column]:
        """Columns of CREATE TABLE ... SELECT: the source column for a plain column, else from the values."""
        em = Emitter(self, self.tags)
        em.scopes.append({})
        if sel.get("from") is not None:
            em.refs(sel["from"])
        items = []
        for e, alias in sel["items"]:
            if e[0] == "star":
                for al, t in em.scopes[-1].items():
                    if t is not None and (e[1] is None or e[1].lower() == al):
                        items += [("col", al, c.name) for c in t.columns]
            else:
                items.append(e)
        out = []
        for i, n in enumerate(names):
            e = items[i] if i < len(items) else None
            c = em.find_col(e[1], e[2]) if e is not None and e[0] == "col" else None
            if c is not None:
                import copy
                c = copy.copy(c)
                c.name, c.auto_inc = n, False
                if c.default is NO_DEFAULT and c.nullable:
                    c.default = None
            else:
                vals = [r[i] for r in rows if r[i] is not None]
                if vals and all(isinstance(v, int) for v in vals):
                    c = Column(n, "bigint", charset=charset)
                elif vals and all(isinstance(v, (int, float)) for v in vals):
                    c = Column(n, "double", charset=charset)
                else:
                    c = Column(n, "longtext", charset=charset)
                c.default = None
            out.append(c)
        return out

    def do_drop(self, st: dict):
        doomed = []
        for name in st["tables"]:
            n = name.lower()
            t = self.sess.temp.get(n) if (st["temp"] or n in self.sess.temp) else self.tables.get(n)
            if t is None:
                if st["if_exists"]:
                    continue
                raise MySQLError(f"Unknown table '{name}'")
            doomed.append(t)
        for t in doomed:
            self.drop_physical(t)
            self.unregister(t)
        if doomed:
            self.executed()
        else:
            self.ignore("DROP TABLE IF EXISTS on a missing table: nothing to do")

    def do_rename(self, st: dict):
        for a, b in st["pairs"]:
            t = self.table(a)
            if self.exists(b):
                raise MySQLError(f"Table '{b}' already exists")
            if self.schema_for(b, False) != t.schema:
                raise NotImplementedError("RENAME TABLE across the world and spell databases")
            n = _copy_table(t)
            n.name = b
            self.db.execute(f"ALTER TABLE {t.qname} RENAME TO {q(b)}")
            self.unregister(t)
            self.reindex(t, n)
            self.register(n)
        self.executed()

    def reindex(self, old: Table, new: Table):
        def keys(t):
            return {(t.name + ":" + k, u, tuple(c.lower() for c in cols))
                    for u, d in ((True, t.uniques), (False, t.indexes)) for k, cols in d.items()}
        before, after = keys(old), keys(new)
        for name, _, _ in before - after:
            self.db.execute(f"DROP INDEX IF EXISTS {q(old.schema)}.{q(name)}")
        for name, unique, cols in after - before:
            self.db.execute(f"CREATE {'UNIQUE ' if unique else ''}INDEX {q(new.schema)}.{q(name)} "
                            f"ON {q(new.name)} ({', '.join(q(c) for c in cols)})")
        new.version = self.next_version()

    def do_create_index(self, st: dict):
        t = self.table(st["table"])
        n = _copy_table(t)
        if st["name"] in n.uniques or st["name"] in n.indexes:
            raise MySQLError(f"Duplicate key name '{st['name']}'")
        self.add_key(n, "UNIQUE" if st["unique"] else "KEY", st["name"], st["cols"])
        self.swap(t, n, rebuild=False)
        self.executed()

    def do_drop_index(self, st: dict):
        t = self.table(st["table"])
        n = _copy_table(t)
        if st["name"].upper() == "PRIMARY":
            n.pk = []
            self.swap(t, n, rebuild=True)
        else:
            if n.uniques.pop(st["name"], None) is None and n.indexes.pop(st["name"], None) is None:
                raise MySQLError(f"Can't DROP '{st['name']}'; check that column/key exists")
            self.swap(t, n, rebuild=False)
        self.executed()

    def swap(self, old: Table, new: Table, rebuild: bool, sources: list | None = None):
        """Make `new` the physical table: indexes only, or a full rebuild (copy with conversions)."""
        if not rebuild:
            self.reindex(old, new)
            self.unregister(old)
            self.register(new)
            return
        if sources is None:
            sources = [("col", c.name, []) for c in new.columns]
        tmp = new.name + "__rebuild"
        self.db.execute(self.create_sql(new, tmp))
        exprs, params = [], []
        auto_new = None
        for c, src in zip(new.columns, sources):
            if src[0] == "col":
                x = q(src[1])
                if src[2]:
                    self.chains.append(src[2])
                    x = f"__cv({len(self.chains) - 1}, {x})"
                exprs.append(x)
            else:
                if c.auto_inc:
                    auto_new = c
                    v = 0
                elif c.default is not NO_DEFAULT:
                    v = c.default
                else:
                    v = None if c.nullable else c.implicit_default()
                exprs.append("?")
                params.append(adapt(v))
        names = ", ".join(q(c.name) for c in new.columns)
        tq = f"{q(new.schema)}.{q(tmp)}" if new.schema != "temp" else q(tmp)
        self.db.execute(f"INSERT INTO {tq} ({names}) SELECT {', '.join(exprs)} FROM {old.qname} ORDER BY rowid",
                        params)
        if auto_new is not None:
            self.db.execute(f"UPDATE {tq} SET {q(auto_new.name)} = rowid - "
                            f"(SELECT min(rowid) FROM {tq}) + 1")
        self.db.execute(f"DROP TABLE {old.qname}")
        self.db.execute(f"ALTER TABLE {tq} RENAME TO {q(new.name)}")
        for s in self.index_sqls(new):
            self.db.execute(s)
        new.version = self.next_version()
        self.unregister(old)
        self.register(new)
        self.bump_autoinc(new)
        self.tag("table rebuilt (ALTER)")

    def do_alter(self, st: dict):
        t = self.table(st["table"])
        n = _copy_table(t)
        sources = [("col", c.name, []) for c in n.columns]
        rebuild = False
        effective = False
        strict = self.sess.strict
        rename_to = None

        def place(i_from: int | None, col: Column, src, pos):
            if i_from is not None:
                n.columns.pop(i_from)
                s_ = sources.pop(i_from)
            else:
                s_ = src
            if pos is None:
                at = len(n.columns) if i_from is None else i_from
            elif pos[0] == "FIRST":
                at = 0
            else:
                at = n.col_index(pos[1])
                if at < 0:
                    raise MySQLError(f"Unknown column '{pos[1]}' in '{t.name}'")
                at += 1
            n.columns.insert(at, col)
            sources.insert(at, s_)

        def rename_in_keys(old: str, new: str):
            for cols in [n.pk] + list(n.uniques.values()) + list(n.indexes.values()):
                for i, c in enumerate(cols):
                    if c.lower() == old.lower():
                        cols[i] = new

        for spec in st["specs"]:
            kind = spec[0]
            if kind == "add":
                col, pos = spec[1], spec[2]
                if n.col(col.name) is not None:
                    raise MySQLError(f"Duplicate column name '{col.name}'")
                if col.charset is None:
                    col.charset = n.charset
                place(None, col, ("new",), pos)
                rebuild = effective = True
            elif kind == "change":
                old, col, pos = spec[1], spec[2], spec[3]
                i = n.col_index(old)
                if i < 0:
                    raise MySQLError(f"Unknown column '{old}' in '{t.name}'")
                if col.name.lower() != old.lower() and n.col(col.name) is not None:
                    raise MySQLError(f"Duplicate column name '{col.name}'")
                if col.charset is None:
                    col.charset = n.charset
                prev = n.columns[i]
                src = sources[i]
                if src[0] == "col":
                    src = ("col", src[1], src[2] + [(col, strict)])
                rename_in_keys(prev.name, col.name)
                if any(c.lower() == col.name.lower() for c in n.pk):
                    col.nullable = False
                n.columns[i] = col
                sources[i] = src
                if pos is not None:
                    place(i, col, None, pos)
                rebuild = effective = True
            elif kind == "drop":
                i = n.col_index(spec[1])
                if i < 0:
                    raise MySQLError(f"Can't DROP '{spec[1]}'; check that column/key exists")
                name = n.columns[i].name.lower()
                n.columns.pop(i)
                sources.pop(i)
                n.pk = [c for c in n.pk if c.lower() != name]
                for keys in (n.uniques, n.indexes):
                    for k in list(keys):
                        keys[k] = [c for c in keys[k] if c.lower() != name]
                        if not keys[k]:
                            del keys[k]
                rebuild = effective = True
            elif kind == "rename_col":
                i = n.col_index(spec[1])
                if i < 0:
                    raise MySQLError(f"Unknown column '{spec[1]}' in '{t.name}'")
                import copy
                c = copy.copy(n.columns[i])
                rename_in_keys(c.name, spec[2])
                c.name = spec[2]
                n.columns[i] = c
                rebuild = effective = True
            elif kind == "add_key":
                if spec[1] == "PRIMARY":
                    self.add_key(n, "PRIMARY", None, spec[3])
                    rebuild = True
                else:
                    self.add_key(n, spec[1], spec[2], spec[3])
                effective = True
            elif kind == "drop_pk":
                if not n.pk:
                    raise MySQLError("Can't DROP 'PRIMARY'; check that column/key exists")
                n.pk = []
                rebuild = effective = True
            elif kind == "drop_key":
                if n.uniques.pop(spec[1], None) is None and n.indexes.pop(spec[1], None) is None:
                    if spec[1].upper() == "PRIMARY" and n.pk:
                        n.pk = []
                        rebuild = True
                    else:
                        raise MySQLError(f"Can't DROP '{spec[1]}'; check that column/key exists")
                effective = True
            elif kind == "rename_key":
                for keys in (n.uniques, n.indexes):
                    if spec[1] in keys:
                        keys[spec[2]] = keys.pop(spec[1])
                effective = True
            elif kind in ("set_default", "drop_default"):
                i = n.col_index(spec[1])
                if i < 0:
                    raise MySQLError(f"Unknown column '{spec[1]}' in '{t.name}'")
                import copy
                c = copy.copy(n.columns[i])
                c.default = self.conv(c, spec[2], False) if kind == "set_default" else NO_DEFAULT
                n.columns[i] = c
                rebuild = effective = True
            elif kind == "keys_hint":
                self.tag("ALTER TABLE DISABLE/ENABLE KEYS")
            elif kind == "order_by":
                self.tag("ALTER TABLE ORDER BY (row order only)")
            elif kind == "convert":
                import copy
                for i, c in enumerate(n.columns):
                    if c.kind in ("string", "text", "enum", "set") and c.charset != "binary":
                        c2 = copy.copy(c)
                        c2.charset = spec[1]
                        n.columns[i] = c2
                        if sources[i][0] == "col":
                            sources[i] = ("col", sources[i][1], sources[i][2] + [(c2, strict)])
                n.charset = spec[1]
                rebuild = effective = True
            elif kind == "option":
                for o, v in spec[1].items():
                    if o == "ENGINE":
                        n.engine = v
                    elif o == "AUTO_INCREMENT":
                        n.auto_inc = max(int(v), 1)
                    elif o == "COMMENT":
                        n.comment = v
                    elif o == "CHARSET":
                        n.charset = norm_charset(v)
                effective = True
            elif kind == "rename":
                rename_to = spec[1]
                effective = True
        if not effective:
            self.ignore("ALTER TABLE ... DISABLE/ENABLE KEYS: index maintenance hint")
            return
        if rebuild:
            self.swap(t, n, True, sources)
            t = n
        else:
            self.swap(t, n, False)
            t = n
        if rename_to is not None:
            self.do_rename({"pairs": [(t.name, rename_to)]})
            self.counts["executed"] -= 1
        self.executed()



class Engine(DDL):
    def __init__(self, world: Path, spell: Path, install_time: str):
        for f in (world, spell):
            if f.exists():
                f.unlink()
        self.db = sqlite3.connect(str(world), isolation_level=None)
        self.db.execute("ATTACH DATABASE ? AS spell", (str(spell),))
        for schema in ("main", "spell"):
            self.db.execute(f"PRAGMA {schema}.journal_mode=MEMORY")
            self.db.execute(f"PRAGMA {schema}.synchronous=OFF")
            self.db.execute(f"PRAGMA {schema}.cache_size=-1000000")
        self.db.execute("PRAGMA temp_store=MEMORY")
        self.conv = Conv()
        self.tables: dict[str, Table] = {}
        self.sess = Session()
        self.cols: list[Column] = []
        self.col_ids: dict[int, int] = {}
        self.chains: list[list] = []
        self.func_error: Exception | None = None
        self.tags: dict[str, int] = {}
        self.ci_only_equal = 0
        self.ci_examples: list = []
        self.ci_by_kind: dict = {}
        self.cur_kind = ""
        self.version_seq = 0
        self.install_time = install_time
        self.counts: dict = {}
        self.cache: dict = {}
        self._register()

    # -- SQL functions
    def _register(self):
        db = self.db

        def guard(fn):
            def g(*a):
                try:
                    return fn(*a)
                except MySQLError as e:
                    self.func_error = e
                    raise
                except Exception as e:                      # report the Python error instead of a generic one
                    self.func_error = MySQLError(f"{type(e).__name__}: {e}")
                    raise
            return g

        def c(cid, flags, v):
            if isinstance(v, str) and v.startswith(BIG_MARK):
                v = Big(v[len(BIG_MARK):])
            return self.conv(self.cols[cid], v, bool(flags & 1), bool(flags & 2), bool(flags & 4))

        def cv(chain, v):
            for col, strict in self.chains[chain]:
                v = self.conv(col, v, strict, False, True)
            return v

        def quant(cid, v):
            return None if v is None else self.conv(self.cols[cid], v, False)

        def f32(v):
            return None if v is None else FLOAT32.unpack(FLOAT32.pack(v))[0] if abs(v) <= FLT_MAX else v

        def setvar(name, v):
            self.sess.vars[name] = v
            return v

        def collate(a, b):
            ka, kb = ci_key(a), ci_key(b)
            if ka == kb and a != b:
                self.ci_only_equal += 1
                k = self.cur_kind
                self.ci_by_kind[k] = self.ci_by_kind.get(k, 0) + 1
                if len(self.ci_examples) < 20 or (k not in ("insert", "create", "alter") and len(self.ci_examples) < 40):
                    self.ci_examples.append({"at": self.conv.origin, "statement": k, "a": a[:80], "b": b[:80]})
            return (ka > kb) - (ka < kb)

        det = {"deterministic": True}
        db.create_function("__c", 3, guard(c), **det)
        db.create_function("__cv", 2, guard(cv), **det)
        db.create_function("__q", 2, guard(quant), **det)
        db.create_function("__f32", 1, guard(f32), **det)
        db.create_function("__n", 1, float, **det)
        db.create_function("__div", 4, guard(f_div), **det)
        db.create_function("__fdiv", 2, guard(f_fdiv), **det)
        db.create_function("__idiv", 2, guard(f_idiv), **det)
        db.create_function("__mod", 2, guard(f_mod), **det)
        db.create_function("__bxor", 2, guard(f_bxor), **det)
        db.create_function("__shift", 3, guard(f_shift), **det)
        db.create_function("__xor", 2, guard(f_xor), **det)
        db.create_function("__cast_int", 2, guard(f_cast_int), **det)
        db.create_function("__cast_dec", 3, guard(f_cast_dec), **det)
        db.create_function("__regexp", 2, guard(f_regexp), **det)
        db.create_function("__setvar", 2, guard(setvar))
        for name, fn in PY_FUNCS.items():
            db.create_function(f"__f_{name}", -1, guard(fn), **det)
        fixed = self.install_time
        db.create_function("__f_NOW", -1, lambda *a: fixed)
        db.create_function("__f_CURRENT_TIMESTAMP", -1, lambda *a: fixed)
        db.create_function("__f_SYSDATE", -1, lambda *a: fixed)
        db.create_function("__f_CURDATE", -1, lambda *a: fixed[:10])
        db.create_function("__f_UNIX_TIMESTAMP", -1, lambda *a: int(time.mktime(time.strptime(fixed, "%Y-%m-%d %H:%M:%S"))))
        rnd = __import__("random").Random(0)
        db.create_function("__f_RAND", -1, lambda *a: rnd.random())
        db.create_function("__f_LAST_INSERT_ID", -1, lambda *a: self.sess.last_insert_id)
        db.create_collation("mysql_ci", collate)

    def col_id(self, col: Column) -> int:
        k = id(col)
        i = self.col_ids.get(k)
        if i is None or self.cols[i] is not col:
            i = len(self.cols)
            self.cols.append(col)
            self.col_ids[k] = i
        return i

    def tag(self, name: str, n: int = 1):
        self.tags[name] = self.tags.get(name, 0) + n

    # -- tables
    def table(self, name: str) -> Table:
        n = name.lower()
        t = self.sess.temp.get(n) or self.tables.get(n)
        if t is None:
            raise MySQLError(f"Table '{name}' doesn't exist")
        return t

    def exists(self, name: str) -> bool:
        n = name.lower()
        return n in self.sess.temp or n in self.tables

    def column_sql(self, c: Column, final: bool = False) -> str:
        sql = f"{q(c.name)} {c.sqlite_type()}"
        if not c.nullable:
            sql += " NOT NULL"
        if c.default is not NO_DEFAULT:
            if c.default == "CURRENT_TIMESTAMP" and c.kind == "temporal":
                sql += " DEFAULT CURRENT_TIMESTAMP"
            else:
                sql += " DEFAULT " + sql_literal(c.default)
        if not final and c.kind in ("string", "text", "enum", "set") and not c.binary:
            sql += " COLLATE mysql_ci"
        return sql

    def create_sql(self, t: Table, name: str | None = None, final: bool = False) -> str:
        name = name or t.name
        parts = [self.column_sql(c, final) for c in t.columns]
        if t.pk:
            parts.append("PRIMARY KEY (" + ", ".join(q(c) for c in t.pk) + ")")
        if t.schema == "temp":
            return f"CREATE TEMP TABLE {q(name)} ({', '.join(parts)})"
        return f"CREATE TABLE {q(t.schema)}.{q(name)} ({', '.join(parts)})"

    def index_sqls(self, t: Table) -> list[str]:
        out = []
        for unique, keys in ((True, t.uniques), (False, t.indexes)):
            for k, cols in keys.items():
                out.append(f"CREATE {'UNIQUE ' if unique else ''}INDEX {q(t.schema)}.{q(t.name + ':' + k)} "
                           f"ON {q(t.name)} ({', '.join(q(c) for c in cols)})")
        return out

    def create_physical(self, t: Table):
        self.db.execute(self.create_sql(t))
        for s in self.index_sqls(t):
            self.db.execute(s)
        t.version = self.next_version()

    def next_version(self) -> int:
        """Unique over the whole load: caches are keyed on it (never on id(), which Python reuses)."""
        self.version_seq += 1
        return self.version_seq

    def drop_physical(self, t: Table):
        self.db.execute(f"DROP TABLE {t.qname}")

    def register(self, t: Table):
        if t.schema == "temp":
            self.sess.temp[t.name.lower()] = t
        else:
            self.tables[t.name.lower()] = t

    def unregister(self, t: Table):
        if t.schema == "temp":
            self.sess.temp.pop(t.name.lower(), None)
        else:
            self.tables.pop(t.name.lower(), None)

    # -- statements
    def run_file(self, data: bytes, origin: str, report: dict):
        self.sess = Session()
        self.tags = {}
        self.counts = {"statements": 0, "executed": 0, "fast_path": 0, "ignored": {}, "failed": [],
                       "rows_changed_by_table": {}}
        changes = self.db.total_changes
        adjusted = dict(self.conv.adjusted)
        self.db.execute("BEGIN")
        try:
            for stmt, line in split_statements(data):
                self.statement(stmt, f"{origin}:{line}")
        finally:
            for t in list(self.sess.temp.values()):
                self.db.execute(f"DROP TABLE IF EXISTS {t.qname}")
            self.sess.temp.clear()
            self.db.execute("COMMIT")
        report.update(self.counts)
        report["rows_changed"] = sum(self.counts["rows_changed_by_table"].values())
        report["rewrites"] = dict(sorted(self.tags.items()))
        report["values_adjusted"] = {k: v - adjusted.get(k, 0) for k, v in self.conv.adjusted.items()
                                     if v - adjusted.get(k, 0)}

    def ignore(self, reason: str):
        ig = self.counts["ignored"]
        ig[reason] = ig.get(reason, 0) + 1

    def statement(self, stmt: bytes, origin: str):
        self.db.execute("SAVEPOINT st")
        self.func_error = None
        self.conv.origin = origin
        before = self.db.total_changes
        target = None
        try:
            done = False
            self.cur_kind = "insert"
            if len(stmt) >= FAST_MIN:
                done = self.insert_fast(stmt)
                if done:
                    target = RE_FAST_HEAD.match(stmt).group(1).decode()
                    before += self.fast_extra       # count the inserted rows, not the conversion updates
            if not done:
                text = stmt.decode("utf-8")
                toks = tokenize(text)
                if not toks:
                    self.db.execute("RELEASE st")
                    return
                self.counts["statements"] += 1
                st, _ = parse_statement(toks, self.conv)
                self.cur_kind = st["kind"]
                getattr(self, "do_" + st["kind"])(st)
                target = statement_target(st)
            else:
                self.counts["statements"] += 1
            self.db.execute("RELEASE st")
            n = self.db.total_changes - before
            if n and target:
                tabs = self.counts["rows_changed_by_table"]
                tabs[target] = tabs.get(target, 0) + n
        except (MySQLError, SQLSyntaxError, sqlite3.Error, UnicodeDecodeError, NotImplementedError,
                RecursionError) as e:
            self.db.execute("ROLLBACK TO st")
            self.db.execute("RELEASE st")
            if isinstance(e, sqlite3.Error) and self.func_error is not None:
                e = self.func_error
            head = re.sub(r"\s+", " ", stmt[:200].decode("utf-8", "replace")).strip()
            self.counts["failed"].append({"at": origin, "error": f"{type(e).__name__}: {e}"[:300],
                                          "statement": head})

    def executed(self):
        self.counts["executed"] += 1

    # -- INSERT, fast path: a big statement of literal rows, parsed by SQLite, then checked as MySQL would store it
    def insert_fast(self, stmt: bytes) -> bool:
        m = RE_FAST_HEAD.match(stmt)
        if not m:
            return False
        body = stmt[m.end():].rstrip()
        if not RE_FAST_ROWS.fullmatch(body):
            return False
        if b"NO_BACKSLASH_ESCAPES" in str(self.sess.sys.get("sql_mode")).encode():
            return False
        name = m.group(1).decode()
        if not self.exists(name):
            return False
        t = self.table(name)
        if m.group(2) is not None:
            cols = [c.decode() for c in re.findall(rb"`?(\w+)`?", m.group(2))]
            if any(t.col(c) is None for c in cols):
                return False
        else:
            cols = [c.name for c in t.columns]
        if b"." in body or b"e" in body or b"E" in body or re.search(rb"\d{19}", body):
            nbig = [0]

            def num(mm):
                g, big = mm.group(1), mm.group(2)
                if g is not None:
                    return b"__n('" + g + b"')"
                if big is not None and not -(1 << 63) <= int(big) < (1 << 63):
                    nbig[0] += 1
                    return b"'" + BIG_MARK.encode() + big + b"'"
                return mm.group(0)
            body = RE_FAST_NUM.sub(num, body)
            if nbig[0]:
                self.tag("integer literal beyond 64 bits (exact path)", nbig[0])
        if b"\\" in body:
            body = RE_BSL.sub(lambda mm: BSL_MAP.get(mm.group(1), mm.group(1)), body)
        text = body.decode("utf-8")
        lo = self.db.execute(f"SELECT max(rowid) FROM {t.qname}").fetchone()[0] or 0
        total0 = self.db.total_changes
        self.db.execute("SAVEPOINT fast")
        try:
            self.db.execute(f"INSERT INTO {t.qname} ({', '.join(q(c) for c in cols)}) VALUES {text}")
            n = self.db.execute("SELECT changes()").fetchone()[0]
            self.fast_check(t, lo, n)
        except (sqlite3.Error, MySQLError) as e:
            self.db.execute("ROLLBACK TO fast")
            self.db.execute("RELEASE fast")
            self.tag("fast path abandoned (exact path)")
            self.counts.setdefault("fast_path_abandoned", []).append(
                {"at": self.conv.origin, "reason": f"{type(e).__name__}: {e}"[:200]})
            return False
        self.db.execute("RELEASE fast")
        self.fast_extra = self.db.total_changes - total0 - n
        self.counts["fast_path"] += 1
        self.executed()
        return True

    def scan_plan(self, t: Table):
        key = (t.version, "NO_AUTO_VALUE_ON_ZERO" in self.sess.mode)
        plan = self.cache.get(key)
        if plan is not None:
            return plan
        preds, params, quant = [], [], []
        for c in t.columns:
            n, k = q(c.name), c.kind
            p = []
            if k in ("int", "bit"):
                lo, hi = c.int_range()
                p.append(f"typeof({n}) NOT IN ('integer','null')")
                if c.base == "bigint":
                    if c.unsigned:
                        p.append(f"{n} < 0")
                else:
                    p.append(f"{n} < {lo} OR {n} > {hi}")
                if c.auto_inc:
                    p.append(f"{n} IS NULL" + ("" if key[1] else f" OR {n} = 0"))
            elif k in ("float", "double", "decimal"):
                p.append(f"typeof({n}) NOT IN ('integer','real','null')")
                if c.unsigned:
                    p.append(f"{n} < 0")
                if k == "decimal" or c.scale is not None:
                    p.append(f"abs({n}) >= {10.0 ** ((c.precision or 65) - (c.scale or 0))!r}")
                    quant.append(f"{n} = __q({self.col_id(c)}, {n})")
                elif k == "float":
                    p.append(f"abs({n}) > {FLT_MAX!r}")
                    quant.append(f"{n} = __f32({n})")
            elif k in ("string", "text", "enum", "set"):
                p.append(f"typeof({n}) NOT IN ('text','null')")
                if k == "string":
                    p.append(f"length({n}) > {c.length}")
                    if c.base == "char":
                        p.append(f"{n} GLOB '* '")
                elif k == "text":
                    p.append(f"length(CAST({n} AS BLOB)) > {TEXT_BYTES[c.base]}")
                elif k == "enum":
                    p.append(f"{n} NOT IN ({', '.join('?' for _ in c.members)})")
                    params += list(c.members)
                if c.charset == "latin1":
                    p.append(f"{n} GLOB ?")
                    params.append(LATIN1_GLOB)
                elif (c.charset or "utf8mb3") == "utf8mb3":
                    p.append(f"{n} GLOB ?")
                    params.append(ASTRAL_GLOB)
            if p:
                preds.append("(" + " OR ".join(p) + ")")
        plan = (" OR ".join(preds), params, ", ".join(quant))
        self.cache[key] = plan
        return plan

    def fast_check(self, t: Table, lo: int, n: int):
        pred, params, quant = self.scan_plan(t)
        if pred:
            rows = self.db.execute(f"SELECT rowid, * FROM {t.qname} WHERE rowid > ? AND ({pred})",
                                   [lo] + params).fetchall()
            if rows:
                self.tag("fast path rows converted", len(rows))
                ai = t.autoinc_col
                no_zero = "NO_AUTO_VALUE_ON_ZERO" in self.sess.mode
                for r in rows:
                    rowid, vals = r[0], list(r[1:])
                    strict = self.sess.strict_row(t, rowid - lo - 1)
                    new = []
                    for c, v in zip(t.columns, vals):
                        if isinstance(v, str) and v.startswith(BIG_MARK):
                            v = Big(v[len(BIG_MARK):])
                        if c.auto_inc and (v is None or (v == 0 and not no_zero)):
                            v = t.auto_inc
                            t.auto_inc += 1
                        new.append(self.conv(c, v, strict, False, n > 1))
                    sets = ", ".join(f"{q(c.name)} = ?" for c in t.columns)
                    self.db.execute(f"UPDATE {t.qname} SET {sets} WHERE rowid = ?", new + [rowid])
        if quant:
            self.db.execute(f"UPDATE {t.qname} SET {quant} WHERE rowid > ?", (lo,))
        self.bump_autoinc(t)

    def bump_autoinc(self, t: Table):
        ai = t.autoinc_col
        if ai is not None:
            mx = self.db.execute(f"SELECT max({q(ai.name)}) FROM {t.qname}").fetchone()[0]
            if mx is not None and mx + 1 > t.auto_inc:
                t.auto_inc = mx + 1

    # -- INSERT / REPLACE, exact path
    def eval_exprs(self, exprs: list, em: Emitter | None = None) -> list:
        """Values of expressions (literals directly, the others through SQLite)."""
        out = [None] * len(exprs)
        todo = []
        for i, e in enumerate(exprs):
            if e[0] == "default":
                out[i] = DEFAULT_MARK
            elif is_literal(e):
                out[i] = literal_value(e)
            else:
                todo.append(i)
        if todo:
            em = Emitter(self, self.tags)
            em.scopes.append({})
            sql = "SELECT " + ", ".join(em.expr(exprs[i]) for i in todo)
            row = self.db.execute(sql, em.params).fetchone()
            for i, v in zip(todo, row):
                out[i] = v
        return out

    def do_insert(self, st: dict):
        t = self.table(st["table"])
        if st["set"] is not None:
            cols = [c for (_, c), _ in st["set"]]
            rows = [self.eval_exprs([e for _, e in st["set"]])]
        elif st["rows"] is not None:
            cols = st["cols"] if st["cols"] is not None else [c.name for c in t.columns]
            rows = [self.eval_exprs(r) for r in st["rows"]]
        else:
            cols = st["cols"] if st["cols"] is not None else [c.name for c in t.columns]
            em = Emitter(self, self.tags)
            sql = em.select(st["select"])
            rows = [list(r) for r in self.db.execute(sql, em.params).fetchall()]
            self.tag("INSERT ... SELECT")
        idx = []
        for c in cols:
            i = t.col_index(c)
            if i < 0:
                raise MySQLError(f"Unknown column '{c}' in 'field list'")
            idx.append(i)
        for r in rows:
            if len(r) != len(idx):
                raise MySQLError("Column count doesn't match value count")
        multi = len(rows) > 1 or st["select"] is not None
        ignore = st["ignore"]
        out = []
        no_zero = "NO_AUTO_VALUE_ON_ZERO" in self.sess.mode
        first_auto = None
        for ri, r in enumerate(rows):
            strict = self.sess.strict_row(t, ri) and not ignore
            full = [DEFAULT_MARK] * len(t.columns)
            for i, v in zip(idx, r):
                full[i] = v
            vals = []
            for c, v in zip(t.columns, full):
                if v is DEFAULT_MARK:
                    if c.auto_inc:
                        v = None
                    elif c.default is NO_DEFAULT:
                        if c.nullable:
                            v = None
                        elif strict:
                            raise MySQLError(f"Field '{c.name}' doesn't have a default value")
                        else:
                            self.conv.count("no default", f"column '{c.name}' of {t.name} omitted")
                            v = c.implicit_default()
                    else:
                        v = c.default
                        if v == "CURRENT_TIMESTAMP" and c.kind == "temporal":
                            v = self.install_time
                if c.auto_inc and (v is None or (v == 0 and not no_zero)):
                    v = t.auto_inc
                    t.auto_inc += 1
                    if first_auto is None:
                        first_auto = v
                    vals.append(self.conv(c, v, strict))
                    continue
                v = self.conv(c, v, strict, False, multi or ignore)
                if c.auto_inc and isinstance(v, int) and v >= t.auto_inc:
                    t.auto_inc = v + 1
                vals.append(v)
            out.append(vals)
        names = ", ".join(q(c.name) for c in t.columns)
        marks = ", ".join("?" for _ in t.columns)
        verb = "INSERT OR REPLACE" if st["replace"] else ("INSERT OR IGNORE" if ignore else "INSERT")
        sql = f"{verb} INTO {t.qname} ({names}) VALUES ({marks})"
        if st["dup"] is not None:
            em = Emitter(self, self.tags)
            em.scopes.append({t.name.lower(): t})
            flags = 0 if ignore or not self.sess.strict else 1
            sets = []
            for (_, cname), e in st["dup"]:
                c = t.col(cname)
                if c is None:
                    raise MySQLError(f"Unknown column '{cname}' in 'field list'")
                sets.append(f"{q(c.name)} = {em.coerced(c, e, flags | (0 if flags else 4))}")
            sql = f"INSERT INTO {t.qname} ({names}) VALUES ({marks}) ON CONFLICT DO UPDATE SET {', '.join(sets)}"
            for vals in out:
                self.db.execute(sql, vals + em.params)
            self.tag("ON DUPLICATE KEY UPDATE")
        else:
            self.db.executemany(sql, out)
        if first_auto is not None:
            self.sess.last_insert_id = first_auto
        if st["replace"]:
            self.tag("REPLACE")
        if ignore:
            self.tag("INSERT IGNORE")
        self.executed()

    # -- UPDATE
    def resolve_set(self, assigns: list, t: Table) -> list:
        """Single-table UPDATE: MySQL assigns left to right, a later expression sees the new value."""
        done: dict = {}
        out = []

        hit = [False]

        def sub(e):
            if not isinstance(e, tuple):
                return e
            if e[0] == "col" and e[1] is None and e[2].lower() in done:
                hit[0] = True
                return done[e[2].lower()]
            if e[0] in ("subq", "exists", "num", "str", "null", "hex", "var"):
                return e
            return tuple(sub(x) if isinstance(x, tuple) else
                         ([sub(y) for y in x] if isinstance(x, list) else x) for x in e)

        for (qual, cname), e in assigns:
            c = t.col(cname)
            if c is None:
                raise MySQLError(f"Unknown column '{cname}' in 'field list'")
            hit[0] = False
            r = sub(e) if done else e
            if hit[0]:
                self.tag("UPDATE SET left to right")
            out.append((c, r))
            done[cname.lower()] = ("coerced", c, r)
        return out

    def do_update(self, st: dict):
        refs = st["refs"]
        strict = self.sess.strict and not st["ignore"]
        flags = 1 if strict else 4
        if refs[0] != "table":
            return self.update_multi(st, flags)
        t = self.table(refs[1])
        alias = refs[2] or refs[1]
        em = Emitter(self, self.tags)
        em.scopes.append({alias.lower(): t})
        em.subst_flags = flags
        sets = []
        for c, e in self.resolve_set(st["set"], t):
            if e[0] == "default":
                v = c.default if c.default is not NO_DEFAULT else (None if c.nullable else c.implicit_default())
                sets.append(f"{q(c.name)} = {em.param(self.conv(c, v, strict, False, True))}")
            elif is_literal(e):
                sets.append(f"{q(c.name)} = {em.param(self.conv(c, literal_value(e), strict, False, True))}")
            else:
                sets.append(f"{q(c.name)} = {em.coerced(c, e, flags)}")
        where = em.expr(st["where"]) if st["where"] is not None else None
        verb = "UPDATE OR IGNORE" if st["ignore"] else "UPDATE"
        sql = f"{verb} {t.qname} AS {q(alias)} SET {', '.join(sets)}"
        if st["order"] or st["limit"]:
            self.tag("UPDATE ORDER BY/LIMIT")
            sub = f"SELECT {q(alias)}.rowid FROM {t.qname} AS {q(alias)}"
            if where:
                sub += " WHERE " + where
            if st["order"]:
                sub += " ORDER BY " + ", ".join(f"{em.expr(x)} {d}" for x, d in st["order"])
            if st["limit"]:
                sub += em.limit(st["limit"])
            sql += f" WHERE rowid IN ({sub})"
        elif where:
            sql += " WHERE " + where
        self.db.execute(sql, em.params)
        self.executed()

    def update_multi(self, st: dict, flags: int):
        self.tag("UPDATE with several tables")
        em = Emitter(self, self.tags)
        em.scopes.append({})
        frm = em.refs(st["refs"])
        scope = em.scopes[-1]
        targets: dict[str, list] = {}
        for (qual, cname), e in st["set"]:
            if qual is not None:
                t = scope.get(qual.lower())
                al = qual.lower()
            else:
                al, t = next(((a, tt) for a, tt in scope.items() if tt is not None and tt.col(cname)), (None, None))
            if t is None:
                raise MySQLError(f"Unknown column '{cname}' in 'field list'")
            c = t.col(cname)
            if c is None:
                raise MySQLError(f"Unknown column '{cname}' in 'field list'")
            targets.setdefault(al, []).append((c, e))
        items = []
        for al, assigns in targets.items():
            items.append(f"{q(al)}.rowid")
            for c, e in assigns:
                items.append(em.coerced(c, e, flags))
        sql = f"SELECT {', '.join(items)} FROM {frm}"
        if st["where"] is not None:
            sql += " WHERE " + em.expr(st["where"])
        rows = self.db.execute(sql, em.params).fetchall()
        pos = 0
        for al, assigns in targets.items():
            t = scope[al]
            seen = {}
            for r in rows:
                rid = r[pos]
                if rid is not None and rid not in seen:
                    seen[rid] = list(r[pos + 1:pos + 1 + len(assigns)])
            pos += 1 + len(assigns)
            if seen:
                verb = "UPDATE OR IGNORE" if st["ignore"] else "UPDATE"
                sets = ", ".join(f"{q(c.name)} = ?" for c, _ in assigns)
                self.db.executemany(f"{verb} {t.qname} SET {sets} WHERE rowid = ?",
                                    [v + [rid] for rid, v in seen.items()])
        self.executed()

    # -- DELETE
    def do_delete(self, st: dict):
        em = Emitter(self, self.tags)
        refs = st["refs"]
        if st["targets"] is None:
            t = self.table(refs[1])
            alias = refs[2] or refs[1]
            em.scopes.append({alias.lower(): t})
            where = em.expr(st["where"]) if st["where"] is not None else None
            if st["order"] or st["limit"]:
                self.tag("DELETE ORDER BY/LIMIT")
                sub = f"SELECT {q(alias)}.rowid FROM {t.qname} AS {q(alias)}"
                if where:
                    sub += " WHERE " + where
                if st["order"]:
                    sub += " ORDER BY " + ", ".join(f"{em.expr(x)} {d}" for x, d in st["order"])
                if st["limit"]:
                    sub += em.limit(st["limit"])
                self.db.execute(f"DELETE FROM {t.qname} WHERE rowid IN ({sub})", em.params)
            else:
                sql = f"DELETE FROM {t.qname} AS {q(alias)}" + (f" WHERE {where}" if where else "")
                self.db.execute(sql, em.params)
            self.executed()
            return
        self.tag("DELETE with several tables")
        em.scopes.append({})
        frm = em.refs(refs)
        scope = em.scopes[-1]
        where = (" WHERE " + em.expr(st["where"])) if st["where"] is not None else ""
        doomed = []
        for target in st["targets"]:
            t = scope.get(target.lower())
            if t is None:
                raise MySQLError(f"Unknown table '{target}' in MULTI DELETE")
            ids = [r[0] for r in self.db.execute(f"SELECT DISTINCT {q(target)}.rowid FROM {frm}{where}", em.params)]
            doomed.append((t, ids))
        for t, ids in doomed:
            self.db.executemany(f"DELETE FROM {t.qname} WHERE rowid = ?", [(i,) for i in ids])
        self.executed()

    def do_truncate(self, st: dict):
        t = self.table(st["table"])
        self.db.execute(f"DELETE FROM {t.qname}")
        t.auto_inc = 1
        self.executed()

    def do_select(self, st: dict):
        em = Emitter(self, self.tags)
        self.db.execute(em.select(st["select"]), em.params).fetchall()
        self.tag("SELECT (result discarded)")
        self.executed()

    def do_noop(self, st: dict):
        self.ignore(st["reason"])

    # -- SET
    def eval1(self, e):
        if is_literal(e):
            return literal_value(e)
        em = Emitter(self, self.tags)
        em.scopes.append({})
        return self.db.execute("SELECT " + em.expr(e), em.params).fetchone()[0]

    def do_set(self, st: dict):
        effective = False
        for item in st["items"]:
            kind, name = item[0], item[1]
            if kind == "var":
                self.sess.vars[name] = self.eval1(item[2])
                effective = True
            elif kind == "sys":
                v = self.eval1(item[2])
                if name == "sql_mode":
                    v = normalize_sql_mode(v)
                    effective = True
                    bad = {"NO_BACKSLASH_ESCAPES", "ANSI_QUOTES", "PIPES_AS_CONCAT", "ANSI"} & set(v.split(","))
                    if bad:
                        raise NotImplementedError(f"sql_mode {bad} is not supported")
                self.sess.sys[name] = v
            elif kind == "names":
                self.sess.sys["character_set_client"] = name
        if effective:
            self.executed()
        else:
            self.ignore("session setting (character set, time zone, checks, notes): no effect on the stored data")


def statement_target(st: dict) -> str | None:
    """The table a statement writes (for the rows-written count of the manifest)."""
    k = st["kind"]
    if k in ("insert", "truncate"):
        return st["table"]
    if k == "create" and st.get("select") is not None:
        return st["table"]
    if k in ("update", "delete"):
        if st.get("targets"):
            return ",".join(st["targets"])
        r = st["refs"]
        return r[1] if r[0] == "table" else "(join)"
    return None


def normalize_sql_mode(v) -> str:
    if v is None:
        return ""
    modes = []
    for m in str(v).upper().split(","):
        m = m.strip()
        if m == "DEFAULT":
            modes += SERVER_SQL_MODE.split(",")
        elif m == "TRADITIONAL":
            modes += ["STRICT_TRANS_TABLES", "STRICT_ALL_TABLES", "NO_ZERO_IN_DATE", "NO_ZERO_DATE",
                      "ERROR_FOR_DIVISION_BY_ZERO", "NO_ENGINE_SUBSTITUTION"]
        elif m:
            modes.append(m)
    return ",".join(dict.fromkeys(modes))




# ----------------------------------------------------------------------------------------------------------------------
# InstallFullDB.sh, reproduced (world database, default options)
# ----------------------------------------------------------------------------------------------------------------------

EXPECTED_SEQUENCE = ["apply_content_db", "apply_world_db_core_update", "apply_ahbot_data", "apply_full_dbc_data",
                     "apply_full_scriptdev2_data", "apply_acid_data", "apply_custom_data", "apply_locales",
                     "apply_dev_content"]


def script_settings(db: Repo) -> dict:
    """The settings of InstallFullDB.sh at the pinned commit, and a check that its world sequence is the one
    reproduced here (a change of the script must be reviewed, not silently ignored)."""
    text = db.read(db.blob("InstallFullDB.sh")).decode()
    out = {}
    for var in ("FULLDB_FILE_ZIP", "NEXT_MILESTONES", "EXPANSION", "DATABASE_UPDATE_FILE_PREFIX"):
        m = re.search(rf'^{var}="([^"]*)"', text, re.M)
        out[var] = m.group(1) if m else None
    body = re.search(r"^function apply_full_content_db\(\)\n\{(.*?)^\}", text, re.M | re.S).group(1)
    seq = re.findall(r"if ! (apply_\w+)", body)
    if seq != EXPECTED_SEQUENCE:
        raise RuntimeError(f"InstallFullDB.sh: apply_full_content_db changed: {seq}")
    for var, val in (("LOCALES_DEFAULT", "YES"), ("AHBOT_DEFAULT", "NO"), ("DEV_UPDATES_DEFAULT", "NO")):
        m = re.search(rf'^{var}="([^"]*)"', text, re.M)
        if not m or m.group(1) != val:
            raise RuntimeError(f"InstallFullDB.sh: {var} is not {val}")
    for needle in ('"${ADDITIONAL_PATH}Updates/"[0-9]*.sql', '"${ADDITIONAL_PATH}Updates/Instances/"[0-9]*.sql',
                   '"$CORE_PATH/sql/updates/mangos/"*_mangos_*.sql', '"$CORE_PATH/sql/base/dbc/original_data/"*.sql',
                   '"$CORE_PATH/sql/base/dbc/cmangos_fixes/"*.sql', '"$CORE_PATH/sql/scriptdev2/"*.sql',
                   '"ACID/acid_${EXPANSION_LC}.sql"', 'utilities/cmangos_custom.sql"', "${ADDITIONAL_PATH}locales/*.sql",
                   'SQL_FILE_BASE_WORLD="${CORE_PATH}/sql/base/mangos.sql"'):
        if needle not in text:
            raise RuntimeError(f"InstallFullDB.sh: {needle!r} not found")
    return out


def shell_glob(repo: Repo, directory: str, pattern: str, collation: str, order_diffs: list) -> list[tuple[str, str]]:
    import fnmatch
    files = [(p, b) for p, b in repo.ls(directory) if fnmatch.fnmatchcase(p.rsplit("/", 1)[1], pattern)]
    chosen = glob_sorted(files, collation, key=lambda f: f[0])
    c_order = glob_sorted(files, "C", key=lambda f: f[0])
    if chosen != c_order:
        pos = {f[0]: i for i, f in enumerate(c_order)}
        moved = [f[0] for i, f in enumerate(chosen) if pos[f[0]] != i]
        order_diffs.append({"glob": f"{directory}/{pattern}", "collation": collation,
                            "order": [f[0].rsplit("/", 1)[1] for f in chosen if f[0] in moved],
                            "order_C": [f[0].rsplit("/", 1)[1] for f in c_order if f[0] in moved]})
    return chosen


class Installer:
    def __init__(self, exp: str, collation: str, world: Path, spell: Path, refs: dict | None = None):
        self.exp = exp
        self.collation = collation
        refs = refs or SNAPSHOT[exp]
        self.db = Repo(repo_path(exp, "db", refs["db"]), refs["db"])
        self.core = Repo(repo_path(exp, "core", refs["core"]), refs["core"])
        when = self.db._git("log", "-1", "--format=%cd", "--date=format:%Y-%m-%d %H:%M:%S", self.db.commit).strip()
        self.eng = Engine(world, spell, when)
        self.files: list[dict] = []
        self.steps: list[dict] = []
        self.order_diffs: list = []

    def run(self, repo: Repo, path: str, phase: str, blob: str | None = None):
        name = "db" if repo is self.db else "core"
        blob = blob or repo.blob(path)
        if blob is None:
            raise RuntimeError(f"{name}:{path} missing at {repo.commit[:10]}")
        raw = repo.read(blob)
        rep = {"phase": phase, "repo": name, "path": path, "blob": blob,
               "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}
        data = raw
        if path.endswith(".gz"):
            data = gzip.decompress(raw)
            rep["sha256_sql"] = hashlib.sha256(data).hexdigest()
            rep["bytes_sql"] = len(data)
        t0 = time.time()
        self.eng.run_file(data, path, rep)
        rep["seconds"] = round(time.time() - t0, 2)
        self.files.append(rep)
        return rep

    def command(self, sql: str, phase: str, what: str):
        rep = {"phase": phase, "repo": "InstallFullDB.sh", "path": what, "sql": sql}
        self.eng.run_file(sql.encode(), f"InstallFullDB.sh ({what})", rep)
        self.files.append(rep)

    def db_version(self) -> tuple[str, str]:
        t = self.eng.table("db_version")
        req = cont = ""
        for c in t.columns:                       # get_current_db_version: the last match wins
            if "required_" in c.name:
                req = c.name.replace("required_", "")
            elif c.name.startswith("content_"):
                cont = c.name[len("content_"):]
        return req, cont

    def install(self):
        s = script_settings(self.db)
        self.settings = s
        exp_lc = s["EXPANSION"].lower()
        prefix = s["DATABASE_UPDATE_FILE_PREFIX"] or ""
        g = lambda repo, d, pat: shell_glob(repo, d, pat, self.collation, self.order_diffs)  # noqa: E731
        # create_and_fill_world_db: the core's empty world database
        self.run(self.core, "sql/base/mangos.sql", "base (core sql/base/mangos.sql)")
        # apply_content_db
        self.run(self.db, f"Full_DB/{s['FULLDB_FILE_ZIP']}", "full DB")
        for p, b in g(self.db, "Updates", "[0-9]*.sql"):
            self.run(self.db, p, "updates", b)
        _, db_content = self.db_version()
        source_last = ""
        for p, _ in sorted(self.db.ls("Updates"), key=lambda f: version_key(f[0]), reverse=True):
            if p.endswith(".sql"):
                base = p.rsplit("/", 1)[1][:-4]
                m = re.search(r"0*([0-9]+)", base)
                if m and int(m.group(1)) < 9999:
                    source_last = base
                    break
        sql = (f"ALTER TABLE db_version DROP COLUMN `content_{db_content}`;" if db_content else "")
        sql += f"ALTER TABLE db_version ADD COLUMN `content_{source_last}` bit DEFAULT NULL;"
        self.command(sql, "content version", "apply_content_db: set last content update version")
        for p, b in g(self.db, "Updates/Instances", "[0-9]*.sql"):
            self.run(self.db, p, "instances", b)
        # apply_world_db_core_update
        req, _ = self.db_version()
        m = re.search(rf"{prefix}([0-9]+)_([0-9]+)", req)
        last = int(m.group(1) + m.group(2)) if m else 0
        if last == 0:
            raise RuntimeError("cannot get last core revision in DB")
        dirs = {p.rsplit("/", 1)[1] for p, _ in self._tree(self.core, "sql/updates")}
        for milestone in (s["NEXT_MILESTONES"] or "").split():
            self.steps.append({"step": f"core milestone {milestone}",
                               "result": "sql/updates/%s/ %s: no file (the script's quoted glob never expands)"
                                         % (milestone, "present" if milestone in dirs else "absent")})
        applied = 0
        for p, b in g(self.core, "sql/updates/mangos", "*_mangos_*.sql"):
            mm = re.match(rf"^{prefix}([0-9]*)_([0-9]*)", p.rsplit("/", 1)[1])
            if mm and (mm.group(1) + mm.group(2)) and int(mm.group(1) + mm.group(2)) > last:
                self.run(self.core, p, "core updates", b)
                applied += 1
        self.steps.append({"step": "core updates", "result": f"db at {req}: {applied} newer file(s) applied"})
        self.steps.append({"step": "ahbot", "result": "skipped (AHBOT=NO, default)"})
        # apply_full_dbc_data
        for p, b in g(self.core, "sql/base/dbc/original_data", "*.sql"):
            self.run(self.core, p, "dbc original_data", b)
        for p, b in g(self.core, "sql/base/dbc/cmangos_fixes", "*.sql"):
            self.run(self.core, p, "dbc cmangos_fixes", b)
        for p, b in g(self.core, "sql/scriptdev2", "*.sql"):
            self.run(self.core, p, "scriptdev2", b)
        self.run(self.db, f"ACID/acid_{exp_lc}.sql", "ACID")
        self.run(self.db, "utilities/cmangos_custom.sql", "custom")
        for p, b in g(self.db, "locales", "*.sql"):
            self.run(self.db, p, "locales", b)
        self.steps.append({"step": "dev", "result": "skipped (DEV_UPDATES=NO, default)"})

    def install_legacy(self):
        """Only what cmangos-review/outils/integration/loaddb.py loads (to compare with its caches): world = Full_DB,
        Updates/[0-9]*.sql, Updates/Instances/[0-9]*.sql, ACID/*.sql in byte order; spell = core
        original_data/Spell.sql then cmangos_fixes/*.sql by name (check_load/spells.py)."""
        self.settings = script_settings(self.db)
        g = lambda repo, d, pat: shell_glob(repo, d, pat, "C", [])  # noqa: E731
        self.run(self.db, f"Full_DB/{self.settings['FULLDB_FILE_ZIP']}", "full DB")
        for p, b in g(self.db, "Updates", "[0-9]*.sql"):
            self.run(self.db, p, "updates", b)
        for p, b in g(self.db, "Updates/Instances", "[0-9]*.sql"):
            self.run(self.db, p, "instances", b)
        for p, b in g(self.db, "ACID", "*.sql"):
            self.run(self.db, p, "ACID", b)
        self.run(self.core, "sql/base/dbc/original_data/Spell.sql", "dbc original_data")
        for p, b in g(self.core, "sql/base/dbc/cmangos_fixes", "*.sql"):
            self.run(self.core, p, "dbc cmangos_fixes", b)
        self.steps.append({"step": "legacy", "result": "loaddb.py steps only (comparison build)"})

    def _tree(self, repo: Repo, directory: str):
        out = []
        for line in repo._git("ls-tree", f"{repo.commit}:{directory}").splitlines():
            meta, name = line.split("\t", 1)
            out.append((f"{directory}/{name}", meta.split()[2]))
        return out


def mysql_type(c: Column) -> str:
    k = c.kind
    if k in ("enum", "set"):
        return c.base + "(" + ",".join(sql_literal(m) for m in c.members) + ")"
    t = c.sqlite_type().replace(" text", "")
    if c.kind == "int" and c.unsigned:
        t = c.base + " unsigned"
    return t


def finalize(eng: Engine, world: Path, spell: Path) -> dict:
    """Metadata tables, final schema (no load-time collation), indexes rebuilt, files compacted."""
    db = eng.db
    db.execute("BEGIN")
    for schema in ("main", "spell"):
        db.execute(f'CREATE TABLE {schema}."_mysql_tables" (table_name TEXT PRIMARY KEY, engine TEXT, charset TEXT, '
                   f'comment TEXT, auto_increment INTEGER, primary_key TEXT)')
        db.execute(f'CREATE TABLE {schema}."_mysql_columns" (table_name TEXT, ordinal INTEGER, column_name TEXT, '
                   f'column_type TEXT, nullable INTEGER, column_default TEXT, extra TEXT, charset TEXT, '
                   f'binary_collation INTEGER, comment TEXT, PRIMARY KEY (table_name, ordinal))')
        db.execute(f'CREATE TABLE {schema}."_mysql_keys" (table_name TEXT, key_name TEXT, kind TEXT, columns TEXT, '
                   f'PRIMARY KEY (table_name, key_name))')
    for t in eng.tables.values():
        s = t.schema
        db.execute(f'INSERT INTO {s}."_mysql_tables" VALUES (?,?,?,?,?,?)',
                   (t.name, t.engine, t.charset, t.comment, t.auto_inc, ",".join(t.pk)))
        for i, c in enumerate(t.columns, 1):
            d = None if c.default is NO_DEFAULT else ("NULL" if c.default is None else str(c.default))
            db.execute(f'INSERT INTO {s}."_mysql_columns" VALUES (?,?,?,?,?,?,?,?,?,?)',
                       (t.name, i, c.name, mysql_type(c), int(c.nullable), d,
                        "auto_increment" if c.auto_inc else c.extra, c.charset, int(c.binary), c.comment))
        for kind, keys in (("UNIQUE", t.uniques), ("KEY", t.indexes)):
            for k, cols in keys.items():
                db.execute(f'INSERT INTO {s}."_mysql_keys" VALUES (?,?,?,?)', (t.name, k, kind, ",".join(cols)))
        if t.pk:
            db.execute(f'INSERT INTO {s}."_mysql_keys" VALUES (?,?,?,?)', (t.name, "PRIMARY", "PRIMARY", ",".join(t.pk)))
    db.execute("COMMIT")
    db.execute("PRAGMA writable_schema=ON")
    for t in eng.tables.values():
        final = eng.create_sql(t, final=True).replace(f"CREATE TABLE {q(t.schema)}.", "CREATE TABLE ", 1)
        db.execute(f"UPDATE {t.schema}.sqlite_schema SET sql = ? WHERE type = 'table' AND name = ?", (final, t.name))
    db.execute("PRAGMA writable_schema=OFF")
    for schema in ("main", "spell"):
        v = db.execute(f"PRAGMA {schema}.schema_version").fetchone()[0]
        db.execute(f"PRAGMA {schema}.schema_version = {v + 1}")
    db.close()
    stats = {}
    for path in (world, spell):
        c = sqlite3.connect(str(path), isolation_level=None)
        c.execute("REINDEX")
        c.execute("VACUUM")
        ok = c.execute("PRAGMA quick_check").fetchone()[0]
        tables = [r[0] for r in c.execute("SELECT name FROM sqlite_schema WHERE type='table' AND name NOT LIKE "
                                          "'\\_mysql\\_%' ESCAPE '\\' ORDER BY name")]
        stats[path.name] = {"quick_check": ok, "tables": len(tables),
                            "rows": sum(c.execute(f"SELECT count(*) FROM {q(t)}").fetchone()[0] for t in tables)}
        c.close()
    return stats


def build(exp: str, collation: str, out: Path = OUT, refs: dict | None = None, legacy: bool = False) -> dict:
    t0 = time.time()
    out.mkdir(parents=True, exist_ok=True)
    world = out / f"{NAME[exp]}-world.sqlite"
    spell = out / f"{NAME[exp]}-spell.sqlite"
    wpart, spart = world.with_suffix(".sqlite.part"), spell.with_suffix(".sqlite.part")
    ins = Installer(exp, collation, wpart, spart, refs)
    if legacy:
        ins.install_legacy()
    else:
        ins.install()
    eng = ins.eng
    totals = {"files": len(ins.files), "statements": 0, "executed": 0, "fast_path": 0, "ignored": {}, "failed": 0,
              "rewrites": {}, "values_adjusted": {}}
    for f in ins.files:
        totals["statements"] += f["statements"]
        totals["executed"] += f["executed"]
        totals["fast_path"] += f["fast_path"]
        totals["failed"] += len(f["failed"])
        for key in ("ignored", "rewrites", "values_adjusted"):
            for k, v in f[key].items():
                totals[key][k] = totals[key].get(k, 0) + v
    ci = eng.ci_only_equal
    stats = finalize(eng, wpart, spart)
    os.replace(wpart, world)
    os.replace(spart, spell)
    for r in (ins.db, ins.core):
        r.close()
    return {
        "repos": {k: {"path": str(r.path), "commit": r.commit, "head": r.head, "read_from": "git objects of commit"}
                  for k, r in (("db", ins.db), ("core", ins.core))},
        "install_script": ins.settings,
        "outputs": {"world": str(world), "spell": str(spell),
                    "stats": {k.replace(".part", ""): v for k, v in stats.items()}},
        "totals": totals,
        "string_comparisons_equal_only_case_insensitively": {
            "count": ci, "by_statement": eng.ci_by_kind, "examples": eng.ci_examples,
            "note": "utf8_general_ci: strings equal for MySQL but not byte for byte; in INSERT / CREATE / ALTER they "
                    "only order index entries (no unique text key is involved, else the load would fail)"},
        "values_adjusted_examples": eng.conv.examples,
        "glob_order_depends_on_locale": ins.order_diffs,
        "steps": ins.steps,
        "files": ins.files,
        "seconds": round(time.time() - t0, 1),
    }


def _build(args):
    exp, collation, out, refs, legacy = args
    try:
        return exp, build(exp, collation, out, refs, legacy), None
    except Exception as e:                       # keep the other expansions going
        import traceback
        return exp, None, traceback.format_exc()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--exp", default="vtw", help="expansions to build, among v, t, w (default vtw)")
    ap.add_argument("--collation", default="C",
                    help="order of the shell globs of InstallFullDB.sh: C = byte order (default, fixes run after the data they fix, D28); en_US.UTF-8 = what a real install on such a locale gets, 3 upstream ordering bugs included")
    ap.add_argument("--jobs", type=int, default=3)
    ap.add_argument("--out", type=Path, default=OUT, help="output directory (default out/sources)")
    ap.add_argument("--ref", action="append", default=[], metavar="EXP:REPO=SHA",
                    help="read another commit than the snapshot, e.g. v:db=5d2fd8f7 (comparisons)")
    ap.add_argument("--legacy-steps", action="store_true",
                    help="only the files the legacy caches load (loaddb.py), to compare loaders on the same input")
    a = ap.parse_args(argv)
    exps = [e for e in "vtw" if e in a.exp]
    refs = {e: dict(SNAPSHOT[e]) for e in exps}
    for r in a.ref:
        m = re.fullmatch(r"([vtw]):(db|core)=([0-9a-f]{7,40})", r)
        if not m:
            ap.error(f"bad --ref {r!r}")
        refs.setdefault(m.group(1), dict(SNAPSHOT[m.group(1)]))[m.group(2)] = m.group(3)
    for e in exps:    # the snapshot commits missing locally are fetched from GitHub into out/repos/ (tools/sources.py)
        for kind in ("db", "core"):
            if refs[e][kind] == SNAPSHOT[e][kind]:
                src.fetch_commit(e, kind, src.SNAPSHOT_FULL[e][kind])
    OUT_ = a.out.resolve()
    t0 = time.time()
    manifest_path = OUT_ / "manifest.json"
    OUT_.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    if a.jobs > 1 and len(exps) > 1:
        import multiprocessing as mp
        with mp.get_context("fork").Pool(min(a.jobs, len(exps))) as pool:
            results = pool.map(_build, [(e, a.collation, OUT_, refs[e], a.legacy_steps) for e in exps])
    else:
        results = [_build((e, a.collation, OUT_, refs[e], a.legacy_steps)) for e in exps]
    rc = 0
    manifest.update({
        "generator": "generator/load_sources.py",
        "generator_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "generated": time.strftime("%Y-%m-%d %H:%M:%S"),
        "procedure": ("LEGACY STEPS ONLY (comparison build): " if a.legacy_steps else "") +
                     "InstallFullDB.sh of each DB repository, world database, default options "
                     f"({', '.join(f'{k}={v}' for k, v in OPTIONS.items())}); spell_template goes to <exp>-spell.sqlite",
        "shell_glob_collation": a.collation,
        "server_sql_mode": SERVER_SQL_MODE,
        "assumptions": ["client and connection character set utf8 (the dumps set it; UTF-8 files)",
                        "server sql_mode as above for the files that do not set it",
                        "NOW()/CURRENT_TIMESTAMP = commit time of the DB snapshot, RAND() seeded (none expected)"],
        "storage_rules": STORAGE_RULES,
        "translations": TRANSLATIONS,
    })
    manifest.setdefault("expansions", {})
    for exp, res, err in results:
        if err:
            print(f"{NAME[exp]}: FAILED\n{err}", file=sys.stderr)
            rc = 1
            continue
        manifest["expansions"][NAME[exp]] = res
        t = res["totals"]
        st = res["outputs"]["stats"]
        print(f"{NAME[exp]:8} {res['seconds']:6.1f}s  files {t['files']}  statements {t['statements']}  "
              f"executed {t['executed']} (fast {t['fast_path']})  ignored {sum(t['ignored'].values())}  "
              f"failed {t['failed']}  |  " + "  ".join(f"{k}: {v['tables']} tables {v['rows']} rows"
                                                        for k, v in st.items()))
        if t["failed"]:
            rc = 1
    manifest_path.write_text(json.dumps(manifest, indent=1, ensure_ascii=False) + "\n")
    print(f"total {time.time() - t0:.1f}s -> {manifest_path}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
