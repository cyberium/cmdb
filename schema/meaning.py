"""Meaning of every kept column across expansions (D33 (1)): one explicit status per source column.

Checked by `python3 -I tools/meaning_check.py` (blocking; `--markdown` prints the report tables).
A status is given per source column (table, column) of the coverage matrix (statuses `kept` and `flag`)
with its proof. The detectors (C++ readers of the 3 cores, data of the entities shared by several
expansions) raise alerts; each alert must be explained by the status (see tools/meaning_check.py).
"""
from __future__ import annotations

from dataclasses import dataclass, field

STATUSES = {
    "same": "same meaning and scale in every expansion that has the column: values comparable as they are",
    "revised": "same meaning and scale (same reading by the cores), but the data was rewritten in bulk between "
               "expansions: the measured correspondence is a content change, compared exactly per expansion",
    "converted": "a named rule of the generator or the flag registry brings the expansions to one meaning (cited)",
    "per_expansion_id": "identifier read with the enum or client table (DBC) of its own expansion: comparable "
                        "only as a number, not as a meaning",
    "ref": "reference to the key of another cmdb entity: same id space in every expansion (D24)",
    "key": "identifier of the row itself (D24: same id = same entity, recycled ids in meta_recycled_id)",
    "text": "free text (names, descriptions, comments, script strings): no meaning to compare",
    "single": "present in one expansion only: nothing to compare across expansions",
    "problem": "meaning differs between expansions but the generator copies the value raw (treated as `same`): "
               "a known error of cmdb, the check fails until it is corrected (fix given)",
}


@dataclass
class Meaning:
    status: str
    proof: str
    refs: tuple[str, ...] = ()          # converted: rules (R-...) and registry domains (registry:table.column)
    changes: str = ""                   # per_expansion_id: values whose meaning changes, when known
    ack: dict[str, str] = field(default_factory=dict)   # alert kind -> why it is not a meaning difference
    fix: str = ""                       # problem: the correction to make


COLUMNS: dict[tuple[str, str], Meaning] = {}
ENUM_OF: dict[tuple[str, str], tuple[str, ...]] = {}

AUTO = ("detectors silent: same type read by the cores, no enum / DBC / factor / unit difference, no value "
        "correspondence, bit move or scale change on the entities shared by several expansions")
REGISTRY = "flag registry (schema/flags, D31): one semantic bit per meaning, exact projection per expansion"
UNREAD_V = "table never read by the 1.12 core: its rows are not kept for vanilla (R-UNREAD)"
CLS_DYN = ("t/w build the SELECT of creature_template_classlevelstats as a std::string (LoadCreatureClassLvlStats), "
           "out of reach of the literal parser; same columns and getters checked by hand")
COND = "condition ids are per-expansion counters, re-allocated by content (R-COND, meta_id_remap)"
REV = ("data revision, not a projection change (same enumerator at the same position in the 3 cores, the registry "
       "maps it once): ")
AC = "R-AUTOCLOSE"
GO = ("slot of the GameObjectInfo union: meaning per type and index (meta_go_type_field), layout identical in the 3 "
      "cores except type 32 (no row)")


def _add(t: str, cols: str, m: Meaning) -> None:
    for c in cols.split():
        if (t, c) in COLUMNS:
            raise ValueError(f"two statuses for {t}.{c}")
        COLUMNS[(t, c)] = m


def _enum(t: str, cols: str, enum: str | None) -> None:
    if enum:
        for c in cols.split():
            ENUM_OF[(t, c)] = (enum,)


def same(t, cols, proof=AUTO, ack=None):
    _add(t, cols, Meaning("same", proof, ack=ack or {}))


def same_enum(t, cols, enum, ack=None):
    """Same meaning, value of a core enum whose definitions the C++ detector compares between cores."""
    _enum(t, cols, enum)
    _add(t, cols, Meaning("same", f"enum {enum} of each core: definitions compared by the C++ detector, "
                                  "identical on the values used (differences acknowledged below)", ack=ack or {}))


def revised(t, cols, proof, ack=None, enum=None):
    _enum(t, cols, enum)
    _add(t, cols, Meaning("revised", proof, ack=ack or {}))


def converted(t, cols, refs, proof, ack=None, enum=None):
    _enum(t, cols, enum)
    _add(t, cols, Meaning("converted", proof, refs=tuple(refs), ack=ack or {}))


def dbc(t, cols, table, changes="", ack=None, poly=None):
    proof = (f"polymorphic: read through {poly} of the row, i.e. {table}" if poly
             else f"id of {table} of its own expansion (client data, not in cmdb)")
    _add(t, cols, Meaning("per_expansion_id", proof, changes=changes, ack=ack or {}))


def enum(t, cols, enum, changes="", ack=None):
    _enum(t, cols, enum)
    _add(t, cols, Meaning("per_expansion_id", f"value of the core enum {enum}, whose definitions differ between cores",
                          changes=changes, ack=ack or {}))


def ref(t, cols, target, ack=None):
    _add(t, cols, Meaning("ref", f"reference to {target} (same id space in every expansion, D24)", ack=ack or {}))


def key(t, cols, ack=None):
    _add(t, cols, Meaning("key", "column of the source primary key: identifier of the row (D24)", ack=ack or {}))


def text(t, cols, ack=None):
    _add(t, cols, Meaning("text", "free text", ack=ack or {}))


def single(t, cols, exp, ack=None):
    _add(t, cols, Meaning("single", f"only in the source of {exp}", ack=ack or {}))


def problem(t, cols, proof, fix, ack=None, enum=None):
    _enum(t, cols, enum)
    _add(t, cols, Meaning("problem", proof, ack=ack or {}, fix=fix))


# ---------------------------------------------------------------- detector configuration
# Rows of a table are aligned across expansions on the source primary key, or on these columns.
ALIGN: dict[str, tuple[str, ...]] = {
    "warden_scans": ("type", "str", "data", "address", "length", "result"),   # id is a per-expansion counter
    "npc_trainer": ("entry", "spell"), "npc_trainer_template": ("entry", "spell"),
    "npc_vendor": ("entry", "item"), "npc_vendor_template": ("entry", "item"),
    "skill_discovery_template": ("spellId", "reqSpell"), "spell_pet_auras": ("spell", "pet"),
    "item_required_target": ("entry", "type", "targetEntry"), "npc_spellclick_spells": ("npc_entry", "spell_id"),
    "conditions": ("type", "value1", "value2", "value3", "value4"),   # condition_entry: per-expansion counter
    "quest_poi_points": ("questId", "poiId", "x", "y"), "spell_script_target": ("entry", "type", "targetEntry"),
}
# Compare only rows whose columns are equal in both expansions (a spawn GUID may hold another creature).
MATCH: dict[str, tuple[str, ...]] = {"creature": ("id",), "gameobject": ("id",)}
# Polymorphic columns: detectors run per value of a discriminator (GameObjectInfo union per type).
SLICE: dict[str, tuple[str, list[str]]] = {"gameobject_template": ("type", [f"data{i}" for i in range(24)])}
# Column meaningful only when another column passes a test (in both expansions of a pair).
WHEN: dict[tuple[str, str], tuple] = {
    ("spell_template", "EquippedItemSubClassMask"): ("EquippedItemClass", lambda v: v is not None and v >= 0),
    ("spell_template", "EquippedItemInventoryTypeMask"): ("EquippedItemClass", lambda v: v is not None and v >= 0),
}
# Same cmdb column fed by differently named source columns: compare the first (older) with the second.
CROSS: set[tuple[str, str, str]] = {
    ("spell_template", "School", "SchoolMask"),
    ("creature_template", "HeroicEntry", "DifficultyEntry1"),
    ("spell_proc_event", "SpellFamilyMask0", "SpellFamilyMaskA0"),     # effect 0 (w: word A = bits 0-31, B = 32-63)
    ("spell_proc_event", "SpellFamilyMask1", "SpellFamilyMaskA1"),     # effect 1
    ("spell_proc_event", "SpellFamilyMask2", "SpellFamilyMaskA2"),     # effect 2
}
# Bit columns not named *flag* / *mask* and not in the registry.
BITS: set[tuple[str, str]] = set()
# Independent re-implementation of value rules of the generator: fn(value, exp, slice) -> converted value.
# gameobject autoCloseTime: 1/65536 s in 1.12 / 2.4.3, ms in 3.3.5 (GetAutoCloseTime: / 0x10000 vs / IN_MILLISECONDS),
# at these (type, data index) in the GameObjectInfo union of the 3 cores (first union of GameObject.h).
AUTOCLOSE = {(0, 2), (1, 2), (11, 2), (10, 3), (12, 5), (6, 6)}


def _autoclose(index):
    def fn(v, e, sl):
        t = int(sl.split("=")[1]) if sl else -1
        return round(v * 1000 / 65536) if e in "vt" and v and (t, index) in AUTOCLOSE else v
    return fn


def _poi_icon(v, e, sl):          # R-POI-ICON: 3.3.5a enum Poi_Icon inserts ICON_POI_BLANK at 0
    return v if e == "w" or v is None or v >= 16 else 0 if v == 15 else v + 1


def _anim_progress(v, e, sl):     # R-ANIMPROGRESS: percentage (v/t) -> byte (w)
    return v if e == "w" or v is None else (255 * v + 50) // 100 if v <= 100 else v + 155


def _rep_x100(v, e, sl):          # R-REP-X100: points (v/t) -> hundredths of a point (w)
    return v * 100 if e in "vt" and v is not None else v


CONVERT: dict[tuple[str, str], object] = {
    **{("gameobject_template", f"data{i}"): _autoclose(i) for i in sorted({i for _, i in AUTOCLOSE})},
    ("points_of_interest", "icon"): _poi_icon,
    ("gameobject_addon", "animprogress"): _anim_progress,
    **{("quest_template", f"RewRepValue{i}"): _rep_x100 for i in range(1, 6)},
}


# Known cases the detectors must keep finding (calibration of tools/meaning_check.py): (column, origin.kind).
CALIBRATION = [
    ("item_template.BagFamily", "data.bits"), ("item_template.BagFamily", "cpp.enum-type"),
    ("item_template.BagFamily", "cpp.store"),
    ("warden_scans.flags", "data.bits"), ("warden_scans.flags", "cpp.enum-def"),
    ("creature_template.NpcFlags", "data.bits"), ("creature_template.NpcFlags", "cpp.enum-value"),
    ("gameobject_template.data2", "data.scale"), ("gameobject_template.data2", "cpp.unit"),
    ("gameobject_template.data3", "data.scale"), ("gameobject_template.data6", "data.scale"),
    ("spell_template.School", "data.bits"), ("spell_template.Mechanic", "cpp.enum-def"),
    ("points_of_interest.icon", "data.map"), ("points_of_interest.icon", "cpp.enum-def"),
    ("gameobject_addon.animprogress", "data.scale"), ("quest_template.RewRepValue1", "cpp.factor"),
    ("quest_template.RewRepValue1", "data.map"),
]

# ================================================================ statuses (one per kept source column)

# access_requirement
single("access_requirement", "comment completed_achievement difficulty item item2 item_level level_max level_min mapId quest_done_A quest_done_H quest_failed_text", "w")

# achievement_criteria_requirement
single("achievement_criteria_requirement", "criteria_id type value1 value2", "w")

# achievement_reward
single("achievement_reward", "entry gender item sender subject text title_A title_H", "w")

# areatrigger_involvedrelation
key("areatrigger_involvedrelation", "id")
ref("areatrigger_involvedrelation", "quest", "quest_template")

# areatrigger_tavern
key("areatrigger_tavern", "id")
text("areatrigger_tavern", "name")

# areatrigger_teleport
ref("areatrigger_teleport", "heroic_key heroic_key2 required_item required_item2", "item_template")
ref("areatrigger_teleport", "required_quest_done required_quest_done_heroic", "quest_template")
text("areatrigger_teleport", "name status_failed_text")
same("areatrigger_teleport", "required_level target_orientation target_position_x target_position_y target_position_z")
converted("areatrigger_teleport", "condition_id", ("R-COND",), COND)
dbc("areatrigger_teleport", "target_map", "Map.dbc")
key("areatrigger_teleport", "id")

# battleground_events
text("battleground_events", "description")
dbc("battleground_events", "map", "Map.dbc")
same("battleground_events", "event1 event2")

# battleground_template
ref("battleground_template", "AllianceStartLoc HordeStartLoc", "world_safe_loc")
same("battleground_template", "MaxLvl MaxPlayersPerTeam MinLvl MinPlayersPerTeam PlayerSkinReflootId StartMaxDist")
key("battleground_template", "id")

# battlemaster_entry
key("battlemaster_entry", "entry")
ref("battlemaster_entry", "bg_template", "battleground_template", ack={"store": "t/w also look the id up in BattlemasterList.dbc (sBattlemasterListStore): same battleground id"})

# broadcast_text
same("broadcast_text", "ChatTypeID")
converted("broadcast_text", "Flags", ("registry:broadcast_text_version.flags",), REGISTRY)
key("broadcast_text", "Id")
text("broadcast_text", "Text Text1")
same_enum("broadcast_text", "LanguageID", "Language")
dbc("broadcast_text", "EmoteID1 EmoteID2 EmoteID3", "Emotes.dbc")
same("broadcast_text", "EmoteDelay1 EmoteDelay2 EmoteDelay3")
dbc("broadcast_text", "EmotesID", "EmotesText.dbc")
dbc("broadcast_text", "SoundEntriesID1 SoundEntriesID2", "SoundEntries.dbc")
dbc("broadcast_text", "ConditionID", "PlayerCondition.dbc (client)")

# broadcast_text_locale
key("broadcast_text_locale", "Id")
text("broadcast_text_locale", "Locale Text1_lang Text_lang")

# command
text("command", "help name")
same("command", "security")

# conditions
text("conditions", "comments")
converted("conditions", "flags", ("registry:conditions.flags",), REGISTRY)
dbc("conditions", "value1 value2 value3 value4", "the entity or client table named by the condition type", poly="type")
same_enum("conditions", "type", "ConditionType", ack={"enum-def": "20, 21, 34 are reserved in v/t and used by w only (23 + 2 rows); every other value has the same name in the 3 cores"})

# creature
key("creature", "guid")
ref("creature", "id", "creature_template")
same("creature", "orientation position_x position_y position_z spawnMask")
single("creature", "phaseMask", "w")
dbc("creature", "map", "Map.dbc")
revised("creature", "spawntimesecsmax spawntimesecsmin", "respawn delay in seconds read the same way; retuned on a few spawns (7150 -> 3600 s on 15, 80 -> 300 s on 18, 46 -> 30/50 s on 15)")

# creature_addon
text("creature_addon", "auras")
key("creature_addon", "guid")
converted("creature_addon", "moveflags", ("registry:creature_spawn_addon.move_flags",), REGISTRY)
converted("creature_addon", "pvp_flags", ("registry:creature_spawn_addon.pvp_flags",), REGISTRY)
dbc("creature_addon", "mount", "CreatureDisplayInfo.dbc")
dbc("creature_addon", "emote", "Emotes.dbc")
same_enum("creature_addon", "sheath_state", "SheathState")
same_enum("creature_addon", "stand_state", "UnitStandStateType")

# creature_battleground
same("creature_battleground", "event1 event2", ack={"unknown": "read through a nested SELECT with aliases (BattleGroundMgr::LoadBattleEventIndexes: a.event1 AS ev1, a.event2 AS ev2) identical in the 3 cores, read by hand"})
key("creature_battleground", "guid")

# creature_conditional_spawn
text("creature_conditional_spawn", "Comments")
ref("creature_conditional_spawn", "EntryAlliance EntryHorde", "creature_template")
key("creature_conditional_spawn", "Guid")

# creature_equip_template
ref("creature_equip_template", "equipentry1 equipentry2 equipentry3", "item_template", ack={"store": "only w validates the item in sItemStore: same item id"})

# creature_immunities
key("creature_immunities", "Entry")
same("creature_immunities", "SetId Type Value")

# creature_involvedrelation
key("creature_involvedrelation", "id")
ref("creature_involvedrelation", "quest", "quest_template")

# creature_loot_template
same("creature_loot_template", "groupid maxcount")
text("creature_loot_template", "comments")
key("creature_loot_template", "entry")
converted("creature_loot_template", "ChanceOrQuestChance", ("R-SIGN",), "negative chance = quest drop: split into abs(chance) + quest flag (R-SIGN); same unit (percent) in the 3 cores")
converted("creature_loot_template", "mincountOrRef", ("R-SIGN",), "negative = id of a reference_loot_template (R-SIGN: split into reference + count); reference ids are renumbered between expansions (-34045 -> -340452): the reference is versioned by its own key (D24)")
converted("creature_loot_template", "condition_id", ("R-COND",), "condition ids are per-expansion counters, re-allocated by content (R-COND, meta_id_remap)")
ref("creature_loot_template", "item", "item_template")

# creature_model_info
same("creature_model_info", "SpeedRun SpeedWalk bounding_radius combat_reach gender")
key("creature_model_info", "modelid")
dbc("creature_model_info", "modelid_alternative modelid_other_gender", "CreatureDisplayInfo.dbc")

# creature_model_race
converted("creature_model_race", "racemask", ("registry:creature_model_race.race_mask",), REGISTRY)
dbc("creature_model_race", "modelid_racial", "CreatureDisplayInfo.dbc", ack={"reader": UNREAD_V})
ref("creature_model_race", "creature_entry", "creature_template", ack={"reader": UNREAD_V})
key("creature_model_race", "modelid", ack={"reader": UNREAD_V})

# creature_onkill_reputation
same("creature_onkill_reputation", "RewOnKillRepValue1 RewOnKillRepValue2")
key("creature_onkill_reputation", "creature_id")
dbc("creature_onkill_reputation", "RewOnKillRepFaction1 RewOnKillRepFaction2", "Faction.dbc", changes="content: 169 (Steamwheedle Cartel) -> 21 (Booty Bay) on 61 creatures (v -> t/w)")
same_enum("creature_onkill_reputation", "MaxStanding1 MaxStanding2", "ReputationRank")
converted("creature_onkill_reputation", "IsTeamAward1 IsTeamAward2", ("R-BOOL",), "read with GetBool() by the 3 cores: non-zero (127) stored as 1 (R-BOOL)")
same("creature_onkill_reputation", "TeamDependent", ack={"type": "0/1 flag read as bool (v, w) or uint8 (t): same values"})

# creature_questrelation
key("creature_questrelation", "id")
ref("creature_questrelation", "quest", "quest_template")

# creature_spawn_data
key("creature_spawn_data", "Guid")
ref("creature_spawn_data", "Id", "creature_spawn_template")

# creature_spawn_data_template
ref("creature_spawn_data_template", "EquipmentId", "creature_equipment")
ref("creature_spawn_data_template", "StringId", "string_id")
key("creature_spawn_data_template", "Entry")
text("creature_spawn_data_template", "Name")
converted("creature_spawn_data_template", "NpcFlags", ("registry:creature_spawn_template_version.npc_flags",), REGISTRY)
converted("creature_spawn_data_template", "SpawnFlags", ("registry:creature_spawn_template_version.spawn_flags",), REGISTRY)
converted("creature_spawn_data_template", "UnitFlags", ("registry:creature_spawn_template_version.unit_flags",), REGISTRY)
dbc("creature_spawn_data_template", "Faction", "FactionTemplate.dbc")
same("creature_spawn_data_template", "CurHealth CurMana")
dbc("creature_spawn_data_template", "ModelId", "CreatureDisplayInfo.dbc")

# creature_spawn_entry
ref("creature_spawn_entry", "entry", "creature_template")
key("creature_spawn_entry", "guid")

# creature_spell_list
ref("creature_spell_list", "SpellId", "spell")
same("creature_spell_list", "Position")

# creature_template
same("creature_template", "AgilityMultiplier ArmorMultiplier CallForHelp CorpseDecay DamageMultiplier DamageVariance Expansion ExperienceMultiplier HealthMultiplier IntellectMultiplier InteractionPauseTimer Leash MaxLevel MaxLootGold MeleeBaseAttackTime MinLevel MinLootGold Pursuit RacialLeader RangedBaseAttackTime ResistanceArcane ResistanceFire ResistanceFrost ResistanceHoly ResistanceNature ResistanceShadow Scale SkinningLootId SpeedRun SpeedWalk SpiritMultiplier StaminaMultiplier StrengthMultiplier TrainerSpell TrainerType")
ref("creature_template", "CharmedSpellList DifficultyEntry1 HeroicEntry KillCredit1 KillCredit2 VendorTemplateId", "creature_template")
ref("creature_template", "EquipmentTemplateId", "creature_equipment")
ref("creature_template", "GossipMenuId", "gossip_menu")
ref("creature_template", "StringId1 StringId2", "string_id")
converted("creature_template", "Civilian ExtraFlags", ("registry:creature_template.creature_flags",), REGISTRY, ack={"semantic.bits": REV + "guard 180 / 136 / 84 creatures, dynguid (transition flag) 721 / 985 / 269, walk_in_water 73 / 44 / 43, no_call_assist 5 / 64 / 17, invisible 6 / 15 / 4, no_melee 6 / 3 / 3 (FLAGS.md annex B)"})
converted("creature_template", "CreatureTypeFlags", ("registry:creature_template.creature_type_flags",), REGISTRY, ack={"semantic.bits": REV + "force_gossip set on 5 TBC templates only (0 / 5 / 0)"})
single("creature_template", "DifficultyEntry2 DifficultyEntry3 HoverHeight MovementTemplateId QuestItem1 QuestItem2 QuestItem3 QuestItem4 QuestItem5 QuestItem6 VehicleTemplateId", "w")
converted("creature_template", "DynamicFlags", ("registry:creature_template.dynamic_flags",), REGISTRY)
key("creature_template", "Entry")
text("creature_template", "IconName Name SubName")
converted("creature_template", "InhabitType", ("registry:creature_template.inhabit_flags",), REGISTRY)
converted("creature_template", "ImmunityFlags", ("registry:creature_template.immunity_flags",), REGISTRY)
converted("creature_template", "MechanicImmuneMask", ("registry:creature_template.mechanic_immune_mask",), REGISTRY, ack={"semantic.bits": "mask of Mechanic ids of the DBC of each expansion (D31 Q6); the immunity sets were rewritten by the DBs: bleed (id 15) dropped from 451 1.12 masks, ids 16 / 21 / 25 / 28 / 29 from ~45 TBC masks in w"})
converted("creature_template", "NpcFlags", ("registry:creature_template.npc_flags",), REGISTRY, ack={"semantic.bits":
          "bit 45 = 1.12 client-only bit 28 (guard_custom_2009 of the 1.12 layout), stored since D34 because UNIT_NPC_FLAGS "
          "reaches the client: it has no 2.4.3 / 3.3.5a projection, so it vanishes on the 12 templates shared with t / w by "
          "construction (not a meaning change)"})
converted("creature_template", "RegenerateStats", ("registry:creature_template.regen_flags",), REGISTRY)
converted("creature_template", "SchoolImmuneMask", ("registry:creature_template.school_immune_mask",), REGISTRY)
converted("creature_template", "StaticFlags1", ("registry:creature_template.static_flags_1",), REGISTRY, ack={"semantic.bits": REV + "floating set on 17 TBC templates only (0 / 17 / 0), ignore_combat 1 / 5 / 12"})
converted("creature_template", "StaticFlags2", ("registry:creature_template.static_flags_2",), REGISTRY)
converted("creature_template", "StaticFlags3", ("registry:creature_template.static_flags_3",), REGISTRY)
converted("creature_template", "StaticFlags4", ("registry:creature_template.static_flags_4",), REGISTRY)
converted("creature_template", "UnitFlags", ("registry:creature_template.unit_flags", "registry:creature_template.pvp_flags",), REGISTRY, ack={"semantic.bits": REV + "runtime states kept in a few templates (D31 Q4): stunned 5 / 5 / 10, in_combat 2 / 8 / 2, pet_in_combat 2 / 8 / 3, prevent_anim 0 / 8 / 3, immune 0 / 26 / 35; the 5 v templates stunned are swimming in w"})
converted("creature_template", "UnitFlags2", ("registry:creature_template.unit_flags_2",), REGISTRY)
dbc("creature_template", "Faction", "FactionTemplate.dbc", changes="content: 1829/1957 -> 35 on 37 creatures (t -> w)")
dbc("creature_template", "DisplayId1 DisplayId2 DisplayId3 DisplayId4", "CreatureDisplayInfo.dbc")
same("creature_template", "DisplayIdProbability1 DisplayIdProbability2 DisplayIdProbability3 DisplayIdProbability4 PowerMultiplier")
same_enum("creature_template", "CreatureType", "CreatureType")
same_enum("creature_template", "Rank", "CreatureEliteType")
same_enum("creature_template", "UnitClass TrainerClass", "Classes")
same_enum("creature_template", "TrainerRace", "Races")
same_enum("creature_template", "DamageSchool", "SpellSchools")
same_enum("creature_template", "Family", "CreatureFamily", ack={"enum-def": "rename only: 26 CREATURE_FAMILY_OWL (v/t) = CREATURE_FAMILY_BIRD_OF_PREY (w), the same family widened by Blizzard"})
# D42: pre-CLS stats and *OLD, kept in the archive legacy_creature_stats (never read by a core; read by the 3 cores
# in the fallback of Creature::SelectLevel, same member and type in each)
same("creature_template", "DamageMultiplierOLD DamageVarianceOLD MaxLevelHealth MaxLevelMana MaxMeleeDmg MaxRangedDmg MinLevelHealth MinLevelMana MinMeleeDmg MinRangedDmg")
revised("creature_template", "Armor MeleeAttackPower RangedAttackPower", "pre-CLS stat read the same way by the 3 cores (fallback of Creature::SelectLevel); bulk rewrites of the old values between the bases (t RangedAttackPower -> 100 on most shared creatures, w Armor retuned): content, archived exactly per expansion (D42)")
revised("creature_template", "Detection", "aggro radius read the same way by the 3 cores (SetDetectionRange(cinfo->Detection)); the WotLK DB raised the default 18 -> 20 on every creature (18292 / 18298 shared t/w)")
ref("creature_template", "TrainerTemplateId", "npc_trainer_template (ids renumbered between t and w: 71 -> 81, 1120 -> 2000...)")
ref("creature_template", "LootId PickpocketLootId", "creature_loot_template / pickpocketing_loot_template entry")
dbc("creature_template", "PetSpellDataId", "CreatureSpellData.dbc")

# creature_template_addon
text("creature_template_addon", "auras")
key("creature_template_addon", "entry")
converted("creature_template_addon", "moveflags", ("registry:creature_template.move_flags",), REGISTRY)
converted("creature_template_addon", "pvp_flags", ("registry:creature_template.pvp_flags",), REGISTRY)
dbc("creature_template_addon", "mount", "CreatureDisplayInfo.dbc")
dbc("creature_template_addon", "emote", "Emotes.dbc")
same_enum("creature_template_addon", "sheath_state", "SheathState")
same_enum("creature_template_addon", "stand_state", "UnitStandStateType")

# creature_template_classlevelstats
same("creature_template_classlevelstats", "BaseDamageExp1 BaseHealthExp1", ack={"unknown": CLS_DYN})
single("creature_template_classlevelstats", "BaseDamageExp2 BaseHealthExp2", "w")
same("creature_template_classlevelstats", "BaseMeleeAttackPower BaseRangedAttackPower", ack={"reader": CLS_DYN})
same("creature_template_classlevelstats", "Agility BaseArmor BaseDamageExp0 BaseHealthExp0 BaseMana Intellect Spirit Stamina Strength", ack={"reader": CLS_DYN})
# D45: *OLD of the CLS table, archived in legacy_classlevelstats (never read by a core; loaded without effect)
same("creature_template_classlevelstats", "BaseDamageExp0OLD", ack={"reader": CLS_DYN})
same("creature_template_classlevelstats", "BaseDamageExp1OLD", ack={"unknown": CLS_DYN})
single("creature_template_classlevelstats", "BaseDamageExp2OLD", "w")
same_enum("creature_template_classlevelstats", "Class", "Classes", ack={"reader": CLS_DYN})
key("creature_template_classlevelstats", "Level", ack={"reader": CLS_DYN})

# creature_template_spells
key("creature_template_spells", "entry")
ref("creature_template_spells", "spell1 spell2 spell3 spell4 spell5 spell6 spell7 spell8 spell9 spell10", "spell")
same("creature_template_spells", "setId")

# disenchant_loot_template
same("disenchant_loot_template", "groupid maxcount")
text("disenchant_loot_template", "comments")
key("disenchant_loot_template", "entry")
converted("disenchant_loot_template", "ChanceOrQuestChance", ("R-SIGN",), "negative chance = quest drop: split into abs(chance) + quest flag (R-SIGN); same unit (percent) in the 3 cores")
converted("disenchant_loot_template", "mincountOrRef", ("R-SIGN",), "negative = id of a reference_loot_template (R-SIGN: split into reference + count); reference ids are renumbered between expansions (-34045 -> -340452): the reference is versioned by its own key (D24)")
converted("disenchant_loot_template", "condition_id", ("R-COND",), "condition ids are per-expansion counters, re-allocated by content (R-COND, meta_id_remap)")
ref("disenchant_loot_template", "item", "item_template")

# exploration_basexp
same("exploration_basexp", "basexp")
key("exploration_basexp", "level")

# fishing_loot_template
same("fishing_loot_template", "groupid maxcount")
text("fishing_loot_template", "comments")
key("fishing_loot_template", "entry")
converted("fishing_loot_template", "ChanceOrQuestChance", ("R-SIGN",), "negative chance = quest drop: split into abs(chance) + quest flag (R-SIGN); same unit (percent) in the 3 cores")
converted("fishing_loot_template", "mincountOrRef", ("R-SIGN",), "negative = id of a reference_loot_template (R-SIGN: split into reference + count); reference ids are renumbered between expansions (-34045 -> -340452): the reference is versioned by its own key (D24)")
converted("fishing_loot_template", "condition_id", ("R-COND",), "condition ids are per-expansion counters, re-allocated by content (R-COND, meta_id_remap)")
ref("fishing_loot_template", "item", "item_template")

# game_event
same("game_event", "EventGroup length linkedTo occurence schedule_type")
text("game_event", "description")
key("game_event", "entry")
enum("game_event", "holiday", "HolidayIds", changes="Holidays.dbc ids: HOLIDAY_LOVE_IS_IN_THE_AIR 335 (v/t) = 423 (w)", ack={"store": "only w looks the id up in sHolidaysStore"})

# game_event_creature
key("game_event_creature", "guid")
ref("game_event_creature", "event", "game_event")

# game_event_creature_data
ref("game_event_creature_data", "entry_id", "creature_template")
ref("game_event_creature_data", "equipment_id", "creature_equipment")
ref("game_event_creature_data", "event", "game_event")
ref("game_event_creature_data", "spell_end spell_start", "spell")
key("game_event_creature_data", "guid")
single("game_event_creature_data", "vendor_id", "t")
dbc("game_event_creature_data", "modelid", "CreatureDisplayInfo.dbc", ack={"store": "t/w also look the model up in creature_model_info (sCreatureModelStorage): same display id"})

# game_event_gameobject
key("game_event_gameobject", "guid")
ref("game_event_gameobject", "event", "game_event")

# game_event_mail
key("game_event_mail", "event")
same("game_event_mail", "mailTemplateId")
ref("game_event_mail", "senderEntry", "creature_template")
converted("game_event_mail", "raceMask", ("registry:game_event_mail.race_mask",), REGISTRY)
ref("game_event_mail", "quest", "quest_template")

# game_event_quest
ref("game_event_quest", "event", "game_event")
key("game_event_quest", "quest")

# game_event_time
same("game_event_time", "end_time start_time")
key("game_event_time", "entry")

# game_graveyard_zone
key("game_graveyard_zone", "id")
dbc("game_graveyard_zone", "faction", "Faction.dbc (team: 469 Alliance, 67 Horde, 0 both)")
ref("game_graveyard_zone", "ghost_loc", "world_safe_locs")
same("game_graveyard_zone", "link_kind")

# game_tele
key("game_tele", "id")
text("game_tele", "name")
same("game_tele", "orientation position_x position_y position_z")
dbc("game_tele", "map", "Map.dbc")

# game_weather
same("game_weather", "fall_rain_chance fall_snow_chance fall_storm_chance spring_rain_chance spring_snow_chance spring_storm_chance summer_rain_chance summer_snow_chance summer_storm_chance winter_rain_chance winter_snow_chance winter_storm_chance")
key("game_weather", "zone")

# gameobject
key("gameobject", "guid")
single("gameobject", "phaseMask", "w")
dbc("gameobject", "map", "Map.dbc")
ref("gameobject", "id", "gameobject_template", ack={"enum-def": "noise: generic member name .id", "store": "noise: generic member name .id"})
same("gameobject", "position_x position_y", ack={"factor": "grid / cell computations on world coordinates (/ GRID_SIZE, * 100...), not a unit"})
same("gameobject", "rotation0 rotation1 rotation2", ack={"factor": "noise: generic quaternion member names reused by grid / camera code"})
same("gameobject", "orientation position_z rotation3 spawnMask spawntimesecsmax spawntimesecsmin")

# gameobject_addon
ref("gameobject_addon", "StringId", "string_id")
key("gameobject_addon", "guid")
single("gameobject_addon", "path_rotation0 path_rotation1 path_rotation2 path_rotation3", "w")
same("gameobject_addon", "state")
converted("gameobject_addon", "animprogress", ("R-ANIMPROGRESS",), "GO_ANIMPROGRESS_DEFAULT = 100 in v/t (uint32 GAMEOBJECT_ANIMPROGRESS, a percentage; MySQL default 100) but 0xFF in w (uint8 of GAMEOBJECT_BYTES_1; MySQL default 255): the DBs follow (100 v/t <-> 255 w, x2.55). One unit in cmdb, the w byte: R-ANIMPROGRESS (0..100 -> (255 p + 50) div 100, above 100 -> p + 155), bijective on the tinyint domain (proved by tools/value_check.py)")

# gameobject_battleground
same("gameobject_battleground", "event1 event2", ack={"unknown": "read through a nested SELECT with aliases (BattleGroundMgr::LoadBattleEventIndexes: a.event1 AS ev1, a.event2 AS ev2) identical in the 3 cores, read by hand"})
key("gameobject_battleground", "guid")

# gameobject_involvedrelation
key("gameobject_involvedrelation", "id")
ref("gameobject_involvedrelation", "quest", "quest_template")

# gameobject_loot_template
same("gameobject_loot_template", "groupid maxcount")
text("gameobject_loot_template", "comments")
key("gameobject_loot_template", "entry")
converted("gameobject_loot_template", "ChanceOrQuestChance", ("R-SIGN",), "negative chance = quest drop: split into abs(chance) + quest flag (R-SIGN); same unit (percent) in the 3 cores")
converted("gameobject_loot_template", "mincountOrRef", ("R-SIGN",), "negative = id of a reference_loot_template (R-SIGN: split into reference + count); reference ids are renumbered between expansions (-34045 -> -340452): the reference is versioned by its own key (D24)")
converted("gameobject_loot_template", "condition_id", ("R-COND",), "condition ids are per-expansion counters, re-allocated by content (R-COND, meta_id_remap)")
ref("gameobject_loot_template", "item", "item_template")

# gameobject_questrelation
key("gameobject_questrelation", "id")
ref("gameobject_questrelation", "quest", "quest_template")

# gameobject_spawn_entry
ref("gameobject_spawn_entry", "entry", "gameobject_template")
key("gameobject_spawn_entry", "guid")

# gameobject_template
text("gameobject_template", "ClosingText IconName OpeningText name")
same("gameobject_template", "CustomData1 maxgold mingold size")
converted("gameobject_template", "ExtraFlags", ("registry:gameobject_template.go_extra_flags",), REGISTRY)
ref("gameobject_template", "StringId", "string_id")
key("gameobject_template", "entry")
converted("gameobject_template", "flags", ("registry:gameobject_template.go_flags",), REGISTRY, ack={"semantic.bits": REV + "in_use (0x1) dropped from 7 of 11 1.12 templates"})
single("gameobject_template", "questItem1 questItem2 questItem3 questItem4 questItem5 questItem6", "w")
dbc("gameobject_template", "faction", "FactionTemplate.dbc")
dbc("gameobject_template", "displayId", "GameObjectDisplayInfo.dbc")
same_enum("gameobject_template", "type", "GameobjectTypes", ack={"enum-def": "renames only (20 AUCTIONHOUSE / DO_NOT_USE, 28 LOTTERY_KIOSK / DO_NOT_USE_2...); TARGET_TYPE_* = noise of a generic member name", "enum-value": "TARGET_TYPE_* of SpellTargetImplicitType compared to a generic .type member: not this column"})
converted("gameobject_template", "data2", (AC,), GO + "; autoCloseTime of doors / buttons / goobers (types 0, 1, 11) in 1/65536 s (v/t) -> ms (w) by R-AUTOCLOSE", ack={"unit": "autoCloseTime: / 0x10000 (v/t) vs / IN_MILLISECONDS (w): the unit change R-AUTOCLOSE converts"})
converted("gameobject_template", "data3", (AC,), GO + "; autoCloseTime of goobers (type 10) converted by R-AUTOCLOSE", ack={"unit": "autoCloseTime: / 0x10000 (v/t) vs / IN_MILLISECONDS (w)"})
converted("gameobject_template", "data5", (AC,), GO + "; autoCloseTime of type 12 converted by R-AUTOCLOSE", ack={"unit": "autoCloseTime: / 0x10000 (v/t) vs / IN_MILLISECONDS (w)", "converted.map": "type 3 (chest) maxSuccessOpens 4 -> 1 on 32 chests (t -> w): content"})
converted("gameobject_template", "data6", (AC,), GO + "; trap autoCloseTime (type 6, index 6) in 1/65536 s (v/t, GetAutoCloseTime() / 0x10000) -> ms (w) by R-AUTOCLOSE (layout read from the first union of GameObject.h since 16/12)", ack={"unit": "autoCloseTime: / 0x10000 (v/t) vs / IN_MILLISECONDS (w)"})
same("gameobject_template", "data0", GO + "; lockId of most types (trap included, Lock.dbc) promoted to gameobject_template.lock_id (D14)", ack={"layout": "type 32: TBC declares a placeholder copy of type 31 (mapID, difficulty), WotLK the barber chair; no type-32 row in t"})
revised("gameobject_template", "data1", GO + "; meeting stone maxLevel (type 23) 60 / 70 -> 255 on 25 stones: content", ack={"layout": "type 32: TBC declares a placeholder copy of type 31, WotLK the barber chair; no type-32 row in t"})
revised("gameobject_template", "data4", GO + "; chest minSuccessOpens (type 3) 2 -> 1 on 37 chests (t -> w): content")
revised("gameobject_template", "data7", GO + "; trap startDelay (type 6) 2 -> 1 on 15 traps (t -> w): content")
same("gameobject_template", "data8 data9 data10 data11 data12 data13 data14 data15 data16 data17 data18 data19 data20 data21 data22 data23", GO)

# gameobject_template_addon
same("gameobject_template_addon", "Artkit0 Artkit1 Artkit2 Artkit3", ack={"unknown": "read in a loop over artKits (fields[i]) by ObjectMgr::LoadGameobjectsTemplateAddon of t/w, read by hand; never read by v (R-UNREAD)"})
key("gameobject_template_addon", "Entry")

# gossip_menu
ref("gossip_menu", "text_id", "npc_text")
converted("gossip_menu", "condition_id", ("R-COND",), COND)
key("gossip_menu", "entry")

# gossip_menu_option
same("gossip_menu_option", "action_menu_id box_coded")
ref("gossip_menu_option", "action_poi_id", "point_of_interest")
ref("gossip_menu_option", "box_broadcast_text option_broadcast_text", "broadcast_text")
text("gossip_menu_option", "box_text option_text")
key("gossip_menu_option", "menu_id")
converted("gossip_menu_option", "npc_option_npcflag", ("registry:gossip_menu_option.required_npc_flags",), REGISTRY)
converted("gossip_menu_option", "condition_id", ("R-COND",), COND)
same_enum("gossip_menu_option", "option_icon", "GossipOptionIcon", ack={"enum-def": "renames only: icons 13..19 GOSSIP_ICON_DOT_n (v) = GOSSIP_ICON_CHAT_n (t/w), same client icon ids"})
same_enum("gossip_menu_option", "option_id", "Gossip_Option")
key("gossip_menu_option", "id")
same("gossip_menu_option", "box_money", ack={"reader": "the 1.12 core never reads box_money (no money box in the 1.12 gossip packet): the value is inert for v"})

# instance_dungeon_encounters
same("instance_dungeon_encounters", "CompleteWorldStateID EncounterData EncounterIndex")
text("instance_dungeon_encounters", "EncounterName")
key("instance_dungeon_encounters", "Id")
dbc("instance_dungeon_encounters", "MapId", "Map.dbc")
same_enum("instance_dungeon_encounters", "Difficulty", "Difficulty")
dbc("instance_dungeon_encounters", "SpellIconID", "SpellIcon.dbc")

# instance_encounters
same("instance_encounters", "creditEntry creditType lastEncounterDungeon")
key("instance_encounters", "entry")

# instance_template
same("instance_template", "levelMax levelMin maxPlayers mountAllowed parent reset_delay")
dbc("instance_template", "map", "Map.dbc")
single("instance_template", "ghostEntranceMap ghostEntranceX ghostEntranceY", "v")   # t/w: Map.dbc m_corpseMapID

# item_convert
key("item_convert", "entry", ack={"reader": UNREAD_V})
ref("item_convert", "item", "item_template", ack={"reader": UNREAD_V})

# item_enchantment_template
same("item_enchantment_template", "chance")
key("item_enchantment_template", "entry")
dbc("item_enchantment_template", "ench", "ItemRandomProperties.dbc / ItemRandomSuffix.dbc")

# item_expire_convert
key("item_expire_convert", "entry", ack={"reader": UNREAD_V})
ref("item_expire_convert", "item", "item_template", ack={"reader": UNREAD_V})

# item_loot_template
same("item_loot_template", "groupid maxcount")
text("item_loot_template", "comments")
key("item_loot_template", "entry")
converted("item_loot_template", "ChanceOrQuestChance", ("R-SIGN",), "negative chance = quest drop: split into abs(chance) + quest flag (R-SIGN); same unit (percent) in the 3 cores")
converted("item_loot_template", "mincountOrRef", ("R-SIGN",), "negative = id of a reference_loot_template (R-SIGN: split into reference + count); reference ids are renumbered between expansions (-34045 -> -340452): the reference is versioned by its own key (D24)")
converted("item_loot_template", "condition_id", ("R-COND",), "condition ids are per-expansion counters, re-allocated by content (R-COND, meta_id_remap)")
ref("item_loot_template", "item", "item_template")

# item_required_target
key("item_required_target", "entry")
same("item_required_target", "type")
ref("item_required_target", "targetEntry", "creature_template")

# item_template
converted("item_template", "AllowableClass", ("registry:item_template.class_mask",), REGISTRY)
converted("item_template", "AllowableRace", ("registry:item_template.race_mask",), REGISTRY)
same("item_template", "ArmorDamageModifier BuyPrice ContainerSlots DisenchantID Duration MaxDurability RangedModRange RequiredLevel SellPrice arcane_res armor block delay dmg_max1 dmg_max2 dmg_max3 dmg_max4 dmg_max5 dmg_min1 dmg_min2 dmg_min3 dmg_min4 dmg_min5 fire_res frost_res holy_res maxMoneyLoot minMoneyLoot nature_res requiredspell shadow_res spellcharges_1 spellcharges_2 spellcharges_3 spellcharges_4 spellcharges_5 spellcooldown_2 spellcooldown_3 spellcooldown_4 spellcooldown_5 spellid_1 spellid_2 spellid_3 spellid_4 spellid_5 spellppmRate_1 spellppmRate_2 spellppmRate_3 spellppmRate_4 spellppmRate_5 stat_value1 stat_value10 stat_value2 stat_value3 stat_value4 stat_value5 stat_value6 stat_value7 stat_value8 stat_value9")
converted("item_template", "BagFamily", ("registry:item_template.bag_family",), REGISTRY)
converted("item_template", "ExtraFlags", ("registry:item_template.item_extra_flags",), REGISTRY, ack={"semantic.bits": REV + "bit 0 dropped from 21 of 40 1.12 items in w"})
converted("item_template", "Flags", ("registry:item_template.item_flags",), REGISTRY)
converted("item_template", "Flags2", ("registry:item_template.item_flags_2",), REGISTRY)
single("item_template", "HolidayId ItemLimitCategory ScalingStatDistribution ScalingStatValue StatsCount", "w")
ref("item_template", "PageText", "page_text")
ref("item_template", "startquest", "quest_template")
text("item_template", "description name")
dbc("item_template", "Map", "Map.dbc")
dbc("item_template", "area", "AreaTable.dbc")
dbc("item_template", "RequiredReputationFaction", "Faction.dbc")
same_enum("item_template", "RequiredReputationRank", "ReputationRank")
dbc("item_template", "displayid", "ItemDisplayInfo.dbc")
same_enum("item_template", "class", "ItemClass")
same("item_template", "subclass ammo_type FoodType")
same_enum("item_template", "Quality", "ItemQualities")
same_enum("item_template", "InventoryType", "InventoryType")
same_enum("item_template", "bonding", "ItemBondingType")
same_enum("item_template", "sheath", "SheathTypes")
same("item_template", "Material", ack={"type": "read as int32 in w, uint32 in v/t: -1 (consumables) wraps in v/t but is only forwarded to the client"})
same_enum("item_template", "dmg_type1 dmg_type2 dmg_type3 dmg_type4 dmg_type5", "SpellSchools")
revised("item_template", "stat_type1 stat_type2 stat_type3 stat_type4 stat_type5 stat_type6 stat_type7 stat_type8 stat_type9 stat_type10", "enum ItemModType compared between the cores; 3.0 merged the spell / melee ratings: TBC spell crit 21 -> crit 32, spell hit 18 -> hit 31, spell haste 30 -> haste 36 on the same items (Blizzard data, both values exist in both enums)", enum="ItemModType")
same_enum("item_template", "spelltrigger_1 spelltrigger_2 spelltrigger_3 spelltrigger_4 spelltrigger_5", "ItemSpelltriggerType", ack={"enum-def": "only value 5 differs (v ON_NO_DELAY_USE, t/w ON_STORE) and no 1.12 item uses it (0 rows): same meaning on the data"})
dbc("item_template", "spellcategory_1 spellcategory_2 spellcategory_3 spellcategory_4 spellcategory_5", "SpellCategory.dbc")
revised("item_template", "spellcategorycooldown_1", "cooldown in ms read the same way; placeholder 1 ms (v) replaced by 3000 ms on 57 items")
revised("item_template", "spellcooldown_1", "cooldown in ms (-1 = the spell cooldown) read the same way; 1 (v) replaced by -1 on 63 items")
revised("item_template", "BuyCount", "stack size sold read the same way; 6 -> 1 on 24 items (t -> w)")
same_enum("item_template", "RequiredSkill", "SkillType", ack={"enum-def": "rename only: 655 SKILL_PET_OWL (v/t) = SKILL_PET_BIRD_OF_PREY (w)"})
same("item_template", "RequiredSkillRank RequiredDisenchantSkill RequiredCityRank requiredhonorrank socketColor_1 socketColor_2 socketColor_3")
same_enum("item_template", "LanguageID", "Language")
dbc("item_template", "PageMaterial", "PageTextMaterial.dbc")
dbc("item_template", "itemset", "ItemSet.dbc")
dbc("item_template", "lockid", "Lock.dbc")
dbc("item_template", "RandomProperty", "ItemRandomProperties.dbc")
dbc("item_template", "RandomSuffix", "ItemRandomSuffix.dbc")
dbc("item_template", "GemProperties", "GemProperties.dbc")
dbc("item_template", "socketBonus", "SpellItemEnchantment.dbc")
dbc("item_template", "TotemCategory", "TotemCategory.dbc")
same("item_template", "ItemLevel", ack={"store": "t/w also index sRandomPropertiesPointsStore by item level (random enchant budget): same level"})
same("item_template", "maxcount stackable", ack={"type": "read as int32 in w, uint32 in v/t: -1 (unlimited) only, read as unlimited by all"})
same("item_template", "unk0", ack={"type": "int32 in w, uint32 in t: only forwarded to the client"})
key("item_template", "entry")
same("item_template", "spellcategorycooldown_2 spellcategorycooldown_3 spellcategorycooldown_4 spellcategorycooldown_5")

# lfg_dungeon_rewards
single("lfg_dungeon_rewards", "dungeonId firstQuestId maxLevel otherQuestId", "w")

# lfg_dungeon_template
single("lfg_dungeon_template", "dungeonId name orientation position_x position_y position_z", "w")

# locales_achievement_reward
single("locales_achievement_reward", "entry gender", "w")
text("locales_achievement_reward", "subject_loc1 subject_loc2 subject_loc3 subject_loc4 subject_loc5 subject_loc6 subject_loc7 subject_loc8 text_loc1 text_loc2 text_loc3 text_loc4 text_loc5 text_loc6 text_loc7 text_loc8")

# locales_areatrigger_teleport
key("locales_areatrigger_teleport", "Entry")
text("locales_areatrigger_teleport", "Text_loc1 Text_loc2 Text_loc3 Text_loc4 Text_loc5 Text_loc6 Text_loc7 Text_loc8")

# locales_creature
key("locales_creature", "entry")
text("locales_creature", "name_loc1 name_loc2 name_loc3 name_loc4 name_loc5 name_loc6 name_loc7 name_loc8 subname_loc1 subname_loc2 subname_loc3 subname_loc4 subname_loc5 subname_loc6 subname_loc7 subname_loc8")

# locales_gameobject
text("locales_gameobject", "closing_text_loc1 closing_text_loc2 closing_text_loc3 closing_text_loc4 closing_text_loc5 closing_text_loc6 closing_text_loc7 closing_text_loc8 name_loc1 name_loc2 name_loc3 name_loc4 name_loc5 name_loc6 name_loc7 name_loc8 opening_text_loc1 opening_text_loc2 opening_text_loc3 opening_text_loc4 opening_text_loc5 opening_text_loc6 opening_text_loc7 opening_text_loc8")
key("locales_gameobject", "entry")

# locales_gossip_menu_option
text("locales_gossip_menu_option", "box_text_loc1 box_text_loc2 box_text_loc3 box_text_loc4 box_text_loc5 box_text_loc6 box_text_loc7 box_text_loc8 option_text_loc1 option_text_loc2 option_text_loc3 option_text_loc4 option_text_loc5 option_text_loc6 option_text_loc7 option_text_loc8")
key("locales_gossip_menu_option", "menu_id")
key("locales_gossip_menu_option", "id")

# locales_item
text("locales_item", "description_loc1 description_loc2 description_loc3 description_loc4 description_loc5 description_loc6 description_loc7 description_loc8 name_loc1 name_loc2 name_loc3 name_loc4 name_loc5 name_loc6 name_loc7 name_loc8")
key("locales_item", "entry")

# locales_page_text
text("locales_page_text", "Text_loc1 Text_loc2 Text_loc3 Text_loc4 Text_loc5 Text_loc6 Text_loc7 Text_loc8")
key("locales_page_text", "entry")

# locales_points_of_interest
key("locales_points_of_interest", "entry")
text("locales_points_of_interest", "icon_name_loc1 icon_name_loc2 icon_name_loc3 icon_name_loc4 icon_name_loc5 icon_name_loc6 icon_name_loc7 icon_name_loc8")

# locales_quest
text("locales_quest", "CompletedText_loc1 CompletedText_loc2 CompletedText_loc3 CompletedText_loc4 CompletedText_loc5 CompletedText_loc6 CompletedText_loc7 CompletedText_loc8 Details_loc1 Details_loc2 Details_loc3 Details_loc4 Details_loc5 Details_loc6 Details_loc7 Details_loc8 EndText_loc1 EndText_loc2 EndText_loc3 EndText_loc4 EndText_loc5 EndText_loc6 EndText_loc7 EndText_loc8 ObjectiveText1_loc1 ObjectiveText1_loc2 ObjectiveText1_loc3 ObjectiveText1_loc4 ObjectiveText1_loc5 ObjectiveText1_loc6 ObjectiveText1_loc7 ObjectiveText1_loc8 ObjectiveText2_loc1 ObjectiveText2_loc2 ObjectiveText2_loc3 ObjectiveText2_loc4 ObjectiveText2_loc5 ObjectiveText2_loc6 ObjectiveText2_loc7 ObjectiveText2_loc8 ObjectiveText3_loc1 ObjectiveText3_loc2 ObjectiveText3_loc3 ObjectiveText3_loc4 ObjectiveText3_loc5 ObjectiveText3_loc6 ObjectiveText3_loc7 ObjectiveText3_loc8 ObjectiveText4_loc1 ObjectiveText4_loc2 ObjectiveText4_loc3 ObjectiveText4_loc4 ObjectiveText4_loc5 ObjectiveText4_loc6 ObjectiveText4_loc7 ObjectiveText4_loc8 Objectives_loc1 Objectives_loc2 Objectives_loc3 Objectives_loc4 Objectives_loc5 Objectives_loc6 Objectives_loc7 Objectives_loc8 OfferRewardText_loc1 OfferRewardText_loc2 OfferRewardText_loc3 OfferRewardText_loc4 OfferRewardText_loc5 OfferRewardText_loc6 OfferRewardText_loc7 OfferRewardText_loc8 RequestItemsText_loc1 RequestItemsText_loc2 RequestItemsText_loc3 RequestItemsText_loc4 RequestItemsText_loc5 RequestItemsText_loc6 RequestItemsText_loc7 RequestItemsText_loc8 Title_loc1 Title_loc2 Title_loc3 Title_loc4 Title_loc5 Title_loc6 Title_loc7 Title_loc8")
key("locales_quest", "entry")

# locales_questgiver_greeting
key("locales_questgiver_greeting", "Entry")
text("locales_questgiver_greeting", "Text_loc1 Text_loc2 Text_loc3 Text_loc4 Text_loc5 Text_loc6 Text_loc7 Text_loc8")

# locales_trainer_greeting
key("locales_trainer_greeting", "Entry")
text("locales_trainer_greeting", "Text_loc1 Text_loc2 Text_loc3 Text_loc4 Text_loc5 Text_loc6 Text_loc7 Text_loc8")

# mail_level_reward
converted("mail_level_reward", "raceMask", ("registry:mail_level_reward.race_mask",), REGISTRY)
same("mail_level_reward", "mailTemplateId senderEntry", ack={"reader": UNREAD_V})
key("mail_level_reward", "level")

# mail_loot_template
same("mail_loot_template", "groupid maxcount")
text("mail_loot_template", "comments")
key("mail_loot_template", "entry")
converted("mail_loot_template", "ChanceOrQuestChance", ("R-SIGN",), "negative chance = quest drop: split into abs(chance) + quest flag (R-SIGN); same unit (percent) in the 3 cores")
converted("mail_loot_template", "mincountOrRef", ("R-SIGN",), "negative = id of a reference_loot_template (R-SIGN: split into reference + count); reference ids are renumbered between expansions (-34045 -> -340452): the reference is versioned by its own key (D24)")
converted("mail_loot_template", "condition_id", ("R-COND",), "condition ids are per-expansion counters, re-allocated by content (R-COND, meta_id_remap)")
ref("mail_loot_template", "item", "item_template")

# mangos_string
text("mangos_string", "content_default content_loc1 content_loc2 content_loc3 content_loc4 content_loc5 content_loc6 content_loc7 content_loc8")
key("mangos_string", "entry")

# milling_loot_template
single("milling_loot_template", "ChanceOrQuestChance entry groupid item maxcount mincountOrRef", "w")
converted("milling_loot_template", "condition_id", ("R-COND",), "condition ids re-allocated by content (R-COND)")

# npc_gossip
key("npc_gossip", "npc_guid")
ref("npc_gossip", "textid", "npc_text")

# npc_spellclick_spells
converted("npc_spellclick_spells", "cast_flags", ("registry:npc_spellclick_spell.cast_flags",), REGISTRY)
converted("npc_spellclick_spells", "condition_id", ("R-COND",), COND, ack={"reader": UNREAD_V})
same("npc_spellclick_spells", "quest_start_active quest_end quest_start spell_id", ack={"reader": UNREAD_V})
key("npc_spellclick_spells", "npc_entry")

# npc_text
key("npc_text", "ID")
same("npc_text", "em0_0 em0_1 em0_2 em0_3 em0_4 em0_5 em1_0 em1_1 em1_2 em1_3 em1_4 em1_5 em2_0 em2_1 em2_2 em2_3 em2_4 em2_5 em3_0 em3_1 em3_2 em3_3 em3_4 em3_5 em4_0 em4_1 em4_2 em4_3 em4_4 em4_5 em5_0 em5_1 em5_2 em5_3 em5_4 em5_5 em6_0 em6_1 em6_2 em6_3 em6_4 em6_5 em7_0 em7_1 em7_2 em7_3 em7_4 em7_5 prob0 prob1 prob2 prob3 prob4 prob5 prob6 prob7", ack={"unknown": "SELECT * FROM npc_text read column after column with fields[cic++] (ObjectMgr::LoadGossipText): the same loop over 8 options x (text_0, text_1, lang, prob, 3 x (delay, emote)) in the 3 cores, read by hand"})
text("npc_text", "text0_0 text0_1 text1_0 text1_1 text2_0 text2_1 text3_0 text3_1 text4_0 text4_1 text5_0 text5_1 text6_0 text6_1 text7_0 text7_1")
same_enum("npc_text", "lang0 lang1 lang2 lang3 lang4 lang5 lang6 lang7", "Language", ack={"unknown": "SELECT * FROM npc_text read column after column with fields[cic++] (ObjectMgr::LoadGossipText): the same loop over 8 options x (text_0, text_1, lang, prob, 3 x (delay, emote)) in the 3 cores, read by hand"})

# npc_text_broadcast_text
ref("npc_text_broadcast_text", "BroadcastTextId0 BroadcastTextId1 BroadcastTextId2 BroadcastTextId3 BroadcastTextId4 BroadcastTextId5 BroadcastTextId6 BroadcastTextId7", "broadcast_text")
key("npc_text_broadcast_text", "Id")
same("npc_text_broadcast_text", "Prob0 Prob1 Prob2 Prob3 Prob4 Prob5 Prob6 Prob7")

# npc_trainer
same("npc_trainer", "ReqAbility1 ReqAbility2 ReqAbility3 reqlevel")
ref("npc_trainer", "spell", "spell")
key("npc_trainer", "entry")
converted("npc_trainer", "condition_id", ("R-COND",), COND)
same_enum("npc_trainer", "reqskill", "SkillType", ack={"enum-def": "rename only: 655 SKILL_PET_OWL (v/t) = SKILL_PET_BIRD_OF_PREY (w)"})
same("npc_trainer", "reqskillvalue")
revised("npc_trainer", "spellcost", "price in copper read the same way; retuned (450 -> 500, 9 -> 10) on 28 trainer spells (v -> w)")

# npc_trainer_template
same("npc_trainer_template", "ReqAbility1 ReqAbility2 ReqAbility3 reqlevel spellcost")
ref("npc_trainer_template", "spell", "spell")
key("npc_trainer_template", "entry")
converted("npc_trainer_template", "condition_id", ("R-COND",), COND)
same_enum("npc_trainer_template", "reqskill", "SkillType", ack={"enum-def": "rename only: 655 SKILL_PET_OWL (v/t) = SKILL_PET_BIRD_OF_PREY (w)"})
same("npc_trainer_template", "reqskillvalue")

# npc_vendor
text("npc_vendor", "comments")
ref("npc_vendor", "item", "item_template")
key("npc_vendor", "entry")
same("npc_vendor", "incrtime maxcount")
same("npc_vendor", "slot", ack={"unknown": "never selected: used only in ORDER BY slot (order of the list) by LoadVendors of the 3 cores"})
converted("npc_vendor", "condition_id", ("R-COND",), COND)
dbc("npc_vendor", "ExtendedCost", "ItemExtendedCost.dbc", changes="renumbered for the same item (460 -> 2354, 423 -> 2570 on 24 rows, t -> w)")

# npc_vendor_template
text("npc_vendor_template", "comments")
ref("npc_vendor_template", "item", "item_template")
key("npc_vendor_template", "entry")
same("npc_vendor_template", "incrtime maxcount")
same("npc_vendor_template", "slot", ack={"unknown": "never selected: used only in ORDER BY slot (order of the list) by LoadVendors of the 3 cores"})
converted("npc_vendor_template", "condition_id", ("R-COND",), COND)
dbc("npc_vendor_template", "ExtendedCost", "ItemExtendedCost.dbc", changes="renumbered for the same item (460 -> 2354, 423 -> 2570 on 24 rows, t -> w)")

# page_text
key("page_text", "entry")
ref("page_text", "next_page", "page_text")
text("page_text", "text")

# pet_autocast_spell_list
text("pet_autocast_spell_list", "Comments")
key("pet_autocast_spell_list", "CreatureEntry")
ref("pet_autocast_spell_list", "SpellId", "spell")
same("pet_autocast_spell_list", "TargetId")

# pet_levelstats
same("pet_levelstats", "agi armor hp inte mana spi sta str")
key("pet_levelstats", "creature_entry")
same("pet_levelstats", "level")

# pet_name_generation
same("pet_name_generation", "entry half")
key("pet_name_generation", "id")
text("pet_name_generation", "word")

# petcreateinfo_spell
ref("petcreateinfo_spell", "Spell1 Spell2 Spell3 Spell4", "spell")
key("petcreateinfo_spell", "entry")

# pickpocketing_loot_template
same("pickpocketing_loot_template", "groupid maxcount")
text("pickpocketing_loot_template", "comments")
key("pickpocketing_loot_template", "entry")
converted("pickpocketing_loot_template", "ChanceOrQuestChance", ("R-SIGN",), "negative chance = quest drop: split into abs(chance) + quest flag (R-SIGN); same unit (percent) in the 3 cores")
converted("pickpocketing_loot_template", "mincountOrRef", ("R-SIGN",), "negative = id of a reference_loot_template (R-SIGN: split into reference + count); reference ids are renumbered between expansions (-34045 -> -340452): the reference is versioned by its own key (D24)")
converted("pickpocketing_loot_template", "condition_id", ("R-COND",), "condition ids are per-expansion counters, re-allocated by content (R-COND, meta_id_remap)")
ref("pickpocketing_loot_template", "item", "item_template")

# player_classlevelstats
same("player_classlevelstats", "basehp basemana")
key("player_classlevelstats", "class")
same("player_classlevelstats", "level")

# player_levelstats
same("player_levelstats", "agi inte spi str")
key("player_levelstats", "race")
revised("player_levelstats", "sta", "stamina per level read the same way; Blizzard raised it about 4 % in 2.x (1850 / 2400 shared rows)")
same("player_levelstats", "class level")

# player_xp_for_level
key("player_xp_for_level", "lvl")
same("player_xp_for_level", "xp_for_next_level")

# playercreateinfo
same("playercreateinfo", "orientation position_x position_y position_z")
key("playercreateinfo", "race")
dbc("playercreateinfo", "map", "Map.dbc")
dbc("playercreateinfo", "zone", "AreaTable.dbc")
same_enum("playercreateinfo", "class", "Classes")

# playercreateinfo_action
same("playercreateinfo_action", "action")
key("playercreateinfo_action", "race")
same("playercreateinfo_action", "button")
same_enum("playercreateinfo_action", "class", "Classes")
same("playercreateinfo_action", "type")

# playercreateinfo_skills
converted("playercreateinfo_skills", "classMask", ("registry:player_create_skill.class_mask",), REGISTRY)
text("playercreateinfo_skills", "note")
converted("playercreateinfo_skills", "raceMask", ("registry:player_create_skill.race_mask",), REGISTRY)
same("playercreateinfo_skills", "step")
same_enum("playercreateinfo_skills", "skill", "SkillType", ack={"enum-def": "rename only: 655 SKILL_PET_OWL (v/t) = SKILL_PET_BIRD_OF_PREY (w)"})

# playercreateinfo_spell
text("playercreateinfo_spell", "Note")
ref("playercreateinfo_spell", "Spell", "spell")
key("playercreateinfo_spell", "race")
same_enum("playercreateinfo_spell", "class", "Classes")

# points_of_interest
same("points_of_interest", "data")
key("points_of_interest", "entry")
converted("points_of_interest", "flags", ("registry:point_of_interest_version.flags",), REGISTRY, ack={"semantic.bits": REV + "client POI flags (client_only, Q9) rewritten on 6 POIs (t -> w)"})
text("points_of_interest", "icon_name")
same("points_of_interest", "x y", ack={"factor": "grid / cell computations on world coordinates (/ GRID_SIZE, * 100...), not a unit"})
converted("points_of_interest", "icon", ("R-POI-ICON",), "enum Poi_Icon: 3.x inserts ICON_POI_BLANK at 0, so icons 0..14 of v/t are 1..15 in w and 15 (BLANK) is 0; the DBs follow (6 red flag v/t <-> 7 w on every shared POI). One numbering in cmdb, the 3.3.5a one: R-POI-ICON (k -> k + 1 for k < 15, 15 -> 0, 16+ unchanged), bijective", enum="Poi_Icon")

# prospecting_loot_template
same("prospecting_loot_template", "groupid maxcount")
text("prospecting_loot_template", "comments")
key("prospecting_loot_template", "entry")
converted("prospecting_loot_template", "ChanceOrQuestChance", ("R-SIGN",), "negative chance = quest drop: split into abs(chance) + quest flag (R-SIGN); same unit (percent) in the 3 cores")
converted("prospecting_loot_template", "mincountOrRef", ("R-SIGN",), "negative = id of a reference_loot_template (R-SIGN: split into reference + count); reference ids are renumbered between expansions (-34045 -> -340452): the reference is versioned by its own key (D24)")
converted("prospecting_loot_template", "condition_id", ("R-COND",), "condition ids are per-expansion counters, re-allocated by content (R-COND, meta_id_remap)")
ref("prospecting_loot_template", "item", "item_template")

# quest_poi
dbc("quest_poi", "mapId", "Map.dbc", ack={"reader": UNREAD_V})
dbc("quest_poi", "mapAreaId", "WorldMapArea.dbc", ack={"reader": UNREAD_V})
same("quest_poi", "floorId objIndex unk3 unk4 poiId", ack={"reader": UNREAD_V})
key("quest_poi", "questId")

# quest_poi_points
same("quest_poi_points", "poiId x y", ack={"reader": UNREAD_V})
key("quest_poi_points", "questId")

# quest_template
single("quest_template", "BonusTalents CompletedText PlayersSlain ReqItemCount5 ReqItemCount6 ReqItemId5 ReqItemId6 RewHonorAddition RewHonorMultiplier RewRepValueId1 RewRepValueId2 RewRepValueId3 RewRepValueId4 RewRepValueId5 RewXPId", "w")
single("quest_template", "RewHonorableKills", "t")
ref("quest_template", "BreadcrumbForQuestId NextQuestInChain", "quest_template")
ref("quest_template", "ReqCreatureOrGOId1 ReqCreatureOrGOId2 ReqCreatureOrGOId3 ReqCreatureOrGOId4", "creature_template")
ref("quest_template", "ReqSourceId1 ReqSourceId2 ReqSourceId3 ReqSourceId4 RewChoiceItemId1 RewChoiceItemId2 RewChoiceItemId3 RewChoiceItemId4 RewChoiceItemId5 RewChoiceItemId6 RewItemId1 RewItemId2 RewItemId3 RewItemId4 SrcItemId", "item_template")
ref("quest_template", "RequiredCondition", "conditions")
text("quest_template", "Details EndText ObjectiveText1 ObjectiveText2 ObjectiveText3 ObjectiveText4 Objectives OfferRewardText RequestItemsText Title")
same("quest_template", "ExclusiveGroup LimitTime Method MinLevel NextQuestId PointOpt PointX PointY PrevQuestId RepObjectiveValue ReqCreatureOrGOCount1 ReqCreatureOrGOCount2 ReqCreatureOrGOCount3 ReqCreatureOrGOCount4 ReqItemCount1 ReqItemCount2 ReqItemCount3 ReqItemCount4 ReqSourceCount1 ReqSourceCount2 ReqSourceCount3 ReqSourceCount4 ReqSpellCast1 ReqSpellCast2 ReqSpellCast3 ReqSpellCast4 RequiredMaxRepValue RequiredMinRepValue RewChoiceItemCount1 RewChoiceItemCount2 RewChoiceItemCount3 RewChoiceItemCount4 RewChoiceItemCount5 RewChoiceItemCount6 RewItemCount1 RewItemCount2 RewItemCount3 RewItemCount4 RewMailDelaySecs RewMailTemplateId RewMaxRepValue1 RewMaxRepValue2 RewMaxRepValue3 RewMaxRepValue4 RewOrReqMoney RewSpell RewSpellCast SrcItemCount SrcSpell SuggestedPlayers")
converted("quest_template", "QuestFlags", ("registry:quest_template.quest_flags",), REGISTRY)
converted("quest_template", "RequiredClasses", ("registry:quest_template.class_mask",), REGISTRY)
converted("quest_template", "RequiredRaces", ("registry:quest_template.race_mask",), REGISTRY)
converted("quest_template", "SpecialFlags", ("registry:quest_template.quest_special_flags",), REGISTRY)
key("quest_template", "entry")
dbc("quest_template", "PointMapId", "Map.dbc")
dbc("quest_template", "RepObjectiveFaction RequiredMaxRepFaction RequiredMinRepFaction RewRepFaction3 RewRepFaction4 RewRepFaction5", "Faction.dbc")
dbc("quest_template", "RewRepFaction1 RewRepFaction2", "Faction.dbc", changes="content: factions 87 and 21 swapped between slots 1 and 2 on 57 quests (v/t -> w)")
dbc("quest_template", "CharTitleId", "CharTitles.dbc")
dbc("quest_template", "CompleteEmote DetailsEmote1 DetailsEmote2 DetailsEmote3 DetailsEmote4 IncompleteEmote OfferRewardEmote1 OfferRewardEmote2 OfferRewardEmote3 OfferRewardEmote4", "Emotes.dbc")
same("quest_template", "CompleteEmoteDelay DetailsEmoteDelay1 DetailsEmoteDelay2 DetailsEmoteDelay3 DetailsEmoteDelay4 IncompleteEmoteDelay OfferRewardEmoteDelay1 OfferRewardEmoteDelay2 OfferRewardEmoteDelay3 OfferRewardEmoteDelay4 RequiredSkillValue")
same_enum("quest_template", "RequiredSkill", "SkillType", ack={"enum-def": "rename only: 655 SKILL_PET_OWL (v/t) = SKILL_PET_BIRD_OF_PREY (w)"})
same_enum("quest_template", "Type", "QuestTypes")
dbc("quest_template", "ZoneOrSort", "AreaTable.dbc (> 0) or QuestSort.dbc (< 0)")
revised("quest_template", "MaxLevel", "maximum level read the same way; the WotLK DB lifts the cap (39 / 49 / 59 / 69 -> 255) on ~66 quests: content")
revised("quest_template", "RewMaxRepValue5", "reputation cap read the same way; 8999 -> 42999 on 14 quests (t -> w): content")
revised("quest_template", "RewMoneyMaxLevel", "money given at max level instead of XP: scales with the max level of the expansion (60 / 70 / 80), same unit (copper)")
same("quest_template", "QuestLevel", ack={"type": "read as uint32 by v, int32 by t/w: -1 (= level of the player) appears on 1 quest in v, read as 4294967295 by the 1.12 core"})
ref("quest_template", "ReqItemId1 ReqItemId2 ReqItemId3 ReqItemId4", "item_template", ack={"reader": "v/t read ReqItemId[i] through questRecord[base + i] in a loop the parser follows only for w (checked by hand: same columns, GetUInt32)"})
converted("quest_template", "RewRepValue1 RewRepValue2", ("R-REP-X100",), "reputation reward in points in v/t (CalculateReputationGain(..., RewRepValue[i], ...)) but in 1/100 point in w (RewRepValue[i] / 100, raw value sent to the client as override); the DBs follow (1000 t <-> 100000 w). One unit in cmdb, the w hundredth of a point: R-REP-X100 (v/t x 100, exact, fits INT)", ack={"converted.map": "wotlk-db data, kept exactly: on 170 quests shared with t (71 with v) WotLK holds the 2.4.3 value in points (quest 32: RewRepValue1 350 with RewRepValueId1 6 = 350 in QuestFactionReward.dbc), which its own core divides by 100 (RewRepValue has precedence over RewRepValueId, Player.cpp): 3 points in game. A source bug (to correct by an update), not a unit change: 39 other t+w quests agree after x 100", "converted.scale": "wotlk-db data, kept exactly: on 170 quests shared with t (71 with v) WotLK holds the 2.4.3 value in points (quest 32: RewRepValue1 350 with RewRepValueId1 6 = 350 in QuestFactionReward.dbc), which its own core divides by 100 (RewRepValue has precedence over RewRepValueId, Player.cpp): 3 points in game. A source bug (to correct by an update), not a unit change: 39 other t+w quests agree after x 100"})
converted("quest_template", "RewRepValue3 RewRepValue4 RewRepValue5", ("R-REP-X100",), "reputation reward in points in v/t (CalculateReputationGain(..., RewRepValue[i], ...)) but in 1/100 point in w (RewRepValue[i] / 100, raw value sent to the client as override); the DBs follow (1000 t <-> 100000 w). One unit in cmdb, the w hundredth of a point: R-REP-X100 (v/t x 100, exact, fits INT)")

# questgiver_greeting
key("questgiver_greeting", "Entry")
text("questgiver_greeting", "Text")
dbc("questgiver_greeting", "EmoteId", "Emotes.dbc")
same("questgiver_greeting", "EmoteDelay")

# reference_loot_template
same("reference_loot_template", "groupid maxcount")
text("reference_loot_template", "comments")
key("reference_loot_template", "entry")
converted("reference_loot_template", "ChanceOrQuestChance", ("R-SIGN",), "negative chance = quest drop: split into abs(chance) + quest flag (R-SIGN); same unit (percent) in the 3 cores")
converted("reference_loot_template", "mincountOrRef", ("R-SIGN",), "negative = id of a reference_loot_template (R-SIGN: split into reference + count); reference ids are renumbered between expansions (-34045 -> -340452): the reference is versioned by its own key (D24)")
converted("reference_loot_template", "condition_id", ("R-COND",), "condition ids are per-expansion counters, re-allocated by content (R-COND, meta_id_remap)")
ref("reference_loot_template", "item", "item_template")

# reference_loot_template_names
key("reference_loot_template_names", "entry")
text("reference_loot_template_names", "name")

# reputation_reward_rate
same("reputation_reward_rate", "creature_rate quest_rate spell_rate")
key("reputation_reward_rate", "faction")

# reputation_spillover_template
key("reputation_spillover_template", "faction")
same("reputation_spillover_template", "rate_1 rate_2 rate_3 rate_4")
dbc("reputation_spillover_template", "faction1 faction2 faction3 faction4", "Faction.dbc")
same_enum("reputation_spillover_template", "rank_1 rank_2 rank_3 rank_4", "ReputationRank")

# reserved_name
text("reserved_name", "name")

# skill_discovery_template
same("skill_discovery_template", "chance reqSkillValue", ack={"reader": UNREAD_V})
key("skill_discovery_template", "spellId")
ref("skill_discovery_template", "reqSpell", "spell", ack={"reader": UNREAD_V})

# skill_extra_item_template
same("skill_extra_item_template", "additionalCreateChance additionalMaxNum requiredSpecialization", ack={"reader": UNREAD_V})
key("skill_extra_item_template", "spellId")

# skill_fishing_base_level
key("skill_fishing_base_level", "entry")
same("skill_fishing_base_level", "skill")

# skinning_loot_template
same("skinning_loot_template", "groupid maxcount")
text("skinning_loot_template", "comments")
key("skinning_loot_template", "entry")
converted("skinning_loot_template", "ChanceOrQuestChance", ("R-SIGN",), "negative chance = quest drop: split into abs(chance) + quest flag (R-SIGN); same unit (percent) in the 3 cores")
converted("skinning_loot_template", "mincountOrRef", ("R-SIGN",), "negative = id of a reference_loot_template (R-SIGN: split into reference + count); reference ids are renumbered between expansions (-34045 -> -340452): the reference is versioned by its own key (D24)")
converted("skinning_loot_template", "condition_id", ("R-COND",), "condition ids are per-expansion counters, re-allocated by content (R-COND, meta_id_remap)")
ref("skinning_loot_template", "item", "item_template")

# spawn_group
converted("spawn_group", "Flags", ("registry:spawn_group_version.flags",), REGISTRY)
key("spawn_group", "Id")
same("spawn_group", "MaxCount RespawnOverrideMax RespawnOverrideMin")
converted("spawn_group", "WorldState", ("R-COND",), COND + "; a condition id despite its name "
          "(SpawnGroup::IsWorldstateConditionSatisfied: IsConditionSatisfied(m_entry.WorldStateCondition))")
text("spawn_group", "Name")
ref("spawn_group", "StringId", "string_id")
ref("spawn_group", "WorldStateExpression", "worldstate_expression")
same_enum("spawn_group", "Type", "SpawnGroupType")

# spawn_group_entry
same("spawn_group_entry", "Chance MaxCount MinCount")
key("spawn_group_entry", "Id")
same("spawn_group_entry", "Entry")

# spawn_group_formation
text("spawn_group_formation", "Comment")
same("spawn_group_formation", "FormationOptions FormationSpread")
key("spawn_group_formation", "Id")
same_enum("spawn_group_formation", "FormationType", "SpawnGroupFormationType")

# spawn_group_linked_group
key("spawn_group_linked_group", "Id")
ref("spawn_group_linked_group", "LinkedId", "spawn_group")

# spawn_group_spawn
same("spawn_group_spawn", "Chance SlotId")
key("spawn_group_spawn", "Id")
same("spawn_group_spawn", "Guid")

# spawn_group_squad
same("spawn_group_squad", "Entry")
key("spawn_group_squad", "Id")
same("spawn_group_squad", "Guid SquadId")

# spell_area
ref("spell_area", "quest_end quest_start", "quest_template")
same("spell_area", "autocast")
converted("spell_area", "racemask", ("registry:spell_area.race_mask",), REGISTRY)
key("spell_area", "spell")
converted("spell_area", "condition_id", ("R-COND",), COND)
dbc("spell_area", "area", "AreaTable.dbc")
ref("spell_area", "aura_spell", "spell")
same("spell_area", "gender quest_start_active")

# spell_chain
ref("spell_chain", "prev_spell req_spell", "spell")
key("spell_chain", "spell_id")
same("spell_chain", "rank")
ref("spell_chain", "first_spell", "spell", ack={"enum-def": "noise: generic name", "store": "noise: the parser follows a generic local name"})

# spell_cone
same("spell_cone", "ConeDegrees")

# spell_elixir
converted("spell_elixir", "mask", ("registry:spell.elixir_mask",), REGISTRY)

# spell_facing
converted("spell_facing", "facingcasterflag", ("registry:spell.facing_caster_flags",), REGISTRY)

# spell_group
key("spell_group", "Id")
text("spell_group", "Name")
same("spell_group", "Rule")

# spell_group_spell
key("spell_group_spell", "Id")
ref("spell_group_spell", "SpellId", "spell")

# spell_learn_spell
same("spell_learn_spell", "Active")
ref("spell_learn_spell", "SpellID", "spell")
key("spell_learn_spell", "entry")

# spell_loot_template
same("spell_loot_template", "groupid maxcount")
key("spell_loot_template", "entry")
converted("spell_loot_template", "ChanceOrQuestChance", ("R-SIGN",), "negative chance = quest drop: split into abs(chance) + quest flag (R-SIGN); same unit (percent) in the 3 cores")
converted("spell_loot_template", "mincountOrRef", ("R-SIGN",), "negative = id of a reference_loot_template (R-SIGN: split into reference + count); reference ids are renumbered between expansions (-34045 -> -340452): the reference is versioned by its own key (D24)")
converted("spell_loot_template", "condition_id", ("R-COND",), "condition ids are per-expansion counters, re-allocated by content (R-COND, meta_id_remap)")
ref("spell_loot_template", "item", "item_template")

# spell_pet_auras
ref("spell_pet_auras", "aura", "spell")
single("spell_pet_auras", "effectId", "w")
key("spell_pet_auras", "spell")
ref("spell_pet_auras", "pet", "creature_template")

# spell_proc_event
same("spell_proc_event", "Cooldown CustomChance ppmRate")
converted("spell_proc_event", "SchoolMask", ("registry:spell_proc.school_mask",), REGISTRY)
single("spell_proc_event", "SpellFamilyMaskC0 SpellFamilyMaskC1 SpellFamilyMaskC2", "w")   # word 2 (bits 64-95): WotLK only
key("spell_proc_event", "entry")
converted("spell_proc_event", "procEx", ("registry:spell_proc.proc_ex",), REGISTRY)
converted("spell_proc_event", "procFlags", ("registry:spell_proc.proc_flags",), REGISTRY)
dbc("spell_proc_event", "SpellFamilyMask0 SpellFamilyMask1 SpellFamilyMask2 SpellFamilyMaskA0 SpellFamilyMaskA1 SpellFamilyMaskA2 SpellFamilyMaskB0 SpellFamilyMaskB1 SpellFamilyMaskB2", "the spell family masks of the expansion (w: word A / B / C of effect 0 / 1 / 2)")
same_enum("spell_proc_event", "SpellFamilyName", "SpellFamily", ack={"enum-def": "rename only: 17 SPELLFAMILY_UNK3 = SPELLFAMILY_PET"})

# spell_proc_item_enchant
key("spell_proc_item_enchant", "entry")
same("spell_proc_item_enchant", "ppmRate")

# spell_script_target
key("spell_script_target", "entry")
same("spell_script_target", "inverseEffectMask")
same("spell_script_target", "type targetEntry")

# spell_target_position
key("spell_target_position", "id")
same("spell_target_position", "target_orientation target_position_x target_position_y target_position_z")
dbc("spell_target_position", "target_map", "Map.dbc")

# spell_template
converted("spell_template", "Attributes", ("registry:spell.attributes",), REGISTRY)
converted("spell_template", "AttributesEx", ("registry:spell.attributes_ex_1",), REGISTRY, ack={"semantic.bits": REV + "use_all_mana on 5 / 6 / 2 spells (Spell.dbc of each client)"})
converted("spell_template", "AttributesEx2", ("registry:spell.attributes_ex_2",), REGISTRY)
converted("spell_template", "AttributesEx3", ("registry:spell.attributes_ex_3",), REGISTRY, ack={"semantic.bits": REV + "bits 21 / 25 / 27 removed by Blizzard from 5 to 17 spells (Spell.dbc of each client)"})
converted("spell_template", "AttributesEx4", ("registry:spell.attributes_ex_4",), REGISTRY)
converted("spell_template", "AttributesEx5", ("registry:spell.attributes_ex_5",), REGISTRY)
converted("spell_template", "AttributesEx6", ("registry:spell.attributes_ex_6",), REGISTRY)
converted("spell_template", "AttributesEx7", ("registry:spell.attributes_ex_7",), REGISTRY)
converted("spell_template", "AttributesServerside", ("registry:spell.attributes_server",), REGISTRY)
converted("spell_template", "AuraInterruptFlags", ("registry:spell.aura_interrupt_flags",), REGISTRY)
same("spell_template", "EffectItemType1 EffectItemType2 EffectItemType3", ack={"type": "v/t load a uint64, w a uint32: the item created (SPELL_EFFECT_CREATE_ITEM, channel death item 6265...) in the 3 cores; v/t also fall back on it as the 64-bit ClassFamilyMask of a modifier aura without spell_affect row (SpellMgr::GetSpellAffectMask), a role w moved to EffectSpellClassMask1..3 (spell_effect.spell_class_mask_*), so w never reads it there. Stored raw in a BIGINT (639 t values >= 2^32; w max 2416967680 < 2^32), each core reading the value of its own expansion: on the t+w rows sharing a non-zero value outside CREATE_ITEM (242) the w core does not read it"})
same("spell_template", "BaseLevel EffectAmplitude1 EffectAmplitude2 EffectAmplitude3 EffectBaseDice1 EffectBaseDice2 EffectBaseDice3 EffectBasePoints1 EffectBasePoints2 EffectBasePoints3 EffectBonusCoefficient1 EffectBonusCoefficient2 EffectBonusCoefficient3 EffectBonusCoefficientFromAP1 EffectBonusCoefficientFromAP2 EffectBonusCoefficientFromAP3 EffectDieSides1 EffectDieSides2 EffectDieSides3 EffectMultipleValue1 EffectMultipleValue2 EffectMultipleValue3 EffectPointsPerComboPoint1 EffectPointsPerComboPoint2 EffectPointsPerComboPoint3 EffectRealPointsPerLevel1 EffectRealPointsPerLevel2 EffectRealPointsPerLevel3 ManaCostPerlevel ManaPerSecond MaxAffectedTargets MaxTargetLevel ProcChance ProcCharges ReagentCount1 ReagentCount2 ReagentCount3 ReagentCount4 ReagentCount5 ReagentCount6 ReagentCount7 ReagentCount8 RecoveryTime SpellPriority StackAmount StartRecoveryTime")
same_enum("spell_template", "EffectMiscServerside1 EffectMiscServerside2 EffectMiscServerside3", "SpellEffectBasePointsAffect")
same("spell_template", "SpellLevel", ack={"store": "t/w also index gtNPCManaCostScaler by spell level (NPC mana cost scaling): same level"})
single("spell_template", "CasterAuraSpell EffectSpellClassMask1_1 EffectSpellClassMask1_2 EffectSpellClassMask1_3 EffectSpellClassMask2_1 EffectSpellClassMask2_2 EffectSpellClassMask2_3 EffectSpellClassMask3_1 EffectSpellClassMask3_2 EffectSpellClassMask3_3 ExcludeCasterAuraSpell ExcludeTargetAuraSpell RuneCostID SpellDifficultyId SpellFamilyFlags2 SpellVisual2 TargetAuraSpell", "w")
converted("spell_template", "ChannelInterruptFlags", ("registry:spell.channel_interrupt_flags",), REGISTRY)
converted("spell_template", "FacingCasterFlags", ("registry:spell.facing_caster_flags",), REGISTRY)
converted("spell_template", "InterruptFlags", ("registry:spell.interrupt_flags",), REGISTRY)
converted("spell_template", "ProcFlags", ("registry:spell.proc_flags",), REGISTRY, ack={"semantic.bits": REV + "Spell.dbc proc masks rewritten by Blizzard on 5 to 21 spells"})
text("spell_template", "Rank1 SpellName")
converted("spell_template", "School SchoolMask", ("registry:spell.school_mask",), REGISTRY)
converted("spell_template", "Stances", ("registry:spell.stances",), REGISTRY)
converted("spell_template", "StancesNot", ("registry:spell.stances_not",), REGISTRY)
converted("spell_template", "TargetCreatureType", ("registry:spell.target_creature_type",), REGISTRY)
converted("spell_template", "Targets", ("registry:spell.targets",), REGISTRY)
dbc("spell_template", "AreaId", "AreaTable.dbc (v/t) / AreaGroup.dbc (w)", changes="another client table in w (DDL note: AreaGroup id in w)", ack={"type": "uint32 (v/t) / int32 (w)"})
enum("spell_template", "CasterAuraState CasterAuraStateNot TargetAuraState TargetAuraStateNot", "AuraState", changes="17..19: FORBEARANCE / WEAKENED_SOUL / HYPOTHERMIA (t) = ENRAGE / BLEEDING / UNKNOWN19 (w)")
dbc("spell_template", "CastingTimeIndex", "SpellCastTimes.dbc")
dbc("spell_template", "DurationIndex", "SpellDuration.dbc")
dbc("spell_template", "RangeIndex", "SpellRange.dbc")
dbc("spell_template", "EffectRadiusIndex1 EffectRadiusIndex2 EffectRadiusIndex3", "SpellRadius.dbc")
dbc("spell_template", "Category StartRecoveryCategory", "SpellCategory.dbc")
revised("spell_template", "CategoryRecoveryTime", "cooldown in ms read the same way; 24 h -> 20 h on 9 spells (v -> t/w)")
same_enum("spell_template", "Dispel", "DispelType")
same_enum("spell_template", "DmgClass", "SpellDmgClass")
same_enum("spell_template", "PreventionType", "SpellPreventionType")
same_enum("spell_template", "PowerType", "Powers")
enum("spell_template", "Effect1 Effect2 Effect3", "SpellEffects", changes="ids retired or reused per expansion (41 / 42 / 73 summon effects of 1.12 merged into 28 SUMMON + SummonProperties in 2.x...)")
enum("spell_template", "EffectApplyAuraName1 EffectApplyAuraName2 EffectApplyAuraName3", "AuraType", changes="ids renamed or reused per expansion (e.g. 48, 132 -> 137 on 19 spells)")
enum("spell_template", "EffectImplicitTargetA1 EffectImplicitTargetA2 EffectImplicitTargetA3 EffectImplicitTargetB1 EffectImplicitTargetB2 EffectImplicitTargetB3", "SpellTarget", changes="targets added per expansion (64.. in 2.x, ..110 in 3.x)")
enum("spell_template", "EffectMechanic1 EffectMechanic2 EffectMechanic3 Mechanic", "Mechanics", changes="6 FUMBLE -> GRIP, 22 PERSUADE -> INFECTED in 3.0 (D31 Q6)")
dbc("spell_template", "EffectMiscValue1 EffectMiscValue2 EffectMiscValue3 EffectMiscValueB1 EffectMiscValueB2 EffectMiscValueB3", "the enum or client table named by Effect / EffectApplyAuraName of the expansion", poly="Effect / EffectApplyAuraName")
same_enum("spell_template", "EquippedItemClass", "ItemClass")
revised("spell_template", "EquippedItemSubClassMask", "mask of subclasses of EquippedItemClass (compared only when a class is required), read the same way; Spell.dbc masks rewritten by Blizzard: exotic weapon subclasses 11 / 12 dropped from ~20 spells after 1.12")
same("spell_template", "EquippedItemInventoryTypeMask")
same_enum("spell_template", "SpellFamilyName", "SpellFamily", ack={"enum-def": "rename only: 17 SPELLFAMILY_UNK3 (v/t) = SPELLFAMILY_PET (w)"})
dbc("spell_template", "SpellFamilyFlags", "the spell family masks of the expansion (Blizzard reassigns family bits per patch)")
dbc("spell_template", "SpellIconID", "SpellIcon.dbc")
dbc("spell_template", "SpellVisual", "SpellVisual.dbc")
dbc("spell_template", "RequiresSpellFocus", "SpellFocusObject.dbc")
ref("spell_template", "Totem1 Totem2", "item_template")
dbc("spell_template", "TotemCategory1 TotemCategory2", "TotemCategory.dbc", changes="TotemCategory ids renumbered in 3.x for the same tool (13 -> 162 on 500 spells, t -> w)")
ref("spell_template", "Reagent1 Reagent2 Reagent3 Reagent4 Reagent5 Reagent6 Reagent7 Reagent8", "item_template")
ref("spell_template", "EffectTriggerSpell1 EffectTriggerSpell2 EffectTriggerSpell3", "spell", ack={"store": "v/t also look the triggered spell up in sSkillLineAbilityStore (learn-spell effects): same spell id"})
revised("spell_template", "ManaCostPercentage", "percent of base mana read the same way; retuned by Blizzard (85 -> 68, 8 -> 6)", ack={"factor": "percentage applied as x / 100 by t/w, written ManaCostPercentage * base / 100 in v (the parser sees the factor on one side only)"})
same("spell_template", "DmgMultiplier1 DmgMultiplier2 DmgMultiplier3", ack={"factor": "same float multiplier (0.2..10 in the 3 DBs); / 100 is a percentage computed by a w script, not a unit"})
same("spell_template", "EffectChainTarget1 EffectChainTarget2 EffectChainTarget3")
same("spell_template", "ManaCost", ack={"factor": "level scaling formulas (x 30 / 35 / 40) of the cores, not a unit"})
same("spell_template", "MaxLevel")
same("spell_template", "Speed", ack={"factor": "w turns speed into a delay (x 1000.0f) in its own code: same unit (yards / s)"})
key("spell_template", "Id")

# spell_threat
same("spell_threat", "Threat ap_bonus inverseEffectMask multiplier")

# string_id
key("string_id", "Id")
text("string_id", "Name")

# taxi_shortcuts
text("taxi_shortcuts", "comments")
same("taxi_shortcuts", "landing takeoff")
key("taxi_shortcuts", "pathid")

# trainer_greeting
key("trainer_greeting", "Entry")
text("trainer_greeting", "Text")

# transports
key("transports", "entry")
text("transports", "name")
same("transports", "period")

# vehicle_accessory
single("vehicle_accessory", "RideSpellId", "w")
text("vehicle_accessory", "comment")
same("vehicle_accessory", "seat accessory_entry", ack={"reader": UNREAD_V})
key("vehicle_accessory", "vehicle_entry", ack={"reader": UNREAD_V})

# vehicle_seat_addon
single("vehicle_seat_addon", "ExitParamO ExitParamValue ExitParamX ExitParamY ExitParamZ SeatEntry SeatOrientation", "w")

# warden_scans
text("warden_scans", "comment data result str")
converted("warden_scans", "flags", ("registry:warden_scan.flags",), REGISTRY, ack={"semantic.bits": "the build bits name client builds of one expansion (1.12.2 / 1.12.3 only exist in v): a 1.12 scan of builds 5875+6005+6141 is a 2.4.3 scan of build 8606 in t, by construction"})
dbc("warden_scans", "id", "the scan list of the expansion: a per-expansion counter (rows aligned by content, cmdb key (id, expansion_mask))")
same("warden_scans", "type")
same("warden_scans", "address length")

# world_safe_locs
key("world_safe_locs", "id")
text("world_safe_locs", "name")
same("world_safe_locs", "o x y z")
dbc("world_safe_locs", "map", "Map.dbc")

# worldstate_expression
text("worldstate_expression", "Expression")
key("worldstate_expression", "Id")

# worldstate_name
key("worldstate_name", "Id")
text("worldstate_name", "Name")


# ---- restored by the capability check (D34, 16/12): columns and tables the cores of the snapshot read
same("spell_template", "ManaPerSecondPerLevel EffectDicePerLevel1 EffectDicePerLevel2 EffectDicePerLevel3")
# faction_store: Faction.dbc of 2.4.3, read by the tbc core from the world DB (single expansion)
single("faction_store", "Entry ReputationListID BaseRepRaceMask1 BaseRepRaceMask2 BaseRepRaceMask3 BaseRepRaceMask4 "
       "BaseRepClassMask1 BaseRepClassMask2 BaseRepClassMask3 BaseRepClassMask4 BaseRepValue1 BaseRepValue2 BaseRepValue3 "
       "BaseRepValue4 ReputationFlags1 ReputationFlags2 ReputationFlags3 ReputationFlags4 Team SpilloverRateIn "
       "SpilloverRateOut SpilloverMaxRankIn SpilloverRank_unk FactionName1 FactionName2 FactionName3 FactionName4 "
       "FactionName5 FactionName6 FactionName7 FactionName8 FactionName9", "t")
# area_group_template: AreaGroup.dbc read by the wotlk core from the world DB
single("area_group_template", "Id AreaId1 AreaId2 AreaId3 AreaId4 AreaId5 AreaId6 NextGroup", "w")
# creature_equip_template_raw: deprecated 2.4.3 equipment format still read by its core
single("creature_equip_template_raw", "equipmodel1 equipmodel2 equipmodel3 equipinfo1 equipinfo2 equipinfo3 "
       "equipslot1 equipslot2 equipslot3", "t")
# empty tables the cores read (capability kept)
key("playercreateinfo_item", "race class itemid")
same("playercreateinfo_item", "amount")
key("spell_affect", "entry effectId")
same("spell_affect", "SpellFamilyMask")
key("spam_records", "id")
text("spam_records", "record")
