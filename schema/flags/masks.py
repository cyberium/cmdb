"""Masks of ids (bit = id - 1): mechanics, shapeshift forms, creature types, schools.

The ids come from client DBC files and are stable across the three expansions, so the projection is
the identity; what differs is which ids exist. A bit whose id does not exist in an expansion is ``-``
(no data) or ``@deprecated_noop`` (set in the data, no possible effect: dropped, counted).
Two mechanic ids changed meaning in 3.0 (6 fumble -> grip, 22 persuade -> infected): one semantic bit
each, with the enumerator names of each core as aliases (see docs/FLAGS.md, question on mechanics).
Race / class masks (D20, D31 Q8): bit = race / class id - 1. A race or class absent from an expansion (blood elf
and draenei before 2.0, death knight before 3.0), or playable in none (goblin, monk, ids without enumerator) matches
no player of that expansion. What happens to its bit depends on who reads the whole mask (D34):
  - item masks reach the client (SMSG_ITEM_QUERY_SINGLE_RESPONSE): its tooltip tests `m & (m - 1) == 0` on the whole
    mask, so every bit is stored (client_only where the id is not playable);
  - spell_area and the key columns (creature_model_race, game_event_mail, mail_level_reward, player_create_skill):
    whole-mask reads (spell_area duplicate check `a & b`, distinct keys) -> every bit stored (mapped);
  - quest masks: no reader of such a bit (schema/capability_flags.FLAG_NOOP_PROOF) -> deprecated_noop, dropped and
    counted (R-FLAG-NOOP).
Sentinels of D20: NULL = no restriction (legacy 0 for quests and spell_area, -1 for items), 0 = nobody. A mask
holding every playable race / class of its expansion (other bits included) is "no restriction" too: stored as NULL
(R-MASK-ALL) where proven without effect (items, quest races: schema/capability_flags.MASK_ALL_PROOF); a quest mask
without any playable race / class is reset to 0 = all by the cores (ObjectMgr::LoadQuests): NULL as well. Key
columns (NOT NULL) keep their value.
"""
from .model import Field, domain

VTW = "vtw"
ST = "spell.spell_template"

_MECHANICS = """
0   charm                                   0                  0                  0  mapped  id 1
1   disoriented                             1                  1                  1  mapped  id 2
2   disarm                                  2                  2                  2  mapped  id 3
3   distract                                3                  3                  3  mapped  id 4
4   fear                                    4                  4                  4  mapped  id 5
5   fumble_grip                             5                  5                  5  mapped  id 6 {v:FUMBLE t:FUMBLE w:GRIP}
6   root                                    6                  6                  6  mapped  id 7
7   pacify                                  7                  7                  7  mapped  id 8
8   silence                                 8                  8                  8  mapped  id 9
9   sleep                                   9                  9                  9  mapped  id 10
10  snare                                  10                 10                 10  mapped  id 11
11  stun                                   11                 11                 11  mapped  id 12
12  freeze                                 12                 12                 12  mapped  id 13
13  knockout                               13                 13                 13  mapped  id 14
14  bleed                                  14                 14                 14  mapped  id 15
15  bandage                                15                 15                 15  mapped  id 16
16  polymorph                              16                 16                 16  mapped  id 17
17  banish                                 17                 17                 17  mapped  id 18
18  shield                                 18                 18                 18  mapped  id 19
19  shackle                                19                 19                 19  mapped  id 20
20  mount                                  20                 20                 20  mapped  id 21
21  persuade_infected                      21                 21                 21  mapped  id 22 {v:PERSUADE t:PERSUADE w:INFECTED}
22  turn                                   22                 22                 22  mapped  id 23
23  horror                                 23                 23                 23  mapped  id 24
24  invulnerability                        24                 24                 24  mapped  id 25
25  interrupt                              25                 25                 25  mapped  id 26
26  daze                                   26                 26                 26  mapped  id 27
27  discovery                              27                 27                 27  mapped  id 28
28  immune_shield                          28                 28                 28  mapped  id 29
29  sapped                                 29                 29                 29  mapped  id 30
30  enraged                                 -                 30                 30  mapped  id 31: no such mechanic before 3.0; t: read as any mechanic bit (1 << (mechanic - 1)), 1 template {t:-}
"""
_FORMS = """
0   cat                                     0                  0                  0  mapped  id 1
1   tree                                    1                  1                  1  mapped  id 2
2   travel                                  2                  2                  2  mapped  id 3
3   aqua                                    3                  3                  3  mapped  id 4
4   bear                                    4                  4                  4  mapped  id 5
5   ambient                                 5                  5                  5  mapped  id 6
6   ghoul                                   6                  6                  6  mapped  id 7
7   direbear                                7                  7                  7  mapped  id 8
8   steves_ghoul                            -                  -                  8  mapped  id 9
9   tharonja_skeleton                       -                  -                  9  mapped  id 10
10  test_of_strength                        -                  -                 10  mapped  id 11
11  blb_player                              -                  -                 11  mapped  id 12
12  shadow_dance                            -                  -                 12  mapped  id 13
13  creaturebear                           13                 13                 13  mapped  id 14
14  creaturecat                            14                 14                 14  mapped  id 15
15  ghostwolf                              15                 15                 15  mapped  id 16
16  battlestance                           16                 16                 16  mapped  id 17
17  defensivestance                        17                 17                 17  mapped  id 18
18  berserkerstance                        18                 18                 18  mapped  id 19
19  test                                    -                 19                 19  mapped  id 20
20  zombie                                  -                 20                 20  mapped  id 21
21  metamorphosis                           -                  -                 21  mapped  id 22
24  undead                                  -                  -                 24  mapped  id 25
25  frenzy                                  -                  -                 25  mapped  id 26
26  flight_epic                             -                 26                 26  mapped  id 27
27  shadow                                 27                 27                 27  mapped  id 28
28  flight                                  -                 28                 28  mapped  id 29
29  stealth                                29                 29                 29  mapped  id 30
30  moonkin                                30                 30                 30  mapped  id 31
31  spiritofredemption                     31                 31                 31  mapped  id 32
"""
_CREATURE_TYPES = """
0   beast                                   0                  0                  0  mapped  id 1
1   dragonkin                               1                  1                  1  mapped  id 2
2   demon                                   2                  2                  2  mapped  id 3
3   elemental                               3                  3                  3  mapped  id 4
4   giant                                   4                  4                  4  mapped  id 5
5   undead                                  5                  5                  5  mapped  id 6
6   humanoid                                6                  6                  6  mapped  id 7
7   critter                                 7                  7                  7  mapped  id 8
8   mechanical                              8                  8                  8  mapped  id 9
9   not_specified                           9                  9                  9  mapped  id 10
10  totem                                  10                 10                 10  mapped  id 11
11  non_combat_pet                          -                 11                 11  mapped  id 12
12  gas_cloud                               -                 12                 12  mapped  id 13
"""

MECHANIC_IMMUNE_MASK = domain(
    "creature_template.mechanic_immune_mask", fields={e: [Field("creature_template", "MechanicImmuneMask")] for e in VTW},
    enums={e: ("Mechanics",) for e in VTW}, prefix="MECHANIC_", id_offset=1,
    client="server only (Creature::IsImmuneToSpell: mask & 1 << (mechanic - 1))", rows=_MECHANICS)
_SCHOOLS = "physical holy fire nature frost shadow arcane".split()
SCHOOL_IMMUNE_MASK = domain(
    "creature_template.school_immune_mask", fields={e: [Field("creature_template", "SchoolImmuneMask")] for e in VTW},
    enums={e: ("SpellSchoolMask",) for e in VTW}, prefix="SPELL_SCHOOL_MASK_", client="server only",
    rows="\n".join(f"{b} {n} {b} {b} {b} mapped School {n} {{{'NORMAL' if b == 0 else n.upper()}}}" for b, n in enumerate(_SCHOOLS)))
STANCES = domain("spell.stances", fields={e: [Field(ST, "Stances")] for e in VTW}, enums={e: ("ShapeshiftForm",) for e in VTW},
                 prefix="FORM_", id_offset=1, client="Spell.dbc field (forms allowed): mask & 1 << (form - 1)", rows=_FORMS)
STANCES_NOT = domain("spell.stances_not", fields={e: [Field(ST, "StancesNot")] for e in VTW},
                     enums={e: ("ShapeshiftForm",) for e in VTW}, prefix="FORM_", id_offset=1,
                     client="Spell.dbc field (forms forbidden): mask & 1 << (form - 1)", rows=_FORMS)
TARGET_CREATURE_TYPE = domain("spell.target_creature_type", fields={e: [Field(ST, "TargetCreatureType")] for e in VTW},
                              enums={e: ("CreatureType",) for e in VTW}, prefix="CREATURE_TYPE_", id_offset=1,
                              client="Spell.dbc field: mask & 1 << (creature type - 1)", rows=_CREATURE_TYPES)


# --- race / class masks (D20, D31 Q8) --------------------------------------------------------------------
_RACES = {1: "human", 2: "orc", 3: "dwarf", 4: "nightelf", 5: "undead", 6: "tauren", 7: "gnome", 8: "troll",
          9: "goblin", 10: "bloodelf", 11: "draenei", 12: "fel_orc", 13: "naga", 14: "broken", 15: "skeleton",
          16: "vrykul", 17: "tuskarr", 18: "forest_troll", 19: "taunka", 20: "northrend_skeleton", 21: "ice_troll"}
_RACE_EXPS = {i: "vtw" for i in range(1, 9)} | {10: "tw", 11: "tw"}
_RACE_CORE = {i: "vtw" for i in range(1, 10)} | {i: "tw" for i in range(10, 19)} | {i: "w" for i in range(19, 22)}  # enumerator in the core
_CLASSES = {1: "warrior", 2: "paladin", 3: "hunter", 4: "rogue", 5: "priest", 6: "death_knight", 7: "shaman",
            8: "mage", 9: "warlock", 10: "monk", 11: "druid", 12: "demon_hunter"}
_CLASS_EXPS = {i: "vtw" for i in (1, 2, 3, 4, 5, 7, 8, 9, 11)} | {6: "w"}
_CLASS_CORE = {i: "vtw" for i in (1, 2, 3, 4, 5, 7, 8, 9, 11)} | {6: "w"}   # monk / demon hunter: commented out


def _id_rows(names: dict[int, str], playable: dict[int, str], core: dict[int, str], what: str, other: str) -> str:
    """Bit k = id k + 1, for the 32 bits of the legacy column: playable ids mapped where they exist; every other
    (expansion, bit) has the status `other` (client_only, mapped: stored; deprecated_noop: dropped)."""
    lines = []
    for b in range(32):
        i = b + 1
        name = names.get(i, f"{what}_{i}")
        exps = playable.get(i, "")
        status = "mapped" if exps else other
        cells = [str(b) if e in exps or status == other else f"{b}@{other}" for e in VTW]
        known = core.get(i, "")
        enum = "{-}" if not known else ("{" + " ".join(f"{e}:-" for e in VTW if e not in known) + "}" if known != VTW else "")
        where = f"playable in {'/'.join(exps)}" if exps else "playable in no expansion: no player matches it"
        if exps and exps != VTW:
            where += "; absent before: no player of that expansion matches it"
        sem = "-" if status == "deprecated_noop" else str(b)
        lines.append(f"{sem} {name} {' '.join(cells)} {status} {what} id {i}, {where} {enum}".rstrip())
    return "\n".join(lines)


def _full(playable: dict[int, str]) -> dict[str, int]:
    """Semantic bits of every playable id, per expansion (D20 "no restriction")."""
    return {e: sum(1 << (i - 1) for i, exps in playable.items() if e in exps) for e in VTW}


_RACE_FULL, _CLASS_FULL = _full(_RACE_EXPS), _full(_CLASS_EXPS)


def _race(name: str, table: str, column: str, exps: str = VTW, other: str = "mapped", **kw):
    null = kw.pop("null_value", None)
    signed = kw.pop("signed", False)
    return domain(name, fields={e: [Field(table, column, null_value=null, signed=signed)] for e in exps},
                  enums={e: ("Races",) for e in exps}, prefix="RACE_", id_offset=1,
                  rows=_id_rows(_RACES, _RACE_EXPS, _RACE_CORE, "race", other), full_mask=_RACE_FULL,
                  client=kw.pop("client", "server only (player race checks)"), **kw)


def _class(name: str, table: str, column: str, exps: str = VTW, other: str = "mapped", **kw):
    null = kw.pop("null_value", None)
    signed = kw.pop("signed", False)
    return domain(name, fields={e: [Field(table, column, null_value=null, signed=signed)] for e in exps},
                  enums={e: ("Classes",) for e in exps}, prefix="CLASS_", id_offset=1,
                  rows=_id_rows(_CLASSES, _CLASS_EXPS, _CLASS_CORE, "class", other), full_mask=_CLASS_FULL,
                  client=kw.pop("client", "server only (player class checks)"), **kw)


_ITEM = "SMSG_ITEM_QUERY_SINGLE_RESPONSE (sent as is, -1 = all); Player::CanUseItem: mask & player mask"
_NOOP = "deprecated_noop"
RACE_CLASS_MASKS = [
    _race("quest_template.race_mask", "quest_template", "RequiredRaces", other=_NOOP, null_value=0, full_null=True,
          empty_null=True, client="server only (Player::SatisfyQuestRace); 0 = all"),
    # no full_null: the playerbot build tests `GetRequiredClasses() == 0` (Player::learnClassLevelSpells, MASK_ALL_PROOF)
    _class("quest_template.class_mask", "quest_template", "RequiredClasses", other=_NOOP, null_value=0, empty_null=True,
           client="server only (Player::SatisfyQuestClass); 0 = all"),
    _race("item_template.race_mask", "item_template", "AllowableRace", other="client_only", null_value=-1, signed=True,
          full_null=True, client=_ITEM),
    _class("item_template.class_mask", "item_template", "AllowableClass", other="client_only", null_value=-1, signed=True,
           full_null=True, client=_ITEM),
    # no full_null: SpellMgr::LoadSpellAreas compares the masks of two rows (`a & b`, 0 never intersects)
    _race("spell_area.race_mask", "spell_area", "racemask", null_value=0,
          client="server only (SpellArea::IsFitToRequirements; load: duplicate rows `a & b`, no playable race); 0 = all"),
    _race("creature_model_race.race_mask", "creature_model_race", "racemask", client="server only (mount model per race); key column"),
    _race("game_event_mail.race_mask", "game_event_mail", "raceMask", client="server only; key column"),
    _race("mail_level_reward.race_mask", "mail_level_reward", "raceMask", client="server only; key column"),
    _race("player_create_skill.race_mask", "playercreateinfo_skills", "raceMask", client="server only; key column"),
    _class("player_create_skill.class_mask", "playercreateinfo_skills", "classMask", client="server only; key column"),
]

DOMAINS = [MECHANIC_IMMUNE_MASK, SCHOOL_IMMUNE_MASK, STANCES, STANCES_NOT, TARGET_CREATURE_TYPE, *RACE_CLASS_MASKS]
