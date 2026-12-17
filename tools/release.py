"""Build a cmdb release (D62, D64): the base of db/ (stable) or db/ + the pending updates (nightly), checked, in 4
files + manifest.

    python3 -I tools/release.py [--channel stable|nightly] [--url-base URL] [--commit SHA] [--out out/release]
    python3 -I tools/release.py --fingerprint [base]      # content_sha256 of a base, nothing written

Channels:
  stable   the files of db/ at version db/VERSION: tag v<major>.<minor>, files cmdb-v<version>*. Published by the
           workflow `release` when db/VERSION changes (the weekly consolidation, or one made by hand).
  nightly  db/ + the queue updates/ (refused when the queue is empty): tag `nightly` (one rolling pre-release), files
           cmdb-nightly-<YYYY-MM-DD>-v<version>*. Published by the workflow `nightly` every day while updates wait.
Steps: build db/ (tools/db.py) into <out>/<stem>/work/cmdb.sqlite; nightly: apply the queue (tools/updates.py rules);
meta_release completed (channel, date, title, pending updates, commit, content fingerprint); VACUUM; tools/audit.py;
SQL files of tools/export_sql.py (MariaDB, MySQL 8, PostgreSQL) proven by tools/dump_check.py; gzip (deterministic:
no name, no time); manifest.json, SHA256SUMS, NOTES.md. The notes list the commits that added the updates since the
previous version (their messages explain them).

content_sha256: SHA-256 over the tables sorted by name (meta_release excluded); for each: `T<name>(<col>,<col>...)\n`,
then every row in primary-key order (all columns when there is no key), its values joined by `,`, then `\n`; a value is
`N` (NULL), `I<decimal>` (integer), `F<float.hex()>` (double, exact), `S<number of characters>:<text>` (text). Two
bases with the same content have the same fingerprint whatever their file layout.
"""
from __future__ import annotations

import argparse
import datetime
import gzip
import hashlib
import json
import re
import shutil
import sqlite3
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "schema")]
import export_sql  # noqa: E402
import version as VER  # noqa: E402

MANIFEST_FORMAT = 1
KINDS = ("sqlite", "mariadb", "mysql", "postgresql")


# ------------------------------------------------------------------ fingerprint

def _value(v) -> str:
    if v is None:
        return "N"
    t = type(v)
    if t is int:
        return f"I{v}"
    if t is float:
        return "F" + v.hex()
    if t is str:
        return f"S{len(v)}:{v}"
    raise TypeError(f"value {v!r} of type {t.__name__} in the base")


def content_sha256(conn: sqlite3.Connection) -> str:
    h = hashlib.sha256()
    tables = sorted(r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table' "
                                               "AND name NOT LIKE 'sqlite_%'") if r[0] != "meta_release")
    for t in tables:
        info = conn.execute(f'PRAGMA table_info("{t}")').fetchall()
        cols = [r[1] for r in info]
        key = [r[1] for r in sorted((r for r in info if r[5]), key=lambda r: r[5])] or cols
        h.update(f"T{t}({','.join(cols)})\n".encode())
        q = f'SELECT {", ".join(chr(34) + c + chr(34) for c in cols)} FROM "{t}" ORDER BY ' + \
            ", ".join(f'"{c}"' for c in key)
        for row in conn.execute(q):
            h.update((",".join(map(_value, row)) + "\n").encode("utf-8", "surrogatepass"))
    return h.hexdigest()


# ------------------------------------------------------------------ files

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while chunk := fh.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def gzip_file(path: Path, out: Path) -> None:
    with open(path, "rb") as fin, open(out, "wb") as raw:
        with gzip.GzipFile(filename="", mode="wb", compresslevel=9, fileobj=raw, mtime=0) as gz:
            while chunk := fin.read(1 << 20):
                gz.write(chunk)


def git_commit() -> str | None:
    r = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--verify", "-q", "HEAD"], capture_output=True, text=True)
    return r.stdout.strip() or None


def run(cmd: list[str], what: str) -> None:
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"{what} FAILED:\n{(r.stdout + r.stderr)[-3000:]}")
    out = r.stdout.strip().splitlines()
    shown = out if what.startswith("SQL files") else out[-1:]
    print(f"  {what}: " + ("\n    ".join([""] + shown) if len(shown) > 1 else (shown[0] if shown else "ok")))


def version_tags() -> list[tuple[int, int]]:
    r = subprocess.run(["git", "-C", str(ROOT), "tag", "--list", "v*"], capture_output=True, text=True)
    return sorted(VER.read_text(t[1:]) for t in r.stdout.split() if re.fullmatch(r"v\d+\.\d+", t))


def changelog(since: str | None) -> list[dict]:
    """The commits that added an update since the tag `since` (all of them when None): their messages explain them."""
    rng = [f"{since}..HEAD"] if since else ["HEAD"]
    r = subprocess.run(["git", "-C", str(ROOT), "log", "--diff-filter=A", "--format=%H%x09%s", *rng, "--", "updates/"],
                       capture_output=True, text=True)
    return [{"commit": h, "subject": s} for h, _, s in (line.partition("\t") for line in r.stdout.splitlines()) if h]


def notes(manifest: dict, stats: dict) -> str:
    v = manifest["version"]
    lines = [f"# {manifest['title']}", "",
             "Unified world database for CMaNGOS Vanilla (1.12.1), TBC (2.4.3) and WotLK (3.3.5a).", ""]
    if manifest["channel"] == "nightly":
        lines += [f"Nightly build: v{v} with the {manifest['pending_updates']} pending update(s) of `updates/`, not yet "
                  "consolidated into a version. Servers follow the versions by default.", ""]
    changes = manifest["changes"]
    if changes:
        lines += ["## Changes", ""] + [f"- {c['subject']} ({c['commit'][:10]})" for c in changes] + [""]
    elif manifest["channel"] == "stable" and (manifest["version_major"], manifest["version_minor"]) == (1, 0):
        lines += ["First version: the conversion of classic-db, tbc-db and wotlk-db.", ""]
    lines += ["## Files", "", "| File | Size | SHA-256 |", "|---|---:|---|"]
    for f in manifest["files"]:
        lines.append(f"| `{f['name']}` | {f['size'] / 2**20:.0f} MiB | `{f['sha256']}` |")
    lines += ["", f"- {stats['tables']} tables, {stats['rows']:,} rows; content fingerprint `{manifest['content_sha256']}`",
              f"- Built from commit `{manifest['commit'] or 'unknown'}`", "",
              "Import: see the README of the repository. Every release passed the full check suite, the audit of the "
              "release base, and a cell-by-cell comparison of each SQL file with the SQLite base.", ""]
    return "\n".join(lines)


def build(args) -> int:
    import db as DBT
    import updates as UP
    t0 = time.time()
    channel = args.channel
    major, minor = VER.read()
    version = VER.text(major, minor)
    now = datetime.datetime.now(datetime.timezone.utc)
    queue = UP.load()
    if channel == "nightly" and not queue:
        raise SystemExit("nightly: no pending update in updates/, nothing to build")
    stem = (f"cmdb-nightly-{now:%Y-%m-%d}-v{version}" if channel == "nightly" else f"cmdb-v{version}")
    tag = "nightly" if channel == "nightly" else f"v{version}"
    title = (f"cmdb nightly {now:%Y-%m-%d} (v{version} + {len(queue)} update{'s' * (len(queue) > 1)})"
             if channel == "nightly" else f"cmdb v{version}")
    out = args.out / stem
    work = out / "work"
    if out.exists():
        shutil.rmtree(out)
    work.mkdir(parents=True)
    base = DBT.build(work / "cmdb.sqlite")
    print(f"{title}: db/ v{version} built")
    conn = sqlite3.connect(base, isolation_level=None)
    conn.execute("PRAGMA foreign_keys = ON")
    applied = []
    if channel == "nightly":
        try:
            applied = UP.apply_all(conn)
        except UP.UpdateError as ex:
            raise SystemExit(f"updates: {ex}")
        print(f"  {len(applied)} pending update(s) applied")
    date = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    commit = args.commit or git_commit()
    fp = content_sha256(conn)
    conn.execute("UPDATE meta_release SET channel = ?, build_date = ?, title = ?, pending_updates = ?, "
                 "content_sha256 = ?, commit_sha = ?", (channel, date, title, len(applied), fp, commit))
    conn.execute("VACUUM")
    stats = {"tables": conn.execute("SELECT COUNT(*) FROM sqlite_master WHERE type = 'table'").fetchone()[0]}
    stats["rows"] = sum(conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0] for (t,) in
                        conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall())
    conn.close()
    print(f"  content_sha256 {fp}")
    run([sys.executable, "-I", "tools/audit.py", "--invariants", str(base)], "audit of the release base")
    meta = {"title": title, "channel": channel, "version": version, "build_date": date, "content_sha256": fp}
    plain = {"sqlite": base}
    for d in export_sql.DIALECTS:
        plain[d] = work / f"{stem}-{d}.sql"
        r = export_sql.export(base, plain[d], d, meta)
        print(f"  {d}: {r['rows']:,} rows, {r['bytes'] / 2**20:.0f} MiB ({r['seconds']} s)")
    proof = [d for d in export_sql.DIALECTS if d in args.offline_proof]
    if proof:
        run([sys.executable, "-I", "tools/dump_check.py", "--base", str(base)] + [str(plain[d]) for d in proof],
            "SQL files = the base, cell by cell")
    names = {"sqlite": f"{stem}.sqlite.gz", **{d: f"{stem}-{d}.sql.gz" for d in export_sql.DIALECTS}}
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda k: gzip_file(plain[k], out / names[k]), KINDS))
    files = []
    for k in KINDS:
        f = out / names[k]
        entry = {"name": f.name, "kind": k, "compression": "gzip", "size": f.stat().st_size, "sha256": sha256_file(f),
                 "uncompressed_size": plain[k].stat().st_size, "uncompressed_sha256": sha256_file(plain[k])}
        if args.url_base:
            entry["url"] = f"{args.url_base.rstrip('/')}/{tag}/{f.name}"
        files.append(entry)
    previous = [t for t in version_tags() if t < (major, minor)] if channel == "stable" else \
        [t for t in version_tags() if t <= (major, minor)]
    since = f"v{VER.text(*previous[-1])}" if previous else None
    manifest = {"format": MANIFEST_FORMAT, "title": title, "channel": channel, "tag": tag, "version": version,
                "version_major": major, "version_minor": minor, "build_date": date, "content_sha256": fp,
                "pending_updates": len(applied), "updates": [a["update"] for a in applied],
                "changes": changelog(since) if (channel == "nightly" or since) else [], "commit": commit,
                "files": files}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n")
    (out / "SHA256SUMS").write_text("".join(f"{f['sha256']}  {f['name']}\n" for f in files))
    (out / "NOTES.md").write_text(notes(manifest, stats))
    if not args.keep_work:
        shutil.rmtree(work)
    print(f"{title}: {out} ({time.time() - t0:.0f} s)")
    for f in files:
        print(f"  {f['name']:48} {f['size'] / 2**20:6.0f} MiB  {f['sha256']}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--channel", choices=("stable", "nightly"), default="stable")
    ap.add_argument("--url-base", help="download base of the files, e.g. https://github.com/<owner>/<repo>/releases/"
                                       "download (the tag, v<version> or nightly, is appended)")
    ap.add_argument("--commit", help="commit of this repository (default: git rev-parse HEAD)")
    ap.add_argument("--out", type=Path, default=ROOT / "out/release")
    ap.add_argument("--keep-work", action="store_true", help="keep the uncompressed files in <out>/<stem>/work")
    ap.add_argument("--offline-proof", nargs="*", choices=export_sql.DIALECTS, default=list(export_sql.DIALECTS),
                    help="SQL files parsed back and compared with the base by tools/dump_check.py (default: all; the "
                         "workflows prove MariaDB and PostgreSQL on real servers instead, so they pass only mysql)")
    ap.add_argument("--fingerprint", nargs="?", const=str(ROOT / "out/db.sqlite"), metavar="BASE",
                    help="print the content_sha256 of a base and exit")
    args = ap.parse_args(argv)
    if args.fingerprint:
        print(content_sha256(sqlite3.connect(f"file:{args.fingerprint}?mode=ro", uri=True)))
        return 0
    return build(args)


if __name__ == "__main__":
    sys.exit(main())
