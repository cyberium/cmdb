"""Content rules of cmdb: is a value possible at all, for the core of each expansion that reads it?

    python3 -I tools/content_rules.py [base]              # every row of a base (default out/db.sqlite): the findings
    python3 -I tools/content_rules.py [base] --before B   # only what is new compared with the base B

The format (types, foreign keys, flags, versions) is the business of tools/audit.py. These rules look at the value: a
closed list of the cores (creature rank, item quality...), a minimum above its maximum, a position outside a map, a loot
id without loot. They never say whether a value is faithful to the game: that is for the author and the reviewer.

  refuse   the value has no meaning, or the cores reject or replace it when they load it;
  warn     the value is unusual, or loses its effect; the reviewer decides.

An update is judged on what it changes only: a finding that the base already has, with the same values, is not repeated.
Rows are read as each core reads them (tools/cmdb_read.py); a column without meaning in an expansion is not judged there.
No game client is needed; tools/client_check.py adds the rules that need one, with the same engine.
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from cmdb_read import CmdbReader  # noqa: E402

V, T, W = 1, 2, 4
CODE = {V: "vanilla", T: "tbc", W: "wotlk"}
REFUSE, WARN = "refuse", "warn"
MAP_LIMIT = 533.33333 * 32 - 0.5       # MaNGOS::IsValidMapCoord: 64 x 64 grids, centre at 0, half a yard of margin
MAX_LEVEL = 100                        # MAX_LEVEL of the three cores (DBCEnums.h)
CREATURE_LEVEL = {V: 70, T: 75, W: 85}  # DEFAULT_MAX_CREATURE_LEVEL: the cores bring a higher level down to it


@dataclass(frozen=True)
class Rule:
    """`bad(row, expansion bit)` returns the reason, or None. `columns`: the values shown, and compared to know whether
    the base already had the finding; one of them without meaning in the expansion: the rule does not apply there."""
    table: str
    columns: tuple[str, ...]
    level: str
    bad: Callable[[dict, int], str | None]


@dataclass(frozen=True)
class Link:
    """The value of `column` must be a key of `target(reader, bit)` (a set); 0 and NULL mean none."""
    table: str
    column: str
    level: str
    what: str
    target: Callable[[CmdbReader, int], set]
    sources: tuple[str, ...]           # tables of cmdb the target is read from: a change there re-checks every row
    when: Callable[[dict], bool] = lambda r: True


@dataclass(frozen=True)
class Finding:
    level: str
    table: str
    expansion: int
    key: tuple
    values: tuple
    reason: str

    def text(self) -> str:
        key = ", ".join(f"{c} {v}" for c, v in self.key)
        return f"{self.table} [{CODE.get(self.expansion, self.expansion)}] {key}: {self.reason}"


# ------------------------------------------------------------------ constructors

def one_of(table, column, allowed, level=REFUSE):
    """allowed: a collection, or {expansion bit: collection}."""
    def bad(r, b):
        ok = allowed[b] if isinstance(allowed, dict) else allowed
        v = r[column]
        if v is None or v in ok:
            return None
        s = sorted(ok)
        known = f"{s[0]} to {s[-1]}" if len(s) > 2 and s == list(range(s[0], s[-1] + 1)) else ", ".join(map(str, s))
        return f"{column} = {v}, known values: {known}"
    return Rule(table, (column,), level, bad)


def between(table, column, low=None, high=None, level=REFUSE):
    def bad(r, _):
        v = r[column]
        if v is None or ((low is None or v >= low) and (high is None or v <= high)):
            return None
        return f"{column} = {v}, expected " + (f"{low:g} to {high:g}" if None not in (low, high)
                                               else f"at least {low:g}" if high is None else f"at most {high:g}")
    return Rule(table, (column,), level, bad)


def ordered(table, low, high, level=REFUSE, zero_is_none=False):
    def bad(r, _):
        a, b = r[low], r[high]
        if a is None or b is None or a <= b or (zero_is_none and b == 0):
            return None
        return f"{low} {a} is above {high} {b}"
    return Rule(table, (low, high), level, bad)


def creature_level(column):
    def bad(r, b):
        if 1 <= r[column] <= CREATURE_LEVEL[b]:
            return None
        return f"{column} = {r[column]}, expected 1 to {CREATURE_LEVEL[b]}"
    return Rule("creature_template", (column,), REFUSE, bad)


def upto(n):
    return range(n)


def loot(loot_type):
    def target(rd: CmdbReader, b: int) -> set:
        return {r[0] for t in ("loot_item", "loot_reference_link") for r in rd.conn.execute(
            f"SELECT DISTINCT loot_id FROM {t} WHERE loot_type = ? AND (expansion_mask & ?) != 0", (loot_type, b))}
    return target


# ------------------------------------------------------------------ the rules

RULES: list[Rule] = [
    # creatures
    ordered("creature_template", "min_level", "max_level"),
    creature_level("min_level"),
    creature_level("max_level"),
    ordered("creature_template", "min_loot_gold", "max_loot_gold"),
    between("creature_template", "min_loot_gold", 0),
    between("creature_template", "scale", 0),
    between("creature_template", "speed_walk", 0),
    between("creature_template", "speed_run", 0),
    one_of("creature_template", "creature_type", {V: upto(12), T: upto(14), W: upto(14)}),
    one_of("creature_template", "unit_class", (1, 2, 4, 8)),
    one_of("creature_template", "creature_rank", upto(6)),
    one_of("creature_template", "damage_school", upto(7)),
    one_of("creature_template", "trainer_type", upto(4)),
    one_of("creature_template", "stand_state", upto(10)),
    one_of("creature_template", "sheath_state", upto(3)),
    one_of("creature_spawn_addon", "stand_state", upto(10)),
    one_of("creature_spawn_addon", "sheath_state", upto(3)),
    between("creature_model", "probability", 0),
    one_of("creature_resistance", "school", upto(7)),
    # game objects
    one_of("gameobject_template", "go_type", {V: upto(31), T: upto(35), W: upto(36)}),
    between("gameobject_template", "size", 0),
    ordered("gameobject_template", "min_money_loot", "max_money_loot"),
    one_of("gameobject_spawn_addon", "go_state", (-1, 0, 1, 2)),
    # items
    one_of("item_template", "item_class", {V: upto(16), T: upto(16), W: upto(17)}),
    one_of("item_template", "quality", {V: upto(7), T: upto(7), W: upto(8)}),
    one_of("item_template", "inventory_type", upto(29)),
    one_of("item_template", "bonding", upto(6)),
    one_of("item_template", "sheath", upto(8)),
    one_of("item_template", "required_reputation_rank", upto(8)),
    ordered("item_template", "min_money_loot", "max_money_loot"),
    between("item_template", "required_level", 0, MAX_LEVEL),
    ordered("item_damage", "damage_min", "damage_max", WARN),
    one_of("item_damage", "damage_school", upto(7)),
    one_of("item_resistance", "school", upto(7)),
    one_of("item_stat", "stat_type", {V: upto(8), T: upto(38), W: upto(49)}),
    between("item_random_enchantment", "chance", 0, 100),
    # quests
    one_of("quest_template", "method", (0, 1, 2)),
    between("quest_template", "quest_level", -1, MAX_LEVEL, WARN),
    between("quest_template", "min_level", 0, MAX_LEVEL, WARN),
    ordered("quest_template", "min_level", "max_level", WARN, zero_is_none=True),
    Rule("quest_req_item", ("item_kind", "item_count"), REFUSE, lambda r, _: "item_count = 0: the quest cannot be done"
         if r["item_kind"] == "required" and r["item_count"] < 1 else None),
    between("quest_reward_item", "item_count", 1),
    # loot
    between("loot_item", "chance", None, 100, WARN),
    ordered("loot_item", "min_count", "max_count"),
    between("loot_item", "min_count", 1),
    between("loot_reference_link", "chance", 0, 100),
    # spawn groups
    ordered("spawn_group_entry", "min_count", "max_count", zero_is_none=True),
    between("spawn_group_entry", "chance", 0, 100),
    between("spawn_group_spawn", "chance", 0, 100),
    ordered("spawn_group_version", "respawn_override_min_sec", "respawn_override_max_sec"),
    # conditions: the types the cores know (ConditionType; the others are refused at load)
    one_of("conditions", "condition_type", {-3, -2, -1, *range(44)} - {16, 24, 25, 27, 32, 41}),
    # others
    ordered("battleground_template_version", "min_level", "max_level"),
    ordered("instance_template", "level_min", "level_max", zero_is_none=True),
    between("npc_text_option", "probability", 0),
]
RULES.append(between("creature", "respawn_min_sec", 0))      # below 0 has a meaning for a game object: not spawned
for _t in ("creature", "gameobject"):
    RULES += [ordered(_t, "respawn_min_sec", "respawn_max_sec"),
              between(_t, "orientation", -6.2832, 6.2832, WARN),
              Rule(_t, ("spawn_mask",), WARN, lambda r, _: "spawn_mask = 0: it never spawns by itself"
                   if r["spawn_mask"] == 0 else None)]
for _t, _cols in {"creature": "pos_x pos_y", "gameobject": "pos_x pos_y", "game_tele": "pos_x pos_y",
                  "areatrigger_teleport_version": "target_x target_y", "world_safe_loc_version": "pos_x pos_y",
                  "player_create_info": "pos_x pos_y", "spell_target_position": "pos_x pos_y",
                  "point_of_interest_version": "pos_x pos_y"}.items():
    RULES += [between(_t, _c, -MAP_LIMIT, MAP_LIMIT) for _c in _cols.split()]

def known_spells(rd: CmdbReader, b: int) -> set:
    return {r[0] for r in rd.conn.execute("SELECT id FROM spell WHERE (expansion_mask & ?) != 0", (b,))}


LOOT = ("loot_item", "loot_reference_link")
LINKS: list[Link] = [
    Link("creature_template", "loot_id", WARN, "loot of creatures", loot("creature"), LOOT),
    Link("creature_template", "pickpocket_loot_id", WARN, "pickpocketing loot", loot("pickpocketing"), LOOT),
    Link("creature_template", "skinning_loot_id", WARN, "skinning loot", loot("skinning"), LOOT),
    Link("gameobject_template", "loot_id", WARN, "loot of game objects", loot("gameobject"), LOOT),
    Link("item_template", "disenchant_loot_id", WARN, "disenchanting loot", loot("disenchant"), LOOT),
    Link("creature_model", "display_id", WARN, "creature_model_info",
         lambda rd, b: {r["display_id"] for r in rd.rows("creature_model_info", b)}, ("creature_model_info",)),
]
LINKS += [Link(_t, _c, WARN, "spell", known_spells, ("spell",), lambda r, c=_c: r[c] > 0) for _t, _cols in {
    "creature_template": "trainer_spell_id", "item_template": "required_spell_id", "item_spell": "spell_id",
    "quest_template": "src_spell_id reward_spell_id reward_spell_cast_id", "quest_req_goal": "spell_cast_id",
    "spell_effect": "trigger_spell"}.items() for _c in _cols.split()]


# ------------------------------------------------------------------ the engine

def absent(rd: CmdbReader) -> set[tuple[str, str, int]]:
    return set(rd.conn.execute("SELECT table_name, column_name, expansion_bit FROM meta_absent_column"))


def base_table(rd: CmdbReader, table: str) -> str:
    t = table.removesuffix("_override")
    return t if t != table and t in rd.tables else table


def logical_key(rd: CmdbReader, table: str) -> list[str]:
    return [c for c in rd.primary_key(table) if c != "expansion_mask"]


def _rows(rd: CmdbReader, table: str, b: int, keys: set | None):
    cols = logical_key(rd, table)
    if keys is None:
        yield from rd.rows(table, b)
        return
    if not keys:
        return
    i = max(range(len(cols)), key=lambda n: len({k[n] for k in keys}))      # the most selective column of the key
    values = sorted({k[i] for k in keys}, key=str)
    for n in range(0, len(values), 500):
        part = values[n:n + 500]
        for r in rd.rows(table, b, f'"{cols[i]}" IN ({", ".join("?" * len(part))})', part):
            if tuple(r[c] for c in cols) in keys:
                yield r


def findings(rd: CmdbReader, touched: dict[str, set] | None = None, rules=None, links=None) -> list[Finding]:
    """The findings of a base. touched: {table: logical keys to look at} (a link is also checked on every row when a
    table of its target is touched); None: everything."""
    rules, links = RULES if rules is None else rules, LINKS if links is None else links
    none, out = absent(rd), []
    by_table: dict[str, list] = defaultdict(list)
    for r in rules:
        by_table[r.table].append(r)
    for x in links:
        by_table[x.table].append(x)
    for table, checks in by_table.items():
        for scope_all in (False, True):
            mine = [c for c in checks if (touched is not None and isinstance(c, Link)
                                          and any(s in touched for s in c.sources)) == scope_all]
            keys = None if scope_all or touched is None else touched.get(table, set())
            if not mine or keys == set():
                continue
            pk = logical_key(rd, table)
            for b in CODE:
                active = [c for c in mine if not any(
                    (table, col, b) in none for col in (c.columns if isinstance(c, Rule) else (c.column,)))]
                targets = {id(c): c.target(rd, b) for c in active if isinstance(c, Link)}
                active = [c for c in active if targets.get(id(c), ()) is not None]     # None: nothing to compare with
                if not active:
                    continue
                for row in _rows(rd, table, b, keys):
                    for c in active:
                        if isinstance(c, Rule):
                            why, shown = c.bad(row, b), c.columns
                        else:
                            v, shown = row[c.column], (c.column,)
                            why = (f"{c.column} = {v} does not exist in: {c.what}"
                                   if v and c.when(row) and v not in targets[id(c)] else None)
                        if why:
                            out.append(Finding(c.level, table, b, tuple((k, row[k]) for k in pk),
                                               tuple((s, row[s]) for s in shown), why))
    return out


def touched_keys(rd: CmdbReader, changes: dict) -> dict[str, set]:
    """changes: {table: (old rows, new rows)} of tools/update_proof.py changed_rows."""
    out: dict[str, set] = defaultdict(set)
    for table, (old, new) in changes.items():
        t = base_table(rd, table)
        cols = logical_key(rd, t)
        out[t] |= {tuple(r[c] for c in cols) for r in [*old, *new]}
    return dict(out)


def new_findings(before: CmdbReader, after: CmdbReader, touched=None, rules=None, links=None) -> list[Finding]:
    """What `after` has and `before` had not, with the same values."""
    now = findings(after, touched, rules, links)
    if not now:
        return []
    known = set(findings(before, touched, rules, links))
    return [f for f in now if f not in known]


def grouped(found: list[Finding], examples: int = 3) -> list[str]:
    """One line per reason and table, with the count and some examples."""
    groups: dict[tuple, list[Finding]] = defaultdict(list)
    for f in found:
        groups[(f.table, tuple(c for c, _ in f.values), f.level)].append(f)
    out = []
    for fs in groups.values():
        text = "; ".join(f.text() for f in fs[:examples])
        out.append(text + (f"; and {len(fs) - examples} more" if len(fs) > examples else ""))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("base", nargs="?", type=Path, default=ROOT / "out/db.sqlite")
    ap.add_argument("--before", type=Path)
    ap.add_argument("-n", type=int, default=3, help="examples per rule")
    a = ap.parse_args(argv)
    with CmdbReader(a.base) as rd:
        if a.before:
            with CmdbReader(a.before) as old:
                found = new_findings(old, rd)
        else:
            found = findings(rd)
    count = Counter(f.level for f in found)
    for level in (REFUSE, WARN):
        print(f"{level}: {count[level]}")
        for f_table_line in grouped([f for f in found if f.level == level], a.n):
            print("  " + f_table_line)
    return 1 if count[REFUSE] and a.before else 0


if __name__ == "__main__":
    sys.exit(main())
