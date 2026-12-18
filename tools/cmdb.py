#!/usr/bin/env python3
"""Compact audit commands over the cmdb sources (3 world DBs, 3 spell DBs, 3 cores).

Every command prints a short summary by default; raise -n to see more.
In SQL, the spell DB of each expansion is attached as schema `spell`
(e.g. `spell.spell_template`).

    python3 -I tools/cmdb.py sql "SELECT COUNT(*) FROM creature WHERE id = 0"
    python3 -I tools/cmdb.py presence item_template entry --list 2
    python3 -I tools/cmdb.py diff creature_template "Entry = 29"
    python3 -I tools/cmdb.py drift creature_template Entry
    python3 -I tools/cmdb.py refs MovementTemplateId
    python3 -I tools/cmdb.py bits creature_template NpcFlags
    python3 -I tools/cmdb.py orphans creature_template.LootId creature_loot_template.entry
    python3 -I tools/cmdb.py ddl db/schema.sql
    python3 -I tools/cmdb.py sources-diff -e v --table npc_vendor -n 5
    python3 -I tools/cmdb.py db-diff old/cmdb.sqlite out/cmdb.sqlite -n 3
    python3 -I tools/cmdb.py locales --table creature_template_locale --cmdb out/cmdb.sqlite
"""
from __future__ import annotations

import argparse
import re
import sqlite3
import struct
import subprocess
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sources as src  # noqa: E402

MASK_LABEL = {1: "v", 2: "t", 3: "v+t", 4: "w", 5: "v+w", 6: "t+w", 7: "v+t+w"}


# --- formatting --------------------------------------------------------------

def fmt(value, width: int = 48) -> str:
    if value is None:
        return "NULL"
    if isinstance(value, float):
        return f"{value:.6g}"
    text = str(value).replace("\r", "").replace("\n", "\\n").replace("\t", " ")
    return text if len(text) <= width else text[: width - 1] + "…"


def f32(value):
    """Floats are compared as the cores and the client see them: 32-bit."""
    if isinstance(value, float):
        try:
            return struct.unpack("f", struct.pack("f", value))[0]
        except (OverflowError, struct.error):
            return value
    return value


def filled(value) -> bool:
    return value is not None and value != 0 and value != ""


def print_rows(names, rows, limit, more):
    print("\t".join(names))
    for row in rows[:limit]:
        print("\t".join(fmt(v) for v in row))
    if more:
        print(f"… (more than {limit} rows)")


def exps(args) -> list[str]:
    return [e for e in src.EXPANSIONS if e in args.exp]


# --- commands ----------------------------------------------------------------

def cmd_sql(args):
    """Run one query on each expansion; a single value prints as one line."""
    results = {}
    for e in exps(args):
        try:
            cur = src.connect(e).execute(args.query)
            rows = cur.fetchmany(args.n + 1)
            names = [d[0] for d in cur.description or []]
            results[e] = (names, rows)
        except sqlite3.Error as err:
            results[e] = err
    scalar = all(not isinstance(r, Exception) and len(r[1]) == 1 and len(r[0]) == 1
                 for r in results.values())
    if scalar:
        print("  ".join(f"{e}={fmt(r[1][0][0])}" for e, r in results.items()))
        return
    for e, r in results.items():
        if isinstance(r, Exception):
            print(f"== {e}: ERROR {r}")
            continue
        names, rows = r
        print(f"== {e} ({len(rows) if len(rows) <= args.n else str(args.n) + '+'} rows)")
        print_rows(names, rows, args.n, len(rows) > args.n)


def cmd_presence(args):
    """Expansion presence mask of each distinct key: m5 = in v and w, not in t."""
    masks: dict = {}
    for e in exps(args):
        conn = src.connect(e)
        if not src.columns(conn, args.table):
            print(f"{e}: table {args.table} absent")
            continue
        where = f" WHERE {args.where}" if args.where else ""
        for (key,) in conn.execute(f"SELECT DISTINCT {args.key} FROM {args.table}{where}"):
            masks[key] = masks.get(key, 0) | src.BIT[e]
    count = Counter(masks.values())
    print(f"{len(masks)} keys  " + "  ".join(
        f"{MASK_LABEL[m]}={count.get(m, 0)}" for m in range(1, 8)))
    if args.list:
        keys = sorted((k for k, m in masks.items() if m == args.list), key=str)
        print(f"mask {args.list} ({MASK_LABEL[args.list]}): {len(keys)} keys")
        print(" ".join(fmt(k) for k in keys[: args.n]) + (" …" if len(keys) > args.n else ""))


def cmd_diff(args):
    """One entity across expansions; only the columns that differ unless --all."""
    data = {}
    for e in exps(args):
        conn = src.connect(e)
        if not src.columns(conn, args.table):
            data[e] = None
            continue
        cur = conn.execute(f"SELECT * FROM {args.table} WHERE {args.where}")
        data[e] = ([d[0] for d in cur.description], cur.fetchmany(args.n + 1))
    multi = any(d and len(d[1]) > 1 for d in data.values())
    if multi:
        for e, d in data.items():
            print(f"== {e}" + ("" if d else ": table absent"))
            if d:
                print_rows(d[0], d[1], args.n, len(d[1]) > args.n)
        return
    order: list[str] = []
    rows = {}
    for e in reversed(list(data)):  # wotlk column order first
        d = data[e]
        if d and d[1]:
            rows[e] = dict(zip(d[0], d[1][0]))
            order += [c for c in d[0] if c not in order]
        else:
            rows[e] = None
    cols = list(data)
    print("column\t" + "\t".join(cols))
    print("(row)\t" + "\t".join("yes" if rows[e] else "—" for e in cols))
    shown = 0
    for c in order:
        vals = [rows[e].get(c, "∅") if rows[e] else "—" for e in cols]
        # A column missing from an expansion (∅) is not a data difference.
        present = [f32(v) for v in vals if v not in ("—", "∅")]
        if args.all or len(set(map(repr, present))) > 1:
            print(c + "\t" + "\t".join(fmt(v) if v not in ("—", "∅") else v for v in vals))
            shown += 1
    if not shown:
        print("(identical on all columns)")


def cmd_drift(args):
    """Per column: fill rate and number of differing values between expansions."""
    keycols = [k.strip() for k in args.key.split(",")]
    data, cols = {}, {}
    for e in exps(args):
        conn = src.connect(e)
        cols[e] = src.columns(conn, args.table)
        if not cols[e]:
            print(f"{e}: table {args.table} absent")
            continue
        cur = conn.execute(f"SELECT * FROM {args.table}")
        names = [d[0] for d in cur.description]
        idx = [names.index(k) for k in keycols]
        rows, dup = {}, 0
        for row in cur:
            key = tuple(row[i] for i in idx)
            dup += key in rows
            rows[key] = dict(zip(names, row))
        data[e] = rows
        if dup:
            print(f"{e}: {dup} duplicate keys on ({args.key}), last row kept")
    present = [e for e in data]
    pairs = [(a, b) for a, b in (("v", "t"), ("v", "w"), ("t", "w")) if a in data and b in data]
    all_cols: list[str] = []
    for e in reversed(present):  # wotlk column order first
        all_cols += [c for c in cols[e] if c not in all_cols and c not in keycols]
    print("rows " + "  ".join(f"{e}={len(data[e])}" for e in present) + "  common keys " +
          "  ".join(f"{a}&{b}={len(data[a].keys() & data[b].keys())}" for a, b in pairs))
    stats = []
    for c in all_cols:  # '-' = column absent from that expansion (or pair)
        fill = [sum(filled(r[c]) for r in data[e].values()) if c in cols[e] else "-" for e in present]
        diffs = []
        for a, b in pairs:
            if c in cols[a] and c in cols[b]:
                keys = data[a].keys() & data[b].keys()
                diffs.append(sum(f32(data[a][k][c]) != f32(data[b][k][c]) for k in keys))
            else:
                diffs.append("-")
        stats.append((c, fill, diffs))
    stats.sort(key=lambda s: -sum(d for d in s[2] if d != "-"))
    print("column\t" + "\t".join(f"fill_{e}" for e in present) + "\t" +
          "\t".join(f"{a}!={b}" for a, b in pairs))
    for c, fill, diffs in stats[: args.n]:
        print(c + "\t" + "\t".join(map(str, fill)) + "\t" + "\t".join(map(str, diffs)))
    if len(stats) > args.n:
        rest = stats[args.n:]
        nodiff = [s[0] for s in rest if not any(d for d in s[2] if d != "-")]
        print(f"… {len(rest)} more columns, {len(nodiff)} without any difference: "
              + ", ".join(nodiff[:15]) + (" …" if len(nodiff) > 15 else ""))


def cmd_refs(args):
    """Where a name is used in the three cores (src/game only)."""
    flag = ["-E"] if args.regex else ["-w", "-F"]
    for e in exps(args):
        root = src.CORE_SRC[e]
        out = subprocess.run(
            ["grep", "-rnI", *flag, "--include=*.cpp", "--include=*.h", "-e", args.name, str(root)],
            capture_output=True, text=True).stdout.splitlines()
        files = {line.split(":", 1)[0] for line in out}
        print(f"== {e}: {len(out)} lines in {len(files)} files")
        for line in out[: args.n]:
            path, num, code = line.split(":", 2)
            print(f"  {Path(path).relative_to(root)}:{num}: {fmt(code.strip(), 110)}")


def cmd_bits(args):
    """Rows having each bit set, per expansion (one line per bit set somewhere): flag-column census."""
    table, column = args.table, args.column
    extra = f" WHERE ({args.where})" if args.where else ""
    counts: dict[str, list[int]] = {}
    totals: dict[str, str] = {}
    for e in exps(args):
        conn = src.connect(e)
        if column not in src.columns(conn, table):
            totals[e] = "absent"
            continue
        sums = ", ".join(f'SUM(("{column}" >> {b}) & 1)' for b in range(64))
        row = conn.execute(f'SELECT COUNT(*), SUM("{column}" < 0), {sums} FROM {table}{extra}').fetchone()
        totals[e] = f"{row[0]} rows" + (f", {row[1]} negative" if row[1] else "")
        counts[e] = [int(v or 0) for v in row[2:]]
    print("  ".join(f"{e}: {t}" for e, t in totals.items()))
    for b in range(64):
        cells = {e: c[b] for e, c in counts.items()}
        if any(cells.values()):
            print(f"  bit {b:2d}  0x{1 << b:<10x}" + "".join(f"  {e}={n:<7d}" for e, n in cells.items()))


def cmd_selects(args):
    """How each core loads a table: SELECT statements and SQLStorage declarations (src/game, src/shared)."""
    sel = re.compile(r'"((?:SELECT|select)\b[^"]*)"((?:\s*"[^"]*")*)')
    storage = re.compile(r'SQL\w*Storage\s+\w+\s*\(([^;]*?)"(\w+)"\s*\)')
    table = re.compile(r"\bFROM\s+`?(\w+)`?", re.I)
    for e in exps(args):
        found, storages = [], []
        for root in (src.CORE_SRC[e], src.CORE_SRC[e].parent / "shared"):
            for path in sorted(root.rglob("*")):
                if path.suffix not in (".cpp", ".h"):
                    continue
                text = path.read_text(errors="replace")
                for m in sel.finditer(text):
                    stmt = m.group(1) + "".join(re.findall(r'"([^"]*)"', m.group(2)))
                    if args.table in table.findall(stmt):
                        line = text.count("\n", 0, m.start()) + 1
                        found.append(f"{path.name}:{line}: {fmt(' '.join(stmt.split()), 400)}")
                for m in storage.finditer(text):
                    if m.group(2) == args.table:
                        line = text.count("\n", 0, m.start()) + 1
                        decl = f"{path.name}:{line}: SQLStorage({' '.join(m.group(1).split())}\"{m.group(2)}\")"
                        # column formats: one char per column (see SQLStorage / DBCFileLoader format chars)
                        for name in re.findall(r"\b(\w+fmt)\b", m.group(1)):
                            d = re.search(r"\b" + name + r'\s*\[\s*\]\s*=\s*"([^"]*)"', text)
                            if d:
                                decl += f"\n      {name} = \"{d.group(1)}\" ({len(d.group(1))} columns)"
                        storages.append(decl)
        found = storages + found
        print(f"== {e}: {len(storages)} storage declarations, {len(found) - len(storages)} SELECT statements")
        for f in found[: args.n]:
            print("  " + f)


def cmd_orphans(args):
    """Non-null, non-zero references whose target does not exist, per expansion."""
    s_table, _, s_col = args.src.rpartition(".")
    d_table, _, d_col = args.dst.rpartition(".")
    extra = f" AND ({args.where})" if args.where else ""
    zero = "" if args.keep_zero else f" AND s.{s_col} != 0"
    for e in exps(args):
        conn = src.connect(e)
        if not src.columns(conn, s_table) or not src.columns(conn, d_table):
            print(f"{e}: table absent")
            continue
        total = conn.execute(
            f"SELECT COUNT(*) FROM {s_table} s WHERE s.{s_col} IS NOT NULL{zero}{extra}").fetchone()[0]
        rows = conn.execute(
            f"SELECT s.{s_col}, COUNT(*) FROM {s_table} s WHERE s.{s_col} IS NOT NULL{zero}{extra} "
            f"AND NOT EXISTS (SELECT 1 FROM {d_table} d WHERE d.{d_col} = s.{s_col}) "
            f"GROUP BY s.{s_col} ORDER BY COUNT(*) DESC").fetchall()
        n_rows = sum(r[1] for r in rows)
        sample = " ".join(fmt(r[0]) for r in rows[: args.n])
        print(f"{e}: {n_rows}/{total} rows orphan, {len(rows)} distinct values"
              + (f"  e.g. {sample}" + (" …" if len(rows) > args.n else "") if rows else ""))


# Reserved words (reserved only, not mere keywords): MySQL 8.0, MariaDB 11, PostgreSQL 16.
RESERVED = set("""
accessible add all alter analyse analyze and any array as asc asensitive asymmetric authorization
before between bigint binary blob both by call cascade case cast change char character check collate
collation column concurrently condition constraint continue convert create cross cube cume_dist
current_catalog current_date current_role current_schema current_time current_timestamp current_user
cursor database databases day_hour day_microsecond day_minute day_second dec decimal declare default
deferrable delayed delete dense_rank desc describe deterministic distinct distinctrow div do double
drop dual each else elseif empty enclosed end escaped except exists exit explain false fetch
first_value float float4 float8 for force foreign freeze from full fulltext function generated get
grant group grouping groups having high_priority hour_microsecond hour_minute hour_second if ignore
ilike in index infile initially inner inout insensitive insert int int1 int2 int3 int4 int8 integer
intersect interval into is isnull iterate join json_table key keys kill lag last_value lateral lead
leading leave left like limit linear lines load localtime localtimestamp lock long longblob longtext
loop low_priority match maxvalue mediumblob mediumint mediumtext middleint minute_microsecond
minute_second mod modifies natural not notnull no_write_to_binlog nth_value ntile null numeric of
offset on only optimize option optionally or order out outer outfile over overlaps partition
percent_rank placing position precision primary procedure purge range rank read reads read_write real
recursive references regexp release rename repeat replace require resignal restrict return returning
revoke right rlike row rows row_number schema schemas second_microsecond select sensitive separator
session_user set show signal similar slow smallint some spatial specific sql sqlexception sqlstate
sqlwarning sql_big_result sql_calc_found_rows sql_small_result ssl starting stored straight_join
symmetric system table tablesample terminated then tinyblob tinyint tinytext to trailing trigger true
undo union unique unlock unsigned update usage use user using utc_date utc_time utc_timestamp values
varbinary varchar varcharacter variadic varying verbose virtual when where while window with write xor
year_month zerofill
""".split())
FORBIDDEN = re.compile(r"\b(AUTO_?INCREMENT|UNSIGNED|ENUM\s*\(|SET\s*\(|TINYINT|MEDIUMINT)\b", re.I)
SNAKE = re.compile(r"^[a-z][a-z0-9_]*$")


def cmd_ddl(args):
    """Run a DDL file in an in-memory SQLite (foreign keys on) and lint portability."""
    text = Path(args.file).read_text(encoding="utf-8")
    conn = sqlite3.connect(":memory:")
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        conn.executescript(text)
    except sqlite3.Error as err:
        print(f"SQLite ERROR: {err}")
        return 1
    tables = [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
    views = conn.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='view'").fetchone()[0]
    issues: dict[str, list[str]] = {k: [] for k in (
        "reserved word", "not snake_case", "TEXT in key or index", "DEFAULT on TEXT",
        "FK without index", "non-portable type", "non-portable token")}
    n_cols = n_fk = n_idx = 0
    for t in tables:
        info = conn.execute(f'PRAGMA table_info("{t}")').fetchall()
        n_cols += len(info)
        for name in [t] + [c[1] for c in info]:
            label = t if name == t else f"{t}.{name}"
            if name.lower() in RESERVED:
                issues["reserved word"].append(label)
            if not SNAKE.match(name):
                issues["not snake_case"].append(label)
        ctype = {c[1]: (c[2] or "").upper() for c in info}
        for c in info:
            if "TEXT" in ctype[c[1]] and c[4] is not None:
                issues["DEFAULT on TEXT"].append(f"{t}.{c[1]}")
        indexed = []  # column lists of the PK and every index
        pk = [c[1] for c in sorted(info, key=lambda c: c[5]) if c[5]]
        if pk:
            indexed.append(pk)
        for idx in conn.execute(f'PRAGMA index_list("{t}")').fetchall():
            n_idx += idx[3] != "pk"
            cols = [r[2] for r in conn.execute(f'PRAGMA index_info("{idx[1]}")')]
            indexed.append(cols)
        for cols in indexed:
            for c in cols:
                if c and "TEXT" in ctype.get(c, ""):
                    issues["TEXT in key or index"].append(f"{t}.{c}")
        fks: dict[int, list[str]] = {}
        for fk in conn.execute(f'PRAGMA foreign_key_list("{t}")'):
            fks.setdefault(fk[0], []).append(fk[3])
        n_fk += len(fks)
        for cols in fks.values():
            if not any(ix[: len(cols)] == cols for ix in indexed):
                issues["FK without index"].append(f"{t}({', '.join(cols)})")
    for m in FORBIDDEN.finditer(text):
        line = text.count("\n", 0, m.start()) + 1
        issues["non-portable token"].append(f"line {line}: {m.group(0)}")
    # D47: types and expressions that differ between SQLite, MariaDB / MySQL and PostgreSQL (tools/portable_sql.py);
    # the one SQLite statement of the file, PRAGMA foreign_keys = ON, is the dialect's switch for its FKs
    from portable_sql import lint_expr, lint_types
    for line, tok in lint_types(text):
        issues["non-portable type"].append(f"line {line}: {tok}")
    for line, tok in lint_expr(text):
        if text.splitlines()[line - 1].strip() != "PRAGMA foreign_keys = ON;":
            issues["non-portable token"].append(f"line {line}: {tok}")
    print(f"OK  tables={len(tables)} views={views} columns={n_cols} foreign_keys={n_fk} indexes={n_idx}")
    for kind, items in issues.items():
        items = sorted(set(items))
        print(f"{kind}: {len(items)}" + (
            "  " + ", ".join(items[: args.n]) + (" …" if len(items) > args.n else "") if items else ""))
    return 0


def cmd_sources_diff(args):
    """Legacy caches (loaddb.py) vs out/sources (load_sources.py): rows and contents per table, by primary key."""
    width = args.n
    for e in exps(args):
        name = src.NAME[e]
        old_w = Path(args.old_dir) / f"{name}-world.sqlite" if args.old_dir else src.LEGACY_WORLD_DB[e]
        old_s = Path(args.old_dir) / f"{name}-spell.sqlite" if args.old_dir else src.LEGACY_SPELL_DB[e]
        new_w = Path(args.new_dir) / f"{name}-world.sqlite" if args.new_dir else src.NEW_WORLD_DB[e]
        new_s = Path(args.new_dir) / f"{name}-spell.sqlite" if args.new_dir else src.NEW_SPELL_DB[e]
        pairs = [("world", old_w, new_w), ("spell", old_s, new_s)]
        for kind, old_path, new_path in pairs:
            if args.kind and args.kind != kind:
                continue
            new = src.open_ro(new_path)
            new.create_function("f32", 1, f32, deterministic=True)
            new.execute("ATTACH DATABASE ? AS o", (f"file:{old_path}?mode=ro",))
            tabs_new = {r[0].lower(): r[0] for r in new.execute(
                "SELECT name FROM main.sqlite_schema WHERE type='table' AND name NOT LIKE '\\_mysql\\_%' ESCAPE '\\'")}
            tabs_old = {r[0].lower(): r[0] for r in new.execute(
                "SELECT name FROM o.sqlite_schema WHERE type='table' AND name NOT LIKE '\\_mysql\\_%' ESCAPE '\\'")}
            if args.table:
                tabs_new = {k: v for k, v in tabs_new.items() if k == args.table.lower()}
                tabs_old = {k: v for k, v in tabs_old.items() if k == args.table.lower()}
            print(f"== {src.NAME[e]} {kind}: {len(tabs_old)} tables -> {len(tabs_new)}")
            only_old = sorted(set(tabs_old) - set(tabs_new))
            only_new = sorted(set(tabs_new) - set(tabs_old))
            if only_old:
                print(f"  only legacy ({len(only_old)}): " + ", ".join(
                    f"{t}({new.execute(f'SELECT count(*) FROM o.{tabs_old[t]!r}').fetchone()[0]})" for t in only_old))
            if only_new:
                print(f"  only new ({len(only_new)}): " + ", ".join(
                    f"{t}({new.execute(f'SELECT count(*) FROM main.{tabs_new[t]!r}').fetchone()[0]})" for t in only_new))
            same = 0
            for t in sorted(set(tabs_old) & set(tabs_new)):
                line = diff_table(new, tabs_new[t], tabs_old[t], args.exact, width)
                if line is None:
                    same += 1
                else:
                    print(line)
            print(f"  identical: {same} tables" + ("" if args.exact else " (floats compared in 32 bits)"))
    return 0


def diff_table(db, tn: str, to: str, exact: bool, width: int) -> str | None:
    """One line (and examples) when the legacy and new contents of a table differ, else None."""
    cn = {r[1].lower(): r[1] for r in db.execute(f'PRAGMA main.table_info("{tn}")')}
    co = {r[1].lower(): r[1] for r in db.execute(f'PRAGMA o.table_info("{to}")')}
    floats = {r[0].lower() for r in db.execute(
        "SELECT column_name FROM main._mysql_columns WHERE table_name = ? AND column_type LIKE 'float%'", (tn,))}
    pk = (db.execute("SELECT primary_key FROM main._mysql_tables WHERE table_name = ?", (tn,)).fetchone() or [""])[0]
    pk = [c.lower() for c in pk.split(",") if c]
    cols = [c for c in cn if c in co]
    n_old = db.execute(f'SELECT count(*) FROM o."{to}"').fetchone()[0]
    n_new = db.execute(f'SELECT count(*) FROM main."{tn}"').fetchone()[0]

    def v(alias, c):
        x = f'{alias}."{cn[c] if alias == "n" else co[c]}"'
        return f"f32({x})" if c in floats and not exact else x
    notes = []
    if set(cn) - set(co):
        notes.append("+cols " + ",".join(sorted(set(cn) - set(co))))
    if set(co) - set(cn):
        notes.append("-cols " + ",".join(sorted(set(co) - set(cn))))
    if pk and all(c in co for c in pk):
        on = " AND ".join(f'n."{cn[c]}" IS o."{co[c]}"' for c in pk)
        dup = db.execute(f'SELECT count(*) FROM (SELECT 1 FROM o."{to}" GROUP BY '
                         f'{", ".join(chr(34) + co[c] + chr(34) for c in pk)} HAVING count(*) > 1)').fetchone()[0]
        only_new = db.execute(f'SELECT count(*) FROM main."{tn}" n WHERE NOT EXISTS '
                              f'(SELECT 1 FROM o."{to}" o WHERE {on})').fetchone()[0]
        only_old = db.execute(f'SELECT count(*) FROM o."{to}" o WHERE NOT EXISTS '
                              f'(SELECT 1 FROM main."{tn}" n WHERE {on})').fetchone()[0]
        rest = [c for c in cols if c not in pk]
        per = {}
        if rest:
            sums = ", ".join(f'sum({v("n", c)} IS NOT {v("o", c)})' for c in rest)
            r = db.execute(f'SELECT {sums} FROM main."{tn}" n JOIN o."{to}" o ON {on}').fetchone()
            per = {c: k for c, k in zip(rest, r) if k}
            if per:
                cond = " OR ".join(f'{v("n", c)} IS NOT {v("o", c)}' for c in per)
                changed = db.execute(f'SELECT count(*) FROM main."{tn}" n JOIN o."{to}" o ON {on} WHERE {cond}'
                                     ).fetchone()[0]
            else:
                changed = 0
        else:
            changed = 0
        if dup:
            notes.append(f"legacy duplicate keys {dup}")
        if not (only_new or only_old or changed or notes or n_old != n_new):
            return None
        out = (f"  {tn}: rows {n_old} -> {n_new}  only legacy {only_old}  only new {only_new}  changed {changed}"
               + ("  [" + ", ".join(f"{c} {k}" for c, k in sorted(per.items(), key=lambda x: -x[1])[:8]) + "]"
                  if per else "") + ("  " + "; ".join(notes) if notes else ""))
        if width and per and changed:
            key = ", ".join(f'n."{cn[c]}"' for c in pk)
            cond = " OR ".join(f'{v("n", c)} IS NOT {v("o", c)}' for c in per)
            sel = ", ".join(f'{v("o", c)}, {v("n", c)}, o."{co[c]}", n."{cn[c]}"' for c in per)
            for row in db.execute(f'SELECT {key}, {sel} FROM main."{tn}" n JOIN o."{to}" o ON {on} WHERE {cond} '
                                  f'LIMIT {width}'):
                k, vals = row[:len(pk)], row[len(pk):]
                diffs = [(c, vals[4 * i + 2], vals[4 * i + 3]) for i, c in enumerate(per)
                         if vals[4 * i] != vals[4 * i + 1]][:4]
                out += "\n      " + ",".join(fmt(x) for x in k) + ": " + "  ".join(
                    f"{c} {fmt(a, 30)} -> {fmt(b, 30)}" for c, a, b in diffs)
        return out
    sel_n = ", ".join(v("n", c) for c in cols)
    sel_o = ", ".join(v("o", c) for c in cols)
    only_new = db.execute(f'SELECT count(*) FROM (SELECT {sel_n} FROM main."{tn}" n EXCEPT '
                          f'SELECT {sel_o} FROM o."{to}" o)').fetchone()[0]
    only_old = db.execute(f'SELECT count(*) FROM (SELECT {sel_o} FROM o."{to}" o EXCEPT '
                          f'SELECT {sel_n} FROM main."{tn}" n)').fetchone()[0]
    if not (only_new or only_old or notes or n_old != n_new):
        return None
    return (f"  {tn} (no key): rows {n_old} -> {n_new}  distinct rows only legacy {only_old}  only new {only_new}"
            + ("  " + "; ".join(notes) if notes else ""))


def cmd_db_diff(args):
    """Two cmdb databases cell by cell (rows matched by primary key): identical, same float32, different."""
    db = sqlite3.connect(f"file:{args.a}?mode=ro", uri=True)
    db.create_function("f32", 1, f32, deterministic=True)
    db.execute("ATTACH DATABASE ? AS b", (f"file:{args.b}?mode=ro",))
    q = "SELECT name FROM {}.sqlite_schema WHERE type = 'table' AND name NOT LIKE 'sqlite\\_%' ESCAPE '\\'"
    ta = {r[0] for r in db.execute(q.format("main"))}
    tb = {r[0] for r in db.execute(q.format("b"))}
    if args.table:
        ta, tb = ta & {args.table}, tb & {args.table}
    tot = Counter()
    f32_cols = Counter()
    f32_example = {}
    lines = []
    for t in sorted(ta & tb):
        info_a = list(db.execute(f'PRAGMA main.table_info("{t}")'))
        cols_b = {r[1] for r in db.execute(f'PRAGMA b.table_info("{t}")')}
        cols = [r[1] for r in info_a if r[1] in cols_b]
        pk = [r[1] for r in sorted(info_a, key=lambda r: r[5]) if r[5] and r[1] in cols_b]
        notes = []
        if {r[1] for r in info_a} != cols_b:
            notes.append(f"columns differ: -{sorted({r[1] for r in info_a} - cols_b)} +{sorted(cols_b - {r[1] for r in info_a})}")
        n_a = db.execute(f'SELECT count(*) FROM main."{t}"').fetchone()[0]
        n_b = db.execute(f'SELECT count(*) FROM b."{t}"').fetchone()[0]
        tot["rows_a"] += n_a
        tot["rows_b"] += n_b
        if not pk:   # no key: compare as sets of rows
            sel = ", ".join(f'"{c}"' for c in cols)
            only_a = db.execute(f'SELECT count(*) FROM (SELECT {sel} FROM main."{t}" EXCEPT SELECT {sel} FROM b."{t}")').fetchone()[0]
            only_b = db.execute(f'SELECT count(*) FROM (SELECT {sel} FROM b."{t}" EXCEPT SELECT {sel} FROM main."{t}")').fetchone()[0]
            tot["only_a"] += only_a
            tot["only_b"] += only_b
            if only_a or only_b or notes:
                lines.append(f"  {t} (no key): rows {n_a} / {n_b}  distinct rows only a {only_a}, only b {only_b}  " + "; ".join(notes))
            continue
        on = " AND ".join(f'x."{c}" = y."{c}"' for c in pk)
        only_a = db.execute(f'SELECT count(*) FROM main."{t}" x WHERE NOT EXISTS (SELECT 1 FROM b."{t}" y WHERE {on})').fetchone()[0]
        only_b = db.execute(f'SELECT count(*) FROM b."{t}" y WHERE NOT EXISTS (SELECT 1 FROM main."{t}" x WHERE {on})').fetchone()[0]
        rest = [c for c in cols if c not in pk]
        same = diff32 = diff = matched = 0
        per_diff = {}
        if rest:
            sums = ", ".join(f'sum(x."{c}" IS NOT y."{c}" AND f32(x."{c}") IS f32(y."{c}")), sum(f32(x."{c}") IS NOT f32(y."{c}"))'
                             for c in rest)
            row = db.execute(f'SELECT count(*), {sums} FROM main."{t}" x JOIN b."{t}" y ON {on}').fetchone()
            matched = row[0]
            for i, c in enumerate(rest):
                k32, kd = row[1 + 2 * i] or 0, row[2 + 2 * i] or 0
                diff32 += k32
                diff += kd
                if k32:
                    f32_cols[f"{t}.{c}"] += k32
                    if args.n:
                        f32_example[f"{t}.{c}"] = db.execute(
                            f'SELECT x."{c}", y."{c}" FROM main."{t}" x JOIN b."{t}" y ON {on} '
                            f'WHERE x."{c}" IS NOT y."{c}" LIMIT 1').fetchone()
                if kd:
                    per_diff[c] = kd
            same = matched * len(rest) - diff32 - diff
        else:
            matched = db.execute(f'SELECT count(*) FROM main."{t}" x JOIN b."{t}" y ON {on}').fetchone()[0]
        tot.update(matched=matched, cells=matched * len(cols), same=same + matched * len(pk), f32=diff32, diff=diff,
                   only_a=only_a, only_b=only_b)
        if only_a or only_b or diff or notes:
            line = (f"  {t}: rows {n_a} / {n_b}  only a {only_a}, only b {only_b}, different cells {diff}"
                    + (" [" + ", ".join(f"{c} {k}" for c, k in sorted(per_diff.items(), key=lambda x: -x[1])[:8]) + "]" if per_diff else "")
                    + ("  " + "; ".join(notes) if notes else ""))
            if args.n and per_diff:
                cond = " OR ".join(f'f32(x."{c}") IS NOT f32(y."{c}")' for c in per_diff)
                sel = ", ".join(f'x."{c}", y."{c}"' for c in per_diff)
                keys = ", ".join(f'x."{c}"' for c in pk)
                for r in db.execute(f'SELECT {keys}, {sel} FROM main."{t}" x JOIN b."{t}" y ON {on} WHERE {cond} LIMIT {args.n}'):
                    k, vals = r[:len(pk)], r[len(pk):]
                    line += "\n      " + ",".join(fmt(v) for v in k) + ": " + "  ".join(
                        f"{c} {fmt(vals[2 * i], 30)} -> {fmt(vals[2 * i + 1], 30)}"
                        for i, c in enumerate(per_diff) if f32(vals[2 * i]) != f32(vals[2 * i + 1]))
            lines.append(line)
    print(f"a = {args.a}\nb = {args.b}")
    if ta - tb or tb - ta:
        print(f"  tables only in a: {sorted(ta - tb)}  only in b: {sorted(tb - ta)}")
    for line in lines:
        print(line)
    if f32_cols:
        print(f"  same float32, other writing: {sum(f32_cols.values())} cells in {len(f32_cols)} columns"
              + (" (e.g. " + "; ".join(f"{c} {k}" + (f" {f32_example[c][0]!r} -> {f32_example[c][1]!r}" if c in f32_example else "")
                                     for c, k in f32_cols.most_common(args.n or 5)) + ")"))
    print(f"tables {len(ta & tb)}, rows a {tot['rows_a']} b {tot['rows_b']}, matched {tot['matched']} "
          f"(only a {tot['only_a']}, only b {tot['only_b']}); cells {tot['cells']}: identical {tot['same']}, "
          f"same float32 {tot['f32']}, different {tot['diff']}")
    return 0 if not (tot["diff"] or tot["only_a"] or tot["only_b"] or ta != tb) else 1


def cmd_locales(args):
    """Translations: inventory of the sources (first level of each expansion, every version of the sub-folder files):
    per cmdb table and locale, entities and translated texts of each source; then the conflicts (same entity, field
    and language, different texts) between sources; with --cmdb, the texts each core reads in cmdb and the archive of
    the texts written in no *_locale table (legacy_locale_text, D59)."""
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from generator import locales as L
    tables = [s for s in L.SPECS if not args.table or s.table in args.table]
    versions = L.subfolder_versions(src.LOCALES_DB)
    sub = src.open_ro(src.LOCALES_DB)
    conns = {e: src.connect(e) for e in src.EXPANSIONS}
    print("source\ttable\tlocale\tentities\ttexts")
    for spec in tables:
        texts = {}                                      # (source, key, locale, field) -> text
        srcs = [(f"first level {e}", L.first_level_rows(conns[e], spec, set(src.columns(conns[e], spec.legacy)))) for e in src.EXPANSIONS]
        srcs += [(f"{v['path'].split('/', 1)[1]} [{''.join(sorted(v['claims'], key='vtw'.index))}] {v['date']}",
                  L.subfolder_rows(sub, spec, v["file_id"])) for v in versions]
        for name, it in srcs:
            ent, cnt = Counter(), Counter()
            for items in it:
                for key, loc, tt in items:
                    n = sum(1 for t in tt if t)
                    if n:
                        ent[loc] += 1
                        cnt[loc] += n
                        for fi, t in enumerate(tt):
                            if t:
                                texts[(name, key, loc, fi)] = t
            for loc in L.LOCALES:
                if cnt[loc]:
                    print(f"{name}\t{spec.table}\t{loc}\t{ent[loc]}\t{cnt[loc]}")
        by = {}
        for (name, key, loc, fi), t in texts.items():
            by.setdefault((key, loc, fi), {})[name] = t
        conf = Counter()
        for (key, loc, fi), d in by.items():
            fl = {t for n, t in d.items() if n.startswith("first")}
            sb = {t for n, t in d.items() if not n.startswith("first")}
            if len(fl) > 1:
                conf[(loc, "first level")] += 1
            if len(sb) > 1:
                conf[(loc, "sub-folder")] += 1
            if fl and sb and fl != sb:
                conf[(loc, "first level + sub-folder")] += 1
        for (loc, kind), n in sorted(conf.items()):
            print(f"conflicts ({kind})\t{spec.table}\t{loc}\t\t{n}")
    if args.cmdb:
        db = sqlite3.connect(f"file:{args.cmdb}?mode=ro", uri=True)
        print("cmdb\ttable\tlocale\t" + "\t".join(src.EXPANSIONS) + "\t(texts read by each core)")
        for spec in tables:
            cols = [f for f, _ in spec.fields]
            for loc in L.LOCALES:
                per = []
                for e in src.EXPANSIONS:
                    q = (f'SELECT {" + ".join(f"({c} IS NOT NULL)" for c in cols)} FROM "{spec.table}" '
                         f"WHERE locale = ? AND (expansion_mask & ?) <> 0")
                    per.append(sum(r[0] for r in db.execute(q, (loc, src.BIT[e]))))
                if any(per):
                    print(f"cmdb\t{spec.table}\t{loc}\t" + "\t".join(map(str, per)))
        # D59: texts written in no *_locale table, archived one row per source (rows, distinct texts)
        q = ("SELECT locale_table, reason, COUNT(*), COUNT(DISTINCT field_name || '|' || entity_id || '|' || sub_id || '|' "
             "|| locale || '|' || text) FROM legacy_locale_text GROUP BY 1, 2 ORDER BY 1, 2")
        for t, reason, n, d in db.execute(q):
            print(f"archive\t{t}\t{reason}\t{n} rows\t{d} texts")


def cmd_release_check(args):
    """Rebuild the sources at the commits of the official daily releases and compare (network: gh, curl)."""
    import release_check
    return release_check.run(exps(args), args.n, skip_download=args.skip_download)


def main() -> int:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("-e", "--exp", default="vtw", help="expansions to read (default: vtw)")
    common.add_argument("-n", type=int, default=20, help="rows/items to print (default: 20)")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("sql", parents=[common], help=cmd_sql.__doc__)
    p.add_argument("query")
    p.set_defaults(func=cmd_sql)

    p = sub.add_parser("presence", parents=[common], help=cmd_presence.__doc__)
    p.add_argument("table")
    p.add_argument("key", help="column or SQL expression, e.g. \"entry || ':' || item\"")
    p.add_argument("--where")
    p.add_argument("--list", type=int, choices=range(1, 8), help="list the keys having this mask")
    p.set_defaults(func=cmd_presence)

    p = sub.add_parser("diff", parents=[common], help=cmd_diff.__doc__)
    p.add_argument("table")
    p.add_argument("where", help="SQL condition, e.g. \"Entry = 29\"")
    p.add_argument("--all", action="store_true", help="show identical columns too")
    p.set_defaults(func=cmd_diff)

    p = sub.add_parser("drift", parents=[common], help=cmd_drift.__doc__)
    p.add_argument("table")
    p.add_argument("key", help="key columns, comma-separated")
    p.set_defaults(func=cmd_drift)

    p = sub.add_parser("refs", parents=[common], help=cmd_refs.__doc__)
    p.add_argument("name")
    p.add_argument("--regex", action="store_true", help="extended regex instead of whole word")
    p.set_defaults(func=cmd_refs, n=5)

    p = sub.add_parser("selects", parents=[common], help=cmd_selects.__doc__)
    p.add_argument("table")
    p.set_defaults(func=cmd_selects, n=10)

    p = sub.add_parser("bits", parents=[common], help=cmd_bits.__doc__)
    p.add_argument("table")
    p.add_argument("column")
    p.add_argument("--where", help="SQL condition on the rows")
    p.set_defaults(func=cmd_bits)

    p = sub.add_parser("orphans", parents=[common], help=cmd_orphans.__doc__)
    p.add_argument("src", help="table.column holding the reference")
    p.add_argument("dst", help="table.column it should point to")
    p.add_argument("--where", help="extra condition on the source row (alias s)")
    p.add_argument("--keep-zero", action="store_true", help="also check the value 0")
    p.set_defaults(func=cmd_orphans, n=10)

    p = sub.add_parser("sources-diff", parents=[common], help=cmd_sources_diff.__doc__)
    p.add_argument("--table", help="one table only (examples of changed rows with -n)")
    p.add_argument("--kind", choices=("world", "spell"))
    p.add_argument("--exact", action="store_true", help="compare FLOAT columns bit for bit, not in 32 bits")
    p.add_argument("--old-dir", help="compare with another load_sources.py output instead of the legacy caches")
    p.add_argument("--new-dir", help="load_sources.py output to compare (default out/sources)")
    p.set_defaults(func=cmd_sources_diff, n=0)

    p = sub.add_parser("db-diff", parents=[common], help=cmd_db_diff.__doc__)
    p.add_argument("a", help="cmdb database a (e.g. an older build)")
    p.add_argument("b", help="cmdb database b (e.g. out/cmdb.sqlite)")
    p.add_argument("--table", help="one table only")
    p.set_defaults(func=cmd_db_diff, n=0)

    p = sub.add_parser("locales", parents=[common], help=cmd_locales.__doc__)
    p.add_argument("--table", action="append", help="cmdb *_locale table(s) (default: all)")
    p.add_argument("--cmdb", type=Path, help="also count the texts each core reads in this cmdb base")
    p.set_defaults(func=cmd_locales)

    p = sub.add_parser("release-check", parents=[common], help=cmd_release_check.__doc__)
    p.add_argument("--skip-download", action="store_true", help="reuse the release databases already loaded")
    p.set_defaults(func=cmd_release_check, n=20)

    p = sub.add_parser("ddl", parents=[common], help=cmd_ddl.__doc__)
    p.add_argument("file")
    p.set_defaults(func=cmd_ddl, n=15)

    args = parser.parse_args()
    return args.func(args) or 0


if __name__ == "__main__":
    sys.exit(main())
