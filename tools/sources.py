"""Read-only access to the sources cmdb is built from.

Every source is opened read-only: the three world databases and the three
spell databases (out/sources/, built by generator/load_sources.py from the
official repositories), the three C++ cores and the locales. The legacy caches
of cmangos-review stay reachable as LEGACY_WORLD_DB / LEGACY_SPELL_DB.
The generator (Stage 1, see docs/ARCHITECTURE.md) is meant to reuse this module.
"""
from __future__ import annotations

import os
import sqlite3
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Optional local workspace holding clones of the official repositories (<vanilla|tbc|wotlk>/<db|core>), read-only: the
# author's cmangos-review next to this repository, or $CMDB_REVIEW. Without it, the snapshot commits are fetched from
# GitHub into out/repos/ (`python3 -I tools/sources.py --fetch`, done by generator/load_sources.py when needed).
REVIEW = Path(os.environ.get("CMDB_REVIEW") or ROOT.parent / "cmangos-review")
CACHE = REVIEW / "outils/integration/cache"
# Output of generator/load_sources.py (stage 1): the official install reproduced, see out/sources/manifest.json.
SOURCES_DIR = ROOT / "out/sources"

EXPANSIONS = ("v", "t", "w")
BIT = {"v": 1, "t": 2, "w": 4}
NAME = {"v": "vanilla", "t": "tbc", "w": "wotlk"}

# Legacy caches of cmangos-review/outils/integration (loaddb.py): statements failing at load (114 / 12 / 17), 64-bit
# unsigned integers stored as floats, no core SQL, no locales. Kept to compare (`tools/cmdb.py sources-diff`).
# World DB snapshots of origin/master, 13-14/12/2026.
LEGACY_WORLD_DB = {
    "v": CACHE / "vanilla-5ff8b633c644201b.sqlite",
    "t": CACHE / "tbc-6d482f07cc38a369.sqlite",
    "w": CACHE / "wotlk-8a493e71f2c7f791.sqlite",
}
# Spell.dbc + cmangos_fixes snapshots, 11/12/2026 (table `spell_template`).
LEGACY_SPELL_DB = {
    "v": CACHE / "spell-vanilla-17ba6c2f3394dea6.sqlite",
    "t": CACHE / "spell-tbc-14d3ed7e5099b186.sqlite",
    "w": CACHE / "spell-wotlk-c26c28f768a68b03.sqlite",
}
# The sources: the official install reproduced by generator/load_sources.py from the same snapshot
# (DB b6560b03 / 07158300 / f14ca299, cores e3e1c6872e / 777eb1a4c7 / fb08a5df96), see out/sources/manifest.json.
NEW_WORLD_DB = {e: SOURCES_DIR / f"{NAME[e]}-world.sqlite" for e in EXPANSIONS}
NEW_SPELL_DB = {e: SOURCES_DIR / f"{NAME[e]}-spell.sqlite" for e in EXPANSIONS}
WORLD_DB = NEW_WORLD_DB
SPELL_DB = NEW_SPELL_DB
# Commits the sources are installed from (generator/load_sources.py uses this table). Everything read from the
# repositories must come from these commits: the working trees of cmangos-review sit on other branches, with local
# changes (16/12: tbc on dev/swim with 17 modified files, wotlk on fix/raiddiff), so they are never read directly.
SNAPSHOT = {
    "v": {"db": "b6560b03", "core": "e3e1c6872e"},
    "t": {"db": "07158300", "core": "777eb1a4c7"},
    "w": {"db": "f14ca299", "core": "fb08a5df96"},
}
# The same commits in full (fetching a commit by id from GitHub needs the full id).
SNAPSHOT_FULL = {
    "v": {"db": "b6560b03660f519daf0b8d1e36f2658bc80784bb", "core": "e3e1c6872e2e9e5b9f97562dcef586d4bfec0a7a"},
    "t": {"db": "071583007f26ff08545b831109df3232ec055786", "core": "777eb1a4c792b60a670bf8e5ac40585cdf163447"},
    "w": {"db": "f14ca299f42d0b7576546c2294ad7abbde5d0e98", "core": "fb08a5df962c252e58c12b67d3ce062ac1461567"},
}
assert all(SNAPSHOT_FULL[e][r].startswith(SNAPSHOT[e][r]) for e in EXPANSIONS for r in ("db", "core"))
OFFICIAL_REPO = {("v", "db"): "classic-db", ("t", "db"): "tbc-db", ("w", "db"): "wotlk-db",
                 ("v", "core"): "mangos-classic", ("t", "core"): "mangos-tbc", ("w", "core"): "mangos-wotlk"}
OFFICIAL_URL = "https://github.com/cmangos/{}"
REPO = {(e, r): REVIEW / NAME[e] / r for e in EXPANSIONS for r in ("db", "core")}
# cmdb-owned clones of the official repositories (bare): used when the local workspace lacks a commit ($CMDB_REPOS
# moves them, e.g. to a CI cache).
OWN_REPOS = Path(os.environ.get("CMDB_REPOS") or ROOT / "out/repos")
SNAPSHOT_TREES = ROOT / "out/trees"


def _has_commit(path: Path, ref: str) -> bool:
    return path.exists() and subprocess.run(["git", "-C", str(path), "cat-file", "-e", f"{ref}^{{commit}}"],
                                            capture_output=True).returncode == 0


def repo_path(exp: str, kind: str, ref: str) -> Path:
    """Local clone that holds commit `ref` of the `kind` ("db" or "core") repository of `exp`: the local workspace
    first, then out/repos/. Raises RuntimeError if none holds it (fetch_snapshot() fetches the snapshot commits)."""
    for path in (REPO[(exp, kind)], OWN_REPOS / OFFICIAL_REPO[(exp, kind)]):
        if _has_commit(path, ref):
            return path
    raise RuntimeError(f"{OFFICIAL_REPO[(exp, kind)]} {ref}: commit not found in {REPO[(exp, kind)]} nor "
                       f"{OWN_REPOS} (run `python3 -I tools/sources.py --fetch`)")


def fetch_commit(exp: str, kind: str, full_sha: str) -> Path:
    """Make sure a local clone holds `full_sha`; if none does, fetch that single commit (depth 1) from GitHub into the
    bare repository out/repos/<name> (created if needed). Never writes into the local workspace."""
    try:
        return repo_path(exp, kind, full_sha)
    except RuntimeError:
        pass
    path = OWN_REPOS / OFFICIAL_REPO[(exp, kind)]
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "init", "-q", "--bare", str(path)], check=True)
        subprocess.run(["git", "-C", str(path), "remote", "add", "origin",
                        OFFICIAL_URL.format(OFFICIAL_REPO[(exp, kind)])], check=True)
    subprocess.run(["git", "-C", str(path), "fetch", "-q", "--depth", "1", "origin", full_sha], check=True)
    subprocess.run(["git", "-C", str(path), "update-ref", f"refs/tags/cmdb-snapshot-{full_sha[:12]}", full_sha],
                   check=True)
    return repo_path(exp, kind, full_sha)


def fetch_snapshot() -> dict:
    """fetch_commit() for the six snapshot commits; {(exp, kind): path}."""
    return {(e, r): fetch_commit(e, r, SNAPSHOT_FULL[e][r]) for e in EXPANSIONS for r in ("db", "core")}


def snapshot_tree(exp: str, repo: str, path: str) -> Path:
    """`path` of the `repo` ("db" or "core") of `exp` at its snapshot commit, extracted once into out/trees/
    with `git archive` (read-only for the repository)."""
    import io
    import tarfile
    sha = SNAPSHOT[exp][repo]
    dest = SNAPSHOT_TREES / f"{NAME[exp]}-{repo}-{sha}"
    mark = dest / f".complete-{path.replace('/', '_')}"
    if not mark.exists():
        data = subprocess.run(["git", "-C", str(repo_path(exp, repo, sha)), "archive", "--format=tar", sha, path],
                              capture_output=True, check=True).stdout
        with tarfile.open(fileobj=io.BytesIO(data)) as tar:
            tar.extractall(dest, filter="data")
        mark.touch()
    return dest / path


class _Lazy(dict):
    """{exp: path} computed on first use, so importing this module never extracts anything."""

    def __init__(self, fn):
        super().__init__()
        self._fn = fn

    def __missing__(self, exp):
        self[exp] = value = self._fn(exp)
        return value


# C++ of the cores and locales at the snapshot commits (src/game and src/shared; cmangos-review also holds ~40 copies
# of the wotlk core, never read).
CORE_SRC = _Lazy(lambda e: snapshot_tree(e, "core", "src") / "game")
LOCALES = _Lazy(lambda e: snapshot_tree(e, "db", "locales"))
# The sub-folders locales/{German,Russian,Chinese}/ of the 3 DB repositories (not installed by InstallFullDB.sh), each
# file executed alone by the loader's engine at the snapshot commits: generator/load_locales.py.
LOCALES_DB = SOURCES_DIR / "locales-subdirs.sqlite"


def open_ro(path: Path) -> sqlite3.Connection:
    if not path.exists():
        raise FileNotFoundError(path)
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True)


def connect(exp: str) -> sqlite3.Connection:
    """World DB of one expansion, with its spell DB attached as schema `spell`."""
    conn = open_ro(WORLD_DB[exp])
    conn.execute("ATTACH DATABASE ? AS spell", (f"file:{SPELL_DB[exp]}?mode=ro",))
    return conn


def split_table(name: str) -> tuple[str, str]:
    """'spell.spell_template' -> ('spell', 'spell_template'); 'creature' -> ('main', 'creature')."""
    schema, _, table = name.rpartition(".")
    return (schema or "main"), table


def columns(conn: sqlite3.Connection, table: str) -> list[str]:
    """Column names of `table` (may be schema-qualified); empty if the table does not exist."""
    schema, tbl = split_table(table)
    return [r[1] for r in conn.execute(f'PRAGMA "{schema}".table_info("{tbl}")')]


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="Locate (or fetch with --fetch) the six snapshot commits.")
    ap.add_argument("--fetch", action="store_true", help="fetch the missing snapshot commits from GitHub into out/repos/")
    args = ap.parse_args(argv)
    for e in EXPANSIONS:
        for r in ("db", "core"):
            sha = SNAPSHOT_FULL[e][r]
            try:
                path = fetch_commit(e, r, sha) if args.fetch else repo_path(e, r, sha)
            except (RuntimeError, subprocess.CalledProcessError) as exc:
                print(f"{OFFICIAL_REPO[(e, r)]:15} {sha[:12]}  MISSING ({exc})")
                return 1
            print(f"{OFFICIAL_REPO[(e, r)]:15} {sha[:12]}  {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
