#!/usr/bin/env python3
"""Proof and counter-proof of the comparison with the client caches (tools/client_cache.py).

    python3 -I tests/test_client_cache.py        # also under pytest (needs out/db.sqlite: tools/db.py build)

The cache files are invented here from the rows of the database (nothing of a game client): (a) a cache equal to the
database gives no difference, in the three expansions, in the layouts of an early and a late build; (b) each value changed
in the cache is found, alone, with its build, and said stable or changed between builds; (c) an entry unknown to the
database is found; (d) a cut file, a wrong field order, another language and another build are not used.
"""
from __future__ import annotations

import struct
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
import client_cache as CC  # noqa: E402
from cmdb_read import CmdbReader  # noqa: E402

BASE = ROOT / "out/db.sqlite"


def u(*v) -> bytes:
    return b"".join(struct.pack("<f", x) if isinstance(x, float) else struct.pack("<I", int(x or 0) & 0xFFFFFFFF) for x in v)


def s(*v) -> bytes:
    return b"".join((x or "").encode() + b"\0" for x in v)


def wdb(build: int, recs: dict[int, bytes], lang: str = "enUS", header: int = 20) -> bytes:
    head = b"XXXX" + struct.pack("<I", build) + lang[::-1].encode()
    return head + b"\1" * (header - len(head)) + b"".join(struct.pack("<II", i, len(d)) + d for i, d in recs.items()) + b"\0" * 8


def creature(r: dict, e: str, build: int) -> bytes:
    names = s(r["name"], "", "", "", r["subname"])
    head = u(r["CreatureTypeFlags"], r["creature_type"], r["family"], r["creature_rank"])
    m = r["model_order"]
    if e == "vanilla":
        return names + head + (u(0) if build < 4735 else u(0, r["pet_spell_data_id"])) + u(m[0]) + struct.pack("<H", r["Civilian"])
    if e == "tbc" and build < 7125:
        return names + head + u(0, r["pet_spell_data_id"], m[0]) + u(float(r["health_multiplier"]), float(r["power_multiplier"])) + b"\0\1"
    out = names + s(r["icon_name"]) + head
    out += u(r["kill_credit_1"], r["kill_credit_2"]) if e == "wotlk" else u(0, r["pet_spell_data_id"])
    out += u(*(m + [0] * 4)[:4]) + u(float(r["health_multiplier"]), float(r["power_multiplier"])) + bytes([r["racial_leader"]])
    return out + (u(*(sorted(r["quest_items"]) + [0] * 6)[:6], r["movement_info_id"]) if e == "wotlk" else b"")


def gameobject(r: dict, e: str, build: int) -> bytes:
    out = u(r["go_type"], r["display_id"]) + s(r["name"], "", "", "")
    if e == "vanilla":
        return out + (s(r["icon_name"]) + u(*[7] * 24) if build >= 5595 else u(*[7] * 16))
    out += s(r["icon_name"], "", "") + u(*[7] * 24) + (u(float(r["size"])) if build >= 8606 else b"")
    return out + (u(*(sorted(r["quest_items"]) + [0] * 6)[:6]) if e == "wotlk" else b"")


def quest(r: dict, e: str, build: int) -> bytes:              # TBC 2.4 only
    pairs = lambda v, n: u(*[x for p in (list(v) + [(0, 0)] * n)[:n] for x in p])
    out = u(r["entry"], r["method"], r["quest_level"], r["zone_or_sort"], r["quest_type"], r["suggested_players"],
            r["rep_objective_faction"], r["rep_objective_value"], 0, 0, r["next_quest_in_chain"], r["reward_or_required_money"],
            r["reward_money_max_level"], r["reward_spell_id"], r["reward_spell_cast_id"], 0, r["src_item_id"], r["QuestFlags"],
            r["char_title_id"])
    out += pairs(r["rewards"], 4) + pairs(r["choices"], 6) + u(r["point_map_id"], float(r["point_x"]), float(r["point_y"]), r["point_opt"])
    out += s(r["title"], r["objectives"], r["details"], r["end_text"])
    goals, items = (list(r[k]) + [(0, 0)] * 4 for k in ("goals", "required_items"))
    for (g, n), (i, c) in list(zip(goals, items))[:4]:
        out += u(-g | 0x80000000 if g < 0 else g, n, i, c)
    return out + s(*r["goal_texts"])


def item(r: dict, e: str, build: int) -> bytes:               # TBC 2.4.3 and Vanilla 1.12
    out = u(r["item_class"], r["item_subclass"]) + (u(-1) if e == "tbc" else b"") + s(r["name"], "", "", "")
    out += u(*(r[c] for c in ("display_id", "quality", "Flags", "buy_price", "sell_price", "inventory_type", "AllowableClass",
                              "AllowableRace", "item_level", "required_level", "required_skill", "required_skill_rank",
                              "required_spell_id", "required_honor_rank", "required_city_rank", "required_reputation_faction",
                              "required_reputation_rank", "max_count", "stackable", "container_slots")))
    out += u(*[x for p in (list(r["stats"]) + [(0, 0)] * 10)[:10] for x in p])
    out += b"".join(u(float(a), float(b), c) for a, b, c in (list(r["damage"]) + [(0.0, 0.0, 0)] * 5)[:5])
    out += u(r["armor"], *r["resistances"], r["delay_ms"], r["ammo_type"], float(r["ranged_mod_range"]))
    out += b"".join(u(a, b, c, -1, 0, -1) for a, b, c in (list(r["spells"]) + [(0, 0, 0)] * 5)[:5])
    out += u(r["bonding"]) + s(r["description"])
    out += u(*(r[c] for c in ("page_text_id", "language_id", "page_material", "start_quest_id", "lock_id", "material", "sheath",
                              "random_property") + (("random_suffix",) if e == "tbc" else ()) +
               ("block", "item_set", "max_durability", "area_id")))
    if e == "vanilla":                                        # 1.12: bag family then map; the reader names them itself
        return out + u(r["map_id"], r["BagFamily"])
    sockets = (list(r["sockets"]) + [0] * 3)[:3]
    return out + u(r["map_id"], r["BagFamily"], r["totem_category"], *[x for c in sockets for x in (c, 0)], r["socket_bonus"],
                   r["gem_properties"], r["required_disenchant_skill"], float(r["armor_damage_modifier"]), r["duration"])


WRITE = {"creature": ("creaturecache", creature), "gameobject": ("gameobjectcache", gameobject),
         "quest": ("questcache", quest), "item": ("itemcache", item)}
# (expansion, kind, build): each layout proven here
CASES = [("vanilla", "creature", 4695), ("vanilla", "creature", 5595), ("tbc", "creature", 6803), ("tbc", "creature", 8606),
         ("wotlk", "creature", 11159), ("vanilla", "gameobject", 5086), ("vanilla", "gameobject", 5595),
         ("tbc", "gameobject", 7799), ("tbc", "gameobject", 8606), ("wotlk", "gameobject", 11159), ("tbc", "quest", 8606),
         ("tbc", "item", 8606), ("vanilla", "item", 5595)]
CHANGE = {"creature": ("creature_rank", 3), "gameobject": ("display_id", 77), "quest": ("quest_type", 62), "item": ("item_level", 999)}


def usable(kind: str, r: dict) -> bool:
    if kind == "creature":
        return bool(r["model_order"]) and r["creature_rank"] != 3 and not r["racial_leader"]
    if kind == "quest":
        return bool(r["title"]) and r["quest_type"] != 62 and len(r["goals"]) <= 4 and not r["QuestFlags"] & CC.HIDDEN_REWARDS
    return bool(r["name"])


def read(d: Path, name: str, data: bytes):
    p = d / f"{name}.wdb"
    p.write_bytes(data)
    return CC.read_file(p)


def run_group(group: tuple[str, str]) -> list[str]:
    bad = []
    with tempfile.TemporaryDirectory() as tmp, CmdbReader(BASE) as rd:
        d, db = Path(tmp), {}
        for e, kind, build in (c for c in CASES if c[:2] == group):
            label = f"{e} {kind} {build}"
            ours = db.setdefault((e, kind), CC.database(rd, e, kind))
            entries = [i for i, r in sorted(ours.items()) if usable(kind, r)][:1200:4]
            name, write = WRITE[kind]
            recs = {i: write(ours[i], e, build) for i in entries}
            got = read(d, name, wdb(build, recs))
            if not isinstance(got, tuple):
                bad.append(f"{label}: not read: {got}")
                continue
            if got[:3] != (build, e, kind) or len(got[3]) != len(entries):
                bad.append(f"{label}: read as {got[:3]}, {len(got[3])} of {len(entries)} records")
            seen = {i: {build: v} for i, v in got[3].items()}
            diff, counted = CC.compare(rd, e, kind, seen)
            if diff or not counted:
                bad.append(f"{label}: {len(diff)} differences with itself, e.g. {diff[:2]}")
            col, value = CHANGE[kind]                         # one value changed: found alone, stable then changed
            one, two = entries[3], entries[7]
            changed = dict(recs)
            for i in (one, two):
                changed[i] = write({**ours[i], col: value}, e, build)
            new = read(d, name, wdb(build, changed, "enGB"))[3]
            diff, _ = CC.compare(rd, e, kind, {one: {build: new[one]}, two: {build - 1: got[3][two], build: new[two]}})
            want = [(col, i, str(value), build, st) for i, st in ((one, "stable"), (two, "changed"))]
            if [(x["column"], x["entry"], x["official"], x["build"], x["state"]) for x in diff] != want:
                bad.append(f"{label}: found {diff}, expected {want}")
            diff, _ = CC.compare(rd, e, kind, {999_999_999: {build: got[3][one]}})
            if [x["column"] for x in diff] != ["(absent)"]:
                bad.append(f"{label}: an entry unknown to the database is not found: {diff}")
            for what, data in {"a cut file": wdb(build, recs)[:-40], "records three bytes short": wdb(build, {i: x[:-3] for i, x in recs.items()}),
                               "fields shifted": wdb(build, {i: u(1) + x for i, x in recs.items()}),
                               "another language": wdb(build, recs, "frFR")}.items():
                if isinstance(read(d, name, data), tuple):
                    bad.append(f"{label}: {what} is used")
            if read(d, name, wdb(20_000, recs)) is not None:
                bad.append(f"{label}: a build of no expansion is used")
    return bad


def run(jobs: int = 6) -> list[str]:
    with ProcessPoolExecutor(jobs) as ex:
        return [x for r in ex.map(run_group, dict.fromkeys(c[:2] for c in CASES)) for x in r]


def test_client_cache():
    assert run() == []


if __name__ == "__main__":
    probs = run()
    print("\n".join(probs) or f"client caches OK: {len(CASES)} layouts read, equal to the database, changes found, bad files not used")
    sys.exit(1 if probs else 0)
