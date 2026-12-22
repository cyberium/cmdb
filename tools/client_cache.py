"""What the official servers answered, kept by the game clients, compared with the database. A local check.

    python3 -I tools/client_cache.py [--caches DIR] [--base out/db.sqlite] [--expansion vanilla|tbc|wotlk]
                                     [--only item,quest] [-n 5] [--out out/client-cache]

A game client keeps the answers of the server about items, creatures, game objects, quests and pages in its cache files
(WDB/*.wdb). Caches of clients that played on the official servers are therefore a source for these tables. They are
not in this repository: put them, or a link to their folder, at `client/caches`, or name it with --caches or the
variable CMDB_CLIENT_CACHES. Every *.wdb below is read, whatever its folder; the build is in the file. Without them
nothing is compared and the command succeeds.

Reading: a file is used only when exactly one layout of its expansion reads its records to their last byte, with
values that a record can have (a damaged record, less than one in a thousand, is dropped). The others are
listed, never guessed. Only the English texts are compared.

Comparing: each value of the database, as the server of the expansion sends it (flags in the numbers of the client),
with the value of the newest build seen for that entity. A line of the report gives both, the builds that have the
official value, and `stable` (every build seen agrees) or `changed` (the game changed it between patches: a cache older
than 1.12.1, 2.4.3 or 3.3.5a then proves little). A difference is something to understand, not a correction to apply: a
value may be computed by the official server, or mean something else there.

Output: a summary, and one file <expansion>.tsv with every difference.
"""
from __future__ import annotations

import argparse
import itertools
import os
import re
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
from cmdb_read import CmdbReader  # noqa: E402
from schema import flags as FLAGS  # noqa: E402

DEFAULT = ROOT / "client/caches"
EXPANSIONS = {"vanilla": (1, 5875), "tbc": (6000, 8606), "wotlk": (9183, 12340)}     # released builds, first and last
KINDS = {"itemcache": "item", "creaturecache": "creature", "gameobjectcache": "gameobject", "questcache": "quest",
         "pagetextcache": "page"}
ENGLISH = {"enUS", "enGB"}
HIDDEN_REWARDS = 0x200                 # quest flag: the server hides the rewards from this answer


class Bad(ValueError):
    """The bytes do not follow the layout."""


class Bytes:
    def __init__(self, data: bytes) -> None:
        self.d, self.o = data, 0

    def _num(self, fmt: str, size: int):
        if self.o + size > len(self.d):
            raise Bad("too short")
        v, = struct.unpack_from(fmt, self.d, self.o)
        self.o += size
        return v

    def u(self) -> int:
        return self._num("<I", 4)

    def i(self) -> int:
        return self._num("<i", 4)

    def f(self) -> float:
        return round(self._num("<f", 4), 5)

    def b(self) -> int:
        return self._num("<B", 1)

    def h(self) -> int:
        return self._num("<H", 2)

    def s(self) -> str:
        e = self.d.find(b"\0", self.o)
        if e < 0:
            raise Bad("text without end")
        try:
            v = self.d[self.o:e].decode("utf-8")
        except UnicodeDecodeError:
            raise Bad("not a text") from None
        if any(ord(c) < 32 and c not in "\r\n\t" for c in v):
            raise Bad("not a text")
        self.o = e + 1
        return v

    def end(self) -> None:
        if self.o != len(self.d):
            raise Bad(f"{len(self.d) - self.o} bytes left")


# ------------------------------------------------------------------ layouts: (record, expansion, options) -> values

def item(r: Bytes, e: str, o: dict) -> dict:
    v = {"item_class": r.u(), "item_subclass": r.u()}
    if o.get("sound"):
        r.i()
    v["name"] = r.s()
    for _ in range(3):
        r.s()
    v.update(display_id=r.u(), quality=r.u(), Flags=r.u())
    if o.get("flags2"):
        v["Flags2"] = r.u()
    v.update(buy_price=r.u(), sell_price=r.u(), inventory_type=r.u(), AllowableClass=r.i(), AllowableRace=r.i())
    for c in ("item_level", "required_level", "required_skill", "required_skill_rank", "required_spell_id",
              "required_honor_rank", "required_city_rank", "required_reputation_faction", "required_reputation_rank"):
        v[c] = r.u()
    v.update(max_count=r.i(), stackable=r.i(), container_slots=r.u())
    stats = r.u() if e == "wotlk" else 10
    if stats > 10:
        raise Bad("more than 10 stats")
    v["stats"] = tuple(sorted(x for x in ((r.u(), r.i()) for _ in range(stats)) if x[1]))
    if e == "wotlk":
        v.update(scaling_stat_distribution=r.u(), scaling_stat_value=r.u())
    v["damage"] = tuple(x for x in ((r.f(), r.f(), r.u()) for _ in range(2 if e == "wotlk" else 5)) if x[0] or x[1])
    v["armor"] = r.i()
    v["resistances"] = tuple(r.i() for _ in range(6))
    v.update(delay_ms=r.u(), ammo_type=r.u())
    if o.get("ranged", True):
        v["ranged_mod_range"] = r.f()
    spells = []
    for _ in range(5):
        spells.append((r.u(), r.u(), r.i()))
        r.i(), r.u(), r.i()                     # cooldowns: the server fills them from the spell
    v["spells"] = tuple(x for x in spells if x[0] not in (0, 2**32 - 1))
    v.update(bonding=r.u(), description=r.s(), page_text_id=r.u(), language_id=r.u(), page_material=r.u(),
             start_quest_id=r.u(), lock_id=r.u(), material=r.i(), sheath=r.u(), random_property=r.u())
    if e != "vanilla":
        v["random_suffix"] = r.u()
    v.update(block=r.u(), item_set=r.u(), max_durability=r.u(), area_id=r.u())
    if o.get("map", True):
        v["map_id"] = r.u()
    if o.get("bag", True):
        v["BagFamily"] = r.u()
    if e != "vanilla":
        v["totem_category"] = r.u()
        sockets = [(r.u(), r.u()) for _ in range(3)]
        v["sockets"] = tuple(c for c, _ in sockets if c)
        v.update(socket_bonus=r.u(), gem_properties=r.u())
        for _ in range(o.get("extra", 0)):       # an extended cost, and one number more from 2.3: no column for them
            r.u()
        v["required_disenchant_skill"] = r.i()
        if o.get("armor_mod", True):
            v["armor_damage_modifier"] = r.f()
    if o.get("duration"):
        v["duration"] = r.u()
    if o.get("limit"):
        v["item_limit_category"] = r.u()
    if o.get("holiday"):
        v["holiday_id"] = r.u()
    return v


def creature(r: Bytes, e: str, o: dict) -> dict:
    v = {"name": r.s()}
    for _ in range(3):
        r.s()
    v["subname"] = r.s()
    if o.get("icon"):
        v["icon_name"] = r.s()
    v.update(CreatureTypeFlags=r.u(), creature_type=r.u(), family=r.u(), creature_rank=r.u())
    after = [r.u() for _ in range(o.get("after", 2))]          # one of them alone: its meaning is not known
    if o.get("credit"):
        v.update(kill_credit_1=after[0], kill_credit_2=after[1])
    elif len(after) == 2:
        v["pet_spell_data_id"] = after[1]
    models = [m for m in (r.u() for _ in range(1 if e == "vanilla" else o.get("models", 4))) if m]
    if e == "vanilla" or o.get("models", 4) == 1:
        v["first_model"] = models[0] if models else 0           # the first model only, before 2.2
    else:
        v["models"] = frozenset(models)
    if e == "vanilla":
        v["Civilian"] = r.h()
        return v
    v.update(health_multiplier=r.f(), power_multiplier=r.f(), racial_leader=None if o.get("leader2") else r.b())
    if o.get("leader2"):
        r.h()                                   # two flags in one, before 2.3: not compared
    if o.get("items"):
        v["quest_items"] = frozenset(m for m in (r.u() for _ in range(o["items"])) if m)
    if o.get("movement"):
        v["movement_info_id"] = r.u()
    return v


def gameobject(r: Bytes, e: str, o: dict) -> dict:
    v = {"go_type": r.u(), "display_id": r.u(), "name": r.s()}
    for _ in range(3):
        r.s()
    if o.get("icon", True):
        v["icon_name"] = r.s()
    if e != "vanilla":
        v["cast_bar_caption"] = r.s()
        r.s()
    v["data"] = tuple(r.i() for _ in range(o.get("data", 24)))
    if e != "vanilla" and o.get("size", True):
        v["size"] = r.f()
    if o.get("items"):
        v["quest_items"] = frozenset(m for m in (r.u() for _ in range(o["items"])) if m)
    return v


def quest(r: Bytes, e: str, o: dict) -> dict:
    v = {"id": r.u(), "method": r.u(), "quest_level": r.i()}
    if o.get("min_level"):
        v["min_level"] = r.u()
    v.update(zone_or_sort=r.i(), quest_type=r.u())
    if e != "vanilla":
        v["suggested_players"] = r.u()
    v.update(rep_objective_faction=r.u(), rep_objective_value=r.i())
    r.u(), r.u()
    v["next_quest_in_chain"] = r.u()
    if o.get("xp"):
        v["reward_xp_id"] = r.u()
    v.update(reward_or_required_money=r.i(), reward_money_max_level=r.u(), reward_spell_id=r.u())
    if e != "vanilla":
        if o.get("spell_cast", True):
            v["reward_spell_cast_id"] = r.i()
        r.u()                                   # honor: computed for the level of the player
    if o.get("honor"):
        v["reward_honor_multiplier"] = r.f()
    v.update(src_item_id=r.u(), QuestFlags=r.u())
    if o.get("title"):
        v["char_title_id"] = r.u()
    if o.get("slain"):
        v.update(players_slain=r.u(), bonus_talents=r.u())
    if o.get("arena"):
        r.u(), r.u()
    v["rewards"] = tuple(sorted(x for x in ((r.u(), r.u()) for _ in range(4)) if x[0]))
    v["choices"] = tuple(sorted(x for x in ((r.u(), r.u()) for _ in range(6)) if x[0]))
    if o.get("reputation"):
        f = [r.u() for _ in range(5)]
        ids, values = [r.i() for _ in range(5)], [r.i() for _ in range(5)]
        v["reputations"] = tuple(sorted(x for x in zip(f, ids, values) if x[0]))
    v.update(point_map_id=r.u(), point_x=r.f(), point_y=r.f(), point_opt=r.u())
    v.update(title=r.s(), objectives=r.s(), details=r.s(), end_text=r.s())
    if o.get("completed"):
        v["completed_text"] = r.s()
    goals, items = [], []
    for _ in range(4):
        goals.append((r.u(), r.u()))
        if e != "wotlk":
            items.append((r.u(), r.u()))
        else:
            r.u()
            if o.get("source_count"):
                r.u()
    if e == "wotlk":
        items = [(r.u(), r.u()) for _ in range(o["items"])]
    v["goals"] = tuple(sorted((-(g & 0x7FFFFFFF) if g & 0x80000000 else g, n) for g, n in goals if g))
    v["required_items"] = tuple(sorted(x for x in items if x[0]))
    v["goal_texts"] = tuple(r.s() for _ in range(4))
    return v


def page(r: Bytes, e: str, o: dict) -> dict:
    return {"text": r.s(), "next_page_id": r.u()}


# The fields that a patch added: every combination is tried, and exactly one must read the whole file.
OPTIONS = {
    "item": {"vanilla": {"map": (True, False), "ranged": (True, False), "bag": (True, False)},
             "tbc": {"sound": (True,), "extra": (0, 1, 2), "armor_mod": (True, False), "duration": (True, False)},
             "wotlk": {"sound": (True,), "flags2": (True, False), "extra": (0, 1, 2), "duration": (True,), "limit": (True, False),
                       "holiday": (True, False)}},
    "creature": {"vanilla": {"after": (2, 1)}, "tbc": {"icon": (True, False), "models": (4, 1), "leader2": (True, False)},
                 "wotlk": {"icon": (True,), "after": (2, 1), "items": (6, 4, 0), "movement": (True, False)}},
    "gameobject": {"vanilla": {"icon": (True, False), "data": (24, 16)}, "tbc": {"size": (True, False)}, "wotlk": {"items": (6, 4, 0)}},
    "quest": {"vanilla": {},
              "tbc": {"spell_cast": (True, False), "title": (True, False)},
              "wotlk": {"min_level": (True, False), "xp": (True, False), "honor": (True, False),
                        "title": (True,), "slain": (True,), "arena": (True, False), "reputation": (True, False),
                        "completed": (True, False), "source_count": (True, False), "items": (6, 5, 4)}},
    "page": {"vanilla": {}, "tbc": {}, "wotlk": {}},
}
PARSE = {"item": item, "creature": creature, "gameobject": gameobject, "quest": quest, "page": page}


def known(kind: str, e: str, build: int) -> dict:
    """The fields of the items of TBC, by build: seen on the caches of 23 builds, 6299 to 8606."""
    if (kind, e) != ("item", "tbc"):
        return {}
    return {"extra": 1 if build < 7382 else 2 if build < 8089 else 0, "armor_mod": build >= 6592, "duration": build >= 8209}


CREDIT_BUILD = 9767                    # 3.1.0: two kill credits where the pet spells were, same length


def plausible(kind: str, entry: int, v: dict) -> bool:
    """Can these be the values of a record? A wrong layout may read a record to its end: its values then are noise."""
    if any(isinstance(x, float) and not (x == 0 or 1e-5 < abs(x) < 1e7) for x in v.values()):    # NaN included
        return False
    if kind == "item":
        return (bool(v["name"]) and v["item_class"] <= 16 and v["quality"] <= 7 and v["inventory_type"] <= 28
                and v["bonding"] <= 5 and v.get("duration", 0) < 10**8 and v.get("socket_bonus", 0) < 10**4
                and -1 <= v.get("required_disenchant_skill", 0) <= 500 and all(c <= 15 for c in v.get("sockets", ())))
    if kind == "creature":
        return v["creature_rank"] <= 5 and v["creature_type"] <= 13 and v["racial_leader" if "racial_leader" in v else "creature_type"] in (None, *range(14))
    if kind == "gameobject":
        return v["go_type"] <= 35
    if kind == "quest":
        return (v["id"] == entry and bool(v["title"]) and v["method"] <= 3 and -1 <= v["quest_level"] <= 100 and v["quest_type"] <= 100
                and v["point_opt"] <= 100 and v.get("char_title_id", 0) <= 200
                and all(n < 10**6 for _, n in v["goals"] + v["required_items"] + v["rewards"] + v["choices"]))
    return True


def records(data: bytes) -> list[tuple[int, bytes]] | None:
    """[(entry, record)] of a cache file: a header (16 to 24 bytes), then entry, size, record, up to 0, 0."""
    best = None
    for header in (24, 20, 16):
        out, o = [], header
        while o + 8 <= len(data):
            entry, size = struct.unpack_from("<II", data, o)
            o += 8
            if entry == 0 and size == 0:
                break
            out.append((entry, data[o:o + size]))
            o += size
        if o == len(data) and (best is None or len(out) > len(best)):
            best = out
    return best


def read_file(path: Path) -> tuple[int, str, str, dict[int, dict]] | str | None:
    """(build, expansion, kind, {entry: values}); None: not a file of these tables or builds; a text: why it is not
    used."""
    kind = KINDS.get(path.stem.lower())
    data = path.read_bytes()
    if kind is None or len(data) < 16:
        return None
    build = struct.unpack_from("<I", data, 4)[0]
    e = next((x for x, (a, b) in EXPANSIONS.items() if a <= build <= b), None)
    if e is None:
        return None
    lang = data[8:12][::-1].decode("latin-1")
    if lang not in ENGLISH:
        return f"language {lang}"
    recs = records(data)
    if recs is None:
        return "not a list of records"
    recs = [(i, d) for i, d in recs if d]            # no record: the server did not know the entry
    if not recs:
        return None
    options = OPTIONS[kind][e]
    good = []
    for combo in itertools.product(*options.values()):
        opt, out = dict(zip(options, combo)), {}
        if any(opt[k] != v for k, v in known(kind, e, build).items()):
            continue
        if opt.get("map") and not opt.get("bag", True):
            continue                                      # the map came last (1.12), after the bag family
        if kind == "creature" and opt.get("after") == 2 and build >= CREDIT_BUILD:
            opt["credit"] = True
        broken = 0
        for i, d in recs:
            r = Bytes(d)
            try:
                v = PARSE[kind](r, e, opt)
                r.end()
                if not plausible(kind, i, v):
                    raise Bad("values")
                out[i] = v
            except Bad:
                broken += 1
                if broken * 1000 > len(recs):              # a damaged record is dropped; more: a wrong layout
                    break
        if broken * 1000 > len(recs):
            continue
        good.append((opt, out))
    most = max((len(o) for _, o in good), default=0)
    good = [g for g in good if len(g[1]) == most]
    if len(good) != 1:
        if not good:
            return "no layout reads it"
        differ = sorted({k for i in good[0][1] for k in good[0][1][i]
                         if any(o.get(i, {}).get(k) != good[0][1][i][k] for _, o in good)})
        return f"{len(good)} layouts read it: {', '.join(differ)[:120]}"
    return build, e, kind, good[0][1]


# ------------------------------------------------------------------ the database, as the server sends it

def _group(rows, key):
    out = defaultdict(list)
    for r in rows:
        out[r[key]].append(r)
    return out


def _legacy(table: str, e: str, row: dict) -> dict:
    return FLAGS.row_to_legacy(table, e[0], row)


def database(rd: CmdbReader, e: str, kind: str) -> dict[int, dict]:
    if kind == "page":
        return {r["page_text_id"]: r for r in rd.rows("page_text_version", e)}
    table = f"{kind}_template"
    out = {r["entry"]: {**r, **_legacy(table, e, r)} for r in rd.rows(table, e)}
    if kind == "item":
        sub = {t: _group(rd.rows(t, e), "item_id") for t in ("item_stat", "item_resistance", "item_damage", "item_spell",
                                                             "item_socket")}
        for i, r in out.items():
            r["stats"] = tuple(sorted((x["stat_type"], x["stat_value"]) for x in sub["item_stat"][i] if x["stat_value"]))
            r["damage"] = tuple((x["damage_min"], x["damage_max"], x["damage_school"])
                                for x in sorted(sub["item_damage"][i], key=lambda x: x["slot"]) if x["damage_min"] or x["damage_max"])
            res = {x["school"]: x["resistance"] for x in sub["item_resistance"][i]}
            r["resistances"] = tuple(res.get(s, 0) for s in range(1, 7))
            r["spells"] = tuple((x["spell_id"], x["trigger_type"], x["charges"])
                                for x in sorted(sub["item_spell"][i], key=lambda x: x["slot"]) if x["spell_id"])
            r["sockets"] = tuple(x["socket_color"] for x in sorted(sub["item_socket"][i], key=lambda x: x["slot"]) if x["socket_color"])
    elif kind == "creature":
        models, items = _group(rd.rows("creature_model", e), "creature_id"), _group(rd.rows("creature_quest_item", e), "creature_id")
        for i, r in out.items():
            r["model_order"] = [m["display_id"] for m in sorted(models[i], key=lambda m: m["slot"])]
            r["models"] = frozenset(r["model_order"])
            r["first_model"] = r["model_order"][0] if r["model_order"] else 0
            r["quest_items"] = frozenset(x["item_id"] for x in items[i])
    elif kind == "gameobject":
        items = _group(rd.rows("gameobject_template_quest_item", e), "gameobject_id")
        for i, r in out.items():
            r["quest_items"] = frozenset(x["item_id"] for x in items[i])
    elif kind == "quest":
        sub = {t: _group(rd.rows(t, e), "quest_id") for t in ("quest_req_item", "quest_req_goal", "quest_reward_item")}
        for i, r in out.items():
            r["rewards"], r["choices"] = (tuple(sorted((x["item_id"], x["item_count"]) for x in sub["quest_reward_item"][i]
                                                       if x["reward_kind"] == k and x["item_id"])) for k in ("fixed", "choice"))
            r["required_items"] = tuple(sorted((x["item_id"], x["item_count"]) for x in sub["quest_req_item"][i]
                                               if x["item_kind"] == "required" and x["item_id"]))
            r["goals"] = tuple(sorted((x["creature_id"] or -(x["gameobject_id"] or 0), x["target_count"])
                                      for x in sub["quest_req_goal"][i] if x["creature_id"] or x["gameobject_id"]))
            texts = {x["slot"]: x["objective_text"] or "" for x in sub["quest_req_goal"][i]}
            r["goal_texts"] = tuple(texts.get(s, "") for s in range(1, 5))
    return out


# columns that the official answer does not give as the database holds them
SKIP = {"id", "reputations", "data", "cast_bar_caption"}
# the values of the client whose bits or numbers have another writing in the database: compared as unsigned numbers
UNSIGNED = {"Flags", "Flags2", "AllowableClass", "AllowableRace", "BagFamily", "CreatureTypeFlags", "QuestFlags"}


PLAYABLE = {"AllowableClass": 0x5DF, "AllowableRace": 0x6FF}      # 1.12 has fewer: the other bits mean nothing there


def _plain(col: str, v):
    if v is None:
        return "" if col in ("subname", "icon_name", "description") else 0
    if isinstance(v, str):
        return re.sub(r"\s+", " ", re.sub(r"\$[bB]", " ", v)).strip()
    if isinstance(v, tuple):
        return tuple(_plain(col, x) for x in v)
    if col in ("AllowableClass", "AllowableRace"):       # every playable class or race, however it is written
        v &= PLAYABLE[col]
        return "all" if v in (0, PLAYABLE[col]) else v
    if col in ("max_count", "stackable") and v == 2**31 - 1:
        return -1                                         # no limit
    if col in ("material", "random_property", "random_suffix") and v == 2**32 - 1:
        return -1
    if col in UNSIGNED:
        return v & 0xFFFFFFFF
    return v


def equal(col: str, ours, theirs) -> bool:
    a, b = _plain(col, ours), _plain(col, theirs)
    if isinstance(a, float) or isinstance(b, float):
        return abs(a - b) <= 1e-3 * max(1.0, abs(b))
    if isinstance(a, tuple) and isinstance(b, tuple) and len(a) == len(b):
        return all(equal("", x, y) for x, y in zip(a, b)) if col else all(equal("", x, y) for x, y in zip(a, b))
    if a in ("", 0) and b in ("", 0):
        return True
    return a == b


def applies(kind: str, e: str, col: str, ours: dict, theirs: dict) -> bool:
    """False when the official answer says nothing about this column of this entity."""
    if col in SKIP or col not in ours or theirs[col] is None:
        return False
    if kind == "creature" and col in ("health_multiplier", "power_multiplier") and theirs[col] == 0:
        return False                            # not set, in the first builds of TBC
    if kind == "item":
        if col == "item_subclass" and e == "vanilla" and theirs["item_class"] == 0:
            return False                        # 1.12: the subclass of a consumable is not sent
        if col == "required_reputation_rank" and not theirs["required_reputation_faction"]:
            return False
    if kind == "quest" and theirs["QuestFlags"] & HIDDEN_REWARDS and col in ("rewards", "choices", "reward_or_required_money"):
        return False
    return True


def show(v) -> str:
    if isinstance(v, frozenset):
        v = sorted(v)
    return str(v).replace("\t", " ").replace("\r", " ").replace("\n", " ")


def compare(rd: CmdbReader, e: str, kind: str, seen: dict[int, dict[int, dict]]) -> tuple[list[dict], Counter]:
    """seen: {entry: {build: values}}. The differences, and how many values were compared per column."""
    ours, out, counted = database(rd, e, kind), [], Counter()
    for entry, by_build in sorted(seen.items()):
        last = max(by_build)
        theirs = by_build[last]
        name = theirs.get("name") or theirs.get("title") or ""
        if entry not in ours:
            out.append({"kind": kind, "column": "(absent)", "entry": entry, "name": name, "ours": "", "official": "exists",
                        "build": last, "builds": len(by_build), "state": "stable"})
            continue
        for col, v in theirs.items():
            if not applies(kind, e, col, ours[entry], theirs):
                continue
            mine = ours[entry][col]
            counted[(kind, col)] += 1
            if equal(col, mine, v):
                continue
            stable = all(equal(col, x.get(col, v), v) for x in by_build.values())
            out.append({"kind": kind, "column": col, "entry": entry, "name": name, "ours": show(mine), "official": show(v),
                        "build": last, "builds": len(by_build), "state": "stable" if stable else "changed"})
    return out, counted


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--caches", default=os.environ.get("CMDB_CLIENT_CACHES"))
    ap.add_argument("--base", type=Path, default=ROOT / "out/db.sqlite")
    ap.add_argument("--expansion", choices=list(EXPANSIONS), action="append")
    ap.add_argument("--only", default=",".join(PARSE))
    ap.add_argument("--out", type=Path, default=ROOT / "out/client-cache")
    ap.add_argument("-n", type=int, default=2, help="examples per column")
    a = ap.parse_args(argv)
    folder = Path(a.caches) if a.caches else DEFAULT
    if not folder.is_dir():
        if a.caches:
            print(f"client caches: no folder {folder}")
            return 2
        print("client caches: skipped, none at client/caches (see tools/client_cache.py)")
        return 0
    kinds, exps = set(a.only.split(",")), a.expansion or list(EXPANSIONS)
    seen: dict = defaultdict(lambda: defaultdict(dict))
    unused, files = Counter(), Counter()
    for p in sorted(folder.resolve().rglob("*.wdb")):
        if KINDS.get(p.stem.lower()) not in kinds:
            continue
        got = read_file(p)
        if isinstance(got, str):
            unused[(p.stem.lower(), struct.unpack_from("<I", p.read_bytes(), 4)[0], got)] += 1
        elif got:
            build, e, kind, values = got
            files[e] += 1
            for entry, v in values.items():
                seen[(e, kind)][entry][build] = v
    for (stem, build, why), n in sorted(unused.items()):
        print(f"not used: {n} {stem} of build {build}: {why}")
    a.out.mkdir(parents=True, exist_ok=True)
    with CmdbReader(a.base) as rd:
        for e in exps:
            print(f"== {e}: {files[e]} files, " + ", ".join(f"{len(seen[(e, k)]):,} {k}s" for k in PARSE if seen[(e, k)]))
            rows, counted = [], Counter()
            for k in PARSE:
                if seen[(e, k)]:
                    d, c = compare(rd, e, k, seen[(e, k)])
                    rows += d
                    counted += c
            cols = ("kind", "column", "entry", "name", "ours", "official", "build", "builds", "state")
            with open(a.out / f"{e}.tsv", "w", encoding="utf-8") as f:
                f.write("\t".join(cols) + "\n")
                f.writelines("\t".join(str(r[c]).replace("\t", " ") for c in cols) + "\n" for r in rows)
            print(f"   {sum(counted.values()):,} values compared, {len(rows):,} differences ({a.out / f'{e}.tsv'})")
            by: dict = defaultdict(list)
            for r in rows:
                by[(r["kind"], r["column"])].append(r)
            top = {k: max((b for x in seen[(e, k)].values() for b in x), default=0) for k in PARSE}
            for (k, c), rs in sorted(by.items(), key=lambda x: (x[0][0], -sum(r["build"] == top[x[0][0]] for r in x[1]))):
                last = [r for r in rs if r["build"] == top[k]]
                ex = "; ".join(f"{r['entry']} {r['name'][:28]}: {r['ours'][:40]} / {r['official'][:40]}"
                               for r in (last or rs)[:a.n])
                print(f"   {k}.{c}: {len(last)} in build {top[k]}, {len(rs) - len(last)} known from older builds only, e.g. {ex}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
