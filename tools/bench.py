#!/usr/bin/env python3
"""Benchmark of a cmdb database: size, Pattern A, comparison with the sources, load time, core queries, indexes.

    python3 -I tools/bench.py [base] [--json out.json] [--quick] [--trials 3] [--reps 5] [--keys 50]
                              [--exp vtw] [--no-sources] [--no-rebuild] [--tmp DIR] [--keep]

Everything is read-only on `base` (default out/cmdb.sqlite) and on the sources (tools/sources.py, out/sources/):
  [1] size     file, pages, freelist, schema text; per table: rows, bytes of the table, of its indexes and of its
               primary-key index (dbstat; without dbstat, the table is estimated from a sample and indexes are unknown)
  [2] pattern_a the tables <t> that have a <t>_override: base rows and their expansion_mask, override rows (per
               expansion), ratio, mean popcount of override_mask (+ override_mask_2) against the overridable columns
               (contract meta_override_column), most overridden columns and column sets, REAL columns overridden
               with a value within 1e-5 (relative, absolute under 1) of the base, overrides made only of those
  [3] sources  the 3 world + 3 spell databases (_mysql_* tables excluded): file sizes, rows split into kept / locales /
               dropped (`-- x table` of db/schema.sql), and per family (creatures, gameobjects, items, quests,
               spells, spawns, loot): rows v/t/w, distinct keys over v+t+w, bytes, against cmdb (main + satellites)
  [4] load     full load of one expansion with tools/cmdb_read.py, as a core: every table (a <t>_override is read
               through <t>), a new reader per trial, median of --trials; the same statements with fetchall only
               (SQLite alone); the sources of that expansion read the same way (rows -> dicts), for reference
  [5] queries  lookups of a core (entity by key with its override, spell effects, spawns of a map, loot of a creature
               with its references, vendor and trainer lists of an NPC, condition tree by id) and of tools (reverse
               lookups); per call: median over --reps passes on --keys keys (fewer passes past QUERY_BUDGET_S), through
               the reader and for its SQL alone (the recorded statements replayed); EXPLAIN QUERY PLAN of every
               statement actually run: SCAN of a whole table flagged
  [6] indexes  for each flagged SCAN that has a candidate index: the index created in a temporary COPY of the base
               (never in the base), its size (dbstat), creation time, plan and time per call, base and copy measured
               in turn query by query; then an index on expansion_mask (IN list) against the SCAN of a full load
  [7] rebuild  (not with --no-rebuild / --quick) VACUUM INTO (repacking) and a rebuilt copy with two SQLite-only
               storage options: WITHOUT ROWID for the tables whose primary key is not the rowid, partial indexes
               (WHERE c IS NOT NULL) on single nullable columns more than half NULL; sizes per object, row counts,
               load and query times against the repacked copy (both copies measured in turn)
Copies go to --tmp (default: a new temporary directory), removed at the end unless --keep.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import shutil
import sqlite3
import statistics
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import sources  # noqa: E402
from cmdb_read import CmdbReader  # noqa: E402

DDL = ROOT / "db/schema.sql"
BIT = sources.BIT
MIB = 1 << 20
NEAR = 1e-5  # [2]: an overridden REAL value this close to the base one is counted as near-equal
now = time.perf_counter

# Families compared with the sources: source tables (fnmatch patterns, spell.* = spell DB), cmdb main tables, cmdb
# satellites (flat arrays of the source split into rows), source keys counted distinct over v+t+w.
FAMILIES = (
    ("creatures", ("creature_template",), ("creature_template", "creature_template_override"),
     ("creature_model", "creature_resistance", "creature_difficulty", "creature_quest_item"),
     (("creature_template", "entry"),)),
    ("gameobjects", ("gameobject_template",), ("gameobject_template", "gameobject_template_override"),
     ("gameobject_template_data", "gameobject_template_quest_item"), (("gameobject_template", "entry"),)),
    ("items", ("item_template",), ("item_template", "item_template_override"),
     ("item_stat", "item_spell", "item_damage", "item_resistance", "item_socket"), (("item_template", "entry"),)),
    ("quests", ("quest_template",), ("quest_template", "quest_template_override"),
     ("quest_req_item", "quest_req_goal", "quest_reward_item", "quest_reward_reputation", "quest_emote"),
     (("quest_template", "entry"),)),
    ("spells", ("spell.spell_template",), ("spell", "spell_override"), ("spell_effect", "spell_reagent"),
     (("spell.spell_template", "Id"),)),
    ("spawns", ("creature", "gameobject"), ("creature", "creature_override", "gameobject", "gameobject_override"), (),
     (("creature", "guid"), ("gameobject", "guid"))),
    ("loot", ("*_loot_template", "reference_loot_template_names"),
     ("loot_item", "loot_reference_link", "loot_reference", "loot_reference_name"), (), ()),
)


def say(line=""):
    print(line, flush=True)


def ro(path) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True)


def mib(n) -> str:
    return "?" if n is None else f"{n / MIB:.1f}"


def ms(s) -> str:
    return f"{s * 1000:.0f}" if s >= 0.1 else f"{s * 1000:.1f}"


def us(s) -> str:
    return f"{s * 1e6:.0f}" if s >= 1e-4 else f"{s * 1e6:.1f}"


def user_tables(conn, schema="main") -> list[str]:
    return [r[0] for r in conn.execute(
        f"SELECT name FROM \"{schema}\".sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]


def count(conn, table) -> int:
    schema, t = sources.split_table(table)
    return conn.execute(f'SELECT COUNT(*) FROM "{schema}"."{t}"').fetchone()[0]


def dbstat(conn, schema="main"):
    """{object: (bytes, unused bytes)}, or None when this SQLite has no dbstat."""
    try:
        return {n: (s, u) for n, s, u in conn.execute(
            "SELECT name, SUM(pgsize), SUM(unused) FROM dbstat(?) GROUP BY name", (schema,))}
    except sqlite3.OperationalError:
        return None


def index_list(conn, table, schema="main") -> dict[str, tuple[str, int]]:
    """{index: (origin 'c' / 'pk' / 'u', unique)} of one table."""
    return {r[1]: (r[3], r[2]) for r in conn.execute(f'PRAGMA "{schema}".index_list("{table}")')}


def stride(keys: list, n: int) -> list:
    if len(keys) <= n:
        return list(keys)
    step = len(keys) / n
    return [keys[int(i * step)] for i in range(n)]


def median_of(fn, trials):
    """Median duration of fn() over `trials` calls, and the last result."""
    times, res = [], None
    for _ in range(trials):
        t0 = now()
        res = fn()
        times.append(now() - t0)
    return statistics.median(times), res


def popcount(n) -> int:
    return bin(n or 0).count("1")


# ---------------------------------------------------------------------------------------------- [1] size

def estimate_table_bytes(conn, table, rows) -> int:
    cols = [r[1] for r in conn.execute(f'PRAGMA table_info("{table}")')]
    if not rows or not cols:
        return 0
    expr = " + ".join(f'COALESCE(LENGTH(CAST("{c}" AS BLOB)), 0) + 1' for c in cols)
    avg = conn.execute(f'SELECT AVG({expr}) FROM (SELECT * FROM "{table}" LIMIT 2000)').fetchone()[0] or 0
    return int(avg * rows)


def measure_size(path: Path) -> dict:
    conn = ro(path)
    st = dbstat(conn)
    res = {"file_bytes": path.stat().st_size, "dbstat": st is not None,
           "page_size": conn.execute("PRAGMA page_size").fetchone()[0],
           "page_count": conn.execute("PRAGMA page_count").fetchone()[0],
           "freelist_pages": conn.execute("PRAGMA freelist_count").fetchone()[0],
           "schema_text_bytes": conn.execute("SELECT SUM(LENGTH(sql)) FROM sqlite_master").fetchone()[0],
           "tables": {}}
    for t in user_tables(conn):
        rows = count(conn, t)
        idx = index_list(conn, t)
        if st is None:
            res["tables"][t] = {"rows": rows, "table_bytes": estimate_table_bytes(conn, t, rows),
                                "index_bytes": None, "pk_index_bytes": None, "indexes": len(idx)}
            continue
        res["tables"][t] = {"rows": rows, "table_bytes": st.get(t, (0, 0))[0],
                            "index_bytes": sum(st.get(i, (0, 0))[0] for i in idx),
                            "pk_index_bytes": sum(st.get(i, (0, 0))[0] for i, (o, _) in idx.items() if o == "pk"),
                            "indexes": len(idx)}
    tabs = res["tables"].values()
    res["rows"] = sum(d["rows"] for d in tabs)
    res["table_bytes"] = sum(d["table_bytes"] for d in tabs)
    if st is not None:
        res["index_bytes"] = sum(d["index_bytes"] for d in tabs)
        res["pk_index_bytes"] = sum(d["pk_index_bytes"] for d in tabs)
        res["unused_bytes"] = sum(u for _, u in st.values())
        res["schema_bytes"] = sum(s for n, (s, _) in st.items() if n in ("sqlite_schema", "sqlite_master"))
    conn.close()
    opens = []
    first = next(iter(res["tables"]))
    for _ in range(15):
        t0 = now()
        c = ro(path)
        c.execute(f'SELECT 1 FROM "{first}" LIMIT 1').fetchall()
        opens.append(now() - t0)
        c.close()
    res["open_s"] = statistics.median(opens)
    return res


def report_size(sz):
    say(f"[1] size: file {mib(sz['file_bytes'])} MiB ({sz['page_count']} pages of {sz['page_size']}, "
        f"{sz['freelist_pages']} free), {len(sz['tables'])} tables, {sz['rows']} rows"
        + ("" if sz["dbstat"] else "  (no dbstat: table sizes estimated, indexes unknown)"))
    if sz["dbstat"]:
        say(f"    tables {mib(sz['table_bytes'])} MiB, indexes {mib(sz['index_bytes'])} MiB "
            f"(primary-key indexes {mib(sz['pk_index_bytes'])}), unused in pages {mib(sz['unused_bytes'])} MiB, "
            f"schema {sz['schema_bytes'] // 1024} KiB (text {sz['schema_text_bytes'] // 1024} KiB), "
            f"open + first read {ms(sz['open_s'])} ms")
    top = sorted(sz["tables"].items(), key=lambda kv: -(kv[1]["table_bytes"] + (kv[1]["index_bytes"] or 0)))[:12]
    say("    largest (MiB table+index, rows): " + ", ".join(
        f"{t} {mib(d['table_bytes'])}+{mib(d['index_bytes'])} ({d['rows']})" for t, d in top))


# ---------------------------------------------------------------------------------------------- [2] Pattern A

def measure_pattern_a(path: Path) -> dict:
    conn = ro(path)
    names = set(user_tables(conn))
    res = {}
    for t in sorted(n for n in names if n + "_override" in names):
        o = t + "_override"
        ocols = [r[1] for r in conn.execute(f'PRAGMA table_info("{o}")')]
        bits = {(w, b): c for c, w, b in conn.execute(
            "SELECT column_name, mask_word, bit_index FROM meta_override_column WHERE table_name = ?", (t,))}
        m2 = "override_mask_2" if "override_mask_2" in ocols else "0"
        (key,) = [r[1] for r in conn.execute(f'PRAGMA table_info("{t}")') if r[5]]
        reals = [r[1] for r in conn.execute(f'PRAGMA table_info("{o}")')
                 if r[2].upper() in ("REAL", "FLOAT", "DOUBLE", "DOUBLE PRECISION") and r[1] in bits.values()]
        sel = "".join(f', o."{c}", b."{c}"' for c in reals)
        pops, cols, solo, sets, per_exp, near = [], Counter(), Counter(), Counter(), Counter(), Counter()
        only_near = 0
        for em, a, b, *vals in conn.execute(f'SELECT o.expansion_mask, o.override_mask, {m2.replace("override", "o.override")}'
                                             f'{sel} FROM "{o}" o JOIN "{t}" b USING ("{key}")'):
            pops.append(popcount(a) + popcount(b))
            close = {c for i, c in enumerate(reals) if vals[2 * i] is not None and vals[2 * i + 1] is not None
                     and abs(vals[2 * i] - vals[2 * i + 1]) <= NEAR * max(1.0, abs(vals[2 * i + 1]))}
            mine = []
            for w, m in ((1, a or 0), (2, b or 0)):
                while m:
                    low = m & -m
                    mine.append(bits.get((w, low.bit_length() - 1), f"?{w}:{low.bit_length() - 1}"))
                    m ^= low
            cols.update(mine)
            near.update(c for c in mine if c in close)
            only_near += bool(mine) and all(c in close for c in mine)
            sets[" + ".join(sorted(mine))] += 1
            if len(mine) == 1:
                solo[mine[0]] += 1
            for e, bit in BIT.items():
                if em & bit:
                    per_exp[e] += 1
        base = count(conn, t)
        res[t] = {"base_rows": base, "override_rows": len(pops), "ratio": len(pops) / base if base else 0,
                  "base_masks": dict(conn.execute(f'SELECT expansion_mask, COUNT(*) FROM "{t}" GROUP BY 1')),
                  "overrides_per_expansion": dict(per_exp), "overridable_columns": len(bits),
                  "mean_popcount": statistics.mean(pops) if pops else 0,
                  "median_popcount": statistics.median(pops) if pops else 0, "max_popcount": max(pops, default=0),
                  "top_columns": cols.most_common(5), "single_column_overrides": sum(solo.values()),
                  "top_single_columns": solo.most_common(3), "top_column_sets": sets.most_common(3),
                  "near_equal_float_bits": dict(near.most_common()), "overrides_only_near_equal_floats": only_near}
    conn.close()
    return res


def report_pattern_a(pa):
    tb = sum(d["base_rows"] for d in pa.values())
    to = sum(d["override_rows"] for d in pa.values())
    say(f"[2] Pattern A ({len(pa)} tables): {tb} base rows, {to} overrides (ratio {to / tb:.2f})")
    for t, d in pa.items():
        pe = "/".join(str(d["overrides_per_expansion"].get(e, 0)) for e in BIT)
        say(f"    {t}: base {d['base_rows']}, overrides {d['override_rows']} ({d['ratio']:.2f}; v/t/w {pe}), "
            f"columns per override {d['mean_popcount']:.1f} mean / {d['median_popcount']:g} median / {d['max_popcount']} max "
            f"of {d['overridable_columns']}; top " + ", ".join(f"{c} {n}" for c, n in d["top_columns"][:3])
            + f"; single-column overrides {d['single_column_overrides']}; most frequent sets: "
            + ", ".join(f"{{{c}}} {n}" for c, n in d["top_column_sets"]))
        nf = d["near_equal_float_bits"]
        if nf:
            say(f"       REAL columns overridden with |override - base| <= {NEAR:g} x max(1, |base|): "
                + ", ".join(f"{c} {n}" for c, n in list(nf.items())[:4])
                + f"; overrides made only of such columns: {d['overrides_only_near_equal_floats']}")


# ---------------------------------------------------------------------------------------------- [3] sources

def dropped_tables() -> set[str]:
    """Source tables not kept (`-- x table <name>:` comments of the DDL)."""
    if not DDL.exists():
        return set()
    return set(re.findall(r"^-- x table (\w+):", DDL.read_text(encoding="utf-8"), re.M))


def source_class(qname: str, dropped: set[str]) -> str:
    schema, t = sources.split_table(qname)
    if t.startswith("locales_") or t.endswith("_locale"):
        return "locale"
    return "dropped" if schema == "main" and t in dropped else "kept"


def source_tables(conn) -> list[str]:
    out = []
    for schema in ("main", "spell"):
        out += [t if schema == "main" else f"spell.{t}" for t in user_tables(conn, schema) if not t.startswith("_mysql_")]
    return out


def measure_sources(sz: dict, pa: dict, exps) -> dict:
    dropped = dropped_tables()
    res = {"expansions": {}, "families": {}}
    keys = {}
    rows_by = {}
    bytes_by = Counter()
    for e in exps:
        conn = sources.connect(e)
        st = {s: dbstat(conn, s) for s in ("main", "spell")}
        d = {"world_bytes": sources.WORLD_DB[e].stat().st_size, "spell_bytes": sources.SPELL_DB[e].stat().st_size,
             "rows": Counter(), "bytes": Counter(), "tables": Counter()}
        rows_by[e] = {}
        for q in source_tables(conn):
            schema, t = sources.split_table(q)
            n = count(conn, q)
            b = None
            if st[schema] is not None:
                b = st[schema].get(t, (0, 0))[0] + sum(st[schema].get(i, (0, 0))[0] for i in index_list(conn, t, schema))
            cls = source_class(q, dropped)
            d["rows"][cls] += n
            d["tables"][cls] += 1
            d["bytes"][cls] += b or 0
            rows_by[e][q] = n
            bytes_by[q] += b or 0
        for fam, srcs, _main, _sat, fkeys in FAMILIES:
            for q, col in fkeys:
                schema, t = sources.split_table(q)
                keys.setdefault((fam, q), set()).update(
                    r[0] for r in conn.execute(f'SELECT "{col}" FROM "{schema}"."{t}"'))
        conn.close()
        d = {k: dict(v) if isinstance(v, Counter) else v for k, v in d.items()}
        d["rows_total"] = sum(d["rows"].values())
        res["expansions"][e] = d
    tabs = sz["tables"]
    for fam, srcs, main, sat, fkeys in FAMILIES:
        qs = sorted({q for e in exps for q in rows_by[e] if any(fnmatch.fnmatch(q, p) for p in srcs)})
        main = [t for t in main if t in tabs]
        sat = [t for t in sat if t in tabs]
        res["families"][fam] = {
            "source_tables": qs,
            "source_rows": {e: sum(rows_by[e].get(q, 0) for q in qs) for e in exps},
            "source_bytes": sum(bytes_by[q] for q in qs),
            "source_distinct_keys": sum(len(keys[(fam, q)]) for q, _ in fkeys) if fkeys else None,
            "cmdb_main": {t: tabs[t]["rows"] for t in main}, "cmdb_satellites": {t: tabs[t]["rows"] for t in sat},
            "cmdb_base_rows": sum(pa[t]["base_rows"] for t in main if t in pa),
            "cmdb_bytes": sum(tabs[t]["table_bytes"] + (tabs[t]["index_bytes"] or 0) for t in main + sat)}
    res["cmdb"] = {"file_bytes": sz["file_bytes"], "rows": sz["rows"],
                   "rows_meta": sum(d["rows"] for t, d in tabs.items() if t.startswith("meta_")),
                   "rows_locale": sum(d["rows"] for t, d in tabs.items() if t.endswith("_locale"))}
    res["dropped_tables_in_ddl"] = len(dropped)
    return res


def report_sources(sr, exps):
    E = sr["expansions"]
    tot_b = sum(d["world_bytes"] + d["spell_bytes"] for d in E.values())
    tot_r = sum(d["rows_total"] for d in E.values())
    kept = sum(d["rows"].get("kept", 0) for d in E.values())
    c = sr["cmdb"]
    say(f"[3] sources {'+'.join(exps)}: {mib(tot_b)} MiB, {tot_r} rows (kept {kept}, locales "
        f"{sum(d['rows'].get('locale', 0) for d in E.values())}, dropped {sum(d['rows'].get('dropped', 0) for d in E.values())}) "
        f"-> cmdb {mib(c['file_bytes'])} MiB, {c['rows']} rows ({c['rows_meta']} meta, {c['rows_locale']} locales)")
    for e, d in E.items():
        r = d["rows"]
        say(f"    {e}: world {mib(d['world_bytes'])} + spell {mib(d['spell_bytes'])} MiB, rows {d['rows_total']} "
            f"(kept {r.get('kept', 0)}, locales {r.get('locale', 0)}, dropped {r.get('dropped', 0)}), "
            f"MiB kept/locales/dropped {mib(d['bytes'].get('kept', 0))}/{mib(d['bytes'].get('locale', 0))}/"
            f"{mib(d['bytes'].get('dropped', 0))}")
    say("    family: source rows v/t/w = sum (distinct keys, MiB) -> cmdb main (base rows) + satellites (MiB)")
    for fam, f in sr["families"].items():
        s = f["source_rows"]
        say(f"    {fam}: {'/'.join(str(s[e]) for e in exps)} = {sum(s.values())} "
            f"({f['source_distinct_keys'] if f['source_distinct_keys'] is not None else '-'}, {mib(f['source_bytes'])}) "
            f"-> {sum(f['cmdb_main'].values())} ({f['cmdb_base_rows'] or '-'}) + {sum(f['cmdb_satellites'].values())} "
            f"({mib(f['cmdb_bytes'])})")


# ---------------------------------------------------------------------------------------------- [4] load

def load_cmdb(path, e):
    """Every table of one expansion through CmdbReader; (rows, {table: seconds})."""
    per, n = {}, 0
    with CmdbReader(path) as db:
        for t in sorted(db.tables):
            if t.startswith("sqlite_") or (t.endswith("_override") and t[:-9] in db.tables):
                continue
            t0 = now()
            n += len(db.rows(t, e))
            per[t] = now() - t0
    return n, per


def core_statements(conn, e) -> list[str]:
    """The SELECT statements of a full load (those of CmdbReader.rows)."""
    names = set(user_tables(conn))
    out = []
    for t in sorted(names):
        if t.endswith("_override") and t[:-9] in names:
            continue
        cols = [r[1] for r in conn.execute(f'PRAGMA table_info("{t}")')]
        w = f" WHERE (expansion_mask & {BIT[e]}) != 0" if "expansion_mask" in cols else ""
        out.append(f'SELECT * FROM "{t}"{w}')
        if t + "_override" in names:
            out.append(f'SELECT * FROM "{t}_override"{w}')
    return out


def load_sql(path, e):
    conn = ro(path)
    n = sum(len(conn.execute(q).fetchall()) for q in core_statements(conn, e))
    conn.close()
    return n


def load_source(e, dropped):
    """The sources of one expansion read like CmdbReader (rows -> dicts); {class: seconds}, rows per class."""
    conn = sources.connect(e)
    secs, rows = Counter(), Counter()
    for q in source_tables(conn):
        schema, t = sources.split_table(q)
        t0 = now()
        cur = conn.execute(f'SELECT * FROM "{schema}"."{t}"')
        cols = [d[0] for d in cur.description]
        n = len([dict(zip(cols, r)) for r in cur])
        cls = source_class(q, dropped)
        secs[cls] += now() - t0
        rows[cls] += n
    conn.close()
    return secs, rows


def measure_load(path, exps, trials, with_sources=True) -> dict:
    res = {}
    dropped = dropped_tables()
    conn = ro(path)
    plans = Counter()
    for q in core_statements(conn, exps[-1]):
        for row in conn.execute("EXPLAIN QUERY PLAN " + q):
            plans[row[3].split(" ")[0]] += 1
    conn.close()
    for e in exps:
        totals, pers, sqls, src = [], [], [], []
        n = 0
        for _ in range(trials):
            t0 = now()
            n, per = load_cmdb(path, e)
            totals.append(now() - t0)
            pers.append(per)
            t0 = now()
            nsql = load_sql(path, e)
            sqls.append(now() - t0)
            if with_sources:
                src.append(load_source(e, dropped))
        per = {t: statistics.median(p[t] for p in pers) for t in pers[0]}
        d = {"reader_s": statistics.median(totals), "reader_rows": n, "sql_s": statistics.median(sqls), "sql_rows": nsql,
             "top_tables": sorted(per.items(), key=lambda kv: -kv[1])[:8], "trials": trials}
        if src:
            d["source_s"] = {c: statistics.median(s[0].get(c, 0) for s in src) for c in ("kept", "locale", "dropped")}
            d["source_rows"] = dict(src[-1][1])
        res[e] = d
    res["full_load_plan"] = dict(plans)
    return res


def report_load(ld, exps):
    say(f"[4] full load of one expansion (median of {ld[exps[0]]['trials']}; tools/cmdb_read.py, SQL fetchall only, "
        f"sources read the same way: kept tables / + locales and dropped):")
    for e in exps:
        d = ld[e]
        line = (f"    {e}: reader {ms(d['reader_s'])} ms ({d['reader_rows']} rows), SQL {ms(d['sql_s'])} ms "
                f"({d['sql_rows']} rows)")
        if "source_s" in d:
            s, r = d["source_s"], d["source_rows"]
            line += (f"; sources {ms(s['kept'])} ms ({r.get('kept', 0)} rows) / {ms(sum(s.values()))} ms "
                     f"({sum(r.values())} rows)")
        say(line)
        say("       slowest: " + ", ".join(f"{t} {ms(s)}" for t, s in d["top_tables"][:6]))
    say(f"    plan of the {sum(ld['full_load_plan'].values())} full-load statements: {ld['full_load_plan']} "
        "(SCAN expected: every row of the expansion is read)")


# ---------------------------------------------------------------------------------------------- [5] queries

def run_entity(table, key):
    return lambda db, e, k: len(db.rows(table, e, f"{key} = ?", (k,)))


def sample_keys(table, key, extra=""):
    return lambda c, b, n: stride([r[0] for r in c.execute(
        f'SELECT DISTINCT {key} FROM "{table}" WHERE (expansion_mask & {b}) != 0 {extra} ORDER BY 1')], n)


def run_spawns(table, col):
    """Spawns whose effective `col` is k: an override may move a spawn, so both tables are searched (Pattern A)."""
    def run(db, e, k):
        rows = db.rows(table, e, f'guid IN (SELECT guid FROM "{table}" WHERE {col} = ? '
                                 f'UNION SELECT guid FROM "{table}_override" WHERE {col} = ?)', (k, k))
        return sum(1 for r in rows if r[col] == k)
    return run


def sample_maps(table, large):
    """The 3 maps with most spawns of the expansion (continents), or up to 10 of the others (instances...)."""
    def f(c, b, n):
        maps = [r[0] for r in c.execute(f'SELECT map_id FROM "{table}" WHERE (expansion_mask & {b}) != 0 '
                                        'GROUP BY map_id ORDER BY COUNT(*) DESC, map_id')]
        return maps[:3] if large else stride(maps[3:], min(n, 10))
    return f


def run_loot(db, e, entry):
    """Loot of a creature from its entry: effective loot_id, then items and references, recursively."""
    tpl = db.rows("creature_template", e, "entry = ?", (entry,))
    if not tpl or tpl[0]["loot_id"] is None:
        return 0
    n, todo, seen = 0, [("creature", tpl[0]["loot_id"])], set()
    while todo:
        k = todo.pop()
        if k in seen:
            continue
        seen.add(k)
        n += len(db.rows("loot_item", e, "loot_type = ? AND loot_id = ?", k))
        for r in db.rows("loot_reference_link", e, "loot_type = ? AND loot_id = ?", k):
            n += 1
            todo.append(("reference", r["loot_reference_id"]))
    return n


def run_list(link, link_key, items, items_key):
    """Lists of an NPC (vendor, trainer): links of the creature, then the content of each list."""
    def run(db, e, cid):
        return sum(len(db.rows(items, e, f"{items_key} = ?", (r[link_key],)))
                   for r in db.rows(link, e, "creature_id = ?", (cid,)))
    return run


def run_condition(db, e, cid):
    """A condition and its children (AND -1 / OR -2: value_1, value_2; NOT -3: value_1)."""
    n, todo, seen = 0, [cid], set()
    while todo:
        i = todo.pop()
        if i is None or i in seen:
            continue
        seen.add(i)
        for r in db.rows("conditions", e, "id = ?", (i,)):
            n += 1
            if r["condition_type"] in (-1, -2):
                todo += [r["value_1"], r["value_2"]]
            elif r["condition_type"] == -3:
                todo.append(r["value_1"])
    return n


def spawn_index(t):
    return {t: f"CREATE INDEX ix_{t}__map_id ON {t} (map_id)",
            f"{t}_override": f"CREATE INDEX ix_{t}_override__map_id ON {t}_override (map_id)"}


QUERIES = (
    # (id, group, label, run(db, e, param), sample(conn, bit, n), {table: candidate index})
    ("creature_template", "core", "creature template by entry (+ override)", run_entity("creature_template", "entry"),
     sample_keys("creature_template", "entry"), {}),
    ("item_template", "core", "item by entry (+ override)", run_entity("item_template", "entry"),
     sample_keys("item_template", "entry"), {}),
    ("quest_template", "core", "quest by entry (+ override)", run_entity("quest_template", "entry"),
     sample_keys("quest_template", "entry"), {}),
    ("spell", "core", "spell by id (+ override)", run_entity("spell", "id"), sample_keys("spell", "id"), {}),
    ("gameobject_template", "core", "gameobject template by entry (+ override)",
     run_entity("gameobject_template", "entry"), sample_keys("gameobject_template", "entry"), {}),
    ("spell_effect", "core", "effects of a spell", run_entity("spell_effect", "spell_id"),
     sample_keys("spell_effect", "spell_id"), {}),
    ("creature_map_large", "core", "creature spawns of a large map (3 largest)", run_spawns("creature", "map_id"),
     sample_maps("creature", True), spawn_index("creature")),
    ("creature_map_small", "core", "creature spawns of another map", run_spawns("creature", "map_id"),
     sample_maps("creature", False), spawn_index("creature")),
    ("gameobject_map_large", "core", "gameobject spawns of a large map (3 largest)", run_spawns("gameobject", "map_id"),
     sample_maps("gameobject", True), spawn_index("gameobject")),
    ("gameobject_map_small", "core", "gameobject spawns of another map", run_spawns("gameobject", "map_id"),
     sample_maps("gameobject", False), spawn_index("gameobject")),
    ("loot", "core", "loot of a creature (template, items, references)", run_loot,
     sample_keys("creature_template", "entry", "AND loot_id IS NOT NULL"), {}),
    ("vendor", "core", "vendor list of an NPC",
     run_list("creature_vendor_list", "vendor_list_id", "vendor_list_item", "vendor_list_id"),
     sample_keys("creature_vendor_list", "creature_id"), {}),
    ("trainer", "core", "trainer list of an NPC",
     run_list("creature_trainer_list", "trainer_list_id", "trainer_list_spell", "trainer_list_id"),
     sample_keys("creature_trainer_list", "creature_id"), {}),
    ("condition", "core", "condition tree by id", run_condition,
     lambda c, b, n: stride([r[0] for r in c.execute("SELECT id FROM conditions ORDER BY id")], n), {}),
    ("creature_locale", "core", "translations of a creature (every locale)", run_entity("creature_template_locale", "creature_id"),
     sample_keys("creature_template_locale", "creature_id"), {}),
    ("broadcast_text_locale", "core", "translations of a broadcast text (every locale)",
     run_entity("broadcast_text_locale", "broadcast_text_id"), sample_keys("broadcast_text_locale", "broadcast_text_id"), {}),
    ("quest_locale", "core", "quest texts in one locale (frFR)",
     lambda db, e, k: len(db.rows("quest_template_locale", e, "quest_id = ? AND locale = 'frFR'", (k,))),
     sample_keys("quest_template_locale", "quest_id"), {}),
    ("creature_spawns", "tool", "spawns of a creature entry", run_spawns("creature", "creature_id"),
     sample_keys("creature", "creature_id"), {}),
    ("item_droppers", "tool", "loot rows dropping an item", run_entity("loot_item", "item_id"),
     sample_keys("loot_item", "item_id"), {}),
    ("quest_npcs", "tool", "NPCs starting / ending a quest", run_entity("creature_quest", "quest_id"),
     sample_keys("creature_quest", "quest_id"), {}),
    ("spawn_group_of", "tool", "spawn group of a spawn", run_entity("spawn_group_spawn", "guid"),
     sample_keys("spawn_group_spawn", "guid"),
     {"spawn_group_spawn": "CREATE INDEX ix_spawn_group_spawn__guid ON spawn_group_spawn (guid)"}),
)
QUERY = {q[0]: q for q in QUERIES}
QUERY_BUDGET_S = 1.0  # time of the repetitions of one query for one expansion, beyond which --reps is reduced (>= 2)
SCAN = re.compile(r"^SCAN (\w+)(.*)$")


class Recorder:
    """Stands for CmdbReader.conn: records (sql, params) of every execute while `log` is a list."""

    def __init__(self, conn):
        self.conn, self.log = conn, None

    def execute(self, sql, params=()):
        if self.log is not None:
            self.log.append((sql, tuple(params)))
        return self.conn.execute(sql, params)

    def __getattr__(self, name):
        return getattr(self.conn, name)


def reader(path) -> CmdbReader:
    db = CmdbReader(path)
    db.conn = Recorder(db.conn)
    return db


def plan_of(conn, stmts) -> list[tuple[str, list[str]]]:
    seen, out = set(), []
    for sql, params in stmts:
        if sql in seen:
            continue
        seen.add(sql)
        out.append((sql, [r[3] for r in conn.execute("EXPLAIN QUERY PLAN " + sql, params)]))
    return out


def time_query(db, qid, e, params, reps, plans=True):
    """Seconds per call through the reader and for its SQL alone (the recorded statements replayed with fetchall),
    rows per call, plan of the statements of the first key."""
    run = QUERY[qid][3]
    captured = []
    t0 = now()
    for p in params:  # warm-up (OS cache, reader caches) and recording
        db.conn.log = []
        run(db, e, p)
        captured.append([(s, a) for s, a in db.conn.log if not s.lstrip().upper().startswith("PRAGMA")
                         and "meta_override_column" not in s and "meta_expansion" not in s])
    db.conn.log = None
    warm = now() - t0
    plan = plan_of(db.conn.conn, captured[0]) if plans else []
    times, sql_times, rows = [], [], 0
    for _ in range(max(2, min(reps, int(QUERY_BUDGET_S / (2 * warm or 1e-9))))):  # slow queries: fewer repetitions
        t0 = now()
        rows = sum(run(db, e, p) for p in params)
        times.append(now() - t0)
        t0 = now()
        for stmts in captured:
            for s, a in stmts:
                db.conn.conn.execute(s, a).fetchall()
        sql_times.append(now() - t0)
    n = len(params)
    return statistics.median(times) / n, statistics.median(sql_times) / n, rows / n, plan


def scans(plan) -> list[str]:
    """Tables read whole (SCAN), with the index used if any."""
    out = []
    for _sql, lines in plan:
        for line in lines:
            m = SCAN.match(line)
            if m and m.group(1) != "CONSTANT":
                out.append(m.group(1) + (" (covering index)" if "COVERING INDEX" in m.group(2) else ""))
    return sorted(set(out))


def measure_queries(path, exps, n, reps, plans=True, params=None) -> dict:
    res = {"params": params or {}}
    with reader(path) as db:
        for qid, group, label, _run, sample, cand in QUERIES:
            res[qid] = {"group": group, "label": label, "candidates": cand, "per_exp": {}}
            for e in exps:
                key = f"{qid}:{e}"
                if key not in res["params"]:
                    res["params"][key] = sample(db.conn, BIT[e], n)
                ps = res["params"][key]
                if not ps:
                    continue
                s, sq, r, plan = time_query(db, qid, e, ps, reps, plans)
                res[qid]["per_exp"][e] = {"s_per_call": s, "sql_s_per_call": sq, "rows_per_call": r,
                                          "calls": len(ps), "plan": plan, "scans": scans(plan)}
    return res


def report_queries(qr, exps):
    say("[5] queries (µs per call, median: reader / SQL alone; rows per call; SCAN = whole table read):")
    for qid, group, label, *_ in QUERIES:
        d = qr[qid]["per_exp"]
        if not d:
            continue
        sc = sorted({s for x in d.values() for s in x["scans"]})
        say(f"    {group:4} {label}: " + ", ".join(
            f"{e} {us(d[e]['s_per_call'])}/{us(d[e]['sql_s_per_call'])} ({d[e]['rows_per_call']:.1f})"
            for e in exps if e in d)
            + (f"  SCAN {', '.join(sc)}" if sc else ""))


# ---------------------------------------------------------------------------------------------- [6] indexes

def measure_indexes(path, qr, exps, reps, tmp: Path) -> dict:
    todo = {}
    for qid, *_ in QUERIES:
        cand = qr[qid]["candidates"]
        scanned = {s.split(" ")[0] for x in qr[qid]["per_exp"].values() for s in x["scans"]}
        use = {t: ddl for t, ddl in cand.items() if t in scanned}
        if use:
            todo[qid] = use
    res = {"queries": {}, "indexes": {}, "uncovered_scans": {}}
    for qid, *_ in QUERIES:
        scanned = {s.split(" ")[0] for x in qr[qid]["per_exp"].values() for s in x["scans"]}
        left = sorted(scanned - set(qr[qid]["candidates"]))
        if left:
            res["uncovered_scans"][qid] = left
    if not todo:
        return res
    copy = tmp / "bench-index.sqlite"
    src, dst = ro(path), sqlite3.connect(copy)
    src.backup(dst)
    src.close()
    size0 = copy.stat().st_size
    for qid, use in todo.items():
        for t, ddl in use.items():
            name = ddl.split()[2]
            if name in res["indexes"]:
                continue
            t0 = now()
            dst.execute(ddl)
            dst.commit()
            dt = now() - t0
            st = dbstat(dst)
            res["indexes"][name] = {"ddl": ddl, "table": t, "create_s": dt,
                                    "bytes": st.get(name, (0, 0))[0] if st else None, "for": qid}
    dst.close()
    res["file_bytes_before"], res["file_bytes_after"] = size0, copy.stat().st_size
    res["expansion_mask_index"] = mask_index_experiment(copy, exps, reps)
    m = measure_queries_paired({"before": path, "after": copy}, list(todo), exps, reps, qr["params"], plans=("after",))
    before, after = m["before"], m["after"]
    for qid in todo:
        res["queries"][qid] = {e: {"before_s": before[qid]["per_exp"][e]["s_per_call"],
                                   "after_s": after[qid]["per_exp"][e]["s_per_call"],
                                   "sql_before_s": before[qid]["per_exp"][e]["sql_s_per_call"],
                                   "sql_after_s": after[qid]["per_exp"][e]["sql_s_per_call"],
                                   "plan_after": after[qid]["per_exp"][e]["plan"],
                                   "scans_after": after[qid]["per_exp"][e]["scans"]}
                               for e in exps if e in before[qid]["per_exp"]}
    copy.unlink()
    return res


def mask_index_experiment(copy: Path, exps, reps, tables=5) -> dict:
    """Full load of the largest versioned tables: SCAN with (expansion_mask & b) != 0, against an index on
    expansion_mask read with expansion_mask IN (masks having bit b)."""
    c = sqlite3.connect(copy)
    sizes = dbstat(c) or {}
    names = [t for t in user_tables(c) if "expansion_mask" in [r[1] for r in c.execute(f'PRAGMA table_info("{t}")')]]
    names = sorted(names, key=lambda t: -sizes.get(t, (count(c, t), 0))[0])[:tables]
    res = {}
    for t in names:
        name = f"ix_bench_{t}__expansion_mask"
        c.execute(f'CREATE INDEX "{name}" ON "{t}" (expansion_mask)')
        c.commit()
        masks = [r[0] for r in c.execute(f'SELECT DISTINCT expansion_mask FROM "{t}"')]
        d = {"bytes": (dbstat(c) or {}).get(name, (None, 0))[0], "per_exp": {}}
        for e in exps:
            b = BIT[e]
            inl = ", ".join(str(m) for m in masks if m & b) or "NULL"
            scan_q = f'SELECT * FROM "{t}" NOT INDEXED WHERE (expansion_mask & {b}) != 0'
            idx_q = f'SELECT * FROM "{t}" WHERE expansion_mask IN ({inl})'
            c.execute(scan_q).fetchall()
            d["per_exp"][e] = {"scan_s": median_of(lambda: c.execute(scan_q).fetchall(), reps)[0],
                               "index_s": median_of(lambda: c.execute(idx_q).fetchall(), reps)[0],
                               "plan": c.execute("EXPLAIN QUERY PLAN " + idx_q).fetchone()[3],
                               "share": count(c, t) and c.execute(f'SELECT COUNT(*) FROM "{t}" WHERE (expansion_mask & {b}) != 0').fetchone()[0] / count(c, t)}
        c.execute(f'DROP INDEX "{name}"')
        c.commit()
        res[t] = d
    c.close()
    return res


def measure_queries_paired(paths: dict, qids, exps, reps, params, plans=()) -> dict:
    """{label: {qid: {"per_exp": ...}}} for several databases, interleaved query by query and expansion by expansion
    (so that a change of machine load hits every database alike); plans only for the labels in `plans`."""
    dbs = {label: reader(p) for label, p in paths.items()}
    out = {label: {} for label in paths}
    try:
        for qid in qids:
            for e in exps:
                ps = params.get(f"{qid}:{e}")
                if not ps:
                    continue
                for label, db in dbs.items():
                    s, sq, r, plan = time_query(db, qid, e, ps, reps, label in plans)
                    out[label].setdefault(qid, {"per_exp": {}})["per_exp"][e] = {
                        "s_per_call": s, "sql_s_per_call": sq, "plan": plan, "scans": scans(plan)}
    finally:
        for db in dbs.values():
            db.close()
    return out


def report_indexes(ix, exps):
    if not ix["indexes"]:
        say("[6] indexes: no SCAN with a candidate index" + (f"; SCAN without candidate: {ix['uncovered_scans']}"
                                                             if ix["uncovered_scans"] else ""))
        return
    tot = sum(d["bytes"] or 0 for d in ix["indexes"].values())
    say(f"[6] candidate indexes in a copy: {len(ix['indexes'])} indexes, {mib(tot)} MiB "
        f"(file {mib(ix['file_bytes_before'])} -> {mib(ix['file_bytes_after'])} MiB)")
    for name, d in ix["indexes"].items():
        say(f"    {d['ddl']}: {(d['bytes'] or 0) // 1024} KiB, created in {ms(d['create_s'])} ms")
    for qid, per in ix["queries"].items():
        say(f"    {QUERY[qid][2]}: µs per call before -> after, reader | SQL alone: " + ", ".join(
            f"{e} {us(d['before_s'])} -> {us(d['after_s'])} (x{d['before_s'] / d['after_s']:.1f}) | "
            f"{us(d['sql_before_s'])} -> {us(d['sql_after_s'])} (x{d['sql_before_s'] / d['sql_after_s']:.1f})"
            for e, d in per.items()) + "; SCAN after: " + (", ".join(sorted({s for d in per.values() for s in d["scans_after"]})) or "none"))
    if ix["uncovered_scans"]:
        say(f"    SCAN without candidate: {ix['uncovered_scans']}")
    mx = ix.get("expansion_mask_index") or {}
    if mx:
        say("    full load with an index on expansion_mask (IN list) instead of SCAN, ms SCAN -> index (share of rows): "
            + "; ".join(f"{t} ({(d['bytes'] or 0) // 1024} KiB) " + ", ".join(
                f"{e} {ms(x['scan_s'])}->{ms(x['index_s'])} ({x['share']:.0%})" for e, x in d["per_exp"].items())
                for t, d in mx.items()))


# ---------------------------------------------------------------------------------------------- [7] rebuild

def rebuild(src_path: Path, dest: Path) -> dict:
    """Copy of the base with WITHOUT ROWID (primary key not the rowid) and partial indexes (mostly NULL column)."""
    if dest.exists():
        dest.unlink()
    w = sqlite3.connect(str(dest), uri=True)
    src = ro(src_path)
    w.execute(f"PRAGMA page_size = {src.execute('PRAGMA page_size').fetchone()[0]}")
    for p in ("journal_mode = OFF", "synchronous = OFF", "foreign_keys = OFF"):
        w.execute(f"PRAGMA {p}")
    w.execute("ATTACH DATABASE ? AS src", (f"file:{src_path}?mode=ro",))
    without, partial = [], []
    t0 = now()
    for t, sql in src.execute("SELECT name, sql FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' "
                              "ORDER BY name").fetchall():
        info = list(src.execute(f'PRAGMA table_info("{t}")'))
        pk = [r[1] for r in sorted((r for r in info if r[5]), key=lambda r: r[5])]
        has_pk_index = any(o == "pk" for o, _ in index_list(src, t).values())
        order = ""
        if has_pk_index:
            sql = sql.rstrip().rstrip(";") + " WITHOUT ROWID"
            without.append(t)
            order = " ORDER BY " + ", ".join(f'"{c}"' for c in pk)
        w.execute(sql)
        w.execute(f'INSERT INTO main."{t}" SELECT * FROM src."{t}"{order}')
    w.commit()
    for name, t, sql in src.execute("SELECT name, tbl_name, sql FROM sqlite_master WHERE type = 'index' "
                                    "AND sql IS NOT NULL ORDER BY name").fetchall():
        cols = [r[2] for r in src.execute(f'PRAGMA index_info("{name}")')]
        unique = index_list(src, t)[name][1]
        if len(cols) == 1 and not unique and " WHERE " not in sql.upper():
            (c,) = cols
            notnull = {r[1]: r[3] for r in src.execute(f'PRAGMA table_info("{t}")')}[c]
            n, nulls = src.execute(f'SELECT COUNT(*), SUM("{c}" IS NULL) FROM "{t}"').fetchone()
            if not notnull and n and (nulls or 0) / n > 0.5:
                sql = sql.rstrip().rstrip(";") + f' WHERE "{c}" IS NOT NULL'
                partial.append(name)
        w.execute(sql)
    w.commit()
    w.execute("DETACH DATABASE src")
    dt = now() - t0
    w.close()
    src.close()
    return {"without_rowid": without, "partial": partial, "build_s": dt}


def measure_rebuild(path: Path, sz: dict, qr: dict, exps, trials, reps, tmp: Path) -> dict:
    vac, reb = tmp / "bench-vacuum.sqlite", tmp / "bench-rebuilt.sqlite"
    for p in (vac, reb):
        if p.exists():
            p.unlink()
    c = ro(path)
    t0 = now()
    c.execute("VACUUM INTO ?", (str(vac),))
    vac_s = now() - t0
    c.close()
    info = rebuild(path, reb)
    res = {"original_bytes": sz["file_bytes"], "vacuum_bytes": vac.stat().st_size, "vacuum_s": vac_s,
           "rebuilt_bytes": reb.stat().st_size, **info}
    cv, cr = ro(vac), ro(reb)
    sv, srb = dbstat(cv), dbstat(cr)
    mism = [t for t in sz["tables"] if count(cr, t) != sz["tables"][t]["rows"] or count(cv, t) != sz["tables"][t]["rows"]]
    res["row_count_mismatch"] = mism
    if sv is not None:
        wr = {}
        for t in info["without_rowid"]:
            pkb = sum(sv.get(i, (0, 0))[0] for i, (o, _) in index_list(cv, t).items() if o == "pk")
            wr[t] = (sv.get(t, (0, 0))[0] + pkb, srb.get(t, (0, 0))[0])
        res["without_rowid_bytes"] = wr
        res["partial_bytes"] = {i: (sv.get(i, (0, 0))[0], srb.get(i, (0, 0))[0]) for i in info["partial"]}
    cv.close()
    cr.close()
    runs = {}
    for _ in range(min(trials, 2)):  # interleaved, so that both copies see the same machine state
        for label, p in (("vacuum", vac), ("rebuilt", reb)):
            for e in exps:
                t0 = now()
                load_cmdb(p, e)
                t1 = now()
                load_sql(p, e)
                runs.setdefault((label, e), []).append((t1 - t0, now() - t1))
    for label in ("vacuum", "rebuilt"):
        res[f"load_{label}"] = {e: {"reader_s": statistics.median(x for x, _ in runs[(label, e)]),
                                    "sql_s": statistics.median(y for _, y in runs[(label, e)])} for e in exps}
    m = measure_queries_paired({"vacuum": vac, "rebuilt": reb}, [x[0] for x in QUERIES], exps, reps, qr["params"])
    for label, q in m.items():
        res[f"queries_{label}"] = {qid: {e: (d["s_per_call"], d["sql_s_per_call"]) for e, d in q[qid]["per_exp"].items()}
                                   for qid in q}
    for p in (vac, reb):
        p.unlink()
    return res


def report_rebuild(rb, ld, exps):
    say(f"[7] storage: file {mib(rb['original_bytes'])} MiB, VACUUM INTO {mib(rb['vacuum_bytes'])} MiB "
        f"({ms(rb['vacuum_s'])} ms), rebuilt {mib(rb['rebuilt_bytes'])} MiB ({rb['build_s']:.1f} s) with "
        f"{len(rb['without_rowid'])} WITHOUT ROWID tables and {len(rb['partial'])} partial indexes; row counts "
        + ("identical" if not rb["row_count_mismatch"] else f"DIFFER {rb['row_count_mismatch']}"))
    if "without_rowid_bytes" in rb:
        w = rb["without_rowid_bytes"]
        a, b = sum(x for x, _ in w.values()), sum(y for _, y in w.values())
        top = sorted(w.items(), key=lambda kv: kv[1][1] - kv[1][0])[:5]
        say(f"    WITHOUT ROWID: table + primary-key index {mib(a)} -> {mib(b)} MiB; most: " + ", ".join(
            f"{t} {mib(x)}->{mib(y)}" for t, (x, y) in top))
        p = rb["partial_bytes"]
        a, b = sum(x for x, _ in p.values()), sum(y for _, y in p.values())
        top = sorted(p.items(), key=lambda kv: kv[1][1] - kv[1][0])[:5]
        say(f"    partial indexes: {mib(a)} -> {mib(b)} MiB; most: " + ", ".join(
            f"{i} {mib(x)}->{mib(y)}" for i, (x, y) in top))
    say("    full load ms (reader / SQL): " + "; ".join(
        f"{e} original {ms(ld[e]['reader_s'])}/{ms(ld[e]['sql_s'])}, vacuum {ms(rb['load_vacuum'][e]['reader_s'])}/"
        f"{ms(rb['load_vacuum'][e]['sql_s'])}, rebuilt {ms(rb['load_rebuilt'][e]['reader_s'])}/"
        f"{ms(rb['load_rebuilt'][e]['sql_s'])}" for e in exps))
    qv, qb = rb["queries_vacuum"], rb["queries_rebuilt"]

    def avg(d, i):
        return statistics.mean(x[i] for x in d.values())
    say("    queries µs per call, mean over expansions, vacuum -> rebuilt (reader | SQL alone): " + ", ".join(
        f"{qid} {us(avg(qv[qid], 0))}->{us(avg(qb[qid], 0))} | {us(avg(qv[qid], 1))}->{us(avg(qb[qid], 1))}"
        for qid in qv if qv[qid]))


# ---------------------------------------------------------------------------------------------- main

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("base", nargs="?", default=str(ROOT / "out/cmdb.sqlite"))
    ap.add_argument("--json", help="write every measure to this JSON file")
    ap.add_argument("--exp", default="vtw", help="expansions to measure (default vtw)")
    ap.add_argument("--trials", type=int, default=3, help="full loads per expansion (median)")
    ap.add_argument("--reps", type=int, default=5, help="repetitions of each query over its keys (median)")
    ap.add_argument("--keys", type=int, default=50, help="keys per query and expansion")
    ap.add_argument("--quick", action="store_true", help="1 trial, 2 repetitions, 20 keys, no rebuild")
    ap.add_argument("--no-sources", action="store_true", help="skip the comparison with the sources")
    ap.add_argument("--no-rebuild", action="store_true", help="skip [7] (VACUUM INTO and the rebuilt copy)")
    ap.add_argument("--tmp", help="directory for the temporary copies (default: a new temporary directory)")
    ap.add_argument("--keep", action="store_true", help="keep the temporary directory")
    a = ap.parse_args(argv)
    if a.quick:
        a.trials, a.reps, a.keys, a.no_rebuild = 1, 2, 20, True
    path = Path(a.base).resolve()
    if not path.exists():
        say(f"no database {path}")
        return 1
    exps = tuple(e for e in a.exp if e in BIT)
    made = a.tmp is None
    tmp = Path(a.tmp) if a.tmp else Path(tempfile.mkdtemp(prefix="cmdb-bench-"))
    tmp.mkdir(parents=True, exist_ok=True)
    t_all = now()
    say(f"bench {path} ({mib(path.stat().st_size)} MiB), expansions {''.join(exps)}, trials {a.trials}, "
        f"reps {a.reps}, keys {a.keys}, SQLite {sqlite3.sqlite_version}")
    out = {"base": str(path), "sqlite": sqlite3.sqlite_version, "expansions": exps,
           "settings": {"trials": a.trials, "reps": a.reps, "keys": a.keys}}
    try:
        out["size"] = sz = measure_size(path)
        report_size(sz)
        out["pattern_a"] = pa = measure_pattern_a(path)
        report_pattern_a(pa)
        if not a.no_sources:
            out["sources"] = sr = measure_sources(sz, pa, exps)
            report_sources(sr, exps)
        out["load"] = ld = measure_load(path, exps, a.trials, with_sources=not a.no_sources)
        report_load(ld, exps)
        out["queries"] = qr = measure_queries(path, exps, a.keys, a.reps)
        report_queries(qr, exps)
        out["indexes"] = ix = measure_indexes(path, qr, exps, a.reps, tmp)
        report_indexes(ix, exps)
        if not a.no_rebuild:
            out["rebuild"] = rb = measure_rebuild(path, sz, qr, exps, a.trials, a.reps, tmp)
            report_rebuild(rb, ld, exps)
    finally:
        if made and not a.keep:
            shutil.rmtree(tmp, ignore_errors=True)
    out["elapsed_s"] = now() - t_all
    say(f"done in {out['elapsed_s']:.0f} s")
    if a.json:
        Path(a.json).write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
        say(f"JSON: {a.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
