"""Proof of the pure parts of the robot of the update pull requests (tools/robot.py, D66), with counter-proofs.

    python3 -I tests/test_robot.py          (also under pytest)

classify: which pull requests are updates, and which updates are refused before any SQL is read (one new file
updates/pending/<lower_snake_case>.sql and nothing else). commit_message: title, body kept verbatim (lines starting
with '#' too), closing reference. compose: marker, verdict, reasons, size within GitHub's limit. Each expectation is
also run against broken versions of the functions: every broken version must fail at least one expectation.
"""
from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools")]
import robot as R  # noqa: E402

OK = "updates/pending/creature_swimming_wotlk.sql"
CASES = [  # (files of the pull request, expected kind, accepted path or None)
    ([("tools/x.py", "modified", "")], "code", None),
    ([("README.md", "modified", ""), ("db/data/creature.sql", "modified", "")], "code", None),
    ([(OK, "added", "")], "update", OK),
    ([(OK, "added", ""), ("tools/updates.py", "modified", "")], "update", None),      # more than the update
    ([(OK, "added", ""), ("updates/pending/other.sql", "added", "")], "update", None),  # two updates
    ([(OK, "modified", "")], "update", None),                                         # not a new file
    ([("updates/applied/0001_x.sql", "modified", "")], "update", None),               # history is never changed
    ([("updates/applied/0001_x.sql", "removed", "")], "update", None),
    ([("updates/pending/Creature.sql", "added", "")], "update", None),                # not lower_snake_case
    ([("updates/pending/a-b.sql", "added", "")], "update", None),
    ([("updates/pending/x.txt", "added", "")], "update", None),
    ([("updates/pending/sub/x.sql", "added", "")], "update", None),
    ([("updates/pending/../../tools/x.sql", "added", "")], "update", None),
    ([("updates/README.md", "modified", "")], "code", None),                         # the documentation of the folder
    ([("updates/README.md", "modified", ""), ("tools/db.py", "modified", "")], "code", None),
    ([("updates/README.md", "modified", ""), (OK, "added", "")], "update", None),       # an update holds its file only
    ([("updates/pending/README.md", "added", "")], "update", None),                  # only the README of the folder
    ([("updates/applied/0001_x.sql", "renamed", "updates/README.md")], "update", None),
    ([("db/x.sql", "renamed", "updates/applied/0001_x.sql")], "update", None),         # renamed out of updates/
]


def classify_failures(fn) -> list[str]:
    bad = []
    for files, kind, path in CASES:
        k, p, reasons = fn(files)
        if k != kind or p != path or (path is None and kind == "update" and not reasons):
            bad.append(f"{files}: got {(k, p, reasons)}, expected {(kind, path)}")
    return bad


def message_failures(fn) -> list[str]:
    bad = []
    m = fn("  Creatures:\n can_swim  ", "Line 1\r\n# not a comment\r\n\r\nEvidence: captures", "cyberium/cmdb", 7)
    if not m.startswith("Creatures: can_swim\n\n"):
        bad.append(f"subject: {m[:40]!r}")
    if "# not a comment" not in m or "\r" in m:
        bad.append("body not kept verbatim with plain line ends")
    if not m.rstrip().endswith("Closes cyberium/cmdb#7"):
        bad.append("closing reference missing")
    if not fn("", None, "o/r", 3).startswith("Update of pull request #3\n\nCloses o/r#3"):
        bad.append("empty title or body")
    return bad


def _report(n_cols: int) -> dict:
    cols = {f"c{i}": {"kind": "value", "entities": 5, "transitions": [{"old": 0.0, "new": 1.0, "count": 5}],
                      "changes": [{"key": [i], "name": f"Thing {i}", "old": 0.0, "new": 1.0}]} for i in range(n_cols)}
    return {"comparisons": [{"reference": "main", "warnings": [{"kind": "large", "text": "t: x", "table": "t",
                                                               "counts": {"vanilla": 5}}],
                             "tables": {"t": {"expansions": {"vanilla": {"columns": cols, "added": [], "removed": []}}}}}]}


def compose_failures(fn) -> list[str]:
    bad = []
    chk = {"checks": {"proof": "OK"}, "statements": [{"op": "update", "table": "t", "rows": 3}],
           "normalized": {"t": {"update": 3}}, "warnings": [], "notes": ["t [vanilla] entry 1: chance = 140"]}
    ok = fn({"head": "a" * 40, "path": OK, "accepted": True, "reasons": []}, chk, _report(1),
            {"stable": "CMDB-01.00", "nightly": "CMDB-01.00-2651.0001"})
    if not ok.startswith(R.MARKER_REVIEW) or "Mergeable" not in ok.split("\n")[1]:
        bad.append("marker or verdict of an accepted update")
    if "| `t.c0` | 5: 0.0 → 1.0 |" not in ok or "Thing 0" not in ok:
        bad.append("the table of changes or its examples")
    if "Large change (5 rows of `t` in Vanilla)" not in ok:
        bad.append("the warning for the reviewer in plain words")
    if "- Unusual value: t [vanilla] entry 1: chance = 140." not in ok:
        bad.append("an unusual value (tools/content_rules.py) not shown to the reviewer")
    if ".sqlite" in ok:
        bad.append("an internal file name in the comment")
    big = fn({"head": "a" * 40, "path": OK, "accepted": True, "reasons": []}, chk, _report(20_000), {})
    if len(big) > R.MAX_COMMENT or "more (in the full report)" not in big:
        bad.append(f"size {len(big)} not within {R.MAX_COMMENT}, or no notice of the rows left out")
    no = fn({"head": "b" * 40, "path": None, "accepted": False, "reasons": ["two files"]},
            {"reasons": ["statement 1 changes no row"]}, None, {})
    if "Refused" not in no.split("\n")[1] or "two files" not in no or "changes no row" not in no:
        bad.append("verdict or reasons of a refused update")
    if "/apply" in no:
        bad.append("a refused update invites the command")
    if f"/apply {'a' * 40}" not in ok:
        bad.append("the command does not name the reviewed commit")
    if "@\u200b" not in fn({"head": "c" * 40, "path": OK, "accepted": False, "reasons": ["see @someone"]}, None, None, {}):
        bad.append("a mention is not neutralized")
    r_ok = {"head": "d" * 40, "path": OK, "accepted": True, "reasons": []}
    team = fn(r_ok, None, None, {}, True)
    if "applies it now" not in team or "/apply" in team:
        bad.append("a mergeable update of the team asks for the command, or does not say it is applied now")
    for c, m in ((chk, None), (None, _report(1))):      # an unusual value, a warning of the report: somebody decides
        held = fn(r_ok, c, m, {}, True)
        if "applies it now" in held or f"/apply {'d' * 40}" not in held or "look at the points above" not in held:
            bad.append("an update of the team with a point for the reviewer does not wait for the command")
    if "applies it now" in fn({**r_ok, "accepted": False, "reasons": ["x"]}, None, None, {}, True):
        bad.append("a refused update of the team is said to be applied")
    return bad


def command_failures(fn) -> list[str]:
    bad = []
    for body, want in [("/apply 1a2b3c4", "1a2b3c4"), ("  /apply   " + "f" * 40 + "  ", "f" * 40),
                       ("/apply 1a2b3c4\nthanks", "1a2b3c4"), ("/apply", None), ("/apply 1a2b3c", None),
                       ("/apply 1A2B3C4", None), ("/apply xyz1234", None), ("please /apply 1a2b3c4", None),
                       ("/apply 1a2b3c4 5d6e7f8", None), ("/applyx 1a2b3c4", None)]:
        if fn(body) != want:
            bad.append(f"{body!r}: got {fn(body)!r}, expected {want!r}")
    return bad


def paths_failures(fn) -> list[str]:
    a, p = "updates/applied/0003_creature_swimming_wotlk.sql", OK
    bad = []
    if fn([("A", a), ("M", "db/data/creature_template.sql"), ("M", "db/data/creature_template_override.sql")], a, p):
        bad.append("a normal change refused")
    for paths, why in [([("A", a), ("M", "tools/check.py")], "a tool changed"),
                       ([("A", a), ("A", "updates/applied/0004_x.sql")], "two files added"),
                       ([("M", "db/data/creature.sql")], "no applied file"),
                       ([("A", a), ("M", "db/schema.sql")], "the schema changed"),
                       ([("A", a), ("M", "db/VERSION")], "the version changed"),
                       ([("A", a), ("M", ".github/workflows/x.yml")], "a workflow changed"),
                       ([("A", a), ("A", "db/data/sub/x.sql")], "a sub-folder of db/data/"),
                       ([("M", a)], "the applied file modified, not added")]:
        if not fn(paths, a, p):
            bad.append(f"accepted: {why}")
    if not fn([("A", "updates/applied/0003_other.sql")], "updates/applied/0003_other.sql", p):
        bad.append("accepted: an applied file of another update")
    return bad


def broken_classify_any_pending(files):
    return ("update", files[0][0], []) if files[0][0].startswith("updates/") else ("code", None, [])


def broken_classify_readme_is_update(files):
    """The rule before 2026-12-21: any file under updates/, its README included, made an update pull request."""
    k, p, r = R.classify(files)
    if k == "code" and any(f[0].startswith("updates/") or (f[2] or "").startswith("updates/") for f in files):
        return "update", None, ["refused"]
    return k, p, r


def broken_classify_ignores_others(files):
    k, p, r = R.classify(files[:1])
    return k, p, r


def broken_classify_modified_ok(files):
    return R.classify([(f, "added" if s == "modified" else s, q) for f, s, q in files])


def broken_message_strips(title, body, repo, pr):
    return R.commit_message(title, "\n".join(x for x in (body or "").splitlines() if not x.startswith("#")), repo, pr)


def broken_message_no_close(title, body, repo, pr):
    return R.commit_message(title, body, repo, pr).rsplit("Closes", 1)[0]


def broken_compose_no_cut(r, c, m, refs, team=False):
    saved = R.MAX_ROWS
    try:
        R.MAX_ROWS = 10 ** 9
        return R.compose(r, c, m, refs, team)
    finally:
        R.MAX_ROWS = saved


def publish_failures(fn) -> list[str]:
    """When the application starts without a command: only mergeable, of the team, nothing left for the reviewer."""
    bad, started = [], []
    saved = {n: getattr(R, n) for n in ("pr_info", "post_comment", "set_status", "sh")}
    R.pr_info = lambda repo, pr: {"head": {"sha": "a" * 40}}
    R.post_comment = R.set_status = lambda *a, **k: None
    R.sh = lambda cmd, *a, **k: started.append(cmd) or ""
    try:
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "comment.md").write_text(R.MARKER_REVIEW + "\nx")
            base = {"pr": 1, "head": "a" * 40, "kind": "update", "accepted": True, "team": True, "apply": True}
            for name, change, author, want in [("clean", {}, "x", True), ("points left", {"apply": False}, "x", False),
                                               ("no decision", {"apply": None}, "x", False),
                                               ("refused", {"accepted": False}, "x", False),
                                               ("not of the team", {"team": False}, None, False)]:
                started.clear()
                (Path(tmp) / "robot.json").write_text(json.dumps({**base, **change}))
                with contextlib.redirect_stdout(io.StringIO()):
                    fn(Path(tmp), "o/r", author)
                if bool(started) != want:
                    bad.append(f"{name}: application {'started' if started else 'not started'}")
    finally:
        for n, f in saved.items():
            setattr(R, n, f)
    return bad


def broken_publish_ignores_points(d, repo, author):
    r = json.loads((d / "robot.json").read_text())
    (d / "robot.json").write_text(json.dumps({**r, "apply": True}))
    return R.publish_review(d, repo, author)


def broken_compose_no_notes(r, c, m, refs, team=False):
    return R.compose(r, {**c, "notes": []} if c else c, m, refs, team)


def broken_compose_always_ok(r, c, m, refs, team=False):
    return R.compose({**r, "accepted": True}, c, m, refs, team)


def run() -> list[str]:
    problems = [f"classify: {x}" for x in classify_failures(R.classify)]
    problems += [f"commit_message: {x}" for x in message_failures(R.commit_message)]
    problems += [f"compose: {x}" for x in compose_failures(R.compose)]
    problems += [f"publish_review: {x}" for x in publish_failures(R.publish_review)]
    problems += [f"parse_command: {x}" for x in command_failures(R.parse_command)]
    saved = R.old_releases
    try:                       # no old release: no output at all (an empty line made `gh release view ""` pick the newest)
        R.old_releases = lambda repo, keep, kind="release": []
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            R.main(["old-releases", "--keep", "10"])
        if out.getvalue() != "":
            problems.append(f"old-releases prints {out.getvalue()!r} when there is no old release")
    finally:
        R.old_releases = saved
    e = "0123456789abcdef" * 4
    if R.reviewed_effect(R.status_text(True, e)) != e[:16] or R.reviewed_effect(R.status_text(False, e)) is not None:
        problems.append("the effect is not carried by the status of a mergeable review only")
    if len(R.status_text(True, e)) > 140 or R.reviewed_effect("mergeable") is not None:
        problems.append("status description too long, or an effect read where there is none")
    problems += [f"patch_paths_ok: {x}" for x in paths_failures(R.patch_paths_ok)]
    if R.author_of("someone", 42) != "someone <42+someone@users.noreply.github.com>":
        problems.append("author address")
    for login in ("a <x@y>", "a b", "", "x" * 50, "name>"):
        try:
            R.author_of(login, 1)
            problems.append(f"author {login!r} accepted")
        except R.RobotError:
            pass
    m = R.commit_message("Fixes #12 too", "This closes #3 and fixes owner/repo#4.\nResolved: #5", "cyberium/cmdb", 9)
    if any(k in m for k in ("Fixes #12", "closes #3", "fixes owner/repo#4", "Resolved: #5")) or "Closes cyberium/cmdb#9" not in m:
        problems.append(f"closing keywords not neutralized: {m!r}")
    for name, fn, check in [("classify accepts any file under updates/", broken_classify_any_pending, classify_failures),
                            ("classify ignores the other files", broken_classify_ignores_others, classify_failures),
                            ("classify takes the README of updates/ for an update", broken_classify_readme_is_update, classify_failures),
                            ("classify accepts a modified file", broken_classify_modified_ok, classify_failures),
                            ("message drops lines starting with #", broken_message_strips, message_failures),
                            ("message without closing reference", broken_message_no_close, message_failures),
                            ("comment not shortened", broken_compose_no_cut, compose_failures),
                            ("application started with points left", broken_publish_ignores_points, publish_failures),
                            ("comment without the unusual values", broken_compose_no_notes, compose_failures),
                            ("comment always mergeable", broken_compose_always_ok, compose_failures),
                            ("command accepts any text after /apply", lambda b: (b or "").split()[1] if len((b or "").split()) > 1 and b.strip().startswith("/apply") else None, command_failures),
                            ("paths: only the applied file is checked", lambda ps, a, p: [] if ("A", a) in ps else ["x"], paths_failures)]:
        if not check(fn):
            problems.append(f"counter-proof: the broken version '{name}' passes the expectations")
    return problems


def test_robot():
    assert run() == []


if __name__ == "__main__":
    p = run()
    print("\n".join(p) if p else f"robot: {len(CASES)} pull requests classified as expected, commit message verbatim, "
          "comment within GitHub's limit, /apply bound to a commit, computed change limited to db/data/; 9 broken "
          "versions caught")
    sys.exit(1 if p else 0)
