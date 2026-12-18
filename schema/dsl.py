"""Authoring aid for db/schema.sql (the SQL file is the source of truth).

Kinds:
  meta      no expansion_mask (registries, migrations, content-addressed tables)
  identity  PK only (FK target of a versioned entity)
  version   rows (key..., expansion_mask, attrs) PK (key..., expansion_mask)
  set       masked rows; PK given explicitly (whole-row key => mask not in PK)
  A         Pattern A base (existence mask) + generated <name>_override
"""
import hashlib

TABLES = []
DOMAINS = []
DROPPED_TABLES = []   # (table, reason)
MASK_CHECK = "CHECK (expansion_mask BETWEEN 1 AND 255)"


class C:
    def __init__(self, name, typ, null=False, default=None, src=None, fk=None, check=None, note=None, ovr=True):
        self.name, self.typ, self.null, self.default = name, typ, null, default
        self.src = src if isinstance(src, (list, tuple)) else ([src] if src else [])
        self.fk, self.check, self.note, self.ovr = fk, check, note, ovr


class T:
    def __init__(self, name, kind, cols, pk=None, src='', doc='', uniques=(), fks=(), checks=(),
                 drops=(), mask_after=None, indexes=()):
        self.name, self.kind, self.cols, self.pk = name, kind, list(cols), pk
        self.src, self.doc, self.uniques, self.fks, self.checks = src, doc, list(uniques), list(fks), list(checks)
        self.drops, self.indexes = list(drops), list(indexes)
        self.domain = DOMAINS[-1] if DOMAINS else ''
        if kind in ('version', 'set', 'A'):
            pos = len(pk) if (mask_after is None and pk and kind != 'set') else None
            if mask_after is not None:
                pos = [c.name for c in self.cols].index(mask_after) + 1
            if pos is None:
                pos = len([c for c in self.cols if c.name in (pk or [])])
            self.cols.insert(pos, C('expansion_mask', 'INTEGER', check=MASK_CHECK,
                                    note='expansion bits (1 vanilla, 2 tbc, 4 wotlk)', ovr=False))
            if kind == 'version':
                self.pk = list(pk) + ['expansion_mask']
        TABLES.append(self)


def domain(title):
    DOMAINS.append(title)


def drop_table(name, reason):
    DROPPED_TABLES.append((name, reason))


def r(fmt, a, b):
    return [fmt.format(i) for i in range(a, b + 1)]


def ixname(table, cols):
    n = 'ix_' + table + '__' + '_'.join(cols)
    if len(n) > 60:
        n = n[:51] + '_' + hashlib.sha1(n.encode()).hexdigest()[:8]
    return n


def coldef(c, override=False, bitword=None, typ=None):
    """Column definition; `typ` = the type as spelled by a server dialect (schema/dialects.py), default the model type."""
    s = f"    {c.name} {typ or c.typ}"
    if override:
        pass  # every override column is nullable
    elif not c.null:
        s += " NOT NULL"
    if c.default is not None and not override:
        s += f" DEFAULT {c.default}"
    if c.check and not override:
        s += f" {c.check}" if c.check.startswith('CHECK') else f" CHECK ({c.check})"
    return s


def table_fks(t):
    """[(local columns, table, referenced columns)]: column-level fk= first, then the table-level fks (DDL order)."""
    fks = []
    for c in t.cols:
        if c.fk:
            tab, col = c.fk.split('(')
            fks.append(([c.name], tab, [col.rstrip(')')]))
    for f in t.fks:
        fks.append(f)
    return fks


def table_indexes(t, fks):
    """Column lists of the CREATE INDEX of t: its declared indexes, then one per FK not already the prefix of the
    primary key, a UNIQUE or an earlier index (MariaDB needs one, PostgreSQL does not create it)."""
    idx_cols = []
    if t.pk:
        idx_cols.append(t.pk)
    idx_cols += [list(u) for u in t.uniques]
    extra = []
    for ix in t.indexes:
        extra.append(ix)
        idx_cols.append(ix)
    for lc, tab, rc in fks:
        if not any(ix[:len(lc)] == lc for ix in idx_cols):
            extra.append(lc)
            idx_cols.append(lc)
    return extra


def emit_table(t, out, override_of=None):
    lines = []
    cols = t.cols
    for c in cols:
        lines.append((coldef(c, override=override_of is not None), c))
    cons = []
    if t.pk:
        cons.append(f"    PRIMARY KEY ({', '.join(t.pk)})")
    for u in t.uniques:
        cons.append(f"    UNIQUE ({', '.join(u)})")
    fks = table_fks(t)
    for lc, tab, rc in fks:
        cons.append(f"    FOREIGN KEY ({', '.join(lc)}) REFERENCES {tab} ({', '.join(rc)})")
    for ck in t.checks:
        cons.append(f"    CHECK ({ck})")
    body = []
    items = [l for l, _ in lines] + cons
    for i, (l, c) in enumerate(lines):
        comma = ',' if i < len(items) - 1 else ''
        cm = ''
        if c.src:
            cm = '  -- <- ' + ', '.join(c.src)
            if c.note:
                cm += ' | ' + c.note
        elif c.note:
            cm = '  -- ' + c.note
        body.append(l + comma + cm)
    for j, l in enumerate(cons):
        comma = ',' if len(lines) + j < len(items) - 1 else ''
        body.append(l + comma)
    hdr = []
    if t.doc:
        for dl in t.doc.split('\n'):
            hdr.append('-- ' + dl if dl else '--')
    if t.src:
        hdr.append(f"-- source: {t.src}")
    for d in t.drops:
        hdr.append(f"-- x {d[0]}: {d[1]}")
    out.append('\n'.join(hdr + [f"CREATE TABLE {t.name} ("] + body + [");"]))
    for ix in table_indexes(t, fks):
        out.append(f"CREATE INDEX {ixname(t.name, ix)} ON {t.name} ({', '.join(ix)});")
    return fks


def override_bits(t, cand):
    """Frozen bits of the candidate columns of Pattern A table t (schema/override_bits.py, D50): {column: (word, bit)}.
    Fails on a candidate without a bit, a registry column that is not a candidate, a bit used twice or retired,
    a bit outside 0..62, or a word other than 1 / 2 (more than 126 overridable columns)."""
    import override_bits as OB
    reg = OB.BITS.get(t.name, {})
    retired = OB.RETIRED.get(t.name, {})
    names = [c.name for c in cand]
    used = {}
    for col, (w, b) in list(reg.items()) + list(retired.items()):
        if w not in (1, 2) or not 0 <= b <= 62:
            raise ValueError(f"override bit of {t.name}.{col} = ({w}, {b}): words 1..2, bits 0..62 (126 columns at most)")
        if (w, b) in used:
            raise ValueError(f"override bit ({w}, {b}) of {t.name} given to {used[(w, b)]} and {col}")
        used[(w, b)] = col
    missing = [n for n in names if n not in reg]
    if missing:
        free = [(w, b) for w in (1, 2) for b in range(63) if (w, b) not in used]
        hint = ", ".join(f"{n!r}: {free[i]}" if i < len(free) else f"{n!r}: NO FREE BIT" for i, n in enumerate(missing))
        raise ValueError(f"{t.name}: overridable columns without a frozen bit in schema/override_bits.py; add {hint}")
    stray = [n for n in reg if n not in names]
    if stray:
        raise ValueError(f"{t.name}: schema/override_bits.py gives a bit to non-candidate columns {stray} "
                         "(a dropped column moves to RETIRED)")
    return {n: reg[n] for n in names}


def override_table(t):
    """Pattern A: <t>_override(pk..., expansion_mask, override_mask[, override_mask_2], cols...).
    Bits from the frozen registry schema/override_bits.py (never from the column order)."""
    cand = [c for c in t.cols if c.name not in t.pk and c.name != 'expansion_mask' and c.ovr]
    frozen = override_bits(t, cand)
    words = max([w for w, _ in frozen.values()], default=1)
    ocols = [C(c.name, c.typ, src=None, fk=None, note=None) for c in t.cols if c.name in t.pk]
    ocols.append(C('expansion_mask', 'INTEGER', check=MASK_CHECK, note='expansions this override applies to'))
    ocols.append(C('override_mask', 'BIGINT', check='CHECK (override_mask >= 0)',
                   note='bit k set = the column of (mask_word 1, bit_index k) overridden (meta_override_column)'))
    if words > 1:
        ocols.append(C('override_mask_2', 'BIGINT', default='0', check='CHECK (override_mask_2 >= 0)',
                       note='bit k set = the column of (mask_word 2, bit_index k) overridden'))
    bits = []
    checks = []
    for c in cand:
        word, bit = frozen[c.name]
        word -= 1
        mcol = 'override_mask' if word == 0 else 'override_mask_2'
        val = 1 << bit
        # a single-column CHECK of the base column holds for its override value too (NULL passes)
        own = c.check if c.check and not c.check.startswith('CHECK') else None
        oc = C(c.name, c.typ, null=True, fk=c.fk, check=own)
        ocols.append(oc)
        if c.null:
            checks.append(f"{c.name} IS NULL OR ({mcol} & {val}) <> 0")
        else:
            checks.append(f"({c.name} IS NULL AND ({mcol} & {val}) = 0) OR ({c.name} IS NOT NULL AND ({mcol} & {val}) <> 0)")
        bits.append((t.name, c.name, word + 1, bit))
    mask_any = "override_mask > 0" if words == 1 else "override_mask > 0 OR override_mask_2 > 0"
    o = object.__new__(T)
    o.name, o.kind, o.cols, o.pk = t.name + '_override', 'override', ocols, t.pk + ['expansion_mask']
    o.src = f"generated from {t.name} (Pattern A, D19)"
    o.doc = (f"Pattern A override of {t.name}: one row per (key, expansion subset) whose values differ from the base row.\n"
             f"A column is overridden iff its bit is set in the override mask (NULL is then a real value).")
    o.uniques, o.checks, o.drops, o.indexes = [], [mask_any] + checks, [], []
    o.fks = [(t.pk, t.name, t.pk)]
    o.domain = t.domain
    return o, bits


# ------------------------------------------------------------------ capacity of integer columns (D34)
WIDE = set()   # 'table.column': integer column whose source domain exceeds a signed 32-bit INTEGER


def wide(names):
    WIDE.update(names.split())


def _fk_pairs(t):
    for c in t.cols:
        if c.fk:
            tab, col = c.fk.split('(')
            yield c.name, tab, col.rstrip(')')
    for lc, tab, rc in t.fks:
        yield from ((l, tab, r) for l, r in zip(lc, rc))


def finalize():
    """Apply WIDE (INTEGER -> BIGINT), then give every FK column the type of its key: MariaDB refuses a foreign key
    between INT and BIGINT, and the domain of a reference is the domain of the key it names (D34).
    Called once, at the end of the last model file."""
    cols = {(t.name, c.name): c for t in TABLES for c in t.cols}
    unknown = sorted(n for n in WIDE if tuple(n.split('.', 1)) not in cols)
    if unknown:
        raise ValueError(f"WIDE names unknown columns: {unknown}")
    for n in sorted(WIDE):
        c = cols[tuple(n.split('.', 1))]
        if c.typ not in ('INTEGER', 'BIGINT'):
            raise ValueError(f"WIDE {n}: {c.typ} is not an integer type")
        c.typ = 'BIGINT'
    changed = True
    while changed:
        changed = False
        for t in TABLES:
            for lc, tab, rc in _fk_pairs(t):
                a, b = cols[(t.name, lc)], cols.get((tab, rc))
                if b is not None and a.typ != b.typ and {a.typ, b.typ} == {'INTEGER', 'BIGINT'}:
                    a.typ = b.typ = 'BIGINT'      # both sides take the wider type
                    changed = True
