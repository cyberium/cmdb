#!/usr/bin/env python3
"""Proof and counter-proof of the versions of cmdb (D67): schema/version.py, the rule of the schema revision, the
schema changes and the plan of the channels (tools/release.py), the chains carried by the manifests.

    python3 -I tests/test_versions.py        # also under pytest; no base needed (temporary git repositories)

Names: every form of a release, a prerelease and a nightly; parse() gives back what name() wrote and refuses any other
spelling (CMDB-1.0, a short week, a nightly as a tag); widths grow (SS 100, AASS 10001), never wrap. Order: (SS, RR,
AASS, NNNN), 2653 then 2701, a release in the middle of a series after every state of the series before it and before
the nightlies of its own series. Weeks: ISO years (2026 has a week 53; 2027-01-01 is in 2653). db/VERSION: `1.0`
still read, SS.RR-AASS written and read back, other texts refused. Installer: same SS (RR differs), new SS (RR not 00),
several steps by schema_changes. In a temporary git repository: the schema revision rule (a schema that differs from
the published anchor, or from a nightly published under the same RR, is refused until RR is raised; a version that
goes back is refused; a shallow clone is refused; no anchor: nothing to compare); schema_changes found from the history
(a release that keeps the schema is not a change); the plan of each channel (previous release and anchor, the manifests
it needs; a nightly whose anchor is not published, a release published at another commit: refused); the manifests:
a manifest that describes another state is refused, an older format is not carried, a broken chain of incremental
diffs is refused.
"""
from __future__ import annotations

import datetime
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "schema")]
import release as REL  # noqa: E402
import version as VER  # noqa: E402


def expect(probs: list[str], ok: bool, what: str) -> None:
    if not ok:
        probs.append(what)


def refused(fn, *args, **kw) -> bool:
    try:
        fn(*args, **kw)
    except (ValueError, SystemExit):
        return True
    return False


# ------------------------------------------------------------------ names, order, weeks, db/VERSION, installer

def check_names() -> list[str]:
    p = []
    cases = {
        (2, 0, None, None): ("CMDB-02.00", "CMDB-02.00", "CMDB-02.00", "cmdb-02.00", "02.00"),
        (2, 0, 2653, None): ("CMDB-02.00-2653", "CMDB-02.00-2653", "CMDB-02.00-2653 (prerelease)", "cmdb-02.00-2653",
                             "02.00-2653"),
        (2, 1, 2653, 3): ("CMDB-02.01-2653.0003", None, "CMDB-02.01-2653.0003 (nightly)", "cmdb-02.01-2653.0003",
                          "02.01-2653.0003"),
        (100, 12, 10001, 12345): ("CMDB-100.12-10001.12345", None, None, None, None),
    }
    for parts, (text, tag, title, file, short) in cases.items():
        expect(p, VER.name(*parts) == text, f"name {parts}: {VER.name(*parts)}")
        expect(p, VER.parse(text) == parts and VER.parse(text.lower()) == parts, f"parse {text}: {VER.parse(text)}")
        if tag:
            expect(p, VER.name(*parts, form="tag") == tag and VER.parse_tag(tag) == parts[:3], f"tag {parts}")
        else:
            expect(p, refused(VER.name, *parts, form="tag") and VER.parse_tag(text) is None, f"a nightly tag {parts}")
        for form, want in (("title", title), ("file", file), ("short", short)):
            if want:
                expect(p, VER.name(*parts, form=form) == want, f"{form} {parts}: {VER.name(*parts, form=form)}")
    for bad in ("CMDB-1.0", "CMDB-01.0", "CMDB-01.00-265", "CMDB-01.00-2653.3", "CMDB-00.00", "v1.0", "CMDB-01.00+1",
                "CMDB-01.00.0003", "CMDB-01.00-2653.0003-x"):
        expect(p, VER.parse(bad) is None and VER.parse_tag(bad) is None, f"parse accepts {bad}")
    expect(p, VER.parse_tag("cmdb-02.00") is None, "a file name read as a tag")
    expect(p, refused(VER.name, 2, 0, None, 3), "a nightly without a week")
    expect(p, refused(VER.name, 0, 0), "SS 0")
    return p


def check_order() -> list[str]:
    p = []
    k = VER.key
    seq = [k(1, 0), k(1, 0, 2652), k(1, 0, 2652, 1), k(1, 0, 2652, 9), k(1, 0, 2653), k(1, 0, 2653, 1),
           k(1, 1, 2653, 2), k(1, 1, 2701), k(1, 1, 2701, 4),
           k(2, 0),                      # a release in the middle of the series 01.01-2701
           k(2, 0, 2701, 1), k(2, 0, 2702), k(2, 1, 2702, 1), k(3, 0)]
    expect(p, seq == sorted(seq) and len(set(seq)) == len(seq), f"order {seq}")
    expect(p, k(1, 0, 2652, 0) == k(*VER.parse("CMDB-01.00-2652")) and k(2, 0) == k(*VER.parse("CMDB-02.00")),
           "0000 is the anchor itself; a missing part is 0")
    expect(p, k(1, 0, 2653, 9999) < k(1, 0, 2701), "2653 then 2701")
    day = datetime.date.fromisoformat
    for d, w in (("2026-12-21", 2652), ("2026-12-28", 2653), ("2026-12-31", 2653), ("2027-01-01", 2653),
                 ("2027-01-04", 2701), ("2009-01-01", 901), ("2100-01-04", 10001)):
        expect(p, VER.week_of(day(d)) == w, f"week of {d}: {VER.week_of(day(d))}, not {w}")
    expect(p, VER.name(1, 0, 901) == "CMDB-01.00-0901", "a week below 1000 keeps 4 digits")
    return p


def check_version_file() -> list[str]:
    p = []
    with tempfile.TemporaryDirectory() as t:
        f = Path(t) / "VERSION"
        for text, parts in (("1.0", (1, 0, None)), ("01.00", (1, 0, None)), ("02.01-2653\n", (2, 1, 2653))):
            f.write_text(text)
            expect(p, VER.read_series(f) == parts and VER.read(f) == parts[:2], f"read {text!r}: {VER.read_series(f)}")
        VER.write(2, 1, 2653, f)
        expect(p, f.read_text() == "02.01-2653\n" and VER.read_series(f) == (2, 1, 2653), "write then read")
        VER.write(3, 0, path=f)
        expect(p, f.read_text() == "03.00\n", "write without a week")
        for bad in ("0.1", "1", "01.00-26", "01.00-2653.0001", "CMDB-01.00", "1.0.0", ""):
            expect(p, refused(VER.read_text, bad), f"db/VERSION {bad!r} accepted")
    return p


def check_installer() -> list[str]:
    p = []
    ch = VER.schema_changed
    expect(p, not ch((2, 0, 2653, 1), (2, 0, 2701)) and ch((2, 0, 2653, 1), (2, 1, 2653, 2)), "same SS")
    expect(p, not ch((2, 1), (3, 0)) and ch((2, 0), (3, 1)), "new SS")
    changes = [(2, 1), (4, 1)]
    expect(p, ch((2, 0), (3, 0), changes), "several steps: a change in between (02.01)")
    expect(p, not ch((2, 1, 2653, 4), (3, 0), changes), "several steps: already at the changed schema")
    expect(p, not ch((3, 0), (4, 0), changes) and ch((3, 0), (4, 1), changes), "several steps: up to the target")
    return p


# ------------------------------------------------------------------ git repositories

class Repo:
    def __init__(self, path: Path):
        self.path = path
        (path / "db").mkdir(parents=True)
        (path / "updates/applied").mkdir(parents=True)
        self.git("init", "-q", "-b", "main")

    def git(self, *args) -> str:
        r = subprocess.run(["git", "-C", str(self.path), "-c", "user.name=t", "-c", "user.email=t@t", *args],
                           capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError(f"git {args}: {r.stderr}")
        return r.stdout.strip()

    def state(self, version: str, schema: str | None = None, applied: int | None = None, message: str = "x",
              tag: str | None = None) -> None:
        (self.path / "db/VERSION").write_text(version + "\n")
        if schema is not None:
            (self.path / "db/schema.sql").write_text(schema)
        if applied is not None:
            for f in (self.path / "updates/applied").glob("*.sql"):
                f.unlink()
            for i in range(applied):
                (self.path / f"updates/applied/{i + 1:04d}_u{i}.sql").write_text("x")
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", message)
        if tag:
            self.git("tag", tag)

    def edit(self, version: str | None = None, schema: str | None = None) -> None:
        """A change of the working tree, not committed."""
        if version:
            (self.path / "db/VERSION").write_text(version + "\n")
        if schema is not None:
            (self.path / "db/schema.sql").write_text(schema)


def check_revision_rule(tmp: Path) -> list[str]:
    p = []
    r = Repo(tmp / "rev")
    rp = lambda: REL.revision_problems(r.path)  # noqa: E731
    r.state("01.00-2651", "A", 0)
    expect(p, rp() == [], f"no anchor yet: {rp()}")
    r.edit(schema="B")
    expect(p, rp() == [], "no anchor: nothing to compare yet")
    r.edit(schema="A")
    r.git("tag", "CMDB-01.00")
    expect(p, rp() == [], f"the published state itself: {rp()}")
    r.edit(schema="B")
    expect(p, any("CMDB-01.00" in x and "raises RR" in x for x in rp()), f"a schema change without RR: {rp()}")
    r.edit(version="01.01-2651")
    expect(p, rp() == [], f"RR raised: {rp()}")
    r.state("01.01-2651", "B", 1, "applied update 1 (a nightly is published)")
    expect(p, rp() == [], f"committed with its RR: {rp()}")
    r.edit(schema="C")
    expect(p, any("nightly state published" in x for x in rp()), f"a second schema under the same RR: {rp()}")
    r.edit(version="01.02-2651")
    expect(p, rp() == [], f"RR raised again: {rp()}")
    r.edit(version="01.00-2651", schema="A")
    expect(p, rp() == [], "back to the schema of the anchor, same RR: accepted")
    r.state("01.02-2651", "C", 1, "schema C")
    r.state("01.02-2652", "C", 0, "prerelease", tag="CMDB-01.02-2652")
    r.edit(version="01.01-2652")
    expect(p, any("older than the published" in x for x in rp()), f"a version that goes back: {rp()}")
    r.edit(version="01.02-2652")
    expect(p, rp() == [], f"the published prerelease itself: {rp()}")
    # D73: the tables of the format (db/data/meta_*), which no update may change, raise RR like the schema
    (r.path / "db/data").mkdir(exist_ok=True)
    meta = r.path / "db/data/meta_absent_column.sql"
    meta.write_text("m1")
    expect(p, any("tables of the format" in x and "CMDB-01.02-2652" in x for x in rp()),
           f"a change of a meta table without RR: {rp()}")
    r.edit(version="01.03-2652")
    expect(p, rp() == [], f"meta table changed, RR raised: {rp()}")
    r.state("01.03-2652", message="meta m1 (a nightly is published)")
    meta.write_text("m2")
    expect(p, any("tables of the format" in x and "nightly state published" in x for x in rp()),
           f"a second meta change under the same RR: {rp()}")
    r.edit(version="01.04-2652")
    expect(p, rp() == [], f"RR raised again: {rp()}")
    shallow = tmp / "shallow"
    subprocess.run(["git", "clone", "-q", "--depth", "1", f"file://{r.path}", str(shallow)], check=True,
                   capture_output=True)
    expect(p, any("shallow" in x for x in REL.revision_problems(shallow)), "a shallow clone is not refused")
    return p


def check_history(tmp: Path) -> list[str]:
    p = []
    r = Repo(tmp / "hist")
    r.state("1.0", "A", 0, "the conversion")
    r.state("01.00-2651", "A", 0, "Release CMDB-01.00", tag="CMDB-01.00")
    r.state("01.00-2651", "A", 1, "update 1")
    r.state("01.01-2651", "B", 1, "schema B")
    r.state("01.01-2652", "B", 0, "Prerelease CMDB-01.01-2652", tag="CMDB-01.01-2652")
    r.state("02.00-2701", "B", 0, "Release CMDB-02.00 (same schema: RR 00)", tag="CMDB-02.00")
    r.state("02.00-2701", "B", 2, "updates 1, 2")
    r.state("02.01-2701", "C", 2, "schema C")
    got = [(c["version_major"], c["version_minor"]) for c in REL.schema_changes(r.path)]
    expect(p, got == [(1, 1), (2, 1)], f"schema_changes {got}, not [(1, 1), (2, 1)]")
    expect(p, [c["name"] for c in REL.schema_changes(r.path)] == ["CMDB-01.01", "CMDB-02.01"], "schema change names")
    r.edit(version="02.02-2701", schema="D")
    expect(p, [c["name"] for c in REL.schema_changes(r.path)][-1] == "CMDB-02.02", "the working tree counts")
    r.edit(version="02.01-2701", schema="C")
    expect(p, [(a["tag"], a["kind"]) for a in REL.anchors(r.path)] == [
        ("CMDB-01.00", "release"), ("CMDB-01.01-2652", "prerelease"), ("CMDB-02.00", "release")], "anchors")
    expect(p, REL.release_tags(r.path) == [(1, 0), (2, 0)], "release tags")
    # the plan of each channel
    pn = REL.plan("nightly", r.path)
    expect(p, pn["anchor"]["tag"] == "CMDB-02.00" and pn["needs"] == ["nightly"] and pn["parts"] == (2, 1, 2701, 2),
           f"nightly plan {pn['anchor']}, {pn['needs']}, {pn['parts']}")
    expect(p, refused(REL.plan, "release", r.path) and refused(REL.plan, "prerelease", r.path),
           "an anchor made with updates still in updates/applied/")
    r.state("02.01-2702", "C", 0, "Prerelease CMDB-02.01-2702")
    pp = REL.plan("prerelease", r.path)
    expect(p, pp["tag"] == "CMDB-02.01-2702" and pp["prev_anchor"]["tag"] == "CMDB-02.00" and
           pp["needs"] == ["CMDB-02.00"], f"prerelease plan {pp['tag']} {pp['needs']}")
    expect(p, refused(REL.plan, "nightly", r.path), "a nightly whose anchor is not published")
    r.git("tag", "CMDB-02.01-2702")
    r.state("03.01-2702", "C", 0, "Release CMDB-03.01")
    pr = REL.plan("release", r.path)
    expect(p, pr["tag"] == "CMDB-03.01" and pr["prev_release"]["tag"] == "CMDB-02.00"
           and pr["prev_anchor"]["tag"] == "CMDB-02.01-2702" and pr["needs"] == ["CMDB-02.00", "CMDB-02.01-2702"],
           f"release plan {pr['tag']} {pr['needs']}")
    r.git("tag", "CMDB-03.01", "HEAD~1")
    expect(p, refused(REL.plan, "release", r.path), "a release already published at another commit")
    r.edit(version="1.0")
    expect(p, refused(REL.plan, "nightly", r.path), "a nightly before any series")
    r.edit(version="03.01-2702")
    return p


def check_manifests() -> list[str]:
    p = []
    st = lambda name, sha: {"name": name, "content_sha256": sha}  # noqa: E731
    d = lambda kind, a, b: {"kind": kind, "name": f"{kind}-{a}-{b}", "from": {"content_sha256": a},  # noqa: E731
                            "to": {"content_sha256": b}}
    m = {"format": REL.MANIFEST_FORMAT, "name": "CMDB-02.00", "content_sha256": "s2",
         "diffs": [d("release", "s1", "s2"), d("anchor", "p1", "s2"), d("cumulative", "s2", "n1")]}
    got = REL.carried(m, ("release",), st("CMDB-02.00", "s2"), "m")
    expect(p, [x["kind"] for x in got] == ["release"], f"carried release diffs {got}")
    expect(p, [x["kind"] for x in REL.carried(m, REL.ANCHOR_KINDS, st("CMDB-02.00", "s2"), "m")] == ["release", "anchor"],
           "carried anchor chain")
    expect(p, refused(REL.carried, m, ("release",), st("CMDB-02.00", "other"), "m"), "a manifest of another content")
    expect(p, refused(REL.carried, m, ("release",), st("CMDB-02.01", "s2"), "m"), "a manifest of another state")
    expect(p, REL.carried({**m, "format": 2}, ("release",), st("x", "y"), "m") == [], "an older format is carried")
    inc = [d("incremental", "n1", "n2"), d("incremental", "n2", "n3")]
    expect(p, not refused(REL.chain_ends_at, inc, "n3", "m"), "a good chain refused")
    expect(p, refused(REL.chain_ends_at, inc, "n4", "m"), "a chain that ends elsewhere")
    expect(p, refused(REL.chain_ends_at, [inc[0], d("incremental", "n9", "n3")], "n3", "m"), "a broken chain")
    return p


def run() -> list[str]:
    probs = check_names() + check_order() + check_version_file() + check_installer() + check_manifests()
    with tempfile.TemporaryDirectory() as t:
        probs += check_revision_rule(Path(t)) + check_history(Path(t))
    return probs


def test_versions():
    assert run() == []


if __name__ == "__main__":
    probs = run()
    print("\n".join(probs) if probs else "versions (D67): names, order, weeks, db/VERSION, installer rule, schema "
          "revision rule, schema changes, channel plans and carried chains proven; every wrong case refused")
    sys.exit(1 if probs else 0)
