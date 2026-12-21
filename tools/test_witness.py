#!/usr/bin/env python3
"""Witness cases (D23): trap entities with their expected value per expansion.

Runs on out/cmdb.sqlite (generator/build.py) by default, or on the base given as argument
(environment variable CMDB_DB under pytest). Compatible with pytest (test_* functions);
without pytest:  python3 -I tools/test_witness.py [base]
The expected values are hard-coded from the sources (snapshots of 13-14/12/2026).
"""
from __future__ import annotations

import os
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = Path(os.environ.get("CMDB_DB") or ROOT / "out/cmdb.sqlite")
V, T, W = 1, 2, 4
_C = None


def db():
    global _C
    if _C is None:
        _C = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    return _C


def project(table: str, key: str, value, exp: int) -> dict | None:
    """Row of a Pattern A table as the core of expansion `exp` sees it (base, then override)."""
    c = db()
    cols = [r[1] for r in c.execute(f'PRAGMA table_info("{table}")')]
    row = c.execute(f'SELECT * FROM "{table}" WHERE {key} = ? AND expansion_mask & ? != 0', (value, exp)).fetchone()
    if row is None:
        return None
    d = dict(zip(cols, row))
    ocols = [r[1] for r in c.execute(f'PRAGMA table_info("{table}_override")')]
    bits = c.execute("SELECT column_name, mask_word, bit_index FROM meta_override_column WHERE table_name = ?", (table,)).fetchall()
    for o in c.execute(f'SELECT * FROM "{table}_override" WHERE {key} = ? AND expansion_mask & ? != 0', (value, exp)):
        o = dict(zip(ocols, o))
        for col, word, bit in bits:
            m = o["override_mask"] if word == 1 else o.get("override_mask_2") or 0
            if m >> bit & 1:
                d[col] = o[col]
    return d


def rows(sql: str, *args):
    return db().execute(sql, args).fetchall()


def test_item_present_only_in_tbc():
    assert project("item_template", "entry", 759, V) is None
    assert project("item_template", "entry", 759, T)["name"] == "Unk Item #1 - Trade Goods"
    assert project("item_template", "entry", 759, W) is None


def test_recycled_creature_29():
    """Same entry, two entities: Dragon Spawn (v, t) and Kanrethad (w); children never mixed."""
    assert project("creature_template", "entry", 29, V)["name"] == "Dragon Spawn"
    assert project("creature_template", "entry", 29, T)["name"] == "Dragon Spawn"
    assert project("creature_template", "entry", 29, W)["name"] == "Kanrethad"
    models = {m: d for d, m in rows("SELECT display_id, expansion_mask FROM creature_model WHERE creature_id = 29 AND slot = 1")}
    assert models == {V | T: 143, W: 25275}


def test_spell_in_vanilla_and_wotlk_not_tbc():
    """Mask 5 (non contiguous): two different spells behind id 124, none in tbc."""
    assert project("spell", "id", 124, V)["name"] == "zzOLDCorrode Armor"
    assert project("spell", "id", 124, T) is None
    assert project("spell", "id", 124, W)["name"] == "Holy Hand Grenade of the Resistance"
    eff = dict(rows("SELECT expansion_mask, effect FROM spell_effect WHERE spell_id = 124 AND effect_index = 0"))
    assert eff == {V: 6, W: 77}


def test_quest_in_vanilla_and_wotlk_not_tbc():
    assert rows("SELECT expansion_mask, title FROM quest_template WHERE entry = 7704") == [(V | W, "Look at the Size of It!")]


def test_loot_chance_changes():
    """creature 92 drops quest item 7848: 15 % in vanilla, 25 % in tbc and wotlk."""
    got = {m: (ch, nq) for m, ch, nq in rows("SELECT expansion_mask, chance, needs_quest FROM loot_item "
                                             "WHERE loot_type = 'creature' AND loot_id = 92 AND item_id = 7848")}
    assert got == {V: (15.0, 1), T | W: (25.0, 1)}


def test_random_spawn_guid_273():
    """id = 0 + creature_spawn_entry in v/t (random among 678/679/710), fixed 679 in w."""
    assert project("creature", "guid", 273, V)["creature_id"] is None
    assert project("creature", "guid", 273, T)["creature_id"] is None
    assert project("creature", "guid", 273, W)["creature_id"] == 679
    assert sorted(r[0] for r in rows("SELECT creature_id FROM creature_spawn_entry WHERE guid = 273 AND expansion_mask & 1")) == [678, 679, 710]
    assert rows("SELECT COUNT(*) FROM creature_spawn_entry WHERE guid = 273 AND expansion_mask & 4") == [(0,)]


def test_override_to_null():
    """Item 728 has no description in vanilla: the override sets NULL explicitly (B1)."""
    assert project("item_template", "entry", 728, V)["description"] is None
    assert project("item_template", "entry", 728, W)["description"] == "Teaches you how to cook Westfall Stew."


def flag_bit(table: str, column: str, name: str) -> int:
    return rows("SELECT bit_index FROM meta_flag_bit WHERE table_name = ? AND column_name = ? AND flag_name = ?", table, column, name)[0][0]


def overridden(table: str, key: str, value, column: str, exp: int) -> bool:
    """True if an override row of `exp` sets `column` (Pattern A)."""
    word, bit = rows("SELECT mask_word, bit_index FROM meta_override_column WHERE table_name = ? AND column_name = ?", table, column)[0]
    mcol = "override_mask" if word == 1 else "override_mask_2"
    return bool(rows(f'SELECT COUNT(*) FROM "{table}_override" WHERE {key} = ? AND expansion_mask & ? != 0 AND ({mcol} >> ?) & 1',
                     value, exp, bit)[0][0])


def test_semantic_npc_flag_vendor():
    """Vendor is 0x4 in 1.12 and 0x80 in 2.4.3/3.3.5a: one semantic flag (D7), same value in the three expansions."""
    vendor = flag_bit("creature_template", "npc_flags", "vendor")
    for exp in (V, T, W):
        assert project("creature_template", "entry", 66, exp)["npc_flags"] >> vendor & 1
    legacy = dict(rows("SELECT expansion_bit, legacy_bit FROM meta_flag_legacy WHERE table_name = 'creature_template' "
                       "AND column_name = 'npc_flags' AND flag_name = 'vendor'"))
    assert legacy == {V: 2, T: 7, W: 7}


def test_pvp_creature_tbc():
    """Ogromm (987): PvP in 2.4.3 (UnitFlags 0x1000); in 3.3.5a pvp_flags has no PvP bit (16 = auras) and 0x1000 is the
    dead pre-3.0.3 bit, kept as unit_flags.pvp_deprecated (D31 Q2). One PvP flag: pvp_flags.pvp, exact per expansion."""
    pvp = flag_bit("creature_template", "pvp_flags", "pvp")
    assert project("creature_template", "entry", 987, T)["pvp_flags"] >> pvp & 1
    w = project("creature_template", "entry", 987, W)
    assert not w["pvp_flags"] >> pvp & 1 and w["pvp_flags"] >> flag_bit("creature_template", "pvp_flags", "auras") & 1
    assert w["unit_flags"] >> flag_bit("creature_template", "unit_flags", "pvp_deprecated") & 1
    assert not project("creature_template", "entry", 987, T)["unit_flags"] >> 12 & 1      # 0x1000 moved to pvp_flags in t
    legacy = {e: (c, b) for e, c, b in rows("SELECT expansion_bit, legacy_column, legacy_bit FROM meta_flag_legacy "
                                             "WHERE table_name = 'creature_template' AND column_name = 'pvp_flags' AND flag_name = 'pvp'")}
    assert legacy == {V: ("creature_template.UnitFlags", 12), T: ("creature_template.UnitFlags", 12),
                      W: ("creature_template_addon.pvp_flags", 0)}


def test_bag_family_8():
    """BagFamily 8 = engineering id in 1.12, leatherworking mask bit in 2.4.3/3.3.5a (the V1.1 copied it raw).
    Flask of Oil (814): v 8, t/w 128 -> engineering everywhere, no override. Light Hide (783): t/w 8 -> leatherworking."""
    eng, lw = flag_bit("item_template", "bag_family", "engineering_supp"), flag_bit("item_template", "bag_family", "leatherworking_supp")
    for exp in (V, T, W):
        assert project("item_template", "entry", 814, exp)["bag_family"] == 1 << eng
    assert not overridden("item_template", "entry", 814, "bag_family", V)
    assert project("item_template", "entry", 783, T)["bag_family"] == 1 << lw == project("item_template", "entry", 783, W)["bag_family"]
    assert project("item_template", "entry", 783, V)["bag_family"] == 0


def test_item_flags_2_inert_before_wotlk():
    """Tattered Cloth Pants (194): Flags2 = 1 in 3.3.5a, no such column in 1.12/2.4.3: inert there (D31 Q1), no override."""
    assert rows("SELECT expansion_mask, item_flags_2 FROM item_template WHERE entry = 194") == [(V | T | W, 1)]
    assert rows("SELECT COUNT(*) FROM item_template_override WHERE entry = 194") == [(0,)]
    bit = flag_bit("item_template", "item_flags_2", "faction_horde")
    assert bit == 0
    assert dict(rows("SELECT expansion_bit, absent_policy FROM meta_flag_absence WHERE table_name = 'item_template' "
                     "AND column_name = 'item_flags_2' AND bit_index = ?", bit)) == {V: "inert", T: "inert"}


def test_race_mask_absent_races_dropped():
    """Quest 460: RequiredRaces 690 (horde + blood elf) in the three sources; blood elves do not exist in 1.12:
    v 178 (R-FLAG-NOOP), t/w 690 (D31 Q8)."""
    assert project("quest_template", "entry", 460, V)["race_mask"] == 178
    assert project("quest_template", "entry", 460, T)["race_mask"] == 690 == project("quest_template", "entry", 460, W)["race_mask"]


def test_npc_text_list_versioned_as_a_whole():
    """npc_text 581: same option list in v and t, another one in w (no exact broadcast_text match: synthetic id)."""
    assert dict(rows("SELECT expansion_mask, broadcast_text_id FROM npc_text_option WHERE npc_text_id = 581 AND slot = 0")) == {V | T: 2546, W: 1000820}
    assert sorted(r[0] for r in rows("SELECT expansion_mask FROM npc_text_version WHERE npc_text_id = 581")) == [V | T, W]


def test_gossip_rows_merged_by_or_condition():
    """gossip_menu 1823 / text 2482 existed twice (two scripts, dropped by D4): one row, OR of both conditions."""
    for mask, cid in rows("SELECT expansion_mask, condition_id FROM gossip_menu_text WHERE gossip_menu_id = 1823 AND npc_text_id = 2482"):
        assert rows("SELECT condition_type FROM conditions WHERE id = ?", cid) == [(-2,)]


def test_gossip_text_order():
    """The cores show the text of the greatest legacy condition_id met; the condition ids were re-allocated, so that
    order is written as a list, check_order, tried from 1 up (D70). Menu 85: Vanilla prefers 4796 (condition 25 > 16) although its cmdb condition
    id is the smaller one; WotLK prefers 581 (4796 has no condition there). Menu 381: Vanilla / TBC prefer 4799, WotLK
    prefers 4795 with the same two conditions: one order per expansion."""
    def order(menu, bit):
        return [r[0] for r in rows("SELECT npc_text_id FROM gossip_menu_text WHERE gossip_menu_id = ? AND (expansion_mask & ?) <> 0 "
                                   "ORDER BY check_order", menu, bit)]
    assert order(85, V) == [4796, 581] and order(85, W) == [581, 4796]
    assert order(381, V) == order(381, T) == [4799, 4795] and order(381, W) == [4795, 4799]
    assert rows("SELECT condition_id FROM gossip_menu_text WHERE gossip_menu_id = 85 AND npc_text_id = 4796 AND expansion_mask = 1") \
        < rows("SELECT condition_id FROM gossip_menu_text WHERE gossip_menu_id = 85 AND npc_text_id = 581")


def test_personal_vendor_list():
    assert rows("SELECT vendor_list_id, expansion_mask FROM creature_vendor_list WHERE creature_id = 66") == [(1000066, V | T | W)]


def test_trap_layout_first_union():
    """GameObject.h declares the trap twice (data0..23 view, then trapCustom fed by CustomData1): the first one is the
    data layout. Freezing Trap (2561): lockId 12 in data0 -> lock_id; catalog type 6 = lockId / autoCloseTime (ms)."""
    for exp in (V, T, W):
        assert project("gameobject_template", "entry", 2561, exp)["lock_id"] == 12
    assert not rows("SELECT 1 FROM gameobject_template_data WHERE gameobject_id = 2561 AND data_index = 0")
    cat = {(i, f, u, r) for i, f, u, r in rows("SELECT data_index, field_name, unit, ref_kind FROM meta_go_type_field "
                                                "WHERE go_type = 6 AND data_index IN (0, 6) AND expansion_mask = 7")}
    assert cat == {(0, "lockId", None, "lock_id"), (6, "autoCloseTime", "ms", "auto_close_ms")}
    assert rows("SELECT field_name FROM meta_go_type_field WHERE go_type = 18 AND data_index = 0") == [("reqParticipants",)]


def test_trap_autoclose_in_ms():
    """Trap autoCloseTime promoted to auto_close_ms (REAL, exact, D34): 1/65536 s in 1.12 / 2.4.3, ms in 3.3.5a
    (R-AUTOCLOSE). Liquid Fire (180125): 65536 (v/t) and 1000 (w) are 1000.0 ms in the 3 expansions. Ritual Candle Aura
    (179688): t holds 1 tick = 0.0152587890625 ms exactly (no rounding any more), w 1 ms."""
    for exp in (V, T, W):
        assert project("gameobject_template", "entry", 180125, exp)["auto_close_ms"] == 1000.0
    assert project("gameobject_template", "entry", 179688, T)["auto_close_ms"] == 1000 / 65536
    assert project("gameobject_template", "entry", 179688, W)["auto_close_ms"] == 1.0
    assert not rows("SELECT 1 FROM gameobject_template_data WHERE gameobject_id IN (180125, 179688) AND data_index = 6")


def test_creature_special_flag_tbc():
    """CREATURE_EXTRA_FLAG_SPECIAL (0x40) is read by the 2.4.3 core of the snapshot (Creature::IsSpecialActive), not by
    the 1.12 one (UNUSED2). Verog (3395): ExtraFlags 64 in v and t -> special in t only; trigger 19433 keeps it in t."""
    special = 1 << flag_bit("creature_template", "creature_flags", "special")
    assert project("creature_template", "entry", 3395, T)["creature_flags"] & special
    assert not project("creature_template", "entry", 3395, V)["creature_flags"] & special
    assert project("creature_template", "entry", 19433, T)["creature_flags"] & special


def test_immunity_flags_kept():
    """ImmunityFlags, dropped by the V1.1 as 'read by no core' but read by the 3 cores of the snapshot
    (CreatureImmunityFlags): Amani Bear Spirit (23878) is immune to area effects in 2.4.3 only."""
    area = 1 << flag_bit("creature_template", "immunity_flags", "area_effect_immune")
    assert project("creature_template", "entry", 23878, T)["immunity_flags"] == area
    assert project("creature_template", "entry", 23878, W)["immunity_flags"] == 0


def test_ghost_entrance_vanilla():
    """instance_template.ghostEntrance* (read by the 1.12 core only; t/w use Map.dbc): Wailing Caverns (43) sends the
    ghost to Kalimdor (map 1); map 0 is a real map id and is kept."""
    assert rows("SELECT expansion_mask, ghost_map_id, pos_x, pos_y FROM instance_ghost_entrance WHERE map_id = 43") == [
        (V, 1, -751.131, -2209.24)]
    assert rows("SELECT COUNT(*) FROM instance_ghost_entrance WHERE expansion_mask != ?", V) == [(0,)]


def test_recycled_lineages():
    """R-RECYCLED: a French name of classic-db is not another entity (Aldor Altar Trap 182564: same type and model,
    'Piege autel de l'Aldor' shares 'aldor'); quest 1218 (D21 example) and creature 29 stay two lineages."""
    assert rows("SELECT COUNT(*) FROM meta_recycled_id WHERE table_name = 'gameobject_template' AND entity_id IN (182564, 186418)") == [(0,)]
    assert sorted(m for (m,) in rows("SELECT expansion_mask FROM meta_recycled_id WHERE table_name = 'quest_template' AND entity_id = 1218")) == [V, T | W]
    assert sorted(m for (m,) in rows("SELECT expansion_mask FROM meta_recycled_id WHERE table_name = 'creature_template' AND entity_id = 29")) == [V | T, W]


ARCHIVE = ("min_level_health, max_level_health, min_level_mana, max_level_mana, min_melee_dmg, max_melee_dmg, "
           "min_ranged_dmg, max_ranged_dmg, armor, melee_attack_power, ranged_attack_power, damage_multiplier_old, "
           "damage_variance_old")


def archive(entry: int, exp: int):
    return rows(f"SELECT {ARCHIVE} FROM legacy_creature_stats WHERE creature_id = ? AND expansion_mask & ? != 0", entry, exp)


def test_archive_pre_cls_stats_per_expansion():
    """D42: legacy_creature_stats keeps the pre-CLS columns of each expansion exactly. Thaurissan Firewalker (7037):
    three versions (t health 3292-3390 and armor 3431, w damage 94-125 and AP 228); Onyxia (10184): t 1680-2056 with
    DamageMultiplierOLD 15, w 509-683 with 35; one row per expansion each."""
    assert archive(7037, V) == [(3188, 3398, 0, 0, 106.0, 136.0, 70.4704, 96.8968, 3271, 56, 100, 1.0, 1.0)]
    assert archive(7037, T) == [(3292, 3390, 0, 0, 106.0, 136.0, 70.4704, 96.8968, 3431, 56, 100, 1.0, 1.0)]
    assert archive(7037, W) == [(3189, 3398, 0, 0, 94.0, 125.0, 65.0, 95.0, 3234, 228, 23, 1.0, 1.0)]
    assert archive(10184, V) == [(1099230, 1099230, 0, 0, 109.8, 145.6, 0.0, 0.0, 4691, 268, 32, 15.0, 1.0)]
    assert archive(10184, T) == [(1099230, 1099230, 0, 0, 1680.0, 2056.0, 720.0, 990.0, 4691, 862, 100, 15.0, 1.0)]
    assert archive(10184, W) == [(4880750, 4880750, 0, 0, 509.0, 683.0, 371.0, 535.0, 10673, 805, 135, 35.0, 1.0)]


def test_archive_merged_row_and_source_fallback():
    """D42 / D44: identical old values of several expansions are one row (Argent Charger 16510: v and t, mask 3; w apart).
    In 2.4.3 its source sets Expansion = -1, which selects the old fallback: kept as in the source (expansion -1), its
    final stats in creature_cls_override (R-CLS-FALLBACK-KEPT): health 3331, armor 4691, AP 268 x 2 = 536, RAP 32 x 2
    = 64, hit 536 / 14 + 110 x 2 x 2 = 478.2857 to 536 / 14 + 146 x 4 = 622.2857, ranged 64 / 14 = 4.5714 (weapon 0).
    The 4 rows of tbc-db (15899, 16509, 16510, 17025) are the only ones."""
    assert rows("SELECT expansion_mask, min_level_health, max_melee_dmg, armor FROM legacy_creature_stats "
                "WHERE creature_id = 16510 ORDER BY expansion_mask") == [(V | T, 3331, 146.0, 4691), (W, 5000, 2.0, 7)]
    assert project("creature_template", "entry", 16510, T)["expansion"] == -1
    assert project("creature_template", "entry", 16510, W)["expansion"] == 0
    r = rows("SELECT expansion_mask, health_min, health_max, mana_min, mana_max, armor, round(melee_damage_min, 4), "
             "round(melee_damage_max, 4), round(ranged_damage_min, 4), round(ranged_damage_max, 4), melee_attack_power, "
             "ranged_attack_power FROM creature_cls_override WHERE creature_id = 16510")
    assert r == [(T, 3331, 3331, 0, 0, 4691, 478.2857, 622.2857, 4.5714, 4.5714, 536, 64)], r
    assert rows("SELECT creature_id, expansion_mask FROM creature_cls_override ORDER BY 1") == [
        (15899, T), (16509, T), (16510, T), (17025, T)]


WARRIOR_60_OLD = [(V, 33.9625, 0.0, 0.0), (T, 33.9625, 53.4755, 0.0), (W, 33.9625, 53.4755, 53.4755)]


def test_archive_cls_old_damage():
    """D45: legacy_classlevelstats keeps BaseDamageExp*OLD per expansion (warrior level 60; a column absent from the
    source of an expansion holds 0: Exp1OLD / Exp2OLD in v, Exp2OLD in t)."""
    got = rows("SELECT expansion_mask, base_damage_exp0_old, base_damage_exp1_old, base_damage_exp2_old "
               "FROM legacy_classlevelstats WHERE unit_class = 1 AND level = 60 ORDER BY expansion_mask")
    assert got == WARRIOR_60_OLD, got


def tr(table: str, key: str, value, locale: str, exp: int, cols: tuple):
    """Translated texts of (key = value, locale) as the core of `exp` reads them (one row at most), or None."""
    got = rows(f'SELECT {", ".join(cols)} FROM "{table}" WHERE {key} = ? AND locale = ? AND expansion_mask & ? != 0',
               value, locale, exp)
    assert len(got) <= 1, got
    return got[0] if got else None


def test_translation_creature_54_in_three_expansions():
    """D21: the French of Corina Steele is one row for v, t and w (same English text). German (D55): the tbc first
    level keeps its official 'Waffenschmied' in t; v and w take the newest sub-folder version ('Waffenschmiedin')."""
    fr = ("Corina Steele", "Fabricant d'armes")
    assert rows("SELECT expansion_mask, name, subname FROM creature_template_locale WHERE creature_id = 54 AND locale = 'frFR'") \
        == [(7, *fr)]
    assert tr("creature_template_locale", "creature_id", 54, "deDE", T, ("name", "subname")) == ("Corina Stähler", "Waffenschmied")
    for e in (V, W):
        assert tr("creature_template_locale", "creature_id", 54, "deDE", e, ("name", "subname")) == ("Corina Stähler", "Waffenschmiedin")


def test_translation_recycled_creature_29():
    """D21, D49, D54: no translation row of 29 crosses its lineages (Dragon Spawn v/t, Kanrethad w); the German,
    Spanish, Russian and Chinese names translate Kanrethad (untranslated name, or claims of the sub-folders spanning both
    lineages: the most recent) and stay in w; the French name of the tbc first level is Dragon Spawn's. The subnames
    of the tbc first level ('Master of Death', empty English subname in v/t) translate Kanrethad's (D54: w) and, D58,
    stay in t too: the 2.4.3 core shows them on Dragon Spawn over its empty English subname (R-LOC-FL-SHOWN)."""
    masks = [m for (m,) in rows("SELECT expansion_mask FROM creature_template_locale WHERE creature_id = 29")]
    assert masks and all(m in (1, 2, 3, 4) for m in masks), masks
    for lc, name, sub in (("deDE", "Kanrethad", "Meister des Todes"), ("esES", "Kanrethad", "Maestro de la Muerte"),
                          ("ruRU", "Канретад", "Повелитель смерти"), ("zhCN", "Kanrethad", "Master of Death")):
        assert tr("creature_template_locale", "creature_id", 29, lc, V, ("name", "subname")) is None, lc
        assert tr("creature_template_locale", "creature_id", 29, lc, T, ("name", "subname")) == (None, sub), lc
        assert tr("creature_template_locale", "creature_id", 29, lc, W, ("name", "subname")) == (name, sub), lc
    assert tr("creature_template_locale", "creature_id", 29, "frFR", V, ("name", "subname")) == ("Jeune dragon", None)
    assert tr("creature_template_locale", "creature_id", 29, "frFR", T, ("name", "subname")) == ("Jeune dragon", "Maître de la mort")
    assert tr("creature_template_locale", "creature_id", 29, "frFR", W, ("name", "subname")) == (None, "Maître de la mort")


def test_translation_recycled_quest_1218():
    """Quest 1218 = Soothing Spices (v) / Marsh Frog Legs (t, w). The German sub-folder translates the vanilla quest
    ('Bringt 3 ...': the number of its objectives matches only the vanilla English text, D54): v only; t and w keep the
    tbc first level. Russian: t its first level, w the sub-folder (made from WotLK data), v nothing."""
    q = ("quest_template_locale", "quest_id", 1218)
    assert tr(*q, "deDE", V, ("title",)) == ("Feine Gewürze",)
    for e in (T, W):
        assert tr(*q, "deDE", e, ("title",)) == ("Marschenfroschschenkel",)
    assert tr(*q, "ruRU", V, ("title",)) is None
    assert tr(*q, "ruRU", T, ("title",)) == ("Лягушатинка",)
    assert tr(*q, "ruRU", W, ("title",)) == ("Лягушачьи лапки",)


def test_translation_npc_text_gender():
    """A text of an NPC with its two genders (broadcast_text 31932, said by an npc_text option): the French male and
    female texts in v, t and w."""
    assert rows("SELECT COUNT(*) FROM npc_text_option WHERE broadcast_text_id = 31932")[0][0] > 0
    for e in (V, T, W):
        m, f = tr("broadcast_text_locale", "broadcast_text_id", 31932, "frFR", e, ("text_male", "text_female"))
        assert m.endswith("fichu…") and f.endswith("fichue…"), (e, m, f)


def test_translation_portuguese_kept():
    """D56: ptBR, a language no core reads, is kept (broadcast_text_locale only)."""
    assert rows("SELECT COUNT(*) FROM broadcast_text_locale WHERE locale = 'ptBR'")[0][0] > 10000


def test_translation_objective_without_english_text():
    """D59, R-LOC-GOAL-KEPT: quest 112 (Collecting Kelp) has no goal row for slot 1 in any expansion (empty English
    objective); the tbc first level gives it 'Hoja de Kelp de Cristal' (esES), which the 2.4.3 core sends in
    SMSG_QUEST_QUERY_RESPONSE: kept in t only. The Russian sub-folder text of the same slot (installed nowhere) and the
    German one of quest 10447 (whose Russian text is also the tbc first level's: loaded, not archived) are archived."""
    goal = rows("SELECT COUNT(*) FROM quest_req_goal WHERE quest_id = 112 AND slot = 1")[0][0]
    assert goal == 0, goal
    assert rows("SELECT expansion_mask, objective_text FROM quest_req_goal_locale WHERE quest_id = 112 AND slot = 1") \
        == [(T, "Hoja de Kelp de Cristal")]
    assert rows("SELECT expansion_mask, objective_text FROM quest_req_goal_locale WHERE quest_id = 10447 AND slot = 1") \
        == [(T, "Мана-бомба активирована")]
    got = rows("SELECT entity_id, locale, source, expansion_mask, source_column, reason, detail, text FROM legacy_locale_text "
               "WHERE locale_table = 'quest_req_goal_locale' AND entity_id IN (112, 10447) AND sub_id = 1 ORDER BY 1, 2, 4")
    assert got == [
        (112, "ruRU", "locales/Russian/locales_quest.sql", V | T, "locales_quest.ObjectiveText1_loc8", "R-LOC-ORPHAN",
         "no quest_req_goal row", "Ветка хрустального фукуса"),
        (112, "ruRU", "locales/Russian/locales_quest.sql", W, "locales_quest.ObjectiveText1_loc8", "R-LOC-ORPHAN",
         "no quest_req_goal row", "Ветка хрустального фукуса"),
        (10447, "deDE", "locales/German/locales_quest_german.sql", V | T, "locales_quest.ObjectiveText1_loc3", "R-LOC-ORPHAN",
         "no quest_req_goal row", "Manabombe gezündet")], got


def test_translation_first_level_shown_over_empty_english():
    """D58, R-LOC-FL-SHOWN: a first-level text that the 2.4.3 core shows over an empty English text is never missing
    from t, even where D54 anchors it to the English text of w. Quest 8353: no goal row in t (the English objective of
    the 2.4.3 core is empty), 'Cluck like a chicken...' in w; the French objective of the tbc first level is the text of
    t and w (mask 6). Item 1132: English description empty in v/t; the French one is written for t and w, not v."""
    assert rows("SELECT expansion_mask FROM quest_req_goal WHERE quest_id = 8353 AND slot = 1") == [(W,)]
    assert rows("SELECT expansion_mask, objective_text FROM quest_req_goal_locale WHERE quest_id = 8353 AND slot = 1 "
                "AND locale = 'frFR'") == [(T | W, "Caqueter comme un poulet pour l'aubergiste Firebrew")]
    assert rows("SELECT expansion_mask, objective_text FROM quest_req_goal_locale WHERE quest_id = 55 AND slot = 1 "
                "AND locale = 'frFR'") == [(T | W, "Morbent Lagangrène tué")]
    assert rows("SELECT expansion_mask, description FROM item_template_locale WHERE item_id = 1132 AND locale = 'frFR' "
                "ORDER BY expansion_mask") == [(V, None), (T | W, "Vous apprend à invoquer cette monture.")]


def test_translation_archive_of_texts_set_aside():
    """D59: a text written in no *_locale table is archived, one row per source: the German 'Corina Steele' (copy of
    the English name, beaten by 'Corina Stähler' everywhere, D55) of both versions of the German file, with their
    dates; a gameobject of the Chinese file that exists in no expansion (orphan). The archive is read by no core."""
    assert rows("SELECT source, expansion_mask, source_version, source_date, reason, detail FROM legacy_locale_text "
                "WHERE locale_table = 'creature_template_locale' AND entity_id = 54 ORDER BY expansion_mask") == [
        ("locales/German/locales_creature_german.sql", V | T, "87d61c7775da", "2025-10-21", "R-LOC-PRIORITY",
         "not a copy of the English text"),
        ("locales/German/locales_creature_german.sql", W, "cbb2e09447c8", "2023-06-25", "R-LOC-PRIORITY",
         "not a copy of the English text")]
    (n,) = rows("SELECT COUNT(*) FROM legacy_locale_text a WHERE locale_table = 'gameobject_template_locale' "
                "AND source = 'locales/Chinese/locales_gameobject.sql' AND reason = 'R-LOC-ORPHAN' "
                "AND NOT EXISTS (SELECT 1 FROM gameobject_template g WHERE g.entry = a.entity_id)")[0]
    assert n > 2000, n


def main() -> int:
    global DB
    if len(sys.argv) > 1:
        DB = Path(sys.argv[1])
    print(f"witness cases on {DB}")
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    failed = 0
    for name, fn in tests:
        try:
            fn()
            print(f"ok    {name}")
        except AssertionError as err:
            failed += 1
            print(f"FAIL  {name} {err}")
    print(f"{len(tests) - failed}/{len(tests)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
