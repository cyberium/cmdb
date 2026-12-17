"""Capability claims on flag fields (D34), checked by section [3] of tools/capability_check.py.

READ_WIDTH: legacy fields whose value a core reads (or uses) on fewer bits than its MySQL type: bits outside
            `mask` can never be read nor sent, so they need no registry line.
NEUTRALIZED: named bits (derived / reserved) that a core clears, refuses or forces itself when it loads the field: a
            value holding them behaves exactly as the value without them, so they need not be stored.
Each claim carries pinned C++ lines of the snapshot cores (schema.capability.Pin), re-read at every run.

The two non-injective rules of the registry carry their proof here as well (tests/test_flags.py checks that every
domain using them has an entry, that the pins still hold, and that R-FLAG-NOOP never touches a field reaching the
client):

FLAG_NOOP_PROOF  (R-FLAG-NOOP) the deprecated_noop bits left in the registry: server-only fields only, and no code
                 of the snapshot cores reads them (every reader of the field tests other, named bits).
MASK_ALL_PROOF   (R-MASK-ALL) the D20 canonical forms of race / class masks (Domain.full_null / empty_null): the NULL
                 written instead of the legacy value behaves exactly as that value, for the server and the client.
"""
from __future__ import annotations

from dataclasses import dataclass

from .capability import Pin as P  # noqa: F401


@dataclass(frozen=True)
class Claim:
    mask: int            # READ_WIDTH: legacy bits the core can read; NEUTRALIZED: legacy bits the core clears / forces
    proof: str
    pins: tuple = ()


@dataclass(frozen=True)
class Proof:
    text: str
    pins: tuple = ()


def _pins(spec: dict[str, tuple[tuple[str, int, str], ...]]) -> tuple:
    return tuple(P(e, path, line, text) for e, rows in spec.items() for path, line, text in rows)


# (domain, exp, legacy field) -> Claim
READ_WIDTH: dict[tuple[str, str, str], Claim] = {}
NEUTRALIZED: dict[tuple[str, str, str], Claim] = {}

# --- spawn templates: UnitFlags is a BIGINT, read as int64, compared to -1 (inherit), then truncated to uint32 ----------
_SPAWN_UNIT = {
    "v": (("Globals/ObjectMgr.cpp", 1799, "int64 unitFlags     = int64(fields[2].GetUInt64());"),
          ("Entities/Creature.h", 280, "int64 unitFlags;"),
          ("Entities/Creature.cpp", 561, "if (data && data->spawnTemplate->unitFlags != -1)"),
          ("Entities/Creature.cpp", 562, "unitFlags = uint32(data->spawnTemplate->unitFlags);"),
          ("Entities/Object.cpp", 2109, "if (templateData->unitFlags != -1)"),
          ("Entities/Object.cpp", 2110, "creature->SetUInt32Value(UNIT_FIELD_FLAGS, uint32(templateData->unitFlags));")),
    "t": (("Globals/ObjectMgr.cpp", 2112, "int64 unitFlags     = int64(fields[2].GetUInt64());"),
          ("Entities/Creature.h", 293, "int64 unitFlags;"),
          ("Entities/Creature.cpp", 579, "if (data && data->spawnTemplate->unitFlags != -1)"),
          ("Entities/Creature.cpp", 580, "unitFlags = uint32(data->spawnTemplate->unitFlags);"),
          ("Entities/Object.cpp", 2159, "if (templateData->unitFlags != -1)"),
          ("Entities/Object.cpp", 2160, "creature->SetUInt32Value(UNIT_FIELD_FLAGS, uint32(templateData->unitFlags));")),
    "w": (("Globals/ObjectMgr.cpp", 2210, "int64 unitFlags     = int64(fields[2].GetUInt64());"),
          ("Entities/Creature.h", 301, "int64 unitFlags;"),
          ("Entities/Creature.cpp", 583, "if (data && data->spawnTemplate->unitFlags != -1)"),
          ("Entities/Creature.cpp", 584, "unitFlags = uint32(data->spawnTemplate->unitFlags);"),
          ("Entities/Object.cpp", 2276, "if (templateData->unitFlags != -1)"),
          ("Entities/Object.cpp", 2277, "creature->SetUInt32Value(UNIT_FIELD_FLAGS, uint32(templateData->unitFlags));")),
}
for _e, _rows in _SPAWN_UNIT.items():
    READ_WIDTH[("creature_spawn_template_version.unit_flags", _e, "UnitFlags")] = Claim(
        0xFFFFFFFF,
        "creature_spawn_data_template.UnitFlags (BIGINT) is read as int64 (ObjectMgr::LoadCreatureSpawnDataTemplates), "
        "only compared to -1 (inherit: the registry sentinel) and otherwise always truncated to uint32 before use "
        "(Creature::UpdateEntry, the spawn-template branch of Object.cpp): bits 32..63 are never read nor sent.",
        _pins({_e: _rows}))

# --- npc_flags spellclick (w): cleared from every template at load, then set from npc_spellclick_spells ---------------
NEUTRALIZED[("creature_template.npc_flags", "w", "NpcFlags")] = Claim(
    1 << 24,
    "UNIT_NPC_FLAG_SPELLCLICK in creature_template.NpcFlags: ObjectMgr::LoadCreatureTemplates logs it and clears it "
    "(`NpcFlags &= ~UNIT_NPC_FLAG_SPELLCLICK`) right after the storage is loaded, before any other reader; "
    "SpellMgr::LoadNPCSpellClickSpells sets it again for the creatures of npc_spellclick_spells. The base value never "
    "reaches the server nor the client. (Spawn templates are not cleared: their value replaces the template flags, so "
    "spellclick is stored there; gossip_menu_option compares it with the creature's runtime flags: stored too.)",
    _pins({"w": (("Globals/ObjectMgr.cpp", 684, "if (cInfo->NpcFlags & UNIT_NPC_FLAG_SPELLCLICK)"),
                 ("Globals/ObjectMgr.cpp", 687, "const_cast<CreatureInfo*>(cInfo)->NpcFlags &= ~UNIT_NPC_FLAG_SPELLCLICK;"),
                 ("Globals/ObjectMgr.cpp", 8711, "const_cast<CreatureInfo*>(cInfo)->NpcFlags |= UNIT_NPC_FLAG_SPELLCLICK;"))}))

# --- warden_scans.flags FromDatabase: forced on at load ---------------------------------------------------------------
for _e in "vtw":
    NEUTRALIZED[("warden_scan.flags", _e, "flags")] = Claim(
        1 << 0,
        "ScanFlags::FromDatabase (bit 0) is OR-ed into every scan read from warden_scans (WardenScanMgr::LoadFromDB): "
        "a value with or without it loads identically; the bit only tells database scans from built-in ones.",
        _pins({_e: (("Anticheat/module/Warden/wardenscanmgr.cpp", 101,
                     "auto const flags = static_cast<ScanFlags>(fields[7].GetUInt32()) | ScanFlags::FromDatabase;"),
                    ("Anticheat/module/Warden/wardenscanmgr.cpp", 73, "if (!(s->flags & ScanFlags::FromDatabase))"))}))


# =====================================================================================================================
# R-FLAG-NOOP: domain -> why its deprecated_noop bits have no reader. Only server-only fields may hold such bits (a
# field reaching the client stores every bit of its type: tools/capability_check.py [3]).
# =====================================================================================================================
_GM_NPCINFO = {"v": ("Chat/Level3.cpp", 3566, "target->GetCreatureInfo()->ExtraFlags);"),
               "t": ("Chat/Level3.cpp", 3699, "target->GetCreatureInfo()->ExtraFlags);"),
               "w": ("Chat/Level3.cpp", 4118, "target->GetCreatureInfo()->ExtraFlags);")}
FLAG_NOOP_PROOF: dict[str, Proof] = {
    "creature_template.creature_flags": Proof(
        "ExtraFlags (cmangos CreatureFlagsExtra) is server only. Every reader tests a named enumerator "
        "(`ExtraFlags & CREATURE_EXTRA_FLAG_<name>`), the only whole-value use is the GM display of `.npc info`. The "
        "enumerators UNUSED2 (v 0x40), UNUSED3 (v/t 0x100), UNUSED4 (0x400000), UNUSED5 (0x1000000) appear only in "
        "their declaration; 0x40000 (unnamed_18) has no enumerator in any core: no code can test them.",
        _pins({"v": (("Entities/Creature.h", 55, "CREATURE_EXTRA_FLAG_UNUSED2"), ("Entities/Creature.h", 57, "CREATURE_EXTRA_FLAG_UNUSED3"),
                     ("Entities/Creature.h", 70, "CREATURE_EXTRA_FLAG_UNUSED4"), ("Entities/Creature.h", 72, "CREATURE_EXTRA_FLAG_UNUSED5"),
                     _GM_NPCINFO["v"]),
               "t": (("Entities/Creature.h", 57, "CREATURE_EXTRA_FLAG_UNUSED3"), ("Entities/Creature.h", 70, "CREATURE_EXTRA_FLAG_UNUSED4"),
                     ("Entities/Creature.h", 72, "CREATURE_EXTRA_FLAG_UNUSED5"), _GM_NPCINFO["t"]),
               "w": (("Entities/Creature.h", 70, "CREATURE_EXTRA_FLAG_UNUSED4"), ("Entities/Creature.h", 72, "CREATURE_EXTRA_FLAG_UNUSED5"),
                     _GM_NPCINFO["w"])})),
    "creature_template.immunity_flags": Proof(
        "ImmunityFlags is read by two tests only, AREA_EFFECT_IMMUNE and CHAIN_EFFECT_IMMUNE (Creature.cpp); "
        "AVAILABLE_ON_CLIENT (0x4) is declared and never used.",
        _pins({e: (("Entities/CreatureDefines.h", 324, "AVAILABLE_ON_CLIENT = 0x4"),
                   ("Entities/Creature.cpp", n1, "CreatureImmunityFlags::AREA_EFFECT_IMMUNE"),
                   ("Entities/Creature.cpp", n2, "CreatureImmunityFlags::CHAIN_EFFECT_IMMUNE"))
               for e, n1, n2 in (("v", 617, 620), ("t", 638, 641), ("w", 654, 657))})),
    "creature_template.regen_flags": Proof(
        "RegenerateStats is read through REGEN_FLAG_HEALTH, REGEN_FLAG_POWER and REGEN_FLAG_POWER_IN_COMBAT only; "
        "0x10 (unnamed_4, one 2.4.3 template) has no enumerator.",
        _pins({"t": (("Entities/Creature.h", 850, "RegenerateStats & REGEN_FLAG_HEALTH"),
                     ("Entities/Creature.cpp", 1932, "RegenerateStats & REGEN_FLAG_POWER_IN_COMBAT"),
                     ("Entities/Creature.cpp", 1933, "RegenerateStats & REGEN_FLAG_POWER"))})),
    "creature_template.move_flags": Proof(
        "creature_template_addon.moveflags: the 1.12 / 2.4.3 cores load it into `move_flags` and never read it; the "
        "3.3.5a core loads it as `splineFlags` and tests SPLINEFLAG_FLYING (0x2000, levitate) only. Not sent "
        "(the movement block is built from the runtime state).",
        _pins({"v": (("Entities/Creature.h", 337, "uint32 move_flags;"),), "t": (("Entities/Creature.h", 350, "uint32 move_flags;"),),
               "w": (("Entities/Creature.h", 360, "uint32 splineFlags;"),
                     ("Entities/Creature.cpp", 2567, "if (cainfo->splineFlags & SPLINEFLAG_FLYING)"))})),
    "creature_spawn_addon.move_flags": Proof(
        "creature_addon.moveflags: same structure and readers as creature_template_addon (see creature_template.move_flags).",
        _pins({"v": (("Entities/Creature.h", 337, "uint32 move_flags;"),), "t": (("Entities/Creature.h", 350, "uint32 move_flags;"),),
               "w": (("Entities/Creature.cpp", 2567, "if (cainfo->splineFlags & SPLINEFLAG_FLYING)"),)})),
    "gameobject_template.go_extra_flags": Proof(
        "gameobject_template.ExtraFlags (cmangos GameobjectExtraFlags) is server only and read through "
        "GAMEOBJECT_EXTRA_FLAG_ACTIVE / DYNGUID / CUSTOM_ANIM_ON_USE only; 0x40000 (unnamed_18, 'Camp Pavilion') has "
        "no enumerator in any core.",
        _pins({e: tuple(("Entities/GameObject.cpp", n, t) for n, t in rows)
               for e, rows in (("t", ((143, "ExtraFlags & GAMEOBJECT_EXTRA_FLAG_ACTIVE"), (1653, "ExtraFlags & GAMEOBJECT_EXTRA_FLAG_CUSTOM_ANIM_ON_USE"))),
                               ("w", ((146, "ExtraFlags & GAMEOBJECT_EXTRA_FLAG_ACTIVE"), (1739, "ExtraFlags & GAMEOBJECT_EXTRA_FLAG_CUSTOM_ANIM_ON_USE"))))})),
}
# Quest race / class masks: ids playable in no expansion, or absent from it (blood elf / draenei in 1.12, death knight
# before 3.0): no player has them, and the masks are never sent to the client.
_QUEST_READERS = {
    "v": (("Entities/Player.cpp", 13106, "if (reqClass == 0)"), ("Entities/Player.cpp", 13109, "if ((reqClass & getClassMask()) == 0)"),
          ("Entities/Player.cpp", 13124, "if (reqraces == 0)"), ("Entities/Player.cpp", 13127, "if ((reqraces & getRaceMask()) == 0)"),
          ("Entities/Player.cpp", 19736, "quest->GetRequiredClasses() == 0"),
          ("Globals/ObjectMgr.cpp", 4386, "if (qinfo->RequiredClasses)"), ("Globals/ObjectMgr.cpp", 4388, "qinfo->RequiredClasses & CLASSMASK_ALL_PLAYABLE"),
          ("Globals/ObjectMgr.cpp", 4391, "qinfo->RequiredClasses = 0;"), ("Globals/ObjectMgr.cpp", 4396, "if (qinfo->RequiredRaces)"),
          ("Globals/ObjectMgr.cpp", 4398, "qinfo->RequiredRaces & RACEMASK_ALL_PLAYABLE"), ("Globals/ObjectMgr.cpp", 4401, "qinfo->RequiredRaces = 0;")),
    "t": (("Entities/Player.cpp", 13909, "if (reqClass == 0)"), ("Entities/Player.cpp", 13912, "if ((reqClass & getClassMask()) == 0)"),
          ("Entities/Player.cpp", 13927, "if (reqraces == 0)"), ("Entities/Player.cpp", 13930, "if ((reqraces & getRaceMask()) == 0)"),
          ("Entities/Player.cpp", 21565, "quest->GetRequiredClasses() == 0"),
          ("Globals/ObjectMgr.cpp", 4822, "if (qinfo->RequiredClasses)"), ("Globals/ObjectMgr.cpp", 4824, "qinfo->RequiredClasses & CLASSMASK_ALL_PLAYABLE"),
          ("Globals/ObjectMgr.cpp", 4827, "qinfo->RequiredClasses = 0;"), ("Globals/ObjectMgr.cpp", 4832, "if (qinfo->RequiredRaces)"),
          ("Globals/ObjectMgr.cpp", 4834, "qinfo->RequiredRaces & RACEMASK_ALL_PLAYABLE"), ("Globals/ObjectMgr.cpp", 4837, "qinfo->RequiredRaces = 0;")),
    "w": (("Entities/Player.cpp", 15224, "if (reqClass == 0)"), ("Entities/Player.cpp", 15227, "if ((reqClass & getClassMask()) == 0)"),
          ("Entities/Player.cpp", 15242, "if (reqraces == 0)"), ("Entities/Player.cpp", 15245, "if ((reqraces & getRaceMask()) == 0)"),
          ("Entities/Player.cpp", 23955, "quest->GetRequiredClasses() == 0"),
          ("Globals/ObjectMgr.cpp", 5205, "if (qinfo->RequiredClasses)"), ("Globals/ObjectMgr.cpp", 5207, "qinfo->RequiredClasses & CLASSMASK_ALL_PLAYABLE"),
          ("Globals/ObjectMgr.cpp", 5210, "qinfo->RequiredClasses = 0;"), ("Globals/ObjectMgr.cpp", 5215, "if (qinfo->RequiredRaces)"),
          ("Globals/ObjectMgr.cpp", 5217, "qinfo->RequiredRaces & RACEMASK_ALL_PLAYABLE"), ("Globals/ObjectMgr.cpp", 5220, "qinfo->RequiredRaces = 0;")),
}
_QUEST_NOOP = (
    "RequiredRaces / RequiredClasses are server only (no packet carries them). Readers: ObjectMgr::LoadQuests (a non-zero "
    "mask without any playable race / class is reset to 0 = all), Player::SatisfyQuestRace / SatisfyQuestClass (`== 0`, "
    "then `& getRaceMask()` / `& getClassMask()`), and the playerbot build's learnClassLevelSpells (`GetRequiredClasses() "
    "== 0`, after the load reset). A bit of a race / class no player of the expansion has never meets a player mask, and "
    "after the load reset the mask is zero exactly when it holds no playable bit, with or without such bits (empty_null "
    "writes that case as NULL). Dropping them changes no reader.")
FLAG_NOOP_PROOF["quest_template.race_mask"] = Proof(_QUEST_NOOP, _pins(_QUEST_READERS))
FLAG_NOOP_PROOF["quest_template.class_mask"] = Proof(_QUEST_NOOP, _pins(_QUEST_READERS))


# =====================================================================================================================
# R-MASK-ALL: domain with a D20 canonical form (Domain.full_null / empty_null) -> why NULL behaves as the legacy value.
# =====================================================================================================================
_ITEM_READERS = {
    "v": (("Entities/ItemHandler.cpp", 319, "data << pProto->AllowableClass;"), ("Entities/ItemHandler.cpp", 320, "data << pProto->AllowableRace;"),
          ("Entities/Player.cpp", 9958, "(pProto->AllowableClass & getClassMask()) == 0 || (pProto->AllowableRace & getRaceMask()) == 0"),
          ("Entities/Player.cpp", 17621, "(proto->AllowableClass & getClassMask()) == 0 && proto->Bonding == BIND_WHEN_PICKED_UP"),
          ("Entities/Player.cpp", 17625, "if ((proto->AllowableRace & getRaceMask()) == 0)"),
          ("Globals/ObjectMgr.cpp", 2669, "proto->AllowableClass & CLASSMASK_ALL_PLAYABLE"), ("Globals/ObjectMgr.cpp", 2672, "proto->AllowableRace & RACEMASK_ALL_PLAYABLE")),
    "t": (("Entities/ItemHandler.cpp", 317, "data << pProto->AllowableClass;"), ("Entities/ItemHandler.cpp", 318, "data << pProto->AllowableRace;"),
          ("Entities/Player.cpp", 10500, "(pProto->AllowableClass & getClassMask()) == 0 || (pProto->AllowableRace & getRaceMask()) == 0"),
          ("Entities/Player.cpp", 18891, "(proto->AllowableClass & getClassMask()) == 0 && proto->Bonding == BIND_WHEN_PICKED_UP"),
          ("Entities/Player.cpp", 18895, "if ((proto->AllowableRace & getRaceMask()) == 0)"),
          ("Globals/ObjectMgr.cpp", 3105, "proto->AllowableClass & CLASSMASK_ALL_PLAYABLE"), ("Globals/ObjectMgr.cpp", 3108, "proto->AllowableRace & RACEMASK_ALL_PLAYABLE")),
    "w": (("Entities/ItemHandler.cpp", 339, "data << pProto->AllowableClass;"), ("Entities/ItemHandler.cpp", 340, "data << pProto->AllowableRace;"),
          ("Entities/Player.cpp", 11653, "(pProto->AllowableClass & getClassMask()) == 0 || (pProto->AllowableRace & getRaceMask()) == 0"),
          ("Entities/Player.cpp", 20730, "(proto->AllowableClass & getClassMask()) == 0 && proto->Bonding == BIND_WHEN_PICKED_UP"),
          ("Entities/Player.cpp", 20740, "if ((proto->AllowableRace & getRaceMask()) == 0)"),
          ("Globals/ObjectMgr.cpp", 3227, "proto->AllowableRace & faction->BaseRepRaceMask[0]) == 0"),
          ("Globals/ObjectMgr.cpp", 3238, "proto->AllowableRace & faction->BaseRepRaceMask[0]) == 0"),
          ("Globals/ObjectMgr.cpp", 3307, "proto->AllowableClass & CLASSMASK_ALL_PLAYABLE"), ("Globals/ObjectMgr.cpp", 3310, "proto->AllowableRace & RACEMASK_ALL_PLAYABLE"),
          ("Globals/ObjectMgr.cpp", 3754, "(pItemTargetProto->AllowableRace & pItemEntryProto->AllowableRace)"),
          ("Globals/ObjectMgr.h", 1189, "proto->AllowableRace & raceMask")),
}
_ITEM_MASK_ALL = (
    "item_template.AllowableRace / AllowableClass: a mask holding every playable race (class) of the expansion, other bits "
    "included, is stored as NULL and projected back as -1. "
    "CLIENT (the masks are sent as is in SMSG_ITEM_QUERY_SINGLE_RESPONSE): the tooltip of the three clients (client "
    "decompilation: 1.12 0x004fdec0, 3.3.5a 0x006277f0) prints "
    "'X Only.' when both masks are 0 or a single bit (`m & (m - 1) == 0`), else 'Races: ...' unless every ChrRaces row "
    "with `flags & 1 == 0` has its bit, and 'Classes: ...' unless every ChrClasses row has its bit. Rows with flags bit 0 "
    "clear in the client DBCs: 1.12 races 1-8, 2.4.3 and 3.3.5a races 1-8, 10, 11; ChrClasses rows: 1-5, 7-9, 11, + 6 in "
    "3.3.5a: exactly the playable sets of the registry (masks._RACE_EXPS / _CLASS_EXPS). A mask holding all of them has "
    "at least two bits and covers every row, like -1: no line in both cases (and the other mask's lines do not depend "
    "on it). SERVER: every reader computes `mask & X` with X made of playable races / classes only (player masks, "
    "RACEMASK_ALL_PLAYABLE / CLASSMASK_ALL_PLAYABLE, w faction BaseRepRaceMask: log only): X in both cases. Known residual "
    "(w only): ObjectMgr::LoadItemConverts refuses a conversion whose two items share a race bit (`target & entry`); with "
    "a target mask holding every playable race and an entry mask holding only races of no player, the conversion is kept "
    "with the legacy value and refused with -1. Such an entry item is never listed by a vendor (Player::CanSeeVendorItem: "
    "`AllowableRace & getRaceMask()`), so only a forged CMSG_BUY_ITEM could tell; 0 such rows in the sources (the 10 "
    "item_convert rows all target -1).")
MASK_ALL_PROOF: dict[str, Proof] = {
    "item_template.race_mask": Proof(_ITEM_MASK_ALL, _pins(_ITEM_READERS)),
    "item_template.class_mask": Proof(_ITEM_MASK_ALL, _pins(_ITEM_READERS)),
    "quest_template.race_mask": Proof(
        "RequiredRaces (server only, see FLAG_NOOP_PROOF): full_null, a mask holding every playable race -> NULL (legacy "
        "0): Player::SatisfyQuestRace accepts every player in both cases (`== 0`, or `& getRaceMask()` non-zero for any "
        "player race), and no other reader tests the value after the load check; empty_null, a non-zero mask without any "
        "playable race -> NULL: ObjectMgr::LoadQuests resets it to 0 itself.",
        _pins(_QUEST_READERS)),
    "quest_template.class_mask": Proof(
        "RequiredClasses: empty_null only (a non-zero mask without any playable class is reset to 0 by "
        "ObjectMgr::LoadQuests). No full_null: the playerbot build's Player::learnClassLevelSpells skips the quests whose "
        "`GetRequiredClasses() == 0`, so 0 and 'every playable class' differ there; such masks are stored as they are.",
        _pins(_QUEST_READERS)),
}
# spell_area.race_mask: no canonical form. SpellMgr::LoadSpellAreas refuses a row duplicating another one when their
# masks intersect (`a & b`; 0 never intersects) and a non-zero mask without playable race: 0 and "every playable race"
# differ there, and the bits of races no player has are read by the duplicate check (stored, masks._id_rows).
SPELL_AREA_NOTE = Proof(
    "spell_area.racemask: no R-MASK-ALL and every bit stored: the duplicate check of SpellMgr::LoadSpellAreas intersects "
    "the masks of two rows (any bit, 0 never intersects).",
    _pins({"v": (("Spells/SpellMgr.cpp", 2144, "if ((spellArea.raceMask & itr->second.raceMask) == 0)"),
                 ("Spells/SpellMgr.cpp", 2195, "spellArea.raceMask & RACEMASK_ALL_PLAYABLE")),
           "t": (("Spells/SpellMgr.cpp", 2145, "if ((spellArea.raceMask & itr->second.raceMask) == 0)"),
                 ("Spells/SpellMgr.cpp", 2196, "spellArea.raceMask & RACEMASK_ALL_PLAYABLE")),
           "w": (("Spells/SpellMgr.cpp", 2421, "if ((spellArea.raceMask & itr->second.raceMask) == 0)"),
                 ("Spells/SpellMgr.cpp", 2472, "spellArea.raceMask & RACEMASK_ALL_PLAYABLE"))}))
