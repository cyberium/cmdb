"""Translations (D12, D21, D53-D57): what the *_locale tables are made of. Shared by the translation step
(generator/tables/translations.py) and by the choice of broadcast_text among identical ones (texts.py, D53).

Sources of a translation (stage 1, read-only):
  first level  the world database of each expansion as the official install leaves it (out/sources/<exp>-world.sqlite):
               broadcast_text_locale (locales/BroadcastTextLocales.sql) in the 3, tbc locales_* (locales/OtherLocales.sql
               then OtherLocales_cmangos_fixes.sql). A first-level row CLAIMS its own expansion.
  sub-folders  locales/{German,Russian,Chinese}/*.sql of the 3 DB repositories, never installed by InstallFullDB.sh
               (out/sources/locales-subdirs.sqlite, generator/load_locales.py). A VERSION of a file (same bytes)
               claims every expansion whose repository holds it.
A translation is a non-empty text: '' and NULL are no translation (the cores skip an empty string and show English).

Anchor (D54): which English text a translation translates. It then applies to every expansion whose English text of
that field is exactly the same, in the same lineage of a recycled id (D21, D49). Versions of a field = distinct
(lineage, English text) over the expansions where the entity (or child row) exists and the field is not absent.
Per distinct text of a field (claims of every source carrying it pooled):
  1. evidence, independent of the language: a non-empty translation does not translate an empty English text; its
     digits and $-codes equal those of exactly one remaining version; it is identical to exactly one version's English
     (untranslated); or a single version remains;
  2. claims: the only version among the claimed expansions;
  3. the claims span several versions: the version proven (1) for other fields of a source row carrying this text,
     else the version of the most recent claimed expansion.
Choice per expansion among the texts anchored to its version (D55): digits and $-codes of its English text, not a copy
of the English text, no script defect, then the first level of that expansion, then the sub-folder versions (newest
first), then the first level of the other expansions (most recent first), then the text itself.
A text written in no *_locale table (orphan, or beaten everywhere) is archived in legacy_locale_text, one row per source
(D59, generator/tables/translations.py); its source is a first level (FIRST_LEVEL_DATES) or a sub-folder version.
"""
from __future__ import annotations

import re
import sqlite3
from collections import defaultdict
from dataclasses import dataclass, field

from .reader import BIT, EXPS
import sources as src  # noqa: E402  (tools/sources.py, on the path since generator.reader)

ORDER = {e: i for i, e in enumerate(EXPS)}           # v < t < w: "most recent" = highest
LEGACY = ("koKR", "frFR", "deDE", "zhCN", "zhTW", "esES", "esMX", "ruRU")   # legacy columns _loc1 .. _loc8
LOCALES = LEGACY + ("ptBR",)       # ptBR: broadcast_text_locale only, read by no core (kept, D56)
# Date of the snapshot commit of each DB repository (tools/sources.SNAPSHOT): the source version of a first-level text
# in the archive legacy_locale_text (D59). A new snapshot commit stops the translation step until it is dated here.
FIRST_LEVEL_DATES = {"b6560b03": "2026-12-14", "07158300": "2026-12-14", "f14ca299": "2026-12-13"}
FIRST_LEVEL = "first level"


def first_level_version(e: str) -> tuple[str, str]:
    """(commit, date) of the first level of expansion e: the snapshot commit of its DB repository."""
    sha = src.SNAPSHOT[e]["db"]
    if sha not in FIRST_LEVEL_DATES:
        raise RuntimeError(f"{e}: snapshot commit {sha} of the DB not dated in generator/locales.FIRST_LEVEL_DATES")
    return sha, FIRST_LEVEL_DATES[sha]


@dataclass(frozen=True)
class Spec:
    table: str                     # cmdb *_locale table
    keys: tuple                    # its key columns (without locale and expansion_mask)
    fields: tuple                  # (cmdb text column, legacy column prefix) ; vertical: legacy column itself
    legacy: str                    # source table
    legacy_keys: tuple             # source key columns, in the order of `keys` (quest goals: the quest only)
    english: str                   # cmdb table holding the English text
    english_cols: tuple            # English column of each field, in the order of `fields`
    lineage: str | None = None     # meta_recycled_id.table_name of keys[0]
    where: str = ""                # source filter
    vertical: bool = False         # broadcast_text_locale: one source row per (Id, Locale)
    slots: tuple = ()              # quest_req_goal_locale: ObjectiveText<slot>_loc<n>, slot = second key


def _f(*names):
    return tuple((n, n) for n in names)


SPECS = (
    Spec("broadcast_text_locale", ("broadcast_text_id",), (("text_male", "Text_lang"), ("text_female", "Text1_lang")),
         "broadcast_text_locale", ("Id",), "broadcast_text_version", ("text_male", "text_female"), vertical=True),
    Spec("creature_template_locale", ("creature_id",), _f("name", "subname"), "locales_creature", ("entry",),
         "creature_template", ("name", "subname"), "creature_template"),
    Spec("gameobject_template_locale", ("gameobject_id",), _f("name", "opening_text", "closing_text"), "locales_gameobject",
         ("entry",), "gameobject_template", ("name", "opening_text", "closing_text"), "gameobject_template"),
    Spec("item_template_locale", ("item_id",), _f("name", "description"), "locales_item", ("entry",),
         "item_template", ("name", "description"), "item_template"),
    Spec("quest_template_locale", ("quest_id",),
         (("title", "Title"), ("details", "Details"), ("objectives", "Objectives"), ("offer_reward_text", "OfferRewardText"),
          ("request_items_text", "RequestItemsText"), ("end_text", "EndText"), ("completed_text", "CompletedText")),
         "locales_quest", ("entry",), "quest_template",
         ("title", "details", "objectives", "offer_reward_text", "request_items_text", "end_text", "completed_text"), "quest_template"),
    Spec("quest_req_goal_locale", ("quest_id", "slot"), (("objective_text", "ObjectiveText"),), "locales_quest", ("entry",),
         "quest_req_goal", ("objective_text",), "quest_template", slots=(1, 2, 3, 4)),
    Spec("gossip_menu_option_locale", ("gossip_menu_id", "option_index"), _f("option_text", "box_text"),
         "locales_gossip_menu_option", ("menu_id", "id"), "gossip_menu_option", ("option_text", "box_text")),
    Spec("page_text_locale", ("page_text_id",), (("text", "Text"),), "locales_page_text", ("entry",), "page_text_version", ("text",)),
    Spec("point_of_interest_locale", ("point_of_interest_id",), _f("icon_name"), "locales_points_of_interest", ("entry",),
         "point_of_interest_version", ("icon_name",)),
    Spec("creature_quest_greeting_locale", ("creature_id",), (("text", "Text"),), "locales_questgiver_greeting", ("Entry",),
         "creature_quest_greeting", ("text",), "creature_template", where="Type = 0"),
    Spec("gameobject_quest_greeting_locale", ("gameobject_id",), (("text", "Text"),), "locales_questgiver_greeting", ("Entry",),
         "gameobject_quest_greeting", ("text",), "gameobject_template", where="Type = 1"),
    Spec("trainer_greeting_locale", ("creature_id",), (("text", "Text"),), "locales_trainer_greeting", ("Entry",),
         "trainer_greeting", ("text",), "creature_template"),
    Spec("areatrigger_teleport_locale", ("areatrigger_teleport_id",), (("failed_text", "Text"),), "locales_areatrigger_teleport",
         ("Entry",), "areatrigger_teleport_version", ("failed_text",)),
    Spec("achievement_reward_locale", ("achievement_id", "gender"), _f("subject", "text"), "locales_achievement_reward",
         ("entry", "gender"), "achievement_reward", ("subject", "text")),
    Spec("server_string_locale", ("server_string_id",), (("content", "content"),), "mangos_string", ("entry",),
         "server_string_version", ("content",)),
)
SPEC = {s.table: s for s in SPECS}


# ------------------------------------------------------------------------------------------------- evidence

RE_DIGITS = re.compile(r"\d+")
RE_CODE = re.compile(r"\$[A-Za-z]")
RE_MARK = re.compile(r"\$[AC-Za-ac-z]")             # $-codes but $B / $b (a line break: translators move them)
RE_WORD = re.compile(r"\w+")
RE_LATIN = re.compile(r"[A-Za-z]")
SCRIPT = {"ruRU": re.compile(r"[Ѐ-ӿ]"), "zhCN": re.compile(r"[㐀-鿿豈-﫿]"),
          "zhTW": re.compile(r"[㐀-鿿豈-﫿]"), "koKR": re.compile(r"[가-힯ᄀ-ᇿ㄰-㆏]")}


def fingerprint(text: str) -> tuple:
    """Numbers (runs of decimal digits, any script, as integers) and $-codes ($N, $C, $R, $G...; not the line break
    $B, which translators move freely) of a text: what a translation keeps from the English text, in any language."""
    t = text or ""
    return tuple(sorted(int(x) for x in RE_DIGITS.findall(t))), tuple(sorted(c.lower() for c in RE_MARK.findall(t)))


def script_defect(locale: str, text: str) -> bool:
    """Latin letters (outside $-codes) without any letter of the script of the language (ruRU, zh*, koKR), or a word
    mixing Latin and Cyrillic letters (ruRU): an untranslated text or a typo ('cмерти' with a Latin c)."""
    rx = SCRIPT.get(locale)
    if rx is None:
        return False
    plain = RE_CODE.sub("", text)
    if RE_LATIN.search(plain) and not rx.search(plain):
        return True
    return locale == "ruRU" and any(rx.search(w) and RE_LATIN.search(w) for w in RE_WORD.findall(plain))


@dataclass
class Version:
    """One English version of a field of an entity: its text in a lineage, and the expansions that have it."""
    lineage: int
    en: str
    exts: set = field(default_factory=set)

    def top(self) -> int:
        return max(ORDER[e] for e in self.exts)


@dataclass
class Cand:
    """A distinct translated text of one field (entity, locale), with what every source carrying it says."""
    claims: set = field(default_factory=set)          # expansions claimed (first level of e, or repositories of a version)
    fl: set = field(default_factory=set)              # expansions whose first level carries it
    sub: tuple | None = None                          # best sub-folder version: (yyyymmdd, repositories, sha256, path, date)
    rows: list = field(default_factory=list)          # source rows carrying it (index into the group rows)
    anchor: Version | None = None
    how: str = ""                                     # evidence / single / claim / row / recent / orphan


def evidence(versions: list[Version], text: str) -> tuple[Version | None, str]:
    """Step 1 of the anchor: the version proven by the text alone, or None."""
    if len(versions) == 1:
        return versions[0], "single"
    rem = [v for v in versions if v.en] or versions        # a translation never translates an empty English text
    fp = fingerprint(text)
    hits = [v for v in rem if fingerprint(v.en) == fp]
    if len(hits) == 1 and len(rem) > 1:
        return hits[0], "evidence"
    eq = [v for v in rem if v.en == text]
    if len(eq) == 1:
        return eq[0], "evidence"
    if len(rem) == 1:
        return rem[0], "evidence"
    return None, ""


def anchor_group(versions: dict, rows: list, nfields: int) -> dict:
    """Anchors of every text of one (entity, locale). `versions`: field index -> [Version]; `rows`: source rows
    (claims, fl expansion or None, sub rank or None, texts per field). Returns {(field index, text): Cand}."""
    cands: dict = {}
    for ri, (claims, fl, sub, texts) in enumerate(rows):
        for fi in range(nfields):
            t = texts[fi]
            if not t:
                continue
            c = cands.get((fi, t))
            if c is None:
                c = cands[(fi, t)] = Cand()
            c.claims |= claims
            if fl is not None:
                c.fl.add(fl)
            if sub is not None and (c.sub is None or sub > c.sub):
                c.sub = sub
            c.rows.append(ri)
    todo = []
    for (fi, t), c in cands.items():
        vs = versions.get(fi) or []
        if not vs:
            c.how = "orphan"
            continue
        v, how = evidence(vs, t)
        if v is not None:
            c.anchor, c.how = v, how
            continue
        rem = [x for x in vs if x.en] or vs
        claimed = [x for x in rem if x.exts & c.claims]
        if len(claimed) == 1:
            c.anchor, c.how = claimed[0], "claim"
        elif claimed:
            todo.append((fi, t, c, claimed))
        else:
            c.anchor, c.how = max(rem, key=Version.top), "recent"
    for fi, t, c, claimed in todo:                            # step 3: other fields of the same source rows
        proven = None
        for ri in c.rows:
            texts = rows[ri][3]
            for fj in range(nfields):
                if fj == fi or not texts[fj]:
                    continue
                o = cands[(fj, texts[fj])]
                if o.how in ("evidence",):
                    proven = set(o.anchor.exts) if proven is None else proven & o.anchor.exts
        hit = [x for x in claimed if proven and x.exts & proven]
        if len(hit) == 1:
            c.anchor, c.how = hit[0], "row"
        else:                                                 # the version of the most recent claimed expansion
            c.anchor, c.how = max(claimed, key=lambda x: max(ORDER[e] for e in x.exts & c.claims)), "recent"
    return cands


def bt_scores(ctx, per: dict):
    """D53: score(id, male text, female text) = (number of locales, number of translated fields) that the
    translations of broadcast_text `id` give its version with these English texts, counting what a core shows: a female
    translation only if the English female text is not empty (else BroadcastText::GetText takes the male texts).
    Anchored as in the translation step: the versions made from an npc_text option add no English text (D46) and are
    never claimed."""
    spec = SPEC["broadcast_text_locale"]
    vers: dict = defaultdict(lambda: ({}, {}))
    for e in EXPS:
        for r in per[e]:
            for fi, col in enumerate(("text_male", "text_female")):
                en = r[col] or ""
                d = vers[r["broadcast_text_id"]][fi]
                v = d.get(en)
                if v is None:
                    v = d[en] = Version(0, en)
                v.exts.add(e)
    have: dict = defaultdict(set)                            # (id, field, English text) -> locales
    for (key, loc), rows in source_rows(ctx, spec).items():
        b = key[0]
        fv = {fi: sorted(vers[b][fi].values(), key=Version.top) for fi in (0, 1)} if b in vers else {}
        for (fi, _), c in anchor_group(fv, rows, 2).items():
            if c.anchor is not None and (fi == 0 or c.anchor.en):     # a female text is shown only if the English has one
                have[(b, fi, c.anchor.en)].add(loc)

    def score(b: int, male, female) -> tuple:
        m, f = have.get((b, 0, male or ""), set()), have.get((b, 1, female or ""), set())
        return len(m | f), len(m) + len(f)
    return score


CRITERIA = ("digits and $-codes", "not a copy of the English text", "script", "source")

# D58: a first-level text over an English text empty in its expansion is what the core of that expansion shows (every
# Load*Locales keeps a non-empty string whatever the English one; each reader below replaces the English text by it):
# it is the value of that expansion (R-LOC-GOAL-KEPT, R-LOC-FL-SHOWN). Fields proven, per core (C++ lines pinned in
# schema/capability_pins.PINS["first_level_shown"]); a case outside them and NOT_SHOWN_ON_EMPTY stops the build.
SHOWN_ON_EMPTY = {
    ("t", "creature_template_locale", "subname"),        # QueryHandler.cpp:188 GetCreatureLocaleStrings
    ("t", "item_template_locale", "description"),        # ItemHandler.cpp:299 GetItemLocaleStrings
    ("t", "quest_template_locale", "details"),           # QuestHandler.cpp:241, GossipDef.cpp:362
    ("t", "quest_template_locale", "objectives"),        # QuestHandler.cpp:243, GossipDef.cpp:364
    ("t", "quest_template_locale", "end_text"),          # QuestHandler.cpp:245
    ("t", "quest_template_locale", "offer_reward_text"),  # GossipDef.cpp:461
    ("t", "quest_template_locale", "request_items_text"),  # GossipDef.cpp:547, tested after it (l. 552)
    ("t", "quest_req_goal_locale", "objective_text"),    # QuestHandler.cpp:249
    ("t", "broadcast_text_locale", "text_male"),         # ObjectMgr.h:130 BroadcastText::GetText
}
# never shown: BroadcastText::GetText takes the female texts only when the English female text is not empty (no caller
# passes forceGender), in the 3 cores
NOT_SHOWN_ON_EMPTY = {("broadcast_text_locale", "text_female")}
SHOWN_CRITERION = "first level shown over an empty English text (D58)"


def shown_on_empty(e: str, table: str, column: str, key, locale: str) -> bool:
    """Whether the core of e shows a first-level text of table.column whose English text is empty there."""
    if (table, column) in NOT_SHOWN_ON_EMPTY:
        return False
    if (e, table, column) not in SHOWN_ON_EMPTY:
        raise RuntimeError(f"{e} {table}.{column} {key} {locale}: first-level text over an empty English text; prove "
                           f"whether the core of {e} shows it (generator/locales.SHOWN_ON_EMPTY)")
    return True


def rank(c: Cand, text: str, e: str, en: str, locale: str) -> tuple:
    """Sort key of a text anchored to the version of expansion e (smallest wins): evidence first, then the source."""
    if e in c.fl:
        source = (0,)
    elif c.sub is not None:
        source = (1, -c.sub[0], -c.sub[1], c.sub[2])
    else:
        source = (2, -max(ORDER[x] for x in c.fl))
    return (fingerprint(text) != fingerprint(en), text == en, script_defect(locale, text), source, text)


def criterion(a: tuple, b: tuple) -> str:
    """Name of the first criterion of rank() telling a winner `a` from a loser `b`."""
    for i, name in enumerate(CRITERIA):
        if a[i] != b[i]:
            return name
    return "text"


# ------------------------------------------------------------------------------------------------- reading the sources

def legacy_columns(spec: Spec, n: int, slot: int | None = None) -> list[str]:
    """Source column of each field for locale index n (1..8)."""
    if slot is not None:
        return [f"{spec.fields[0][1]}{slot}_loc{n}"]
    return [f"{p}_loc{n}" for _, p in spec.fields]


def first_level_rows(conn: sqlite3.Connection, spec: Spec, cols: set):
    """Source rows of the first level of one expansion: [(key, locale, texts)] per row of the source table (a wide row
    gives one item per locale, and per slot for quest goals; empty items included)."""
    if not cols:
        return
    if spec.vertical:
        q = (f'SELECT {spec.legacy_keys[0]}, Locale, {", ".join(p for _, p in spec.fields)} FROM "{spec.legacy}" '
             f'{"WHERE " + spec.where if spec.where else ""} ORDER BY rowid')
        for r in conn.execute(q):
            yield [((r[0],), r[1], tuple(x or None for x in r[2:]))]
        return
    yield from _wide_rows(conn, spec, cols, f'"{spec.legacy}"', "")


def _wide_rows(conn, spec: Spec, cols: set, table: str, extra_where: str, args=()):
    where = " AND ".join(x for x in (spec.where, extra_where) if x)
    slots = spec.slots or (None,)
    per = []
    for n in range(1, 9):
        for slot in slots:
            per.append((n, slot, [c if c in cols else None for c in legacy_columns(spec, n, slot)]))
    sel = []
    for _, _, cs in per:
        sel += [f'"{c}"' if c else "NULL" for c in cs]
    keys = ", ".join(f'"{k}"' for k in spec.legacy_keys)
    q = f'SELECT {keys}, {", ".join(sel)} FROM {table} {"WHERE " + where if where else ""} ORDER BY rowid'
    nk = len(spec.legacy_keys)
    for r in conn.execute(q, args):
        i = nk
        items = []
        for n, slot, cs in per:
            texts = tuple(x or None for x in r[i:i + len(cs)])
            i += len(cs)
            items.append((tuple(r[:nk]) + ((slot,) if slot is not None else ()), LEGACY[n - 1], texts))
        yield items


def subfolder_versions(path) -> list[dict]:
    """Distinct versions of the sub-folder files: {file_id, path, claims, date, repos, sha}."""
    db = src.open_ro(path)
    out = {}
    for fid, e, p, sha, date in db.execute("SELECT file_id, exp, path, sha256, version_date FROM subdir_file ORDER BY file_id"):
        v = out.setdefault((p, sha), {"file_id": fid, "path": p, "claims": set(), "date": date, "sha": sha})
        v["claims"].add(e)
    db.close()
    for v in out.values():
        v["repos"] = len(v["claims"])
    return sorted(out.values(), key=lambda v: v["file_id"])


def subfolder_rows(db: sqlite3.Connection, spec: Spec, file_id: int):
    cols = {r[1] for r in db.execute(f'PRAGMA table_info("{spec.legacy}")')}
    if not cols or spec.vertical:
        return
    yield from _wide_rows(db, spec, cols, f'"{spec.legacy}"', "file_id = ?", (file_id,))


def source_rows(ctx, spec: Spec, rule=None) -> dict:
    """{(key, locale): [(claims, fl, sub, texts)]} for every source of `spec`. A source row without any text in the
    columns of `spec` is counted (R-LOC-EMPTY, per claimed expansion) and left out."""
    groups: dict = defaultdict(list)
    intern: dict = {}

    def add(items, claims, fl, sub):
        if not any(any(texts) for _, _, texts in items):
            if rule:
                for e in claims:
                    rule("R-LOC-EMPTY", e, 1, spec.table)
            return
        for key, loc, texts in items:
            if any(texts):
                texts = tuple(intern.setdefault(t, t) if t else None for t in texts)
                groups[(key, loc)].append((claims, fl, sub, texts))

    for e in EXPS:
        cols = set(ctx.src.cols(e, spec.legacy))
        claims = frozenset((e,))
        for items in first_level_rows(ctx.src.conn[e], spec, cols):
            add(items, claims, e, None)
    if not spec.vertical:
        db = src.open_ro(src.LOCALES_DB)
        for v in subfolder_versions(src.LOCALES_DB):
            # rank fields first (date, repositories, sha: D55), then what the archive records (file, ISO date)
            sub = (int(v["date"].replace("-", "")), v["repos"], v["sha"], v["path"], v["date"])
            for items in subfolder_rows(db, spec, v["file_id"]):
                add(items, frozenset(v["claims"]), None, sub)
        db.close()
    return groups


# ------------------------------------------------------------------------------------------------- reading the English text

def english(out, spec: Spec, absent: set) -> dict:
    """{key: {field index: [Version]}} from the built cmdb (the English text a core of each expansion reads):
    Pattern A base + override, versioned rows; lineages of meta_recycled_id; absent fields have no version."""
    cols = list(spec.english_cols)
    kcols = _english_keys(spec)
    per: dict = defaultdict(dict)                        # key -> {e: values}
    q = f'SELECT {", ".join(kcols)}, expansion_mask, {", ".join(cols)} FROM "{spec.english}"'
    nk = len(kcols)
    for r in out.query(q):
        for e in EXPS:
            if r[nk] & BIT[e]:
                per[tuple(r[:nk])][e] = list(r[nk + 1:])
    if spec.english + "_override" in out.cols:
        bits = [out.override_bits.get((spec.english, c)) for c in cols]
        oq = (f'SELECT {", ".join(kcols)}, expansion_mask, override_mask, '
              f'{"override_mask_2" if "override_mask_2" in out.cols[spec.english + "_override"] else "0"}, '
              f'{", ".join(cols)} FROM "{spec.english}_override"')
        for r in out.query(oq):
            m1, m2 = r[nk + 1], r[nk + 2] or 0
            for e in EXPS:
                if not r[nk] & BIT[e]:
                    continue
                vals = per[tuple(r[:nk])][e]
                for i, wb in enumerate(bits):
                    if wb and ((m1 if wb[0] == 1 else m2) >> wb[1]) & 1:
                        vals[i] = r[nk + 3 + i]
    lin = lineages(out, spec.lineage)
    res: dict = {}
    for k, by_e in per.items():
        fv: dict = {}
        for i, c in enumerate(cols):
            vs: dict = {}
            for e, vals in by_e.items():
                if (spec.english, c, BIT[e]) in absent:
                    continue
                key = (lin.get((k[0], e), 0), vals[i] or "")
                v = vs.get(key)
                if v is None:
                    v = vs[key] = Version(key[0], key[1])
                v.exts.add(e)
            fv[i] = sorted(vs.values(), key=Version.top)
        res[k] = fv
    return res


def _english_keys(spec: Spec) -> list[str]:
    if spec.english == "quest_req_goal":
        return ["quest_id", "slot"]
    if spec.english in ("broadcast_text_version", "page_text_version", "point_of_interest_version",
                        "areatrigger_teleport_version", "server_string_version"):
        return [spec.english.replace("_version", "_id")]
    return {"creature_template": ["entry"], "gameobject_template": ["entry"], "item_template": ["entry"],
            "quest_template": ["entry"], "gossip_menu_option": ["gossip_menu_id", "option_index"],
            "creature_quest_greeting": ["creature_id"], "gameobject_quest_greeting": ["gameobject_id"],
            "trainer_greeting": ["creature_id"], "achievement_reward": ["achievement_id", "gender"]}[spec.english]


def lineages(out, table: str | None) -> dict:
    """{(id, exp): lineage} of the recycled ids of `table` (meta_recycled_id); other ids: lineage 0."""
    res = {}
    if table:
        for i, lin, m in out.query("SELECT entity_id, lineage, expansion_mask FROM meta_recycled_id WHERE table_name = ?", (table,)):
            for e in EXPS:
                if m & BIT[e]:
                    res[(i, e)] = lin
    return res
