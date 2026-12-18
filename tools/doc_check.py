"""Checks of the hand-written documentation (docs/): it never depends on the data, only on the schema and the files.

    python3 -I tools/doc_check.py              # every check below; exit 1 on a problem
    python3 -I tools/doc_check.py --index      # table -> page#anchor, as the robot's report links to it

1. Coverage: every table of db/schema.sql has its page (docs/tables/<table>.md) or its section (`## <table>` in a page),
   and every column of the table is named (`column`) in that page or section; a numbered series may be written once
   (`x_1` to `x_4`), and an override table (`<t>_override`) only names its own columns (the others are its base's). The tables of the format (`meta_*`) are
   described in docs/concepts.md, the translation tables (`*_locale`) in docs/tables/translations.md; the archive
   `legacy_locale_text` is only named there.
2. Links: every relative link of docs/, README.md, CONTRIBUTING.md, db/README.md and updates/README.md points to an
   existing file, and to an existing heading when it has an anchor (the pages of the game client files included).
3. Words: the public docs never name the making of the database: no private note number (D12), no rule (R-…), no
   private path, no "Pattern A", no docs/format.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
TABLES = DOCS / "tables"
PUBLIC = [ROOT / "README.md", ROOT / "CONTRIBUTING.md", ROOT / "db/README.md", ROOT / "updates/README.md"]
WORDS = [(re.compile(r"\bD\d{1,2}\b"), "a private note number"), (re.compile(r"\bR-[A-Z][A-Z0-9-]+"), "a rule of the conversion"),
         (re.compile(r"cmangos-review|/mnt/|notes/"), "a private path"), (re.compile(r"Pattern A"), "internal jargon"),
         (re.compile(r"docs/format"), "the old generated docs")]
LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
HEAD = re.compile(r"^(#{1,6})\s+(.*?)\s*$")


def rel(f: Path) -> str:
    """A path relative to the repository when it is in it (a test copy is elsewhere)."""
    try:
        return str(f.relative_to(ROOT))
    except ValueError:
        return str(f)


def slug(heading: str) -> str:
    """The anchor GitHub gives a heading: lower case, punctuation removed (but - and _), spaces -> -."""
    h = re.sub(r"`", "", heading.strip().lower())
    h = re.sub(r"[^\w\- ]", "", h)
    return h.replace(" ", "-")


def schema_tables() -> dict[str, list[str]]:
    """Tables and columns of db/schema.sql (CREATE TABLE ... ( col type, ... ))."""
    text = (ROOT / "db/schema.sql").read_text(encoding="utf-8")
    out = {}
    for m in re.finditer(r"CREATE TABLE (\w+)\s*\((.*?)\n\);", text, re.S):
        cols = []
        for line in m.group(2).split("\n"):
            w = line.strip().split()
            if w and not w[0].upper() in ("PRIMARY", "FOREIGN", "UNIQUE", "CHECK", "CONSTRAINT", "--") and \
                    re.fullmatch(r"\w+", w[0]):
                cols.append(w[0])
        out[m.group(1)] = cols
    return out


def sections(path: Path) -> list[tuple[int, str, str]]:
    """(level, heading text, body) of every heading of a Markdown file (body until the next heading of any level)."""
    lines = path.read_text(encoding="utf-8").split("\n")
    out, cur = [], None
    for line in lines:
        m = HEAD.match(line)
        if m:
            if cur:
                out.append(cur)
            cur = [len(m.group(1)), m.group(2), ""]
        elif cur:
            cur[2] += line + "\n"
    if cur:
        out.append(cur)
    return [tuple(c) for c in out]


def index(tables: dict[str, list[str]] | None = None) -> dict[str, tuple[Path, str, str]]:
    """table -> (page, anchor, text that documents it): a page named after the table (its text until the first
    section of another table), or a `## <table>` section (its text until the next `##` section)."""
    tables = tables if tables is not None else schema_tables()
    out = {}
    for page in sorted(TABLES.glob("*.md")):
        secs = sections(page)
        level2 = [(i, s) for i, s in enumerate(secs) if s[0] == 2]
        for i, (lvl, head, _) in level2:
            name = head.strip("` ")
            if name in tables:
                j = next((k for k, s in level2 if k > i), len(secs))
                out[name] = (page, slug(head), "".join(s[1] + "\n" + s[2] for s in secs[i:j]))
        if page.stem in tables and page.stem not in out:
            stop = next((i for i, s in level2 if s[1].strip("` ") in tables and s[1].strip("` ") != page.stem),
                        len(secs))
            out[page.stem] = (page, "", "".join(s[1] + "\n" + s[2] for s in secs[:stop]))
    tr = TABLES / "translations.md"
    if tr.exists():
        text = tr.read_text(encoding="utf-8")
        for t in tables:
            if (t.endswith("_locale") or t == "legacy_locale_text") and t not in out and f"`{t}`" in text:
                out[t] = (tr, "", text)
    concepts = DOCS / "concepts.md"
    if concepts.exists():
        text = concepts.read_text(encoding="utf-8")
        for t in tables:
            if t.startswith("meta_") and t not in out and f"`{t}`" in text:
                out[t] = (concepts, "tables-of-the-format", text)
    return out


def coverage(tables, idx) -> list[str]:
    bad = []
    for t, cols in sorted(tables.items()):
        if t not in idx:
            bad.append(f"table `{t}` has no page and no section in docs/")
            continue
        if t.startswith("meta_") or t == "legacy_locale_text":
            continue                       # described as a whole in docs/concepts.md / translations.md
        text = idx[t][2]
        base = tables.get(t[:-len("_override")]) if t.endswith("_override") else None
        def named(c: str) -> bool:
            if f"`{c}`" in text:                         # named as code, never a mere word of the prose
                return True
            m = re.fullmatch(r"(\w+?)_?(\d+)", c)      # a numbered series written `x_1` to `x_4`
            return bool(m and re.search(rf"`{re.escape(m.group(1))}_?\d+`", text))
        # an override table repeats the columns of its base: they are documented there
        missing = [c for c in cols if not named(c) and not (base and c in base)]
        if missing:
            bad.append(f"`{t}` ({rel(idx[t][0])}): columns not documented: {', '.join(missing)}")
    return bad


def links() -> list[str]:
    bad = []
    files = sorted(DOCS.rglob("*.md")) + [p for p in PUBLIC if p.exists()]
    anchors = {f.resolve(): {slug(s[1]) for s in sections(f)} for f in files}
    for f in files:
        text = re.sub(r"```.*?```", "", f.read_text(encoding="utf-8"), flags=re.S)
        for target in LINK.findall(text):
            if re.match(r"[a-z]+:", target):
                continue                                   # an URL
            path, _, anchor = target.partition("#")
            dest = (f.parent / path).resolve() if path else f.resolve()
            where = f"{rel(f)}: {target}"
            if not dest.exists():
                bad.append(f"{where}: no such file")
            elif anchor and dest.suffix == ".md" and anchor not in anchors.get(dest, set()):
                bad.append(f"{where}: no such heading")
    return bad


def words() -> list[str]:
    bad = []
    files = sorted(TABLES.glob("*.md")) + sorted((DOCS / "client").glob("*.md")) + \
        [DOCS / "concepts.md", DOCS / "updating.md", DOCS / "README.md"] + PUBLIC
    for f in files:
        if not f.exists():
            continue
        for n, line in enumerate(f.read_text(encoding="utf-8").split("\n"), 1):
            for rx, what in WORDS:
                if rx.search(line):
                    bad.append(f"{rel(f)}:{n}: {what}: {rx.search(line).group(0)!r}")
    return bad


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--index", action="store_true", help="print table -> page#anchor")
    a = ap.parse_args(argv)
    tables = schema_tables()
    idx = index(tables)
    if a.index:
        for t, (p, anc, _) in sorted(idx.items()):
            print(f"{t}\t{p.relative_to(DOCS)}" + (f"#{anc}" if anc else ""))
        return 0
    problems = coverage(tables, idx)
    problems += links() + words()
    for p in problems:
        print("ERROR", p)
    print(("OK" if not problems else "FAIL") + f": {len(tables)} tables, {sum(map(len, tables.values()))} columns "
          "documented; every link resolves")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
