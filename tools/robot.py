"""The robot of the update pull requests (D66): no model, our code only; the SQL of a pull request is read as data.

    python3 -I tools/robot.py review --pr N --head SHA [--repo OWNER/NAME] [--out out/robot] [--comment]
    python3 -I tools/robot.py post-review --dir DIR [--repo OWNER/NAME]
    python3 -I tools/robot.py apply-compute --pr N --command TEXT [--repo OWNER/NAME] [--out out/robot/apply]
    python3 -I tools/robot.py apply-publish --dir DIR --commenter LOGIN [--repo OWNER/NAME]
    python3 -I tools/robot.py old-releases [--keep 10] [--kind release|prerelease] [--repo OWNER/NAME]

Every workflow that calls it runs the code of main: the pull request is never checked out and none of its code runs.
Its files are listed by the GitHub API; its SQL file is read from its head (`git fetch` of refs/pull/N/head, then
`git show`) and only ever run by tools/updates.py, under its SQLite authorizer, in a job without write access.

review   (workflow robot-review: a pull request opened, updated or edited). An update pull request adds exactly one
         file, updates/pending/<name>.sql, and nothing else; a pull request that touches nothing under updates/ (its
         README, the documentation of the folder, aside) is not an update (kind "code": no review). The file is checked by tools/updates.py check on the base of main, then
         the result is compared by tools/report.py with the latest release and with main. Writes
         <out>/robot.json and <out>/comment.md (read-only job). post-review (write job, never runs that SQL) creates
         or updates the review comment (MARKER_REVIEW) and sets the commit status `cmdb-robot` of the reviewed head
         (success: mergeable; its description holds the first 16 digits of the fingerprint of the effect, the rows
         changed, tools/updates.py effect_sha256), when the pull request is still at that head; --comment does both in
         one process (local use). A maintainer's comment `/review` asks for a new review. Exit 1 when refused.
apply    A maintainer comments `/apply <sha>` (workflow robot-apply), naming the reviewed commit he read: the decision
         is bound to that commit. Two jobs:
         apply-compute  (read-only token): the head of the pull request must be <sha> and carry the status
                  `cmdb-robot` = success; applied on main now, the update must have the reviewed effect (same
                  fingerprint; else `/review` first); the update was never applied (no "Closes <repo>#N" on main); the file is
                  copied into updates/pending/, tools/updates.py apply (check on db/, db/data rewritten, file moved to
                  updates/applied/<NNNN>_<name>.sql), tools/check.py. Writes <out>/result.json and <out>/patch.diff
                  (the change of db/ and updates/), always exit 0: the next job reports.
         apply-publish  (write token, never runs the SQL): the commenter must have write access; main must still be
                  the commit the patch was computed on; the patch may only add the one file of updates/applied/ (equal
                  to the file of the pull request) and change db/data/; tools/check.py on the result; one commit
                  authored by the author of the pull request (login only), message = title + body (closing keywords
                  neutralized) + "Closes <repo>#N", pushed to main; the pull request closed with a comment. Refused or
                  failed: a comment with the reasons, nothing pushed, exit 1.
team     A pull request by a member of the team (author association OWNER, MEMBER or COLLABORATOR, given by the
         event): `review --team` says so in the comment, and `post-review --author LOGIN` starts robot-apply itself
         (workflow_dispatch, the reviewed commit, the author as commenter: publish checks his write access) when the
         update is mergeable and leaves nothing for the reviewer. Other pull requests wait for a maintainer's `/apply <sha>`. After an application, the
         branch of the pull request is deleted when it is in this repository (a fork's branch is its owner's).
old-releases  The tags of the releases (--kind release) or prereleases (--kind prerelease) beyond the newest --keep
         (schema/version.py parse_tag), oldest first: the workflows release and prerelease delete their full bases
         and keep their diffs (D67: full bases of the 10 newest releases and of the 4 newest prereleases).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "schema")]
import version as VER  # noqa: E402

PY = [sys.executable, "-I"]
MARKER_REVIEW = "<!-- cmdb-robot-review -->"
MARKER_APPLY = "<!-- cmdb-robot-apply -->"
STATUS = "cmdb-robot"
NAME = re.compile(r"[a-z0-9]+(?:_[a-z0-9]+)*")          # the rule of tools/updates.py (checked there again)
LOGIN = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})(?:\[bot\])?")
COMMAND = re.compile(r"\s*/apply\s+([0-9a-f]{7,40})\s*(?:\n.*)?", re.S)
CLOSING = re.compile(r"\b(close[sd]?|fix(?:e[sd])?|resolve[sd]?)(\s*:?\s+)(?=[\w.-]*/?[\w.-]*#\d)", re.I)
MAX_SQL = 50 * 1024 * 1024                              # an update larger than this is refused unread
MAX_COMMENT = 65_000                                    # GitHub refuses a comment above 65,536 characters
MAX_ROWS = 60                                           # rows of the table of changes in a comment
BOT = ("github-actions[bot]", "41898282+github-actions[bot]@users.noreply.github.com")
WRITE = {"admin", "maintain", "write"}


class RobotError(RuntimeError):
    """A refusal or a failure, explained in its message (posted on the pull request)."""


# ------------------------------------------------------------------ pure parts (tests/test_robot.py)
UPDATES_DOC = "updates/README.md"      # the documentation of the folder: changed by code pull requests, not an update


def _under_updates(path: str | None) -> bool:
    return bool(path) and path.startswith("updates/") and path != UPDATES_DOC


def classify(files: list[tuple[str, str, str]]) -> tuple[str, str | None, list[str]]:
    """Files of a pull request [(filename, status, previous_filename)] -> (kind, path of the update, reasons).

    kind "code": nothing under updates/ but its README (not an update pull request). kind "update": its path when it
    is well formed, else the reasons of the refusal (an update pull request adds one file, updates/pending/<name>.sql,
    nothing else). Every other file under updates/ (pending, applied, the archives of the versions) makes an update
    pull request, so that a misplaced update or a change of the history is refused, never taken for code."""
    touched = [f for f in files if _under_updates(f[0]) or _under_updates(f[2])]
    if not touched:
        return "code", None, []
    reasons = []
    if len(files) != 1:
        reasons.append(f"an update pull request adds exactly one file, `updates/pending/<name>.sql`, and nothing else; "
                       f"this one changes {len(files)} files: " + ", ".join(f"`{f[0]}`" for f in files[:10])
                       + (" …" if len(files) > 10 else ""))
    path, status, _ = touched[0]
    m = re.fullmatch(r"updates/pending/([^/]+)\.sql", path)
    if not m or not NAME.fullmatch(m.group(1)):
        reasons.append(f"`{path}`: an update is a new file `updates/pending/<lower_snake_case>.sql`")
    if status != "added":
        reasons.append(f"`{path}` is {status}: an update pull request adds a new file (the files of updates/applied/ "
                       "and of the versions are history, never changed)")
    return "update", (path if not reasons else None), reasons


def parse_command(body: str) -> str | None:
    """The commit named by `/apply <sha>` (7 to 40 lower-case hexadecimal digits), or None."""
    m = COMMAND.fullmatch(body or "")
    return m.group(1) if m else None


def commit_message(title: str, body: str | None, repo: str, pr: int) -> str:
    """The message of the commit that applies a pull request: its title, its body (closing keywords neutralized, so
    only this pull request is closed), then the closing reference."""
    subject = " ".join((title or "").split()) or f"Update of pull request #{pr}"
    text = (body or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    subject, text = (CLOSING.sub(lambda m: f"{m.group(1)} (ref.){m.group(2)}", x) for x in (subject, text))
    return subject + "\n\n" + (text + "\n\n" if text else "") + f"Closes {repo}#{pr}\n"


def noreply(login: str, uid: int) -> str:
    return f"{uid}+{login}@users.noreply.github.com"


def author_of(login: str, uid: int) -> str:
    """`login <noreply address>`: the login only (a GitHub login has no space, `<` or `>`), never the profile name."""
    if not LOGIN.fullmatch(login or "") or not isinstance(uid, int):
        raise RobotError(f"unexpected author {login!r}")
    return f"{login} <{noreply(login, uid)}>"


def no_mention(text: str) -> str:
    """Neutralize @mentions in what the robot posts (a zero-width space after each @)."""
    return text.replace("@", "@​")


EXP = (("vanilla", "Vanilla"), ("tbc", "TBC"), ("wotlk", "WotLK"))
WARN_TEXT = {   # what the reviewer has to look at, in plain words (kinds of tools/report.py)
    "large": "Large change ({detail}): the description should give the rule and its evidence.",
    "expansions": "Several expansions change: {detail}. Check that each one is meant.",
    "absent column": "A column that does not exist in an expansion changes: {detail}.",
    "meaning": "A value means something different in each expansion: {detail}.",
    "invalid flag": "A flag bit that does not exist in that expansion: {detail}.",
    "reference": "A reference to something missing in that expansion: {detail}.",
    "no description": "A column without description: {detail}.",
    "schema": "The schema differs: {detail}.",
    "unreadable": "A table cannot be read: {detail}.",
}


def _num(v) -> str:
    if isinstance(v, float):
        return f"{v:.1f}" if v == int(v) else f"{v:g}"
    return "empty" if v is None else str(v)


def _cell(col: dict) -> str:
    """One cell of the table of changes: how many, and how they change."""
    n = col.get("entities", 0)
    if col.get("kind") == "flags":
        parts = [f"+`{b}`" + (f" ×{c:,}" if c != n else "") for b, c in (col.get("bits_set") or {}).items()]
        parts += [f"−`{b}`" + (f" ×{c:,}" if c != n else "") for b, c in (col.get("bits_cleared") or {}).items()]
        return f"{n:,}: " + ", ".join(parts[:4]) + (" …" if len(parts) > 4 else "")
    tr = col.get("transitions") or []
    if len(tr) == 1:
        return f"{n:,}: {_num(tr[0]['old'])} → {_num(tr[0]['new'])}"
    shown = "; ".join(f"{_num(t['old'])} → {_num(t['new'])} ×{t['count']:,}" for t in tr[:3])
    return f"{n:,} ({shown}{' …' if len(tr) > 3 else ''})"


def changes_md(cmp: dict) -> tuple[list[str], list[str]]:
    """(lines of the table of changes, examples) of one comparison of tools/report.py."""
    rows, examples = {}, []
    for t, tab in sorted((cmp.get("tables") or {}).items()):
        for code, x in (tab.get("expansions") or {}).items():
            for c, col in sorted((x.get("columns") or {}).items()):
                rows.setdefault(f"`{t}.{c}`", {})[code] = _cell(col)
                examples += [ch["name"] for ch in (col.get("changes") or [])[:3] if ch.get("name")]
            for kind in ("added", "removed"):
                if x.get(kind):
                    rows.setdefault(f"`{t}` {kind}", {})[code] = f"{len(x[kind]):,}"
                    examples += [e["name"] for e in x[kind][:3] if e.get("name")]
    lines = ["| | " + " | ".join(n for _, n in EXP) + " |", "|---|" + "---|" * len(EXP)]
    items = list(rows.items())
    lines += [f"| {k} | " + " | ".join(v.get(code, "") for code, _ in EXP) + " |" for k, v in items[:MAX_ROWS]]
    if len(items) > MAX_ROWS:
        lines.append(f"| … {len(items) - MAX_ROWS:,} more (in the full report) | | | |")
    seen = []
    for e in examples:
        if e not in seen:
            seen.append(e)
    return (lines if rows else []), seen[:6]


def points(check: dict | None, report: dict | None) -> tuple[list, list]:
    """What a person must look at: the warnings of the comparison with main (tools/report.py), the unusual values
    (tools/content_rules.py)."""
    comps = (report or {}).get("comparisons") or []
    return (comps[-1].get("warnings") or [] if comps else []), (check or {}).get("notes") or []


def applied_alone(r: dict, team: bool, check: dict | None, report: dict | None) -> bool:
    """A mergeable update of the team is applied without a command, unless something is left for the reviewer."""
    return bool(r.get("accepted")) and team and not any(points(check, report))


def compose(r: dict, check: dict | None, report: dict | None, refs: dict, team: bool = False) -> str:
    """The review comment: the verdict, what changes for each server, the checks, what a human must look at, how to
    apply; the details folded. Built from the JSON of tools/report.py (never from internal file names)."""
    ok = r.get("accepted")
    lines = [MARKER_REVIEW, "## " + ("✅ Mergeable" if ok else "❌ Refused"), ""]
    reasons = list(r.get("reasons", [])) + list((check or {}).get("reasons", []))
    if reasons:
        lines += [f"- {x}" for x in reasons] + [""]
    comps = (report or {}).get("comparisons") or []
    main = comps[-1] if comps else None
    if main:
        table, examples = changes_md(main)
        lines += ["### What changes", "", f"As each server reads it, compared with `main` ({refs.get('nightly', '?')}).",
                  ""]
        lines += table or ["Nothing a server reads."]
        if examples:
            lines += ["", "For example: " + ", ".join(examples) + "."]
        lines.append("")
    if check and check.get("checks"):
        failed = [k for k, v in check["checks"].items() if not str(v).startswith("OK")]
        lines += ["**Checks:** " + ("all passed: foreign keys, valid values, the proof that each server reads what the "
                                     "SQL says, the audit of the format." if not failed else
                                     "failed: " + ", ".join(failed) + "."), ""]
    warns, notes = points(check, report)
    if warns or notes:
        lines += ["**For the reviewer:**", ""]
        for w in warns[:10]:
            detail = w.get("text", "").split(": ", 1)[-1]
            if w.get("kind") == "large" and w.get("counts"):
                names = dict(EXP)
                detail = ", ".join(f"{n:,} rows of `{w.get('table')}` in {names.get(c, c)}" for c, n in w["counts"].items())
            lines.append("- " + WARN_TEXT.get(w.get("kind"), "{detail}").format(detail=detail))
        lines += [f"- Unusual value: {x}." for x in notes[:10]]
        if len(notes) > 10:
            lines.append(f"- And {len(notes) - 10} more kinds of unusual values (see the artifacts of the run).")
        lines.append("")
    if applied_alone(r, team, check, report):
        lines += ["The author is a member of the team: the robot applies it now.", ""]
    elif ok:
        if team:
            lines += ["The robot does not apply it by itself: somebody must look at the points above first.", ""]
        lines += ["**To apply it**, a maintainer comments:", "", "```", f"/apply {r['head']}", "```", ""]
    det = [f"- Update `{r['path']}` at commit `{r['head']}`." if r.get("path") else f"- Commit `{r['head']}`."]
    if check and check.get("statements"):
        det.append("- SQL: " + "; ".join(f"{s['op']} `{s['table']}`, {s['rows']:,} rows" for s in check["statements"][:20]))
    if check and check.get("normalized"):
        det.append("- Rows stored after the normalization: " + "; ".join(
            f"`{t}` " + ", ".join(f"{op} {n:,}" for op, n in ops.items()) for t, ops in sorted(check["normalized"].items())))
    main_table = changes_md(main)[0] if main else []
    for c in comps[:-1]:
        t2, _ = changes_md(c)
        det += ["", f"Compared with the {c.get('reference', 'release')}: " + ("the same." if t2 == main_table else "")]
        if t2 != main_table:
            det += [""] + (t2 or ["Nothing a server reads."])
    det += ["", "The full report (every entity) is in the artifacts of the workflow run."]
    lines += ["<details><summary>Details</summary>", ""] + det + ["", "</details>"]
    return no_mention("\n".join(lines))[:MAX_COMMENT]


def patch_paths_ok(paths: list[tuple[str, str]], applied: str, path: str) -> list[str]:
    """Problems of the change made by apply-compute ([(status, path)] of `git diff --name-status --no-renames`): db/data/
    changed, and one file added, `applied` = updates/applied/<NNNN>_<name of `path`>.sql; nothing else."""
    bad = []
    m = re.fullmatch(r"updates/applied/\d{4}_([a-z0-9_]+)\.sql", applied or "")
    if not m or f"updates/pending/{m.group(1)}.sql" != path:
        bad.append(f"{applied!r} is not updates/applied/<NNNN>_<name>.sql of {path}")
    adds = [p for s, p in paths if s == "A" and not p.startswith("db/data/")]
    if adds != [applied]:
        bad.append(f"files added outside db/data/: {adds}, expected only {applied}")
    for s, p in paths:
        if p == applied and s == "A":
            continue
        if not (p.startswith("db/data/") and p.endswith(".sql") and "/" not in p[len("db/data/"):] and s in "MAD"):
            bad.append(f"{s} {p}: outside db/data/")
    return bad


# ------------------------------------------------------------------ GitHub and git
def no_token_env() -> dict:
    """The environment of the processes that run the SQL of a pull request: no GitHub token."""
    return {k: v for k, v in os.environ.items() if k not in ("GH_TOKEN", "GITHUB_TOKEN", "ACTIONS_RUNTIME_TOKEN",
                                                              "ACTIONS_ID_TOKEN_REQUEST_TOKEN")}


def sh(cmd: list[str], what: str, input_text: str | None = None) -> str:
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, input=input_text)
    if p.returncode:
        raise RobotError(f"{what} failed: {(p.stdout + p.stderr).strip()[-2000:]}")
    return p.stdout


def gh_api(path: str, *args: str, data: dict | None = None) -> str:
    cmd = ["gh", "api", path, *args]
    if data is not None:
        cmd += ["--input", "-"]
    return sh(cmd, f"gh api {path}", json.dumps(data) if data is not None else None)


def pr_info(repo: str, pr: int) -> dict:
    return json.loads(gh_api(f"repos/{repo}/pulls/{pr}"))


def pr_files(repo: str, pr: int) -> list[tuple[str, str, str]]:
    out = gh_api(f"repos/{repo}/pulls/{pr}/files", "--paginate", "--jq",
                 '.[] | [.filename, .status, (.previous_filename // "")] | @tsv')
    return [tuple((line.split("\t") + ["", ""])[:3]) for line in out.splitlines() if line.strip()]


def read_head_file(pr: int, head: str, path: str) -> bytes:
    """The file at the head of the pull request, read from git (never checked out); the head must be `head`."""
    ref = f"refs/robot/pr-{pr}"
    # never --depth: it would make the whole clone shallow, and the schema revision rule needs every commit
    sh(["git", "fetch", "--no-tags", "origin", f"+refs/pull/{pr}/head:{ref}"], "git fetch of the head")
    got = sh(["git", "rev-parse", ref], "git rev-parse").strip()
    if got != head:
        raise RobotError(f"the head of the pull request is {got[:10]}, not {head[:10]}: it changed meanwhile")
    size = int(sh(["git", "cat-file", "-s", f"{ref}:{path}"], "git cat-file").strip())
    if size > MAX_SQL:
        raise RobotError(f"`{path}` is {size:,} bytes: above the limit of {MAX_SQL:,}")
    p = subprocess.run(["git", "show", f"{ref}:{path}"], cwd=ROOT, capture_output=True)
    if p.returncode:
        raise RobotError(f"git show {path} failed: {p.stderr.decode(errors='replace')[-500:]}")
    return p.stdout


def post_comment(repo: str, pr: int, marker: str, body: str, update: bool = True) -> None:
    """Create a comment of the robot, or update the last one it wrote with this marker (first line)."""
    body = body if body.startswith(marker + "\n") else marker + "\n" + body
    if update:
        ids = gh_api(f"repos/{repo}/issues/{pr}/comments", "--paginate", "--jq",
                     f'.[] | select(.user.login == "{BOT[0]}") | select(.body | startswith("{marker}\\n")) | .id').split()
        if ids:
            gh_api(f"repos/{repo}/issues/comments/{ids[-1]}", "-X", "PATCH", data={"body": body})
            return
    gh_api(f"repos/{repo}/issues/{pr}/comments", "-X", "POST", data={"body": body})


def set_status(repo: str, sha: str, ok: bool, text: str) -> None:
    gh_api(f"repos/{repo}/statuses/{sha}", "-X", "POST",
           data={"state": "success" if ok else "failure", "context": STATUS, "description": text[:140]})


def status_of(repo: str, sha: str) -> tuple[str | None, str]:
    """(state, description) of the status `cmdb-robot` of a commit, when the robot (github-actions) set it."""
    # the list of statuses, newest first (the combined /status endpoint gives no creator): the robot's newest one
    out = gh_api(f"repos/{repo}/commits/{sha}/statuses", "--jq",
                 f'.[] | select(.context == "{STATUS}") | select(.creator.login == "{BOT[0]}") '
                 '| [.state, .description] | @tsv')
    first = out.splitlines()[0].split("\t", 1) if out.strip() else [None, ""]
    return first[0], (first[1] if len(first) > 1 else "")


EFFECT = re.compile(r"\beffect ([0-9a-f]{16})\b")


def status_text(accepted: bool, effect: str | None) -> str:
    """The description of the commit status: the verdict and the first 16 digits of the effect's fingerprint."""
    return ("mergeable" if accepted else "refused: see the robot's comment") + (
        f"; effect {effect[:16]}" if accepted and effect else "")


def reviewed_effect(description: str) -> str | None:
    m = EFFECT.search(description or "")
    return m.group(1) if m else None


# ------------------------------------------------------------------ bases
def stable_ref() -> tuple[str, str] | None:
    """(tag, name) of the latest human release (D67: the default channel of the cores), or None."""
    import release as REL
    tags = REL.release_tags()
    if not tags:
        return None
    v = max(tags)
    return VER.name(*v, form="tag"), VER.name(*v)


def build_bases(out: Path) -> tuple[Path, Path | None, dict]:
    """The base of main (nightly state) and of the latest release; their names."""
    import db as DB
    import release as REL
    nightly = out / "main.sqlite"
    DB.build(nightly)
    ss, rr, week = VER.read_series()
    refs = {"nightly": VER.name(*VER.channel_parts("nightly", ss, rr, week, REL.applied_count()))}
    stable = None
    st = stable_ref()
    if st:
        tmp = Path(tempfile.mkdtemp(prefix="cmdb-robot-"))
        try:
            stable = out / "stable.sqlite"
            DB.build(stable, db=REL.extract_db(st[0], tmp))
            refs["release"] = st[1]
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    return nightly, stable, refs


# ------------------------------------------------------------------ review
def review(pr: int, head: str, repo: str, out: Path, comment: bool, team: bool = False) -> int:
    out.mkdir(parents=True, exist_ok=True)
    files = pr_files(repo, pr)
    kind, path, reasons = classify(files)
    r = {"pr": pr, "head": head, "kind": kind, "path": path, "accepted": False, "reasons": reasons, "team": team}
    check = report_md = None
    refs: dict = {}
    if kind == "code":
        (out / "robot.json").write_text(json.dumps(r, indent=1))
        if comment:
            publish_review(out, repo)
        print(f"pull request #{pr}: nothing under updates/ (its README aside), not an update: no review")
        return 0
    try:
        if not reasons:
            info = pr_info(repo, pr)
            sql = out / "pending" / Path(path).name
            sql.parent.mkdir(parents=True, exist_ok=True)
            sql.write_bytes(read_head_file(pr, head, path))
            nightly, stable, refs = build_bases(out)
            after, cj = out / "after.sqlite", out / "check.json"
            p = subprocess.run(PY + ["tools/updates.py", "check", str(sql), "--base", str(nightly), "--out-base",
                                     str(after), "--json", str(cj)], cwd=ROOT, capture_output=True, text=True,
                               env=no_token_env())
            print(p.stdout[-3000:], p.stderr[-2000:], sep="\n")
            if not cj.exists():
                raise RobotError(f"tools/updates.py check gave no result: {(p.stdout + p.stderr)[-1500:]}")
            check = json.loads(cj.read_text())
            r["accepted"] = bool(check.get("accepted")) and p.returncode == 0
            r["effect"] = check.get("effect_sha256")
            if r["accepted"]:
                against = (["--against", f"release {refs['release']}={stable}"] if stable else []) + [
                    "--against", f"main {refs['nightly']}={nightly}"]
                sh(PY + ["tools/report.py", *against, str(after), f"--title={info.get('title') or f'#{pr}'}",
                         "--md", str(out / "report.md"), "--json", str(out / "report.json")], "tools/report.py")
                report_md = json.loads((out / "report.json").read_text())
    except (RobotError, SystemExit, json.JSONDecodeError) as ex:     # SystemExit: a tool of release.py stopped
        r["accepted"] = False
        r["reasons"].append(str(ex))
    r["apply"] = applied_alone(r, team, check, report_md)
    body = compose(r, check, report_md, refs, team)
    (out / "comment.md").write_text(body)
    (out / "robot.json").write_text(json.dumps(r, indent=1))
    if comment:
        publish_review(out, repo)
    print(f"pull request #{pr}: {'mergeable' if r['accepted'] else 'refused'}")
    return 0 if r["accepted"] else 1


def publish_review(d: Path, repo: str, author: str | None = None) -> int:
    """Write job of the review: post the comment written by the read-only job and set the commit status, when the
    pull request is still at the reviewed head (a newer push has its own run)."""
    r = json.loads((d / "robot.json").read_text())
    pr, head = int(r["pr"]), str(r["head"])
    if r.get("kind") == "code":          # a former update pull request: its old verdict must not stay
        ids = gh_api(f"repos/{repo}/issues/{pr}/comments", "--paginate", "--jq",
                     f'.[] | select(.user.login == "{BOT[0]}") | select(.body | startswith("{MARKER_REVIEW}\\n")) '
                     '| .id').split()
        if ids:
            post_comment(repo, pr, MARKER_REVIEW, f"No longer an update pull request (nothing under `updates/` at "
                         f"commit `{head}`): no review.")
        return 0
    info = pr_info(repo, pr)
    if info["head"]["sha"] != head:
        print(f"pull request #{pr} moved on from {head[:10]}: a newer run reviews it")
        return 0
    body = (d / "comment.md").read_text()
    post_comment(repo, pr, MARKER_REVIEW, no_mention(body[len(MARKER_REVIEW) + 1:]) if body.startswith(MARKER_REVIEW)
                 else no_mention(body))
    set_status(repo, head, bool(r.get("accepted")), status_text(bool(r.get("accepted")), r.get("effect")))
    if r.get("accepted") and r.get("team") and r.get("apply") is True and author:     # applied without a command
        sh(["gh", "workflow", "run", "robot-apply.yml", "--repo", repo, "--ref", "main", "-f", f"pr={pr}",
            "-f", f"sha={head}", "-f", f"commenter={author}"], "gh workflow run robot-apply.yml")
        print(f"pull request #{pr}: mergeable, by a member of the team: application started")
    return 0


# ------------------------------------------------------------------ apply
def apply_compute(pr: int, command: str, repo: str, out: Path) -> int:
    """Read-only job: everything that runs the SQL of the pull request. Never fails: result.json says why."""
    out.mkdir(parents=True, exist_ok=True)
    res = {"ok": False, "pr": pr, "reason": "", "base": sh(["git", "rev-parse", "HEAD"], "git rev-parse").strip()}
    try:
        sha = parse_command(command)
        if not sha:
            raise RobotError("the command is `/apply <sha>`: the commit reviewed by the robot (7 to 40 hexadecimal "
                             "digits)")
        info = pr_info(repo, pr)
        head = info["head"]["sha"]
        res["head"] = head
        if info.get("state") != "open" or (info.get("base") or {}).get("ref") != "main":
            raise RobotError("the pull request is not open against main")
        if not head.startswith(sha):
            raise RobotError(f"`/apply {sha}` does not name the head of the pull request ({head[:10]}): it changed "
                             "since; read the new review, then comment `/apply` with its commit")
        state, desc = status_of(repo, head)
        if state != "success" or not reviewed_effect(desc):
            raise RobotError(f"commit {head[:10]} has no successful review of the robot (status `{STATUS}`)")
        if sh(["git", "log", "--format=%H", "-F", f"--grep=Closes {repo}#{pr}", "HEAD"], "git log").strip():
            raise RobotError(f"main already holds the commit that closes {repo}#{pr}: never applied twice")
        kind, path, reasons = classify(pr_files(repo, pr))
        if kind != "update" or reasons:
            raise RobotError("; ".join(reasons) or "this pull request is not an update (nothing under updates/ but its README)")
        dest = ROOT / path
        if dest.exists():
            raise RobotError(f"`{path}` already exists on main")
        dest.write_bytes(read_head_file(pr, head, path))
        aj = out / "apply.json"
        p = subprocess.run(PY + ["tools/updates.py", "apply", path, "--json", str(aj)], cwd=ROOT, capture_output=True,
                           text=True, env=no_token_env())
        print(p.stdout[-3000:], p.stderr[-2000:], sep="\n")
        a = json.loads(aj.read_text()) if aj.exists() else {}
        if p.returncode or not a.get("accepted") or not a.get("applied"):
            raise RobotError("tools/updates.py apply refused it: " + "; ".join(
                a.get("reasons") or [(p.stdout + p.stderr).strip()[-1500:]]))
        if (a.get("effect_sha256") or "")[:16] != reviewed_effect(desc):
            raise RobotError("on main now, this update changes other rows, or the same rows differently, than in the "
                             "review you read (main moved meanwhile): comment `/review` for a new review, read it, then "
                             "`/apply` again")
        p = subprocess.run(PY + ["tools/check.py", "-j", "4"], cwd=ROOT, capture_output=True, text=True)
        if p.returncode:
            raise RobotError("tools/check.py failed after the update:\n```\n" + p.stdout[-3000:] + "\n```")
        sh(["git", "add", "-A", "db", "updates"], "git add")
        (out / "patch.diff").write_bytes(subprocess.run(["git", "diff", "--cached", "--binary"], cwd=ROOT,
                                                        capture_output=True, check=True).stdout)
        res.update(ok=True, path=path, applied=a["applied"], sha=sha)
    except (RobotError, SystemExit, json.JSONDecodeError, KeyError) as ex:
        res["reason"] = str(ex) or type(ex).__name__
    (out / "result.json").write_text(json.dumps(res, indent=1))
    print(f"pull request #{pr}: {'computed' if res['ok'] else 'refused: ' + res['reason']}")
    return 0


def apply_publish(d: Path, commenter: str, repo: str, dry_run: bool = False) -> int:
    """Write job: checks the computed change without running any SQL of the pull request, commits it, pushes it.
    dry_run: every check, then stop before the commit (nothing written to GitHub, the change left staged)."""
    res = json.loads((d / "result.json").read_text())
    pr = int(res["pr"])
    pushed = None
    try:
        perm = json.loads(gh_api(f"repos/{repo}/collaborators/{commenter}/permission")).get("permission")
        if perm not in WRITE:
            raise RobotError(f"`/apply` needs write access to {repo}; {commenter} has {perm!r}")
        if not res.get("ok"):
            raise RobotError(res.get("reason") or "the computation failed")
        if sh(["git", "rev-parse", "HEAD"], "git rev-parse").strip() != res["base"]:
            raise RobotError("main moved while the update was computed: comment `/apply` again")
        info = pr_info(repo, pr)
        if info["head"]["sha"] != res["head"] or info.get("state") != "open":
            raise RobotError("the pull request changed while the update was computed")
        sh(["git", "apply", "--index", "--whitespace=nowarn", str(d / "patch.diff")], "git apply of the change")
        paths = [tuple(x.split("\t", 1)) for x in sh(["git", "diff", "--cached", "--name-status", "--no-renames"],
                                                     "git diff").splitlines() if x]
        bad = patch_paths_ok(paths, res["applied"], res["path"])
        if bad:
            raise RobotError("the computed change is not an update: " + "; ".join(bad[:10]))
        if (ROOT / res["applied"]).read_bytes() != read_head_file(pr, res["head"], res["path"]):
            raise RobotError(f"{res['applied']} differs from the file of the pull request")
        p = subprocess.run(PY + ["tools/check.py", "-j", "4"], cwd=ROOT, capture_output=True, text=True)
        if p.returncode:
            raise RobotError("tools/check.py failed on the computed change:\n```\n" + p.stdout[-3000:] + "\n```")
        user = info["user"]
        if dry_run:
            print("dry run: every check passed; would commit as", author_of(user["login"], user["id"]), "with:\n"
                  + commit_message(info.get("title", ""), info.get("body"), repo, pr))
            return 0
        msg = d / "message.txt"
        msg.write_text(commit_message(info.get("title", ""), info.get("body"), repo, pr))
        sh(["git", "-c", f"user.name={BOT[0]}", "-c", f"user.email={BOT[1]}", "commit", "-q", "--cleanup=verbatim",
            "--author", author_of(user["login"], user["id"]), "-F", str(msg)], "git commit")
        sha = sh(["git", "rev-parse", "HEAD"], "git rev-parse").strip()
        sh(["git", "push", "origin", "HEAD:main"], "git push (main moved meanwhile? comment `/apply` again)")
        pushed = sha
    except (RobotError, KeyError, json.JSONDecodeError) as ex:
        if dry_run:
            print(f"dry run: not applied: {ex}")
            return 1
        post_comment(repo, pr, MARKER_APPLY, no_mention(f"**cmdb robot: not applied.**\n\n{ex}"), update=False)
        print(f"pull request #{pr}: not applied: {ex}")
        return 1
    try:
        post_comment(repo, pr, MARKER_APPLY, f"**cmdb robot: applied** in {pushed} as `{res['applied']}`. The nightly "
                     "diffs follow.", update=False)
        if pr_info(repo, pr).get("state") == "open":
            gh_api(f"repos/{repo}/pulls/{pr}", "-X", "PATCH", data={"state": "closed"})
        head_repo = ((info.get("head") or {}).get("repo") or {}).get("full_name")
        branch = (info.get("head") or {}).get("ref")
        if head_repo == repo and branch and branch not in ("main", (info.get("base") or {}).get("ref")):
            gh_api(f"repos/{repo}/git/refs/heads/{branch}", "-X", "DELETE")   # a fork's branch stays its owner's
    except RobotError as ex:            # pushed: never "not applied"; a second /apply is refused (Closes on main)
        print(f"pull request #{pr}: applied in {pushed}, but the comment or the closing failed: {ex}")
    print(f"pull request #{pr}: applied in {pushed}")
    return 0


def old_releases(repo: str, keep: int, kind: str = "release") -> list[str]:
    out = sh(["gh", "release", "list", "--repo", repo, "--limit", "1000", "--json", "tagName", "--jq", ".[].tagName"],
             "gh release list")
    tags = sorted((VER.key(*v), t) for t in out.split()
                  if (v := VER.parse_tag(t)) and (v[2] is None) == (kind == "release"))
    return [t for _, t in tags[:-keep]] if keep > 0 else [t for _, t in tags]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    repo = os.environ.get("GITHUB_REPOSITORY", "cyberium/cmdb")
    s = sub.add_parser("review")
    s.add_argument("--pr", type=int, required=True)
    s.add_argument("--head", required=True, help="the head commit of the event")
    s.add_argument("--repo", default=repo)
    s.add_argument("--out", type=Path, default=ROOT / "out/robot")
    s.add_argument("--comment", action="store_true", help="comment on the pull request and set the commit status")
    s.add_argument("--team", action="store_true", help="the author is a member of the team: applied when mergeable, without point for the reviewer")
    c = sub.add_parser("apply-compute")
    c.add_argument("--pr", type=int, required=True)
    c.add_argument("--command", required=True, help="the body of the comment (`/apply <sha>`)")
    c.add_argument("--repo", default=repo)
    c.add_argument("--out", type=Path, default=ROOT / "out/robot/apply")
    q = sub.add_parser("post-review")
    q.add_argument("--dir", type=Path, required=True)
    q.add_argument("--repo", default=repo)
    q.add_argument("--author", help="the author, a member of the team: start the application when mergeable")
    p = sub.add_parser("apply-publish")
    p.add_argument("--dir", type=Path, required=True)
    p.add_argument("--commenter", required=True)
    p.add_argument("--dry-run", action="store_true", help="every check, nothing committed, pushed or posted")
    p.add_argument("--repo", default=repo)
    o = sub.add_parser("old-releases")
    o.add_argument("--keep", type=int, default=10)
    o.add_argument("--kind", choices=("release", "prerelease"), default="release")
    o.add_argument("--repo", default=repo)
    a = ap.parse_args(argv)
    if a.cmd == "review":
        return review(a.pr, a.head, a.repo, a.out, a.comment, a.team)
    if a.cmd == "post-review":
        return publish_review(a.dir, a.repo, a.author)
    if a.cmd == "apply-compute":
        return apply_compute(a.pr, a.command, a.repo, a.out)
    if a.cmd == "apply-publish":
        return apply_publish(a.dir, a.commenter, a.repo, a.dry_run)
    for tag in old_releases(a.repo, a.keep, a.kind):   # nothing when none: never an empty line
        print(tag)
    return 0


if __name__ == "__main__":
    sys.exit(main())
