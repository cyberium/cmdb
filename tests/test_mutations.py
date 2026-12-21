#!/usr/bin/env python3
"""Mutation suite (D33, D51): the 24 errors injected by the V2 red-team review, of other kinds than
the counter-proofs of tests/test_value_check.py, made permanent. Each one must be caught by a control: tools/audit.py
(run as a program on the mutated copy), the reference reader tools/cmdb_read.py (a loader refuses the base) or
tools/value_check.py (its specs, in process). Nothing of the generator is imported: the controls are what is tested.

    python3 -I tests/test_mutations.py [base]        # default out/cmdb.sqlite; copies in a temporary directory (~2 min)
    pytest tests/test_mutations.py                    # same (CMDB_DB to change the base)

Two copies of the base: copy A holds the value-level errors, copy B the structural ones that make the reader refuse
whole tables (unknown expansion bit, override bit without column), so that one refusal never hides another error.
Targets are chosen by query where the review's key may move with the data; the review's tag is kept in each name
(T1..T13 of the review's table, the others are the errors it found detected).
"""
from __future__ import annotations

import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import value_check as V  # noqa: E402
from cmdb_read import CmdbReader, CmdbReadError  # noqa: E402

SPECS = ("texts", "conditions", "vendors", "simple", "override_scope", "recycled", "spell", "equipment", "cls_override",
         "gossip_menu", "merged_pairs", "translations")


def one(c, q, params=()):
    r = c.execute(q, params).fetchone()
    if r is None:
        raise RuntimeError(f"no candidate row for: {q}")
    return r


def copy_row(c, table, where, params, **changes):
    cols = [r[1] for r in c.execute(f'PRAGMA table_info("{table}")')]
    row = dict(zip(cols, one(c, f'SELECT * FROM "{table}" WHERE {where}', params)))
    row.update(changes)
    c.execute(f'INSERT INTO "{table}" ({", ".join(cols)}) VALUES ({", ".join("?" * len(cols))})', [row[k] for k in cols])


# A detector: ("audit", section, text) = a line of tools/audit.py starting with [section] contains text;
# ("value", table, kind prefix, key text) = an error of value_check; ("reader", table, exp) = CmdbReader refuses.

def inject_a(c) -> list[tuple[str, list]]:
    out = []
    # T1: npc_text option -> another Blizzard broadcast_text of identical content (smallest id is the rule, D46)
    nid, slot, m, bid, other = one(c, """
        SELECT o.npc_text_id, o.slot, o.expansion_mask, o.broadcast_text_id, w.broadcast_text_id
          FROM npc_text_option o
          JOIN broadcast_text_version v ON v.broadcast_text_id = o.broadcast_text_id AND (v.expansion_mask & o.expansion_mask) <> 0
          JOIN broadcast_text_version w ON w.broadcast_text_id > v.broadcast_text_id AND w.broadcast_text_id < 1000000
               AND (w.expansion_mask & o.expansion_mask) = o.expansion_mask
               AND w.text_male IS v.text_male AND w.text_female IS v.text_female AND w.language_id = v.language_id
               AND w.emote_id_1 = v.emote_id_1 AND w.emote_id_2 = v.emote_id_2 AND w.emote_id_3 = v.emote_id_3
               AND w.emote_delay_1 = v.emote_delay_1 AND w.emote_delay_2 = v.emote_delay_2 AND w.emote_delay_3 = v.emote_delay_3
         WHERE o.npc_text_id = 10884 AND o.slot = 0 ORDER BY o.expansion_mask LIMIT 1""")
    c.execute("UPDATE npc_text_option SET broadcast_text_id = ? WHERE npc_text_id = ? AND slot = ? AND expansion_mask = ?",
              (other, nid, slot, m))
    out.append((f"T1 option -> other identical Blizzard text ({bid} -> {other})",
                [("value", "npc_text_option", "broadcast_text differs from the choice of D46", f"npc_text {nid} slot {slot}")]))
    # T2: w-only option of a Blizzard text present in w -> a new synthetic copy of the same content
    nid, slot, bid = one(c, """SELECT o.npc_text_id, o.slot, o.broadcast_text_id FROM npc_text_option o
        JOIN broadcast_text_version v ON v.broadcast_text_id = o.broadcast_text_id AND v.expansion_mask = 4
        WHERE o.expansion_mask = 4 AND o.broadcast_text_id < 1000000 ORDER BY 1, 2 LIMIT 1""")
    syn = 1999990
    c.execute("INSERT INTO broadcast_text (id) VALUES (?)", (syn,))
    copy_row(c, "broadcast_text_version", "broadcast_text_id = ? AND expansion_mask = 4", (bid,), broadcast_text_id=syn,
             chat_type=0, player_condition_id=0, emotes_id=0, flags=0, sound_id_1=0, sound_id_2=0)
    c.execute("UPDATE npc_text_option SET broadcast_text_id = ? WHERE npc_text_id = ? AND slot = ? AND expansion_mask = 4", (syn, nid, slot))
    out.append(("T2 Blizzard text replaced by a synthetic copy",
                [("value", "npc_text_option", "broadcast_text differs from the choice of D46 (R-BTEXT)", f"npc_text {nid} slot {slot}")]))
    # C: child of an AND condition pointed at another tuple
    c.execute("UPDATE conditions SET value_1 = 3 WHERE id = 1480")
    out.append(("C AND child -> another tuple", [("value", "conditions", "", "1480")]))
    # D: two vendor slots swapped
    c.execute("UPDATE vendor_list_item SET slot = CASE item_id WHEN 2880 THEN 1 ELSE 3 END "
              "WHERE vendor_list_id = 116 AND item_id IN (2880, 2901) AND expansion_mask = 7")
    out.append(("D two vendor slots swapped", [("value", "vendor_list_item", "value differs: slot", "116")]))
    # E: masks of the two versions of page_text 292 swapped
    c.execute("UPDATE page_text_version SET expansion_mask = 200 WHERE page_text_id = 292 AND expansion_mask = 1")
    c.execute("UPDATE page_text_version SET expansion_mask = 1 WHERE page_text_id = 292 AND expansion_mask = 6")
    c.execute("UPDATE page_text_version SET expansion_mask = 6 WHERE page_text_id = 292 AND expansion_mask = 200")
    out.append(("E masks of two versions swapped", [("value", "page_text_version", "value differs", "292")]))
    # F: vanilla override sets hover_height (column without object in 1.12, D24)
    (bit,) = one(c, "SELECT bit_value FROM meta_override_column WHERE table_name = 'creature_template' AND column_name = 'hover_height'")
    (e_f,) = one(c, "SELECT entry FROM creature_template_override WHERE expansion_mask = 1 ORDER BY entry LIMIT 1")
    c.execute("UPDATE creature_template_override SET override_mask = override_mask | ?, hover_height = 5.0 WHERE entry = ? AND expansion_mask = 1",
              (bit, e_f))
    out.append(("F hover_height overridden for vanilla (D24)",
                [("value", "creature_template_override", "column overridden for expansions that do not have it", f"entry {e_f} mask 1"),
                 ("audit", "12", "hover_height")]))
    # T5: lineages of creature 29 renumbered and label wrong
    c.execute("UPDATE meta_recycled_id SET lineage = lineage + 10, label = 'Wrong label' WHERE table_name = 'creature_template' AND entity_id = 29")
    c.execute("UPDATE meta_recycled_id SET lineage = 13 - lineage WHERE table_name = 'creature_template' AND entity_id = 29")
    out.append(("T5 recycled lineages renumbered, label wrong", [("value", "meta_recycled_id", "lineage number or label differs", "creature_template 29")]))
    # T6: synthetic broadcast_text 1000000: chat type and sound invented
    c.execute("UPDATE broadcast_text_version SET chat_type = 1, sound_id_1 = 1234 WHERE broadcast_text_id = 1000000")
    out.append(("T6 synthetic text attributes invented", [("value", "broadcast_text_version", "value differs: chat_type", "id 1000000")]))
    # O: spell 100: effect index 2 moved to the hole 1 (D20: never compacted)
    (m,) = one(c, "SELECT expansion_mask FROM spell_effect WHERE spell_id = 100 GROUP BY expansion_mask HAVING group_concat(effect_index) = '0,2'")
    c.execute("UPDATE spell_effect SET effect_index = 1 WHERE spell_id = 100 AND effect_index = 2 AND expansion_mask = ?", (m,))
    out.append(("O spell effect moved into a hole", [("audit", "2", "spell_effect"), ("value", "spell", "unreadable", "'spell_id': 100"),
                                                     ("value", "spell_effect", "", "100")]))
    # T7: meta_flag_legacy: legacy bits 1 <-> 2 of item_flags swapped in wotlk
    c.execute("UPDATE meta_flag_legacy SET legacy_bit = legacy_bit + 60 WHERE table_name = 'item_template' AND column_name = 'item_flags' "
              "AND expansion_bit = 4 AND legacy_bit IN (1, 2) AND legacy_column = 'item_template.Flags'")
    c.execute("UPDATE meta_flag_legacy SET legacy_bit = 63 - legacy_bit WHERE table_name = 'item_template' AND column_name = 'item_flags' "
              "AND expansion_bit = 4 AND legacy_bit IN (61, 62) AND legacy_column = 'item_template.Flags'")
    out.append(("T7 meta_flag_legacy bits swapped", [("audit", "9", "meta_flag_legacy")]))
    # Q: creature_quest row moved from vanilla to tbc
    c.execute("UPDATE creature_quest SET expansion_mask = 2 WHERE creature_id = 279 AND quest_id = 9025 AND role = 'start' AND expansion_mask = 1")
    out.append(("Q set row moved from v to t", [("value", "creature_quest", "", "279")]))
    # Z: archive value changed
    zc = [r[1] for r in c.execute("PRAGMA table_info(legacy_creature_stats)")][2]
    c.execute(f"UPDATE legacy_creature_stats SET {zc} = {zc} + 1 WHERE creature_id = 1")
    out.append(("Z archive value changed", [("value", "legacy_creature_stats", "value differs", "(1,)")]))
    # EQ: content-addressed equipment duplicated (same triplet, new id) and used by one creature
    copy_row(c, "creature_equipment", "id = 670", (), id=9999990)
    c.execute("UPDATE creature_template SET equipment_id = 9999990 WHERE entry = 27207")
    out.append(("EQ equipment triplet duplicated", [("audit", "12", "same content under two ids"),
                                                    ("value", "creature_template", "", "27207")]))
    # T12: redundant override bit (name overridden by the base value)
    (bit,) = one(c, "SELECT bit_value FROM meta_override_column WHERE table_name = 'creature_template' AND column_name = 'name'")
    (e_r,) = one(c, "SELECT entry FROM creature_template_override WHERE expansion_mask = 1 AND entry > ? AND (override_mask & ?) = 0 "
                    "ORDER BY entry LIMIT 1", (e_f, bit))
    c.execute("UPDATE creature_template_override SET override_mask = override_mask | ?, name = (SELECT name FROM creature_template "
              "WHERE entry = ?) WHERE entry = ? AND expansion_mask = 1", (bit, e_r, e_r))
    out.append(("T12 override bit equal to the base value", [("audit", "12", f"entry {e_r} mask 1: name")]))
    # T8: flag absence policy flipped
    c.execute("UPDATE meta_flag_absence SET absent_policy = 'inert' WHERE table_name = 'creature_template' AND column_name = 'npc_flags' "
              "AND bit_index = 2 AND expansion_bit = 1")
    out.append(("T8 meta_flag_absence policy flipped", [("audit", "9", "meta_flag_absence")]))
    # T9: semantic flag renamed in the contract
    c.execute("UPDATE meta_flag_bit SET flag_name = 'vendorX' WHERE table_name = 'creature_template' AND column_name = 'npc_flags' AND flag_name = 'vendor'")
    out.append(("T9 meta_flag_bit flag renamed", [("audit", "9", "vendorX")]))
    # T10: reserved range of the synthetic texts shrunk
    c.execute("UPDATE meta_id_range SET range_end = 1000005 WHERE table_name = 'broadcast_text'")
    out.append(("T10 meta_id_range shrunk", [("audit", "9", "meta_id_range"),
                                            ("value", "npc_text_option", "synthetic broadcast_text outside meta_id_range", "")]))
    # T11: client build of wotlk changed
    c.execute("UPDATE meta_expansion SET client_build = 12341 WHERE expansion_bit = 4")
    out.append(("T11 meta_expansion client_build changed", [("audit", "9", "meta_expansion")]))
    # CLSW: CLS override invented for a wotlk creature that never reaches the fallback
    c.execute("INSERT INTO creature_cls_override (creature_id, expansion_mask, armor) VALUES (1, 4, 1234)")
    out.append(("CLSW CLS override invented", [("value", "creature_cls_override", "row invented", "1")]))
    # LIN: one lineage of a recycled spell deleted
    c.execute("DELETE FROM meta_recycled_id WHERE table_name = 'spell' AND entity_id = 11 AND lineage = 2")
    out.append(("LIN recycled lineage deleted", [("value", "meta_recycled_id", "lineages differ", "spell 11")]))
    # T13: one version split into two identical rows (non canonical), on another page_text than E
    (pid,) = one(c, "SELECT page_text_id FROM page_text_version GROUP BY page_text_id HAVING COUNT(*) = 1 AND MAX(expansion_mask) = 6 "
                    "ORDER BY page_text_id LIMIT 1")
    c.execute("UPDATE page_text_version SET expansion_mask = 2 WHERE page_text_id = ? AND expansion_mask = 6", (pid,))
    copy_row(c, "page_text_version", "page_text_id = ? AND expansion_mask = 2", (pid,), expansion_mask=4)
    out.append(("T13 identical versions split", [("audit", "12", f"page_text_id={pid} masks")]))
    # R1-R3 (D64, D67): identity of the base (R2 and R3 on the same row: R3 overrides the channel of R2)
    c.execute("UPDATE meta_release SET version_minor = 9")
    out.append(("R1 meta_release version differs from db/VERSION", [("audit", "9", "db/VERSION says")]))
    c.execute("UPDATE meta_release SET channel = 'release', build_date = '2026-12-16T00:00:00Z', content_sha256 = ?",
              ("0" * 64,))
    out.append(("R2 release row whose fingerprint is not the content", [("audit", "9", "content_sha256 differs")]))
    c.execute("UPDATE meta_release SET channel = 'prerelease', pending_updates = 3")
    out.append(("R3 prerelease with updates applied since its anchor",
                [("audit", "9", "updates applied since its anchor")]))
    # A1 (D71): a Vanilla row in a table no Vanilla core reads (quest_poi): it would mean nothing there
    (q,) = one(c, "SELECT quest_id FROM quest_poi WHERE expansion_mask = 4 ORDER BY quest_id DESC LIMIT 1")
    copy_row(c, "quest_poi", "quest_id = ? AND expansion_mask = 4 ORDER BY poi_id LIMIT 1", (q,), expansion_mask=1)
    out.append(("A1 row in an expansion where its table has no object", [("audit", "10b", "quest_poi bit 1")]))
    # G1 (D70): two texts of a gossip menu at one place of its list in an expansion: which one shows is no longer defined
    (gm,) = one(c, "SELECT gossip_menu_id FROM gossip_menu_text WHERE expansion_mask = 7 GROUP BY gossip_menu_id "
                   "HAVING count(*) = 2 ORDER BY gossip_menu_id DESC LIMIT 1")
    c.execute("UPDATE gossip_menu_text SET check_order = 5 WHERE gossip_menu_id = ?", (gm,))
    out.append(("G1 two gossip texts of a menu share a place", [("audit", "5b", f"menu {gm} check_order 5")]))
    out += inject_translations(c)
    return out


def inject_translations(c) -> list[tuple[str, list]]:
    """Translation errors (D21, D49, D54, D55), caught by value_check.spec_translations."""
    out = []
    lost, invented = "translation lost", "translation invented"
    # TL1: a translation of Kanrethad (lineage w) moved to Dragon Spawn (lineage v/t) of the recycled creature 29 (to v:
    # t has its own German row since D58, the subname its core shows)
    c.execute("UPDATE creature_template_locale SET expansion_mask = 1 WHERE creature_id = 29 AND locale = 'deDE' AND expansion_mask = 4")
    out.append(("TL1 translation on the wrong lineage (creature 29 deDE)",
                [("value", "creature_template_locale", invented, "(29, 'deDE')"),
                 ("value", "creature_template_locale", lost, "{'creature_id': 29} deDE")]))
    # TL2: a page translation extended to an expansion whose English text differs (no translation there)
    pid, loc, m, mv = one(c, """
        SELECT l.page_text_id, l.locale, l.expansion_mask, v.expansion_mask FROM page_text_locale l
          JOIN page_text_version v ON v.page_text_id = l.page_text_id AND (v.expansion_mask & l.expansion_mask) = 0
          JOIN page_text_version v0 ON v0.page_text_id = l.page_text_id AND (v0.expansion_mask & l.expansion_mask) <> 0
               AND v0.text <> v.text
         WHERE NOT EXISTS (SELECT 1 FROM page_text_locale x WHERE x.page_text_id = l.page_text_id AND x.locale = l.locale
                           AND (x.expansion_mask & v.expansion_mask) <> 0)
         ORDER BY 1, 2 LIMIT 1""")
    c.execute("UPDATE page_text_locale SET expansion_mask = ? WHERE page_text_id = ? AND locale = ? AND expansion_mask = ?",
              (m | mv, pid, loc, m))
    out.append((f"TL2 propagated despite a different English text (page {pid} {loc})",
                [("value", "page_text_locale", invented, f"({pid}, '{loc}')")]))
    # TL3: male and female texts swapped (broadcast_text 31932, French: fichu / fichue)
    c.execute("UPDATE broadcast_text_locale SET text_male = text_female, text_female = text_male "
              "WHERE broadcast_text_id = 31932 AND locale = 'frFR'")
    out.append(("TL3 gender inverted (broadcast_text 31932 frFR)",
                [("value", "broadcast_text_locale", "value differs: text_male", "{'broadcast_text_id': 31932} frFR")]))
    # TL4: a French translation filed as German, for a creature without German
    cid, m = one(c, """SELECT creature_id, expansion_mask FROM creature_template_locale l WHERE locale = 'frFR' AND NOT EXISTS
                        (SELECT 1 FROM creature_template_locale x WHERE x.creature_id = l.creature_id AND x.locale = 'deDE')
                       ORDER BY 1 LIMIT 1""")
    c.execute("UPDATE creature_template_locale SET locale = 'deDE' WHERE creature_id = ? AND locale = 'frFR' AND expansion_mask = ?",
              (cid, m))
    out.append((f"TL4 wrong language (creature {cid} frFR -> deDE)",
                [("value", "creature_template_locale", invented, f"({cid}, 'deDE')"),
                 ("value", "creature_template_locale", lost, f"{{'creature_id': {cid}}} frFR")]))
    # TL5: a translation that only a sub-folder gives (German trainer greetings) lost
    (tid,) = one(c, "SELECT creature_id FROM trainer_greeting_locale ORDER BY 1 LIMIT 1")
    c.execute("DELETE FROM trainer_greeting_locale WHERE creature_id = ?", (tid,))
    out.append((f"TL5 sub-folder translation lost (trainer greeting {tid})",
                [("value", "trainer_greeting_locale", lost, f"{{'creature_id': {tid}}} deDE")]))
    # TL6: priority inverted: tbc keeps its first level 'Waffenschmied', the newer sub-folder text put there instead
    c.execute("UPDATE creature_template_locale SET subname = 'Waffenschmiedin' WHERE creature_id = 54 AND locale = 'deDE' "
              "AND expansion_mask = 2")
    out.append(("TL6 priority between two sources inverted (creature 54 deDE in t)",
                [("value", "creature_template_locale", "value differs: subname", "{'creature_id': 54} deDE")]))
    # TL7: D53 undone: npc_text 10649 back to the smallest identical id (15414, 8 locales) instead of 20130 (9 locales)
    c.execute("UPDATE npc_text_option SET broadcast_text_id = 15414 WHERE npc_text_id = 10649 AND slot = 0")
    out.append(("TL7 identical texts: smallest id instead of the best translated (D53)",
                [("value", "npc_text_option", "broadcast_text differs from the choice", "npc_text 10649 slot 0")]))
    # TL8-TL12 (D59): the archive of the texts written nowhere, and the objectives without English text
    arch = "legacy_locale_text"
    c.execute(f"DELETE FROM {arch} WHERE locale_table = 'creature_template_locale' AND entity_id = 54 AND expansion_mask = 4")
    out.append(("TL8 text set aside missing from the archive (54 deDE, w file)",
                [("value", arch, "text lost: neither loaded nor archived", "creature_template_locale ('name', 54, 0, 'deDE', 'cbb2e09447c8')")]))
    gid, loc, ver = one(c, f"""SELECT entity_id, locale, source_version FROM {arch} WHERE locale_table = 'gameobject_template_locale'
                               AND reason = 'R-LOC-ORPHAN' ORDER BY 1, 2 LIMIT 1""")
    c.execute(f"UPDATE {arch} SET text = text || '.' WHERE locale_table = 'gameobject_template_locale' AND entity_id = ? "
              "AND locale = ? AND source_version = ?", (gid, loc, ver))
    out.append((f"TL9 archived text changed (gameobject {gid} {loc})",
                [("value", arch, "archive value differs: text", f"gameobject_template_locale ('name', {gid}, 0, '{loc}', '{ver}')")]))
    shown = V.TR_SHOWN_MISSING
    c.execute("DELETE FROM quest_req_goal_locale WHERE quest_id = 112 AND slot = 1 AND locale = 'esES'")
    out.append(("TL10 objective without English text lost (quest 112 esES in t)",
                [("value", "quest_req_goal_locale", shown, "{'quest_id': 112, 'slot': 1} esES")]))
    c.execute("INSERT INTO quest_req_goal_locale (quest_id, slot, locale, expansion_mask, objective_text) "
              "SELECT entity_id, sub_id, locale, 2, text FROM legacy_locale_text WHERE locale_table = 'quest_req_goal_locale' "
              "AND entity_id = 905 AND sub_id = 1 AND locale = 'ruRU' AND expansion_mask = 3")
    out.append(("TL11 sub-folder objective without English text loaded (quest 905 ruRU in t)",
                [("value", "quest_req_goal_locale", invented, "(905, 1, 'ruRU')")]))
    copy_row(c, arch, "locale_table = 'creature_template_locale' AND entity_id = 54 AND expansion_mask = 3", (),
             field_name="subname", text="Waffenschmied")
    out.append(("TL12 loaded text also archived (54 deDE subname)",
                [("value", arch, "archive row invented", "creature_template_locale ('subname', 54, 0, 'deDE', '87d61c7775da')")]))
    # TL13-TL14 (D58): a first-level text that the 2.4.3 core shows over an empty English text, anchored to w by D54,
    # taken out of t
    c.execute("UPDATE quest_req_goal_locale SET expansion_mask = 4 WHERE quest_id = 8353 AND slot = 1 AND locale = 'frFR'")
    out.append(("TL13 objective shown over an empty English text removed from t (quest 8353 frFR)",
                [("value", "quest_req_goal_locale", shown, "{'quest_id': 8353, 'slot': 1} frFR")]))
    c.execute("UPDATE item_template_locale SET expansion_mask = 4 WHERE item_id = 1132 AND locale = 'frFR' AND expansion_mask = 6")
    out.append(("TL14 description shown over an empty English text removed from t (item 1132 frFR)",
                [("value", "item_template_locale", shown, "{'item_id': 1132} frFR")]))
    return out


def inject_b(c) -> list[tuple[str, list]]:
    """Structural errors: a loader must refuse the base (the reader raises), and the auditor fails."""
    out = []
    # T3: expansion bit 8 (absent from meta_expansion) on a vanilla-only version
    (h,) = one(c, "SELECT broadcast_text_id FROM broadcast_text_version WHERE expansion_mask = 1 AND broadcast_text_id NOT IN "
                  "(SELECT broadcast_text_id FROM broadcast_text_version WHERE expansion_mask <> 1) ORDER BY 1 LIMIT 1")
    c.execute("UPDATE broadcast_text_version SET expansion_mask = 9 WHERE broadcast_text_id = ?", (h,))
    out.append(("T3 expansion bit unknown to meta_expansion", [("audit", "10", "broadcast_text_version"),
                                                               ("reader", "broadcast_text_version", "v")]))
    # T4: override bits without a column (gameobject_template word 1 bit 40; creature_template word 2 bit 50)
    (g,) = one(c, "SELECT entry FROM gameobject_template_override WHERE expansion_mask = 3 ORDER BY entry LIMIT 1")
    c.execute("UPDATE gameobject_template_override SET override_mask = override_mask | 1099511627776 "      # bit 40, 20 columns
              "WHERE entry = ? AND expansion_mask = 3", (g,))
    out.append(("T4a gameobject override bit without column", [("audit", "11", f"entry {g} mask 3"),
                                                               ("reader", "gameobject_template", "v")]))
    (k,) = one(c, "SELECT entry FROM creature_template_override WHERE expansion_mask = 1 ORDER BY entry LIMIT 1")
    c.execute("UPDATE creature_template_override SET override_mask_2 = override_mask_2 | 1125899906842624 WHERE entry = ? AND expansion_mask = 1", (k,))
    out.append(("T4b creature override_mask_2 bit without column", [("audit", "11", f"entry {k} mask 1"),
                                                                    ("reader", "creature_template", "v")]))
    return out


def static_cases() -> list[tuple[str, bool, str]]:
    """Guards that act before any base exists (points 6 and 7 of the V2 fixes): the portability lint (D47) and the
    frozen override bits (D50) refuse a non-portable type or expression, a column without a frozen bit, a bit used
    twice, and a third mask word (more than 126 columns)."""
    from portable_sql import lint_expr, lint_types
    sys.path.insert(0, str(ROOT / "schema"))
    import dsl
    import override_bits as OB
    out = []
    ddl = "CREATE TABLE t (\n    a INTEGER NOT NULL,\n    b REAL,\n    c BIGINT CHECK (c & (1 << 40) = 0)\n);\n"
    out.append(("P1 REAL column (float4 in PostgreSQL)", bool(lint_types(ddl)), str(lint_types(ddl))))
    out.append(("P2 shift 1 << 40 in a CHECK", bool(lint_expr(ddl)), str(lint_expr(ddl))))
    guide = "SELECT COUNT(*) FROM pragma_foreign_key_check; SELECT a || b, CAST(x AS INTEGER) FROM t;"
    hits = lint_expr(guide)
    out.append(("P3 SQLite-only / MySQL-ambiguous SQL in a recipe", len(hits) >= 3, str(hits)))
    t = next(x for x in dsl.TABLES if x.name == "gameobject_template") if dsl.TABLES else None
    if t is None:
        import model_a, model_b, model_c  # noqa: F401  (fills dsl.TABLES)
        t = next(x for x in dsl.TABLES if x.name == "gameobject_template")
    cand = [c for c in t.cols if c.name not in t.pk and c.name != "expansion_mask" and c.ovr]

    def refused(label, bits=None, extra=None):
        saved = dict(OB.BITS[t.name])
        try:
            if bits is not None:
                OB.BITS[t.name] = bits
            dsl.override_bits(t, cand + ([extra] if extra else []))
            return (label, False, "accepted")
        except ValueError as exc:
            return (label, True, str(exc)[:100])
        finally:
            OB.BITS[t.name] = saved
    out.append(refused("F1a new column without a frozen bit", extra=dsl.C("new_col", "INTEGER")))
    dup = dict(OB.BITS[t.name]); k0, k1 = list(dup)[:2]; dup[k1] = dup[k0]
    out.append(refused("F1b one bit given to two columns", bits=dup))
    w3 = dict(OB.BITS[t.name]); w3[k0] = (3, 0)
    out.append(refused("F1c third mask word (> 126 columns)", bits=w3))
    return out


def audit(db: Path) -> str:
    r = subprocess.run([sys.executable, "-I", str(ROOT / "tools/audit.py"), str(db)], capture_output=True, text=True)
    return r.stdout + r.stderr


def detected(det, audit_out: str, ck, db: Path) -> str | None:
    kind = det[0]
    if kind == "audit":
        _, sec, text = det
        for line in audit_out.splitlines():
            if line.startswith(f"[{sec}]") and text in line:
                return f"audit [{sec}]"
        return None
    if kind == "value":
        _, table, prefix, key = det
        for (t, k), (n, ex) in ck.errors.items():
            if t == table and k.startswith(prefix) and any(key in x for x in ex):
                return f"value_check: {t}: {k}"
        return None
    _, table, e = det
    try:
        with CmdbReader(db) as r:
            r.rows(table, e)
    except CmdbReadError as exc:
        return f"reader refuses: {str(exc)[:60]}"
    return None


def run(base: Path) -> list[tuple[str, bool, str]]:
    results = static_cases()
    with tempfile.TemporaryDirectory() as tmp:
        for name, inject, with_values in (("a", inject_a, True), ("b", inject_b, False)):
            db = Path(tmp) / f"cmdb-{name}.sqlite"
            shutil.copyfile(base, db)
            c = sqlite3.connect(db)
            c.execute("PRAGMA foreign_keys = OFF")
            c.execute("PRAGMA ignore_check_constraints = ON")
            cases = inject(c)
            c.commit()
            c.close()
            out = audit(db)
            ck = None
            if with_values:
                ck = V.Checker(db, examples=100000)
                for sname, fn in V.SPECS:
                    if sname in SPECS:
                        try:
                            fn(ck)
                        except CmdbReadError as exc:
                            ck.error(sname, "unreadable as a core would read it", "-", str(exc))
            for case, dets in cases:
                hits = [h for h in (detected(d, out, ck, db) for d in dets if d[0] != "value" or ck) if h]
                results.append((case, bool(hits), "; ".join(hits) if hits else f"not detected by {dets}"))
    return results


def test_mutations_detected():
    base = Path(os.environ.get("CMDB_DB", ROOT / "out/cmdb.sqlite"))
    missed = [(n, why) for n, ok, why in run(base) if not ok]
    assert not missed, missed


if __name__ == "__main__":
    base = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "out/cmdb.sqlite"
    res = run(base)
    for name, ok, why in res:
        why = re.sub(r"\s+", " ", why)
        print(f"{'detected' if ok else 'MISSED  '}  {name:50s} {why[:110]}")
    n_ok = sum(ok for _, ok, _ in res)
    print(f"mutations: {n_ok}/{len(res)} injected errors detected")
    sys.exit(0 if n_ok == len(res) else 1)
