"""What the old formats let a core express, and how cmdb keeps it (D34): the claims checked by
`python3 -I tools/capability_check.py` (blocking), with their proofs.

Four families of claims:

* PORTABLE_TYPES: the domain of each portable DDL type (the format is read by SQLite, MariaDB, PostgreSQL:
  a column type must hold its whole source domain in every dialect, not only in SQLite).
* Dropped reads: a source column or table read by a core of the snapshot but not kept as such must be a
  deferred domain (D4 scripts / movement, D5 pools / linking, D13), a move (the value lives elsewhere), another
  database, a member loaded and never used (checked in the C++), or a user decision awaiting arbitration.
* TRANSFORMS / TABLE_CHECKS: how a source value lands in its cmdb column when it is not copied as is, and
  why each multi-column CHECK of the DDL does not restrict what the cores can express.
* RULES: one status per rule of generator/rules.py: `bijective` (inverse checked on the whole source
  domain), `no_effect` (no server and no client effect, proof pinned to the C++ lines of the snapshot cores)
  or `excluded` (deferred domain). A rule without status, or with another status, fails the check.

A proof pinned to the C++ (`Pin`) is re-read at every run in the cores of the snapshot (tools/sources.CORE_SRC):
a moved or changed line fails the check until the proof is re-established.
"""
from __future__ import annotations

from dataclasses import dataclass, field

# --------------------------------------------------------------------------- portable types
# Integer ranges are those of every dialect (MariaDB INT / BIGINT, PostgreSQL integer / bigint); SQLite is wider.
INT32 = (-(1 << 31), (1 << 31) - 1)
INT64 = (-(1 << 63), (1 << 63) - 1)
PORTABLE_TYPES = {
    "INTEGER": "signed 32-bit integer (MariaDB INT, PostgreSQL integer); SQLite stores 64 bits, the format does not",
    "BIGINT": "signed 64-bit integer (MariaDB / PostgreSQL BIGINT)",
    "DOUBLE PRECISION": "IEEE 754 double in every dialect (SQLite REAL affinity, MariaDB / MySQL DOUBLE, PostgreSQL "
                        "float8; REAL would be float4 in PostgreSQL, D47): every float32 and every integer below 2^53 exactly",
    "TEXT": "unbounded text (MariaDB LONGTEXT, PostgreSQL text): holds MySQL char / varchar / tinytext / text / longtext",
    "VARCHAR(n)": "at most n characters (MariaDB VARCHAR(n), PostgreSQL varchar(n))",
}


@dataclass(frozen=True)
class Pin:
    """A line of a core of the snapshot (path under src/game) that must still contain `text`."""
    exp: str
    path: str
    line: int
    text: str


P = Pin


@dataclass(frozen=True)
class Status:
    status: str                          # bijective | no_effect | excluded
    proof: str
    pins: tuple[Pin, ...] = ()
    uses: tuple[tuple[str, str], ...] = ()   # (exp, C++ name): every line of the core naming it must be pinned


# --------------------------------------------------------------------------- dropped reads
# Reasons of generator/data/column-coverage.tsv (statuses `dropped` / `table dropped`) that are decisions on a
# deferred domain (D34: excluded from the parity requirement).
DEFERRED = r"\bD4\b|\bD5\b|\bD13\b|movement|script"
# Reasons that move the value elsewhere: the destination named in the reason must exist in the DDL.
MOVED = r"^->|^= |^becomes|scission"

# Tables read by a core but not world content of that core (proof: the query goes through another database).
OTHER_DATABASE = {
    "auction": ("CharacterDatabase", "auction house runtime state: CharacterDatabase.Query in AuctionHouseMgr.cpp"),
}
# Tables replaced by a cmdb mechanism (the reading core is adapted, the content is kept in the new form).
REPLACED = {
    "db_version": "replaced by meta_release (D62, D64: the core downloads releases, no migration in the core); the "
                  "row is a version marker, not world content",
    "locales_npc_text": "0 row in the 3 bases and in locales/; npc_text options are broadcast_text rows (D9d), "
                        "translated by broadcast_text_locale",
}

# User decisions that drop a read column although a core of the snapshot still uses it. Each one is either
# awaiting arbitration (no guard: printed by every run, never silently accepted) or decided, with a guard: a
# section of tools/capability_check.py proving the dropped capability can never be needed by cmdb data.
USER_DECISIONS = {
    "D7": ("pre-CLS creature stats (vision 4: 'removal of the 11 pre-CLS columns'): the cores still use them as a "
           "fallback when a multiplier is negative or no creature_template_classlevelstats row matches "
           "(Creature::SelectLevel, e.g. tbc Creature.cpp:1416-1450). Decided D41 (full CLS): dropped from "
           "creature_template; D42: values archived in legacy_creature_stats, capability by creature_cls_override"),
}
# Decided user decisions -> the guard section that must pass (tools/capability_check.py).
DECISION_GUARDS = {"D7": "full_cls"}

# Source domains narrowed on purpose by a decided user decision (the guard proves no data needs the rest).
DECIDED_NARROW = {
    ("creature_template", "HealthMultiplier"): "D41: >= 0, a negative value selects the pre-CLS fallback (D7)",
    ("creature_template", "PowerMultiplier"): "D41: >= 0, a negative value selects the pre-CLS fallback (D7)",
    ("creature_template", "DamageMultiplier"): "D41: >= 0, a negative value selects the pre-CLS fallback (D7)",
    ("creature_template", "ArmorMultiplier"): "D41: >= 0, a negative value selects the pre-CLS fallback (D7)",
}

# Columns read by a core whose drop is proven without effect beyond the C++ use analysis (array members whose
# loaded slot is never indexed, ...): (table, column) -> (proof, pins).
_FACTION_NAME = ("name[16] is indexed only by a LocaleConstant (session DBC locale, or a loop `loc < MAX_LOCALE` = 9): "
                 "slots 10..16 are never read (GM chat commands only, the sole readers)", (
    P("t", "Chat/Level2.cpp", 1457, "LocaleConstant loc"), P("t", "Chat/Level2.cpp", 1459, "factionEntry->name[loc]"),
    P("t", "Chat/Level2.cpp", 1518, "int loc = GetSessionDbcLocale();"), P("t", "Chat/Level2.cpp", 1526, "for (; loc < MAX_LOCALE; ++loc)"),
    P("t", "Chat/Level2.cpp", 1639, "factionEntry->name[GetSessionDbcLocale()]"),
    P("t", "Chat/Level2.cpp", 1645, "factionEntry->name[GetSessionDbcLocale()]"),
    P("t", "Globals/Locales.h", 39, "#define MAX_LOCALE 9")))
UNUSED_READ_PROOFS: dict[tuple[str, str], tuple[str, tuple]] = {
    ("faction_store", f"FactionName{i}"): _FACTION_NAME for i in range(10, 17)}


# --------------------------------------------------------------------------- pre-CLS stats (D41, D42)
# The 11 pre-CLS columns and the *OLD of creature_template, read by the 3 cores (fallback of Creature::SelectLevel):
# the DATA is archived in a `legacy_` table (never read by a core, never referenced by a FK), the CAPABILITY (fixed
# stats) is rendered by creature_cls_override, projected to each old core by tools/cls.project (section full_cls:
# fallback reached only through an explicit override, pinned C++ of the emulation, domain of the old column within
# the override column). A read whose value has no effect gives its proof instead (dead chain of variables).
ARCHIVE_PREFIX = "legacy_"
CAPABILITY_TABLE = "creature_cls_override"


@dataclass(frozen=True)
class Archived:
    override: tuple[str, ...]          # creature_cls_override columns rendering the capability ('' = none needed)
    proof: str = ""
    dead: tuple[str, ...] = ()         # no override: variables fed by the column, each line naming one only declares one


_PRE = {"MinLevelHealth": ("health_min",), "MaxLevelHealth": ("health_max",), "MinLevelMana": ("mana_min",),
        "MaxLevelMana": ("mana_max",), "Armor": ("armor",), "MinMeleeDmg": ("melee_damage_min",),
        "MaxMeleeDmg": ("melee_damage_max",), "MinRangedDmg": ("ranged_damage_min",),
        "MaxRangedDmg": ("ranged_damage_max",), "MeleeAttackPower": ("melee_attack_power",),
        "RangedAttackPower": ("ranged_attack_power",)}
ARCHIVED_READS: dict[tuple[str, str], Archived] = {
    **{("creature_template", c): Archived(o, "fixed stat of the old fallback (negative multiplier + this column), "
                                             "D42: an override field, projected by tools/cls.project") for c, o in _PRE.items()},
    **{("creature_template", c): Archived((), "read into damageMultiOLD / oldMainMinDmg / oldMainMaxDmg, never used "
                                              "(their only use is a commented printf): no effect",
                                          dead=("damageMultiOLD", "oldMainMinDmg", "oldMainMaxDmg", c))
       for c in ("DamageMultiplierOLD", "DamageVarianceOLD")},
    **{("creature_template_classlevelstats", f"BaseDamageExp{i}OLD"): Archived(
        (), "loaded into CreatureClassLvlStats::BaseDamageOLD, read only by oldMainMinDmg / oldMainMaxDmg, never used "
            "(their only use is a commented printf): no effect (D45)",
        dead=("BaseDamageOLD", "oldMainMinDmg", "oldMainMaxDmg")) for i in range(3)},
}


# --------------------------------------------------------------------------- transforms of values
@dataclass(frozen=True)
class Transform:
    kind: str           # see tools/capability_check.TRANSFORM_KINDS
    note: str = ""
    targets: tuple[str, ...] = ()   # cmdb columns the transform applies to (empty: every target)


TRANSFORMS: dict[tuple[str, str], Transform] = {}


def _t(table: str, cols: str, kind: str, note: str = "", targets: str = "") -> None:
    for c in cols.split():
        TRANSFORMS[(table, c)] = Transform(kind, note, tuple(targets.split()))


LOOTS = ("creature disenchant fishing gameobject item mail milling pickpocketing prospecting reference skinning "
         "spell").split()
for _l in LOOTS:
    _t(f"{_l}_loot_template", "ChanceOrQuestChance", "sign_split", "R-SIGN: chance = |x|, needs_quest = x < 0",
       "loot_item.chance loot_item.needs_quest loot_reference_link.chance")
    _t(f"{_l}_loot_template", "mincountOrRef", "sign_split", "R-SIGN: min_count = x > 0, reference = -x",
       "loot_item.min_count loot_reference_link.loot_reference_id")
_t("quest_template", "PrevQuestId NextQuestId", "sign_split", "R-SIGN: id = |x|, *_active = x < 0")
_t("quest_template", " ".join(f"ReqCreatureOrGOId{i}" for i in range(1, 5)), "sign_split",
   "R-SIGN: creature_id = x > 0, gameobject_id = -x")
_t("game_event_creature", "event", "sign_split", "R-SIGN: game_event_id = |x|, despawn = x < 0")
_t("game_event_gameobject", "event", "sign_split", "R-SIGN: game_event_id = |x|, despawn = x < 0")
_t("gossip_menu_option", "action_menu_id", "sign_split", "R-SIGN: -1 = close the gossip (action_closes_gossip)")
_t("quest_template", " ".join(f"RewRepValue{i}" for i in range(1, 6)), "x100", "R-REP-X100 (v/t)")
_t("creature_onkill_reputation", "IsTeamAward1 IsTeamAward2 TeamDependent", "bool", "read with GetBool(): x > 0")
_t("creature_spawn_data_template", "EquipmentId", "equipment_mode", "R-EQUIP-MODE: -1 inherit, 0 none, id set")
_t("creature_template_spells", " ".join(f"spell{i}" for i in range(1, 11)), "action_attack",
   "R-ACTION-ATTACK: id 2 = melee attack")
_t("creature_spell_list", "SpellId", "action_attack", "R-ACTION-ATTACK: id 2 = melee attack")
_t("points_of_interest", "icon", "poi_icon", "R-POI-ICON (v/t)")
_t("gameobject_addon", "animprogress", "anim_progress", "R-ANIMPROGRESS (v/t)")
_t("creature_addon", "auras", "id_list", "space separated spell ids: one row per id")
_t("creature_template_addon", "auras", "id_list", "space separated spell ids: one row per id")
_t("spell_template", "School", "school", "R-SCHOOL: index -> 1 << index (v)")

# Multi-column CHECKs of the DDL: each one encodes the result of a declared transform (it never forbids a value
# combination the cores could express). Key: (table, normalized CHECK text) -> justification.
TABLE_CHECKS = {
    ("meta_id_range", "range_end >= range_start"): "registry of id ranges (contract rows)",
    ("gossip_menu_option", "NOT (action_closes_gossip = 1 AND action_menu_id IS NOT NULL)"):
        "R-SIGN on action_menu_id: -1 (close) has no menu id",
    ("creature_action_spell", "(action_type = 'spell' AND spell_id IS NOT NULL) OR (action_type = 'attack' AND spell_id IS NULL)"):
        "R-ACTION-ATTACK: legacy id 2 = attack, other ids = spells",
    ("creature_spawn_template_version", "(equipment_mode = 'set') = (equipment_id IS NOT NULL)"):
        "R-EQUIP-MODE: -1 / 0 are modes, other ids are equipment",
    ("quest_req_goal", "creature_id IS NULL OR gameobject_id IS NULL"):
        "R-SIGN on ReqCreatureOrGOId: one legacy value is a creature (> 0) or a gameobject (< 0), never both",
    ("instance_encounter_version", "(credit_type IS NULL) = (credit_entry IS NULL)"):
        "R-NULL0: creditType / creditEntry are one reference (DungeonEncounter credit), unset together",
    ("player_level_xp", "xp_for_next_level IS NOT NULL OR exploration_base_xp IS NOT NULL"):
        "merge of player_xp_for_level and exploration_basexp on the level: a row exists for one of them",
    ("spell", "(threat_value IS NULL) = (threat_multiplier IS NULL)"):
        "spell_threat row merged into spell: both values come from one source row (absent row = both NULL)",
    ("creature_cls_override", "health_min IS NOT NULL OR health_max IS NOT NULL OR mana_min IS NOT NULL OR mana_max IS NOT "
                              "NULL OR armor IS NOT NULL OR melee_damage_min IS NOT NULL OR melee_damage_max IS NOT NULL OR "
                              "ranged_damage_min IS NOT NULL OR ranged_damage_max IS NOT NULL OR melee_attack_power IS NOT "
                              "NULL OR ranged_attack_power IS NOT NULL"):
        "D42: a correction row corrects at least one field (an all-NULL row = no row: the CLS values)",
}


# --------------------------------------------------------------------------- rules
RULES: dict[str, Status] = {}


def rule(name: str, status: str, proof: str, pins=(), uses=()) -> None:
    RULES[name] = Status(status, proof, tuple(pins), tuple(uses))


# --------------------------------------------------------------------------- how a core reads NULL and booleans
# Every getter of Field returns the default of its type for SQL NULL, and SQLStorage stores "" for a NULL string:
# a core cannot tell NULL from 0 / '' (a nullable source column maps to NOT NULL with its default, or NULL and
# the default may share the cmdb NULL). GetBool() is `atoi(value) > 0`: a negative value reads false.
NULL_READ = tuple(P(e, "../shared/Database/Field.h", n, s) for e in "vtw" for n, s in (
    (47, 'return mValue ? mValue : "";'), (51, 'return mValue ? mValue : "";'),
    (53, "mValue ? static_cast<float>(atof(mValue)) : 0.0f"), (54, "mValue ? atoi(mValue) > 0 : false"),
    (55, "mValue ? static_cast<int32>(atol(mValue)) : int32(0)"),
    (59, "mValue ? static_cast<uint32>(atoll(mValue)) : uint32(0)"))) + tuple(
    P(e, "../shared/Database/SQLStorageImpl.h", 44, "if (!src)") for e in "vtw")


# --------------------------------------------------------------------------- what a core neutralizes on reading
@dataclass(frozen=True)
class Narrow:
    """Source values a core reads as fewer classes: `kind` = 'range' (values outside [lo, hi] are refused by the core,
    so a column holding [lo, hi] loses nothing) or 'nonzero' (read as x != 0: one bit)."""
    kind: str
    proof: str
    lo: int = 0
    hi: int = 0
    pins: tuple[Pin, ...] = ()
    exps: str = "vtw"


READ_NARROW: dict[tuple[str, str], Narrow] = {
    ("gossip_menu_option", "box_coded"): Narrow(
        "nonzero", "read as `GetUInt8() != 0` into a bool member (ObjectMgr::LoadGossipMenuItems)",
        pins=(P("v", "Globals/ObjectMgr.cpp", 9422, "GetUInt8() != 0"), P("t", "Globals/ObjectMgr.cpp", 10091, "GetUInt8() != 0"),
              P("w", "Globals/ObjectMgr.cpp", 10528, "GetUInt8() != 0"))),
    ("spell_pet_auras", "effectId"): Narrow(
        "range", "effect index >= MAX_EFFECT_INDEX (3): row refused at load (SpellMgr::LoadSpellPetAuras); v/t derive it",
        lo=0, hi=2, pins=(P("w", "Spells/SpellMgr.cpp", 2056, "if (eff >= MAX_EFFECT_INDEX)"),), exps="w"),
    ("gameobject_template", "type"): Narrow(
        "range", "type >= MAX_GAMEOBJECT_TYPE (31 v, 35 t, 36 w): GameObject::Create refuses the object (never spawned, "
                 "never sent: 'may crash client'); the template has no other effect",
        lo=0, hi=35, pins=(P("v", "Entities/GameObject.cpp", 198, "if (goinfo->type >= MAX_GAMEOBJECT_TYPE)"),
                           P("t", "Entities/GameObject.cpp", 201, "if (goinfo->type >= MAX_GAMEOBJECT_TYPE)"),
                           P("w", "Entities/GameObject.cpp", 205, "if (goinfo->type >= MAX_GAMEOBJECT_TYPE)"),
                           P("v", "Globals/SharedDefines.h", 588, "MAX_GAMEOBJECT_TYPE                  31"),
                           P("t", "Globals/SharedDefines.h", 597, "MAX_GAMEOBJECT_TYPE                  35"),
                           P("w", "Globals/SharedDefines.h", 617, "MAX_GAMEOBJECT_TYPE                  36"))),
    ("player_xp_for_level", "lvl"): Narrow(
        "range", "a level >= MaxPlayerLevel (config, at most MAX_LEVEL <= 255) is skipped at load (ObjectMgr::LoadPlayerInfo)",
        lo=0, hi=255, pins=(P("v", "Globals/ObjectMgr.cpp", 3711, "if (current_level >= sWorld.getConfig(CONFIG_UINT32_MAX_PLAYER_LEVEL))"),
                            P("t", "Globals/ObjectMgr.cpp", 4291, "if (current_level >= sWorld.getConfig(CONFIG_UINT32_MAX_PLAYER_LEVEL))"),
                            P("w", "Globals/ObjectMgr.cpp", 4667, "if (current_level >= sWorld.getConfig(CONFIG_UINT32_MAX_PLAYER_LEVEL))"))),
}

# Source tables that the core of an expansion never reads, though the source database of that expansion has them (D71):
# their name appears nowhere in the code of that core (comments stripped), but at the mentions pinned in
# UNREAD_MENTIONS; the cmdb columns they feed have no object there (meta_absent_column). Proven both ways by
# tools/capability_check.section_unread: a declared table is never named, and a table that the reader of the C++ finds
# unread is declared here or proven read in READ_DYNAMIC.
UNREAD_TABLES = {
    "creature_model_race": "v", "gameobject_template_addon": "v", "item_convert": "v", "item_expire_convert": "v",
    "locales_areatrigger_teleport": "w", "mail_level_reward": "v", "npc_spellclick_spells": "v", "quest_poi": "v",
    "quest_poi_points": "v", "skill_discovery_template": "v", "skill_extra_item_template": "v", "spell_facing": "t",
    "spell_loot_template": "v", "vehicle_accessory": "v",
}
UNREAD_MENTIONS = {
    ("npc_spellclick_spells", "v"): (P("v", "Globals/Conditions.cpp", 44, '"npc_spellclick_spells check",   // Unused. For 3.x and later.'),),
}
# Tables read by a query built at run time (string concatenation), which the reader of the C++ does not see.
READ_DYNAMIC = {
    ("creature_template_classlevelstats", "t"): (P("t", "Globals/ObjectMgr.cpp", 869, 'queryStr += expData + " FROM creature_template_classlevelstats'),
                                                 P("t", "Globals/ObjectMgr.cpp", 871, "WorldDatabase.Query(queryStr.c_str())")),
    ("creature_template_classlevelstats", "w"): (P("w", "Globals/ObjectMgr.cpp", 932, 'queryStr += expData + " FROM creature_template_classlevelstats'),
                                                 P("w", "Globals/ObjectMgr.cpp", 934, "WorldDatabase.Query(queryStr.c_str())")),
}

# Target columns fed by the POSITION of the source column (array slot, season, school...) or of the source row in an
# order (the place of a gossip text in its list, D70: R-GOSSIP-ORDER), not by its value.
POSITION_TARGETS = {"creature_action_spell.slot", "gossip_menu_text.check_order"}

# Locale names: GetLocaleByName maps every other string to LOCALE_enUS, whose storage index is -1 (row ignored):
# the 8 names below are the only values a core can interpret in a locale column.
LOCALE_NAMES = "koKR frFR deDE zhCN zhTW esES esMX ruRU"
LOCALE_PINS = (P("v", "Globals/Locales.cpp", 34, "return LOCALE_enUS;"), P("t", "Globals/Locales.cpp", 38, "return LOCALE_enUS;"),
               P("w", "Globals/Locales.cpp", 38, "return LOCALE_enUS;"),
               P("v", "Globals/ObjectMgr.cpp", 8306, "if (loc == DEFAULT_LOCALE)"),
               P("t", "Globals/ObjectMgr.cpp", 8892, "if (loc == DEFAULT_LOCALE)"),
               P("w", "Globals/ObjectMgr.cpp", 9342, "if (loc == DEFAULT_LOCALE)"))
_t("broadcast_text_locale", "Locale", "enum_str", LOCALE_NAMES)
_t("spell_template", "SpellFamilyFlags", "split_u64", "64-bit family mask split in two 32-bit words")
_t("spell_proc_event", "SpellFamilyMask0 SpellFamilyMask1 SpellFamilyMask2", "split_u64",
   "v/t 64-bit family masks split in 32-bit words 0 / 1")


# --------------------------------------------------------------------------- references to re-allocated tables
# cmdb re-allocates the ids of some tables by content (R-COND, R-EQUIP, R-LIST, meta_id_remap): a column a core uses as
# an id of one of them must be remapped, so it must be DECLARED as a reference (FK, or a polymorphic reference below),
# or the raw legacy id silently designates another row in cmdb (spawn_group.WorldState, found 16/12). Section [5] of
# tools/capability_check.py detects the uses in the C++ (argument of IsConditionSatisfied, sConditionStorage.LookupEntry,
# GetEquipmentInfo, GetNpcVendorTemplateItemList, GetNpcTrainerTemplateSpells); tools/value_check.py compares what
# the source id and the cmdb id designate (content), never the raw id.
REALLOCATED = {
    "conditions": r"IsConditionSatisfied|sConditionStorage\s*\.\s*LookupEntry\s*<\s*\w+\s*>",
    "creature_equipment": r"GetEquipmentInfo(?:Raw)?",
    "vendor_list": r"GetNpcVendorTemplateItemList",
    "trainer_list": r"GetNpcTrainerTemplateSpells",
}
# Polymorphic references (the referenced table depends on another column): cmdb column -> (table, when, proof).
LOGICAL_REFS = {
    "achievement_criteria_requirement.value_1": (
        "conditions", "requirement_type = 25",
        "ACHIEVEMENT_CRITERIA_REQUIRE_WORLDSTATE_CONDITION: worldStateCondition.conditionEntry (w Achievements/AchievementMgr.h:205-209)"),
}


# --------------------------------------------------------------------------- statuses of the rules (section [4])
# `details`: (regex on the detail of out/rules.tsv, proof) -- every applied (rule, exp, detail) must match one, else the
# check fails (a new application of a non-bijective rule needs its own proof). Proof groups of pinned C++ lines:
# schema/capability_pins.PINS; 'auto:unread' = re-checked here (the core of the expansion reads no row of the table).
from . import capability_pins as _CP  # noqa: E402

BIJ = "bijective"
NOE = "no_effect"
rule("R-NULL0", BIJ, "one legacy sentinel per column (0, or -1 for item masks / spawn template inheritance) <-> NULL; "
     "the column never receives NULL from another value (other NULL sources are rules of their own, proven below)")
rule("R-EMPTY", BIJ, "'' <-> NULL; where the source column is nullable, every core reads NULL as '' (NULL_READ pins: "
     "Field::GetString / GetCppString, SQLStorage convert_str_to_str)", pins=NULL_READ)
rule("R-D30", NOE, "shortest decimal of the same float32: every core reads FLOAT / DECIMAL columns with Field::GetFloat "
     "(atof then float) or SQLStorage FT_FLOAT, never in double (GM chat commands computing distances in SQL aside)",
     pins=_CP.PINS["float_reads"])
rule("R-F32-EQ", NOE, "rows equal in float32 merged: the cores read float32 only (same proof as R-D30)",
     pins=_CP.PINS["float_reads"])
rule("R-BOOL", NOE, "127 -> 1 is not reversible, but injective on the classes the core reads: GetBool() is x > 0, SQLStorage 'l' / GetUInt8() != 0 are x != 0 "
     "(Field.h pinned); the generator applies the reading of each column's core", pins=NULL_READ)
rule("R-SIGN", BIJ, "abs(x) + (x < 0) <-> x; the absolute value fits the cmdb column (section [2])")
rule("R-FLAG", BIJ, "registry projection per expansion, round trip on 100 % of the sources (tests/test_flags.py), every "
     "bit a core can read representable (section [3])")
rule("R-FLAG-NOOP", NOE, "only bits no core reads and no client receives (section [3] fails on any other dropped bit; "
     "proof text: schema/capability_flags)")
rule("R-MASK-ALL", NOE, "every playable race / class <-> 'no restriction': same server test (mask & player bit), same "
     "client tooltip (schema/capability_flags)")
rule("R-SCHOOL", BIJ, "School id <-> 1 << School (registry enum field)")
rule("R-AUTOCLOSE", BIJ, "1/65536 s -> ms as a double: raw * 1000 / 65536 exact, inverse ms * 65536 / 1000 exact on the "
     "whole 32-bit domain (proven here)")
rule("R-RECYCLED", BIJ, "no value changes: lineages traced in meta_recycled_id")
rule("R-ORPHAN-RAW", BIJ, "value kept in its raw data slot (D35)")
rule("R-COND-COMMENT", BIJ, "every distinct comment kept, one per line")
rule("R-COND", BIJ, "ids re-allocated by content, legacy id <-> cmdb id in meta_id_remap; references compared by the "
     "content they designate (value_check)")
rule("R-EQUIP", BIJ, "ids re-allocated by content, traced in meta_id_remap")
rule("R-LIST", BIJ, "personal list id = 1000000 + creature entry, traced in meta_id_remap")
rule("R-BTEXT", BIJ, "exact match on texts, language, emotes, delays: the option is rebuilt from the broadcast_text "
     "of its own expansion (best translated identical id, then the smallest: D46, D53)")
rule("R-BTEXT-NEW", BIJ, "synthetic broadcast_text holding the exact option content, every other attribute neutral (D46)")
rule("R-BTEXT-EXT", BIJ, "npc_text options only: the version of this expansion is made from the option (matched columns) "
     "and neutral elsewhere, so the option is rebuilt from it; no attribute of another expansion is copied (D46)")
rule("R-ORPHAN-KEPT", BIJ, "identity: the reference is kept as is and its target stays absent from that expansion, so "
     "the core skips the member (LoadSpawnGroups: 'Invalid spawn_group_spawn guid. Skipping.') or shows the option empty "
     "(npc_text_broadcast_text, ObjectMgr text not found) exactly as with the source")
rule("R-LINEAGE-SPLIT", BIJ, "one row per lineage with the same values: every expansion reads the same values (D49)")
rule("R-LOOTREF", BIJ, "placeholder item equal to the reference id <-> NULL; any other value kept (placeholder_item_id)")
rule("R-EMPTYSLOT", BIJ, "absent slot <-> every column at its MySQL default")
rule("R-ADDON0", BIJ, "has_addon 0 <-> no addon row (addon columns at zero); an addon row at zero keeps has_addon 1")
rule("R-CLAMP", BIJ, "value outside the documented domain kept as is and reported")
rule("R-ACTION-ATTACK", BIJ, "'attack' <-> hard-coded id 2")
rule("R-CLS-FALLBACK-KEPT", BIJ, "final stats of the source fallback <-> its old columns: projected back to the old core "
     "(tools/cls.project) they give the same columns and stats (proof: tools/capability_check._prove_cls_fallback_kept)")
rule("R-EQUIP-MODE", BIJ, "'inherit' <-> -1, 'none' <-> 0, 'set' <-> equipment id")
# Translations (D21, D54-D59). R-LOC-EMPTY is proven without effect, R-LOC-GOAL-KEPT / R-LOC-FL-SHOWN are the identity
# (pinned: the first-level text a core shows over an empty English text, D58); the
# others carry out user decisions: no orphan translation, a translation applies to the English text it translates and
# to every expansion having that text, one text per expansion chosen among contradicting sources (every text set aside
# is counted with its reason; a text written in no *_locale table is kept in the archive legacy_locale_text, D59).
rule("R-LOC-EMPTY", NOE, "a source row without any text: every Load*Locales and LoadMangosStrings skips an empty string, "
     "BroadcastText::GetText falls back on the English text when the locale one is empty", pins=_CP.PINS["locale_empty"])
rule("R-LOC-ORPHAN", "excluded", "user requirement, no orphan translation (D57): the cores skip a translation of an entity "
     "they do not have; a quest objective translated for a slot empty in English (no goal in any expansion) by a source "
     "no core installs is not the translation of an English text (D12); the text is kept in the archive "
     "legacy_locale_text (D59)")
rule("R-LOC-GOAL-KEPT", BIJ, "identity: the first-level text of an objective slot without English text stays the "
     "translation of that slot in that expansion, as its core loads it (LoadQuestLocales skips only a missing quest) and "
     "sends it in place of the empty English objective (HandleQuestQueryOpcode); every line of the 2.4.3 core naming "
     "ObjectiveText is pinned (D59)", pins=_CP.PINS["objective_locale"], uses=(("t", "ObjectiveText"),))
rule("R-LOC-FL-SHOWN", BIJ, "identity: the first-level text of an expansion whose English text is empty there stays its "
     "value there, as its core shows it in place of the empty English text (D58; readers pinned: creature subname, item "
     "description, quest texts and objectives, broadcast male text); the other expansions keep the D54 anchor",
     pins=_CP.PINS["first_level_shown"] + _CP.PINS["objective_locale"])
rule("R-LOC-ANCHOR", "excluded", "user decision D21 / D54: a translation applies to the English text it translates only")
rule("R-LOC-PRIORITY", "excluded", "user decision D55: one text per field, language and expansion among contradicting sources; "
     "a text beaten in every expansion of its English text is kept in the archive legacy_locale_text (D59)")
rule("R-LOC-PROPAGATED", "excluded", "user decision D21: a translation applies to every expansion with the same English text")
rule("R-POI-ICON", BIJ, "k -> k + 1 (k < 15), 15 -> 0, 16+ unchanged (proven here on the whole domain)")
rule("R-ANIMPROGRESS", BIJ, "(255 p + 50) div 100 on 0..100, p + 155 above (proven here on the whole tinyint)")
rule("R-REP-X100", BIJ, "x 100, exact, fits INTEGER (proven here on the whole mediumint)")
rule("R-GOSSIP-ORDER", BIJ, "the order of the texts of a menu, implicit in the legacy rows (greatest condition_id met, "
     "else the last unconditional row in primary key order), written as check_order (first met wins): the text each menu shows is simulated "
     "on every assignment of its conditions (value_check.gossip_text_choice)", pins=_CP.PINS["gossip_text_order"])
rule("R-GOSSIP-OR", "excluded", "rows told apart only by script_id, a column of the deferred script domain (D4): the OR "
     "condition keeps each condition")
rule("R-DUP", NOE, "never applied: any application fails the check until it is proven (no detail declared)")
rule("R-UNREAD", NOE, "rows of a table the core of that expansion never reads (re-checked here in tools/cpp_columns)")
rule("R-PETAURA", NOE, "v / t sources have no effect index; their cores compute it (first dummy effect of the spell): the "
     "index stored for v / t is read by no core of v / t", pins=_CP.PINS["petaura"])
rule("R-ORPHAN-REF", NOE, "only where the core behaves as with no reference (details below)")
rule("R-ORPHAN-ROW", NOE, "child rows the core of the expansion can never reach (details below)")
rule("R-SUBCLASS-ANY", NOE, "EquippedItemSubClassMask is read only after EquippedItemClass >= 0 (weapon / armour) or in the "
     "cast-failed packet raised by Item::IsFitToSpellRequirements / Player::HasItemFitToSpellReqirements, which accept any "
     "item when the class is -1 (and the inventory type mask 0); spell_template never reaches the client (Spell.dbc): "
     "every line of the 3 cores naming the field is pinned",
     pins=(
         P("v", "Spells/Spell.cpp", 3933, "EquippedItemSubClassMask"), P("v", "Spells/Spell.cpp", 3936, "EquippedItemSubClassMask"),
         P("v", "Spells/UnitAuraProcHandler.cpp", 570, "EquippedItemSubClassMask"),
         P("v", "Spells/UnitAuraProcHandler.cpp", 577, "EquippedItemSubClassMask"),
         P("v", "Spells/SpellEffects.cpp", 2324, "EquippedItemSubClassMask"), P("v", "Entities/Item.cpp", 857, "EquippedItemSubClassMask"),
         P("v", "Entities/Item.cpp", 859, "EquippedItemSubClassMask"), P("v", "Entities/Item.cpp", 849, "EquippedItemClass != -1"),
         P("v", "Entities/Player.cpp", 19036, "EquippedItemClass < 0"),
         P("t", "Spells/Spell.cpp", 4384, "EquippedItemSubClassMask"), P("t", "Spells/Spell.cpp", 4387, "EquippedItemSubClassMask"),
         P("t", "Spells/UnitAuraProcHandler.cpp", 655, "EquippedItemSubClassMask"),
         P("t", "Spells/UnitAuraProcHandler.cpp", 662, "EquippedItemSubClassMask"),
         P("t", "Spells/SpellEffects.cpp", 3855, "EquippedItemSubClassMask"), P("t", "Entities/Item.cpp", 921, "EquippedItemSubClassMask"),
         P("t", "Entities/Item.cpp", 923, "EquippedItemSubClassMask"), P("t", "Entities/Item.cpp", 916, "EquippedItemClass != -1"),
         P("t", "Entities/Player.cpp", 20732, "EquippedItemClass < 0"),
         P("w", "Spells/Spell.cpp", 4520, "EquippedItemSubClassMask"), P("w", "Spells/Spell.cpp", 4529, "EquippedItemSubClassMask"),
         P("w", "Spells/UnitAuraProcHandler.cpp", 699, "EquippedItemSubClassMask"),
         P("w", "Spells/UnitAuraProcHandler.cpp", 706, "EquippedItemSubClassMask"),
         P("w", "Spells/SpellEffects.cpp", 5579, "EquippedItemSubClassMask"), P("w", "Entities/Item.cpp", 931, "EquippedItemSubClassMask"),
         P("w", "Entities/Item.cpp", 933, "EquippedItemSubClassMask"), P("w", "Entities/Item.cpp", 926, "EquippedItemClass != -1"),
         P("w", "Entities/Player.cpp", 22717, "EquippedItemClass < 0")),
     uses=(("v", "EquippedItemSubClassMask"), ("t", "EquippedItemSubClassMask"), ("w", "EquippedItemSubClassMask")))

# Proven details of the non-bijective rules that are applied per table / column.
DETAILS = {
    "R-ORPHAN-ROW": (
        (r"^creature_spawn_entry\.guid$", "orphan_creature_spawn_entry: every use is keyed by the guid of a loaded creature row"),
        (r"^gameobject_addon\.guid$", "orphan_gameobject_addon: a row whose guid is not loaded is skipped (continue)"),
        (r"^gameobject_spawn_entry\.guid$", "orphan_gameobject_spawn_entry: every use is keyed by a loaded gameobject guid"),
        (r"^quest_poi_points without quest_poi$", "orphan_quest_poi_points: a point is attached only to its PoiId; same packet"),
        (r"^spell_cone for a spell absent from the spell DB$", "orphan_spell_cone: looked up by the first spell of a chain being cast"),
        (r"^gameobject_template type > 35", "READ_NARROW gameobject_template.type: GameObject::Create refuses type >= MAX_GAMEOBJECT_TYPE"),
        (r"^spellclick\.spell_id$", "spellclick_spell_zero: a non-zero spell id absent from spell_template is skipped at load "
                                    "(0 is kept: spell_id NULL)"),
    ),
    "R-ORPHAN-REF": (
        (r"^spawn_template\.EquipmentId$", "Creature::LoadEquipment(id) returns before any change when the id has no row, as for 0"),
    ),
    "R-UNREAD": ((r".", "auto:unread"),),
    "R-BOOL": ((r".", "the generator stores the class its core reads (NULL_READ pins: GetBool x > 0, SQLStorage 'l' / "
                      "GetUInt8() != 0 x != 0); section [2] checks every boolean column has its reading"),),
    "R-PETAURA": ((r".", "petaura"),),
    "R-SUBCLASS-ANY": ((r".", "pinned uses"),),
    "R-D30": ((r".", "float_reads"),),
    "R-F32-EQ": ((r".", "float_reads"),),
    "R-FLAG-NOOP": ((r".", "flags section"),),
    "R-MASK-ALL": ((r".", "flags section"),),
    "R-LOC-EMPTY": ((r"_locale$", "locale_empty"),),
}
DETAIL_PINS = {
    "R-ORPHAN-ROW": _CP.PINS["orphan_creature_spawn_entry"] + _CP.PINS["orphan_gameobject_addon"]
    + _CP.PINS["orphan_gameobject_spawn_entry"] + _CP.PINS["orphan_quest_poi_points"] + _CP.PINS["orphan_spell_cone"]
    + _CP.PINS["spellclick_spell_zero"],
    "R-ORPHAN-REF": (P("v", "Entities/Creature.cpp", 421, "if (data->spawnTemplate->equipmentId != 0)"),
                     P("t", "Entities/Creature.cpp", 436, "if (data->spawnTemplate->equipmentId != 0)"),
                     P("w", "Entities/Creature.cpp", 444, "if (data->spawnTemplate->equipmentId != 0)"),
                     P("v", "Entities/Creature.cpp", 1837, "GetEquipmentInfo(equip_entry)"),
                     P("t", "Entities/Creature.cpp", 1893, "GetEquipmentInfo(equip_entry)"),
                     P("t", "Entities/Creature.cpp", 1899, "GetEquipmentInfoRaw(equip_entry)"),
                     P("w", "Entities/Creature.cpp", 1988, "GetEquipmentInfo(equip_entry)")),
}
