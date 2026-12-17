#!/usr/bin/env python3
"""CLS check (D42): the stats each core of the snapshot gives every creature with CLS, against the archived
pre-CLS columns (legacy_creature_stats). A gap is a lead, not a verdict: the old values can be wrong.

    python3 -I tools/cls_check.py [base]            # gaps per field and expansion, distribution, farthest creatures
    python3 -I tools/cls_check.py -n 20 -e w        # 20 creatures per expansion, WotLK only
    python3 -I tools/cls_check.py --spawned --rank 1,2,3 -n 5   # spawned elites and bosses only
    python3 -I tools/cls_check.py --entry 10184     # one creature: CLS stats and archive, per expansion
    python3 -I tools/cls_check.py --markdown        # tables of the CLS verification report
    python3 -I tools/cls_check.py --check           # light mode for tools/check.py: coherence only, gaps never fail

The stats come from tools/cls.py (exact emulation of Creature::SelectLevel and of the creature stat system of
the snapshot cores, without auras, default rates), read from cmdb as a core would (tools/cmdb_read.py).
Comparison at face value, field by field:
  health / mana     MinLevel* with the value at min_level, MaxLevel* with the value at max_level
  armor, damage, AP one old value for the whole level range: gap 0 when it lies between the lowest and the highest
                    CLS value of the range, else relative gap to the nearest one
  *OLD              not compared: inputs of the old damage formula (oldMainMinDmg, without effect in the snapshot
                    cores), archived with BaseDamageExp*OLD in legacy_classlevelstats (D45)
Gap = (old - CLS) / CLS. `old = 0` (column never filled) and `CLS = 0` are counted apart.
--check fails (exit 1) only if the computation is incoherent: a creature without CLS at one of its levels
(the fallback would be reached, D41) without an override covering its groups (the sources selecting it, kept by
R-CLS-FALLBACK-KEPT, D44, are printed and left out of the comparison),
a final value out of range, a projection without override that is not the identity, or a creature_cls_override row
whose projection to its old core misses an overridden field at its ends. The farthest creatures listed are spawned ones
(creature, creature_spawn_entry).
Decisions D41, D42.
"""
from __future__ import annotations

import argparse
import math
import statistics
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

sys.dont_write_bytecode = True
TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(ROOT))
import cls  # noqa: E402
from cmdb_read import CmdbReader  # noqa: E402

# old column -> (final field, how it is compared)
FIELDS = {
    "MinLevelHealth": ("health", "min"), "MaxLevelHealth": ("health", "max"),
    "MinLevelMana": ("mana", "min"), "MaxLevelMana": ("mana", "max"),
    "Armor": ("armor", "range"),
    "MinMeleeDmg": ("melee_min", "range"), "MaxMeleeDmg": ("melee_max", "range"),
    "MinRangedDmg": ("ranged_min", "range"), "MaxRangedDmg": ("ranged_max", "range"),
    "MeleeAttackPower": ("melee_ap", "range"), "RangedAttackPower": ("ranged_ap", "range"),
}
BUCKETS = ((0.01, "<=1%"), (0.05, "<=5%"), (0.10, "<=10%"), (0.25, "<=25%"), (0.50, "<=50%"), (math.inf, ">50%"))
SCORE = ("MinLevelHealth", "MaxLevelHealth", "MinMeleeDmg", "MaxMeleeDmg")   # fields ranking the farthest creatures


def gap(old: float, lo: float, hi: float):
    """Relative gap of the old value to the CLS interval [lo, hi]: 0 inside; None if CLS is 0 there."""
    if lo <= old <= hi:
        return 0.0
    ref = lo if old < lo else hi
    if ref == 0:
        return None
    return (old - ref) / abs(ref)


class Result:
    def __init__(self) -> None:
        self.per_creature = defaultdict(dict)  # exp -> entry -> {column: gap, or 'old = 0' / 'CLS = 0'}
        self.rank: dict = {}                   # (exp, entry) -> creature_rank
        self.names: dict = {}
        self.spawned = defaultdict(set)        # exp -> entries with a spawn (creature or creature_spawn_entry)
        self.source_fallback: list[str] = []
        self.errors: list[str] = []
        self.stats = Counter()


def run(db_path: str, exps: str, check: bool) -> Result:
    res = Result()
    with CmdbReader(db_path) as db:
        for e in exps:
            table = cls.ClsTable(e, db.rows("creature_classlevelstats", e))
            legacy = db.keyed("legacy_creature_stats", e, ("creature_id",))
            overrides = db.keyed("creature_cls_override", e, ("creature_id",))
            if not check:
                res.spawned[e] = {r["creature_id"] for r in db.rows("creature", e)} | {
                    r["creature_id"] for r in db.rows("creature_spawn_entry", e)}
            for r in db.rows("creature_template", e):
                entry = r["entry"]
                res.names[entry] = r["name"]
                res.rank[(e, entry)] = r["creature_rank"]
                res.stats[f"{e} creatures"] += 1
                info = cls.load_fix(e, cls.info_from_cmdb(e, r), table)
                ov = overrides.get((entry,))
                src = cls.source_fallback(e, info, table)
                if src:                       # the source selects the fallback: kept only by an override (D44)
                    lacking = sorted(src - cls.covered(ov))
                    if lacking:
                        res.errors.append(f"{e} {entry}: fallback reached without an override covering {lacking}")
                        continue
                    res.stats[f"{e} overrides"] += 1
                    pr = cls.project(e, info, table, ov)
                    if pr.mismatches:
                        res.errors.append(f"{e} {entry}: kept fallback not reproduced by the old core: {pr.mismatches[:3]}")
                    res.source_fallback.append(f"{e} {entry} {r['name']}")
                    continue
                lo_l, hi_l = info["MinLevel"], info["MaxLevel"]
                per_level = {}
                for lv in range(lo_l, hi_l + 1):
                    b = cls.select_level(e, info, lv, table)
                    if b.old:
                        res.errors.append(f"{e} {entry} level {lv}: groups {sorted(b.old)} from the old columns")
                    s = cls.finals(e, info, b)
                    if not (1 <= s["health"] < 1 << 32) or any(
                            isinstance(v, float) and not math.isfinite(v) for v in s.values()):
                        res.errors.append(f"{e} {entry} level {lv}: final value out of range {s}")
                    per_level[lv] = s
                res.stats[f"{e} creature levels"] += len(per_level)
                p = cls.project(e, info, table, None, check=False)
                if p.groups or any(p.columns[k] != info[k] or p.columns[k] < 0 for k in cls.SELECTORS):
                    res.errors.append(f"{e} {entry}: projection without override is not the identity")
                if ov is not None:
                    res.stats[f"{e} overrides"] += 1
                    pr = cls.project(e, info, table, ov, cls.legacy_from_archive(legacy.get((entry,))))
                    want = {cls.OVERRIDE[k][1] for k, v in ov.items() if k in cls.OVERRIDE and v is not None}
                    bad = [m for m in pr.mismatches if m[1] in want and m[0] in (lo_l, hi_l, pr.anchor)]
                    if bad:
                        res.errors.append(f"{e} {entry}: override not reproduced by the old core: {bad[:3]}")
                if check:
                    continue
                old = cls.legacy_from_archive(legacy.get((entry,)))
                row = {}
                for col, (fld, how) in FIELDS.items():
                    x = old[col]
                    if how == "min":
                        lo = hi = per_level[lo_l][fld]
                    elif how == "max":
                        lo = hi = per_level[hi_l][fld]
                    else:
                        vals = [s[fld] for s in per_level.values()]
                        lo, hi = min(vals), max(vals)
                    if x == 0 and hi != 0:
                        row[col] = "old = 0"
                        continue
                    g = gap(x, lo, hi)
                    row[col] = "CLS = 0" if g is None else g
                res.per_creature[e][entry] = row
    return res


def bucket_line(gs: list[float]) -> str:
    c = Counter()
    for g in gs:
        for lim, name in BUCKETS:
            if abs(g) <= lim:
                c[name] += 1
                break
    n = len(gs) or 1
    return "  ".join(f"{name} {100 * c[name] / n:5.1f}%" for _, name in BUCKETS)


def report(res: Result, exps: str, n: int, spawned_only: bool = False, ranks: set | None = None,
           markdown: bool = False) -> None:
    """Distribution per old column (all creatures, or spawned ones), then the farthest spawned creatures."""
    for e in exps:
        rows = res.per_creature[e]
        spawned = res.spawned[e]
        keys = [k for k in rows if (not spawned_only or k in spawned) and (ranks is None or res.rank[(e, k)] in ranks)]
        scope = ("spawned " if spawned_only else "") + (f"rank {sorted(ranks)} " if ranks is not None else "")
        print(f"{'### ' if markdown else '== '}{e}: {len(keys)} {scope}creatures, {res.stats[f'{e} creature levels']} "
              f"creature levels computed, {res.stats[f'{e} overrides']} overrides")
        head = ["old column", "compared", "old=0", "CLS=0", "median"] + [name for _, name in BUCKETS]
        if markdown:
            print("\n| " + " | ".join(head) + " |\n|" + "---|" * len(head))
        else:
            print("   " + " ".join(f"{h:>8s}" if i else f"{h:18s}" for i, h in enumerate(head)))
        for col in FIELDS:
            vals = [rows[k].get(col) for k in keys if col in rows[k]]
            gs = [v for v in vals if isinstance(v, float)]
            c = Counter()
            for g in gs:
                c[next(name for lim, name in BUCKETS if abs(g) <= lim)] += 1
            med = statistics.median(gs) if gs else 0.0
            cells = [col, str(len(gs)), str(vals.count("old = 0")), str(vals.count("CLS = 0")), f"{100 * med:+.1f}%"] + [
                f"{100 * c[name] / (len(gs) or 1):.1f}%" for _, name in BUCKETS]
            if markdown:
                print("| " + " | ".join(f"`{x}`" if i == 0 else x for i, x in enumerate(cells)) + " |")
            else:
                print("   " + " ".join(f"{x:>8s}" if i else f"{x:18s}" for i, x in enumerate(cells)))
        score = {k: max((abs(rows[k][c]) for c in SCORE if isinstance(rows[k].get(c), float)), default=0.0) for k in keys}
        far = sorted((k for k in score if score[k] > 0 and k in spawned), key=lambda k: -score[k])[:n]
        n10 = sum(1 for s in score.values() if s > 0.10)
        n10s = sum(1 for k, s in score.items() if s > 0.10 and k in spawned)
        print(f"{'' if markdown else '   '}creatures with a health or melee damage gap above 10%: {n10} ({n10s} spawned)")
        if far:
            print(f"{'' if markdown else '   '}farthest spawned creatures (max |gap| of health and melee damage):")
            for k in far:
                v = rows[k]
                parts = " ".join(f"{c}={100 * v[c]:+.0f}%" for c in SCORE if isinstance(v.get(c), float))
                print(f"{'- ' if markdown else '     '}{k:6d} {res.names.get(k, '')[:28]:28s} {parts}")
        if markdown:
            print()


def show_entry(db_path: str, entry: int) -> None:
    with CmdbReader(db_path) as db:
        for e in cls.EXPS:
            ct = db.keyed("creature_template", e, ("entry",), "entry = ?", (entry,))
            r = ct.get((entry,))
            if r is None:
                continue
            table = cls.ClsTable(e, db.rows("creature_classlevelstats", e))
            info = cls.load_fix(e, cls.info_from_cmdb(e, r), table)
            lg = db.keyed("legacy_creature_stats", e, ("creature_id",), "creature_id = ?", (entry,)).get((entry,))
            old = cls.legacy_from_archive(lg)        # read only when the core itself falls back (source fallback)
            print(f"== {e} {entry} {r['name']}  levels {info['MinLevel']}-{info['MaxLevel']} class {info['UnitClass']} "
                  f"rank {info['Rank']} expansion {info['Expansion']}  HM {info['HealthMultiplier']:g} "
                  f"DM {info['DamageMultiplier']:g} AM {info['ArmorMultiplier']:g}")
            for lv in sorted({info["MinLevel"], info["MaxLevel"]}):
                b = cls.select_level(e, info, lv, table, old)
                s = cls.finals(e, info, b)
                what = f"old columns ({','.join(sorted(b.old))})" if b.old else "CLS"
                print(f"   {what} level {lv}: " + " ".join(
                    f"{k}={v:.2f}" if isinstance(v, float) else f"{k}={v}" for k, v in s.items()
                    if k in ("health", "mana", "armor", "melee_ap", "ranged_ap", "melee_min", "melee_max",
                             "ranged_min", "ranged_max")))
            if lg:
                print("   archive: " + " ".join(f"{k}={v:g}" if isinstance(v, float) else f"{k}={v}"
                                              for k, v in lg.items() if k not in ("creature_id", "expansion_mask")))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("base", nargs="?", default=str(ROOT / "out/cmdb.sqlite"))
    ap.add_argument("-n", type=int, default=10, help="farthest creatures shown per expansion")
    ap.add_argument("-e", "--exp", default="vtw")
    ap.add_argument("--entry", type=int, help="show one creature")
    ap.add_argument("--check", action="store_true", help="coherence only (tools/check.py); gaps never fail")
    ap.add_argument("--spawned", action="store_true", help="distribution of the spawned creatures only")
    ap.add_argument("--rank", help="creature ranks kept (comma separated: 0 normal, 1 elite, 2 rare elite, 3 boss, 4 rare)")
    ap.add_argument("--markdown", action="store_true", help="tables of the CLS verification report (Markdown)")
    args = ap.parse_args(argv)
    if args.entry:
        show_entry(args.base, args.entry)
        return 0
    t0 = time.time()
    res = run(args.base, args.exp, args.check)
    if not args.check:
        ranks = {int(x) for x in args.rank.split(",")} if args.rank else None
        report(res, args.exp, args.n, args.spawned, ranks, args.markdown)
    for line in res.source_fallback:
        print(f"   note: source selects the old fallback, kept by creature_cls_override (R-CLS-FALLBACK-KEPT, D44): {line}")
    for err in res.errors[:10]:
        print(f"   ERROR {err}")
    tot = sum(v for k, v in res.stats.items() if k.endswith("creature levels"))
    ok = not res.errors
    print(f"{'OK' if ok else 'FAIL'}  cls: {sum(v for k, v in res.stats.items() if k.endswith(' creatures'))} creatures, "
          f"{tot} creature levels computed, {sum(v for k, v in res.stats.items() if k.endswith('overrides'))} overrides, "
          f"{len(res.errors)} incoherences ({time.time() - t0:.0f}s)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
