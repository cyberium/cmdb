#!/usr/bin/env python3
"""Counter-proof of tools/capability_check.py (D34): typical capacity losses injected, each one must be caught.

    python3 -I tests/test_capability.py        # also under pytest

The current DDL, coverage matrix, rule statuses and flag registry are altered in memory (nothing written):
a CHECK narrower than the source, an integer type too small, a VARCHAR too short, a key whose FK column keeps the
narrow type, a rule without status, a rule declared bijective whose inverse fails, a non-bijective rule applied
without proof, a column read by a core whose cmdb column disappeared, a used column dropped, a flag bit reaching
the client without registry line, a reference to a re-allocated table (conditions) without FK, a broken pinned proof; D41 / D42: a level without CLS,
an archived read without capability, a missing override column, a dead chain that is used, a fallback selected by the
expansion column, a source fallback (tbc-db Expansion = -1) without its override or with a partial one, a kept
fallback no longer bijective, a projection reaching the fallback without override, a changed line of the CLS
emulation; and an override row, accepted.
"""
from __future__ import annotations

import copy
import sys
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT))
import capability_check as K  # noqa: E402
from schema import capability as CAP  # noqa: E402
from schema.flags import REGISTRY  # noqa: E402

DDL = K.DDL.read_text(encoding="utf-8")


def ddl_sub(old: str, new: str) -> str:
    if DDL.count(old) != 1:
        raise RuntimeError(f"DDL anchor not unique: {old!r}")
    return DDL.replace(old, new)


def caught(rep, section: str, kind: str, key: str) -> bool:
    return any(k.startswith(kind) and key in d for k, d in rep.errors[section])


def case_check_too_narrow():
    rep = K.run(("domains",), ddl_text=ddl_sub("    min_level INTEGER NOT NULL,  -- <- quest_template.MinLevel",
                                                "    min_level INTEGER NOT NULL CHECK (min_level BETWEEN 0 AND 100),  -- <- quest_template.MinLevel"))
    return caught(rep, "domains", "CHECK narrower than the source", "quest_template.MinLevel")


def case_type_too_small():
    rep = K.run(("domains",), ddl_text=ddl_sub("    buy_price BIGINT NOT NULL,", "    buy_price INTEGER NOT NULL,"))
    return caught(rep, "domains", "type too small", "item_template.buy_price")


def case_varchar_too_short():
    rep = K.run(("domains",), ddl_text=ddl_sub("name VARCHAR(100) NOT NULL,  -- <- game_tele.name", "name VARCHAR(64) NOT NULL,  -- <- game_tele.name"))
    return caught(rep, "domains", "type too small", "game_tele.name")


def case_fk_type_mismatch():
    text = DDL.replace("CREATE TABLE creature (\n    guid BIGINT NOT NULL,", "CREATE TABLE creature (\n    guid INTEGER NOT NULL,", 1)
    assert text != DDL
    rep = K.run(("domains",), ddl_text=text)
    return caught(rep, "domains", "FK column type differs from its key", "creature.guid") or \
        caught(rep, "domains", "type too small", "creature.guid")


def case_rule_without_status():
    declared = dict(K.declared_rules())
    declared["R-TEST-LOSSY"] = "test: a rule nobody proved"
    rep = K.run(("rules",), declared=declared)
    return caught(rep, "rules", "rule without capability status", "R-TEST-LOSSY")


def case_bijection_fails():
    saved = K.PROOFS["R-POI-ICON"]

    def broken():                                   # 15 and 16 both -> 0: not injective
        seen = {}
        for x in range(32):
            y = 0 if x in (15, 16) else x + 1
            if y in seen:
                yield f"{x} and {seen[y]} -> {y}"
                return
            seen[y] = x
    K.PROOFS["R-POI-ICON"] = broken
    try:
        rep = K.run(("rules",))
    finally:
        K.PROOFS["R-POI-ICON"] = saved
    return caught(rep, "rules", "bijection fails on the source domain", "R-POI-ICON")


def case_unproven_application():
    saved = CAP.DETAILS["R-ORPHAN-REF"]
    CAP.DETAILS["R-ORPHAN-REF"] = ()                # the EquipmentId proof withdrawn: its applications are unproven
    try:
        rep = K.run(("rules",))
    finally:
        CAP.DETAILS["R-ORPHAN-REF"] = saved
    return caught(rep, "rules", "application of a non-bijective rule without a proof", "R-ORPHAN-REF")


def _coverage_with(table: str, column: str, status: str, target: str):
    cov = copy.deepcopy(K.load_coverage())
    for r in cov:
        if r["source_table"] == table and r["source_column"] == column:
            r["status"], r["target_or_reason"] = status, target
            return cov
    raise RuntimeError(f"{table}.{column} not in the coverage matrix")


def case_read_column_disappeared():
    rep = K.run(("reads",), coverage=_coverage_with("creature_template", "Faction", "kept", "creature_template.faction_gone"))
    return caught(rep, "reads", "column read by a core, its cmdb column is missing", "creature_template.Faction")


def case_used_column_dropped():
    rep = K.run(("reads",), coverage=_coverage_with("spell_template", "ManaPerSecondPerLevel", "dropped", "constante 0, 0 lecture C++"))
    return caught(rep, "reads", "column used by a core but dropped", "spell_template.ManaPerSecondPerLevel")


def case_flag_bit_not_representable():
    d = REGISTRY["creature_template.npc_flags"]
    key = next(k for k in d.legacy_map if k[0] == "w" and k[2] == 7)     # vendor bit of 3.3.5a, sent to the client
    saved = d.legacy_map.pop(key)
    try:
        rep = K.run(("flags",))
    finally:
        d.legacy_map[key] = saved
    return caught(rep, "flags", "bit reaching the client not representable", "creature_template.npc_flags w NpcFlags bit 7")


def case_reference_without_fk():
    rep = K.run(("refs",), ddl_text=ddl_sub("    FOREIGN KEY (condition_id) REFERENCES conditions (id),\n    FOREIGN KEY (worldstate_expression_id)",
                                             "    FOREIGN KEY (worldstate_expression_id)"))
    return caught(rep, "refs", "column used by a core as an id of a re-allocated table", "spawn_group.WorldState")


def case_broken_pin():
    saved = CAP.NULL_READ
    CAP.NULL_READ = saved[:-1] + (CAP.Pin(saved[-1].exp, saved[-1].path, saved[-1].line, "text that is not there"),)
    try:
        rep = K.run(("domains",))
    finally:
        CAP.NULL_READ = saved
    return caught(rep, "domains", "NULL-read proof no longer holds", "text that is not there")


CASES = [case_check_too_narrow, case_type_too_small, case_varchar_too_short, case_fk_type_mismatch, case_rule_without_status,
         case_bijection_fails, case_unproven_application, case_read_column_disappeared, case_used_column_dropped,
         case_flag_bit_not_representable, case_reference_without_fk, case_broken_pin]


def case_full_cls_fallback_reachable():
    """D41: a creature level without a CLS row would select the pre-CLS fallback (dropped by D7)."""
    import shutil
    import sqlite3
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        db = Path(d) / "cmdb.sqlite"
        shutil.copy(ROOT / "out/cmdb.sqlite", db)
        con = sqlite3.connect(db)
        row = con.execute("SELECT unit_class, min_level FROM creature_template WHERE (expansion_mask & 2) != 0 "
                          "ORDER BY entry LIMIT 1").fetchone()
        con.execute("PRAGMA foreign_keys = OFF")
        con.execute("DELETE FROM creature_classlevelstats WHERE unit_class = ? AND level = ?", row)
        con.commit()
        con.close()
        rep = K.Report(False)
        K.section_full_cls(rep, db)
    return caught(rep, "full_cls", "no CLS row", "creature")


CASES.append(case_full_cls_fallback_reachable)


def _full_cls_on_copy(sql: str, params=()):
    """Section full_cls on a copy of out/cmdb.sqlite altered by `sql`."""
    import shutil
    import sqlite3
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        db = Path(d) / "cmdb.sqlite"
        shutil.copy(ROOT / "out/cmdb.sqlite", db)
        con = sqlite3.connect(db)
        con.executescript(sql) if not params else con.execute(sql, params)
        con.commit()
        con.close()
        rep = K.Report(False)
        K.section_full_cls(rep, db, K.parse_ddl(DDL))
    return rep


def case_archived_read_without_capability():
    """D42: a column read by a core kept only in the archive needs a declared capability."""
    saved = CAP.ARCHIVED_READS.pop(("creature_template", "MinLevelHealth"))
    try:
        rep = K.run(("reads",))
    finally:
        CAP.ARCHIVED_READS[("creature_template", "MinLevelHealth")] = saved
    return caught(rep, "reads", "column read by a core, kept only in an archive", "creature_template.MinLevelHealth")


def case_override_column_missing():
    rep = K.run(("reads",), ddl_text=ddl_sub("    health_min BIGINT CHECK (health_min >= 0),", "")
                .replace("CHECK (health_min IS NOT NULL OR ", "CHECK ("))
    return caught(rep, "reads", "archived column whose capability column is missing", "creature_template.MinLevelHealth")


def case_dead_chain_broken():
    key = ("creature_template", "DamageVarianceOLD")
    saved = CAP.ARCHIVED_READS[key]
    CAP.ARCHIVED_READS[key] = CAP.Archived((), saved.proof, dead=("DamageVarianceOLD",))   # chain cut: the use shows
    try:
        rep = K.run(("reads",))
    finally:
        CAP.ARCHIVED_READS[key] = saved
    return caught(rep, "reads", "archived column claimed without effect, but used", "creature_template.DamageVarianceOLD")


def case_fallback_by_expansion():
    """D42 / D44: expansion -1 selects the fallback (exact availability); without an override covering its groups the
    check fails."""
    pick = "(SELECT entry FROM creature_template WHERE (expansion_mask & 2) != 0 ORDER BY entry LIMIT 1)"
    rep = _full_cls_on_copy(f"UPDATE creature_template SET expansion = -1 WHERE entry = {pick}; "
                            f"UPDATE creature_template_override SET expansion = -1 WHERE entry = {pick} AND expansion IS NOT NULL;")
    return caught(rep, "full_cls", "fallback reached without an override covering its groups", "t creature")


def case_source_fallback_without_override():
    """D44: a creature whose source selects the fallback (tbc-db Expansion = -1) loses its stats without its override
    row: the check must FAIL, not only report it."""
    rep = _full_cls_on_copy("DELETE FROM creature_cls_override WHERE creature_id = 16510")
    return caught(rep, "full_cls", "fallback reached without an override covering its groups", "t creature 16510")


def case_source_fallback_partly_covered():
    """D44: an override that leaves one column of a group taken from the old columns is not enough."""
    rep = _full_cls_on_copy("UPDATE creature_cls_override SET ranged_attack_power = NULL WHERE creature_id = 16510")
    return caught(rep, "full_cls", "fallback reached without an override covering its groups", "groups ['damage']")


def case_fallback_kept_not_bijective():
    """R-CLS-FALLBACK-KEPT: an override value that does not give back the source columns breaks the bijection."""
    import shutil
    import sqlite3
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        db = Path(d) / "cmdb.sqlite"
        shutil.copy(ROOT / "out/cmdb.sqlite", db)
        con = sqlite3.connect(db)
        con.execute("UPDATE creature_cls_override SET armor = armor + 1 WHERE creature_id = 16510")
        con.commit()
        con.close()
        bad = K._prove_cls_fallback_kept(db)
    return any("16510" in b for b in bad)


def case_projection_without_override():
    import cls as CLS
    saved = CLS.project

    def broken(e, info, table, override, *a, **kw):
        p = saved(e, info, table, override, *a, **kw)
        p.columns["HealthMultiplier"] = -1.0                 # fallback reached with no override
        return p
    CLS.project = broken
    try:
        rep = K.Report(False)
        K.section_full_cls(rep, ROOT / "out/cmdb.sqlite")
    finally:
        CLS.project = saved
    return caught(rep, "full_cls", "projection reaches the fallback without override", "creature")


def case_emulation_pin_changed():
    import cls as CLS
    saved = CLS.PINS
    CLS.PINS = saved[:-1] + ((saved[-1][0], saved[-1][1], saved[-1][2], "text that is not there"),)
    try:
        rep = K.Report(False)
        K.section_full_cls(rep, ROOT / "out/cmdb.sqlite")
    finally:
        CLS.PINS = saved
    return caught(rep, "full_cls", "C++ line transcribed by tools/cls.py changed", "text that is not there")


def case_override_accepted():
    """An override row is the explicit way to the fallback: no loss reported, the override is counted."""
    rep = _full_cls_on_copy("INSERT INTO creature_cls_override (creature_id, expansion_mask, health_min) "
                            "SELECT entry, expansion_mask, 1000 FROM creature_template ORDER BY entry LIMIT 1")
    return not rep.errors["full_cls"] and rep.stats["full_cls"]["  overrides"] > 0


CASES += [case_archived_read_without_capability, case_override_column_missing, case_dead_chain_broken,
          case_fallback_by_expansion, case_source_fallback_without_override, case_source_fallback_partly_covered,
          case_fallback_kept_not_bijective, case_projection_without_override,
          case_emulation_pin_changed, case_override_accepted]


def case_unread_table_named():
    """D71: a table declared never read, though its core reads it (creature_template is read by every core)."""
    CAP.UNREAD_TABLES["creature_template"] = "v"
    try:
        rep = K.run(("reads",))
    finally:
        del CAP.UNREAD_TABLES["creature_template"]
    return caught(rep, "reads", "table declared unread is named by its core", "v creature_template")


def case_unread_table_undeclared():
    """D71: a table its core never reads, no longer declared: its columns would be taken as meaningful there."""
    saved = CAP.UNREAD_TABLES.pop("quest_poi")
    try:
        rep = K.run(("reads",))
    finally:
        CAP.UNREAD_TABLES["quest_poi"] = saved
    return caught(rep, "reads", "source table unread by the core but not declared", "v quest_poi")


def case_dynamic_read_unpinned():
    """D71: a table read by a query built at run time, its pin gone: it would be taken as unread."""
    key = ("creature_template_classlevelstats", "t")
    saved = CAP.READ_DYNAMIC.pop(key)
    try:
        rep = K.run(("reads",))
    finally:
        CAP.READ_DYNAMIC[key] = saved
    return caught(rep, "reads", "source table unread by the core but not declared", "t creature_template_classlevelstats")


CASES += [case_unread_table_named, case_unread_table_undeclared, case_dynamic_read_unpinned]


def run() -> list[tuple[str, bool]]:
    base = K.run()
    clean = sum(len(v) for v in base.errors.values()) == 0
    out = [("current base is clean", clean)]
    for c in CASES:
        try:
            out.append((c.__name__[5:], bool(c())))
        except Exception as ex:                      # an anchor that moved is a failure of the counter-proof
            out.append((f"{c.__name__[5:]} ({type(ex).__name__}: {ex})", False))
    return out


def test_capability_check_catches_injected_losses():
    missed = [n for n, ok in run() if not ok]
    assert not missed, missed


if __name__ == "__main__":
    res = run()
    for name, ok in res:
        print(f"{'caught' if ok else 'MISSED'}  {name}")
    n = sum(ok for _, ok in res)
    print(f"counter-proof: {n}/{len(res)} cases")
    sys.exit(0 if n == len(res) else 1)
