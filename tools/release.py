"""Build a cmdb release (D62, D66, D67): the files of the current state of db/ on a channel, its diffs, its manifest.

    python3 -I tools/release.py --channel release|prerelease|nightly [--manifests DIR] [--from-ref REF]
                                [--url-base URL] [--commit SHA] [--out out/release] [--keep-work]
                                [--offline-proof mariadb mysql postgresql]
    python3 -I tools/release.py --channel C --needs      # tags whose manifest.json the build reads, one per line
    python3 -I tools/release.py --check-revision         # D67 point 3: a schema change raises RR (tools/check.py)
    python3 -I tools/release.py --fingerprint [base]     # content_sha256 of a base, nothing written

States (D67, schema/version.py, the only place that spells them): CMDB-SS.RR (a release), CMDB-SS.RR-AASS (a
prerelease), CMDB-SS.RR-AASS.NNNN (a nightly). db/VERSION holds SS.RR-AASS (tools/db.py release / prerelease /
schema-revision write it), NNNN = the files of updates/applied/. The published anchors are the git tags of the
releases and prereleases (schema/version.py parse_tag); `--needs` names the manifests the build reads, which the
workflow downloads into DIR/<tag>.json (`--manifests DIR`).

release     right after `tools/db.py release` (NNNN = 0). Files: the full base in 4 formats (SQLite, MariaDB, MySQL 8,
            PostgreSQL), the diff from the previous release (kind `release`) and, when the previous anchor is a
            prerelease, the diff from it (kind `anchor`). The manifest carries the `release` diffs of the previous
            release's manifest and the anchor diffs (`release`, `anchor`) of the previous anchor's.
prerelease  right after `tools/db.py prerelease`. Files: the full base, the diff from the previous anchor (`anchor`);
            the manifest carries the anchor diffs of the previous anchor's manifest. Refused when its content is the
            previous anchor's (no update since it).
nightly     db/ with NNNN updates applied since the latest anchor (0: the anchor itself, the manifest then points to
            it). Files: the cumulative diff from the anchor, the incremental diff from the previous nightly state
            (--from-ref, default: the commit of the current nightly manifest, DIR/nightly.json), and the incremental
            diffs it carries (`carried.txt`: assets of the current nightly release that the new one keeps). When the
            schema differs from the anchor's: the full base instead of the cumulative diff (no diff crosses a schema
            change), and the chain of incremental diffs starts again. Nothing is built when the current manifest
            already describes the state (exit 0, no output folder).
A diff exists only between two states with the same schema (tools/patch.py); every diff is proven (origin + diff =
target, content_sha256 and cells, 4 dialects).

Steps: build db/ (tools/db.py) into <out>/<file name>/work/cmdb.sqlite; meta_release completed (channel, week,
updates, date, title, commit, content fingerprint); tools/audit.py --invariants. Full bases: VACUUM, SQL files of
tools/export_sql.py proven by tools/dump_check.py (--offline-proof). gzip (deterministic: no name, no time);
manifest.json, SHA256SUMS (every file of this release, carried ones included), NOTES.md (the updates of the state,
updates/<name>/ or updates/applied/, and the commits that applied them: their messages explain them).

Manifest, format 3:
    format 3; name, title, channel, tag, version_major (SS), version_minor (RR), prerelease_week (AASS or null),
    pending_updates (NNNN), build_date, content_sha256, commit; updates [names]; changes [{update, commit, subject}];
    files  full bases [{name, kind: sqlite|mariadb|mysql|postgresql, compression, size, sha256, uncompressed_size,
           uncompressed_sha256, url}] (release, prerelease; nightly after a schema change)
    diffs  [{kind: release|anchor|cumulative|incremental, dialect: sqlite|mariadb|mysql|postgresql, from: S, to: S,
           rows {inserted, updated, deleted}, statements, name, compression, size, sha256, uncompressed_size,
           uncompressed_sha256, url}], S = {name, channel, version_major, version_minor, prerelease_week,
           pending_updates, content_sha256}
    schema_changes  [{name, version_major, version_minor}]: the schema revisions (SS, RR) whose schema differs from
           the state before them, from the git history of db/VERSION and db/schema.sql (D67 point 3)
    anchor (nightly) {name, tag, channel, content_sha256, manifest: URL of the anchor's manifest}

--check-revision (D67 point 3): db/schema.sql must equal the schema of every published state with the same SS.RR:
the latest anchor (git tag) and the nightly states published since it (the commits after it that applied an update
or changed db/schema.sql); a different schema needs a raised RR (tools/db.py schema-revision); SS.RR never goes back.
It needs the history and the tags (fetch-depth: 0): a shallow clone is refused.

content_sha256: SHA-256 over the tables sorted by name (meta_release excluded); for each: `T<name>(<col>,<col>...)\\n`,
then every row in primary-key order (all columns when there is no key), its values joined by `,`, then `\\n`; a value is
`N` (NULL), `I<decimal>` (integer), `F<float.hex()>` (double, exact), `S<number of characters>:<text>` (text). Two
bases with the same content have the same fingerprint whatever their file layout.
"""
from __future__ import annotations

import argparse
import datetime
import gzip
import hashlib
import json
import shutil
import sqlite3
import subprocess
import sys
import tarfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "schema")]
import export_sql  # noqa: E402
import version as VER  # noqa: E402

MANIFEST_FORMAT = 3
KINDS = ("sqlite", "mariadb", "mysql", "postgresql")
CHANNELS = ("release", "prerelease", "nightly")
NIGHTLY_TAG = "nightly"
ANCHOR_KINDS = ("release", "anchor")          # diffs between two anchors: the chain of the prerelease channel
DIFF_ORDER = {"release": 0, "anchor": 1, "cumulative": 2, "incremental": 3}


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


# ------------------------------------------------------------------ files and git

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


def file_entry(plain: Path, packed: Path, url_base: str | None, tag: str) -> dict:
    e = {"name": packed.name, "compression": "gzip", "size": packed.stat().st_size, "sha256": sha256_file(packed),
         "uncompressed_size": plain.stat().st_size, "uncompressed_sha256": sha256_file(plain)}
    if url_base:
        e["url"] = f"{url_base.rstrip('/')}/{tag}/{packed.name}"
    return e


def git(*args: str, check: bool = True, root: Path = ROOT) -> str:
    r = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)
    if check and r.returncode:
        raise SystemExit(f"git {' '.join(args)} FAILED: {r.stderr.strip()}")
    return r.stdout


def git_commit(ref: str = "HEAD", root: Path = ROOT) -> str | None:
    return git("rev-parse", "--verify", "-q", f"{ref}^{{commit}}", check=False, root=root).strip() or None


def run(cmd: list[str], what: str) -> None:
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"{what} FAILED:\n{(r.stdout + r.stderr)[-3000:]}")
    out = r.stdout.strip().splitlines()
    shown = out if what.startswith("SQL files") else out[-1:]
    print(f"  {what}: " + ("\n    ".join([""] + shown) if len(shown) > 1 else (shown[0] if shown else "ok")))


# ------------------------------------------------------------------ anchors, states and schemas in git

def anchors(root: Path = ROOT) -> list[dict]:
    """The published anchors of the history of HEAD, oldest first: the tags of the releases and prereleases merged into
    HEAD (schema/version.py parse_tag). {tag, ss, rr, week (None: a release), kind: release|prerelease, key}."""
    out = []
    for t in git("tag", "--list", "--merged", "HEAD", root=root, check=False).split():
        p = VER.parse_tag(t)
        if p:
            out.append({"tag": t, "ss": p[0], "rr": p[1], "week": p[2], "key": VER.key(*p),
                        "kind": "release" if p[2] is None else "prerelease"})
    return sorted(out, key=lambda a: a["key"])


def release_tags(root: Path = ROOT) -> list[tuple[int, int]]:
    """(SS, RR) of the published releases, oldest first."""
    return [(a["ss"], a["rr"]) for a in anchors(root) if a["kind"] == "release"]


def applied_count(ref: str | None = None, root: Path = ROOT) -> int:
    """NNNN: the files of updates/applied/, in the working tree or at a git ref."""
    if ref is None:
        d = root / "updates/applied"
        return len(list(d.glob("*.sql"))) if d.is_dir() else 0
    return sum(p.endswith(".sql") for p in git("ls-tree", "--name-only", f"{ref}:updates/applied", check=False,
                                               root=root).split())


def version_at(ref: str, root: Path = ROOT) -> tuple[int, int, int | None]:
    return VER.read_text(git("show", f"{ref}:db/VERSION", root=root), f"{ref}:db/VERSION")


def schema_at(ref: str, root: Path = ROOT) -> str | None:
    r = subprocess.run(["git", "-C", str(root), "show", f"{ref}:db/schema.sql"], capture_output=True)
    return r.stdout.decode("utf-8") if r.returncode == 0 else None


def shallow(root: Path = ROOT) -> bool:
    return git("rev-parse", "--is-shallow-repository", check=False, root=root).strip() == "true"


def schema_changes(root: Path = ROOT) -> list[dict]:
    """D67 point 3: the schema revisions (SS, RR), in order, whose schema differs from the revision before them, read
    from the history of db/VERSION and db/schema.sql up to HEAD, then the working tree."""
    seq = []
    for c in git("log", "--reverse", "--format=%H", "HEAD", "--", "db/VERSION", "db/schema.sql", check=False,
                 root=root).split():
        try:
            seq.append((version_at(c, root)[:2], schema_at(c, root)))
        except (SystemExit, ValueError):          # a commit before db/VERSION existed
            continue
    seq.append((VER.read(root / "db/VERSION"), (root / "db/schema.sql").read_text(encoding="utf-8")))
    out, prev_pair, prev_schema = [], None, None
    for pair, schema in seq:
        if prev_pair is not None and pair != prev_pair and schema != prev_schema and pair not in out:
            out.append(pair)
        prev_pair, prev_schema = pair, schema
    return [{"name": VER.name(*p), "version_major": p[0], "version_minor": p[1]} for p in out]


FORMAT_DATA = "db/data/meta_*"       # the tables that describe the format: no update may change them (tools/updates.py)


def format_data_at(ref: str | None, root: Path = ROOT) -> dict[str, bytes]:
    """{file name: bytes} of the tables of the format (db/data/meta_*.sql) at a git ref, or in the working tree (None)."""
    if ref is None:
        return {f.name: f.read_bytes() for f in sorted((root / "db/data").glob("meta_*.sql"))}
    names = [n for n in git("ls-tree", "--name-only", f"{ref}:db/data", root=root, check=False).split()
             if n.startswith("meta_") and n.endswith(".sql")]
    out = {}
    for n in names:
        r = subprocess.run(["git", "-C", str(root), "show", f"{ref}:db/data/{n}"], capture_output=True)
        if r.returncode:
            raise SystemExit(f"git show {ref}:db/data/{n} FAILED: {r.stderr.decode()[-300:]}")
        out[n] = r.stdout
    return out


def format_data_differs(ref: str, root: Path = ROOT) -> bool:
    """The tables of the format of the working tree differ from those of a git ref (a file added or removed too)."""
    return format_data_at(ref, root) != format_data_at(None, root)


def revision_problems(root: Path = ROOT) -> list[str]:
    """D67 point 3, D73: db/schema.sql and the tables of the format (db/data/meta_*.sql) equal those of every published
    state of the same SS.RR (the latest anchor, and the nightly states published after it: the commits that applied an
    update or changed db/); SS.RR never goes back. A change of either needs a raised RR."""
    if shallow(root):
        return ["the git history is shallow: the schema revision rule needs every commit and tag (fetch-depth: 0)"]
    ss, rr, week = VER.read_series(root / "db/VERSION")
    schema = (root / "db/schema.sql").read_text(encoding="utf-8")
    pub = anchors(root)
    if not pub:
        return []
    last = pub[-1]
    hint = "a change of the format (schema, tables meta_*) raises RR: python3 -I tools/db.py schema-revision"
    if (ss, rr) < (last["ss"], last["rr"]):
        return [f"db/VERSION {VER.text(ss, rr, week)} is older than the published {last['tag']}"]
    if (ss, rr) == (last["ss"], last["rr"]):
        if schema_at(last["tag"], root) != schema:
            return [f"db/schema.sql differs from the published {last['tag']} of the same revision {VER.text(ss, rr)}: "
                    f"{hint}"]
        if format_data_differs(last["tag"], root):
            return [f"the tables of the format ({FORMAT_DATA}) differ from the published {last['tag']} of the same "
                    f"revision {VER.text(ss, rr)}: {hint}"]
    for c in git("log", "--format=%H", f"{last['tag']}..HEAD", "--", "db/schema.sql", "updates/applied", "db/data",
                 root=root, check=False).split():
        if version_at(c, root)[:2] != (ss, rr):
            continue
        if schema_at(c, root) != schema:
            return [f"db/schema.sql differs from the nightly state published at commit {c[:10]} with the same revision "
                    f"{VER.text(ss, rr)}: {hint}"]
        if format_data_differs(c, root):
            return [f"the tables of the format ({FORMAT_DATA}) differ from the nightly state published at commit "
                    f"{c[:10]} with the same revision {VER.text(ss, rr)}: {hint}"]
    return []


def extract_db(ref: str, dest: Path, root: Path = ROOT) -> Path:
    """db/ of a git ref, extracted into dest/db (git archive, streamed)."""
    dest.mkdir(parents=True, exist_ok=True)
    p = subprocess.Popen(["git", "-C", str(root), "archive", "--format=tar", ref, "db"], stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE)
    with tarfile.open(fileobj=p.stdout, mode="r|") as tar:
        tar.extractall(dest, filter="data")
    if p.wait():
        raise SystemExit(f"git archive {ref} db FAILED: {p.stderr.read().decode()[-500:]}")
    return dest / "db"


# ------------------------------------------------------------------ states

def state(channel: str, ss: int, rr: int, week: int | None, updates: int, sha: str | None) -> dict:
    import patch
    return patch.make_state(channel, ss, rr, week, updates, sha)


def stamp(base: Path, channel: str, ss: int, rr: int, week: int | None, updates: int, date: str | None,
          commit: str | None, vacuum: bool = False) -> dict:
    """Complete meta_release of a built base as its release has it; returns its state (tools/patch.py make_state)."""
    conn = sqlite3.connect(base, isolation_level=None)
    fp = content_sha256(conn)
    me = state(channel, ss, rr, week, updates, fp)
    title = VER.name(*VER.channel_parts(channel, ss, rr, week, updates), form="title")
    conn.execute("UPDATE meta_release SET channel = ?, prerelease_week = ?, build_date = ?, title = ?, "
                 "pending_updates = ?, content_sha256 = ?, commit_sha = ?",
                 (channel, me["prerelease_week"], date, title, me["pending_updates"], fp, commit))
    if vacuum:
        conn.execute("VACUUM")
    conn.close()
    return me


def state_at(ref: str, work: Path, channel: str, label: str) -> tuple[Path, dict]:
    """The base of db/ at a git ref, built and stamped as its state of `channel` (an anchor: no update counted)."""
    import db as DBT
    ss, rr, week = version_at(ref)
    n = applied_count(ref) if channel == "nightly" else 0
    folder = extract_db(ref, work / f"{label}-tree")
    base = DBT.build(work / f"{label}.sqlite", folder)
    shutil.rmtree(work / f"{label}-tree")
    st = stamp(base, channel, ss, rr, week, n, None, git_commit(ref))
    print(f"  {st['name']} ({ref}): built from git, content_sha256 {st['content_sha256']}")
    return base, st


def anchor_state_at(a: dict, work: Path, label: str) -> tuple[Path, dict]:
    """An anchor (release or prerelease) rebuilt from its tag."""
    base, st = state_at(a["tag"], work, a["kind"], label)
    if (st["version_major"], st["version_minor"]) != (a["ss"], a["rr"]) or (a["week"] is not None
                                                                           and st["prerelease_week"] != a["week"]):
        raise SystemExit(f"the tag {a['tag']} points at a commit whose db/VERSION is {st['name']}")
    return base, st


def make_diff(kind: str, src: Path, dst: Path, states: tuple[dict, dict], out: Path, work: Path,
              url_base: str | None, tag: str) -> list[dict]:
    """The diff files of one pair of states, proven, compressed; their manifest entries (none: different schemas)."""
    import patch
    a, b = states
    try:
        r = patch.make(src, dst, work / "diffs", states=states)
    except patch.DiffError as ex:
        print(f"  no {kind} diff {a['name']} -> {b['name']}: {ex}")
        return []
    problems = {f: e for f, e in patch.prove(src, dst, list(r["files"].values()), states=states).items() if e}
    if problems:
        raise SystemExit("diff proof FAILED:\n" + "\n".join(f"  {f.name}: {e[:3]}" for f, e in problems.items()))
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda p: gzip_file(p, out / f"{p.name}.gz"), r["files"].values()))
    entries = []
    for d, plain in r["files"].items():
        e = {"kind": kind, "dialect": d, "from": a, "to": b, "rows": r["rows"], "statements": r["statements"]}
        e.update(file_entry(plain, out / f"{plain.name}.gz", url_base, tag))
        entries.append(e)
    sq = next(e for e in entries if e["dialect"] == "sqlite")
    print(f"  {kind} diff {a['name']} -> {b['name']}: {r['rows']['inserted']} inserted, {r['rows']['updated']} "
          f"updated, {r['rows']['deleted']} deleted; proven in 4 dialects; sqlite {sq['size']:,} bytes compressed")
    return entries


def carried(manifest: dict | None, kinds: tuple[str, ...], origin: dict, what: str) -> list[dict]:
    """The diffs of `kinds` of the manifest of `origin` (the state the new diff starts from), to carry into the new
    manifest: that manifest must describe `origin` (same name and content)."""
    if not manifest:
        return []
    if manifest.get("format") != MANIFEST_FORMAT:
        print(f"  {what}: manifest of format {manifest.get('format')}, its diffs are not carried")
        return []
    if (manifest.get("name"), manifest.get("content_sha256")) != (origin["name"], origin["content_sha256"]):
        raise SystemExit(f"{what}: the manifest describes {manifest.get('name')} ({manifest.get('content_sha256')}), "
                         f"not {origin['name']} ({origin['content_sha256']})")
    return [d for d in manifest.get("diffs", []) if d["kind"] in kinds]


def chain_ends_at(diffs: list[dict], sha: str, what: str) -> None:
    """Incremental diffs: each one starts where the one before ends, the last one ends at `sha`."""
    steps = []
    for d in diffs:
        pair = (d["from"]["content_sha256"], d["to"]["content_sha256"])
        if pair not in steps:
            steps.append(pair)
    for (_, end), (start, _) in zip(steps, steps[1:]):
        if end != start:
            raise SystemExit(f"{what}: the incremental diffs do not form a chain ({end} then {start})")
    if steps and steps[-1][1] != sha:
        raise SystemExit(f"{what}: the incremental diffs end at {steps[-1][1]}, the new one starts at {sha}")


def full_base(base: Path, work: Path, out: Path, stem: str, meta: dict, url_base: str | None, tag: str,
              offline_proof) -> list[dict]:
    """The full base in 4 formats, the SQL files proven offline (--offline-proof), compressed; their entries."""
    plain = {"sqlite": base}
    for d in export_sql.DIALECTS:
        plain[d] = work / f"{stem}-{d}.sql"
        r = export_sql.export(base, plain[d], d, meta)
        print(f"  {d}: {r['rows']:,} rows, {r['bytes'] / 2**20:.0f} MiB ({r['seconds']} s)")
    proof = [d for d in export_sql.DIALECTS if d in offline_proof]
    if proof:
        run([sys.executable, "-I", "tools/dump_check.py", "--base", str(base)] + [str(plain[d]) for d in proof],
            "SQL files = the base, cell by cell")
    packed = {"sqlite": out / f"{stem}.sqlite.gz", **{d: out / f"{stem}-{d}.sql.gz" for d in export_sql.DIALECTS}}
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda k: gzip_file(plain[k], packed[k]), KINDS))
    return [{"kind": k, **file_entry(plain[k], packed[k], url_base, tag)} for k in KINDS]


def update_changes(folder: Path, since: str | None) -> list[dict]:
    """The updates of a folder (file names) and the commits that applied them (a file added to updates/applied/, or
    where it is now): their messages explain them."""
    names = sorted(p.name for p in folder.glob("*.sql")) if folder.is_dir() else []
    if not names:
        return []
    rng = [f"{since}..HEAD"] if since else ["HEAD"]
    log = git("log", "--no-renames", "--diff-filter=A", "--name-only", "--format=%x01%H%x09%s", *rng, "--",
              "updates/", check=False)
    found: dict[str, tuple[int, str, str]] = {}
    for block in log.split("\x01")[1:]:
        head, *paths = block.strip("\n").split("\n")
        sha, _, subject = head.partition("\t")
        for p in filter(None, paths):
            rank = 0 if p.startswith("updates/applied/") else 1
            name = Path(p).name
            if name in names and (name not in found or rank <= found[name][0]):
                found[name] = (rank, sha, subject)     # git log is newest first: the oldest adding commit wins
    return [{"update": n[:-4], "commit": found[n][1] if n in found else None,
             "subject": found[n][2] if n in found else None} for n in names]


def schema_commits(since: str | None) -> list[tuple[str, str]]:
    """(commit, subject) of the commits that changed db/schema.sql since `since` (oldest first): why the schema changed."""
    rng = [f"{since}..HEAD"] if since else ["HEAD"]
    log = git("log", "--reverse", "--format=%H%x09%s", *rng, "--", "db/schema.sql", check=False)
    return [tuple(line.split("\t", 1)) for line in log.splitlines() if "\t" in line]


def notes(manifest: dict, stats: dict, listed: list[dict], schema_log: list[tuple[str, str]] = ()) -> str:
    """NOTES.md; listed: the diffs that are files of this release (SQLite ones); schema_log: the commits that changed
    the schema since the previous state of the channel."""
    lines = [f"# {manifest['title']}", "",
             "Unified world database for CMaNGOS Vanilla (1.12.1), TBC (2.4.3) and WotLK (3.3.5a).", ""]
    ch = manifest["channel"]
    if ch == "nightly":
        an = manifest["anchor"]
        lines += [f"Nightly: {an['name']} with the {manifest['pending_updates']} update(s) applied since. "
                  + ("The schema changed since that anchor and no diff crosses a schema change: take the full base "
                     "below." if manifest["files"] else "Take the chain of incremental diffs from the nightly state you "
                     f"have, or the full base of {an['name']} and the cumulative diff."), ""]
    elif ch == "prerelease":
        lines += ["Prerelease: the state of Sunday, with the updates applied this week. Servers follow the releases by "
                  "default.", ""]
    changes = manifest["changes"]
    if changes:
        lines += ["## Changes", ""] + [f"- {c['subject'] or c['update']}" + (f" ({c['commit'][:10]})" if c["commit"]
                                                                            else "") for c in changes] + [""]
    elif ch == "release" and (manifest["version_major"], manifest["version_minor"]) == (1, 0):
        lines += ["First version: the conversion of classic-db, tbc-db and wotlk-db.", ""]
    if schema_log:
        lines += ["## Schema changes", "", "A server core must be built for the new schema before it reads this base.", ""]
        lines += [f"- {subject} ({sha[:10]})" for sha, subject in schema_log] + [""]
    if manifest["files"]:
        lines += ["## Full base", "", "| File | Size | SHA-256 |", "|---|---:|---|"]
        lines += [f"| `{f['name']}` | {f['size'] / 2**20:.0f} MiB | `{f['sha256']}` |" for f in manifest["files"]]
        lines.append("")
    if listed:
        lines += ["## Diffs", "",
                  "Apply to a base whose content is the origin (`meta_release.content_sha256`); the first statement "
                  "of the file stops it on any other base. The manifest lists every diff of the chain.", "",
                  "| Kind | From | To | Rows (+ ~ -) | File | Size |", "|---|---|---|---|---|---:|"]
        for d in listed:
            r = d["rows"]
            lines.append(f"| {d['kind']} | {d['from']['name']} | {d['to']['name']} | {r['inserted']} {r['updated']} "
                         f"{r['deleted']} | `{d['name']}` | {d['size'] / 1024:.0f} KiB |")
        lines.append("")
    if manifest["schema_changes"]:
        lines += ["Schema revisions (a core reads the schema of the revision it was built for): "
                  + ", ".join(c["name"] for c in manifest["schema_changes"]) + ".", ""]
    lines += [f"- {stats['tables']} tables, {stats['rows']:,} rows; content fingerprint `{manifest['content_sha256']}`",
              f"- Built from commit `{manifest['commit'] or 'unknown'}`", "",
              "Import: see the README of the repository. Every release passed the full check suite and the audit of "
              "its base; each SQL file was compared cell by cell with the SQLite base, and each diff applied to its "
              "origin gave the target, cell by cell.", ""]
    return "\n".join(lines)


# ------------------------------------------------------------------ build

def _last(items) -> dict | None:
    items = list(items)
    return items[-1] if items else None


def plan(channel: str, root: Path = ROOT) -> dict:
    """The state to publish on `channel` and the anchors it depends on; `needs` = the tags whose manifest it reads."""
    ss, rr, week = VER.read_series(root / "db/VERSION")
    n = applied_count(root=root)
    if week is None:
        raise SystemExit(f"db/VERSION {VER.text(ss, rr)} opens no series yet: the first release opens one "
                         "(python3 -I tools/db.py release --initial)")
    if channel != "nightly" and n:
        raise SystemExit(f"{channel}: {n} update(s) in updates/applied/: an anchor has none (python3 -I tools/db.py "
                         f"{channel} archives them)")
    parts = VER.channel_parts(channel, ss, rr, week, n)
    here = VER.key(*parts)
    anc = anchors(root)
    p = {"channel": channel, "ss": ss, "rr": rr, "week": week, "n": n, "parts": parts, "key": here,
         "tag": NIGHTLY_TAG if channel == "nightly" else VER.name(*parts, form="tag"),
         "prev_release": _last(a for a in anc if a["kind"] == "release" and a["key"] < here),
         "prev_anchor": _last(a for a in anc if a["key"] < here),
         "anchor": _last(a for a in anc if a["key"] <= here)}
    if channel == "nightly":
        an = p["anchor"]
        if not an:
            raise SystemExit("nightly: no published anchor (release or prerelease tag) to start from")
        if version_at(an["tag"], root)[2] != week:
            raise SystemExit(f"nightly: the anchor of the series {week:04d} is not published yet (the latest is "
                             f"{an['tag']})")
        p["needs"] = [NIGHTLY_TAG]
    else:
        mine = next((a for a in anc if a["tag"] == p["tag"]), None)
        if mine and git_commit(p["tag"], root) != git_commit(root=root):
            raise SystemExit(f"{p['tag']} is already published, at another commit")
        p["needs"] = list(dict.fromkeys(a["tag"] for a in (p["prev_release"] if channel == "release" else None,
                                                           p["prev_anchor"]) if a))
    return p


def read_manifests(folder: Path | None, tags: list[str]) -> dict[str, dict]:
    out = {}
    for t in tags:
        f = folder / f"{t}.json" if folder else None
        if f and f.is_file():
            out[t] = json.loads(f.read_text())
    return out


def build(args) -> int:
    import db as DBT
    t0 = time.time()
    p = plan(args.channel)
    ch, ss, rr, week, n = p["channel"], p["ss"], p["rr"], p["week"], p["n"]
    manifests = read_manifests(args.manifests, p["needs"])
    for t in p["needs"]:
        print(f"  manifest of {t}: {'read' if t in manifests else 'none (its diffs are not carried)'}")
    now = datetime.datetime.now(datetime.timezone.utc)
    date = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    stem = VER.name(*p["parts"], form="file")
    title = VER.name(*p["parts"], form="title")
    tag = p["tag"]
    schema = (ROOT / "db/schema.sql").read_text(encoding="utf-8")
    full = ch != "nightly" or schema_at(p["anchor"]["tag"]) != schema
    out = args.out / stem
    work = out / "work"
    if out.exists():
        shutil.rmtree(out)
    work.mkdir(parents=True)
    base = DBT.build(work / "cmdb.sqlite")
    commit = args.commit or git_commit()
    print(f"{title}: db/ built")
    me = stamp(base, ch, ss, rr, week, n, date, commit, vacuum=full)
    fp = me["content_sha256"]
    cur = manifests.get(NIGHTLY_TAG) if ch == "nightly" else None
    if cur and cur.get("name") == me["name"]:
        if cur.get("content_sha256") != fp:
            raise SystemExit(f"the nightly release describes {me['name']} with content {cur.get('content_sha256')}, "
                             f"db/ holds {fp} with the same name: history rewritten? delete the release `nightly`, "
                             "then publish again")
        shutil.rmtree(out)
        print(f"the nightly release already is {me['name']} (same content): nothing to publish")
        return 0
    conn = sqlite3.connect(f"file:{base}?mode=ro", uri=True)
    names = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")]
    stats = {"tables": len(names), "rows": sum(conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
                                               for t in names)}
    conn.close()
    print(f"  content_sha256 {fp}")
    run([sys.executable, "-I", "tools/audit.py", "--invariants", str(base)], "audit of the release base")
    files = []
    if full:
        meta = {"title": title, "channel": ch, "version": me["name"], "build_date": date, "content_sha256": fp}
        files = full_base(base, work, out, stem, meta, args.url_base, tag, args.offline_proof)
    diffs, carry = [], []
    url, pr, pa = args.url_base, p["prev_release"], p["prev_anchor"]
    if ch == "release":
        a = None
        if pr:
            src, a = anchor_state_at(pr, work, "previous-release")
            new = make_diff("release", src, base, (a, me), out, work, url, tag)
            diffs += new
            if new:
                carry += carried(manifests.get(pr["tag"]), ("release",) + (ANCHOR_KINDS if pa is pr else ()), a,
                                 f"manifest of {pr['tag']}")
        if pa and pa is not pr:
            src, a2 = anchor_state_at(pa, work, "previous-anchor")
            new = make_diff("anchor", src, base, (a2, me), out, work, url, tag)
            diffs += new
            if new:
                carry += carried(manifests.get(pa["tag"]), ANCHOR_KINDS, a2, f"manifest of {pa['tag']}")
        if not pr:
            print("  no release diff: first release")
        since = pa["tag"] if pa else None
        changes = update_changes(ROOT / "updates" / VER.name(ss, rr), since)
        schema_since = pr["tag"] if pr else None
    elif ch == "prerelease":
        if pa:
            src, a = anchor_state_at(pa, work, "previous-anchor")
            if a["content_sha256"] == fp and schema_at(pa["tag"]) == schema:
                raise SystemExit(f"prerelease: no update since {pa['tag']} (same content)")
            new = make_diff("anchor", src, base, (a, me), out, work, url, tag)
            diffs += new
            if new:
                carry += carried(manifests.get(pa["tag"]), ANCHOR_KINDS, a, f"manifest of {pa['tag']}")
        changes = update_changes(ROOT / "updates" / VER.name(ss, rr, week), pa["tag"] if pa else None)
        schema_since = pa["tag"] if pa else None
    else:
        an = p["anchor"]
        src, a = anchor_state_at(an, work, "anchor")
        if full:
            print(f"  the schema differs from {an['tag']}'s: full base, no cumulative diff")
        elif a["content_sha256"] != fp:
            diffs += make_diff("cumulative", src, base, (a, me), out, work, url, tag)
        else:
            print(f"  same content as {an['tag']}: no cumulative diff")
        same = bool(cur and cur.get("format") == MANIFEST_FORMAT
                    and (cur.get("anchor") or {}).get("name") == a["name"])
        ref = args.from_ref or (cur.get("commit") if same else None)
        if ref:
            v, n_ref = version_at(ref), applied_count(ref)
            if VER.key(v[0], v[1], v[2], n_ref) >= p["key"]:
                raise SystemExit(f"--from-ref {ref} is {VER.name(v[0], v[1], v[2] or 0, n_ref)}, not before "
                                 f"{me['name']}")
            if v[2] != week or (n_ref == 0 and v[:2] == (an["ss"], an["rr"])):
                print(f"  no incremental diff: {ref} is not a nightly state of this series (the cumulative diff "
                      "covers it)")
            else:
                src2, b = state_at(ref, work, "nightly", "from-ref")
                new = make_diff("incremental", src2, base, (b, me), out, work, url, tag)
                diffs += new
                if new and same:
                    carry = carried(cur, ("incremental",), b, "the current nightly manifest")
                    chain_ends_at(carry, b["content_sha256"], "the current nightly manifest")
                elif not new:
                    print("  the chain of incremental diffs starts again")
        else:
            print("  no incremental diff: no previous nightly state of this series")
        changes = update_changes(ROOT / "updates/applied", an["tag"])
        schema_since = an["tag"]
    seen, all_diffs = set(), []
    for d in sorted(carry + diffs, key=lambda d: (DIFF_ORDER[d["kind"]], VER.key(
            d["from"]["version_major"], d["from"]["version_minor"], d["from"]["prerelease_week"],
            d["from"]["pending_updates"]), d["name"])):
        if d["name"] not in seen:
            seen.add(d["name"])
            all_diffs.append(d)
    manifest = {"format": MANIFEST_FORMAT, "name": me["name"], "title": title, "channel": ch, "tag": tag,
                "version_major": ss, "version_minor": rr, "prerelease_week": me["prerelease_week"],
                "pending_updates": me["pending_updates"], "build_date": date, "content_sha256": fp, "commit": commit,
                "updates": [c["update"] for c in changes], "changes": changes, "files": files, "diffs": all_diffs,
                "schema_changes": schema_changes()}
    if ch == "nightly":
        manifest["anchor"] = {"name": a["name"], "tag": an["tag"], "channel": an["kind"],
                              "content_sha256": a["content_sha256"]}
        if url:
            manifest["anchor"]["manifest"] = f"{url.rstrip('/')}/{an['tag']}/manifest.json"
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n")
    in_release = files + (all_diffs if ch == "nightly" else diffs)
    (out / "SHA256SUMS").write_text("".join(f"{f['sha256']}  {f['name']}\n" for f in in_release))
    (out / "carried.txt").write_text("".join(f"{d['name']}\n" for d in carry) if ch == "nightly" else "")
    first = ch == "release" and not pr
    (out / "NOTES.md").write_text(notes(manifest, stats, [d for d in in_release if d.get("dialect") == "sqlite"],
                                        [] if first else schema_commits(schema_since)))
    if not args.keep_work:
        shutil.rmtree(work)
    print(f"{title}: {out} ({time.time() - t0:.0f} s)")
    for f in files + diffs:
        print(f"  {f['name']:60} {f['size'] / 2**20:8.2f} MiB  {f['sha256']}")
    if carry:
        print(f"  + {len(carry)} file(s) carried from the previous manifests" + (
            " (carried.txt: keep them in the release)" if ch == "nightly" else ""))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--channel", choices=CHANNELS)
    ap.add_argument("--needs", action="store_true", help="print the tags whose manifest.json the build reads")
    ap.add_argument("--manifests", type=Path, help="folder of the manifests named by --needs: <tag>.json")
    ap.add_argument("--from-ref", help="nightly: git ref of the previous nightly state (default: the commit of the "
                                       "current nightly manifest)")
    ap.add_argument("--url-base", help="download base of the files, e.g. https://github.com/<owner>/<repo>/releases/"
                                       "download (the tag of the release is appended)")
    ap.add_argument("--commit", help="commit of this repository (default: git rev-parse HEAD)")
    ap.add_argument("--out", type=Path, default=ROOT / "out/release")
    ap.add_argument("--keep-work", action="store_true",
                    help="keep the uncompressed files and bases in <out>/<name>/work")
    ap.add_argument("--offline-proof", nargs="*", choices=export_sql.DIALECTS, default=list(export_sql.DIALECTS),
                    help="full SQL files parsed back and compared with the base by tools/dump_check.py (default: "
                         "all; the release workflows prove MariaDB and PostgreSQL on real servers instead, so they "
                         "pass only mysql). Diffs are always proven offline in the four dialects.")
    ap.add_argument("--check-revision", action="store_true",
                    help="D67 point 3: a schema different from the published states of the same SS.RR needs a "
                         "raised RR")
    ap.add_argument("--fingerprint", nargs="?", const=str(ROOT / "out/db.sqlite"), metavar="BASE",
                    help="print the content_sha256 of a base and exit")
    args = ap.parse_args(argv)
    if args.fingerprint:
        print(content_sha256(sqlite3.connect(f"file:{args.fingerprint}?mode=ro", uri=True)))
        return 0
    if args.check_revision:
        problems = revision_problems()
        ss, rr, week = VER.read_series()
        print("\n".join(problems) if problems else
              f"schema revision OK: db/VERSION {VER.text(ss, rr, week)}, db/schema.sql and the tables meta_* as every published state of "
              f"{VER.name(ss, rr)}" + ("" if anchors() else " (no published anchor yet)"))
        return 1 if problems else 0
    if not args.channel:
        ap.error("--channel is required")
    if args.needs:
        print("\n".join(plan(args.channel)["needs"]))
        return 0
    return build(args)


if __name__ == "__main__":
    sys.exit(main())
