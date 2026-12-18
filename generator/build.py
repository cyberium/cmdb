#!/usr/bin/env python3
"""cmdb generator: out/sources/ (generator/load_sources.py) -> out/cmdb.sqlite, overwritten each run.

    python3 -I generator/build.py [--out out/cmdb.sqlite] [--rules out/rules.tsv]
    python3 -m generator            (from the repository root, without -I)

The database is created from db/schema.sql. Every voluntary change of the data is a
named rule, counted in the rules report (D26). Exit code 1 if an insert broke a constraint
(details in insert-errors.tsv next to the rules report). Then: tools/audit.py, tools/test_witness.py.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent.parent
if not __package__:                       # run as a script: make the package importable
    sys.path.insert(0, str(ROOT))

from generator.context import Context  # noqa: E402
from generator.tables import STEPS, absent, recycled, release, translations  # noqa: E402

DDL = ROOT / "db/schema.sql"

PIPELINE = [
    # stage 2: ids addressed by content (every table may point to a condition or an equipment)
    ("conditions", lambda ctx: ctx.ids.build_conditions()),
    ("equipment", lambda ctx: ctx.ids.build_equipment()),
    # stages 2 and 3: normalize, merge and insert, one builder per domain (generator/tables/)
    *STEPS,
    # stage 3, metadata
    ("flag_registry", lambda ctx: ctx.flags.write_registry(ctx.out)),
    ("recycled_ids", recycled.build),
    ("absent_columns", absent.build),
    # step 2 bis, translations (D12, D21, D54-D57): after the entities they name, their lineages and absent columns
    ("translations", translations.build),
    ("id_remaps", lambda ctx: ctx.ids.write()),
    # identity of the base (D62, D64): local-build row, completed by tools/release.py
    ("release_identity", release.build),
]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="generator", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=ROOT / "out/cmdb.sqlite")
    ap.add_argument("--rules", type=Path, default=None, help="rules report (default: rules.tsv next to --out)")
    args = ap.parse_args(argv)
    rules_path = args.rules or args.out.parent / "rules.tsv"
    errors_path = rules_path.parent / "insert-errors.tsv"
    t0 = time.time()
    ctx = Context(args.out, DDL)
    print(f"{'sources, keys, flags':24s} {time.time() - t0:6.1f}s", flush=True)
    for name, step in PIPELINE:
        s = time.time()
        step(ctx)
        print(f"{name:24s} {time.time() - s:6.1f}s", flush=True)
    ctx.out.commit()
    ctx.rule.write_tsv(rules_path)
    n_err = sum(ctx.out.errors.values())
    if n_err:
        ctx.out.write_errors(errors_path)
    elif errors_path.exists():
        errors_path.unlink()
    print(f"done in {time.time() - t0:.0f}s -> {args.out}; rules: {rules_path} "
          f"(R-D30 {ctx.rule.total('R-D30')} values); insert errors: {n_err}"
          + (f" in {len(ctx.out.errors)} kinds, see {errors_path}" if n_err else ""))
    return 1 if n_err else 0


if __name__ == "__main__":
    sys.exit(main())
