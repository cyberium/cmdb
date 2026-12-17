"""Differences between the three expansions in the database: where Vanilla, TBC and WotLK disagree, and how.

    python3 -I tools/diffs.py [--base out/db.sqlite] [--out out/diffs] [--table creature_template ...]

cmdb stores an entity once and only what differs per expansion, so every difference between the three versions is
explicit: some are real changes of Blizzard between 1.12, 2.4.3 and 3.3.5a, others are fixes made in one database and
never ported to the others, conventions of one database, or noise. This report maps them so they can be sorted out
(updates/); it never changes anything.

For every table read per expansion as its core reads it (tools/cmdb_read.py), every entity (Pattern A key, or logical
key of a versioned table) present in two or three expansions, every column whose values differ:
  pattern   which expansion is the odd one when all three have the entity: `v` (Vanilla differs, TBC = WotLK),
            `t` (TBC differs: often a fix of tbc-db not ported), `w` (WotLK differs: often a change of Blizzard),
            `vtw` (all three differ); with two expansions: `v|t`, `v|w`, `t|w`
  magnitude numbers: the spread (max - min); flag columns: the semantic bits that differ (meta_flag_bit);
            spawns: the distance between the positions (one pseudo-column `position`)
  frequent  the triples (v, t, w) that repeat most in a column: a triple found thousands of times is usually a
            convention of one database (e.g. scale 0 for "default size"), to prove equivalent in the cores, not
            entity by entity
Spawns of a creature (or gameobject) present in all three expansions, on a map of all three: number of spawns per map
and expansion (density, e.g. too many yetis), spawns absent from some expansions, and pairs of spawns of the same
entity in complementary expansions less than 5 yards apart (one spawn split in two).
Output: out/diffs/REPORT.md (summary), out/diffs/<table>.tsv (every difference), spawns-*.tsv.
"""
from __future__ import annotations

import argparse
import math
import sqlite3
import statistics
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from cmdb_read import CmdbReader  # noqa: E402

EXPS = ("v", "t", "w")
SKIP_COLS = {"expansion_mask", "override_mask", "override_mask_2"}
POSITION = ("pos_x", "pos_y", "pos_z")
SPAWNS = {"creature": ("creature_id", "creature_template"), "gameobject": ("gameobject_id", "gameobject_template")}
LABEL = {"creature_template": "name", "gameobject_template": "name", "item_template": "name", "quest_template": "title"}
TOP = 12


def pattern(vals: dict) -> str | None:
    """Odd one out among the expansions present; None when every value is equal."""
    present = [e for e in EXPS if e in vals]
    if len(set(_norm(vals[e]) for e in present)) == 1:
        return None
    if len(present) == 2:
        return "|".join(present)
    v, t, w = (_norm(vals[e]) for e in EXPS)
    if t == w:
        return "v"
    if v == w:
        return "t"
    if v == t:
        return "w"
    return "vtw"


def _norm(x):
    return ("f", x.hex()) if isinstance(x, float) else x


def fmt(x) -> str:
    if x is None:
        return "NULL"
    if isinstance(x, str):
        return x.replace("\t", " ").replace("\n", "\\n")[:80]
    return repr(x)


class Report:
    def __init__(self, db: CmdbReader, out: Path):
        self.db, self.out = db, out
        self.flag_bits = defaultdict(dict)        # (table, column) -> {bit: name}
        for t, c, b, n in db.conn.execute("SELECT table_name, column_name, bit_index, flag_name FROM meta_flag_bit"):
            self.flag_bits[(t, c)][b] = n
        self.summary: list[str] = []
        # (table, column) -> expansions where the column has no object (absent from that source, D24, D48): its value
        # there means nothing, so it is never compared
        self.absent = defaultdict(set)
        bit = {1: "v", 2: "t", 4: "w"}
        for t, c, b in db.conn.execute("SELECT table_name, column_name, expansion_bit FROM meta_absent_column"):
            self.absent[(t, c)].add(bit[b])
        self.found: dict[str, set] = {}             # table -> {(key, column)} with a difference (tests, self-check)

    def per_expansion(self, table: str) -> tuple[list[str], dict]:
        """(logical key columns, {key: {exp: row}}) of a Pattern A or versioned table."""
        kind = self.db.kind(table)
        key = [c for c in self.db.primary_key(table) if c != "expansion_mask"] or \
            [c for c in self.db.columns(table) if c != "expansion_mask"]
        rows = defaultdict(dict)
        for e in EXPS:
            for k, r in self.db.keyed(table, e, key).items():     # two rows of one key and expansion: CmdbReadError
                rows[k][e] = r
        return key, rows

    def table(self, table: str) -> None:
        key, rows = self.per_expansion(table)
        cols = [c for c in self.db.columns(table) if c not in SKIP_COLS and c not in key]
        spawn = table in SPAWNS
        if spawn:
            cols = [c for c in cols if c not in POSITION] + ["position"]
        label = LABEL.get(table) or (SPAWNS[table][0] if spawn else None)
        multi = {k: r for k, r in rows.items() if len(r) >= 2}
        by_col = defaultdict(Counter)              # column -> pattern -> entities
        mags = defaultdict(list)                   # column -> spreads (numbers) / distances
        bits = defaultdict(Counter)                # column -> differing flag bit names
        triples = defaultdict(Counter)             # column -> (v, t, w) -> entities
        textcol = set()
        ent_pat = Counter()
        lines = []
        for k, per in multi.items():
            diff_any = set()
            for col in cols:
                if col == "position":
                    vals = {e: tuple(r[c] for c in POSITION) for e, r in per.items()}
                else:
                    vals = {e: r[col] for e, r in per.items() if e not in self.absent.get((table, col), ())}
                if len(vals) < 2:
                    continue
                p = pattern(vals)
                if p is None:
                    continue
                diff_any.add(p)
                by_col[col][p] += 1
                self.found.setdefault(table, set()).add((k, col))
                mag = ""
                if col == "position":
                    pts = list(vals.values())
                    d = max(math.dist(a, b) for i, a in enumerate(pts) for b in pts[i + 1:])
                    mags[col].append(d)
                    mag = f"{d:.2f} yd"
                elif (table, col) in self.flag_bits:
                    xs = [vals[e] or 0 for e in vals]
                    diff = 0
                    for a in xs:
                        for b in xs:
                            diff |= a ^ b
                    names = [self.flag_bits[(table, col)].get(i, f"bit{i}") for i in range(63) if diff >> i & 1]
                    bits[col].update(names)
                    mag = " ".join(names)
                else:
                    if any(isinstance(x, str) for x in vals.values()):
                        textcol.add(col)
                    nums = [x for x in vals.values() if isinstance(x, (int, float))]
                    if len(nums) >= 2:
                        mags[col].append(max(nums) - min(nums))
                        mag = f"{max(nums) - min(nums):g}"
                if len(vals) == 3 and col != "position":
                    triples[col][tuple(fmt(vals[e]) for e in EXPS)] += 1
                lab = fmt(next(iter(per.values()))[label]) if label else ""
                lines.append("\t".join([" ".join(map(str, k)), lab, col, p] + [fmt(vals[e]) if e in vals else "-"
                                                                               for e in EXPS] + [mag]))
            for p in diff_any:
                ent_pat[p] += 1
        with open(self.out / f"{table}.tsv", "w", encoding="utf-8") as fh:
            fh.write("\t".join([" ".join(key), label or "", "column", "pattern", "v", "t", "w", "magnitude"]) + "\n")
            fh.write("\n".join(lines) + ("\n" if lines else ""))
        presence = Counter("".join(e for e in EXPS if e in r) for r in rows.values())
        if not lines and len(presence) <= 1:
            return
        ndiff = len({ln.split("\t", 1)[0] for ln in lines})
        s = [f"### `{table}`", "",
             f"{len(rows):,} entities; present in: " + ", ".join(f"{p or '-'} {n:,}" for p, n in presence.most_common())
             + f". In two or three expansions: {len(multi):,}, **with a difference: {ndiff:,}** "
             f"(odd one: " + ", ".join(f"{p} {n:,}" for p, n in ent_pat.most_common()) + ").", ""]
        if by_col:
            s += ["| Column | Entities | Odd one (v / t / w / vtw / pairs) | Magnitude | Most frequent (v, t, w) |",
                  "|---|---:|---|---|---|"]
            for col, pc in sorted(by_col.items(), key=lambda kv: -sum(kv[1].values()))[:TOP]:
                n = sum(pc.values())
                odd = " / ".join(str(pc.get(p, 0)) for p in ("v", "t", "w", "vtw")) + \
                    f" / {sum(c for p, c in pc.items() if '|' in p)}"
                if col in bits:
                    mag = ", ".join(f"{b} {c}" for b, c in bits[col].most_common(3))
                elif mags[col]:
                    m = mags[col]
                    mag = (f"median {statistics.median(m):.2f} yd; < 1 yd {sum(d < 1 for d in m)}, >= 5 yd "
                           f"{sum(d >= 5 for d in m)}" if col == "position" else
                           f"median {statistics.median(m):g}, max {max(m):g}")
                else:
                    mag = "text" if col in textcol else ""
                freq = "; ".join(f"({', '.join(tr)}) {c}" for tr, c in triples[col].most_common(2)) if triples[col] else ""
                s.append(f"| `{col}` | {n:,} | {odd} | {mag} | {freq[:110]} |")
            if len(by_col) > TOP:
                s.append(f"| … {len(by_col) - TOP} more columns | | | | |")
            s.append("")
        self.summary += s

    def spawns(self, table: str) -> None:
        ref, tmpl = SPAWNS[table]
        everywhere = {r[0] for r in self.db.conn.execute(f'SELECT entry FROM "{tmpl}" WHERE expansion_mask = 7')}
        maps_all = None
        per = {e: [r for r in self.db.rows(table, e) if r[ref] in everywhere] for e in EXPS}
        maps = {e: {r["map_id"] for r in per[e]} for e in EXPS}
        maps_all = maps["v"] & maps["t"] & maps["w"]
        count = defaultdict(Counter)                       # (entity, map) -> exp -> spawns
        for e in EXPS:
            for r in per[e]:
                if r["map_id"] in maps_all:
                    count[(r[ref], r["map_id"])][e] += 1
        name = dict(self.db.conn.execute(f'SELECT entry, name FROM "{tmpl}"'))
        dens = []
        for (ent, m), c in count.items():
            vals = {e: c.get(e, 0) for e in EXPS}
            p = pattern(vals)
            if p:
                dens.append((max(vals.values()) - min(vals.values()), ent, m, p, vals))
        dens.sort(key=lambda x: (-x[0], x[1]))
        with open(self.out / f"spawns-density-{table}.tsv", "w", encoding="utf-8") as fh:
            fh.write(f"{ref}\tname\tmap_id\tpattern\tv\tt\tw\tspread\n")
            for d, ent, m, p, vals in dens:
                fh.write(f"{ent}\t{fmt(name.get(ent))}\t{m}\t{p}\t{vals['v']}\t{vals['t']}\t{vals['w']}\t{d}\n")
        # spawns absent from some expansions, and pairs in complementary expansions less than 5 yards apart
        rows = defaultdict(dict)
        for e in EXPS:
            for r in per[e]:
                if r["map_id"] in maps_all:
                    rows[r["guid"]][e] = r
        partial = {g: r for g, r in rows.items() if len(r) < 3}
        grid = defaultdict(list)
        for g, r in partial.items():
            x = next(iter(r.values()))
            grid[(x[ref], x["map_id"], int(x["pos_x"] // 5), int(x["pos_y"] // 5))].append((g, x, set(r)))
        pairs = []
        for (ent, m, gx, gy), items in grid.items():
            near = [it for dx in (-1, 0, 1) for dy in (-1, 0, 1) for it in grid.get((ent, m, gx + dx, gy + dy), [])]
            for g, x, ex in items:
                for g2, x2, ex2 in near:
                    if g < g2 and not ex & ex2:
                        d = math.dist([x[c] for c in POSITION], [x2[c] for c in POSITION])
                        if d < 5:
                            pairs.append((g, "".join(sorted(ex, key=EXPS.index)), g2,
                                          "".join(sorted(ex2, key=EXPS.index)), ent, m, d))
        with open(self.out / f"spawns-split-{table}.tsv", "w", encoding="utf-8") as fh:
            fh.write(f"guid\tin\tguid_2\tin_2\t{ref}\tmap_id\tdistance_yd\n")
            for g, a, g2, b, ent, m, d in sorted(pairs, key=lambda p: p[-1]):
                fh.write(f"{g}\t{a}\t{g2}\t{b}\t{ent}\t{m}\t{d:.2f}\n")
        absent = Counter("".join(e for e in EXPS if e in r) for r in partial.values())
        pd = Counter(p for *_, p, _ in dens)
        s = [f"### Spawns: `{table}` of a {tmpl.split('_')[0]} present in all three expansions, on a map of all three",
             "",
             f"- **Density** (spawns per map and expansion): {len(dens):,} (entity, map) differ; odd one: "
             + ", ".join(f"{p} {n:,}" for p, n in pd.most_common()) + ". Largest spreads:", ""]
        s += ["| Entity | Map | v | t | w |", "|---|---:|---:|---:|---:|"]
        for d, ent, m, p, vals in dens[:TOP]:
            s.append(f"| {ent} {fmt(name.get(ent))} | {m} | {vals['v']} | {vals['t']} | {vals['w']} |")
        s += ["", f"- **Spawns absent from some expansions**: {len(partial):,} (present in: "
              + ", ".join(f"{p} {n:,}" for p, n in absent.most_common()) + ").",
              f"- **One spawn split in two** (same entity, complementary expansions, < 5 yd apart): {len(pairs):,} "
              f"pairs (`spawns-split-{table}.tsv`).", ""]
        self.summary += s


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--base", type=Path, default=ROOT / "out/db.sqlite")
    ap.add_argument("--out", type=Path, default=ROOT / "out/diffs")
    ap.add_argument("--table", nargs="*", help="only these tables (default: every Pattern A and versioned table)")
    a = ap.parse_args(argv)
    t0 = time.time()
    a.out.mkdir(parents=True, exist_ok=True)
    with CmdbReader(a.base) as db:
        tables = a.table or sorted(t for t in db.tables if not t.endswith("_override") and not t.startswith("meta_")
                                   and not t.startswith("legacy_") and db.kind(t) in ("A", "versioned"))
        r = Report(db, a.out)
        order = sorted(tables, key=lambda t: (db.kind(t) != "A", t))
        for t in order:
            r.table(t)
            if t in SPAWNS:
                r.spawns(t)
        head = ["# Differences between Vanilla, TBC and WotLK", "",
                f"Base `{a.base.name}`, {len(order)} tables. Every difference: `{a.out.name}/<table>.tsv`. "
                "Odd one: `v` Vanilla differs (TBC = WotLK), `t` TBC differs (often a tbc-db fix not ported), "
                "`w` WotLK differs (often a change of Blizzard), `vtw` all differ, `x|y` two expansions only.", ""]
        (a.out / "REPORT.md").write_text("\n".join(head + r.summary) + "\n", encoding="utf-8")
    print(f"{len(order)} tables -> {a.out / 'REPORT.md'} ({time.time() - t0:.0f} s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
