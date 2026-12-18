"""Counter-proof of tools/doc_check.py: on a copy of docs/, a column removed from its page, a broken link and a word of
the conversion are each caught; the clean copy passes.

    python3 -I tests/test_doc_check.py          (also under pytest)
"""
from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools")]
import doc_check as DC  # noqa: E402


OUTSIDE = ["README.md", "CONTRIBUTING.md", "db/README.md", "updates/README.md", "LICENSE"]


def copy_docs(dest_root: Path) -> Path:
    """docs/ and the files outside it that docs/ links to, in a throw-away root."""
    shutil.copytree(DC.DOCS, dest_root / "docs")
    for f in OUTSIDE:
        (dest_root / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / f, dest_root / f)
    return dest_root / "docs"


def problems(docs: Path) -> list[str]:
    saved = DC.DOCS, DC.TABLES, DC.PUBLIC
    try:
        DC.DOCS, DC.TABLES, DC.PUBLIC = docs, docs / "tables", []
        tables = DC.schema_tables()
        return DC.coverage(tables, DC.index(tables)) + DC.links() + DC.words()
    finally:
        DC.DOCS, DC.TABLES, DC.PUBLIC = saved


def run() -> list[str]:
    out = []
    with tempfile.TemporaryDirectory() as tmp:
        clean = copy_docs(Path(tmp) / "clean")
        if problems(clean):
            out.append(f"the clean copy fails: {problems(clean)[:3]}")
        for name, edit, expect in [
            ("a column removed", ("tables/creature_template.md", "| `scale` | real |", "| `scale_x` | real |"),
             "columns not documented: scale"),
            ("a broken link", ("tables/creature_template.md", "(../client/CreatureFamily.md)", "(../client/Nope.md)"),
             "no such file"),
            ("a broken anchor", ("concepts.md", "(FLAGS.md)", "(FLAGS.md#no-such-heading)"), "no such heading"),
            ("a private note number", ("concepts.md", "## Expansions", "## Expansions (D12)"), "private note number"),
            ("a rule of the conversion", ("tables/creature.md", "\n", "\nSee R-ADDON0.\n"), "rule of the conversion"),
        ]:
            work = copy_docs(Path(tmp) / name.replace(" ", "_"))
            f = work / edit[0]
            text = f.read_text(encoding="utf-8")
            if edit[1] not in text:
                out.append(f"{name}: the test cannot find {edit[1]!r} in {edit[0]}")
                continue
            f.write_text(text.replace(edit[1], edit[2], 1), encoding="utf-8")
            got = problems(work)
            if not any(expect in p for p in got):
                out.append(f"counter-proof: {name} is not caught ({got[:2]})")
    return out


def test_doc_check():
    assert run() == []


if __name__ == "__main__":
    p = run()
    print("\n".join(p) if p else "doc_check: clean docs pass; a removed column, a broken link or anchor, a private note "
          "number and a conversion rule are each caught")
    sys.exit(1 if p else 0)
