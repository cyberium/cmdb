#!/usr/bin/env python3
"""Proof and counter-proof of the updates (D66): tools/updates.py, the normalization (tools/canonical.py), its
independent proof (tools/update_proof.py) and the anchors of tools/db.py (D67).

    python3 -I tests/test_updates.py        # also under pytest (needs out/db.sqlite: tools/db.py build)

(a) updates that are not canonical but have a meaning are normalized, and each core reads exactly what was asked: an
    override written on the most recent expansion, an override deleted, an override equal to its base, versions or a
    list (header + child rows) made equal by raw SQL, a content of a table with a technical id repeated in another
    expansion;
(b) the view <table>_by_expansion changes one expansion only: Pattern A, versioned, set and technical-id tables, a bulk
    change of flags, a presence removed or added, a value in a column without object ignored with a warning, a row
    added next to a recycled id (stored once per lineage, D49);
(c) a state with no single meaning is refused with its reason: overlapping versions, overlapping overrides, an override
    outside its base, an expansion bit unknown to meta_expansion;
(d) forbidden updates are refused: schema, ATTACH, PRAGMA, transaction, WITH, REPLACE, SELECT, contract table,
    meta_release, the tracking table, two statements on one line, a statement that changes no row, an incomplete
    statement, an empty file, a bad file name, a foreign key, a view of a list versioned as a whole or of a table
    without expansion_mask, a table written through its view and directly; a value the servers refuse (text longer
    than its VARCHAR, real or text in an integer, integer out of range, infinite number, NUL, BLOB, NULL where
    forbidden; directly, through a view, and by the audit); a write in each meta_* table; the functions
    fts3_tokenizer, load_extension and random; a recursive query without end (time limit); a text too big (size
    limit); the result JSON always strict; the statement splitter linear; the base is never changed. Counter-proof:
    the domain check cut (and the audit off), the values the servers refuse are accepted; the audit alone
    (tools/audit.py --invariants [16]) refuses the result;
(e) apply and the anchors on a copy of db/ and updates/, never the real folders: db/data rewritten and canonical,
    content = the checked result, the file moved to applied/0001_<name>.sql; a refused update and a file outside
    pending/ change nothing; anchors (D67): no prerelease before a series is open, without an update, or in the week
    of the open series (a release earlier that week); release --initial keeps SS.RR and opens its week; prerelease
    opens a new series; schema-revision raises RR; a release raises SS, RR 00 with the schema of the previous release
    and 01 otherwise; applied/ archived in updates/<name>/, the numbering continued; layout errors reported;
(f) a normalization broken on purpose (overrides dropped, a mask widened, a value changed, the view ignored, an
    untouched entity or a table without expansion_mask written) is caught by the independent proof alone (audit off);
plus tools/audit.py --invariants: an accepted update audited, an update refused by the audit (a per-expansion
reference broken).
"""
from __future__ import annotations

import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "schema")]
import canonical  # noqa: E402
import update_proof  # noqa: E402
import updates as UP  # noqa: E402
from cmdb_read import CmdbReader  # noqa: E402

BASE = ROOT / "out/db.sqlite"
SCRATCH = ROOT / "out/tmp"          # on disk: each check copies the base twice
REFUSED = object()


def flags_200(op: str) -> str:
    sub = ("SELECT entry FROM creature_template_by_expansion WHERE expansion_code = 'wotlk' AND (unit_flags & 32768) "
           "<> 0 ORDER BY entry LIMIT 200")
    return (f"UPDATE creature_template_by_expansion SET unit_flags = unit_flags {op} WHERE expansion_code = 'wotlk' "
            f"AND entry IN ({sub});")


# name: (SQL, expected effect {(table, expansion initial or None, column or None, change, count)} or a reason, options)
CASES = {
    # (a) not canonical, with a meaning: normalized
    "a_override_on_the_newest_expansion": (
        "INSERT INTO creature_template_override (entry, expansion_mask, override_mask, faction) VALUES (3, 4, 32, 99);",
        {("creature_template", "w", "faction", "changed", 1)},
        {"stored": [("SELECT faction FROM creature_template WHERE entry = 3", [(99,)]),
                    ("SELECT COUNT(*) FROM creature_template_override WHERE entry = 3 AND expansion_mask & 4", [(0,)])]}),
    "a_override_deleted": (
        "DELETE FROM creature_template_override WHERE entry = 3 AND expansion_mask = 2;", "dynamic:t_reads_w:3", {}),
    "a_override_equal_to_its_base": (
        "UPDATE creature_template_override SET faction = (SELECT faction FROM creature_template WHERE entry = 3), "
        "override_mask = override_mask | 32 WHERE entry = 3 AND expansion_mask = 1;",
        set(), {"stored": [("SELECT COUNT(*) FROM creature_template_override WHERE entry = 3 AND override_mask & 32",
                            [(0,)])]}),
    "a_versions_made_equal": (
        "UPDATE creature_template_locale SET name = (SELECT name FROM creature_template_locale WHERE creature_id = 1410 "
        "AND locale = 'ruRU' AND expansion_mask = 2) WHERE creature_id = 1410 AND locale = 'ruRU' AND expansion_mask = 4;",
        {("creature_template_locale", "w", "name", "changed", 1)},
        {"stored": [("SELECT expansion_mask FROM creature_template_locale WHERE creature_id = 1410 AND locale = 'ruRU'",
                     [(6,)])]}),
    "a_list_versions_made_equal": (
        "UPDATE npc_text_option SET broadcast_text_id = 2546 WHERE npc_text_id = 581 AND expansion_mask = 4;",
        {("npc_text_option", "w", "broadcast_text_id", "changed", 1)},
        {"stored": [("SELECT expansion_mask FROM npc_text_version WHERE npc_text_id = 581", [(7,)]),
                    ("SELECT expansion_mask, slot FROM npc_text_option WHERE npc_text_id = 581", [(7, 0)])]}),
    "a_content_repeated_in_other_expansions": (
        "INSERT INTO npc_spellclick_spell SELECT 100000, 3, creature_id, spell_id, quest_start_id, quest_start_active, "
        "quest_end_id, cast_flags, condition_id FROM npc_spellclick_spell WHERE id = 2;",
        {("npc_spellclick_spell", "v", None, "added", 1), ("npc_spellclick_spell", "t", None, "added", 1)},
        {"stored": [("SELECT id, expansion_mask FROM npc_spellclick_spell WHERE id IN (2, 100000)", [(2, 7)])]}),
    # (b) the view changes one expansion
    "b_view_pattern_a": (
        "UPDATE creature_template_by_expansion SET faction = 35 WHERE entry = 3 AND expansion_code = 'tbc';",
        {("creature_template", "t", "faction", "changed", 1)}, {}),
    "b_view_versioned": (
        "UPDATE creature_template_locale_by_expansion SET name = 'Fleischfresser X' WHERE creature_id = 3 "
        "AND locale = 'deDE' AND expansion_code = 'wotlk';",
        {("creature_template_locale", "w", "name", "changed", 1)},
        {"stored": [("SELECT expansion_mask FROM creature_template_locale WHERE creature_id = 3 AND locale = 'deDE' "
                     "ORDER BY 1", [(3,), (4,)])]}),
    "b_view_set": (
        "DELETE FROM creature_quest_by_expansion WHERE creature_id = 196 AND quest_id = 33 AND role = 'end' "
        "AND expansion_code = 'tbc';",
        {("creature_quest", "t", None, "removed", 1)},
        {"stored": [("SELECT expansion_mask FROM creature_quest WHERE creature_id = 196 AND quest_id = 33 "
                     "AND role = 'end'", [(5,)])]}),
    "b_view_technical_id": (
        "UPDATE npc_spellclick_spell_by_expansion SET cast_flags = 0 WHERE creature_id = 24083 "
        "AND expansion_code = 'wotlk';",
        {("npc_spellclick_spell", "w", None, "removed", 1), ("npc_spellclick_spell", "w", None, "added", 1)}, {}),
    "b_view_bulk_flags_one_expansion": (
        flags_200("& ~32768"), {("creature_template", "w", "unit_flags", "changed", 200)}, {}),
    "b_view_presence_removed": (
        "DELETE FROM creature_template_by_expansion WHERE entry = 1410 AND expansion_code = 'vanilla';",
        {("creature_template", "v", None, "removed", 1)},
        {"stored": [("SELECT expansion_mask FROM creature_template WHERE entry = 1410", [(6,)])]}),
    "b_view_presence_added": (
        "dynamic:copy_tbc_row_to_vanilla:25", {("creature_template", "v", None, "added", 1)},
        {"stored": [("SELECT expansion_mask FROM creature_template WHERE entry = 25", [(7,)])]}),
    "b_view_column_without_object_ignored": (
        "UPDATE creature_template_by_expansion SET hover_height = 3.5 WHERE entry = 3 AND expansion_code = 'vanilla';",
        set(), {"warning": "without object"}),
    "b_view_row_next_to_a_recycled_id": (
        "INSERT INTO creature_template_locale_by_expansion SELECT 'vanilla', creature_id, locale, name, subname "
        "FROM creature_template_locale_by_expansion WHERE creature_id = 1410 AND locale = 'deDE' "
        "AND expansion_code = 'tbc';",
        {("creature_template_locale", "v", None, "added", 1)},
        {"stored": [("SELECT expansion_mask FROM creature_template_locale WHERE creature_id = 1410 AND locale = 'deDE' "
                     "ORDER BY 1", [(1,), (6,)])]}),           # lineages 1 and 6 of creature 1410: never one row (D49)
    # (c) no single meaning
    "c_overlapping_versions": (
        "INSERT INTO creature_template_locale (creature_id, locale, expansion_mask, name) VALUES (3, 'deDE', 4, 'X');",
        "overlapping versions", {}),
    "c_overlapping_overrides": (
        "INSERT INTO creature_template_override (entry, expansion_mask, override_mask, faction) VALUES (3, 3, 32, 5);",
        "two overrides", {}),
    "c_override_outside_its_base": (
        "INSERT INTO creature_template_override (entry, expansion_mask, override_mask, faction) "
        "SELECT MIN(entry), 1, 32, 5 FROM creature_template WHERE expansion_mask = 6;",
        "absent from the base mask", {}),
    "c_unknown_expansion_bit": (
        "UPDATE creature_template_locale SET expansion_mask = 15 WHERE creature_id = 3 AND locale = 'deDE';",
        "meta_expansion", {}),
    # (d) forbidden
    "d_schema": ("ALTER TABLE creature_template ADD COLUMN x INTEGER;", "only INSERT, UPDATE and DELETE", {}),
    "d_attach": ("ATTACH DATABASE 'x.sqlite' AS x;", "only INSERT, UPDATE and DELETE", {}),
    "d_pragma": ("PRAGMA foreign_keys = OFF;", "only INSERT, UPDATE and DELETE", {}),
    "d_transaction": ("UPDATE creature_template SET faction = 1 WHERE entry = 3;\nCOMMIT;",
                      "only INSERT, UPDATE and DELETE", {}),
    "d_with": ("WITH x AS (SELECT 3 AS e) UPDATE creature_template SET faction = 1 WHERE entry IN (SELECT e FROM x);",
               "only INSERT, UPDATE and DELETE", {}),
    "d_replace": ("REPLACE INTO reserved_name VALUES ('x', 1);", "only INSERT, UPDATE and DELETE", {}),
    "d_select": ("SELECT * FROM creature_template;", "only INSERT, UPDATE and DELETE", {}),
    "d_two_statements_on_one_line": ("UPDATE creature_template SET faction = 1 WHERE entry = 3; DROP TABLE spell;",
                                     "statement 2: only INSERT, UPDATE and DELETE", {}),
    "d_contract_table": ("UPDATE meta_expansion SET client_build = 5876 WHERE expansion_bit = 1;",
                         "belongs to the schema", {}),
    "d_meta_release": ("UPDATE meta_release SET title = 'x';", "belongs to the schema", {}),
    "d_tracking_table": ("INSERT INTO cmdb_touched VALUES ('main', 'creature_template', '[3]');", "not allowed", {}),
    "d_no_row": ("UPDATE creature_template SET faction = 2 WHERE entry = -1;", "changes no row", {}),
    "d_incomplete": ("UPDATE creature_template SET faction = 2 WHERE entry = 3", "incomplete statement", {}),
    "d_empty": ("-- nothing\n", "no statement", {}),
    "d_bad_file_name": ("UPDATE creature_template SET faction = 2 WHERE entry = 3;", "file name", {"name": "Bad-Name"}),
    "d_foreign_key": ("UPDATE creature_template SET gossip_menu_id = 999999999 WHERE entry = 3;", "FOREIGN KEY", {}),
    "d_view_of_a_list": ("UPDATE npc_text_option_by_expansion SET slot = slot WHERE npc_text_id = 581;", "no view", {}),
    "d_view_of_a_plain_table": ("UPDATE conditions_by_expansion SET comment = 'x' WHERE id = 1;", "no view", {}),
    # (d) values the servers refuse (B1): the domain of each cell (tools/audit.py [16]), checked on the written tables
    "d_text_longer_than_its_varchar": ("UPDATE game_tele SET name = printf('%.*c', 150, 'x') WHERE id = 1 "
                                       "AND expansion_mask = 3;", "game_tele.name (VARCHAR(100) NOT NULL): 1 value(s) "
                                       "outside the domain", {}),
    "d_real_in_an_integer": ("UPDATE creature_template SET min_level = 24.5 WHERE entry = 3;",
                             "creature_template.min_level (INTEGER NOT NULL): 1 value(s) outside the domain", {}),
    "d_integer_out_of_range": ("UPDATE creature_template SET min_level = 4294967296 WHERE entry = 3;",
                               "creature_template.min_level (INTEGER NOT NULL): 1 value(s) outside the domain", {}),
    "d_infinite_number": ("UPDATE creature_template SET scale = 1e999 WHERE entry = 3;",
                          "creature_template.scale (DOUBLE PRECISION NOT NULL): 1 value(s) outside the domain", {}),
    "d_nul_in_a_text": ("UPDATE creature_template SET subname = 'a' || char(0) || 'b' WHERE entry = 3;",
                        "creature_template.subname (TEXT): 1 value(s) outside the domain", {}),
    "d_blob": ("UPDATE creature_template SET subname = x'00ff' WHERE entry = 3;",
               "creature_template.subname (TEXT): 1 value(s) outside the domain", {}),
    "d_text_in_a_number": ("UPDATE creature_template SET faction = 'x' WHERE entry = 3;",
                           "creature_template.faction (INTEGER NOT NULL): 1 value(s) outside the domain", {}),
    "d_null_where_forbidden": ("UPDATE creature_template SET name = NULL WHERE entry = 3;",
                               "NOT NULL constraint failed", {}),
    "d_bad_value_through_the_view": ("UPDATE creature_template_by_expansion SET min_level = 24.5 WHERE entry = 3 "
                                     "AND expansion_code = 'tbc';", "creature_template_by_expansion.min_level "
                                     "(INTEGER NOT NULL): 1 value(s) outside the domain", {}),
    # (d) the meta_* tables, data of the format (B2): never written by an update
    "d_meta_absent_column_then_its_use": (
        "INSERT INTO meta_absent_column VALUES ('creature_template', 'corpse_decay_sec', 1);\n"
        "UPDATE creature_template_by_expansion SET corpse_decay_sec = corpse_decay_sec WHERE entry = 11262 "
        "AND expansion_code = 'vanilla';", "statement 1: not allowed: insert on meta_absent_column (a meta_*", {}),
    "d_meta_recycled_id": ("DELETE FROM meta_recycled_id WHERE table_name = 'creature_template' AND entity_id = 1410;",
                           "delete on meta_recycled_id (a meta_*", {}),
    "d_meta_flag_bit": ("UPDATE meta_flag_bit SET flag_name = 'x' WHERE table_name = 'creature_template' "
                        "AND column_name = 'unit_flags' AND bit_index = 15;", "update on meta_flag_bit (a meta_*", {}),
    "d_meta_flag_legacy": ("DELETE FROM meta_flag_legacy WHERE table_name = 'creature_template' "
                           "AND column_name = 'unit_flags';", "delete on meta_flag_legacy (a meta_*", {}),
    "d_meta_flag_absence": ("DELETE FROM meta_flag_absence WHERE expansion_bit = 1;",
                            "delete on meta_flag_absence (a meta_*", {}),
    "d_meta_id_remap": ("UPDATE meta_id_remap SET target_id = target_id + 1 WHERE source_table = 'conditions';",
                        "update on meta_id_remap (a meta_*", {}),
    "d_meta_go_type_field": ("UPDATE meta_go_type_field SET field_name = 'x' WHERE go_type = 0 AND data_index = 0;",
                             "update on meta_go_type_field (a meta_*", {}),
    "d_meta_override_column": ("UPDATE meta_override_column SET bit_index = bit_index WHERE table_name = 'spell';",
                               "update on meta_override_column (belongs to the schema", {}),
    "d_meta_id_range": ("DELETE FROM meta_id_range;", "delete on meta_id_range (belongs to the schema", {}),
    # (d) the authorizer and the limits
    "d_function_fts3_tokenizer": ("UPDATE creature_template SET subname = hex(fts3_tokenizer('simple')) "
                                  "WHERE entry = 3;", "function fts3_tokenizer()", {}),
    "d_function_load_extension": ("UPDATE creature_template SET subname = load_extension('x') WHERE entry = 3;",
                                  "function load_extension()", {}),
    "d_function_random": ("UPDATE creature_template SET faction = abs(random()) % 100 WHERE entry = 3;",
                          "function random()", {}),
    "d_recursive_query_without_end": (
        "UPDATE creature_template SET faction = (WITH RECURSIVE r(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM r) "
        "SELECT max(x) FROM r) WHERE entry = 3;", "stopped by the time limit", {"time_limit": 2}),
    "d_text_too_big": ("UPDATE creature_template SET subname = replace(printf('%.*c', 200000, 'x'), 'x', "
                       "printf('%.*c', 100, 'y')) WHERE entry = 3;", "string or blob too big", {}),
    "d_view_and_direct": ("UPDATE creature_template_by_expansion SET faction = 35 WHERE entry = 3 "
                          "AND expansion_code = 'tbc';\nUPDATE creature_template SET scale = 2 WHERE entry = 3;",
                          "both through the view and directly", {}),
    # (f) a broken normalization: the independent proof alone (audit off) refuses it
    "f_overrides_dropped": ("UPDATE creature_template_by_expansion SET faction = 35 WHERE entry = 3 "
                            "AND expansion_code = 'tbc';", "independent proof", {"break": "drop_overrides"}),
    "f_mask_widened": ("UPDATE creature_template_locale_by_expansion SET name = 'Fleischfresser X' WHERE creature_id = 3 "
                       "AND locale = 'deDE' AND expansion_code = 'wotlk';", "independent proof", {"break": "widen"}),
    "f_value_changed": ("INSERT INTO creature_template_override (entry, expansion_mask, override_mask, faction) "
                        "VALUES (3, 4, 32, 99);", "independent proof", {"break": "value"}),
    "f_view_ignored": ("UPDATE creature_template_by_expansion SET faction = 35 WHERE entry = 3 "
                       "AND expansion_code = 'tbc';", "independent proof", {"break": "ignore_view"}),
    "f_untouched_entity_written": ("DELETE FROM creature_template_override WHERE entry = 3 AND expansion_mask = 2;",
                                   "independent proof", {"break": "other_entity"}),
    "f_plain_table_written": ("DELETE FROM creature_template_override WHERE entry = 3 AND expansion_mask = 2;",
                              "independent proof", {"break": "plain_table"}),
    # tools/audit.py --invariants
    "g_audited": ("UPDATE creature_template_by_expansion SET faction = 35 WHERE entry = 3 AND expansion_code = 'tbc';",
                  {("creature_template", "t", "faction", "changed", 1)}, {"audit": True}),
    "g_refused_by_the_audit": ("DELETE FROM creature_template_by_expansion WHERE entry = 3 "
                               "AND expansion_code = 'vanilla';", "audit", {"audit": True}),
}


def _break(kind: str) -> None:
    """Patch the normalization of this process (a worker) to make one known mistake."""
    N = canonical.Normalizer
    if kind == "drop_overrides":
        orig = N.canonical

        def canon(self, g, intent):
            out = orig(self, g, intent)
            if g.kind == "A":
                out[g.table + "_override"] = []
            return out
        N.canonical = canon
    elif kind == "widen":
        orig = N.canonical

        def canon(self, g, intent):
            out = orig(self, g, intent)
            for rows in out.values():
                for r in rows:
                    if not r["expansion_mask"] & 1:       # one row covers vanilla too
                        r["expansion_mask"] |= 1
                        return out
            return out
        N.canonical = canon
    elif kind == "value":
        orig = N.canonical

        def canon(self, g, intent):
            out = orig(self, g, intent)
            for r in out.get(g.table, []):
                if "faction" in r:
                    r["faction"] += 1
            return out
        N.canonical = canon
    elif kind == "ignore_view":
        N.intent_view = N.intent_storage
    elif kind in ("other_entity", "plain_table"):
        orig = N.normalize
        sql = ("UPDATE creature_template SET faction = faction + 1 WHERE entry = 6" if kind == "other_entity" else
               "UPDATE conditions SET comment = 'x' WHERE id = (SELECT MIN(id) FROM conditions)")

        def normalize(self, touched, views=frozenset()):
            out = orig(self, touched, views)
            self.conn.execute(sql)
            return out
        N.normalize = normalize


def _expected(spec):
    if not isinstance(spec, str) or not spec.startswith("dynamic:t_reads_w:"):
        return spec
    key = int(spec.rsplit(":", 1)[1])
    with CmdbReader(BASE) as db:
        t, w = (db.rows("creature_template", e, "entry = ?", (key,))[0] for e in ("t", "w"))
        absent = {c for c, b in db.conn.execute("SELECT column_name, expansion_bit FROM meta_absent_column "
                                                "WHERE table_name = 'creature_template' AND expansion_bit = 2")}
    return {("creature_template", "t", c, "changed", 1) for c in t
            if c not in absent and c != "expansion_mask" and not update_proof.same(t[c], w[c])}


def _sql(sql: str) -> str:
    """dynamic:copy_tbc_row_to_vanilla:<entry>: the TBC row of the view copied to Vanilla, every column listed."""
    if not sql.startswith("dynamic:copy_tbc_row_to_vanilla:"):
        return sql
    key = int(sql.rsplit(":", 1)[1])
    with CmdbReader(BASE) as db:
        cols = [c for c in db.columns("creature_template") if c != "expansion_mask"]
    return (f"INSERT INTO creature_template_by_expansion (expansion_code, {', '.join(cols)}) SELECT 'vanilla', "
            f"{', '.join(cols)} FROM creature_template_by_expansion WHERE entry = {key} AND expansion_code = 'tbc';")


def run_case(name: str) -> list[str]:
    tempfile.tempdir = str(SCRATCH)
    sql, want, opt = CASES[name]
    sql = _sql(sql)
    if "break" in opt:
        _break(opt["break"])
    want = _expected(want)
    d = Path(tempfile.mkdtemp())
    try:
        f = d / f"{opt.get('name', 'test_' + name)}.sql"
        f.write_text(sql + "\n", encoding="utf-8")
        out = d / "after.sqlite"
        res = UP.check(f, BASE, out_base=out, audit=opt.get("audit", False), verbose=False,
                       time_limit=opt.get("time_limit", UP.TIME_LIMIT), json_out=d / "result.json")
        json.loads((d / "result.json").read_text(encoding="utf-8"))   # always written, always strict JSON
        if isinstance(want, str):
            if res["accepted"]:
                return [f"{name}: accepted, should be refused ({want})"]
            if not any(want in r for r in res["reasons"]):
                return [f"{name}: refused for another reason than {want!r}: {res['reasons']}"]
            return []
        if not res["accepted"]:
            return [f"{name}: refused: {res['reasons']}"]
        got = {(e["table"], e["expansion"][0] if e["expansion"] else None, e["column"], e["change"], e["count"])
               for e in res["effect"]}
        probs = [] if got == want else [f"{name}: effect {sorted(got, key=str)}, expected {sorted(want, key=str)}"]
        conn = sqlite3.connect(f"file:{out}?mode=ro", uri=True)
        for q, rows in opt.get("stored", []):
            have = conn.execute(q).fetchall()
            if have != rows:
                probs.append(f"{name}: {q} -> {have}, expected {rows}")
        conn.close()
        if opt.get("audit") and "audit --invariants" not in res["checks"]:
            probs.append(f"{name}: not audited")
        if "warning" in opt and not any(opt["warning"] in w for w in res["warnings"]):
            probs.append(f"{name}: no warning {opt['warning']!r}: {res['warnings']}")
        return probs
    finally:
        shutil.rmtree(d, ignore_errors=True)


def run_apply_anchors() -> list[str]:
    """(e) on copies of db/ and updates/ in out/tmp: the real folders are never touched."""
    tempfile.tempdir = str(SCRATCH)
    import db as DBT
    import version as VER
    probs = []
    d = Path(tempfile.mkdtemp())
    try:
        db, root = d / "db", d / "updates"
        shutil.copytree(ROOT / "db", db)
        for sub in ("pending", "applied"):
            (root / sub).mkdir(parents=True)
            (root / sub / ".gitkeep").write_text("")
        (root / "README.md").write_text("x\n")
        version = VER.read(db / "VERSION")
        data = {p.name: p.read_bytes() for p in (db / "data").glob("creature_template*.sql")}
        bad = root / "pending" / "test_refused.sql"
        bad.write_text("UPDATE creature_template SET faction = 2 WHERE entry = -1;\n")
        if UP.apply(bad, root=root, db=db, audit=False, verbose=False, built=BASE)["accepted"]:
            probs.append("apply: an update that changes no row accepted")
        if not bad.exists() or any((root / "applied").glob("*.sql")):
            probs.append("apply: a refused update was moved")
        if {p.name: p.read_bytes() for p in (db / "data").glob("creature_template*.sql")} != data:
            probs.append("apply: a refused update changed db/data")
        bad.unlink()
        outside = d / "test_outside.sql"
        outside.write_text("UPDATE creature_template SET faction = 2 WHERE entry = 3;\n")
        try:
            UP.apply(outside, root=root, db=db, audit=False, verbose=False, built=BASE)
            probs.append("apply: a file outside updates/pending/ accepted")
        except UP.UpdateError:
            pass
        good = root / "pending" / "test_faction.sql"
        good.write_text("UPDATE creature_template_by_expansion SET faction = 35 WHERE entry = 3 "
                        "AND expansion_code = 'tbc';\n")
        expected = d / "expected.sqlite"
        if not UP.check(good, BASE, out_base=expected, audit=False, verbose=False)["accepted"]:
            probs.append("check of the update to apply refused")
        res = UP.apply(good, root=root, db=db, audit=False, verbose=False, built=BASE)
        moved = root / "applied" / "0001_test_faction.sql"
        if not res["accepted"] or good.exists() or not moved.is_file():
            probs.append(f"apply: accepted {res['accepted']}, file moved {moved.is_file()} ({res['reasons']})")
        eff = {(e["table"], e["expansion"], e["column"], e["count"]) for e in update_proof.effect(BASE, expected)}
        if eff != {("creature_template", "tbc", "faction", 1)}:
            probs.append(f"apply: the checked result differs from db/ by {sorted(eff, key=str)}")
        ref = d / "ref"                                   # db/ of the checked result, written canonically
        shutil.copytree(ROOT / "db", ref)
        DBT.dump(expected, ref)
        diff = [p.name for p in sorted((ref / "data").glob("*.sql")) if p.read_bytes() != (db / "data" / p.name).read_bytes()]
        changed = [p.name for p in sorted((ref / "data").glob("*.sql")) if p.read_bytes() != (ROOT / "db/data" / p.name).read_bytes()]
        if diff or sorted(p.name for p in (db / "data").glob("*.sql")) != sorted(p.name for p in (ref / "data").glob("*.sql")):
            probs.append(f"apply: db/data differs from the checked result written canonically: {diff[:3]}")
        if changed != ["creature_template_override.sql"]:
            probs.append(f"apply: data files changed {changed}, expected creature_template_override.sql only")
        if [p.name for p in UP.applied(root)] != ["0001_test_faction.sql"] or UP.layout_problems(root):
            probs.append(f"apply: applied {UP.applied(root)}, layout {UP.layout_problems(root)}")
        # anchors (D67): tools/db.py release / prerelease / schema-revision on the copies
        import datetime
        day = datetime.date.fromisoformat
        try:
            DBT.prerelease(db=db, updates=root, date=day("2026-12-20"))
            probs.append("prerelease: made before any series is open")
        except ValueError:
            pass
        first = DBT.release(db=db, updates=root, date=day("2026-12-18"), initial=True)
        if first != VER.name(*version) or VER.read_series(db / "VERSION") != (*version, 2651) or UP.applied(root) or \
                not (root / first / "0001_test_faction.sql").is_file():
            probs.append(f"release --initial: {first}, {VER.read_series(db / 'VERSION')}, applied {UP.applied(root)}")
        if UP.next_number(root) != 2 or UP.layout_problems(root):
            probs.append(f"release: next number {UP.next_number(root)}, layout {UP.layout_problems(root)}")
        try:
            DBT.prerelease(db=db, updates=root, date=day("2026-12-27"), changed=False)
            probs.append("prerelease: made without an update applied since the anchor")
        except ValueError:
            pass
        (root / "applied" / "0002_second.sql").write_text("x")
        try:
            DBT.prerelease(db=db, updates=root, date=day("2026-12-20"))
            probs.append("prerelease: made in the week of the series the release opened")
        except ValueError:
            pass
        pre = DBT.prerelease(db=db, updates=root, date=day("2026-12-27"))
        if pre != VER.name(version[0], version[1], 2652) or not (root / pre / "0002_second.sql").is_file() or \
                UP.applied(root) or VER.read_series(db / "VERSION") != (*version, 2652):
            probs.append(f"prerelease: {pre}, {VER.read_series(db / 'VERSION')}")
        if DBT.schema_revision(db=db) != VER.text(version[0], version[1] + 1, 2652):
            probs.append(f"schema-revision: {VER.read_series(db / 'VERSION')}")
        schema = (db / "schema.sql").read_text(encoding="utf-8")
        same = DBT.release(db=db, updates=root, date=day("2027-01-04"), previous_schema=schema)
        if same != VER.name(version[0] + 1, 0) or VER.read_series(db / "VERSION") != (version[0] + 1, 0, 2701):
            probs.append(f"release with the schema of the previous release: {same}")
        other = DBT.release(db=db, updates=root, date=day("2027-01-05"), previous_schema=schema + "-- changed\n")
        if other != VER.name(version[0] + 2, 1):
            probs.append(f"release with another schema than the previous release: {other}")
        (root / "applied" / "0003_third.sql").write_text("x")
        try:
            DBT.prerelease(db=db, updates=root, date=day("2027-01-10"))
            probs.append("prerelease: made on the Sunday of the week a release opened")
        except ValueError:
            pass
        if DBT.prerelease(db=db, updates=root, date=day("2027-01-17")) != VER.name(version[0] + 2, 1, 2702) or \
                UP.next_number(root) != 4 or UP.layout_problems(root):
            probs.append(f"prerelease after a release: {VER.read_series(db / 'VERSION')}, {UP.layout_problems(root)}")
        # D70: a change of db/ without update file (a schema revision, data changed by hand) makes a prerelease too
        try:
            DBT.prerelease(db=db, updates=root, date=day("2027-01-24"), changed=False)
            probs.append("prerelease: made though db/ did not change since the anchor")
        except ValueError:
            pass
        by_hand = DBT.prerelease(db=db, updates=root, date=day("2027-01-24"), changed=True)
        if by_hand != VER.name(version[0] + 2, 1, 2703) or (root / by_hand).exists() or \
                VER.read_series(db / "VERSION") != (version[0] + 2, 1, 2703) or UP.layout_problems(root):
            probs.append(f"prerelease after a change of db/ without update: {by_hand}, {VER.read_series(db / 'VERSION')}")
        # layout errors
        (root / "stray.sql").write_text("x")
        (root / "applied" / "0001_again.sql").write_text("x")
        (root / "pending" / "Bad Name.sql").write_text("x")
        lay = UP.layout_problems(root)
        for needle in ("updates/stray.sql", "0001 twice", "Bad Name.sql"):
            if not any(needle in x for x in lay):
                probs.append(f"layout error not reported: {needle} ({lay})")
    finally:
        shutil.rmtree(d, ignore_errors=True)
    return probs


DOMAIN_CASES = [n for n, (_, want, opt) in CASES.items() if isinstance(want, str) and "outside the domain" in want
                and not opt]


def run_domain_cut() -> list[str]:
    """Counter-proof of the domain check: cut in this process (and the audit off), the values the servers refuse are
    accepted, so the refusal tests above depend on it (the content rules off too); the audit alone (its own [16]) still refuses the result."""
    tempfile.tempdir = str(SCRATCH)
    import audit
    audit.domain_condition = lambda typ, name, notnull: "0"            # never outside the domain
    probs = []
    d = Path(tempfile.mkdtemp())
    try:
        for name in DOMAIN_CASES:
            f = d / f"test_{name}.sql"
            f.write_text(CASES[name][0] + "\n", encoding="utf-8")
            out = d / f"{name}.sqlite"
            res = UP.check(f, BASE, out_base=out, audit=False, rules=False, verbose=False, json_out=d / "r.json")
            json.loads((d / "r.json").read_text(encoding="utf-8"))
            if not res["accepted"]:
                probs.append(f"domain check cut: {name} still refused ({res['reasons']}): the test does not prove the "
                             "domain check")
                continue
            if name == DOMAIN_CASES[0]:
                r = subprocess.run([sys.executable, "-I", str(ROOT / "tools/audit.py"), "--invariants", str(out)],
                                   capture_output=True, text=True)
                m = re.search(r"^\[16\] cells outside the domain of their column[^:]*: (\d+)", r.stdout, re.M)
                if r.returncode == 0 or not m or int(m.group(1)) < 1:
                    probs.append(f"audit --invariants does not refuse a cell outside its domain: {r.stdout[-400:]}")
            out.unlink()
    finally:
        shutil.rmtree(d, ignore_errors=True)
    return probs


def run_split() -> list[str]:
    """split_statements: linear (a `;` inside a string, an identifier or a comment never ends a statement)."""
    probs = []
    got = UP.split_statements("-- c;\nUPDATE a SET b = ';' WHERE c = 1; DELETE FROM \"x;y\";\n/* ; */ UPDATE "
                              "[a;b] SET c = 1; -- end;\n")
    if got != ["UPDATE a SET b = ';' WHERE c = 1;", 'DELETE FROM "x;y";', "UPDATE [a;b] SET c = 1;"]:
        probs.append(f"split_statements: {got}")
    for bad in ("UPDATE a SET b = 1", "UPDATE a SET b = 'x;", "UPDATE a SET b = 1; /* x;"):
        try:
            UP.split_statements(bad)
            probs.append(f"split_statements: no error on {bad!r}")
        except UP.UpdateError:
            pass
    for n in (50_000, 400_000):
        text = "UPDATE t SET a = '" + ";" * n + "' WHERE b = 1;\n" + "DELETE FROM t WHERE a = ';';\n" * (n // 100)
        t0 = time.monotonic()
        got = UP.split_statements(text)
        dt = time.monotonic() - t0
        if len(got) != 1 + n // 100 or dt > 1.5:
            probs.append(f"split_statements: {n} `;` in a string, {len(got)} statements in {dt:.2f} s (linear: < 1.5 s)")
    return probs


def _work(job: str) -> list[str]:
    return {"(e) apply and anchors": run_apply_anchors, "domain check cut": run_domain_cut,
            "statement splitter": run_split}.get(job, lambda: run_case(job))()


def run(jobs: int = 6) -> list[str]:
    if not BASE.exists():
        return [f"{BASE} missing: python3 -I tools/db.py build"]
    SCRATCH.mkdir(parents=True, exist_ok=True)
    stamp = (BASE.stat().st_size, BASE.stat().st_mtime_ns)
    work = ["(e) apply and anchors", "domain check cut", "statement splitter"] + list(CASES)
    probs = []
    with ProcessPoolExecutor(max_workers=jobs, max_tasks_per_child=1) as ex:    # a fresh process per case: the
        # broken normalizations (f) never leak into another case
        for p in ex.map(_work, work):
            probs += p
    if (BASE.stat().st_size, BASE.stat().st_mtime_ns) != stamp:
        probs.append(f"{BASE} changed by the tests")
    return probs


def test_updates():
    assert run() == []


if __name__ == "__main__":
    probs = run(int(os.environ.get("CMDB_JOBS", "6")))
    print("\n".join(probs) if probs else f"updates: {len(CASES)} cases + apply and anchors: normalized updates read as "
          "asked, views change one expansion, ambiguous and forbidden updates refused, broken normalizations caught "
          "by the independent proof")
    sys.exit(1 if probs else 0)
