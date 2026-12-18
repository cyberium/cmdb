#!/usr/bin/env python3
"""Column coverage matrix: every column of every source table gets a status.

Reads the '-- <- source' and '-- x source: reason' comments of a schema file and every
column of the 3 world DBs + 3 spell DBs; writes a TSV and prints a summary.

    python3 -I tools/coverage.py db/schema.sql generator/data/column-coverage.tsv

Status (identifiers read by the checks): 'kept' (column kept, target given), 'flag' (folded into a semantic flag column),
'dropped' (column dropped, reason given), 'table dropped' (whole table dropped, reason).
A source column without status is an error (exit code 1).
"""
from __future__ import annotations

import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import sources as src  # noqa: E402


def pattern(entry: str):
    """'npc_text.text0_0..text7_0 (exact match)' -> regex on 'table.column'."""
    entry = re.sub(r"\s*\(.*?\)\s*$", "", entry.strip())
    entry = entry.split(" ")[0]
    if ".." not in entry and "*" not in entry:
        return None, entry
    left = entry.split("..")[0]
    rx = re.escape(left).replace(r"\*", ".*")
    rx = re.sub(r"\d+", r"\\d+", rx)
    if "_loc" in entry and ".." in entry:
        rx = re.escape(left.rsplit("_loc", 1)[0]) + r"_loc\d+"
    return re.compile("^" + rx + "$"), None


def parse(schema: Path):
    kept: dict[str, list[str]] = defaultdict(list)     # 'table.col' -> targets
    pats: list[tuple[re.Pattern, str]] = []
    dropped_cols: dict[str, str] = {}
    dropped_tables: dict[str, str] = {}
    cur = None
    for line in schema.read_text(encoding="utf-8").splitlines():
        m = re.match(r"CREATE TABLE (\w+)", line)
        if m:
            cur = m.group(1)
            continue
        m = re.match(r"-- x table (\w+): (.*)", line)
        if m:
            dropped_tables[m.group(1)] = m.group(2)
            continue
        m = re.match(r"-- x ([\w.]+): (.*)", line)
        if m:
            dropped_cols[m.group(1)] = m.group(2)
            continue
        m = re.match(r"\s+(\w+) [A-Z(0-9)]+.*?-- <- (.*)$", line)
        if m and cur:
            target = f"{cur}.{m.group(1)}"
            srcs, _, note = m.group(2).partition(" | ")
            flagged = "semantic flags" in note
            for entry in re.split(r",\s*(?=[\w.]+\.)|,\s*(?=\w+\s)", srcs):
                entry = entry.strip()
                if not entry:
                    continue
                if entry.startswith("spell DB "):
                    entry = "spell_template." + entry[len("spell DB "):]
                rx, exact = pattern(entry)
                tag = ("flag:" if flagged else "") + target
                if rx:
                    pats.append((rx, tag))
                else:
                    kept[exact].append(tag)
    return kept, pats, dropped_cols, dropped_tables


def main():
    schema = Path(sys.argv[1])
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else None
    kept, pats, dcols, dtabs = parse(schema)
    cols: dict[tuple[str, str], str] = {}
    for e in src.EXPANSIONS:
        conn = src.connect(e)
        for (t,) in conn.execute("SELECT name FROM sqlite_master WHERE type='table'"):
            if t.startswith("_mysql_"):        # metadata of the source caches (load_sources.py), not source data
                continue
            for c in src.columns(conn, t):
                cols[(t, c)] = cols.get((t, c), "") + e
        for c in src.columns(conn, "spell.spell_template"):
            cols[("spell_template", c)] = cols.get(("spell_template", c), "").replace(e, "") + e
    rows = []
    stats = Counter()
    missing = []
    for (t, c), pres in sorted(cols.items()):
        key = f"{t}.{c}"
        pres = "".join(x if x in pres else "-" for x in "vtw")
        if key in kept:
            targets = sorted(set(kept[key]))
            status = "flag" if all(x.startswith("flag:") for x in targets) else "kept"
            detail = ", ".join(x.replace("flag:", "") for x in targets)
        elif key in dcols:
            status, detail = "dropped", dcols[key]
        else:
            hit = [tag for rx, tag in pats if rx.match(key)]
            if hit:
                status = "flag" if all(x.startswith("flag:") for x in hit) else "kept"
                detail = ", ".join(sorted({x.replace("flag:", "") for x in hit}))
            elif t in dtabs:
                status, detail = "table dropped", dtabs[t]
            else:
                status, detail = "NO STATUS", ""
                missing.append(key)
        stats[status] += 1
        rows.append((t, c, pres, status, detail))
    if out:
        with open(out, "w", encoding="utf-8") as fh:
            fh.write("source_table\tsource_column\tpresence_vtw\tstatus\ttarget_or_reason\n")
            for r in rows:
                fh.write("\t".join(r) + "\n")
    tables = {t for t, _ in cols}
    print(f"{len(tables)} source tables, {len(rows)} source columns: " + ", ".join(f"{k} {v}" for k, v in stats.most_common()))
    if missing:
        print(f"WITHOUT STATUS ({len(missing)}): " + ", ".join(missing[:40]))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
