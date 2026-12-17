"""meta_release (D62, D64): the identity of the base.

The generator writes a local-build row: the version of db/VERSION, channel 'dev', no date, no fingerprint, no commit
(the output stays a function of the sources and the code only); tools/db.py writes the same row when it builds db/,
tools/release.py completes it for a release.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
for p in (ROOT / "tools", ROOT / "schema"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
import version as VER  # noqa: E402


def build(ctx) -> None:
    major, minor = VER.read()
    ctx.out.insert("meta_release", [{
        "release_id": 1, "version_major": major, "version_minor": minor, "channel": "dev", "build_date": None,
        "title": f"cmdb v{VER.text(major, minor)} (local build)", "pending_updates": 0, "content_sha256": None,
        "commit_sha": None}])
