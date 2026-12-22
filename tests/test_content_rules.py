#!/usr/bin/env python3
"""Proof and counter-proof of the content rules (tools/content_rules.py) and of the local client check
(tools/client_check.py).

    python3 -I tests/test_content_rules.py        # also under pytest (needs out/db.sqlite: tools/db.py build)

(a) wrong values, one per update: refused by tools/updates.py check, or accepted with a note for the reviewer;
    counter-proof: with the rules cut, all of them pass;
(b) what must pass: a correct change; a change of another column of a row that already holds an odd value (what the
    base held is not repeated); a game object with a respawn below 0 (not spawned, a real meaning);
(c) a link broken from the other side: the loot of a creature deleted;
(d) the client check: without a client database it is skipped; with one, a map, a faction and a model unknown to the
    client of the expansion are found, a value of the right expansion is not; a file missing from the database is
    said to be not checked; a database made from another client, or not a client database, is refused;
(e) with the code of the cores at hand (the conversion): the closed lists equal its constants.
"""
from __future__ import annotations

import re
import sqlite3
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "schema")]
import client_check as CC  # noqa: E402
import content_rules as CR  # noqa: E402
import updates as UP  # noqa: E402

BASE = ROOT / "out/db.sqlite"
SCRATCH = ROOT / "out/tmp"
HOGGER = "entry = 448"
SPAWN = "guid = (SELECT min(guid) FROM creature WHERE creature_id = 448)"


def up(table: str, change: str, where: str) -> str:
    return f"UPDATE {table} SET {change} WHERE {where};"


T = "creature_template"
# name: (SQL, 'refuse' or 'warn', a part of the message)
WRONG = {
    "level_min_above_max": (up(T, "min_level = 60, max_level = 10", HOGGER), "refuse", "min_level 60 is above max_level 10"),
    "level_negative": (up(T, "min_level = -5", HOGGER), "refuse", "min_level = -5"),
    "level_too_high": (up(T, "max_level = 5000", HOGGER), "refuse", "max_level = 5000"),
    "scale_negative": (up(T, "scale = -1", HOGGER), "refuse", "scale = -1"),
    "creature_type_unknown": (up(T, "creature_type = 77", HOGGER), "refuse", "creature_type = 77"),
    "creature_type_of_tbc_in_vanilla": (up(T + "_by_expansion", "creature_type = 13", HOGGER + " AND expansion_code = 'vanilla'"),
                                        "refuse", "[vanilla] entry 448: creature_type = 13"),
    "unit_class_unknown": (up(T, "unit_class = 3", HOGGER), "refuse", "unit_class = 3"),
    "rank_unknown": (up(T, "creature_rank = 9", HOGGER), "refuse", "creature_rank = 9"),
    "stand_state_unknown": (up(T, "stand_state = 55", HOGGER), "refuse", "stand_state = 55"),
    "gold_min_above_max": (up(T, "min_loot_gold = 500, max_loot_gold = 1", HOGGER), "refuse", "min_loot_gold 500"),
    "loot_unknown": (up(T, "loot_id = 99999999", HOGGER), "warn", "loot_id = 99999999 does not exist"),
    "model_without_info": (up("creature_model", "display_id = 9999999", "creature_id = 448"), "warn", "display_id = 9999999"),
    "position_outside": (up("creature", "pos_x = 999999", SPAWN), "refuse", "pos_x = 999999"),
    "orientation_odd": (up("creature", "orientation = 500", SPAWN), "warn", "orientation = 500"),
    "respawn_min_above_max": (up("creature", "respawn_min_sec = 900, respawn_max_sec = 10", SPAWN), "refuse", "respawn_min_sec 900"),
    "spawn_mask_empty": (up("creature", "spawn_mask = 0", SPAWN), "warn", "spawn_mask = 0"),
    "quality_unknown": (up("item_template", "quality = 12", "entry = 25"), "refuse", "quality = 12"),
    "heirloom_in_vanilla": (up("item_template_by_expansion", "quality = 7", "entry = 25 AND expansion_code = 'vanilla'"),
                            "refuse", "[vanilla] entry 25: quality = 7"),
    "quest_method_unknown": (up("quest_template", "method = 9", "entry = 783"), "refuse", "method = 9"),
    "quest_spell_unknown": (up("quest_template", "src_spell_id = 9999999", "entry = 783"), "warn", "src_spell_id = 9999999"),
    "loot_count_min_above_max": (up("loot_item", "min_count = 9, max_count = 2", "loot_type = 'creature' AND loot_id = 448"),
                                 "refuse", "min_count 9 is above max_count 2"),
    "chance_above_100": (up("loot_item", "chance = 140", "loot_type = 'creature' AND loot_id = 448"), "warn", "chance = 140"),
    "loot_deleted": ("DELETE FROM loot_item WHERE loot_type = 'creature' AND loot_id = 448;\n"
                     "DELETE FROM loot_reference_link WHERE loot_type = 'creature' AND loot_id = 448;", "warn",
                     "entry 448: loot_id = 448 does not exist"),
    "condition_type_unused": (up("conditions", "condition_type = 24", "id = (SELECT min(id) FROM conditions WHERE condition_type = 7)"),
                              "refuse", "condition_type = 24"),
}
RIGHT = {
    "correct_level": up(T, "min_level = 10, max_level = 12", HOGGER),
    "odd_value_already_there": up(T, "speed_walk = 1.25", "entry = 17965"),        # stand_state 255 in WotLK
    "object_not_spawned": up("gameobject", "respawn_min_sec = -90, respawn_max_sec = -90",
                             "guid = (SELECT min(guid) FROM gameobject WHERE respawn_min_sec > 0)"),
}


def _check(d: Path, name: str, sql: str, rules: bool = True, out: Path | None = None) -> dict:
    f = d / f"{name}.sql"
    f.write_text(sql + "\n", encoding="utf-8")
    return UP.check(f, BASE, out_base=out, audit=False, verbose=False, rules=rules)


def run_case(name: str) -> list[str]:
    tempfile.tempdir = str(SCRATCH)
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        if name in RIGHT:
            res = _check(d, name, RIGHT[name])
            return [] if res["accepted"] and not res["notes"] else [f"{name}: {res['reasons'] + res['warnings']}"]
        sql, level, text = WRONG[name]
        res, bad = _check(d, name, sql), []
        where = res["reasons"] if level == "refuse" else res.get("notes", [])
        if res["accepted"] != (level == "warn") or not any(text in x for x in where):
            bad.append(f"{name}: expected {level} {text!r}: accepted {res['accepted']}, {res['reasons'] + res['warnings']}")
        cut = _check(d, name, sql, rules=False)
        if not cut["accepted"] or any(text in w for w in cut["warnings"]):
            bad.append(f"{name}: found by another check, the case proves nothing about the rules: {cut['reasons']}")
        return bad


def fake_client(path: Path, builds=((1, 5875), (2, 8606), (4, 12340))) -> Path:
    """An invented client database: the numbers the test needs, nothing of the game."""
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE meta_expansion (expansion_mask INTEGER, code TEXT, client_build INTEGER)")
    conn.executemany("INSERT INTO meta_expansion VALUES (?, 'x', ?)", builds)
    for name, rows in {"map": [(0, 7), (1, 7), (530, 6)], "faction_template": [(20, 7)],
                       "creature_display_info": [(384, 7), (77, 4)]}.items():
        conn.execute(f"CREATE TABLE dbc_{name} (ID INTEGER, expansion_mask INTEGER)")
        conn.executemany(f"INSERT INTO dbc_{name} VALUES (?, ?)", rows)
    conn.commit()
    conn.close()
    return path


def run_client() -> list[str]:
    tempfile.tempdir = str(SCRATCH)
    bad = []
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        client, after = fake_client(d / "client.sqlite"), d / "after.sqlite"
        res = _check(d, "elsewhere", "\n".join([
            up("creature", "map_id = 530", SPAWN), up(T, "faction = 99999", HOGGER),
            up("creature_model", "display_id = 77", "creature_id = 448")]), out=after)
        if not res["accepted"]:
            return [f"client: the update is refused without a client: {res['reasons']}"]
        got = {(f.table, f.expansion, f.values[0]) for f in CC.compare(client, BASE, after)}
        with CR.CmdbReader(after) as rd:
            present = {b for b in CR.CODE if rd.rows("creature", b, SPAWN)}
            template = {b for b in CR.CODE if rd.rows(T, b, HOGGER)}
        want = ({("creature", b, ("map_id", 530)) for b in present & {CR.V}}
                | {(T, b, ("faction", 99999)) for b in template}
                | {("creature_model", b, ("display_id", 77)) for b in template & {CR.V, CR.T}})
        if got != want or CR.V not in present:
            bad.append(f"client: found {sorted(got)}, expected {sorted(want)}")
        gone = " ".join(CC.not_checked(CC.load(client)))
        if "emotes" not in gone or "faction_template" in gone:
            bad.append(f"client: files not checked: {gone}")
        for name, path in {"other client": fake_client(d / "other.sqlite", ((1, 6005),)), "not a client": BASE}.items():
            try:
                CC.load(path)
                bad.append(f"client: {name} accepted")
            except CC.ClientError:
                pass
        try:
            CC.find(str(d / "missing.sqlite"))
            bad.append("client: a missing database given by its path is accepted")
        except CC.ClientError:
            pass
        with CR.CmdbReader(BASE) as rd:                       # every column named exists
            for tables in CC.REFERENCES.values():
                for t, cols in tables.items():
                    bad += [f"client: no column {t}.{c}" for c in cols.split() if c not in rd.columns(t)]
    return bad


# constant of the cores -> (table, column) whose closed list has that many values from 0
CONSTANTS = {"MAX_ITEM_CLASS": ("item_template", "item_class"), "MAX_ITEM_QUALITY": ("item_template", "quality"),
             "MAX_INVTYPE": ("item_template", "inventory_type"), "MAX_BIND_TYPE": ("item_template", "bonding"),
             "MAX_SHEATHETYPE": ("item_template", "sheath"), "MAX_ITEM_MOD": ("item_stat", "stat_type"),
             "MAX_REPUTATION_RANK": ("item_template", "required_reputation_rank"),
             "MAX_GAMEOBJECT_TYPE": ("gameobject_template", "go_type"), "MAX_TRAINER_TYPE": (T, "trainer_type"),
             "MAX_SHEATH_STATE": (T, "sheath_state")}


def run_constants() -> list[str]:
    bad = []
    for b, code in CR.CODE.items():
        trees = sorted((ROOT / "out/trees").glob(f"{code}-core-*/src/game"))
        if not trees:
            continue                                          # no code of the cores here: nothing to compare with
        text = "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in trees[0].rglob("*.h"))
        const = {m[1]: int(m[2]) for m in re.finditer(r"#define\s+(\w+)\s+(\d+)\b", text)}
        for name, (table, col) in CONSTANTS.items():
            (rule,) = [r for r in CR.RULES if r.table == table and r.columns == (col,)]
            n = next(n for n in range(200) if rule.bad({col: n}, b))
            if const.get(name) != n:
                bad.append(f"{code}: {table}.{col} accepts 0 to {n - 1}, {name} = {const.get(name)}")
        if const.get("DEFAULT_MAX_CREATURE_LEVEL") != CR.CREATURE_LEVEL[b]:
            bad.append(f"{code}: creature level {CR.CREATURE_LEVEL[b]}, core {const.get('DEFAULT_MAX_CREATURE_LEVEL')}")
    return bad


def _work(job: str) -> list[str]:
    return {"client": run_client, "constants": run_constants}.get(job, lambda: run_case(job))()


def run(jobs: int = 6) -> list[str]:
    SCRATCH.mkdir(parents=True, exist_ok=True)
    names = ["client", "constants", *RIGHT, *WRONG]
    with ProcessPoolExecutor(jobs) as ex:
        return [p for r in ex.map(_work, names) for p in r]


def test_content_rules():
    assert run() == []


if __name__ == "__main__":
    probs = run()
    print("\n".join(probs) or f"content rules OK: {len(WRONG)} wrong values caught (and missed with the rules cut), "
                              f"{len(RIGHT)} correct ones accepted, client check")
    sys.exit(1 if probs else 0)
