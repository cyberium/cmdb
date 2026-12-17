"""Read-only access to the C++ enums of the three cores, for checking the registry.

The registry (schema/flags/*.py) is the source of truth; this module only verifies it:
every enumerator name it quotes must exist in that core at the declared bit, and every
single-bit enumerator of a registered enum must be quoted somewhere. It also counts the
references of each enumerator outside its definition (server logic vs. scripts).

    members = enum_members("w", "UnitFlags")      # [(name, value), ...] in declaration order
    refs("w")["UNIT_FLAG_SWIMMING"]              # -> (core_lines, script_lines)
"""
from __future__ import annotations

import re
import sys
from collections import Counter
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import sources as src  # noqa: E402

_SKIP_DIRS = ("PlayerBot", "Playerbot")
_SCRIPT_DIR = "AI/ScriptDevAI"
_NUM = re.compile(r"\b(0x[0-9a-fA-F]+|\d+)[uUlL]*\b")
_IDENT = re.compile(r"\b[A-Za-z_]\w*")


def _files(exp: str):
    root = src.CORE_SRC[exp]
    for path in sorted(root.rglob("*")):
        if path.suffix not in (".h", ".hpp", ".cpp") or any(d in path.parts for d in _SKIP_DIRS):
            continue
        yield path, path.relative_to(root).as_posix()


@lru_cache(maxsize=None)
def _enum_index(exp: str) -> dict[str, tuple[str, str]]:
    """enum name -> (relative header, body text) for every named enum of the core."""
    out: dict[str, tuple[str, str]] = {}
    pat = re.compile(r"\benum\s+(?:class\s+)?(\w+)\s*(?::\s*[\w:]+\s*)?(?://[^\n]*\s*|/\*.*?\*/\s*)*\{(.*?)\}\s*;", re.S)
    for path, rel in _files(exp):
        if path.suffix not in (".h", ".hpp"):
            continue
        text = path.read_text(errors="replace")
        for m in pat.finditer(text):
            out.setdefault(m.group(1), (rel, m.group(2)))
    return out


def _eval(expr: str, known: dict[str, int]) -> int | None:
    expr = re.sub(r"\b(?:uint32|uint64|int32|int64)\s*\(", "(", expr)
    expr = re.sub(r"\b\w+::(\w+)", r"\1", expr)
    expr = _NUM.sub(lambda m: m.group(1), expr)

    def sub(m):
        name = m.group(0)
        if re.fullmatch(r"0x[0-9a-fA-F]+", name):
            return name
        return str(known[name]) if name in known else "@"
    expr = _IDENT.sub(sub, expr)
    if "@" in expr or not re.fullmatch(r"[0-9a-fA-Fx()|&<>~+\- ]+", expr):
        return None
    try:
        return int(eval(expr, {"__builtins__": {}}))  # noqa: S307 - restricted charset checked above
    except Exception:
        return None


_RESOLVING: set[str] = set()


@lru_cache(maxsize=None)
def _globals(exp: str) -> dict[str, int]:
    """Constants of every enum of the core resolved without cross-enum references (to resolve
    `SPELL_SCHOOL_MASK_FIRE = (1 << SPELL_SCHOOL_FIRE)`)."""
    out: dict[str, int] = {}
    for name in _enum_index(exp):
        _RESOLVING.add(name)
        try:
            for member, value in enum_members.__wrapped__(exp, name):
                if value is not None:
                    out.setdefault(member, value)
        finally:
            _RESOLVING.discard(name)
    return out


@lru_cache(maxsize=None)
def enum_members(exp: str, enum: str) -> tuple[tuple[str, int], ...]:
    """All enumerators of `enum` in the core of `exp`, with their resolved value (None if unknown)."""
    idx = _enum_index(exp)
    if enum not in idx:
        return ()
    _, body = idx[enum]
    body = re.sub(r"//[^\n]*|/\*.*?\*/", "", body, flags=re.S)
    known: dict[str, int] = dict(_globals(exp)) if enum not in _RESOLVING else {}
    out = []
    nxt = 0
    for item in body.split(","):
        item = item.strip()
        if not item:
            continue
        m = re.match(r"(\w+)\s*(?:=\s*(.+))?$", item, re.S)
        if not m:
            continue
        name, expr = m.group(1), m.group(2)
        value = nxt if expr is None else _eval(expr.strip(), known)
        if value is not None:
            known[name] = value
            nxt = value + 1
        out.append((name, value))
    return tuple(out)


def enum_header(exp: str, enum: str) -> str | None:
    hit = _enum_index(exp).get(enum)
    return hit[0] if hit else None


def single_bits(exp: str, enum: str) -> dict[int, list[str]]:
    """bit index -> enumerator names (aliases kept, declaration order) for single-bit values."""
    out: dict[int, list[str]] = {}
    for name, value in enum_members(exp, enum):
        if value and value > 0 and value & (value - 1) == 0:
            out.setdefault(value.bit_length() - 1, []).append(name)
    return out


def enum_values(exp: str, enum: str) -> dict[int, list[str]]:
    """value -> enumerator names, for enums of ids (Mechanics, ShapeshiftForm...)."""
    out: dict[int, list[str]] = {}
    for name, value in enum_members(exp, enum):
        if value is not None:
            out.setdefault(value, []).append(name)
    return out


@lru_cache(maxsize=None)
def _counters(exp: str) -> tuple[Counter, Counter]:
    core, scripts = Counter(), Counter()
    for path, rel in _files(exp):
        text = re.sub(r"//[^\n]*", "", path.read_text(errors="replace"))
        target = scripts if rel.startswith(_SCRIPT_DIR) else core
        target.update(_IDENT.findall(text))
        target.update(m.group(0) for m in re.finditer(r"\b\w+::\w+", text))
    return core, scripts


def refs(exp: str, name: str, enum: str | None = None) -> tuple[int, int]:
    """Occurrences of an enumerator outside its own definition: (server code, ScriptDevAI scripts).
    `enum` qualifies the members of an `enum class` (Enum::NAME)."""
    core, scripts = _counters(exp)
    key = f"{enum}::{name}" if enum and _is_enum_class(exp, enum) else name
    definition = 1 if key == name else 0
    return max(core[key] - definition, 0), scripts[key]


@lru_cache(maxsize=None)
def _is_enum_class(exp: str, enum: str) -> bool:
    hit = _enum_index(exp).get(enum)
    if not hit:
        return False
    text = (src.CORE_SRC[exp] / hit[0]).read_text(errors="replace")
    return re.search(r"\benum\s+class\s+" + re.escape(enum) + r"\b", text) is not None


if __name__ == "__main__":
    exp, enum = sys.argv[1], sys.argv[2]
    print(f"{enum} in {exp}: {enum_header(exp, enum)}")
    for name, value in enum_members(exp, enum):
        r = refs(exp, name, enum)
        print(f"  {name:48s} {str(value if value is None else hex(value)):>12}  refs core={r[0]} scripts={r[1]}")
