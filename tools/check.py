#!/usr/bin/env python3
"""Run the cmdb controls and print one line per step; exit 1 if any fails.

    python3 -I tools/check.py                  # the database: db/, the updates, the release tools (~2 min)
    python3 -I tools/check.py --conversion     # + the conversion that made v1.0 and every proof of it (~4 min, sources)
    python3 -I tools/check.py --fast           # skip the counter-proofs (they test the controls)
    python3 -I tools/check.py --no-build       # reuse out/db.sqlite (and out/cmdb.sqlite)
    python3 -I tools/check.py --release        # also release-check (official releases; network, --conversion)
    python3 -I tools/check.py --servers        # also the MariaDB / PostgreSQL test servers (network, .venv)
    python3 -I tools/check.py -j 1 -v          # one step at a time, with the tail of each output

Profiles (D64, D66): the default checks what is published: the schema generated from the model, db/ built and
canonical, the invariants of the format (tools/audit.py --invariants, no source needed), the layout of updates/ and
each pending update (tools/updates.py check), the update and release tools.
--conversion adds generator/ (the conversion of classic-db, tbc-db and wotlk-db at frozen commits, out/sources/
needed) and everything that proves it: values, meaning, capability, CLS, witness cases, the full audit against the
sources, the format specification, and their counter-proofs. The workflow `check` runs the default on every push;
`conversion` runs --conversion when the code, the model or the tests change.
Three phases: the steps that do not need a base (in parallel), the builds, then every control of the bases (in
parallel: they only read them; the counter-proofs work on their own copies). A new control is added here (one entry in
steps()), not left as a scratch script.
"""
from __future__ import annotations

import argparse
import filecmp
import os
import re
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = [sys.executable, "-I"]


def ddl_lint_ok(out: str) -> bool:
    """tools/cmdb.py ddl prints 'kind: N' per lint; every N must be 0."""
    counts = re.findall(r"^[^:\n]+: (\d+)", out, re.M)
    return out.startswith("OK") and all(int(n) == 0 for n in counts)


class Step:
    def __init__(self, name, cmd, extra=None, proof=False, conv=False):
        self.name, self.cmd, self.extra, self.proof, self.conv = name, cmd, extra, proof, conv


def steps(args, tmp: Path) -> tuple[list[Step], list[Step], list[Step]]:
    """(before the builds, the builds, after the builds). proof=True: a counter-proof (skipped by --fast);
    conv=True: part of the conversion profile (--conversion)."""
    before = [
        Step("schema model -> DDL up to date (SQLite, MariaDB, PostgreSQL)",
             PY + ["schema/build.py", str(tmp / "schema.sql")],
             lambda rc, out: rc == 0 and all(filecmp.cmp(tmp / f, ROOT / "db" / f, shallow=False) for f in (
                 "schema.sql", "schema.mariadb.sql", "schema.postgresql.sql"))),
        Step("DDL portability", PY + ["tools/cmdb.py", "ddl", "db/schema.sql"],
             lambda rc, out: rc == 0 and ddl_lint_ok(out)),
        Step("loader tests", PY + ["tests/test_load_sources.py"], conv=True),
        Step("flag registry", PY + ["tests/test_flags.py"], conv=True),
        Step("generator tests", PY + ["tests/test_generator.py"], conv=True),
        Step("column coverage up to date", PY + ["tools/coverage.py", "db/schema.sql", str(tmp / "cov.tsv")],
             lambda rc, out: rc == 0 and filecmp.cmp(tmp / "cov.tsv", ROOT / "generator/data/column-coverage.tsv",
                                                     shallow=False), conv=True),
        Step("translation sub-folders loaded from the snapshot (D54)", PY + ["generator/load_locales.py", "--check"],
             conv=True),
        Step("meaning detectors (synthetic cases)", PY + ["tests/test_meaning.py"], conv=True),
        Step("documentation: every table and column documented, links resolve, no word of the conversion "
             "(tools/doc_check.py)", PY + ["tools/doc_check.py"]),
        Step("documentation check catches a missing column, a broken link, a word of the conversion",
             PY + ["tests/test_doc_check.py"], proof=True),
        Step("updates/ layout: pending, applied in order, archived anchors (D66, D67)",
             PY + ["tools/updates.py", "list"]),
        Step("schema revision: db/schema.sql and the tables meta_* as every published state of its SS.RR, else RR raised (D67, D73)",
             PY + ["tools/release.py", "--check-revision"]),
        Step("versions: names, order, weeks, installer rule, schema revision rule, channel plans; wrong cases refused "
             "(D67)", PY + ["tests/test_versions.py"], proof=True),
    ]
    build = [] if args.no_build else [
        Step("db/ build (the database itself, D64)", PY + ["tools/db.py", "build"]),
        Step("generator build (the conversion)", PY + ["generator/build.py"], conv=True),
    ]
    after = [
        Step("db/ canonical (build then dump gives the same bytes)", PY + ["tools/db.py", "check"]),
        Step("audit of db/: invariants of the format (D64)", PY + ["tools/audit.py", "--invariants", "out/db.sqlite"]),
        *[Step(f"pending update {p.name}: shape, rows, foreign keys, normalization, audit, proof (D66)",
               PY + ["tools/updates.py", "check", str(p.relative_to(ROOT)), "--base", "out/db.sqlite"])
          for p in sorted((ROOT / "updates/pending").glob("*.sql"))],
        Step("updates: normalized as each core reads, views, refusals, apply and anchors; broken normalizations caught "
             "by the independent proof (D66)", PY + ["tests/test_updates.py"], proof=True),
        Step("content rules: impossible values refused, unusual ones shown; each missed with the rules cut; client check "
             "(tools/content_rules.py, tools/client_check.py)", PY + ["tests/test_content_rules.py"], proof=True),
        Step("client caches: invented caches read in each layout, changed values found, bad files not used "
             "(tools/client_cache.py)", PY + ["tests/test_client_cache.py"], proof=True),
        Step("db/ files and release files: injected errors caught (D64)", PY + ["tests/test_release.py"],
             proof=True),
        Step("server diffs: origin + diff = target in 4 dialects, FK order, cycles; altered diffs caught (D66)",
             PY + ["tests/test_patch.py"], proof=True),
        Step("differences report = the stored overrides; injected differences found (tools/diffs.py)",
             PY + ["tests/test_diffs.py"], proof=True),
        Step("implications report: injected changes found exactly, by name; broken reports caught (tools/report.py)",
             PY + ["tests/test_report.py"], proof=True),
        Step("robot of the update pull requests: classification, commit message, comment; broken versions caught "
             "(tools/robot.py)", PY + ["tests/test_robot.py"], proof=True),
        Step("Pattern A updates written by tools/pattern_a.py change exactly what is asked, canonically",
             PY + ["tests/test_pattern_a.py"], proof=True),
        Step("db/ equal to the conversion (versions made by the conversion alone)",
             PY + ["tools/db.py", "check", "--conversion", "out/cmdb.sqlite"], conv=True),
        Step("full audit of the conversion (with the sources)", PY + ["tools/audit.py", "out/cmdb.sqlite"], conv=True),
        Step("witness cases", PY + ["tools/test_witness.py"], conv=True),
        Step("CLS emulation and projection to the old cores (D42)", PY + ["tests/test_cls.py"], conv=True),
        Step("CLS computed for every creature, fallback only by override (D42)", PY + ["tools/cls_check.py", "--check"],
             conv=True),
        Step("format specification (D34) up to date", PY + ["tools/spec.py", "--check"], conv=True),
        Step("column meaning across expansions", PY + ["tools/meaning_check.py"], conv=True),
        Step("values column by column", PY + ["tools/value_check.py"], conv=True),
        Step("capability: what the old bases express stays expressible (D34)", PY + ["tools/capability_check.py"],
             conv=True),
        Step("value check catches injected errors", PY + ["tests/test_value_check.py"], proof=True, conv=True),
        Step("mutations of the critical reviews are caught (D51)", PY + ["tests/test_mutations.py"], proof=True,
             conv=True),
        Step("capability check catches injected losses", PY + ["tests/test_capability.py"], proof=True, conv=True),
    ]
    if args.release:
        after.append(Step("release-check (official releases)", PY + ["tools/cmdb.py", "release-check"], conv=True))
    if args.servers:
        after.append(Step("real servers: MariaDB and PostgreSQL identical to SQLite (D60)",
                          [str(ROOT / ".venv/bin/python"), "-I", "tools/server_check.py", "--no-timing", "--base",
                           "out/db.sqlite"]))
    keep = (lambda st: (args.conversion or not st.conv) and not (args.fast and st.proof))
    return [s_ for s_ in before if keep(s_)], [s_ for s_ in build if keep(s_)], [s_ for s_ in after if keep(s_)]


def run_step(step: Step) -> tuple[Step, bool, float, str]:
    t0 = time.time()
    r = subprocess.run(step.cmd, cwd=ROOT, capture_output=True, text=True)
    out = (r.stdout + r.stderr).strip()
    ok = step.extra(r.returncode, out) if step.extra else r.returncode == 0
    return step, ok, time.time() - t0, out


def run_phase(phase: list[Step], jobs: int, verbose: bool) -> int:
    failed = 0
    with ThreadPoolExecutor(max_workers=max(1, jobs)) as pool:
        for fut in as_completed([pool.submit(run_step, s) for s in phase]):
            step, ok, dt, out = fut.result()
            failed += not ok
            last = out.splitlines()[-1] if out else ""
            print(f"{'ok  ' if ok else 'FAIL'}  {step.name}  ({dt:.0f}s)  {last[:120]}", flush=True)
            if verbose or not ok:
                for line in out.splitlines()[-12:]:
                    print(f"        {line[:160]}", flush=True)
    return failed


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fast", action="store_true", help="skip the counter-proofs (iteration only; not a final check)")
    ap.add_argument("--conversion", action="store_true",
                    help="also the conversion that made v1.0 (generator/, out/sources/) and every proof of it")
    ap.add_argument("--no-build", action="store_true", help="reuse out/db.sqlite (and out/cmdb.sqlite)")
    ap.add_argument("--release", action="store_true", help="also compare with the official releases (network)")
    ap.add_argument("--servers", action="store_true",
                    help="also load and compare on the MariaDB / PostgreSQL test servers (network, ~3 min)")
    ap.add_argument("-j", "--jobs", type=int, default=min(12, os.cpu_count() or 4), help="parallel steps per phase")
    ap.add_argument("-v", "--verbose", action="store_true", help="print the last lines of each step")
    args = ap.parse_args()
    t_all = time.time()
    failed = 0
    with tempfile.TemporaryDirectory() as d:
        before, build, after = steps(args, Path(d))
        failed += run_phase(before, args.jobs, args.verbose)
        if build:
            failed += run_phase(build, 2, args.verbose)
        if failed and build:
            print("build or preliminary steps failed: the controls of the base are not run")
        else:
            failed += run_phase(after, args.jobs, args.verbose)
    mode = (" (with the conversion)" if args.conversion else " (the database; --conversion adds the conversion)") + \
        (" (--fast: counter-proofs skipped, not a final check)" if args.fast else "")
    print(f"{'ALL GREEN' if not failed else f'{failed} STEP(S) FAILED'}  ({time.time() - t_all:.0f}s){mode}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
