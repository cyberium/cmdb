#!/usr/bin/env python3
"""Counter-proof of tools/value_check.py: a copy of the database with typical generator errors injected;
each one must be detected.

    python3 -I tests/test_value_check.py [base]        # default out/cmdb.sqlite; copy in a temporary directory
    pytest tests/test_value_check.py                    # same (CMDB_DB to change the base)

Errors injected (one key each, chosen by query so the test follows the data): a value changed in a Pattern A
base row, an override deleted, an override_mask bit cleared, a versioned row losing one expansion, two
columns swapped, a spawn deleted, a row invented, a float moved, a flag bit flipped, a condition remapped to
the wrong tuple, a float written in its long form (not D30), a text set to NULL, a spell effect deleted, an
npc_text option pointing to another broadcast_text; and for the corrections of 16/12: a POI icon left in the
1.12 numbering, a trap autoCloseTime left in 1/65536 s, an orphan gameobject reference dropped from its raw slot, a
reputation reward left in points, a merged condition comment truncated, a recycled-id lineage deleted; and a condition
reference copied raw instead of remapped (spawn_group.WorldState, 16/12: caught by the designated-content comparison);
and in the D42 archive legacy_creature_stats: an old value changed, a float moved; a kept fallback of the source
(creature_cls_override, D44) with a wrong value; two gossip texts of a menu in another order, two at one place of
the list (D70).
And the WotLK family masks of spell_proc transposed in the model (D72), checked against the loader of the core.
"""
from __future__ import annotations

import os
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import value_check as V  # noqa: E402

SPECS = ("conditions", "creature_template", "item_template", "quest_template", "spell", "spawns", "orphans", "loot", "texts",
         "gameobject_template", "simple", "recycled", "cls_override", "gossip_menu")


def one(c, q, params=()):
    r = c.execute(q, params).fetchone()
    if r is None:
        raise RuntimeError(f"no candidate row for: {q}")
    return r


def inject(db: Path) -> list[tuple[str, str, str, str]]:
    """Apply the errors; returns [(name, cmdb table, error kind prefix, key text expected in an example)]."""
    c = sqlite3.connect(db)
    c.execute("PRAGMA foreign_keys = OFF")
    c.execute("PRAGMA ignore_check_constraints = ON")
    out = []

    # 1. value changed in a Pattern A base row (creature w-base, no override touching it in w)
    (e1,) = one(c, "SELECT entry FROM creature_template WHERE expansion_mask = 4 ORDER BY entry LIMIT 1")
    c.execute("UPDATE creature_template SET faction = faction + 1 WHERE entry = ?", (e1,))
    out.append(("base value changed", "creature_template", "value differs: faction", f"({e1},)"))

    # 2. override deleted (vanilla-only override of a creature)
    (e2,) = one(c, "SELECT entry FROM creature_template_override WHERE expansion_mask = 1 AND override_mask > 0 "
                   "AND entry <> ? ORDER BY entry LIMIT 1", (e1,))
    c.execute("DELETE FROM creature_template_override WHERE entry = ? AND expansion_mask = 1", (e2,))
    out.append(("override deleted", "creature_template", "value differs", f"({e2},)"))

    # 3. override_mask bit cleared (item buy_price)
    (bit,) = one(c, "SELECT bit_index FROM meta_override_column WHERE table_name = 'item_template' AND column_name = 'buy_price'")
    e3, m3 = one(c, f"SELECT entry, expansion_mask FROM item_template_override o WHERE (override_mask >> {bit}) & 1 "
                    f"AND buy_price <> (SELECT buy_price FROM item_template b WHERE b.entry = o.entry) ORDER BY entry LIMIT 1")
    c.execute(f"UPDATE item_template_override SET override_mask = override_mask & ~(1 << {bit}) WHERE entry = ? AND expansion_mask = ?",
              (e3, m3))
    out.append(("override_mask bit cleared", "item_template", "value differs: buy_price", f"({e3},)"))

    # 4. versioned row loses an expansion (loot)
    lt, lid, iid = one(c, "SELECT loot_type, loot_id, item_id FROM loot_item WHERE expansion_mask = 7 ORDER BY 1, 2, 3 LIMIT 1")
    c.execute("UPDATE loot_item SET expansion_mask = 3 WHERE loot_type = ? AND loot_id = ? AND item_id = ? AND expansion_mask = 7",
              (lt, lid, iid))
    out.append(("row of one expansion deleted", "loot_item", "source row lost", f"'loot_id': {lid}, 'item_id': {iid}"))

    # 5. two columns swapped (w-only quest)
    (e5,) = one(c, "SELECT entry FROM quest_template WHERE expansion_mask = 4 AND min_level <> quest_level ORDER BY entry LIMIT 1")
    c.execute("UPDATE quest_template SET min_level = quest_level, quest_level = min_level WHERE entry = ?", (e5,))
    out.append(("two columns swapped", "quest_template", "value differs", f"({e5},)"))

    # 6. spawn deleted
    (g6,) = one(c, "SELECT guid FROM creature b WHERE expansion_mask = 7 AND NOT EXISTS "
                   "(SELECT 1 FROM creature_override o WHERE o.guid = b.guid) ORDER BY guid LIMIT 1")
    c.execute("DELETE FROM creature WHERE guid = ?", (g6,))
    out.append(("spawn deleted", "creature", "source row lost", f"'guid': {g6}"))

    # 7. row invented
    g7, go7 = one(c, "SELECT g.guid, e.gameobject_id FROM gameobject g, gameobject_spawn_entry e WHERE (g.expansion_mask & 1) "
                     "AND NOT EXISTS (SELECT 1 FROM gameobject_spawn_entry x WHERE x.guid = g.guid) ORDER BY g.guid LIMIT 1")
    c.execute("INSERT INTO gameobject_spawn_entry (guid, gameobject_id, expansion_mask) VALUES (?, ?, 1)", (g7, go7))
    out.append(("row invented", "gameobject_spawn_entry", "row invented", f"'guid': {g7}"))

    # 8. float moved
    (g8,) = one(c, "SELECT guid FROM gameobject WHERE expansion_mask = 4 ORDER BY guid LIMIT 1")
    c.execute("UPDATE gameobject SET pos_x = pos_x + 0.5 WHERE guid = ?", (g8,))
    out.append(("float moved", "gameobject", "value differs: pos_x", f"({g8},)"))

    # 9. flag bit flipped
    (e9,) = one(c, "SELECT entry FROM creature_template WHERE expansion_mask = 4 AND entry <> ? ORDER BY entry LIMIT 1", (e1,))
    c.execute("UPDATE creature_template SET npc_flags = (npc_flags | 1) - (npc_flags & 1) WHERE entry = ?", (e9,))
    out.append(("flag bit flipped", "creature_template", "value differs: npc_flags", f"({e9},)"))

    # 10. condition remapped to the wrong tuple
    sid, tid = one(c, "SELECT source_id, target_id FROM meta_id_remap WHERE source_table = 'conditions' AND expansion_bit = 1 "
                      "ORDER BY source_id LIMIT 1")
    (other,) = one(c, "SELECT id FROM conditions WHERE id <> ? AND condition_type > 0 ORDER BY id LIMIT 1", (tid,))
    c.execute("UPDATE meta_id_remap SET target_id = ? WHERE source_table = 'conditions' AND source_id = ? AND expansion_bit = 1",
              (other, sid))
    out.append(("condition remapped to another tuple", "conditions", "", f"({other},)"))

    # 11. float written in its long form (same float32, not the D30 writing)
    g11, x11 = one(c, "SELECT guid, pos_x FROM creature WHERE expansion_mask = 4 AND guid <> ? AND pos_x <> CAST(pos_x AS INTEGER) "
                      "ORDER BY guid LIMIT 1", (g6,))
    long_form = V.f32(x11)
    assert long_form != x11, "pick a value whose float32 double differs from its short writing"
    c.execute("UPDATE creature SET pos_x = ? WHERE guid = ?", (long_form, g11))
    out.append(("float not in the D30 writing", "creature", "value differs: pos_x", f"({g11},)"))

    # 12. text set to NULL
    (b12,) = one(c, "SELECT broadcast_text_id FROM broadcast_text_version WHERE expansion_mask = 7 AND text_male <> '' "
                    "AND broadcast_text_id < 1000000 ORDER BY 1 LIMIT 1")
    c.execute("UPDATE broadcast_text_version SET text_male = NULL WHERE broadcast_text_id = ?", (b12,))
    out.append(("text set to NULL", "broadcast_text_version", "value differs: text_male", f"({b12},)"))

    # 13. spell effect deleted
    s13, i13 = one(c, "SELECT spell_id, effect_index FROM spell_effect WHERE expansion_mask = 7 ORDER BY 1, 2 LIMIT 1")
    c.execute("DELETE FROM spell_effect WHERE spell_id = ? AND effect_index = ?", (s13, i13))
    out.append(("spell effect deleted", "spell_effect", "source row lost", f"'spell_id': {s13}, 'effect_index': {i13}"))

    # 14. npc_text option pointing to another broadcast_text (a w-only text whose text differs)
    n14, m14, sl14, bt14 = one(c, "SELECT o.npc_text_id, o.expansion_mask, o.slot, o.broadcast_text_id FROM npc_text_option o "
                                  "WHERE o.expansion_mask = 7 AND o.broadcast_text_id < 1000000 ORDER BY 1, 3 LIMIT 1")
    (other_bt,) = one(c, "SELECT broadcast_text_id FROM broadcast_text_version WHERE expansion_mask = 7 AND text_male <> "
                         "(SELECT text_male FROM broadcast_text_version WHERE broadcast_text_id = ? AND expansion_mask & 4) "
                         "ORDER BY 1 LIMIT 1", (bt14,))
    c.execute("UPDATE npc_text_option SET broadcast_text_id = ? WHERE npc_text_id = ? AND expansion_mask = ? AND slot = ?",
              (other_bt, n14, m14, sl14))
    out.append(("npc_text option to another text", "broadcast_text_version", "value differs", f"({other_bt},)"))

    # 15. POI icon left in the 1.12 / 2.4.3 numbering (R-POI-ICON not applied)
    (p15,) = one(c, "SELECT point_of_interest_id FROM point_of_interest_version WHERE expansion_mask = 1 AND icon BETWEEN 1 AND 15 "
                    "ORDER BY 1 LIMIT 1")
    c.execute("UPDATE point_of_interest_version SET icon = icon - 1 WHERE point_of_interest_id = ? AND expansion_mask = 1", (p15,))
    out.append(("POI icon not renumbered", "point_of_interest_version", "value differs: icon", f"({p15},)"))

    # 16. autoCloseTime left in 1/65536 s (R-AUTOCLOSE not applied; promoted REAL column auto_close_ms, D34)
    (g16,) = one(c, "SELECT entry FROM gameobject_template WHERE auto_close_ms > 0 AND expansion_mask = 7 "
                    "AND entry NOT IN (SELECT entry FROM gameobject_template_override) ORDER BY 1 LIMIT 1")
    c.execute("UPDATE gameobject_template SET auto_close_ms = auto_close_ms * 65536 / 1000 WHERE entry = ?", (g16,))
    out.append(("autoCloseTime not in ms", "gameobject_template", "value differs: auto_close_ms", f"({g16},)"))

    # 17. orphan reference dropped from its raw data slot (R-ORPHAN-RAW)
    g17, i17 = one(c, "SELECT d.gameobject_id, d.data_index FROM gameobject_template_data d JOIN gameobject_template g "
                      "ON g.entry = d.gameobject_id JOIN meta_go_type_field m ON m.go_type = g.go_type AND m.data_index = d.data_index "
                      "AND (m.expansion_mask & d.expansion_mask) != 0 WHERE m.ref_kind IN ('gossip_menu_id', 'page_text_id', "
                      "'linked_trap_id') AND d.value > 0 ORDER BY 1, 2 LIMIT 1")
    c.execute("DELETE FROM gameobject_template_data WHERE gameobject_id = ? AND data_index = ?", (g17, i17))
    out.append(("orphan reference dropped", "gameobject_template_data", "source row lost", f"'gameobject_id': {g17}, 'data_index': {i17}"))

    # 18. reputation reward left in points (R-REP-X100 not applied)
    q18, s18 = one(c, "SELECT quest_id, slot FROM quest_reward_reputation WHERE expansion_mask = 1 AND value % 100 = 0 AND value <> 0 "
                      "ORDER BY 1, 2 LIMIT 1")
    c.execute("UPDATE quest_reward_reputation SET value = value / 100 WHERE quest_id = ? AND slot = ? AND expansion_mask = 1", (q18, s18))
    out.append(("reputation not in 1/100 point", "quest_reward_reputation", "value differs: value", f"({q18}, {s18})"))

    # 19. merged condition comments truncated to the first one (R-COND-COMMENT)
    i19, c19 = one(c, "SELECT id, comment FROM conditions WHERE comment LIKE '%' || char(10) || '%' ORDER BY id LIMIT 1")
    c.execute("UPDATE conditions SET comment = ? WHERE id = ?", (c19.split("\n")[0], i19))
    out.append(("condition comment truncated", "conditions", "comment differs", f"id {i19}:"))

    # 20. recycled-id lineage deleted (creature 29: Dragon Spawn v/t, Kanrethad w)
    c.execute("DELETE FROM meta_recycled_id WHERE table_name = 'creature_template' AND entity_id = 29")
    out.append(("recycled lineage deleted", "meta_recycled_id", "lineages differ", "creature_template 29:"))

    # 21. condition reference copied raw instead of remapped (the spawn_group.WorldState bug of 16/12): the legacy id
    #     names another condition in cmdb; the content the two ids designate must differ and be caught
    sg, m21, legacy = one(c, "SELECT v.spawn_group_id, v.expansion_mask, r.source_id FROM spawn_group_version v JOIN meta_id_remap r "
                             "ON r.source_table = 'conditions' AND r.target_id = v.condition_id AND (v.expansion_mask & r.expansion_bit) != 0 "
                             "WHERE r.source_id IN (SELECT id FROM conditions) ORDER BY 1 LIMIT 1")
    c.execute("UPDATE spawn_group_version SET condition_id = ? WHERE spawn_group_id = ? AND expansion_mask = ?", (legacy, sg, m21))
    out.append(("condition reference not remapped", "spawn_group_version", "reference designates another conditions row",
                f"condition_id key ({sg},)"))

    # 22-23. D42 archive (legacy_creature_stats, never read by a core): an old value changed, a float moved
    (a22,) = one(c, "SELECT creature_id FROM legacy_creature_stats WHERE expansion_mask = 2 AND max_level_health > 0 "
                    "ORDER BY creature_id LIMIT 1")
    c.execute("UPDATE legacy_creature_stats SET max_level_health = max_level_health + 1 WHERE creature_id = ? AND expansion_mask = 2",
              (a22,))
    out.append(("archive value changed", "legacy_creature_stats", "value differs: max_level_health", f"({a22},)"))
    a23, m23 = one(c, "SELECT creature_id, expansion_mask FROM legacy_creature_stats WHERE expansion_mask = 3 "
                      "AND min_melee_dmg > 0 ORDER BY creature_id LIMIT 1")      # a row merged over v and t
    c.execute("UPDATE legacy_creature_stats SET min_melee_dmg = min_melee_dmg + 0.25 WHERE creature_id = ? AND expansion_mask = ?",
              (a23, m23))
    out.append(("archive float moved", "legacy_creature_stats", "value differs: min_melee_dmg", f"({a23},)"))

    # 24. D44: a kept fallback of the source (R-CLS-FALLBACK-KEPT) with a wrong value
    c.execute("UPDATE creature_cls_override SET armor = armor + 1 WHERE creature_id = 16510 AND expansion_mask = 2")
    out.append(("kept fallback value changed", "creature_cls_override", "value differs: armor", "(16510,)"))

    # 25. D70: the text order of a menu read from the re-allocated condition ids (the bug found on 18/12): the two
    # conditional texts of a vanilla menu swap their places
    (m25,) = one(c, "SELECT gossip_menu_id FROM gossip_menu_text WHERE expansion_mask = 1 AND condition_id IS NOT NULL "
                    "GROUP BY gossip_menu_id HAVING count(*) = 2 AND (SELECT count(*) FROM gossip_menu_text g "
                    "WHERE g.gossip_menu_id = gossip_menu_text.gossip_menu_id AND g.expansion_mask & 1) = 2 "
                    "ORDER BY gossip_menu_id LIMIT 1")
    (s25,) = one(c, "SELECT SUM(check_order) FROM gossip_menu_text WHERE gossip_menu_id = ? AND expansion_mask = 1", (m25,))
    c.execute("UPDATE gossip_menu_text SET check_order = ? - check_order WHERE gossip_menu_id = ? AND expansion_mask = 1",
              (s25, m25))
    out.append(("gossip texts in another order", "gossip_menu_text", "menu shows another text", f"menu {m25}:"))

    # 26. two texts of a menu at one place: the choice is no longer defined
    (m26,) = one(c, "SELECT gossip_menu_id FROM gossip_menu_text WHERE expansion_mask = 7 AND gossip_menu_id <> ? "
                    "GROUP BY gossip_menu_id HAVING count(*) = 2 ORDER BY gossip_menu_id LIMIT 1", (m25,))
    c.execute("UPDATE gossip_menu_text SET check_order = 1 WHERE gossip_menu_id = ?", (m26,))
    out.append(("two gossip texts, one place", "gossip_menu_text", "two texts of a menu share a check_order", f"menu {m26}:"))
    c.commit()
    c.close()
    return out


def run(base: Path) -> list[tuple[str, bool, str]]:
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp) / "cmdb.sqlite"
        shutil.copyfile(base, db)
        injected = inject(db)
        ck = V.Checker(db, examples=100000)
        for name, fn in V.SPECS:
            if name in SPECS:
                fn(ck)
        results = []
        for name, table, kind, key in injected:
            hits = [f"{k}: {x}" for (t, k), (n, ex) in ck.errors.items() if t == table and k.startswith(kind) for x in ex if key in x]
            results.append((name, bool(hits), hits[0] if hits else f"not detected (expected {table} / {kind} / {key})"))
        # D72: the model transposed the WotLK family mask words (letter = word, digit = effect in the core); the masks
        # are 0 in the sources, so the structural check against the loader of the core is the one that sees it
        wmap = V.wotlk_family_columns()
        clean = V.family_mask_model_errors(ck.cov, wmap)
        old = dict(ck.cov)
        for x in "ABC":
            for i in range(3):
                pres, status, _ = old[f"spell_proc_event.SpellFamilyMask{x}{i}"]
                old[f"spell_proc_event.SpellFamilyMask{x}{i}"] = (pres, status, f"spell_proc.family_mask_{x.lower()}_{i}")
        bad = V.family_mask_model_errors(old, wmap)
        results.append(("family masks transposed in the model", not clean and len(bad) == 6,
                        bad[0] if bad else f"not detected (clean: {clean})"))
        return results


def test_value_check_detects_injected_errors():
    base = Path(os.environ.get("CMDB_DB", ROOT / "out/cmdb.sqlite"))
    missed = [(n, why) for n, ok, why in run(base) if not ok]
    assert not missed, missed


if __name__ == "__main__":
    base = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "out/cmdb.sqlite"
    res = run(base)
    for name, ok, why in res:
        print(f"{'detected' if ok else 'MISSED  '}  {name:38s} {why[:150]}")
    n_ok = sum(ok for _, ok, _ in res)
    print(f"counter-proof: {n_ok}/{len(res)} injected errors detected")
    sys.exit(0 if n_ok == len(res) else 1)
