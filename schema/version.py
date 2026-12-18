"""Versions of cmdb (D67): `CMDB-SS.RR[-AASS[.NNNN]]`, the only place that spells a state.

    SS    the human release (workflow `release`): + 1 at each release, RR back to 00 (01 when the schema differs from
          the previous release's).
    RR    the schema revision within SS: + 1 by a commit that changes db/schema.sql (tools/db.py schema-revision;
          tools/check.py refuses a schema that differs from the latest published state of the same RR).
    AASS  the week of a series: (ISO year - 2000) * 100 + ISO week, e.g. 2652, 2653, 2701 (always growing). A human
          release opens the series of its week; the Sunday prerelease (workflow `prerelease`) opens a new one when
          updates were applied since the latest anchor (release or prerelease).
    NNNN  the updates applied since the latest anchor (the files of updates/applied/); 0000 = the anchor itself.

Names (name()): a release `CMDB-02.00`, a prerelease `CMDB-02.00-2653`, a nightly `CMDB-02.00-2653.0003`. SS and RR
take 2 digits, AASS and NNNN 4; a width grows if ever needed, never wraps. File names use the same name in lower case
(`cmdb-02.00-2653.0003`). Order (key()): the numbers (SS, RR, AASS, NNNN), a missing part = 0, never a date; a
release CMDB-02.00 opens its series 02.00-AASS (same content) and comes before every nightly of that series.

db/VERSION holds `SS.RR-AASS`: the version and the week of the current series (written by tools/db.py release /
prerelease / schema-revision). `SS.RR` alone (e.g. the `1.0` of the first conversion) is read as a version whose
series is not open yet: no nightly can be named before the first release opens one.
"""
from __future__ import annotations

import datetime
import re
from pathlib import Path

VERSION_FILE = Path(__file__).resolve().parent.parent / "db/VERSION"
PREFIX = "CMDB"
_FILE = re.compile(r"(\d+)\.(\d+)(?:-(\d{4,}))?")
_NAME = re.compile(r"CMDB-(\d{2,})\.(\d{2,})(?:-(\d{4,})(?:\.(\d{4,}))?)?", re.I)
NAME_FORMS = ("text", "tag", "title", "file", "short")


# ------------------------------------------------------------------ db/VERSION

def read_text(value: str, where: str = "version") -> tuple[int, int, int | None]:
    """(SS, RR, AASS or None) of the text of db/VERSION: `SS.RR-AASS`, or `SS.RR` (no series yet; `1.0` included)."""
    m = _FILE.fullmatch(value.strip())
    if not m or int(m.group(1)) < 1:
        raise ValueError(f"{where}: {value!r} is not SS.RR or SS.RR-AASS (SS >= 1)")
    return int(m.group(1)), int(m.group(2)), (int(m.group(3)) if m.group(3) else None)


def read_series(path: Path = VERSION_FILE) -> tuple[int, int, int | None]:
    return read_text(path.read_text(encoding="utf-8"), str(path))


def read(path: Path = VERSION_FILE) -> tuple[int, int]:
    """(SS, RR) of db/VERSION."""
    return read_series(path)[:2]


def text(ss: int, rr: int, week: int | None = None) -> str:
    """The text of db/VERSION: `02.00-2653`, or `02.00` without a series."""
    return f"{ss:02d}.{rr:02d}" + (f"-{week:04d}" if week is not None else "")


def write(ss: int, rr: int, week: int | None = None, path: Path = VERSION_FILE) -> None:
    path.write_text(text(ss, rr, week) + "\n", encoding="utf-8")


def week_of(date: datetime.date) -> int:
    """AASS of a date: (ISO year - 2000) * 100 + ISO week (2026-12-28 -> 2653, 2027-01-04 -> 2701)."""
    year, week, _ = date.isocalendar()
    if year < 2000:
        raise ValueError(f"{date}: before 2000")
    return (year - 2000) * 100 + week


# ------------------------------------------------------------------ names

def name(ss: int, rr: int, week: int | None = None, updates: int | None = None, form: str = "text") -> str:
    """Name of a state: release (week and updates None), prerelease (week), nightly (week and updates).

    form  text   CMDB-02.00, CMDB-02.00-2653, CMDB-02.00-2653.0003   manifests, headers, notes, updates/<name>/
          tag    CMDB-02.00, CMDB-02.00-2653                         git tag and GitHub release of an anchor
          title  CMDB-02.00, CMDB-02.00-2653 (prerelease),           release titles, meta_release.title
                 CMDB-02.00-2653.0003 (nightly)
          file   cmdb-02.00, cmdb-02.00-2653.0003                    first part of the file names of a state
          short  02.00, 02.00-2653.0003                              the origin in the name of a diff file"""
    if form not in NAME_FORMS:
        raise ValueError(f"unknown name form {form!r}")
    if ss < 1 or rr < 0 or (week is not None and week < 0) or (updates is not None and updates < 0):
        raise ValueError(f"no state {ss}.{rr}-{week}.{updates}")
    if updates is not None and week is None:
        raise ValueError(f"a nightly state (updates {updates}) belongs to a series: its week is missing")
    short = f"{ss:02d}.{rr:02d}" + (f"-{week:04d}" if week is not None else "") + (
        f".{updates:04d}" if updates is not None else "")
    if form == "short":
        return short
    if form == "file":
        return f"{PREFIX.lower()}-{short}"
    if form == "tag":
        if updates is not None:
            raise ValueError(f"{PREFIX}-{short}: a nightly state has no tag (the rolling release is `nightly`)")
        return f"{PREFIX}-{short}"
    if form == "title":
        return f"{PREFIX}-{short}" + (" (nightly)" if updates is not None else " (prerelease)" if week is not None
                                      else "")
    return f"{PREFIX}-{short}"


def parse(value: str) -> tuple[int, int, int | None, int | None] | None:
    """(SS, RR, AASS or None, NNNN or None) of a name written by name() (text, tag or file form); None otherwise
    (a name that name() would not write, e.g. CMDB-1.0, is refused)."""
    m = _NAME.fullmatch(value)
    if not m:
        return None
    parts = (int(m.group(1)), int(m.group(2)), int(m.group(3)) if m.group(3) else None,
             int(m.group(4)) if m.group(4) else None)
    if parts[0] < 1 or name(*parts, form="text").upper() != value.upper():
        return None
    return parts


def parse_tag(tag: str) -> tuple[int, int, int | None] | None:
    """(SS, RR, AASS or None) of the tag of an anchor (release or prerelease), None for any other tag."""
    p = parse(tag)
    if not p or p[3] is not None or tag != name(*p[:3], form="tag"):
        return None
    return p[:3]


def key(ss: int, rr: int, week: int | None = None, updates: int | None = None) -> tuple[int, int, int, int]:
    """The order of the states: (SS, RR, AASS, NNNN), a missing part = 0."""
    return ss, rr, week or 0, updates or 0


def channel_parts(channel: str, ss: int, rr: int, week: int | None, updates: int) -> tuple:
    """(SS, RR, AASS, NNNN) as the name of a state of `channel` shows them (meta_release, manifests): a release shows
    SS.RR, a prerelease SS.RR-AASS, a nightly every part (a local build: like a nightly when it has a series or
    updates, otherwise like a release; AASS 0000 when it has updates without a series)."""
    if channel == "release":
        return ss, rr, None, None
    if channel == "prerelease":
        return ss, rr, week, None
    if channel == "dev" and week is None and not updates:
        return ss, rr, None, None
    return ss, rr, week or 0, updates


# ------------------------------------------------------------------ schema changes (D67 point 3)

def schema_changed(local: tuple, target: tuple, changes: list[tuple[int, int]] | None = None) -> bool:
    """Whether the schema changed between two states (keys or (SS, RR, ...) tuples), for the installer.

    changes: the (SS, RR) of the manifest's `schema_changes` (the published states whose schema differs from the state
    before them): the schema changed when one of them lies after local and up to target. Without it, between two
    neighbour states: same SS, it changed when RR differs; new SS, when RR is not 00."""
    a, b = tuple(local[:2]), tuple(target[:2])
    if changes is not None:
        return any(a < tuple(c[:2]) <= b for c in changes)
    if a[0] == b[0]:
        return a[1] != b[1]
    return b[1] != 0
