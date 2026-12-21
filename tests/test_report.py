#!/usr/bin/env python3
"""Proof of tools/report.py: the report finds exactly the changes made, by name; a broken report is caught.

    python3 -I tests/test_report.py        # also under pytest (needs out/db.sqlite: tools/db.py build)

On a copy of out/db.sqlite, changes made in plain SQL; the expected result is known by construction, and the names
(entities, flag bits) are read in plain SQL (meta_flag_bit, name columns), never through the report or the registry:
  1. a flag bit cleared for Vanilla only, on 3 creatures (Pattern A: the Vanilla override of `unit_flags`);
  2. a number changed in the base of an item without override: the 3 expansions read it (warning `expansions`);
  3. a gameobject template added for TBC only, and an unreferenced one removed (from every expansion it had);
  4. a versioned row changed for WotLK only (a quest reward item: its row of mask 7 split into 3 + 4);
  5. signals: a WotLK reward now pointing to an item absent from WotLK (`reference`), a Vanilla override setting an
     NPC flag absent from Vanilla (`invalid flag`), a column changed only in an expansion where it has no object
     (`absent column`, never counted as a change), a versioned row split without any change (storage only).
The JSON must list exactly these changes (table, expansion, kind, key, column, old, new), nothing more, with the bit
names and entity names expected, and these warnings; the Markdown must name them and fit its size, a truncation must
say so. Counter-proof: the report made by a broken report (an expansion forgotten, a bit misnamed, a change dropped)
must fail the same verification.
"""
from __future__ import annotations

import json
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import report  # noqa: E402

BASE = ROOT / "out/db.sqlite"
TABLES = ["creature_template", "item_template", "gameobject_template", "quest_reward_item", "game_tele"]


def obit(c, table, col):
    w, b = c.execute("SELECT mask_word, bit_index FROM meta_override_column WHERE table_name = ? AND column_name = ?",
                     (table, col)).fetchone()
    return ("override_mask" if w == 1 else "override_mask_2"), 1 << b


def flag_name(c, table, col, bit):
    return c.execute("SELECT flag_name FROM meta_flag_bit WHERE table_name = ? AND column_name = ? AND bit_index = ?",
                     (table, col, bit)).fetchone()[0]


def unreferenced(c, table, key):
    """(key, expansion_mask) of a named entity of `table` that no foreign key of any table points to."""
    used = set()
    for (t,) in c.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall():
        for fk in c.execute(f'PRAGMA foreign_key_list("{t}")').fetchall():
            if fk[2] == table and fk[4] == key and not t == table + "_override":
                used.update(r[0] for r in c.execute(f'SELECT "{fk[3]}" FROM "{t}"'))
    for e, mask in c.execute(f'SELECT "{key}", expansion_mask FROM "{table}" WHERE length(name) BETWEEN 1 AND 39 '
                             f'ORDER BY expansion_mask = 7 DESC, "{key}"'):
        if e not in used:
            return e, mask
    raise AssertionError(f"no unreferenced {table}")


def inject(path: Path) -> dict:
    """The changes, applied to the copy; returns what the report must find."""
    c = sqlite3.connect(path, isolation_level=None)
    c.execute("PRAGMA foreign_keys = ON")
    c.execute("BEGIN")
    exp = {"changes": set(), "names": {}, "bits": {}, "warnings": [], "storage_only": {}}
    names = dict(c.execute("SELECT entry, name FROM creature_template"))
    # creatures of all three expansions with a Vanilla-only override that overrides none of the columns used here
    cols = {x: obit(c, "creature_template", x) for x in ("unit_flags", "npc_flags", "hover_height")}
    cond = " AND ".join(f"({w} & {b}) = 0" for w, b in cols.values())
    cands = [r for r in c.execute(
        f"SELECT o.entry, t.unit_flags, t.npc_flags FROM creature_template_override o JOIN creature_template t "
        f"USING (entry) WHERE o.expansion_mask = 1 AND t.expansion_mask = 7 AND {cond} AND length(t.name) < 40 "
        f"ORDER BY entry")]                          # the override of mask 1 is the only one Vanilla reads (disjoint)
    absent_v = {b for (b,) in c.execute("SELECT bit_index FROM meta_flag_absence WHERE table_name = 'creature_template' "
                                        "AND column_name = 'unit_flags' AND expansion_bit = 1")}
    # 1. one unit_flags bit (present in Vanilla) cleared for Vanilla on 3 creatures that have it
    bit = next(b for b in range(63) if b not in absent_v and sum(1 for r in cands if r[1] >> b & 1) >= 3)
    w, m = cols["unit_flags"]
    flagged = [r for r in cands if r[1] >> bit & 1][:3]
    for e, uf, _ in flagged:
        c.execute(f"UPDATE creature_template_override SET unit_flags = ?, {w} = {w} | {m} "
                  f"WHERE entry = ? AND expansion_mask = 1", (uf & ~(1 << bit), e))
        exp["changes"].add(("creature_template", "vanilla", "changed", (e,), "unit_flags", uf, uf & ~(1 << bit)))
        exp["names"][("creature_template", (e,))] = f"{names[e]} ({e})"
    exp["bits"][("creature_template", "vanilla", "unit_flags")] = ({}, {flag_name(c, "creature_template", "unit_flags",
                                                                                  bit): 3})
    rest = [r for r in cands if r not in flagged]
    # 5a. an NPC flag absent from Vanilla set in a Vanilla override: a change, and a warning `invalid flag`
    nbit = next(b for (b,) in c.execute("SELECT bit_index FROM meta_flag_absence WHERE table_name = 'creature_template' "
                                        "AND column_name = 'npc_flags' AND expansion_bit = 1 AND absent_policy = "
                                        "'reject' ORDER BY bit_index"))
    e, _, nf = next(r for r in rest if not r[2] >> nbit & 1)
    rest = [r for r in rest if r[0] != e]
    w, m = cols["npc_flags"]
    c.execute(f"UPDATE creature_template_override SET npc_flags = ?, {w} = {w} | {m} WHERE entry = ? AND "
              f"expansion_mask = 1", (nf | 1 << nbit, e))
    exp["changes"].add(("creature_template", "vanilla", "changed", (e,), "npc_flags", nf, nf | 1 << nbit))
    exp["names"][("creature_template", (e,))] = f"{names[e]} ({e})"
    exp["bits"][("creature_template", "vanilla", "npc_flags")] = ({flag_name(c, "creature_template", "npc_flags",
                                                                             nbit): 1}, {})
    exp["warnings"].append(("invalid flag", "creature_template", "vanilla", "npc_flags", 1))
    # 5b. hover_height (no object in Vanilla) overridden for Vanilla: not a change, a warning `absent column`
    e = rest[0][0]
    w, m = cols["hover_height"]
    c.execute(f"UPDATE creature_template_override SET hover_height = 7.5, {w} = {w} | {m} WHERE entry = ? AND "
              f"expansion_mask = 1", (e,))
    exp["warnings"].append(("absent column", "creature_template", "vanilla", "hover_height", 1))
    # 2. the buy price of an item of all three expansions, without override: read by every expansion
    item, price, iname = c.execute("SELECT entry, buy_price, name FROM item_template WHERE expansion_mask = 7 AND "
                                   "length(name) < 40 AND entry NOT IN (SELECT entry FROM item_template_override) "
                                   "ORDER BY entry LIMIT 1").fetchone()
    c.execute("UPDATE item_template SET buy_price = buy_price + 1234 WHERE entry = ?", (item,))
    for code in ("vanilla", "tbc", "wotlk"):
        exp["changes"].add(("item_template", code, "changed", (item,), "buy_price", price, price + 1234))
    exp["names"][("item_template", (item,))] = f"{iname} ({item})"
    exp["warnings"].append(("expansions", None, None, None, None))
    # 3. a gameobject template added for TBC only, an unreferenced one removed
    gcols = [r[1] for r in c.execute("PRAGMA table_info(gameobject_template)")]
    new = c.execute("SELECT max(entry) + 1000 FROM gameobject_template").fetchone()[0]
    # a copy of a TBC-only template: its values are TBC values (valid flags, references present in TBC)
    src = c.execute("SELECT entry FROM gameobject_template WHERE expansion_mask = 2 AND entry NOT IN (SELECT entry FROM "
                    "gameobject_template_override) ORDER BY entry LIMIT 1").fetchone()[0]
    c.execute("INSERT INTO gameobject_template SELECT " + ", ".join(
        str(new) if x == "entry" else "2" if x == "expansion_mask" else "'Report Test Object'" if x == "name" else x
        for x in gcols) + " FROM gameobject_template WHERE entry = ?", (src,))
    exp["changes"].add(("gameobject_template", "tbc", "added", (new,), None, None, None))
    exp["names"][("gameobject_template", (new,))] = f"Report Test Object ({new})"
    gone, gmask = unreferenced(c, "gameobject_template", "entry")
    gname = c.execute("SELECT name FROM gameobject_template WHERE entry = ?", (gone,)).fetchone()[0]
    c.execute("DELETE FROM gameobject_template_override WHERE entry = ?", (gone,))
    c.execute("DELETE FROM gameobject_template WHERE entry = ?", (gone,))
    for code, b in (("vanilla", 1), ("tbc", 2), ("wotlk", 4)):
        if gmask & b:
            exp["changes"].add(("gameobject_template", code, "removed", (gone,), None, None, None))
    exp["names"][("gameobject_template", (gone,))] = f"{gname} ({gone})"
    # 4. a quest reward item changed for WotLK only (row of mask 7 split), to an item of WotLK; 5c. another one to an
    # item absent from WotLK (warning `reference`)
    in_w = [r[0] for r in c.execute("SELECT entry FROM item_template WHERE (expansion_mask & 4) != 0 ORDER BY entry "
                                    "LIMIT 50")]
    not_w = c.execute("SELECT entry FROM item_template WHERE (expansion_mask & 4) = 0 ORDER BY entry").fetchone()[0]
    rows = c.execute("SELECT r.quest_id, r.reward_kind, r.slot, r.item_id, q.title FROM quest_reward_item r JOIN "
                     "quest_template q ON q.entry = r.quest_id WHERE r.expansion_mask = 7 AND length(q.title) < 40 "
                     "ORDER BY r.quest_id, r.reward_kind, r.slot LIMIT 2").fetchall()
    qcols = [r[1] for r in c.execute("PRAGMA table_info(quest_reward_item)")]
    for (q, kind, slot, it, title), target in zip(rows, (next(x for x in in_w if x != rows[0][3]), not_w)):
        c.execute("UPDATE quest_reward_item SET expansion_mask = 3 WHERE quest_id = ? AND reward_kind = ? AND slot = ? "
                  "AND expansion_mask = 7", (q, kind, slot))
        c.execute("INSERT INTO quest_reward_item SELECT " + ", ".join(
            "4" if x == "expansion_mask" else str(target) if x == "item_id" else x for x in qcols)
            + " FROM quest_reward_item WHERE quest_id = ? AND reward_kind = ? AND slot = ? AND expansion_mask = 3",
            (q, kind, slot))
        exp["changes"].add(("quest_reward_item", "wotlk", "changed", (q, kind, slot), "item_id", it, target))
        exp["names"][("quest_reward_item", (q, kind, slot))] = f"{q}, {kind}, {slot} ({title})"
    exp["warnings"].append(("reference", "quest_reward_item", "wotlk", "item_id", 1))
    # 5d. a versioned row split without any change: storage only
    tid = c.execute("SELECT id FROM game_tele WHERE expansion_mask = 7 ORDER BY id LIMIT 1").fetchone()[0]
    tcols = [r[1] for r in c.execute("PRAGMA table_info(game_tele)")]
    c.execute("UPDATE game_tele SET expansion_mask = 3 WHERE id = ? AND expansion_mask = 7", (tid,))
    c.execute("INSERT INTO game_tele SELECT " + ", ".join("4" if x == "expansion_mask" else x for x in tcols)
              + " FROM game_tele WHERE id = ? AND expansion_mask = 3", (tid,))
    exp["storage_only"]["game_tele"] = 1
    assert not c.execute("PRAGMA foreign_key_check").fetchall()
    c.execute("COMMIT")
    c.close()
    return exp


def found(js: dict) -> set:
    """Every change of the JSON report as (table, expansion, kind, key, column, old, new)."""
    out = set()
    comp = js["comparisons"][0]
    for t, res in comp["tables"].items():
        for code, x in res["expansions"].items():
            for col, d in x["columns"].items():
                for ch in d["changes"]:
                    out.add((t, code, "changed", tuple(ch["key"]), col, ch["old"], ch["new"]))
            for kind in ("added", "removed"):
                for ent in x[kind]:
                    out.add((t, code, kind, tuple(ent["key"]), None, None, None))
    return out


def verify(js: dict, exp: dict) -> list[str]:
    problems = []
    got = found(js)
    if got != exp["changes"]:
        problems.append(f"changes: {len(exp['changes'] - got)} missing (e.g. {sorted(exp['changes'] - got, key=str)[:2]})"
                        f", {len(got - exp['changes'])} unexpected (e.g. {sorted(got - exp['changes'], key=str)[:2]})")
    comp = js["comparisons"][0]
    # counts of the summary = the changes
    want = {}
    for t, code, kind, key, *_ in exp["changes"]:
        want.setdefault((t, code, kind), set()).add(key)
    summary = {(t, code, k): n for t, per in comp["summary"].items() for code, d in per.items() for k, n in d.items()
               if n}
    if summary != {k: len(v) for k, v in want.items()}:
        problems.append(f"summary counts {summary} != {({k: len(v) for k, v in want.items()})}")
    # bit names and counts
    for (t, code, col), (bset, bclr) in exp["bits"].items():
        d = comp["tables"].get(t, {}).get("expansions", {}).get(code, {}).get("columns", {}).get(col)
        if d is None or d.get("bits_set") != bset or d.get("bits_cleared") != bclr:
            problems.append(f"{t} {code} {col}: bits set {d and d.get('bits_set')} cleared {d and d.get('bits_cleared')}"
                            f", expected {bset} / {bclr}")
    # entity names, wherever the entity is listed
    seen = {}
    for t, res in comp["tables"].items():
        for x in res["expansions"].values():
            for ent in x["changed"] + x["added"] + x["removed"]:
                seen.setdefault((t, tuple(ent["key"])), set()).add(ent["name"])
            for d in x["columns"].values():
                for ch in d["changes"]:
                    seen.setdefault((t, tuple(ch["key"])), set()).add(ch["name"])
    for k, name in exp["names"].items():
        if seen.get(k) != {name}:
            problems.append(f"name of {k}: {seen.get(k)}, expected {name!r}")
    # warnings
    warns = comp["warnings"]
    for kind, t, code, col, n in exp["warnings"]:
        if kind == "expansions":
            ok = any(w["kind"] == kind and set(w["expansions"]) == {"vanilla", "tbc", "wotlk"} for w in warns)
        else:
            ok = any(w["kind"] == kind and (w.get("table"), w.get("expansion"), w.get("column"), w.get("count")) ==
                     (t, code, col, n) for w in warns)
        if not ok:
            problems.append(f"warning {kind} {t} {code} {col} ×{n} missing: {[w['text'] for w in warns]}")
    extra = [w for w in warns if w["kind"] not in {k for k, *_ in exp["warnings"]}]
    if extra:
        problems.append(f"unexpected warnings: {[w['text'] for w in extra]}")
    for t, n in exp["storage_only"].items():
        if comp["tables"].get(t, {}).get("storage_only") != n or comp["tables"][t]["expansions"]:
            problems.append(f"{t}: storage only {comp['tables'].get(t, {}).get('storage_only')}, expected {n} and no "
                            "change")
    return problems


def check_markdown(js: dict, md: str, exp: dict, copy: Path) -> list[str]:
    problems = []
    if len(md) > report.MAX_CHARS:
        problems.append(f"markdown {len(md)} characters > {report.MAX_CHARS}")
    for (t, code, col), (bset, bclr) in exp["bits"].items():
        for b, n in bclr.items():
            if f"−`{b}` ×{n:,}" not in md:
                problems.append(f"markdown: bit −{b} ×{n} not shown")
        for b, n in bset.items():
            if f"+`{b}` ×{n:,}" not in md:
                problems.append(f"markdown: bit +{b} ×{n} not shown")
    for name in exp["names"].values():
        if report.md_escape(name) not in md:
            problems.append(f"markdown: {name!r} not named")
    _, small = report.build(copy, [("", BASE)], tables=TABLES, max_chars=2500, docs_url="")
    note = small.split("**Truncated**", 1)
    if len(small) > 2500 or len(note) != 2 or not any(f"`{t}`" in note[1] for t in TABLES):
        problems.append(f"truncation: {len(small)} characters, note missing or omitted tables not named")
    try:
        json.dumps(js, default=str)
    except (TypeError, ValueError) as ex:
        problems.append(f"JSON not serializable: {ex}")
    return problems


def mutations(copy: Path, exp: dict) -> list[str]:
    """Broken reports must fail verify()."""
    problems = []
    K = report.Knowledge
    drop = next(k for _, _, kind, k, *_ in sorted(exp["changes"], key=str) if kind == "changed")
    cases = {   # ColumnStat.add(self, know, table, column, key, old, new)
        "an expansion forgotten": (K, "expansions", lambda orig: lambda self: orig(self)[:-1]),
        "a bit misnamed": (K, "flag_names", lambda orig: lambda self, t, c, v: [n + "_x" for n in orig(self, t, c, v)]),
        "a change dropped": (report.ColumnStat, "add",
                             lambda orig: lambda self, *a: None if a[3] == drop else orig(self, *a)),
    }
    for what, (cls, attr, wrap) in cases.items():
        orig = getattr(cls, attr)
        setattr(cls, attr, wrap(orig))
        try:
            js, _ = report.build(copy, [("", BASE)], tables=TABLES, docs_url="")
            if not verify(js, exp):
                problems.append(f"counter-proof: {what} not caught")
        finally:
            setattr(cls, attr, orig)
    return problems


def run() -> list[str]:
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "report.sqlite"
        shutil.copyfile(BASE, copy)
        exp = inject(copy)
        js, md = report.build(copy, [("", BASE)])
        problems = verify(js, exp)
        problems += check_markdown(js, md, exp, copy)
        problems += mutations(copy, exp)
        # a reference of another schema revision whose key column has another name (spell_proc_item_enchant.spell_id
        # was enchant_id before CMDB-01.02): the table is not compared, with a `schema` warning, never a crash
        older, after = Path(tmp) / "older.sqlite", Path(tmp) / "after.sqlite"
        shutil.copyfile(BASE, older)
        shutil.copyfile(BASE, after)
        with sqlite3.connect(older) as c:
            c.execute("ALTER TABLE spell_proc_item_enchant RENAME COLUMN spell_id TO enchant_id")
        with sqlite3.connect(after) as c:
            c.execute("UPDATE spell_proc_item_enchant SET ppm_rate = ppm_rate + 0.5 WHERE rowid = (SELECT min(rowid) FROM spell_proc_item_enchant)")
        try:
            js3, _ = report.build(after, [("release", older)], tables={"spell_proc_item_enchant"})
            ws = [w for w in js3["comparisons"][0]["warnings"] if w["kind"] == "schema" and w.get("table") == "spell_proc_item_enchant"]
            if not ws:
                problems.append("a key column renamed in the reference: no `schema` warning")
        except Exception as ex:                                  # the bug of 2026-12-21 (robot of #10): KeyError
            problems.append(f"a key column renamed in the reference: the report fails ({type(ex).__name__}: {ex})")
        # a reference compared with itself: nothing
        js2, md2 = report.build(BASE, [("stable", BASE)], tables=TABLES)
        if js2["comparisons"][0]["tables"] or "No change read by any core." not in md2:
            problems.append("a base compared with itself reports changes")
        return problems


def test_report():
    assert run() == []


if __name__ == "__main__":
    probs = run()
    print("\n".join(probs) if probs else "report: injected changes found exactly (flag bits by name, numbers, added / "
          "removed and versioned rows, names), warnings raised, storage-only split ignored; broken reports caught")
    sys.exit(1 if probs else 0)
