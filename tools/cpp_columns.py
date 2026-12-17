"""How each core reads a database column: loader, type, C++ name, and what the code compares it to.

Read-only, heuristic but explicit: every result says where it comes from (file:line), and a
column whose loader is not found is reported as such, never guessed.

    reads = column_reads("w", "creature_template")   # {column: Read}
    r = reads["NpcFlags"]
    r.loader      'storage' (SQLStorage, SELECT * in table order) | 'query' (SELECT list + fields[i])
    r.kind        int | uint | float | string | bool | u8 | u64      (format char or Field getter)
    r.names       C++ names receiving the value (struct member, or the variable / member assigned)
    r.ctype       declared type of the struct member (storage loaders)
    r.where       file:line of the loader
    u = uses("w", r)        # Uses: enumerators compared / cast / switched on, DBC stores looked up, unit factors
    s = signature("w", "creature_template", "NpcFlags")       # union of the reads of one core (+ declared enums)
    compare({e: signature(e, t, c) for e in "vtw"}, "vtw")    # [(alert kind, detail)] when the cores differ
    go_layout("w")[6][6]    # ('autoCloseTime', 'int32', comment): GameObjectInfo union (first union of GameObject.h)
    format_mismatch("t", "spell_template")    # 'source 189 columns, core format 186' (SELECT * would fail)

CLI: python3 -I tools/cpp_columns.py <table> [<column>] [-e vtw]  (a column: reads, uses and alerts).

Loaders understood:
  * SQLStorage / SQLHashStorage / SQLMultiStorage: `SELECT *`, one format char per column
    (src format: 'x' = column ignored), the struct members in declaration order (arrays and nested
    structs expanded, unions taken through their raw view); the struct is the T of `store.LookupEntry<T>`.
  * Query loaders: string literals `"SELECT a, b, t.c ..." FROM table` (pieces concatenated across
    comment lines), then `fields[i].GetXxx()` up to the next query of the file; `FROM %s` queries are
    attached to every table that has all the selected columns.
Uses of a C++ name: lines with `.name` / `->name` (members) or the bare name inside the loader
function (locals); on those lines: comparisons / bit tests / assignments with an enumerator,
`switch (...name)` case labels, `sXxxStore.LookupEntry(...name...)`, casts to an enum type,
multiplications / divisions by a constant.
AI/ScriptDevAI and PlayerBot are skipped (scripts, not loaders of the column).
"""
from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT))
import sources as src  # noqa: E402
from schema.flags import cpp as enums  # noqa: E402  (enum parser of the cores)

SKIP = ("PlayerBot", "Playerbot", "ScriptDevAI")
KIND_OF_FMT = {"i": "int", "f": "float", "s": "string", "l": "bool", "b": "u8", "L": "u64"}
KIND_OF_GETTER = {"GetUInt32": "uint", "GetInt32": "int", "GetUInt16": "uint", "GetInt16": "int", "GetUInt8": "u8",
                  "GetInt8": "int", "GetUInt64": "u64", "GetInt64": "int", "GetFloat": "float", "GetDouble": "float",
                  "GetBool": "bool", "GetString": "string", "GetCppString": "string"}
_COMMENT = re.compile(r"//[^\n]*|/\*.*?\*/", re.S)


@dataclass
class Read:
    loader: str                    # storage | query
    kind: str                      # normalized type read (see KIND_OF_*)
    names: tuple[str, ...]         # C++ names receiving the value
    where: str                     # file:line of the loader
    ctype: str = ""                # struct member type (storage)
    local: bool = False            # names are locals of the loader function (uses searched there only)
    scope: tuple[str, int, int] | None = None   # (file, start, end) of the loader function text
    struct: str = ""               # struct holding the member (storage loaders)
    casts: tuple[str, ...] = ()    # enum types the loader casts the value to


@dataclass
class Uses:
    enumerators: dict[str, int | None] = field(default_factory=dict)   # name -> value in this core
    stores: set[str] = field(default_factory=set)                      # DBC / SQL stores looked up
    casts: set[str] = field(default_factory=set)                       # enum types the value is cast to
    factors: set[str] = field(default_factory=set)                     # '*1000', '/IN_MILLISECONDS'...
    lines: list[str] = field(default_factory=list)                     # file:line of the use lines


# ------------------------------------------------------------------ source files

@lru_cache(maxsize=None)
def _files(exp: str) -> dict[str, str]:
    """relative path -> text (comments kept: line numbers must stay right) of src/game + src/shared."""
    out = {}
    game = src.CORE_SRC[exp]
    for root in (game, game.parent / "shared"):
        for path in sorted(root.rglob("*")):
            if path.suffix not in (".cpp", ".h", ".hpp") or any(s in path.parts or s in str(path) for s in SKIP):
                continue
            out[path.relative_to(game.parent).as_posix()] = path.read_text(errors="replace")
    return out


@lru_cache(maxsize=None)
def _nocomment(exp: str) -> dict[str, str]:
    """Same texts with comments blanked (newlines kept)."""
    return {p: _COMMENT.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), t) for p, t in _files(exp).items()}


def _line(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


@lru_cache(maxsize=None)
def constants(exp: str) -> dict[str, int]:
    """Enumerators, #define and integral constants of the core (name -> value)."""
    out = dict(enums._globals(exp))
    pat = re.compile(r"^\s*#define\s+(\w+)\s+\(?\s*(0x[0-9a-fA-F]+|\d+)[uUlL]*\s*\)?\s*$", re.M)
    pat2 = re.compile(r"\b(?:static\s+)?(?:const|constexpr)\s+(?:u?int\d+|int|size_t|unsigned)\s+(\w+)\s*=\s*(0x[0-9a-fA-F]+|\d+)")
    for t in _nocomment(exp).values():
        for m in pat.finditer(t):
            out.setdefault(m.group(1), int(m.group(2), 0))
        for m in pat2.finditer(t):
            out.setdefault(m.group(1), int(m.group(2), 0))
    return out


@lru_cache(maxsize=None)
def enumerator_owner(exp: str) -> dict[str, str]:
    """enumerator name -> enum name."""
    out = {}
    for name in enums._enum_index(exp):
        for member, _ in enums.enum_members(exp, name):
            out.setdefault(member, name)
    return out


def _eval_size(expr: str, exp: str) -> int | None:
    consts = constants(exp)
    e = re.sub(r"\b[A-Za-z_]\w*\b", lambda m: str(consts[m.group(0)]) if m.group(0) in consts else "@", expr)
    if "@" in e or not re.fullmatch(r"[\d+\-*/() ]+", e):
        return None
    try:
        return int(eval(e, {"__builtins__": {}}))  # noqa: S307 - digits and operators only
    except Exception:
        return None


# ------------------------------------------------------------------ structs

def _block(text: str, start: int) -> tuple[str, int]:
    """Body between the brace at/after `start` and its match."""
    i = text.index("{", start)
    depth = 0
    for j in range(i, len(text)):
        if text[j] == "{":
            depth += 1
        elif text[j] == "}":
            depth -= 1
            if depth == 0:
                return text[i + 1:j], j
    return text[i + 1:], len(text)


@lru_cache(maxsize=None)
def _struct_index(exp: str) -> dict[str, tuple[str, str]]:
    """struct name -> (file, body) (first definition)."""
    out = {}
    pat = re.compile(r"\bstruct\s+(\w+)\s*(?::[^{;]*)?\{")
    for p, t in _nocomment(exp).items():
        if not p.endswith((".h", ".hpp")):
            continue
        for m in pat.finditer(t):
            if m.group(1) not in out:
                body, _ = _block(t, m.end() - 1)
                out[m.group(1)] = (p, body)
    return out


def _strip_functions(body: str) -> str:
    """Remove nested {...} blocks that are function bodies; keep union / struct blocks."""
    out, i = [], 0
    while i < len(body):
        j = body.find("{", i)
        if j < 0:
            out.append(body[i:])
            break
        head = body[i:j]
        inner, end = _block(body, j)
        last = head.rstrip()
        if re.search(r"\b(union|struct)\s*\w*\s*$", last):
            out.append(head + "{" + inner + "}")
        else:
            out.append(head + ";")
        i = end + 1
    return "".join(out)


_PRIM = re.compile(r"^(?:const\s+)?(u?int(?:8|16|32|64)|float|double|bool|char|int|unsigned|ObjectGuid|uint64)\b")


def struct_members(exp: str, name: str, depth: int = 0) -> list[tuple[str, str]] | None:
    """Leaf members (path, type) of a struct in declaration order; arrays and nested structs expanded,
    unions taken through their largest member. None if the struct is unknown."""
    idx = _struct_index(exp)
    if name not in idx or depth > 4:
        return None
    return _members(exp, _strip_functions(idx[name][1]), depth)


def _members(exp: str, body: str, depth: int) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    i = 0
    while i < len(body):
        m = re.compile(r"\b(union|struct)\s*(\w*)\s*\{").search(body, i)
        stop = m.start() if m else len(body)
        out += _decls(exp, body[i:stop], depth)
        if not m:
            break
        inner, end = _block(body, m.end() - 1)
        tail = re.match(r"\s*(\w*)\s*((?:\[[^\]]+\])*)\s*;", body[end + 1:])
        sub = _members(exp, _strip_functions(inner), depth + 1)
        if m.group(1) == "union":
            # largest view; ties: the 'raw' one
            views = _union_views(exp, _strip_functions(inner), depth + 1)
            sub = max(views, key=lambda v: (len(v[1]), v[0] == "raw"))[1] if views else sub
        if tail:
            n = _array_len(tail.group(2), exp)
            prefix = tail.group(1)
            for k in range(n):
                for p, t in sub:
                    out.append(((f"{prefix}[{k}]." if n > 1 else (f"{prefix}." if prefix else "")) + p, t))
            i = end + 1 + tail.end()
        else:
            out += sub
            i = end + 1
    return out


def _union_views(exp: str, body: str, depth: int) -> list[tuple[str, list]]:
    views = []
    i = 0
    while i < len(body):
        m = re.compile(r"\bstruct\s*\w*\s*\{").search(body, i)
        if not m:
            break
        inner, end = _block(body, m.end() - 1)
        tail = re.match(r"\s*(\w*)\s*((?:\[[^\]]+\])*)\s*;", body[end + 1:])
        mem = _members(exp, _strip_functions(inner), depth + 1)
        views.append((tail.group(1) if tail else "", mem))
        i = end + 1 + (tail.end() if tail else 0)
    rest = re.sub(r"\bstruct\s*\w*\s*\{[^{}]*\}\s*\w*\s*;", "", body)
    for p, t in _decls(exp, rest, depth):
        views.append((p, [(p, t)]))
    return views


def _array_len(dims: str, exp: str) -> int:
    n = 1
    for d in re.findall(r"\[([^\]]+)\]", dims):
        v = _eval_size(d, exp)
        n *= v if v else 1
    return n


def _decls(exp: str, text: str, depth: int) -> list[tuple[str, str]]:
    out = []
    for st in text.split(";"):
        st = " ".join(st.split())
        st = re.sub(r"^(public|private|protected)\s*:\s*", "", st)
        if not st or "(" in st or re.match(r"(static|friend|typedef|using|enum|template)\b", st) or st.startswith("#"):
            continue
        st = re.sub(r"\s*=\s*[^,]+", "", st)          # default member initializers
        m = re.match(r"^((?:const\s+)?[\w:<>]+(?:\s+const)?\s*\**)\s*(.+)$", st)
        if not m:
            continue
        typ = m.group(1).strip()
        for dec in m.group(2).split(","):
            dm = re.match(r"^\s*(\**)\s*(\w+)\s*((?:\[[^\]]+\])*)\s*$", dec)
            if not dm:
                continue
            t = typ + dm.group(1)
            n = _array_len(dm.group(3), exp)
            sub = None if _PRIM.match(t) or "*" in t else struct_members(exp, t.replace("const ", "").strip(), depth + 1)
            for k in range(n):
                nm = f"{dm.group(2)}[{k}]" if n > 1 else dm.group(2)
                if sub:
                    out += [(f"{nm}.{p}", st_t) for p, st_t in sub]
                else:
                    out.append((nm, t))
    return out


# ------------------------------------------------------------------ storages

@lru_cache(maxsize=None)
def storages(exp: str) -> dict[str, dict]:
    """table -> {store, src, dst, struct, where}."""
    out = {}
    decl = re.compile(r"\bSQL\w*Storage\s+(\w+)\s*\(([^;]*?)\"(\w+)\"\s*\)\s*;")
    fmts = {}
    for p, t in _nocomment(exp).items():
        for m in re.finditer(r"\bchar\s+(\w+)\s*\[\s*\]\s*=\s*\"([^\"]*)\"", t):
            fmts[m.group(1)] = m.group(2)
    for p, t in _nocomment(exp).items():
        for m in decl.finditer(t):
            args = [a.strip() for a in m.group(2).split(",") if a.strip()]
            names = [a for a in args if a in fmts]
            if not names:
                continue
            srcf, dstf = fmts[names[0]], fmts[names[-1]]
            out[m.group(3)] = {"store": m.group(1), "src": srcf, "dst": dstf, "struct": None,
                               "where": f"{p}:{_line(t, m.start())}"}
    texts = _nocomment(exp)
    for table, d in out.items():
        cnt: dict[str, int] = {}
        pat = re.compile(r"\b" + d["store"] + r"\s*\.\s*\w+\s*<\s*(\w+)\s*>")
        for t in texts.values():
            for m in pat.finditer(t):
                cnt[m.group(1)] = cnt.get(m.group(1), 0) + 1
        if not cnt and table == "spell_template":
            cnt = {"SpellEntry": 1}
        if cnt:
            d["struct"] = max(cnt, key=cnt.get)
    return out


def _norm(name: str) -> str:
    name = re.sub(r"\[\d+\]", "", name).split(".")[-1]
    return re.sub(r"[^a-z]", "", name.lower()).rstrip("s")


def _align(cols: list[str], members: list[tuple[str, str]] | None, fmt: str) -> list[tuple[str, int]]:
    """(column, format index): by position when the counts agree, else by sequence alignment of the
    column names on the member names (a source column the core format does not have stays unmapped)."""
    if len(cols) == len(fmt) or not members:
        return [(c, i) for i, c in enumerate(cols) if i < len(fmt)]
    import difflib
    a = [_norm(c) for c in cols]
    b = [_norm(m) for m, _ in members[:len(fmt)]]
    out = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal" or (op == "replace" and i2 - i1 == j2 - j1):
            out += [(cols[i1 + k], j1 + k) for k in range(i2 - i1)]
    return out


def _slots(members: list[tuple[str, str]] | None, fmt: str) -> list[tuple[str, str]] | None:
    """Member of each format char: a uint64 member takes one 'L' or two 'i'; None if they do not fit."""
    if members is None:
        return None
    out, k = [], 0
    for name, ctype in members:
        if k >= len(fmt):
            break
        if re.search(r"\b(u?int64|ObjectGuid)\b", ctype) and fmt[k] != "L":
            out += [(name, ctype), (name, ctype)]
            k += 2
        else:
            out.append((name, ctype))
            k += 1
    return out[:len(fmt)] if len(out) >= len(fmt) else None


def format_mismatch(exp: str, table: str) -> str | None:
    """'source N columns, core format M' when SELECT * would not match the SQLStorage format."""
    st = storages(exp).get(table)
    if not st:
        return None
    n = len(source_columns(exp, table))
    return f"source {n} columns, core format {len(st['src'])}" if n and n != len(st["src"]) else None


@lru_cache(maxsize=None)
def source_columns(exp: str, table: str) -> list[str]:
    """Columns of the source table in MySQL order (SELECT * order)."""
    conn = src.connect(exp)
    for schema in ("main", "spell"):
        rows = conn.execute(f'SELECT column_name FROM "{schema}"._mysql_columns WHERE table_name = ? ORDER BY ordinal',
                            (table,)).fetchall()
        if rows:
            return [r[0] for r in rows]
    return []


# ------------------------------------------------------------------ queries

_STR = r'"(?:[^"\\]|\\.)*"'
_QUERY = re.compile(r'(' + _STR + r'(?:\s*(?://[^\n]*\n\s*)*' + _STR + r')*)')


@lru_cache(maxsize=None)
def queries(exp: str) -> list[dict]:
    """Every SELECT literal: {file, pos, line, cols: [(table or None, column)], tables, end}."""
    out = []
    for p, t in _files(exp).items():
        if not p.endswith(".cpp"):
            continue
        for m in _QUERY.finditer(t):
            pieces = re.findall(_STR, m.group(1))
            sql = "".join(x[1:-1] for x in pieces)
            if not re.match(r"\s*SELECT\b", sql, re.I) or not re.search(r"\bFROM\b", sql, re.I):
                continue
            out.append(_parse_select(sql, p, m.start(), _line(t, m.start())))
    out.sort(key=lambda q: (q["file"], q["pos"]))
    return out


def _split_top(s: str) -> list[str]:
    parts, depth, cur = [], 0, ""
    for ch in s:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    parts.append(cur)
    return [x.strip() for x in parts]


def _parse_select(sql: str, path: str, pos: int, line: int) -> dict:
    m = re.match(r"\s*SELECT\s+(?:DISTINCT\s+)?(.*?)\s+FROM\s+(.*)$", sql, re.I | re.S)
    sel, rest = (m.group(1), m.group(2)) if m else ("", "")
    aliases = {}
    tables = []
    for tm in re.finditer(r"(?:\bFROM\s+|\bJOIN\s+|^|,\s*)`?(%s|\w+)`?(?:\s+(?:AS\s+)?(?!ON\b|WHERE\b|LEFT\b|INNER\b|JOIN\b|ORDER\b|GROUP\b|RIGHT\b|LIMIT\b|USING\b)(\w+))?",
                          rest.split(" WHERE ")[0].split(" where ")[0], re.I):
        name = tm.group(1)
        if name.upper() in ("ON", "LEFT", "OUTER", "INNER", "JOIN", "AND", "OR", "AS"):
            continue
        if not tables or tm.group(0).lstrip().upper().startswith(("JOIN", "FROM")):
            tables.append(name)
            if tm.group(2):
                aliases[tm.group(2)] = name
            aliases[name] = name
    cols = []
    for item in _split_top(sel):
        item = re.sub(r"\s+AS\s+\w+$", "", item, flags=re.I).strip()
        im = re.fullmatch(r"`?(\w+)`?\.`?(\w+)`?", item)
        if im:
            cols.append((aliases.get(im.group(1), im.group(1)), im.group(2)))
            continue
        im = re.fullmatch(r"`?(\w+)`?", item)
        if im:
            cols.append((None, im.group(1)))
            continue
        inner = re.findall(r"\b(?:(\w+)\.)?`?([A-Za-z_]\w*)`?\b(?!\s*\()", item)
        inner = [(aliases.get(a, a) if a else None, c) for a, c in inner
                 if c.upper() not in ("AS", "NULL", "IFNULL", "COALESCE", "IF", "CASE", "WHEN", "THEN", "ELSE", "END", "DISTINCT")]
        cols.append(inner[0] if len(inner) == 1 else (None, "<expr>"))
    return {"file": path, "pos": pos, "line": line, "cols": cols, "tables": tables, "sql": sql}


_FIELD = re.compile(r"\b(\w+)\s*\[\s*([^\[\]]+?)\s*\]\s*\.\s*(Get\w+)\s*(?:<\s*(\w+)\s*>)?\s*\(")
_LHS = re.compile(r"([\w.\->\[\]\s]+?)\s*=\s*\(?\s*(?:static_cast\s*<\s*(\w+)\s*>\s*\(|(\w+)\s*\(\s*)?$")
_FOR = re.compile(r"\bfor\s*\(\s*(?:u?int\w*|int|auto|size_t|unsigned)?\s*(\w+)\s*=\s*(\w+)\s*;\s*\1\s*(<=?)\s*([\w\s+\-*]+?)\s*;")


def _indices(exp: str, text: str, pos: int, expr: str) -> list[int]:
    """Values of a field index expression: a literal, or `a + i * b` in a simple enclosing for loop."""
    expr = expr.strip()
    if re.fullmatch(r"\d+", expr):
        return [int(expr)]
    var = set(re.findall(r"\b[a-z_]\w*\b", expr))
    if len(var) != 1:
        return []
    v = var.pop()
    head = text[max(0, text.rfind("\n", 0, max(0, pos - 600))):pos]
    loops = [m for m in _FOR.finditer(head) if m.group(1) == v]
    if not loops:
        return []
    m = loops[-1]
    consts = constants(exp)
    lo = int(m.group(2)) if m.group(2).isdigit() else consts.get(m.group(2))
    hi = _eval_size(m.group(4), exp)
    if lo is None or hi is None or hi - lo > 64:
        return []
    if m.group(3) == "<=":
        hi += 1
    out = []
    for i in range(lo, hi):
        e = re.sub(r"\b" + v + r"\b", str(i), expr)
        val = _eval_size(e, exp)
        if val is None:
            return []
        out.append(val)
    return out


@lru_cache(maxsize=None)
def _field_uses(exp: str) -> dict[str, list[tuple[int, int, str, str, int, str, str]]]:
    """file -> [(pos, index, getter, lhs, line, cast, array variable)] of `fields[i].GetXxx()`."""
    out = {}
    for p, t in _nocomment(exp).items():
        if not p.endswith(".cpp"):
            continue
        hits = []
        for m in _FIELD.finditer(t):
            bol = t.rfind("\n", 0, m.start()) + 1
            lm = _LHS.search(t[bol:m.start()])
            lhs, cast = "", ""
            if lm and not re.search(r"[=!<>]$", lm.group(1).strip()):
                lhs, cast = lm.group(1).strip(), lm.group(2) or lm.group(3) or ""
            for i in _indices(exp, t, m.start(), m.group(2)):
                hits.append((m.start(), i, m.group(3) + (f"<{m.group(4)}>" if m.group(4) else ""), lhs,
                             _line(t, m.start()), cast, m.group(1)))
        out[p] = hits
    return out


@lru_cache(maxsize=None)
def _field_functions(exp: str) -> dict[str, list[tuple[str, int, int, str]]]:
    """function / class name -> [(file, start, end, Field* parameter)] of definitions taking a `Field*`."""
    out: dict[str, list] = {}
    pat = re.compile(r"\b(?:\w+::)?(\w+)\s*\(\s*Field\s*\*\s*(\w+)\s*\)\s*(?:const\s*)?(?::[^{;]*)?\{")
    for p, t in _nocomment(exp).items():
        if not p.endswith(".cpp"):
            continue
        for m in pat.finditer(t):
            _, end = _block(t, m.end() - 1)
            out.setdefault(m.group(1), []).append((p, m.start(), end, m.group(2)))
    return out


def _function_end(text: str, pos: int) -> int:
    """End of the top-level function containing pos (next line starting with '}' at column 0)."""
    m = re.compile(r"^\}", re.M).search(text, pos)
    return m.end() if m else len(text)


def _lhs_name(lhs: str) -> tuple[str, bool]:
    """'uint32 entry' -> ('entry', local) ; 'data.mapid' -> ('mapid', member) ; 'm_x[i]' -> ('m_x', member)."""
    lhs = re.sub(r"\[[^\]]*\]", "", lhs).strip()
    if not lhs:
        return "", False
    toks = re.split(r"\s+", lhs)
    last = toks[-1]
    if "." in last or "->" in last:
        return re.split(r"\.|->", last)[-1], False
    return last, len(toks) > 1


# ------------------------------------------------------------------ reads of a table

@lru_cache(maxsize=None)
def table_reads(exp: str, table: str) -> dict[str, list[Read]]:
    """column -> every Read of it by the core of `exp` (storage first, then queries)."""
    out: dict[str, list[Read]] = {}
    st = storages(exp).get(table)
    cols = source_columns(exp, table)
    if st:
        members = _slots(struct_members(exp, st["struct"]) if st["struct"] else None, st["dst"])
        for c, i in _align(cols, members, st["src"]):
            sch = st["src"][i]
            if sch in "xX":
                continue
            dch = st["dst"][i] if i < len(st["dst"]) else sch
            name, ctype = (members[i] if members else ("", ""))
            kind = KIND_OF_FMT.get(dch, dch)
            if dch == "i":
                kind = "int" if re.match(r"(const\s+)?int", ctype) else "uint"
            out.setdefault(c, []).append(Read("storage", kind, (name,) if name else (), st["where"], ctype,
                                              struct=st["struct"] or ""))
    texts = _nocomment(exp)
    by_file: dict[str, list[dict]] = {}
    for q in queries(exp):
        by_file.setdefault(q["file"], []).append(q)
    colmap = {c.lower(): c for c in cols}           # MySQL column names are case-insensitive
    for p, ql in by_file.items():
        for k, q in enumerate(ql):
            named = [c for _, c in q["cols"] if c != "<expr>"]
            hit = table in q["tables"] or ("%s" in q["tables"] and colmap and named and all(c.lower() in colmap for c in named))
            if not hit:
                continue
            nxt = ql[k + 1]["pos"] if k + 1 < len(ql) else len(texts[p])
            fend = _function_end(texts[p], q["pos"])
            end = min(nxt, fend)
            start = texts[p].rfind("\n}", 0, q["pos"])
            scopes = [(p, q["pos"], end, None)]
            # the row handed to a constructor / function taking a Field* (new Quest(fields))
            for m in re.finditer(r"\b(?:new\s+)?(\w+)\s*\(\s*(\w*[fF]ields\w*)\s*\)", texts[p][q["pos"]:end]):
                scopes += [(f, a, b, var) for f, a, b, var in _field_functions(exp).get(m.group(1), [])]
            for f, a, b, var in scopes:
                for pos, i, getter, lhs, line, cast, arr in _field_uses(exp).get(f, []):
                    if not a < pos < b or (var and arr != var) or i >= len(q["cols"]):
                        continue
                    tbl, c = q["cols"][i]
                    c = colmap.get(c.lower())
                    if c is None or tbl not in (None, table, "%s"):
                        continue
                    if tbl is None and q["tables"] and q["tables"][0] not in (table, "%s"):
                        continue
                    name, local = _lhs_name(lhs)
                    base = re.sub(r"<.*", "", getter)
                    sc = (p, max(start, 0), fend) if f == p and var is None else (f, a, b)
                    out.setdefault(c, []).append(Read("query", KIND_OF_GETTER.get(base, base), (name,) if name else (),
                                                      f"{f}:{line}", local=local, scope=sc,
                                                      casts=(cast,) if cast in enums._enum_index(exp) else ()))
    return out


# ------------------------------------------------------------------ uses of a read

@lru_cache(maxsize=None)
def _member_index(exp: str) -> dict[str, list[tuple[str, int, str]]]:
    """member name -> lines with `.name` or `->name` (comments removed)."""
    out: dict[str, list] = {}
    pat = re.compile(r"(?:\.|->)\s*([A-Za-z_]\w*)\b(?!\s*\()")
    for p, t in _nocomment(exp).items():
        for k, ln in enumerate(t.split("\n")):
            for name in set(pat.findall(ln)):
                out.setdefault(name, []).append((p, k + 1, ln))
    return out


@lru_cache(maxsize=None)
def accessors(exp: str, struct: str) -> tuple[frozenset, frozenset]:
    """(variable names declared as `struct` pointers / references, methods returning one)."""
    vars_, methods = set(), set()
    s = re.escape(struct)
    pv = re.compile(r"\b" + s + r"\s*(?:const\s*)?[*&]\s*(?:const\s+)?(\w+)\s*(?=[=;,)])")
    pv2 = re.compile(r"\bauto\s*(?:const\s*)?[*&]?\s*(\w+)\s*=\s*[\w.:\->]*\s*(?:LookupEntry|GetEntry)\s*<\s*" + s + r"\s*>")
    pm = re.compile(r"\b" + s + r"\s*(?:const\s*)?\*\s*(?:\w+::)?(\w+)\s*\(")
    for t in _nocomment(exp).values():
        if struct not in t:
            continue
        vars_.update(pv.findall(t))
        vars_.update(pv2.findall(t))
        methods.update(pm.findall(t))
    methods.discard("operator")
    return frozenset(vars_), frozenset(methods)


def _use_lines(exp: str, r: Read) -> list[tuple[str, int, str, str]]:
    """(file, line number, line text, leaf name) of the lines using the C++ names of a Read."""
    out = []
    texts = _nocomment(exp)
    for name in r.names:
        leaf = re.sub(r"\[\d+\]", "", name).split(".")[-1]
        if not leaf:
            continue
        if r.local and r.scope:
            p, a, b = r.scope
            t = texts[p]
            pat = re.compile(r"(?<![.\w>])" + re.escape(leaf) + r"\b")
            base = _line(t, a)
            for k, ln in enumerate(t[a:b].split("\n")):
                if pat.search(ln):
                    out.append((p, base + k, ln, leaf))
            continue
        lines = _member_index(exp).get(leaf, ())
        if r.struct:
            vs, ms = accessors(exp, r.struct)
            top = re.sub(r"\[\d+\]", "", name).split(".")[0]
            acc = []
            if vs:
                acc.append(r"\b(?:" + "|".join(map(re.escape, sorted(vs))) + r")\s*(?:\.|->)\s*" + re.escape(top) + r"\b")
            if ms:
                acc.append(r"\b(?:" + "|".join(map(re.escape, sorted(ms))) + r")\s*\([^()]*\)\s*(?:\.|->)\s*" + re.escape(top) + r"\b")
            if acc:
                pat = re.compile("|".join(acc))
                lines = [x for x in lines if pat.search(x[2])]
        out += [(p, n, ln, leaf) for p, n, ln in lines]
    return out


_OP = r"(?:==|!=|<=|>=|<|>|&|\||=(?!=)|\+|-)"
_CONST = r"[A-Z][A-Z0-9_]{2,}"
_NUMC = r"0x[0-9a-fA-F]+|\d+(?:\.\d+)?f?"
_UNIT = re.compile(r"(0x10000|65536|IN_MILLISECONDS|MINUTE|HOUR|DAY|\bms\b|millisec\w*|\bsec\w*|\bminutes?\b|\bhours?\b|"
                   r"\bdays?\b|percent|%|\byards?\b|\bcopper\b|\bsilver\b|\bradians?\b|\bdegrees?\b|\b255\b|1/\d+)", re.I)


def declaration_comment(exp: str, name: str, struct: str = "") -> str:
    """Trailing comment of the declaration of member `name` (in `struct` if given)."""
    leaf = re.sub(r"\[\d+\]", "", name).split(".")[-1]
    pat = re.compile(r"^\s*(?:const\s+)?[\w:<>]+\s*\**\s*" + re.escape(leaf) + r"\b[^;\n]*;[ \t]*//([^\n]*)", re.M)
    files = _files(exp)
    if struct and struct in _struct_index(exp):
        hdr = _struct_index(exp)[struct][0]
        m = pat.search(files[hdr])
        return m.group(1).strip() if m else ""
    for p, t in files.items():
        if p.endswith((".h", ".hpp")) and leaf in t:
            m = pat.search(t)
            if m:
                return m.group(1).strip()
    return ""


def unit_hints(comment: str) -> frozenset:
    return frozenset(h.lower().rstrip("s") for h in _UNIT.findall(comment))


def uses(exp: str, r: Read, max_lines: int = 4000) -> Uses:
    """What the code of `exp` does with the value of a Read (see module doc)."""
    u = Uses()
    consts = constants(exp)
    owner = enumerator_owner(exp)
    known_enums = set(enums._enum_index(exp))
    texts = _nocomment(exp)
    for p, n, ln, name in _use_lines(exp, r)[:max_lines]:
        nm = re.escape(name)
        ref = r"(?:[\w\]\)]\s*(?:\.|->)\s*)?" + nm + r"\b(?:\s*\[[^\]]*\])?"
        found = set()
        for m in re.finditer(ref + r"\s*" + _OP + r"\s*\(?\s*(?:\w+::)?(" + _CONST + r")\b", ln):
            found.add(m.group(1))
        for m in re.finditer(r"\b(" + _CONST + r")\s*" + _OP + r"\s*\(?\s*[\w.\->\[\]()]*?" + ref, ln):
            found.add(m.group(1))
        for c in found:
            if c in owner:
                u.enumerators[c] = consts.get(c)
        for m in re.finditer(r"\b(s\w+(?:Store|Storage|Template|Cones)\w*)\s*\.\s*(?:LookupEntry|GetEntry)\s*(?:<\s*\w+\s*>)?\s*\(\s*[^;]*?\b" + nm + r"\b", ln):
            u.stores.add(m.group(1))
        for m in re.finditer(r"\b(Get\w+?(?:Template|Proto|Info|Entry|Data))\s*\(\s*[\w.\->\[\]]*\b" + nm + r"\s*\)", ln):
            u.stores.add(m.group(1))
        for m in re.finditer(r"(?:static_cast\s*<\s*(\w+)\s*>\s*\(|\(\s*(\w+)\s*\)\s*|\b(\w+)\s*\()\s*[\w.\->\[\]]*\b" + nm + r"\b", ln):
            t = m.group(1) or m.group(2) or m.group(3)
            if t in known_enums:
                u.casts.add(t)
        for m in re.finditer(ref + r"\s*([*/])\s*(" + _CONST + "|" + _NUMC + r")\b", ln):
            u.factors.add(m.group(1) + m.group(2))
        for m in re.finditer(r"\b(" + _CONST + "|" + _NUMC + r")\s*\*\s*" + ref, ln):
            u.factors.add("*" + m.group(1))
        if re.search(r"\bswitch\s*\(\s*[^)]*\b" + nm + r"\b", ln):
            t = texts[p]
            pos = _offset(t, n) + ln.find("switch")
            try:
                body, _ = _block(t, pos)
            except ValueError:
                body = ""
            for c in re.findall(r"\bcase\s+(?:\w+::)?(" + _CONST + r")\s*:", body):
                if c in owner:
                    u.enumerators[c] = consts.get(c)
        u.lines.append(f"{p}:{n}")
    return u


def _offset(text: str, line: int) -> int:
    pos = 0
    for _ in range(line - 1):
        pos = text.index("\n", pos) + 1
    return pos


# ------------------------------------------------------------------ gameobject data layout

@lru_cache(maxsize=None)
def go_layout(exp: str) -> dict[int, dict[int, tuple[str, str, str]]]:
    """{go type: {data index: (field, C++ type, declaration comment)}} from the GameObjectInfo union."""
    text = _files(exp)["game/Entities/GameObject.h"]
    out = {}
    for m in re.finditer(r"//\s*(\d+)\s+GAMEOBJECT_TYPE_\w+[^\n]*\n\s*struct\s*\{(.*?)\}\s*\w+;", text, re.S):
        fields = []
        for line in m.group(2).split("\n"):
            mm = re.match(r"\s*((?:u?int32|float))\s+(\w+)(?:\[(\d+)\])?\s*;\s*(?://(.*))?", line)
            if mm:
                fields += [(mm.group(2), mm.group(1), (mm.group(4) or "").strip())] * int(mm.group(3) or 1)
        out.setdefault(int(m.group(1)), dict(enumerate(fields)))   # first union = the data0..23 view
    return out


def go_layout_alerts(index: int) -> list[tuple[str, str]]:
    """Alerts for gameobject_template.data<index>: field name or unit hint differing between cores, per type."""
    out = []
    lay = {e: go_layout(e) for e in "vtw"}
    for t in sorted(set().union(*(set(x) for x in lay.values()))):
        f = {e: lay[e].get(t, {}).get(index) for e in "vtw"}
        f = {e: x for e, x in f.items() if x}
        if len({x[0] for x in f.values()}) > 1:
            out.append(("layout", f"type {t}: " + " ".join(f"{e}={x[0]}" for e, x in f.items())))
        hints = {e: unit_hints(x[2]) for e, x in f.items()}
        if len(set(hints.values())) > 1 and len({x[0] for x in f.values()}) == 1:
            out.append(("unit", f"type {t} {next(iter(f.values()))[0]}: " + " ".join(f"{e}:{'/'.join(sorted(h)) or '-'}" for e, h in hints.items())))
    return out


# ------------------------------------------------------------------ signature and comparison

@dataclass
class Sig:
    """How one core reads one column (union of its loaders)."""
    reads: list[Read]
    kinds: set[str] = field(default_factory=set)
    names: set[str] = field(default_factory=set)
    enum_types: set[str] = field(default_factory=set)
    enumerators: dict[str, int | None] = field(default_factory=dict)
    stores: set[str] = field(default_factory=set)
    factors: set[str] = field(default_factory=set)
    units: frozenset = frozenset()
    lines: int = 0


def signature(exp: str, table: str, column: str, enum_types: tuple[str, ...] = ()) -> Sig | None:
    """None when the core of `exp` does not read the column. `enum_types`: enums known to hold the value
    (declared by the caller when the code never compares the column, e.g. a value sent to the client)."""
    rs = table_reads(exp, table).get(column)
    if not rs:
        return None
    sig = Sig(rs)
    sig.enum_types.update(t for t in enum_types if t in enums._enum_index(exp))
    known = set(enums._enum_index(exp))
    owner = enumerator_owner(exp)
    for r in rs:
        sig.kinds.add(r.kind)
        sig.names.update(re.sub(r"\[\d+\]", "", n).split(".")[-1] for n in r.names)
        ct = re.sub(r"\bconst\b|\*", "", r.ctype).strip()
        if ct in known:
            sig.enum_types.add(ct)
        sig.enum_types.update(r.casts)
        u = uses(exp, r)
        sig.enumerators.update(u.enumerators)
        sig.enum_types.update(u.casts)
        sig.stores.update(u.stores)
        sig.factors.update(u.factors)
        sig.lines += len(u.lines)
        for n in r.names:
            sig.units |= unit_hints(declaration_comment(exp, n, r.struct))
    sig.owners = {owner[e] for e in sig.enumerators if e in owner}
    return sig


def enum_def(exp: str, enum: str) -> dict[str, int]:
    return {n: v for n, v in enums.enum_members(exp, enum) if v is not None}


def compare(sigs: dict[str, Sig | None], present: str) -> list[tuple[str, str]]:
    """Alerts (kind, detail) when the cores reading a column differ. `present`: expansions whose source has it."""
    out = []
    read = {e: s for e, s in sigs.items() if s}
    if not read:
        return out
    unread = [e for e in present if e not in read]
    if unread and len(read) < len(present):
        out.append(("reader", f"read by {''.join(read)}, not by {''.join(unread)}"))
    es = list(read)
    if len({frozenset(s.kinds) for s in read.values()}) > 1:
        out.append(("type", " ".join(f"{e}:{'/'.join(sorted(read[e].kinds))}" for e in es)))
    # enumerators of the same name with another value; values compared under other names
    names = {}
    for e in es:
        for n, v in read[e].enumerators.items():
            names.setdefault(n, {})[e] = v
    diff = sorted(n for n, d in names.items() if len(d) > 1 and len(set(d.values())) > 1)
    if diff:
        out.append(("enum-value", "; ".join(f"{n} " + " ".join(f"{e}={names[n][e]}" for e in names[n]) for n in diff[:6])))
    # enum types: definitions compared between cores
    types = set().union(*(s.enum_types | getattr(s, "owners", set()) for s in read.values()))
    for t in sorted(types):
        defs = {e: enum_def(e, t) for e in es}
        defs = {e: d for e, d in defs.items() if d}
        if len(defs) < 2:
            continue
        bad = []
        ex = list(defs)
        for i in range(len(ex)):
            for j in range(i + 1, len(ex)):
                a, b = defs[ex[i]], defs[ex[j]]
                for n in sorted(a.keys() & b.keys()):
                    if a[n] != b[n]:
                        bad.append(f"{n} {ex[i]}={a[n]} {ex[j]}={b[n]}")
                va = {v: n for n, v in a.items()}
                vb = {v: n for n, v in b.items()}
                for v in sorted(va.keys() & vb.keys()):
                    na = {n for n, x in a.items() if x == v}
                    nb = {n for n, x in b.items() if x == v}
                    if not na & nb:
                        bad.append(f"{v}: {ex[i]}={'|'.join(sorted(na))} {ex[j]}={'|'.join(sorted(nb))}")
        if bad:
            out.append(("enum-def", f"{t}: " + "; ".join(bad[:4]) + (f" (+{len(bad) - 4})" if len(bad) > 4 else "")))
    owners = {e: frozenset(getattr(read[e], "owners", set())) for e in es if getattr(read[e], "owners", set())}
    if len(set(owners.values())) > 1:
        common = frozenset.intersection(*owners.values())
        if not common:
            out.append(("enum-type", " ".join(f"{e}:{'/'.join(sorted(o))}" for e, o in owners.items())))
    stores = {e: frozenset(read[e].stores) for e in es}
    if len(set(stores.values())) > 1:
        out.append(("store", " ".join(f"{e}:{'/'.join(sorted(s)) or '-'}" for e, s in stores.items())))
    factors = {e: frozenset(read[e].factors) for e in es}
    if len(set(factors.values())) > 1:
        out.append(("factor", " ".join(f"{e}:{'/'.join(sorted(s)) or '-'}" for e, s in factors.items())))
    units = {e: read[e].units for e in es}
    if len(set(units.values())) > 1:
        out.append(("unit", " ".join(f"{e}:{'/'.join(sorted(s)) or '-'}" for e, s in units.items())))
    return out


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="How each core reads the columns of a table")
    ap.add_argument("table")
    ap.add_argument("column", nargs="?")
    ap.add_argument("-e", default="vtw")
    a = ap.parse_args()
    if a.column:
        sigs = {}
        for e in a.e:
            s = sigs[e] = signature(e, a.table, a.column)
            if not s:
                print(f"== {e}: not read")
                continue
            for r in s.reads:
                print(f"== {e}: {r.loader} {r.kind} {r.ctype} {','.join(r.names)} @{r.where}")
            print(f"   enum types={sorted(s.enum_types)} owners={sorted(s.owners)} stores={sorted(s.stores)} "
                  f"factors={sorted(s.factors)} units={sorted(s.units)} lines={s.lines}")
            print(f"   enumerators={dict(sorted(s.enumerators.items()))}"[:600])
        for k, d in compare(sigs, a.e):
            print(f"ALERT {k}: {d}"[:400])
    else:
        for e in a.e:
            reads = table_reads(e, a.table)
            print(f"== {e}: {len(reads)} columns read" + (f" ({format_mismatch(e, a.table)})" if format_mismatch(e, a.table) else ""))
            for c, rs in reads.items():
                for r in rs:
                    print(f"  {c}: {r.loader} {r.kind} {r.ctype} {','.join(r.names)} @{r.where}")
