"""Check generator/load_sources.py against the official daily releases of the CMaNGOS DB repositories.

For each expansion:
 1. download the latest `<exp>-world-db.zip` (a mysqldump made by the release workflow: real MySQL 8 running
    InstallFullDB.sh -InstallAll) into out/releases/<name>/ and load it with the loader's engine;
 2. find the commits the release was built from (head of the release workflow run for the DB, core master at
    that time) and run our loader at those commits into out/releases/ours/ (commits missing from cmangos-review
    are fetched into cmdb-owned partial clones in out/repos/, never into cmangos-review);
 3. compare cell by cell. Expected differences only:
    - FLOAT columns: mysqldump prints 6 significant digits (-7710.2456 -> -7710.25); ours keeps the value;
    - the release workflow enables playerbots: ai_playerbot_* tables, and its SQL deletes
      gossip_menu_option rows with option_id = 99 (GOSSIP_OPTION_BOT).
    Anything else is reported as a failure.
"""
from __future__ import annotations

import hashlib
import json
import os
import struct
import subprocess
import sys
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "generator"))
import load_sources as ls  # noqa: E402

RELEASES = ROOT / "out/releases"
OWN_REPOS = ls.OWN_REPOS
DB_REPO = {"v": "classic-db", "t": "tbc-db", "w": "wotlk-db"}
ASSET = {"v": "classic-world-db.zip", "t": "tbc-world-db.zip", "w": "wotlk-world-db.zip"}
NAME = ls.NAME


def gh_json(*args: str):
    out = subprocess.run(["gh", *args], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def release_info(exp: str) -> dict:
    """Asset URL and the commits the latest release was built from."""
    repo = f"cmangos/{DB_REPO[exp]}"
    rel = gh_json("release", "view", "latest", "-R", repo, "--json", "publishedAt,assets")
    asset = next(a for a in rel["assets"] if a["name"] == ASSET[exp])
    run = gh_json("run", "list", "-R", repo, "--workflow", "build-release.yml", "--status", "success",
                  "--limit", "1", "--json", "headSha,createdAt")[0]
    core_repo = f"cmangos/{ls.OFFICIAL_REPO[(exp, 'core')]}"
    core = gh_json("api", f"repos/{core_repo}/commits?sha=master&until={run['createdAt']}&per_page=1")[0]["sha"]
    return {"url": asset["url"], "published": rel["publishedAt"], "run_created": run["createdAt"],
            "db": run["headSha"], "core": core}


def ensure_commit(exp: str, kind: str, sha: str):
    try:
        ls.repo_path(exp, kind, sha)
        return
    except RuntimeError:
        pass
    path = OWN_REPOS / ls.OFFICIAL_REPO[(exp, kind)]
    url = f"https://github.com/cmangos/{ls.OFFICIAL_REPO[(exp, kind)]}"
    if not path.exists():
        subprocess.run(["git", "clone", "-q", "--bare", "--filter=blob:none", url, str(path)], check=True)
    else:
        subprocess.run(["git", "-C", str(path), "fetch", "-q", "origin", "+refs/heads/*:refs/heads/*"], check=True)
    ls.repo_path(exp, kind, sha)  # raises if still missing


def load_release(exp: str, info: dict) -> Path:
    """Download the release dump and load it into out/releases/sqlite/<name>-{world,spell}.sqlite."""
    d = RELEASES / NAME[exp]
    d.mkdir(parents=True, exist_ok=True)
    zpath = d / ASSET[exp]
    subprocess.run(["curl", "-sSfL", "-o", str(zpath), info["url"]], check=True)
    with zipfile.ZipFile(zpath) as z:
        member = next(n for n in z.namelist() if n.endswith(".sql"))
        data = z.read(member)
    out = RELEASES / "sqlite"
    out.mkdir(parents=True, exist_ok=True)
    world, spell = out / f"{NAME[exp]}-world.sqlite", out / f"{NAME[exp]}-spell.sqlite"
    wpart, spart = world.with_suffix(".sqlite.part"), spell.with_suffix(".sqlite.part")
    for p in (wpart, spart):
        p.unlink(missing_ok=True)
    eng = ls.Engine(wpart, spart, info["run_created"].replace("T", " ").rstrip("Z"))
    rep: dict = {}
    eng.run_file(data, member, rep)
    if rep.get("failed"):
        raise RuntimeError(f"release dump {member}: {len(rep['failed'])} failed statements")
    ls.finalize(eng, wpart, spart)
    os.replace(wpart, world)
    os.replace(spart, spell)
    info["zip_sha256"] = hashlib.sha256(zpath.read_bytes()).hexdigest()
    return out


def _f32(v: float) -> float:
    return struct.unpack("f", struct.pack("f", v))[0]


def _dump6(v: float) -> float:
    """What mysqldump writes for a FLOAT column: 6 significant digits."""
    return _f32(float("%.6g" % _f32(v)))


def compare(exp: str, kind: str, release_dir: Path, ours_dir: Path, n: int) -> tuple[dict, list[str]]:
    import sqlite3
    rel = sqlite3.connect(f"file:{release_dir / f'{NAME[exp]}-{kind}.sqlite'}?mode=ro", uri=True)
    our = sqlite3.connect(f"file:{ours_dir / f'{NAME[exp]}-{kind}.sqlite'}?mode=ro", uri=True)
    pk = dict(rel.execute("SELECT table_name, primary_key FROM _mysql_tables"))
    our_tables = {r[0] for r in our.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    count = {"tables": 0, "rows": 0, "float cut to 6 digits": 0, "playerbots tables": 0,
             "playerbots gossip rows": 0, "unexpected": 0}
    bad: list[str] = []
    for t, key in sorted(pk.items()):
        if t not in our_tables:
            if t.startswith("ai_playerbot_"):
                count["playerbots tables"] += 1
            else:
                count["unexpected"] += 1
                bad.append(f"table only in release: {t}")
            continue
        count["tables"] += 1
        rcols = [r[1] for r in rel.execute(f'PRAGMA table_info("{t}")')]
        ocols = [r[1] for r in our.execute(f'PRAGMA table_info("{t}")')]
        if rcols != ocols:
            count["unexpected"] += 1
            bad.append(f"{t}: columns differ")
            continue
        keys = key.split(",") if key else rcols
        idx = [rcols.index(k) for k in keys]
        # without a primary key, rows are matched on all columns, FLOAT values as the dump writes them
        norm = (lambda r: r) if key else (lambda r: tuple(_dump6(v) if isinstance(v, float) else v for v in r))
        sel = ", ".join(f'"{c}"' for c in rcols)
        a = {tuple(norm(r)[i] for i in idx): r for r in rel.execute(f'SELECT {sel} FROM "{t}"')}
        b = {tuple(norm(r)[i] for i in idx): r for r in our.execute(f'SELECT {sel} FROM "{t}"')}
        count["rows"] += len(b)
        for k in a.keys() - b.keys():
            count["unexpected"] += 1
            bad.append(f"{t} {k}: row only in release")
        for k in b.keys() - a.keys():
            row = dict(zip(rcols, b[k]))
            if t == "gossip_menu_option" and row.get("option_id") == 99:
                count["playerbots gossip rows"] += 1
            else:
                count["unexpected"] += 1
                bad.append(f"{t} {k}: row only in ours")
        for k in a.keys() & b.keys():
            for c, x, y in zip(rcols, a[k], b[k]):
                if x == y:
                    continue
                if isinstance(y, float) and isinstance(x, (int, float)) and _f32(float(x)) == _dump6(y):
                    count["float cut to 6 digits"] += 1
                else:
                    count["unexpected"] += 1
                    bad.append(f"{t} {k}.{c}: release={x!r} ours={y!r}")
    return count, bad[:n]


def run(exps: list[str], n: int, skip_download: bool = False) -> int:
    ours = RELEASES / "ours"
    report = {}
    rc = 0
    for e in exps:
        t0 = time.time()
        info = release_info(e)
        print(f"== {NAME[e]}: release {info['published']}  db {info['db'][:10]}  core {info['core'][:10]}")
        for kind in ("db", "core"):
            ensure_commit(e, kind, info[kind])
        rel_dir = RELEASES / "sqlite" if skip_download else load_release(e, info)
        ls.build(e, "C", ours, {"db": info["db"], "core": info["core"]})
        for kind in ("world", "spell"):
            count, bad = compare(e, kind, rel_dir, ours, n)
            print(f"   {kind}: " + "  ".join(f"{k}={v}" for k, v in count.items()))
            for line in bad:
                print(f"     ! {line}")
            if count["unexpected"]:
                rc = 1
            info[kind] = count
        info["seconds"] = round(time.time() - t0)
        report[NAME[e]] = info
    (RELEASES / "release-check.json").write_text(json.dumps(report, indent=1))
    print("RESULT: " + ("OK (only the expected differences)" if rc == 0 else "UNEXPECTED DIFFERENCES"))
    return rc
