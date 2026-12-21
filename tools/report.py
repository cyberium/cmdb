#!/usr/bin/env python3
"""Report of the implications of a change of the database (D66 (3)): what the core of each expansion reads differently.

    python3 -I tools/report.py BEFORE AFTER [--title T] [--md F] [--json F]
    python3 -I tools/report.py --against stable=BASE --against nightly=BASE AFTER [--title T] [--md F] [--json F]

BEFORE, AFTER and the references are SQLite builds of db/ (tools/db.py build). The pull-request robot compares the base
it obtains (main + the update) with the latest stable version and with the current nightly, one `--against` per
reference, in that order in the report; the release notes use the same report. Without --md / --json the Markdown is
printed. Exit code 0 whatever the report says: the warnings are signals for the review, never a refusal.

How it works (well under a minute on the full base):
  1. Changed tables. Every table present in both bases is compared in SQL (`EXCEPT` both ways, common columns); only
     the keys of the stored rows that differ are read further. A Pattern A table and its `_override` count as one.
     `meta_release` (written by every build) is never compared. Tables or columns present in one base only are listed
     as schema differences (a column of one base only is not compared).
  2. Those entities are read as the core of each expansion reads them (tools/cmdb_read.py: Pattern A base + override,
     versioned rows by expansion_mask, logical key = primary key without expansion_mask). An entity stored differently
     but read the same by every core (an override merged or split, a version row re-masked) is not a change: it is
     counted as "storage only". Plain tables (no expansion_mask: registries, content-addressed `conditions`,
     `creature_equipment`) are read once, for all expansions.
  3. Per table, expansion and column: the entities changed, added and removed (named), and for each column its meaning
     (first sentence of schema/descriptions.py, unit) and what changed:
       flags        (a domain of the registry schema/flags) the semantic bits set and cleared, by name, with counts;
       enumeration  (values listed in the description: `0 normal, 1 elite...`) the values named;
       reference    (SQL foreign key, or a reference without foreign key listed in EXTRA_REFS) the name of the target;
       number       the transitions (old -> new, most frequent first) and the ranges (old, new, new - old);
       text         the transitions, truncated.
Warnings (signals for the review, never a refusal):
  large            LARGE_ENTITIES = 1,000 entities or more changed, added or removed in one table and expansion: a
                   hand-made fix touches tens of entities; a bulk change needs its rule and its proof in the request;
  expansions       changes in more than one expansion (a change meant for one expansion often leaks into the others
                   through the Pattern A base);
  absent column    a column without object in an expansion (meta_absent_column) changed there, unless the same entity
                   got the same value in an expansion where the column applies (the base moved): no core of that
                   expansion reads it;
  meaning          the same new value written for several expansions in a column read against each expansion's own
                   enumeration or client table (schema/meaning.py status `per_expansion_id`): check it in each;
  no description   a changed column without description in schema/descriptions.py;
  invalid flag     a changed or added flag value that the registry refuses for its expansion (schema/flags validate());
  reference        a changed or added reference to an entity absent from that expansion (existence as in
                   tools/audit.py [3]);
  unreadable       a table that the reader refuses (overlapping versions...): reported, the others still are.
Output: Markdown sized for a GitHub comment (MAX_CHARS = 60,000 by default, under the 65,536 limit, room left for the
robot's verdict): summary and warnings in clear, details in <details>; when it does not fit, fewer examples, then whole
tables dropped with a note that names them. The JSON (--json) has everything: every changed entity, every value.
Proof: tests/test_report.py (injected changes found exactly; a broken report is caught).
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "schema"), str(ROOT)]
sys.dont_write_bytecode = True
_argv, sys.argv = sys.argv, sys.argv[:1]     # tools/audit.py reads sys.argv at import
import audit  # noqa: E402  (existence of the entities per expansion, as in its check [3])
import dsl  # noqa: E402
import model_a, model_b, model_c  # noqa: E402,F401  (fill dsl.TABLES: domain of each table, for the doc links)
from cmdb_read import INITIAL, CmdbReader, CmdbReadError  # noqa: E402
from schema import descriptions as DESC  # noqa: E402
from schema import flags as FL  # noqa: E402
from schema import meaning as MEANING  # noqa: E402
from spec import first_sentence  # noqa: E402  (first sentence of a description)
import doc_check  # noqa: E402  (table -> page of docs/tables)
sys.argv = _argv

LARGE_ENTITIES = 1000
MAX_CHARS = 60000
DOCS_URL = "https://github.com/cyberium/cmdb/blob/main/docs/"
SKIP_TABLES = {"meta_release"}
BOOK = {"expansion_mask", "override_mask", "override_mask_2"}
DISPLAY = {"vanilla": "Vanilla", "tbc": "TBC", "wotlk": "WotLK"}
ALL = "all"                                       # pseudo-expansion of the plain tables
CODE_OF = {v: k for k, v in INITIAL.items()}      # 'vanilla' -> 'v' (registry API)
NOUN = {"creature_template": ("creature", "creatures"), "gameobject_template": ("gameobject", "gameobjects"),
        "item_template": ("item", "items"), "quest_template": ("quest", "quests"), "spell": ("spell", "spells"),
        "creature": ("creature spawn", "creature spawns"), "gameobject": ("gameobject spawn", "gameobject spawns")}
# Name of an entity of a table: (table holding the name, its key column, name column); versioned holders: the most
# recent version's name. The spawns are named after their template.
NAMES = {
    "creature_template": ("creature_template", "entry", "name"),
    "gameobject_template": ("gameobject_template", "entry", "name"),
    "item_template": ("item_template", "entry", "name"),
    "quest_template": ("quest_template", "entry", "title"),
    "spell": ("spell", "id", "name"),
    "faction": ("faction", "id", "name"),
    "spawn_group": ("spawn_group_version", "spawn_group_id", "name"),
    "game_event": ("game_event_version", "game_event_id", "description"),
    "world_safe_loc": ("world_safe_loc_version", "world_safe_loc_id", "name"),
    "instance_encounter": ("instance_encounter_version", "instance_encounter_id", "name"),
    "areatrigger_teleport": ("areatrigger_teleport_version", "areatrigger_teleport_id", "name"),
    "loot_reference": ("loot_reference_name", "loot_reference_id", "name"),
    "creature_spawn_template": ("creature_spawn_template_version", "creature_spawn_template_id", "name"),
    "string_id": ("string_id_version", "string_id", "name"),
    "spell_group": ("spell_group_version", "spell_group_id", "name"),
    "broadcast_text": ("broadcast_text_version", "broadcast_text_id", "text_male"),
    "page_text": ("page_text_version", "page_text_id", "text"),
    "conditions": ("conditions", "id", "comment"),
}
SPAWN_OF = {"creature": ("creature_id", "creature_template"), "gameobject": ("gameobject_id", "gameobject_template")}
OWN_NAME = ("name", "title", "description")      # a row that carries its own name (not in *_locale tables)
# References without SQL foreign key, from their descriptions (schema/descriptions.py: "id in `spell`"...):
# (table, column) -> (target table, signed: the sign is not part of the id). 0 = none. `faction` is Faction.dbc of
# 2.4.3 (TBC rows only): its names label the faction ids of every expansion, its existence is never checked.
EXTRA_REFS = {
    ("creature_template", "trainer_spell_id"): ("spell", False),
    ("item_template", "required_spell_id"): ("spell", False),
    ("item_template", "start_quest_id"): ("quest_template", False),
    ("item_template", "required_reputation_faction"): ("faction", False),
    ("quest_template", "src_spell_id"): ("spell", False),
    ("quest_template", "reward_spell_id"): ("spell", False),
    ("quest_template", "rep_objective_faction"): ("faction", False),
    ("quest_template", "required_min_rep_faction"): ("faction", False),
    ("quest_template", "required_max_rep_faction"): ("faction", False),
    ("item_spell", "spell_id"): ("spell", False),
    ("spell_reagent", "item_id"): ("item_template", False),
    ("spell_effect", "trigger_spell"): ("spell", False),
    ("spell", "caster_aura_spell"): ("spell", False),
    ("spell", "target_aura_spell"): ("spell", False),
    ("spell", "exclude_caster_aura_spell"): ("spell", False),
    ("spell", "exclude_target_aura_spell"): ("spell", False),
    ("spell_area", "aura_spell_id"): ("spell", True),
    ("skill_discovery", "required_spell_id"): ("spell", False),
    ("game_event_mail", "quest_id"): ("quest_template", False),
    ("quest_reward_reputation", "faction_id"): ("faction", False),
    ("creature_onkill_reputation", "faction_id_1"): ("faction", False),
    ("creature_onkill_reputation", "faction_id_2"): ("faction", False),
    ("reputation_reward_rate", "faction_id"): ("faction", False),
    ("reputation_spillover", "faction_id"): ("faction", False),
    ("reputation_spillover", "target_faction_id"): ("faction", False),
    ("spell_pet_aura", "pet_creature_id"): ("creature_template", False),
    ("pet_name_generation", "creature_id"): ("creature_template", False),
    ("loot_reference_link", "placeholder_item_id"): ("item_template", False),
}
NO_EXISTENCE = {"faction"}


def q(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def same(a, b) -> bool:
    """Equal as stored: floats compared bit for bit (-0.0 is not 0.0), a text never equal to a number."""
    if a is None or b is None:
        return a is None and b is None
    if isinstance(a, float) and isinstance(b, float):
        return a.hex() == b.hex()
    if isinstance(a, (str, bytes)) != isinstance(b, (str, bytes)):
        return False
    return a == b


def parse_enum(values: str) -> dict[int, str]:
    """{value: name} of a description listing named values (`0 normal, 1 elite, 2 rare elite`); {} otherwise.
    Parenthesised remarks are dropped first; at least two named values are needed."""
    s = values
    while True:
        t = re.sub(r"\([^()]*\)", "", s)
        if t == s:
            break
        s = t
    out = {}
    for m in re.finditer(r"(?:^|[:,;])\s*(-?\d+)\s*(?:=\s*)?([A-Za-z`][^,;:]*)", s):
        name = m.group(2).strip().strip("`").strip()
        if name and int(m.group(1)) not in out:
            out[int(m.group(1))] = name
    return out if len(out) >= 2 else {}


# ====================================================================================== what the report knows

class Knowledge:
    """What the report knows about tables and columns: the after base (meta_*), the schema model, the descriptions,
    the meaning statuses and the flag registry."""

    def __init__(self, after: CmdbReader, docs_url: str = DOCS_URL):
        self._pages = None
        self.db = after
        self.docs_url = docs_url
        self.absent = {(t, c, b) for t, c, b in after.conn.execute(
            "SELECT table_name, column_name, expansion_bit FROM meta_absent_column")}
        self.domain_of = {t.name: t.domain for t in dsl.TABLES}
        self._refs: dict[str, dict[str, tuple[str, bool]]] = {}
        self.existence = audit.existence(after.conn)
        self.meaning = defaultdict(set)                       # cmdb "table.column" -> meaning statuses of its sources
        cov = ROOT / "generator/data/column-coverage.tsv"
        for ln in cov.read_text(encoding="utf-8").splitlines()[1:]:
            st, sc, _, status, tgt = ln.split("\t")
            m = MEANING.COLUMNS.get((st, sc))
            if status in ("kept", "flag") and m:
                for x in tgt.split(", "):
                    self.meaning[x.strip()].add(m.status)
        self.enums = {k: e for k, d in DESC.COLUMNS.items() if (e := parse_enum(d.values))}

    def expansions(self) -> list[tuple[str, int]]:
        """[(code, bit)] of meta_expansion, oldest first."""
        return list(self.db.expansions().items())

    def describe(self, table: str, col: str):
        d = DESC.COLUMNS.get(f"{table}.{col}")
        if d is None and col == "locale" and table.endswith("_locale"):
            d = DESC.LOCALE
        return d

    def link(self, table: str, col: str | None = None) -> str:
        """URL of the page of docs/tables that documents a table (the column is named in it, without an anchor)."""
        if not self.docs_url:
            return ""
        if self._pages is None:
            self._pages = {t: (p.relative_to(doc_check.DOCS).as_posix(), a) for t, (p, a, _) in doc_check.index().items()}
        page = self._pages.get(table)
        return f"{self.docs_url}{page[0]}" + (f"#{page[1]}" if page[1] else "") if page else ""

    def refs(self, table: str) -> dict[str, tuple[str, bool]]:
        """column -> (target table, signed) of the single-column foreign keys and EXTRA_REFS of a table."""
        if table not in self._refs:
            out, by_id = {}, defaultdict(list)
            if table in self.db.tables:
                for fk in self.db.conn.execute(f"PRAGMA foreign_key_list({q(table)})"):
                    by_id[fk[0]].append((fk[3], fk[2]))
            for cols in by_id.values():
                if len(cols) == 1:
                    out[cols[0][0]] = (cols[0][1], False)
            for (t, c), v in EXTRA_REFS.items():
                if t == table:
                    out.setdefault(c, v)
            self._refs[table] = out
        return self._refs[table]

    def kind(self, table: str, col: str) -> str:
        if f"{table}.{col}" in FL.REGISTRY:
            return "flags"
        if col in self.refs(table):
            return "reference"
        if f"{table}.{col}" in self.enums:
            return "enum"
        return "value"

    def flag_names(self, table: str, col: str, value: int) -> list[str]:
        """Semantic names of the bits of a value (registry schema/flags)."""
        d = FL.domain(f"{table}.{col}")
        return [d.by_sem[b].name if b in d.by_sem else f"bit {b}" for b in range(63) if value >> b & 1]

    def flag_problems(self, table: str, col: str, code: str, value) -> list[str]:
        e = CODE_OF.get(code)
        return FL.validate(f"{table}.{col}", e, value) if e else []

    def present(self, target: str, value, bit: int) -> bool | None:
        """Is the entity `value` of `target` present in expansion `bit`? None when not checked."""
        if target in NO_EXISTENCE or target not in self.existence:
            return None
        return bool(self.existence[target].get(value, 0) & bit)


class NameBook:
    """Names of the entities of one base, loaded per table on first use."""

    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn
        self.tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        self.maps: dict[str, dict] = {}

    def name(self, target: str, key):
        if target in SPAWN_OF:
            col, tmpl = SPAWN_OF[target]
            if target not in self.maps:
                self.maps[target] = dict(self.conn.execute(f"SELECT guid, {col} FROM {q(target)}")) \
                    if target in self.tables else {}
            ent = self.maps[target].get(key)
            return None if ent is None else self.name(tmpl, ent)
        if target not in NAMES:
            return None
        if target not in self.maps:
            src, k, n = NAMES[target]
            if src not in self.tables:
                self.maps[target] = {}
            else:
                has_mask = any(r[1] == "expansion_mask" for r in self.conn.execute(f"PRAGMA table_info({q(src)})"))
                order = " ORDER BY expansion_mask" if has_mask else ""
                self.maps[target] = {a: b for a, b in self.conn.execute(f"SELECT {q(k)}, {q(n)} FROM {q(src)}{order}")
                                     if b not in (None, "")}
        return self.maps[target].get(key)


# ====================================================================================== one comparison

class ColumnStat:
    """What changed in one column of one table and expansion."""

    def __init__(self, kind: str):
        self.kind = kind
        self.changes: list[tuple] = []          # (key, old, new)
        self.trans = Counter()                  # (old, new) -> entities
        self.bits_set = Counter()
        self.bits_cleared = Counter()
        self.nulls = Counter()                  # 'to NULL' / 'from NULL' (flags)
        self.rng = {}                           # 'old' / 'new' / 'delta' -> [min, max]

    def add(self, know: Knowledge, table: str, col: str, key, old, new) -> None:
        self.changes.append((key, old, new))
        self.trans[(_hashable(old), _hashable(new))] += 1
        if self.kind == "flags":
            if old is None or new is None:
                self.nulls["to NULL" if new is None else "from NULL"] += 1
            o, n = old or 0, new or 0
            self.bits_set.update(know.flag_names(table, col, n & ~o))
            self.bits_cleared.update(know.flag_names(table, col, o & ~n))
            return
        num = [x for x in (old, new) if isinstance(x, (int, float)) and not isinstance(x, bool)]
        for name, x in (("old", old), ("new", new)):
            if isinstance(x, (int, float)):
                r = self.rng.setdefault(name, [x, x])
                r[0], r[1] = min(r[0], x), max(r[1], x)
        if len(num) == 2:
            d = new - old
            r = self.rng.setdefault("delta", [d, d])
            r[0], r[1] = min(r[0], d), max(r[1], d)


def _hashable(x):
    return ("f", x.hex()) if isinstance(x, float) else x


def _unhash(x):
    return float.fromhex(x[1]) if isinstance(x, tuple) and len(x) == 2 and x[0] == "f" else x


class Comparison:
    """BEFORE -> AFTER, read as each core reads it. `ref` labels the reference ('' for a plain BEFORE AFTER)."""

    def __init__(self, ref: str, before: Path, after: Path, know: Knowledge, tables=None, threshold=LARGE_ENTITIES):
        self.ref, self.before_path, self.after_path = ref, Path(before), Path(after)
        self.know, self.only, self.threshold = know, set(tables) if tables else None, threshold
        self.a = know.db
        self.b = CmdbReader(before)
        self.books = (NameBook(self.a.conn), NameBook(self.b.conn))
        self.schema = {"tables_added": [], "tables_removed": [], "columns_added": {}, "columns_removed": {}}
        self.tables: dict[str, dict] = {}
        self.keycols: dict[str, list[str]] = {}
        self.warnings: list[dict] = []
        self.seconds = 0.0
        self._labels: dict = {}
        self._json: dict | None = None

    # ------------------------------------------------------------------ step 1: which entities differ in storage

    def changed_keys(self) -> dict[str, tuple[list[str], set]]:
        """{table: (logical key columns, keys whose stored rows differ)} of every table to read."""
        a, b = self.a, self.b
        conn = sqlite3.connect(f"file:{self.after_path}?mode=ro", uri=True)
        conn.execute("ATTACH DATABASE ? AS b", (f"file:{self.before_path}?mode=ro",))
        ta = {t for t in a.tables if not t.startswith("sqlite_")} - SKIP_TABLES
        tb = {t for t in b.tables if not t.startswith("sqlite_")} - SKIP_TABLES
        self.schema["tables_added"] = sorted(ta - tb)
        self.schema["tables_removed"] = sorted(tb - ta)
        out = {}
        for t in sorted(ta | tb):
            if t.endswith("_override") and t[:-len("_override")] in (ta | tb):
                continue
            if self.only is not None and t not in self.only:
                continue
            ref = a if t in ta else b
            key = [c for c in ref.primary_key(t) if c != "expansion_mask"] or \
                [c for c in ref.columns(t) if c != "expansion_mask"]
            if t in ta and t in tb and any(c not in a.columns(t) or c not in b.columns(t) for c in key):
                # another schema revision (a key column renamed or added): no row can be paired, so the table is not
                # compared; never select a missing column (SQLite would read "name" as a string)
                self.warn("schema", f"`{t}` has another key in the two bases ({', '.join(key)}; another schema "
                          "revision): not compared", table=t)
                continue
            ks = ", ".join(q(c) for c in key)
            keys = set()
            for part in [t] + ([t + "_override"] if t + "_override" in (ta | tb) else []):
                if part in ta and part in tb:
                    ca, cb = a.columns(part), b.columns(part)
                    if set(ca) - set(cb):
                        self.schema["columns_added"][part] = sorted(set(ca) - set(cb))
                    if set(cb) - set(ca):
                        self.schema["columns_removed"][part] = sorted(set(cb) - set(ca))
                    sel = ", ".join(q(c) for c in ca if c in cb)
                    for x, y in (("main", "b"), ("b", "main")):
                        keys.update(conn.execute(f"SELECT DISTINCT {ks} FROM (SELECT {sel} FROM {x}.{q(part)} "
                                                 f"EXCEPT SELECT {sel} FROM {y}.{q(part)})"))
                else:
                    keys.update(conn.execute(f"SELECT DISTINCT {ks} FROM {'main' if part in ta else 'b'}.{q(part)}"))
            if keys:
                out[t] = (key, keys)
        conn.close()
        return out

    # ------------------------------------------------------------------ step 2: read them as each core reads them

    @staticmethod
    def _read(db: CmdbReader, table: str, key: list[str], keys: set, bit: int | None) -> dict:
        """{key tuple: row} of the given keys, as the core of expansion `bit` reads them (None: plain table)."""
        if table not in db.tables:
            return {}
        conn = db.conn
        idx = ", ".join(f"k{i}" for i in range(len(key)))
        conn.execute("DROP TABLE IF EXISTS temp.report_keys")
        conn.execute(f"CREATE TEMP TABLE report_keys ({idx})")
        conn.executemany(f"INSERT INTO temp.report_keys VALUES ({', '.join('?' * len(key))})", keys)
        lhs = q(key[0]) if len(key) == 1 else "(" + ", ".join(q(c) for c in key) + ")"
        where = f"{lhs} IN (SELECT {idx} FROM temp.report_keys)"
        try:
            if bit is None:
                cols = db.columns(table)
                rows = [dict(zip(cols, r)) for r in conn.execute(f"SELECT * FROM {q(table)} WHERE {where}")]
                return {tuple(r[c] for c in key): r for r in rows}
            return db.keyed(table, bit, key, where)
        finally:
            conn.execute("DROP TABLE temp.report_keys")

    def run(self) -> "Comparison":
        t0 = time.time()
        for table, (key, keys) in self.changed_keys().items():
            self.keycols[table] = key
            try:
                self.table(table, key, keys)
            except CmdbReadError as ex:
                self.warn("unreadable", f"`{table}` cannot be read as a core reads it: {ex}", table=table)
        self.global_warnings()
        self.seconds = time.time() - t0
        return self

    def table(self, table: str, key: list[str], keys: set) -> None:
        know = self.know
        ref = self.a if table in self.a.tables else self.b
        kind = ref.kind(table)
        ca = self.a.columns(table) if table in self.a.tables else None
        cb = self.b.columns(table) if table in self.b.tables else None
        common = [c for c in ca if c in cb] if ca and cb else (ca or cb)
        cols = [c for c in common if c not in BOOK and c not in key]
        exps = [(ALL, None)] if kind == "plain" else know.expansions()
        named = not table.endswith("_locale") and any(c in OWN_NAME for c in cols)   # rows kept for their names
        res = {"kind": kind, "key": key, "expansions": {}}
        touched = set()
        absent_changes = defaultdict(dict)                 # (key, col) -> {code: new} where the column has no object
        applied_changes = defaultdict(dict)                # (key, col) -> {code: new} where it applies
        for code, bit in exps:
            before = self._read(self.b, table, key, keys, bit)
            after = self._read(self.a, table, key, keys, bit)
            stats: dict[str, ColumnStat] = {}
            changed, added, removed, rows = {}, {}, {}, {}
            for k in sorted(after.keys() | before.keys(), key=_sort_key):
                ra, rb = after.get(k), before.get(k)
                if rb is None:
                    added[k] = ra
                    continue
                if ra is None:
                    removed[k] = rb
                    continue
                diff = {}
                for c in cols:
                    if same(ra[c], rb[c]):
                        continue
                    if bit is not None and (table, c, bit) in know.absent:
                        absent_changes[(k, c)][code] = ra[c]
                        continue
                    applied_changes[(k, c)][code] = ra[c]
                    diff[c] = (rb[c], ra[c])
                if diff:
                    changed[k] = diff
                    if named:
                        rows[k] = ra
                    for c, (o, n) in diff.items():
                        st = stats.get(c) or stats.setdefault(c, ColumnStat(know.kind(table, c)))
                        st.add(know, table, c, k, o, n)
            touched.update(changed, added, removed)
            if changed or added or removed:
                res["expansions"][code] = {"changed": changed, "added": added, "removed": removed, "rows": rows,
                                           "columns": stats}
                self.entity_warnings(table, code, bit, changed, added, cols)
        res["storage_only"] = len(keys - touched)
        # a column without object changed in an expansion: explained when the same entity got the same value where the
        # column applies (the Pattern A base moved); otherwise a warning
        lone = defaultdict(list)
        for (k, c), per in absent_changes.items():
            done = applied_changes.get((k, c), {})
            for code, new in per.items():
                if not any(same(new, v) for v in done.values()):
                    lone[(c, code)].append(k)
        for (c, code), ks in sorted(lone.items()):
            self.warn("absent column", f"`{table}.{c}` has no object in {_exp(code)} (meta_absent_column) but changed "
                      f"there for {_n(len(ks), table)}: no core of that expansion reads it", table=table,
                      expansion=code, column=c, count=len(ks), keys=[list(k) for k in sorted(ks, key=_sort_key)])
        # one value for several expansions in a column read against each expansion's enumeration / client table
        multi = defaultdict(list)
        for (k, c), per in applied_changes.items():
            if "per_expansion_id" in know.meaning.get(f"{table}.{c}", ()) and len(per) > 1:
                vals = list(per.values())
                if all(same(v, vals[0]) for v in vals[1:]):
                    multi[c].append(k)
        for c, ks in sorted(multi.items()):
            self.warn("meaning", f"`{table}.{c}` is read against the enumeration or client table of each expansion "
                      f"(schema/meaning.py: per_expansion_id) and got one new value in several expansions for "
                      f"{_n(len(ks), table)}: check that it means the same in each", table=table, column=c,
                      count=len(ks), keys=[list(k) for k in sorted(ks, key=_sort_key)])
        if res["expansions"] or res["storage_only"]:
            self.tables[table] = res

    def entity_warnings(self, table: str, code: str, bit: int | None, changed: dict, added: dict, cols: list) -> None:
        """Invalid flags, references to absent entities and columns without description, in one expansion."""
        know = self.know
        refs = know.refs(table)
        bad_flags, bad_refs, undescribed = defaultdict(Counter), defaultdict(Counter), Counter()
        examples = defaultdict(list)
        items = [(k, c, new) for k, d in changed.items() for c, (_, new) in d.items()] + \
                [(k, c, r[c]) for k, r in added.items() for c in cols]
        for k, c, v in items:
            if bit is None:
                continue
            if know.kind(table, c) == "flags" and (table, c, bit) not in know.absent:
                for p in know.flag_problems(table, c, code, v):
                    bad_flags[c][p.split(": ", 1)[-1]] += 1
                    if len(examples[("flag", c)]) < 5:
                        examples[("flag", c)].append(list(k))
            if c in refs and isinstance(v, int) and v != 0:
                target, signed = refs[c]
                if know.present(target, abs(v) if signed else v, bit) is False:
                    bad_refs[c][target] += 1
                    if len(examples[("ref", c)]) < 5:
                        examples[("ref", c)].append([*k, v])
        for d in changed.values():
            for c in d:
                if know.describe(table, c) is None:
                    undescribed[c] += 1
        for c, probs in sorted(bad_flags.items()):
            for p, cnt in probs.most_common():
                self.warn("invalid flag", f"`{table}.{c}` in {_exp(code)}: {p} ({_n(cnt, table)})", table=table,
                          expansion=code, column=c, count=cnt, examples=examples[("flag", c)])
        for c, per in sorted(bad_refs.items()):
            for target, cnt in per.items():
                self.warn("reference", f"`{table}.{c}` in {_exp(code)}: {_n(cnt, table)} with a reference to an "
                          f"entity of `{target}` absent from {_exp(code)}", table=table, expansion=code, column=c,
                          count=cnt, target=target, examples=examples[("ref", c)])
        for c, cnt in sorted(undescribed.items()):
            self.warn("no description", f"`{table}.{c}` has no description in schema/descriptions.py "
                      f"({_n(cnt, table)} changed in {_exp(code)})", table=table, expansion=code, column=c, count=cnt)

    def global_warnings(self) -> None:
        per_exp = Counter()
        for table, res in self.tables.items():
            big = {}
            for code, x in res["expansions"].items():
                n = len(x["changed"]) + len(x["added"]) + len(x["removed"])
                per_exp[code] += n
                if n >= self.threshold:
                    big[code] = n
            if big:
                self.warn("large", f"`{table}`: " + ", ".join(f"{_exp(c)} {_n(n, table)}" for c, n in big.items())
                          + f" changed, added or removed (threshold {self.threshold:,} per expansion): the request "
                          "should state the rule and its proof", table=table, counts=big)
        real = [c for c, _ in self.know.expansions() if c in per_exp]
        if len(real) > 1:
            self.warn("expansions", "changes in " + ", ".join(f"{_exp(c)} ({per_exp[c]:,} entities)" for c in real)
                      + ": check that each expansion is meant", expansions=real)
        if any(self.schema.values()):
            self.warn("schema", "the two bases have different schemas: " + json.dumps(self.schema))
        self.warnings.sort(key=lambda w: WARNING_ORDER.index(w["kind"]))

    def warn(self, kind: str, text: str, **data) -> None:
        self.warnings.append({"kind": kind, "text": text, **data})

    # ------------------------------------------------------------------ naming

    def entity(self, table: str, key: tuple, row: dict | None = None) -> str:
        """`Name (key)` of an entity; `key (names of the entities its key refers to)` without a name of its own."""
        if (table, key) in self._labels:
            return self._labels[(table, key)]
        keytext = ", ".join(str(x) for x in key)
        own = None
        if (table in NAMES or table in SPAWN_OF) and len(key) == 1:
            own = self.name(table, key[0])
        if own is None and row and not table.endswith("_locale"):
            own = next((row[c] for c in OWN_NAME if isinstance(row.get(c), str) and row[c]), None)
        if own is not None:
            text = f"{_clip(own)} ({'guid ' if table in SPAWN_OF else ''}{keytext})"
        else:
            refs = self.know.refs(table)
            names = []
            for c, v in zip(self.keycols.get(table, []), key):
                if c in refs and isinstance(v, int) and v != 0:
                    nm = self.name(refs[c][0], abs(v) if refs[c][1] else v)
                    if nm:
                        names.append(_clip(nm))
            text = keytext + (f" ({' / '.join(names)})" if names else "")
        self._labels[(table, key)] = text
        return text

    def name(self, target: str, value):
        """Name of an entity of `target`, from the after base, else the before base (a removed entity)."""
        for nb in self.books:
            n = nb.name(target, value)
            if n is not None:
                return n
        return None

    def show(self, table: str, col: str, v, kind: str) -> str:
        """A value as the reviewer reads it: enumeration names, reference names, quoted texts."""
        if v is None:
            return "NULL"
        if kind == "enum":
            nm = self.know.enums[f"{table}.{col}"].get(v)
            return f"{v} ({nm})" if nm else str(v)
        if kind == "reference" and isinstance(v, int) and v != 0:
            target, signed = self.know.refs(table)[col]
            nm = self.name(target, abs(v) if signed else v)
            return f"{v} ({_clip(nm)})" if nm else str(v)
        if isinstance(v, str):
            return json.dumps(_clip(v, 60), ensure_ascii=False)
        return repr(v) if isinstance(v, float) else str(v)

    def show_change(self, table: str, col: str, kind: str, old, new) -> str:
        if kind == "flags":
            parts = [f"+{x}" for x in self.know.flag_names(table, col, (new or 0) & ~(old or 0))] + \
                    [f"−{x}" for x in self.know.flag_names(table, col, (old or 0) & ~(new or 0))]
            if old is None or new is None:
                parts.insert(0, f"{self.show(table, col, old, 'value')} → {self.show(table, col, new, 'value')}")
            return " ".join(parts)
        return f"{self.show(table, col, old, kind)} → {self.show(table, col, new, kind)}"

    # ------------------------------------------------------------------ output

    def to_json(self) -> dict:
        if self._json is not None:
            return self._json
        tables = {}
        for t, res in self.tables.items():
            exps = {}
            for code, x in res["expansions"].items():
                cols = {}
                for c, st in sorted(x["columns"].items()):
                    d = self.know.describe(t, c)
                    cols[c] = {
                        "kind": st.kind, "entities": len(st.changes),
                        "description": first_sentence(d.meaning) if d else None, "unit": (d.unit or None) if d else None,
                        "link": self.know.link(t, c) or None,
                        "transitions": [{"old": _unhash(o), "new": _unhash(n), "count": cnt}
                                        for (o, n), cnt in st.trans.most_common()],
                        **({"bits_set": dict(st.bits_set.most_common()),
                            "bits_cleared": dict(st.bits_cleared.most_common()), "nulls": dict(st.nulls)}
                           if st.kind == "flags" else {"ranges": st.rng}),
                        "changes": [{"key": list(k), "name": self.entity(t, k, x["rows"].get(k)), "old": o, "new": n}
                                    for k, o, n in st.changes],
                    }
                exps[code] = {
                    "changed": [{"key": list(k), "name": self.entity(t, k, x["rows"].get(k)), "columns": sorted(d)}
                                for k, d in x["changed"].items()],
                    "added": [{"key": list(k), "name": self.entity(t, k, r)} for k, r in x["added"].items()],
                    "removed": [{"key": list(k), "name": self.entity(t, k, r)} for k, r in x["removed"].items()],
                    "columns": cols,
                }
            tables[t] = {"kind": res["kind"], "key": res["key"], "description": _table_text(t),
                         "link": self.know.link(t) or None, "storage_only": res["storage_only"], "expansions": exps}
        self._json = {"reference": self.ref, "before": base_info(self.b), "schema": self.schema,
                      "summary": {t: {code: {k: len(x[k]) for k in ("changed", "added", "removed")}
                                      for code, x in res["expansions"].items()} for t, res in self.tables.items()},
                      "warnings": self.warnings, "tables": tables, "seconds": round(self.seconds, 1)}
        return self._json


WARNING_ORDER = ["unreadable", "schema", "invalid flag", "reference", "absent column", "meaning", "no description",
                 "large", "expansions"]


def _values_hint(d) -> str:
    """The `values` of a description when it says something short beyond the type (D30 float32 boilerplate dropped)."""
    v = d.values
    if v.startswith(DESC.F32):
        v = v[len(DESC.F32):].lstrip("; ")
    return v if v and len(v) <= 160 else ""


def _exp(code: str) -> str:
    return "all expansions" if code == ALL else DISPLAY.get(code, code)


def _table_text(table: str) -> str | None:
    t = DESC.TABLES.get(table)
    return first_sentence(t) if t else None


def _sort_key(k):
    return tuple((0, x) if isinstance(x, (int, float)) else (1, str(x)) for x in k)


def _clip(s, n: int = 50) -> str:
    s = " ".join(str(s).split())
    return s if len(s) <= n else s[:n - 1] + "…"


def _n(n: int, table: str) -> str:
    one, many = NOUN.get(table, ("entry", "entries"))
    return f"{n:,} {one if n == 1 else many}"


def _num(x, sign: bool = False, digits: int | None = None) -> str:
    """A number; a computed float (a difference) rounded to `digits` significant digits."""
    s = (f"{x:.{digits}g}" if digits else repr(x)) if isinstance(x, float) else f"{x}"
    return "+" + s if sign and x > 0 else s


def base_info(db: CmdbReader) -> dict:
    info = {"path": db.path.name}
    try:
        row = db.conn.execute("SELECT version_major, version_minor, channel, title, pending_updates, content_sha256 "
                              "FROM meta_release").fetchone()
    except sqlite3.Error:
        row = None
    if row:
        info.update(dict(zip(("version_major", "version_minor", "channel", "title", "pending_updates",
                              "content_sha256"), row)))
    return info


# ====================================================================================== Markdown

def md_escape(s: str) -> str:
    return str(s).replace("|", "\\|").replace("\n", " ").replace("<", "&lt;")


class Markdown:
    """The comparisons rendered at one level of detail; render_markdown() lowers the level until the text fits."""
    LEVELS = [  # (named examples per column, examples per table and expansion, added / removed named)
        (3, 20, 20), (3, 8, 10), (2, 3, 5), (1, 0, 3), (0, 0, 0)]

    def __init__(self, title: str, after: CmdbReader, level: int = 0):
        self.title, self.after = title, after
        self.inline, self.examples, self.names = self.LEVELS[level]

    def header(self, comps: list[Comparison]) -> list[str]:
        def base(db):
            i = base_info(db)
            return f"`{i['path']}`" + (f" ({md_escape(i['title'])})" if i.get("title") else "")
        refs = "; ".join(f"{c.ref or 'before'}: {base(c.b)}" for c in comps)
        return [f"## {md_escape(self.title)}", "", f"After: {base(self.after)}; {refs}.", "",
                "Read as the core of each expansion reads the base. Warnings are signals for the review, never a "
                "refusal. The JSON report has every change.", ""]

    def comparison(self, c: Comparison, same_as: str | None) -> tuple[list[str], list[tuple[str, list[str]]]]:
        """(head lines: title, summary, warnings; [(table, detail lines)]) of one comparison."""
        head = [f"### Against {c.ref} (`{c.b.path.name}`)" if c.ref else "### Changes", ""]
        if same_as is not None:
            return head + [f"Same changes as against {same_as}.", ""], []
        if not c.tables:
            return head + ["No change read by any core." + (
                " Schema: " + md_escape(json.dumps(c.schema)) if any(c.schema.values()) else ""), ""], []
        exps = [code for code, _ in c.know.expansions()]
        if any(ALL in r["expansions"] for r in c.tables.values()):
            exps.append(ALL)
        head += ["| Table | " + " | ".join(_exp(e).capitalize() if e == ALL else _exp(e) for e in exps) + " |",
                 "|---|" + "---|" * len(exps)]
        total = Counter()
        for t, res in c.tables.items():
            if not res["expansions"]:
                continue
            cells = []
            for e in exps:
                x = res["expansions"].get(e)
                total[e] += sum(len(x[k]) for k in ("changed", "added", "removed")) if x else 0
                cells.append(", ".join(f"{len(x[k]):,} {k}" for k in ("changed", "added", "removed") if x[k])
                             if x else "")
            head.append(f"| `{t}` | " + " | ".join(cells) + " |")
        head += ["| **Entities** | " + " | ".join(f"**{total[e]:,}**" if total[e] else "" for e in exps) + " |", ""]
        storage = {t: r["storage_only"] for t, r in c.tables.items() if r["storage_only"]}
        if storage:
            head += ["Stored differently, read the same by every core (storage only): " + ", ".join(
                f"`{t}` {_n(n, t)}" for t, n in storage.items()) + ".", ""]
        if c.warnings:
            head += [f"**Warnings** ({len(c.warnings)})", ""] + [f"- {w['kind']}: {md_escape(w['text'])}"
                                                                for w in c.warnings[:30]]
            if len(c.warnings) > 30:
                head.append(f"- … {len(c.warnings) - 30} more warnings in the JSON report")
            head.append("")
        return head, [(t, self.table(c, t, res)) for t, res in c.tables.items() if res["expansions"]]

    def table(self, c: Comparison, t: str, res: dict) -> list[str]:
        tt = _table_text(t)
        link = c.know.link(t)
        out = [f"#### {f'[`{t}`]({link})' if link else f'`{t}`'}" + (f": {md_escape(tt)}" if tt else ""), ""]
        for code, x in res["expansions"].items():
            out += [f"**{_exp(code).capitalize() if code == ALL else _exp(code)}**: " + ", ".join(
                f"{_n(len(x[k]), t)} {k}" for k in ("changed", "added", "removed") if x[k]), ""]
            for col, st in sorted(x["columns"].items(), key=lambda kv: (-len(kv[1].changes), kv[0])):
                out.append("- " + self.column(c, t, col, st, x["rows"]))
            for kind in ("added", "removed"):
                ents = x[kind]
                if ents and self.names:
                    shown = [md_escape(c.entity(t, k, r)) for k, r in list(ents.items())[:self.names]]
                    more = f"; … {len(ents) - len(shown):,} more" if len(ents) > len(shown) else ""
                    out.append(f"- {kind.capitalize()}: " + "; ".join(shown) + more)
            out.append("")
            if self.examples and x["changed"]:
                ex = list(x["changed"].items())[:self.examples]
                out += [f"<details><summary>Examples ({len(ex):,} of {_n(len(x['changed']), t)})</summary>", ""]
                for k, d in ex:
                    out.append(f"- {md_escape(c.entity(t, k, x['rows'].get(k)))}: " + "; ".join(
                        f"`{col}` {md_escape(c.show_change(t, col, x['columns'][col].kind, o, n))}"
                        for col, (o, n) in sorted(d.items())))
                out += ["", "</details>", ""]
        return out

    def column(self, c: Comparison, t: str, col: str, st: ColumnStat, rows: dict) -> str:
        d = c.know.describe(t, col)
        link = c.know.link(t, col)
        s = f"{f'[`{col}`]({link})' if link else f'`{col}`'}, {_n(len(st.changes), t)}: " + \
            (md_escape(first_sentence(d.meaning)) if d else "*(no description)*") + \
            (f" Unit: {md_escape(d.unit)}." if d and d.unit else "")
        values = _values_hint(d) if d and st.kind == "value" else ""
        if values:
            s += f" Values: {md_escape(values)}."
        if d and d.null and any(o is None or n is None for o, n in st.trans):
            s += f" NULL: {md_escape(d.null)}."
        s += " "
        if st.kind == "flags":
            bits = [f"+`{b}` ×{n:,}" for b, n in st.bits_set.most_common()] + \
                   [f"−`{b}` ×{n:,}" for b, n in st.bits_cleared.most_common()] + \
                   [f"{k} ×{n:,}" for k, n in st.nulls.items()]
            s += "Bits: " + ", ".join(bits[:8]) + (f", … {len(bits) - 8} more" if len(bits) > 8 else "") + "."
        else:
            s += "; ".join(f"{md_escape(c.show_change(t, col, st.kind, _unhash(o), _unhash(n)))} ×{cnt:,}"
                           for (o, n), cnt in st.trans.most_common(3))
            if len(st.trans) > 3:
                s += f"; … {len(st.trans) - 3:,} other changes"
            if st.kind == "value" and len(st.trans) > 1 and "delta" in st.rng:
                (lo, hi), (nlo, nhi), (dlo, dhi) = st.rng["old"], st.rng["new"], st.rng["delta"]
                s += f" (old {_num(lo)}..{_num(hi)}, new {_num(nlo)}..{_num(nhi)}, change {_num(dlo, True, 6)}.." \
                     f"{_num(dhi, True, 6)})"
            s += "."
        if self.inline:
            ex = [md_escape(c.entity(t, k, rows.get(k))) for k, _, _ in st.changes[:self.inline]]
            s += " E.g. " + ", ".join(ex) + (", …" if len(st.changes) > len(ex) else "") + "."
        return s


def render_markdown(title: str, after: CmdbReader, comps: list[Comparison], max_chars: int = MAX_CHARS) -> str:
    """The report in Markdown, at most max_chars characters: fewer examples first, then whole table sections dropped
    (named in a closing note). A comparison that finds exactly what an earlier one found says so in one line."""
    essences = [json.dumps(_essence(c), sort_keys=True, default=str) for c in comps]
    sames = [next((comps[j].ref for j in range(i) if essences[j] == essences[i]), None) for i in range(len(comps))]
    for level in range(len(Markdown.LEVELS)):
        m = Markdown(title, after, level)
        header = m.header(comps)
        blocks = [m.comparison(c, s) for c, s in zip(comps, sames)]
        text = "\n".join(header + [ln for head, secs in blocks for ln in head + [x for _, s in secs for x in s]])
        if len(text) <= max_chars:
            return text
    # the lowest level still does not fit: every head, then whole table sections while they fit
    fixed = len("\n".join(header + [ln for head, _ in blocks for ln in head]))
    budget = max_chars - fixed - 1200
    omitted, kept = [], [[] for _ in blocks]
    for i, (_, secs) in enumerate(blocks):
        for t, lines in secs:
            size = len("\n".join(lines)) + 1
            if size <= budget:
                kept[i] += lines
                budget -= size
            else:
                omitted.append(f"{comps[i].ref + ': ' if comps[i].ref else ''}{t}")
    note = ["", f"**Truncated** to fit a comment: {len(omitted)} table section(s) omitted ("
            + ", ".join(f"`{x}`" for x in omitted[:15]) + (", …" if len(omitted) > 15 else "")
            + "); the JSON report has them."]
    out = list(header)
    for (head, _), k in zip(blocks, kept):
        out += head + k
    return "\n".join(out + note)[:max_chars]


def _essence(c: Comparison) -> dict:
    """What a comparison found, without the identity of its reference."""
    j = c.to_json()
    return {"schema": j["schema"], "tables": j["tables"], "warnings": j["warnings"]}


# ====================================================================================== entry point

def build(after: Path, refs: list[tuple[str, Path]], title: str | None = None, tables=None,
          threshold: int = LARGE_ENTITIES, docs_url: str = DOCS_URL, max_chars: int = MAX_CHARS) -> tuple[dict, str]:
    """(JSON report, Markdown) of AFTER against each (label, reference) in order."""
    t0 = time.time()
    after = Path(after)
    a = CmdbReader(after)
    try:
        know = Knowledge(a, docs_url)
        comps = [Comparison(label, path, after, know, tables, threshold).run() for label, path in refs]
        title = title or f"cmdb change report: {after.name}"
        md = render_markdown(title, a, comps, max_chars)
        js = {"title": title, "after": base_info(a),
              "thresholds": {"large_entities": threshold, "max_chars": max_chars},
              "comparisons": [c.to_json() for c in comps], "markdown_chars": len(md),
              "seconds": round(time.time() - t0, 1)}
        for c in comps:
            c.b.close()
    finally:
        a.close()
    return js, md


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("bases", nargs="+", type=Path, help="BEFORE AFTER, or AFTER alone with --against")
    ap.add_argument("--against", action="append", default=[], metavar="LABEL=BASE",
                    help="a reference to compare AFTER with, in report order (stable=..., then nightly=...)")
    ap.add_argument("--title", help="title of the report (e.g. the title of the pull request)")
    ap.add_argument("--md", type=Path, help="write the Markdown here (default: print it)")
    ap.add_argument("--json", type=Path, help="write the full JSON report here")
    ap.add_argument("--table", nargs="*", help="only these tables (debugging)")
    ap.add_argument("--large", type=int, default=LARGE_ENTITIES,
                    help=f"threshold of the warning `large` (default {LARGE_ENTITIES:,})")
    ap.add_argument("--max-chars", type=int, default=MAX_CHARS, help=f"size of the Markdown (default {MAX_CHARS:,})")
    ap.add_argument("--docs-url", default=DOCS_URL, help="base URL of docs/ for the links (empty = no link)")
    a = ap.parse_args(argv)
    if a.against:
        if len(a.bases) != 1:
            ap.error("with --against, give AFTER alone")
        refs = []
        for x in a.against:
            label, sep, path = x.partition("=")
            if not sep or not label or not path:
                ap.error(f"--against {x!r}: expected LABEL=BASE")
            refs.append((label, Path(path)))
        after = a.bases[0]
    else:
        if len(a.bases) != 2:
            ap.error("give BEFORE AFTER (or AFTER alone with --against)")
        refs, after = [("", a.bases[0])], a.bases[1]
    for p in [after] + [p for _, p in refs]:
        if not p.is_file():
            ap.error(f"no such base: {p}")
    js, md = build(after, refs, a.title, a.table, a.large, a.docs_url, a.max_chars)
    if a.json:
        a.json.write_text(json.dumps(js, ensure_ascii=False, separators=(",", ":"), default=str) + "\n",
                          encoding="utf-8")
    if a.md:
        a.md.write_text(md + "\n", encoding="utf-8")
        per = "; ".join(f"{(c['reference'] + ': ') if c['reference'] else ''}{len(c['tables'])} table(s) changed, "
                        f"{len(c['warnings'])} warning(s)" for c in js["comparisons"])
        print(f"report: {per}; {len(md):,} characters of Markdown -> {a.md}" + (f", JSON -> {a.json}" if a.json else "")
              + f" ({js['seconds']} s)")
    else:
        print(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
