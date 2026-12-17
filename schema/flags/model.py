"""Model of the semantic flag registry (D7, D20): declarative tables -> bijective converters.

A *domain* is one semantic flag column of cmdb (e.g. ``creature_template.npc_flags``). Its
flags are declared as a text table, one line per semantic flag::

    # sem  name          v     t     w     status        meaning
      7    vendor        2     7     7     mapped        Sells items {v:VENDOR}
      -    guard_custom  28    -     -     deprecated_noop  Old custom guard flag ...

Columns:
  sem     semantic bit (0..62, stable once published) or ``-`` when the flag is never stored
          (statuses derived / deprecated_noop / reserved).
  name    snake_case semantic name, unique in the domain.
  v t w   projection into each expansion:
            ``N``          bit N of the domain's main legacy field in that expansion
                           (for an ``enum`` field: the legacy value N),
            ``Field:N``    bit N of another legacy field of the domain,
            ``A+B``        several projections (mirrors: all written, read as OR, mismatches counted),
            ``-``          absent from this expansion: setting it for this expansion is an error,
            ``~``          absent but inert: may be set (shared canonical row), never projected,
            ``…@status``   status override for this expansion only.
  status  mapped | client_only | derived | deprecated_noop | reserved (see STATUSES).
  meaning free text; ``{v:NAME t:NAME w:NAME}`` lists the enumerator names when they differ
          from the domain default (``prefix + NAME.upper()``), ``{-}`` when no core names it.

Every (expansion, legacy field, legacy bit) appears in at most one line: the per-expansion mapping
is a bijection on the stored bits. A legacy bit set in the data that appears in no line makes
``to_semantic`` raise (D7: no bit lost silently).

A legacy column may feed two domains (``Field.mask``: the bits this domain owns, ``Field.shared``:
the domain owning the others), e.g. ``UnitFlags`` 0x1000 is the PvP flag of ``pvp_flags`` in 1.12 /
2.4.3 (D31 Q2). A domain without any legacy field in an expansion follows ``Domain.absent`` (D31 Q1):
``inert`` (the column does not apply: nothing projected, no override) or ``reject`` (exact: the value
of that expansion holds no flag).
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field

EXPANSIONS = ("v", "t", "w")
MAX_BIT = 62  # D20: bits 0..62 of a signed 64-bit column

STATUSES = {
    "mapped": "stored; meaning known, read by the server of that expansion and/or sent to its client",
    "client_only": "stored; never read by the server, sent as is to the client (or DBC mirror)",
    "derived": "never stored: runtime state computed by the core; set in legacy data = error",
    "deprecated_noop": "never stored: no effect in that expansion (server and client); dropped at import, counted",
    "reserved": "never stored: enumerator without meaning and without data; set in legacy data = error",
}
STORED = frozenset({"mapped", "client_only"})


class FlagError(ValueError):
    """A legacy or semantic value the registry cannot convert without losing information."""


@dataclass(frozen=True)
class Field:
    """One legacy column feeding a domain in one expansion."""
    table: str                 # legacy table (spell tables are 'spell.spell_template')
    column: str
    kind: str = "bits"         # bits | bool (0/1 column) | enum (value = id of one flag, 0 = none)
    #                            | enum0 (value = id of one flag, 0 included: exactly one flag)
    signed: bool = False       # legacy storage is a signed 32-bit integer (bit 31 -> negative)
    null_value: int | None = None  # legacy sentinel meaning "inherit / not set" <-> semantic None
    mask: int | None = None    # legacy bits owned by this domain (None: all); the others belong to `shared`
    shared: str | None = None  # domain owning the other bits of this legacy column

    def owned(self, raw: int) -> int:
        return raw if self.mask is None else raw & self.mask


@dataclass(frozen=True)
class Proj:
    field: str                 # legacy column name (key of Domain.fields[exp])
    bit: int                   # legacy bit (enum fields: legacy value)


@dataclass
class Flag:
    sem: int | None
    name: str
    status: str                # default status
    meaning: str
    proj: dict[str, tuple[Proj, ...]]      # exp -> projections ((): absent)
    inert: frozenset[str]                  # exps where the flag is absent but tolerated
    exp_status: dict[str, str]             # exp -> status override
    enum_names: dict[str, tuple[str, ...]] | None  # exp -> declared enumerator names (None = default)

    def status_in(self, exp: str) -> str:
        return self.exp_status.get(exp, self.status)

    def stored_in(self, exp: str) -> bool:
        return self.sem is not None and bool(self.proj.get(exp)) and self.status_in(exp) in STORED


@dataclass
class Domain:
    name: str                  # cmdb column, e.g. 'creature_template.npc_flags'
    fields: dict[str, dict[str, Field]]    # exp -> {legacy column: Field}; first = main field
    enums: dict[str, tuple[str, ...]]      # exp -> C++ enums naming the legacy bits (checked by tests)
    prefix: str                # default enumerator prefix
    client: str                # where/how the legacy value reaches the client (or 'server only')
    notes: str
    coverage: bool = True      # every enumerator of `enums` must be quoted (False: column is not an enum mask)
    id_offset: int | None = None  # id masks: enumerator value = legacy bit + id_offset
    absent: str = "inert"      # expansion without legacy field (D31 Q1): inert (does not apply) | reject (exact: 0)
    full_null: bool = False    # D20 masks: a value holding every flag of full_mask (default: every stored flag) -> None
    empty_null: bool = False   # D20 masks: a non-null legacy value without any flag of full_mask -> None (core resets it)
    full_mask: dict[str, int] | None = None  # D20 masks: semantic bits meaning "every playable race / class" per exp
    nullable: bool = False     # NULL allowed in cmdb without legacy sentinel (no source row, e.g. spell_elixir)
    flags: list[Flag] = field(default_factory=list)
    # derived lookups
    by_name: dict[str, Flag] = field(default_factory=dict)
    by_sem: dict[int, Flag] = field(default_factory=dict)
    legacy_map: dict[tuple[str, str, int], Flag] = field(default_factory=dict)  # (exp, field, bit)

    # --- conversion -------------------------------------------------------------------------

    def main_field(self, exp: str) -> str | None:
        f = self.fields.get(exp)
        return next(iter(f)) if f else None

    def applies(self, exp: str) -> bool:
        """False when the column does not exist in this expansion and is inert there (D31 Q1)."""
        return exp in self.fields or self.absent == "reject"

    def inert_in(self, exp: str) -> bool:
        return not self.applies(exp)

    def to_semantic(self, exp: str, legacy: dict[str, int | None], dropped: Counter | None = None) -> int | None:
        """Legacy values of this expansion -> semantic value. Bits of deprecated_noop flags are
        dropped (and counted in `dropped` as (domain, exp, flag name)); any other unknown,
        derived or reserved bit raises FlagError. All fields at their null sentinel -> None.
        D20 masks (full_null / empty_null): a value equivalent to "no restriction" -> None
        (counted as (domain, exp, ':all') / (domain, exp, ':none'))."""
        fields = self.fields.get(exp)
        if not fields:
            return 0
        if self.is_null(exp, legacy):
            return None
        return self.canonical(exp, self.to_bits(exp, legacy, dropped), legacy, dropped)

    def is_null(self, exp: str, legacy: dict[str, int | None]) -> bool:
        fields = self.fields.get(exp, {})
        sentinel = [col for col, f in fields.items() if f.null_value is not None]
        return bool(sentinel) and all(legacy.get(col) == fields[col].null_value for col in sentinel)

    def playable_mask(self, exp: str) -> int:
        """D20 masks: the semantic bits whose union means "every playable race / class" in this expansion
        (full_mask when declared, else every stored flag)."""
        if self.full_mask is not None:
            return self.full_mask.get(exp, 0)
        return self.relevant_mask(exp)

    def canonical(self, exp: str, value: int, legacy: dict[str, int | None], dropped: Counter | None = None) -> int | None:
        """D20 masks: the value meaning "no restriction" in this expansion becomes None: full_null, every playable
        flag set (other stored bits included: proven without effect, schema/capability_flags.MASK_ALL_PROOF);
        empty_null, a non-null legacy value without any playable flag (the core resets it to 0 = all)."""
        full = self.playable_mask(exp)
        if self.full_null and full and value & full == full:
            if dropped is not None:
                dropped[(self.name, exp, ":all")] += 1
            return None
        if self.empty_null and not value & self.playable_mask(exp) and any(legacy.values()):
            if dropped is not None:
                dropped[(self.name, exp, ":none")] += 1
            return None
        return value

    def to_bits(self, exp: str, legacy: dict[str, int | None], dropped: Counter | None = None) -> int:
        """Semantic bits of legacy values (no sentinel, no D20 canonical form)."""
        fields = self.fields.get(exp)
        value = 0
        seen: dict[str, set[str]] = {}
        for col, f in fields.items():
            raw = legacy.get(col)
            if raw is None:
                continue
            raw = int(raw)
            if f.kind in ("enum", "enum0"):
                bits = [] if raw == 0 and f.kind == "enum" else [raw]
            else:
                if raw < 0:
                    if not f.signed:
                        raise FlagError(f"{self.name}: {exp}.{col} = {raw} is negative")
                    raw &= 0xFFFFFFFF
                raw = f.owned(raw)
                bits = [b for b in range(64) if raw >> b & 1]
                if f.kind == "bool" and raw not in (0, 1):
                    raise FlagError(f"{self.name}: {exp}.{col} = {raw} is not 0/1")
            for b in bits:
                fl = self.legacy_map.get((exp, col, b))
                if fl is None:
                    what = "value" if f.kind in ("enum", "enum0") else "bit"
                    raise FlagError(f"{self.name}: {exp}.{col} {what} {b} has no status in the registry")
                st = fl.status_in(exp)
                if st == "deprecated_noop":
                    if dropped is not None:
                        dropped[(self.name, exp, fl.name)] += 1
                    continue
                if st not in STORED:
                    raise FlagError(f"{self.name}: {exp}.{col} bit {b} is {fl.name} ({st}): not storable")
                value |= 1 << fl.sem
                seen.setdefault(fl.name, set()).add(col)
        # mirrors: a flag with several projections must be set in all of them
        if dropped is not None:
            for name, cols in seen.items():
                fl = self.by_name[name]
                if len(fl.proj.get(exp, ())) > 1 and len(cols) != len({p.field for p in fl.proj[exp]}):
                    dropped[(self.name, exp, name + ":mirror_mismatch")] += 1
        return value

    def round_trip_problems(self, exp: str, legacy: dict[str, int | None]) -> list[str]:
        """Checks to_legacy(to_semantic(x)) == x on the owned bits, every difference being a dropped
        deprecated_noop bit (rule R-FLAG-NOOP) or the D20 canonical form. Empty list = exact or explained."""
        fields = self.fields.get(exp)
        if not fields or self.is_null(exp, legacy):
            return []
        back = self.to_legacy(exp, self.to_bits(exp, legacy))
        problems = []
        for c, f in fields.items():
            raw = legacy.get(c)
            old, new = int(raw or 0), int(back[c] or 0)
            if f.kind in ("enum", "enum0"):
                if old != new and not (new == 0 and (fl := self.legacy_map.get((exp, c, old))) is not None
                                       and fl.status_in(exp) == "deprecated_noop"):
                    problems.append(f"{self.name}: {exp}.{c} {old} -> {new}")
                continue
            if f.signed:
                old, new = old & 0xFFFFFFFF, new & 0xFFFFFFFF
            old, new = f.owned(old), f.owned(new)
            for b in range(64):
                if (old ^ new) >> b & 1:
                    fl = self.legacy_map.get((exp, c, b))
                    if not (old >> b & 1) or fl is None or fl.status_in(exp) != "deprecated_noop":
                        problems.append(f"{self.name}: {exp}.{c} bit {b}: {old:#x} -> {new:#x}")
                        break
        return problems

    def to_legacy(self, exp: str, value: int | None) -> dict[str, int | None]:
        """Semantic value -> legacy values of this expansion (absent and inert flags are not projected)."""
        fields = self.fields.get(exp)
        if not fields:
            return {}
        if value is None:
            return {col: f.null_value for col, f in fields.items()}
        out = {col: 0 for col in fields}
        enum_set: dict[str, list[int]] = {}
        for fl in self.flags:
            if fl.sem is None or not (value >> fl.sem & 1) or not fl.stored_in(exp):
                continue
            for p in fl.proj[exp]:
                f = fields[p.field]
                if f.kind in ("enum", "enum0"):
                    enum_set.setdefault(p.field, []).append(p.bit)
                else:
                    out[p.field] |= 1 << p.bit
        for col, f in fields.items():
            ids = enum_set.get(col, [])
            if len(ids) > 1 or (f.kind == "enum0" and not ids):
                raise FlagError(f"{self.name}: {exp}.{col} holds exactly one value, got {ids}")
            if ids:
                out[col] = ids[0]
        for col, f in fields.items():
            if f.signed and out[col] >= 1 << 31:
                out[col] -= 1 << 32
        return out

    # --- validation ---------------------------------------------------------------------------

    def allowed_mask(self, exp: str) -> int:
        """Semantic bits a value of this expansion may hold (projected or inert)."""
        m = 0
        for fl in self.flags:
            if fl.sem is not None and (fl.stored_in(exp) or exp in fl.inert or self.inert_in(exp)):
                m |= 1 << fl.sem
        return m

    def absent_policy(self, fl: "Flag", exp: str) -> str | None:
        """None if the flag is projected into exp, else 'inert' (tolerated, never projected) or 'reject'."""
        if fl.proj.get(exp):
            return None
        return "inert" if exp in fl.inert or self.inert_in(exp) else "reject"

    def relevant_mask(self, exp: str) -> int:
        """Semantic bits that reach the legacy projection of this expansion (compare overrides on these)."""
        m = 0
        for fl in self.flags:
            if fl.stored_in(exp):
                m |= 1 << fl.sem
        return m

    def validate(self, exp: str, value: int | None) -> list[str]:
        """Problems of a semantic value for one expansion (empty list = valid)."""
        if value is None:
            ok = self.nullable or self.inert_in(exp) or any(f.null_value is not None for f in self.fields.get(exp, {}).values())
            return [] if ok else [f"{self.name}: NULL not allowed in {exp}"]
        problems = []
        if value < 0 or value >> (MAX_BIT + 1):
            problems.append(f"{self.name}: value {value} outside bits 0..{MAX_BIT}")
        extra = value & ~self.allowed_mask(exp)
        for b in range(MAX_BIT + 1):
            if extra >> b & 1:
                fl = self.by_sem.get(b)
                why = "undefined" if fl is None else ("absent from " + exp)
                problems.append(f"{self.name}: bit {b} ({fl.name if fl else '?'}) {why}")
        for col, f in self.fields.get(exp, {}).items():
            if f.kind in ("enum", "enum0"):
                n = sum(1 for fl in self.flags if fl.stored_in(exp) and value >> fl.sem & 1
                        and any(p.field == col for p in fl.proj[exp]))
                if n > 1 or (f.kind == "enum0" and n == 0):
                    problems.append(f"{self.name}: {exp}.{col} is a single value, {n} flags set")
        return problems

    def names(self, value: int) -> list[str]:
        return [self.by_sem[b].name for b in sorted(self.by_sem) if value >> b & 1]

    def from_names(self, names) -> int:
        return sum(1 << self.by_name[n].sem for n in names)


# --- parsing of the declarative tables ---------------------------------------------------------

_CELL = re.compile(r"^(?:(\w+):)?(\d+)$")


def _parse_cell(cell: str, main: str | None) -> tuple[tuple[Proj, ...], bool, str | None]:
    status = None
    if "@" in cell:
        cell, status = cell.split("@", 1)
    if cell in ("-", "~"):
        return (), cell == "~", status
    projs = []
    for part in cell.split("+"):
        m = _CELL.match(part)
        if not m:
            raise ValueError(f"bad cell {cell!r}")
        projs.append(Proj(m.group(1) or main, int(m.group(2))))
    return tuple(projs), False, status


def _parse_names(meaning: str) -> tuple[str, dict[str, tuple[str, ...]] | None]:
    m = re.search(r"\{([^}]*)\}\s*$", meaning)
    if not m:
        return meaning, None
    body = m.group(1).strip()
    text = meaning[: m.start()].rstrip()
    if body == "-":
        return text, {}
    names: dict[str, tuple[str, ...]] = {}
    for item in body.split():
        exps, _, ns = item.partition(":") if ":" in item else ("".join(EXPANSIONS), "", item)
        for e in exps:
            names[e] = () if ns == "-" else tuple(n for n in ns.split("|") if n)
    return text, names


def domain(name: str, *, fields: dict[str, list[Field]], enums: dict[str, tuple[str, ...]] | None = None,
           prefix: str = "", client: str = "server only", notes: str = "", rows: str = "",
           coverage: bool = True, id_offset: int | None = None, absent: str = "inert",
           full_null: bool = False, empty_null: bool = False, nullable: bool = False,
           full_mask: dict[str, int] | None = None) -> Domain:
    if absent not in ("inert", "reject"):
        raise ValueError(f"{name}: absent policy {absent!r}")
    d = Domain(name=name,
               fields={e: {f.column: f for f in fl} for e, fl in fields.items() if fl},
               enums=enums or {}, prefix=prefix, client=client, notes=notes.strip(),
               coverage=coverage, id_offset=id_offset, absent=absent, full_null=full_null, empty_null=empty_null,
               nullable=nullable, full_mask=full_mask)
    for lineno, line in enumerate(rows.strip("\n").splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(None, 6)
        if len(parts) < 6:
            raise ValueError(f"{name}: line {lineno}: {line!r}")
        sem_s, fname, cv, ct, cw, status = parts[:6]
        meaning, enum_names = _parse_names(parts[6] if len(parts) > 6 else "")
        if status not in STATUSES:
            raise ValueError(f"{name}: {fname}: unknown status {status}")
        proj, inert, exp_status = {}, set(), {}
        for e, cell in zip(EXPANSIONS, (cv, ct, cw)):
            p, is_inert, st = _parse_cell(cell, d.main_field(e))
            proj[e] = p
            if is_inert:
                inert.add(e)
            if st:
                if st not in STATUSES:
                    raise ValueError(f"{name}: {fname}: unknown status {st}")
                exp_status[e] = st
        sem = None if sem_s == "-" else int(sem_s)
        fl = Flag(sem, fname, status, meaning, proj, frozenset(inert), exp_status, enum_names)
        _add(d, fl)
    return d


def _add(d: Domain, fl: Flag) -> None:
    if fl.name in d.by_name:
        raise ValueError(f"{d.name}: duplicate name {fl.name}")
    if fl.sem is not None:
        if not 0 <= fl.sem <= MAX_BIT:
            raise ValueError(f"{d.name}: {fl.name}: semantic bit {fl.sem} outside 0..{MAX_BIT}")
        if fl.sem in d.by_sem:
            raise ValueError(f"{d.name}: semantic bit {fl.sem} used by {d.by_sem[fl.sem].name} and {fl.name}")
        d.by_sem[fl.sem] = fl
    any_stored = any(fl.status_in(e) in STORED for e in EXPANSIONS if fl.proj.get(e))
    if any_stored and fl.sem is None:
        raise ValueError(f"{d.name}: {fl.name} is stored but has no semantic bit")
    for e, projs in fl.proj.items():
        for p in projs:
            if e not in d.fields or p.field not in d.fields[e]:
                raise ValueError(f"{d.name}: {fl.name}: field {p.field} unknown in {e}")
            f = d.fields[e][p.field]
            if f.mask is not None and f.kind == "bits" and not f.mask >> p.bit & 1:
                raise ValueError(f"{d.name}: {fl.name}: {e}.{p.field} bit {p.bit} outside the owned mask {f.mask:#x}")
            key = (e, p.field, p.bit)
            if key in d.legacy_map:
                raise ValueError(f"{d.name}: {e}.{p.field} bit {p.bit} mapped twice "
                                 f"({d.legacy_map[key].name}, {fl.name})")
            d.legacy_map[key] = fl
    d.by_name[fl.name] = fl
    d.flags.append(fl)


def identity_rows(bits: dict[int, tuple[str, str]], exps: str = "vtw", status: str = "mapped") -> str:
    """Rows for a domain whose legacy bit k is semantic bit k in every expansion of `exps`:
    {bit: (name, meaning)}. Used by the id-mask domains (bit k = id k + 1)."""
    lines = []
    for b, (n, meaning) in sorted(bits.items()):
        cells = [str(b) if e in exps else "-" for e in EXPANSIONS]
        lines.append(f"{b} {n} {' '.join(cells)} {status} {meaning}")
    return "\n".join(lines)
