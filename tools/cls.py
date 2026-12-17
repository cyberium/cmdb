"""CLS stats of the three cores and the corrections of creature_cls_override (D42): reference library.

    import cls
    t = cls.ClsTable("t", rows)                       # creature_classlevelstats rows of one expansion (cmdb names)
    info = cls.load_fix("t", cls.info_from_cmdb("t", ct_row), t)   # what the core keeps of creature_template
    cls.stats("t", info, t, level)                    # final stats the core of the snapshot gives with CLS
    cls.reference("t", info, t, override, level)      # cmdb semantics: CLS + creature_cls_override
    p = cls.project("t", info, t, override)           # old-format values (fallback) giving the same stats
    p.mismatches                                      # [] = exact at every level of the creature

What a core of the snapshot computes (tools/sources.SNAPSHOT, out/trees/), emulated in float32 operation by
operation (each C++ float operation is one correctly rounded IEEE operation, as Python double + rounding):

* ObjectMgr::LoadCreatureClassLvlStats: BaseHealth / BaseDamage of the column `Exp<expansion>` (v: Exp0 only),
  BaseMana minus (uint32) GetManaBonusFromIntellect(Intellect), BaseArmor minus 2 x Agility; an entry is valid if
  (BaseHealth != 0 or Stamina > 0) and BaseDamage > 0.1f (GetCreatureClassLvlStats).
* ObjectMgr::LoadCreatureTemplates: MinLevel 0 -> 1, MaxLevel < MinLevel -> MinLevel, both clamped to
  DEFAULT_MAX_CREATURE_LEVEL; t/w: Expansion > MAX_EXPANSION, bad UnitClass or a level without CLS -> -1 (no CLS);
  v: bad UnitClass -> warrior.
* Creature::SelectLevel (`select_level`): CLS block, then the old fallback for every group still unset
  ("some field needs to default to old db fields"): health and mana interpolated between the two old columns
  (`min + uint32(rellevel * (max - min))`), armor and damage fixed. Selectors (FALLBACK below): t/w one multiplier
  per group (negative = old columns); v: a negative ArmorMultiplier sends health, mana, armor AND damage to the old
  columns. The damage group switches as a whole (usedDamageMulti).
* The creature stat system (StatSystem.cpp, identical in the 3 cores) without auras (`finals`): max health
  (health multiplier, stamina rounding term), max mana (intellect bonus, power multiplier if the power type is
  mana; w: 0 when the creature does not regenerate power, SelectLevel power loop), armor (+ 2 x agility), attack
  power fields (base AP x damage multiplier + attribute rounding terms), physical damage
  ((AP / 14 + weapon x damage multiplier), off hand x 0.5).
Assumptions: default rates (Rate.Creature.*.HP / Damage = 1), out of combat, no aura, attributes already applied
(steady state: on the very first SelectLevel of a rogue the melee AP reads a stale agility of 0, StatSystem order),
creatures only (pets and guardians have their own paths in Pet.cpp).

creature_cls_override (`reference`): each non-NULL column replaces that final value; health / mana: the two ends
of the level range, linear in between with the old-format formula (one level: the end given is the value; both ends
given: the lower one, as the old format); armor, damage and attack power: one value for
every level; off-hand damage stays half the main hand (as CLS); the w rule "no power regeneration -> 0 mana" keeps
applying. NULL = the CLS value.

Projection to an old core (`project`): the groups holding an override go through the core's fallback (FALLBACK),
their old columns are solved against the emulated core so that it gives the reference values: overridden fields
and the CLS values of the other fields of a switched group. `mismatches` lists what an old core cannot give:
single-valued old columns of a switched group over a level range (CLS varies with the level; the attribute terms
too: 2 x agility on armor, intellect bonus on mana), t/w attack power (their damage fallback multiplies the AP by the
negative multiplier: only 0 is reachable), v off hand (halved twice in its fallback), a mana below the intellect bonus
(the fallback adds the bonus to any old value > 0). Never used by a core: a tool of the checks (tools/cls_check.py, tools/capability_check.py
section full_cls) and the reference of the future cores.
"""
from __future__ import annotations

import math
import struct
from dataclasses import dataclass, field

EXPS = ("v", "t", "w")
MAX_EXPANSION = {"v": 0, "t": 1, "w": 2}                  # SharedDefines.h (v: one CLS column)
MAX_CREATURE_LEVEL = {"v": 70, "t": 75, "w": 85}         # DEFAULT_MAX_CREATURE_LEVEL
CREATURE_CLASSES = (1, 2, 4, 8)                          # CLASSMASK_ALL_CREATURES
POWER_OF_CLASS = {1: "rage", 2: "mana", 4: "energy", 8: "mana"}   # Creature::UpdateEntry (other classes: unset = mana)
REGEN_FLAG_POWER = 0x008
U32_NONE = 0xFFFFFFFF                                    # static_cast<uint32>(-1)

# old-format columns (creature_template, CreatureInfo members)
LEGACY = ("MinLevelHealth", "MaxLevelHealth", "MinLevelMana", "MaxLevelMana", "MinMeleeDmg", "MaxMeleeDmg",
          "MinRangedDmg", "MaxRangedDmg", "Armor", "MeleeAttackPower", "RangedAttackPower")
LEGACY_FLOAT = {"MinMeleeDmg", "MaxMeleeDmg", "MinRangedDmg", "MaxRangedDmg"}
SELECTORS = ("HealthMultiplier", "PowerMultiplier", "ArmorMultiplier", "DamageMultiplier")
INFO_FIELDS = {   # old name -> cmdb creature_template column (what SelectLevel and the stat system read)
    "Entry": "entry", "MinLevel": "min_level", "MaxLevel": "max_level", "UnitClass": "unit_class", "Rank": "creature_rank",
    "Expansion": "expansion", "HealthMultiplier": "health_multiplier", "PowerMultiplier": "power_multiplier",
    "DamageMultiplier": "damage_multiplier", "DamageVariance": "damage_variance", "ArmorMultiplier": "armor_multiplier",
    "StrengthMultiplier": "strength_multiplier", "AgilityMultiplier": "agility_multiplier",
    "StaminaMultiplier": "stamina_multiplier", "IntellectMultiplier": "intellect_multiplier",
    "SpiritMultiplier": "spirit_multiplier"}
FLOAT_INFO = {"HealthMultiplier", "PowerMultiplier", "DamageMultiplier", "DamageVariance", "ArmorMultiplier",
              "StrengthMultiplier", "AgilityMultiplier", "StaminaMultiplier", "IntellectMultiplier", "SpiritMultiplier"}
ARCHIVE = {   # legacy_creature_stats column -> old name (D42)
    "min_level_health": "MinLevelHealth", "max_level_health": "MaxLevelHealth", "min_level_mana": "MinLevelMana",
    "max_level_mana": "MaxLevelMana", "min_melee_dmg": "MinMeleeDmg", "max_melee_dmg": "MaxMeleeDmg",
    "min_ranged_dmg": "MinRangedDmg", "max_ranged_dmg": "MaxRangedDmg", "armor": "Armor",
    "melee_attack_power": "MeleeAttackPower", "ranged_attack_power": "RangedAttackPower",
    "damage_multiplier_old": "DamageMultiplierOLD", "damage_variance_old": "DamageVarianceOLD"}

# creature_cls_override column -> (group, final field)
OVERRIDE = {
    "health_min": ("health", "health"), "health_max": ("health", "health"),
    "mana_min": ("mana", "mana"), "mana_max": ("mana", "mana"),
    "armor": ("armor", "armor"),
    "melee_damage_min": ("damage", "melee_min"), "melee_damage_max": ("damage", "melee_max"),
    "ranged_damage_min": ("damage", "ranged_min"), "ranged_damage_max": ("damage", "ranged_max"),
    "melee_attack_power": ("damage", "melee_ap"), "ranged_attack_power": ("damage", "ranged_ap"),
}
GROUPS = ("health", "mana", "armor", "damage")
# Fallback of each core: group -> (selector set negative, old columns read, groups switched with it)
FALLBACK = {
    "v": {"health": ("HealthMultiplier", ("MinLevelHealth", "MaxLevelHealth"), ("health",)),
          "mana": ("PowerMultiplier", ("MinLevelMana", "MaxLevelMana"), ("mana",)),
          # a negative ArmorMultiplier sends the 4 groups to the old columns; the damage group goes through it too
          # (a negative DamageMultiplier would multiply the attack power by itself), DamageMultiplier set to 1
          "armor": ("ArmorMultiplier", LEGACY, GROUPS),
          "damage": ("ArmorMultiplier", LEGACY, GROUPS)},
    "t": {"health": ("HealthMultiplier", ("MinLevelHealth", "MaxLevelHealth"), ("health",)),
          "mana": ("PowerMultiplier", ("MinLevelMana", "MaxLevelMana"), ("mana",)),
          "armor": ("ArmorMultiplier", ("Armor",), ("armor",)),
          "damage": ("DamageMultiplier", ("MinMeleeDmg", "MaxMeleeDmg", "MinRangedDmg", "MaxRangedDmg",
                                          "MeleeAttackPower", "RangedAttackPower"), ("damage",))},
}
FALLBACK["w"] = FALLBACK["t"]
# The C++ lines the emulation transcribes (re-read by tools/capability_check.py, section full_cls)
PINS = (
    ("v", "Entities/Creature.cpp", 1334, "if (cinfo->HealthMultiplier >= 0 && cinfo->ArmorMultiplier >= 0)"),
    ("v", "Entities/Creature.cpp", 1340, "if (cinfo->PowerMultiplier >= 0 && cinfo->ArmorMultiplier >= 0)"),
    ("v", "Entities/Creature.cpp", 1351, "if (cinfo->DamageMultiplier >= 0 && cinfo->ArmorMultiplier >= 0)"),
    ("v", "Entities/Creature.cpp", 1420, "offMinDmg = cinfo->MinMeleeDmg * damageMulti / 2.0f;"),
    ("t", "Entities/Creature.cpp", 1362, "if (cinfo->HealthMultiplier >= 0)"),
    ("t", "Entities/Creature.cpp", 1376, "armor = std::round(cCLS->BaseArmor * cinfo->ArmorMultiplier);"),
    ("t", "Entities/Creature.cpp", 1379, "if (cinfo->DamageMultiplier >= 0)"),
    ("t", "Entities/Creature.cpp", 1382, "mainMinDmg = ((cCLS->BaseDamage - cCLS->BaseDamage * (cinfo->DamageVariance / 2)));"),
    ("t", "Entities/Creature.cpp", 1416, "if (!usedDamageMulti || health == static_cast<uint32>(-1) || mana == static_cast<uint32>(-1) || armor == -1.f)"),
    ("t", "Entities/Creature.cpp", 1428, "health = uint32(minhealth + uint32(rellevel * (maxhealth - minhealth)));"),
    ("t", "Entities/Creature.cpp", 1446, "mainMinDmg = cinfo->MinMeleeDmg * damageMulti;"),
    ("t", "Entities/Creature.cpp", 1454, "meleeAttackPwr = cinfo->MeleeAttackPower;"),
    ("w", "Entities/Creature.cpp", 1409, "if (cinfo->DamageMultiplier >= 0)"),
    ("w", "Entities/Creature.cpp", 1529, "if ((i == POWER_ENERGY || i == POWER_MANA) && !IsRegeneratingPower())"),
    ("t", "Entities/StatSystem.cpp", 849, "val2 += m_baseAP * m_damageMultiplier;"),
    ("t", "Entities/StatSystem.cpp", 900, "float weapon_mindamage = GetBaseWeaponDamage(attType, MINDAMAGE) * m_damageMultiplier;"),
    ("t", "Entities/StatSystem.cpp", 950, "value *= GetModifierValue(unitMod, BASE_PCT) * m_healthMultiplier;"),
    ("t", "Entities/StatSystem.cpp", 802, "m_auraModifiersGroup[UNIT_MOD_ARMOR][TOTAL_VALUE] += dynamic;"),
    ("t", "Globals/ObjectMgr.cpp", 938, "cCLS.BaseMana -= std::min(cCLS.BaseMana, std::max(0u, (uint32)Unit::GetManaBonusFromIntellect(cCLS.Intellect)));"),
    ("t", "Globals/ObjectMgr.cpp", 941, "cCLS.BaseArmor -= std::min(cCLS.BaseArmor, std::max(0u, cCLS.Agility * 2));"),
    ("t", "Globals/ObjectMgr.cpp", 958, "if ((cCLS->BaseHealth != 0 || cCLS->Stamina > 0) && cCLS->BaseDamage > 0.1f)"),
)


# ------------------------------------------------------------------------------------------------ float32

def f(x: float) -> float:
    """The float32 of x (one C++ float operation = the double result rounded once, exact for + - * /)."""
    return struct.unpack("<f", struct.pack("<f", x))[0]


def cround(x: float) -> float:
    """std::round on a float: half away from zero."""
    return math.copysign(math.floor(abs(x) + 0.5), x)


def to_u32(x: float) -> int:
    """(uint32) of a float: truncation; a negative value wraps (x86-64 code, undefined in C++)."""
    return math.trunc(x) % (1 << 32)


def to_i32(x: float) -> int:
    """(int32) / (uint32) stored in an int32 field: truncation, then the signed 32-bit value."""
    v = math.trunc(x) % (1 << 32)
    return v - (1 << 32) if v >= 1 << 31 else v


def mana_bonus(x: float) -> float:
    """Unit::GetManaBonusFromIntellect(float)."""
    base = x if x < 20 else 20.0
    return f(base + f(f(x - base) * 15.0))


def health_bonus(x: float) -> float:
    """Unit::GetHealthBonusFromStamina(float)."""
    base = x if x < 20 else 20.0
    return f(base + f(f(x - base) * 10.0))


# ------------------------------------------------------------------------------------------------ CLS table

@dataclass(frozen=True)
class Cls:
    """One CreatureClassLvlStats entry as the core holds it (after the loader adjustments)."""
    health: int
    mana: int
    damage: float
    melee_ap: float
    ranged_ap: float
    armor: int
    stats: tuple            # strength, agility, stamina, intellect, spirit (uint32)


class ClsTable:
    """creature_classlevelstats of one expansion (rows with the cmdb column names), read like its core."""

    def __init__(self, exp: str, rows) -> None:
        self.exp = exp
        self.raw = {(r["unit_class"], r["level"]): r for r in rows}
        self._cache: dict = {}

    def entry(self, level: int, unit_class: int, expansion: int | None) -> Cls | None:
        """GetCreatureClassLvlStats (v: no expansion argument)."""
        if self.exp != "v":
            if expansion is None or expansion < 0 or expansion > MAX_EXPANSION[self.exp]:
                return None
            x = expansion
        else:
            x = 0
        k = (level, unit_class, x)
        if k in self._cache:
            return self._cache[k]
        r = self.raw.get((unit_class, level))
        e = None
        if r is not None and 1 <= level <= MAX_CREATURE_LEVEL[self.exp] and unit_class in CREATURE_CLASSES:
            stats = tuple(int(r[c]) for c in ("strength", "agility", "stamina", "intellect", "spirit"))
            mana = int(r["base_mana"])
            mana -= min(mana, max(0, to_u32(mana_bonus(f(float(stats[3]))))))
            armor = int(r["base_armor"])
            armor -= min(armor, max(0, (stats[1] * 2) % (1 << 32)))
            health, damage = int(r[f"base_health_exp{x}"]), f(r[f"base_damage_exp{x}"])
            if (health != 0 or stats[2] > 0) and damage > f(0.1):
                e = Cls(health, mana, damage, f(r["base_melee_ap"]), f(r["base_ranged_ap"]), armor, stats)
        self._cache[k] = e
        return e


# ------------------------------------------------------------------------------------------------ creature info

def info_from_cmdb(exp: str, row: dict, regen_legacy: int | None = None) -> dict:
    """Old-format CreatureInfo of an effective cmdb creature_template row (tools/cmdb_read). `regen_legacy`:
    RegenerateStats of the expansion (the semantic regen_flags projected by the registry); computed if None."""
    d = {old: row[new] for old, new in INFO_FIELDS.items()}
    for k in FLOAT_INFO:
        d[k] = f(d[k])
    if regen_legacy is None:
        from schema import flags as FL       # registry (D31): semantic regen_flags -> RegenerateStats of exp
        regen_legacy = FL.to_legacy("creature_template.regen_flags", exp, row["regen_flags"]).get("RegenerateStats") or 0
    d["RegenerateStats"] = regen_legacy
    return d


def legacy_from_archive(row: dict | None) -> dict:
    """Old-format pre-CLS columns of a legacy_creature_stats row (0 when there is none)."""
    if row is None:
        return {c: 0 for c in LEGACY}
    return {old: (f(row[new]) if old in LEGACY_FLOAT else row[new]) for new, old in ARCHIVE.items() if old in LEGACY}


def load_fix(exp: str, info: dict, table: ClsTable, strict: bool = True) -> dict:
    """What ObjectMgr::LoadCreatureTemplates keeps of a creature (level clamps, CLS availability).
    `strict`: the DB_STRICTED_CHECK log filter is off (t/w: a level without CLS disables CLS for the creature)."""
    d = dict(info)
    if not d["MinLevel"]:
        d["MinLevel"] = 1
    if d["MinLevel"] > d["MaxLevel"]:
        d["MaxLevel"] = d["MinLevel"]
    d["MinLevel"] = min(d["MinLevel"], MAX_CREATURE_LEVEL[exp])
    d["MaxLevel"] = min(d["MaxLevel"], MAX_CREATURE_LEVEL[exp])
    if exp == "v":
        if d["UnitClass"] not in CREATURE_CLASSES:
            d["UnitClass"] = 1
        d["Expansion"] = 0
        return d
    if d["Expansion"] > MAX_EXPANSION[exp] or d["UnitClass"] not in CREATURE_CLASSES:
        d["Expansion"] = -1
    if strict and d["Expansion"] >= 0:
        if any(table.entry(lv, d["UnitClass"], d["Expansion"]) is None for lv in range(d["MinLevel"], d["MaxLevel"] + 1)):
            d["Expansion"] = -1
    return d


# ------------------------------------------------------------------------------------------------ SelectLevel

@dataclass
class Block:
    """What Creature::SelectLevel hands to the stat system."""
    level: int
    health: int                 # create health
    mana: int                   # mana of the SelectLevel power loop (before the w regeneration rule)
    armor: float                # UNIT_MOD_ARMOR base value
    main: tuple                 # base weapon damage (min, max)
    off: tuple
    ranged: tuple
    melee_ap: float             # m_baseAP
    ranged_ap: float            # m_baseRAP
    stats: tuple                # create stats (5 floats)
    hm: float                   # m_healthMultiplier
    pm: float                   # power multiplier (TOTAL_PCT of the unit's power type)
    dm: float                   # m_damageMultiplier
    old: frozenset = field(default_factory=frozenset)   # groups taken from the old columns


def select_level(exp: str, info: dict, level: int, table: ClsTable, legacy: dict | None = None) -> Block:
    """Creature::SelectLevel(level) of the core of `exp` (`info` from load_fix; `legacy`: the 11 old columns)."""
    lg = legacy or {}
    hm_src, pm_src, dm_src, am_src = (info["HealthMultiplier"], info["PowerMultiplier"], info["DamageMultiplier"],
                                      info["ArmorMultiplier"])
    armor_ok = exp != "v" or am_src >= 0                # v: a negative ArmorMultiplier switches every group
    health = mana = U32_NONE
    armor = -1.0
    main = off = ranged = (0.0, 0.0)
    melee_ap = ranged_ap = 0.0
    hm = pm = 1.0
    stats = (0.0,) * 5
    damage_multi = f(dm_src * 1.0)                      # DamageMultiplier * _GetDamageMod(rank), default rate 1
    used_damage = False
    c = table.entry(level, info["UnitClass"], info["Expansion"])
    if c is not None:
        if hm_src >= 0 and armor_ok:
            health = c.health
        if hm_src > 0:
            hm = hm_src
        if pm_src >= 0 and armor_ok:
            mana = c.mana
        if pm_src > 0:
            pm = pm_src
        if am_src >= 0:
            armor = f(cround(f(f(float(c.armor)) * am_src)))
        if dm_src >= 0 and armor_ok:
            used_damage = True
            t = f(c.damage * f(info["DamageVariance"] / 2.0))
            lo, hi = f(c.damage - t), f(c.damage + t)
            main = off = ranged = (lo, hi)
            melee_ap, ranged_ap = c.melee_ap, c.ranged_ap
        mults = (info["StrengthMultiplier"], info["AgilityMultiplier"], info["StaminaMultiplier"],
                 info["IntellectMultiplier"], info["SpiritMultiplier"])
        stats = tuple(f(f(float(s)) * m) if m >= 0 else 0.0 for s, m in zip(c.stats, mults))
    old = set()
    if not used_damage or health == U32_NONE or mana == U32_NONE or armor == -1.0:
        lo_l, hi_l = info["MinLevel"], info["MaxLevel"]
        rel = 0.0 if hi_l == lo_l else f(float(level - lo_l) / float(hi_l - lo_l))
        if health == U32_NONE:
            a, b = sorted((lg.get("MinLevelHealth", 0), lg.get("MaxLevelHealth", 0)))
            health = (a + to_u32(f(rel * f(float(b - a))))) % (1 << 32)
            old.add("health")
        if mana == U32_NONE:
            a, b = sorted((lg.get("MinLevelMana", 0), lg.get("MaxLevelMana", 0)))
            mana = (a + to_u32(f(rel * f(float(b - a))))) % (1 << 32)
            old.add("mana")
        if armor == -1.0:
            armor = f(float(lg.get("Armor", 0)))
            old.add("armor")
        if not used_damage:
            mn, mx = f(lg.get("MinMeleeDmg", 0.0) * damage_multi), f(lg.get("MaxMeleeDmg", 0.0) * damage_multi)
            main = (mn, mx)
            off = (f(mn / 2.0), f(mx / 2.0)) if exp == "v" else (mn, mx)
            ranged = (f(lg.get("MinRangedDmg", 0.0) * damage_multi), f(lg.get("MaxRangedDmg", 0.0) * damage_multi))
            melee_ap, ranged_ap = f(float(lg.get("MeleeAttackPower", 0))), f(float(lg.get("RangedAttackPower", 0)))
            old.add("damage")
    health = to_u32(f(f(float(health)) * 1.0))          # health *= _GetHealthMod(rank), default rate 1
    health = max(health, 1)
    return Block(level, health, mana, armor, main, off, ranged, melee_ap, ranged_ap, stats, hm, pm, damage_multi,
                 frozenset(old))


# ------------------------------------------------------------------------------------------------ stat system

FINAL_FIELDS = ("health", "mana", "power", "armor", "melee_ap", "ranged_ap", "melee_min", "melee_max", "off_min",
                "off_max", "ranged_min", "ranged_max", "strength", "agility", "stamina", "intellect", "spirit")


def finals(exp: str, info: dict, b: Block) -> dict:
    """Final values of the creature stat system without auras (StatSystem.cpp, Unit.cpp), steady state."""
    cs = b.stats
    gs = tuple(float(to_u32(x)) for x in cs)            # SetStat(int32(value)); GetStat = float(uint32 field)
    out = {"strength": int(gs[0]), "agility": int(gs[1]), "stamina": int(gs[2]), "intellect": int(gs[3]),
           "spirit": int(gs[4])}
    power = POWER_OF_CLASS.get(info["UnitClass"], "mana")
    regen = bool(info.get("RegenerateStats", 0) & REGEN_FLAG_POWER)
    # max health (Creature::UpdateMaxHealth)
    diff = f(health_bonus(gs[2]) - health_bonus(cs[2]))
    v = f(0.0 + f(float(b.health)))
    v = f(v * f(1.0 * b.hm))
    v = f(v + f(0.0 + f(diff * b.hm)))
    out["health"] = to_u32(cround(max(v, 1.0)))
    # max mana (Unit::UpdateMaxPower(POWER_MANA)); w: SetCreateMana(0) without power regeneration
    create = b.mana if (exp != "w" or regen) else 0
    bonus = mana_bonus(gs[3]) if create > 0 else 0.0
    v = f(f(0.0 + f(float(create))) * 1.0)
    v = f(v + f(0.0 + bonus))
    v = f(v * (b.pm if power == "mana" else 1.0))
    out["mana"] = to_u32(cround(v))
    # max power of a non-mana power type (rage: 0; energy: base value + create power)
    if power == "energy":
        base = 0.0 if exp == "w" else (100.0 if regen else 0.0)
        cp = 100.0 if exp == "w" else 0.0
        out["power"] = to_u32(cround(f(f(f(base + cp) * 1.0) * b.pm)))
    else:
        out["power"] = 0
    # armor (Creature::UpdateArmor, GetTotalResistanceValue)
    dyn = f(0.0 + f(gs[1] * 2.0))
    v = f(f(f(0.0 + b.armor) * 1.0) + dyn)
    out["armor"] = to_i32(max(v, 0.0))
    # attack power (Creature::UpdateAttackPowerAndDamage)
    cl = info["UnitClass"]
    if cl == 8:
        val = f(gs[0] - cs[0])
    elif cl == 4:
        val = f(f(f(gs[0] - cs[0]) + gs[1]) - cs[1])
    else:
        val = f(f(gs[0] - cs[0]) * 2.0)
    out["melee_ap"] = ap = to_i32(f(f(val + f(b.melee_ap * b.dm)) * 1.0))
    val = f(gs[1] - cs[1])
    out["ranged_ap"] = rap = to_i32(f(f(val + f(b.ranged_ap * b.dm)) * 1.0))

    # physical damage (Creature::UpdateDamagePhysical, GetTotalAttackPowerValue: a negative AP counts 0)
    def dmg(a: int, w: float, pct: float) -> float:
        tap = 0.0 if a < 0 else f(float(a) * f(1.0 + 0.0))
        base = f(0.0 + f(tap / 14.0))
        return f(f(f(f(f(base + f(f(w * 1.0) * b.dm)) * 1.0) + 0.0) * pct) * 1.0)
    out["melee_min"], out["melee_max"] = dmg(ap, b.main[0], 1.0), dmg(ap, b.main[1], 1.0)
    out["off_min"], out["off_max"] = dmg(ap, b.off[0], 0.5), dmg(ap, b.off[1], 0.5)
    out["ranged_min"], out["ranged_max"] = dmg(rap, b.ranged[0], 1.0), dmg(rap, b.ranged[1], 1.0)
    return out


def stats(exp: str, info: dict, table: ClsTable, level: int, legacy: dict | None = None) -> dict:
    """Final stats the core of `exp` gives the creature at `level` (info from load_fix)."""
    return finals(exp, info, select_level(exp, info, level, table, legacy))


# ------------------------------------------------------------------------------------------------ cmdb semantics

def interpolate(a: int, b: int, level: int, lo_l: int, hi_l: int) -> int:
    """Old-format value between the two ends (Creature::SelectLevel: min / max of the two, rellevel in float)."""
    a, b = sorted((a, b))
    rel = 0.0 if hi_l == lo_l else f(float(level - lo_l) / float(hi_l - lo_l))
    return (a + to_u32(f(rel * f(float(b - a))))) % (1 << 32)


def normalize(fld: str, value) -> float | int:
    """A final value as the float32 stat system can hold it."""
    if fld in ("health", "mana", "power"):
        return to_u32(cround(f(float(value))))
    if fld in ("melee_min", "melee_max", "off_min", "off_max", "ranged_min", "ranged_max"):
        return f(float(value))
    return to_i32(f(float(value)))


def reference(exp: str, info: dict, table: ClsTable, override: dict | None, level: int) -> dict:
    """Final stats with creature_cls_override applied (cmdb semantics, see the module docstring)."""
    out = stats(exp, info, table, level)
    ov = {k: v for k, v in (override or {}).items() if k in OVERRIDE and v is not None}
    if not ov:
        return out
    lo_l, hi_l = info["MinLevel"], info["MaxLevel"]
    for fld, a, b in (("health", "health_min", "health_max"), ("mana", "mana_min", "mana_max")):
        if a in ov or b in ov:
            if lo_l == hi_l and (a in ov) != (b in ov):  # one level: the end given is the value
                va = vb = ov[a] if a in ov else ov[b]
            else:
                va = ov[a] if a in ov else stats(exp, info, table, lo_l)[fld]
                vb = ov[b] if b in ov else stats(exp, info, table, hi_l)[fld]
            out[fld] = normalize(fld, interpolate(int(va), int(vb), level, lo_l, hi_l))
    if "mana_min" in ov or "mana_max" in ov:
        if exp == "w" and not (info.get("RegenerateStats", 0) & REGEN_FLAG_POWER):
            out["mana"] = 0                              # w: no power regeneration -> no mana, whatever the source
    for k, v in ov.items():
        grp, fld = OVERRIDE[k]
        if grp in ("armor", "damage"):
            out[fld] = normalize(fld, v)
    if "melee_damage_min" in ov or "melee_damage_max" in ov:
        out["off_min"], out["off_max"] = f(out["melee_min"] * 0.5), f(out["melee_max"] * 0.5)
    return out


# ------------------------------------------------------------------------------------------------ projection

@dataclass
class Projection:
    exp: str
    columns: dict               # old-format creature_template values: the 4 selectors and the 11 old columns
    groups: frozenset           # groups sent to the fallback
    anchor: int                 # level whose CLS values fill the single-valued old columns of a switched group
    mismatches: list = field(default_factory=list)   # (level, field, reference, old core)


def _search_int(fn, target, guess: int, lo: int = 0, hi: int = (1 << 32) - 1, span: int = 6) -> int:
    """Integer x near `guess` with fn(x) == target (first found), else the closest."""
    best, best_d = None, None
    for d in sorted(range(-span, span + 1), key=abs):
        x = guess + d
        if x < lo or x > hi:
            continue
        got = fn(x)
        if got == target:
            return x
        dist = abs(got - target)
        if best_d is None or dist < best_d:
            best, best_d = x, dist
    return best if best is not None else min(max(guess, lo), hi)


def _next_float(x: float, up: bool) -> float:
    """Adjacent float32."""
    i = struct.unpack("<i", struct.pack("<f", x))[0]
    if x == 0.0:
        return struct.unpack("<f", struct.pack("<i", 1 if up else -2147483647))[0]
    i += (1 if up else -1) if x > 0 else (-1 if up else 1)
    return struct.unpack("<f", struct.pack("<i", i))[0]


def _search_float(fn, target: float, guess: float, span: int = 24) -> float:
    """float32 x near `guess` with fn(x) == target, else the closest."""
    x0 = f(guess)
    best, best_d = x0, abs(fn(x0) - target)
    if best_d == 0:
        return x0
    for up in (True, False):
        x = x0
        for _ in range(span):
            x = _next_float(x, up)
            d = abs(fn(x) - target)
            if d == 0:
                return x
            if d < best_d:
                best, best_d = x, d
    return best


def source_fallback(exp: str, info: dict, table: ClsTable) -> frozenset:
    """Groups the creature takes from the old columns WITHOUT any override, at one of its levels (`info` from load_fix):
    t/w Expansion -1 (no CLS) or a level without a valid CLS entry, a negative selector. Empty for a full-CLS creature."""
    out = set()
    for lv in range(info["MinLevel"], info["MaxLevel"] + 1):
        out |= select_level(exp, info, lv, table).old
    return frozenset(out)


def covered(override: dict | None) -> set:
    """Groups of which every creature_cls_override column is set (what a fallback of the source needs)."""
    ov = {k for k, v in (override or {}).items() if k in OVERRIDE and v is not None}
    return {g for g in GROUPS if all(k in ov for k, (gg, _) in OVERRIDE.items() if gg == g)}


def _guess(fn, target, x0, x1):
    """Inverse of a function linear in its old column (slope from two probes): the starting point of a search."""
    y0, y1 = fn(x0), fn(x1)
    slope = (y1 - y0) / (x1 - x0)
    return x0 if slope == 0 else x0 + (target - y0) / slope


def project(exp: str, info: dict, table: ClsTable, override: dict | None, legacy: dict | None = None,
            anchor: str = "min", check: bool = True) -> Projection:
    """Old-format values making the core of `exp` give reference(): the creature's own selectors and `legacy`
    (archive, unread) when nothing is overridden; else the fallback of the overridden groups (FALLBACK). Groups the
    source itself sends to the fallback (source_fallback: t/w Expansion -1) keep their selectors; only their old
    columns are solved (R-CLS-FALLBACK-KEPT gives back the source columns)."""
    ov = {k: v for k, v in (override or {}).items() if k in OVERRIDE and v is not None}
    cols = {s: info[s] for s in SELECTORS}
    cols.update({c: (legacy or {}).get(c, 0) for c in LEGACY})
    lo_l, hi_l = info["MinLevel"], info["MaxLevel"]
    level_a = lo_l if anchor == "min" else hi_l
    if not ov:
        return Projection(exp, cols, frozenset(), level_a)
    src = source_fallback(exp, info, table)
    groups = set(src)
    for k in ov:
        groups.update(FALLBACK[exp][OVERRIDE[k][0]][2])
    for g in groups - src:
        cols[FALLBACK[exp][g][0]] = -1.0
    if exp == "v" and "damage" in groups - src:
        cols["DamageMultiplier"] = 1.0                   # damage through ArmorMultiplier < 0, multiplier 1 (no AP sign flip)
    ref = {lv: reference(exp, info, table, ov, lv) for lv in {lo_l, hi_l, level_a}}

    def run(level: int, **changes) -> dict:
        c = {**cols, **changes}
        i2 = {**info, **{s: c[s] for s in SELECTORS}}
        return finals(exp, i2, select_level(exp, i2, level, table, c))

    def solve_int(fn, want, hi=(1 << 32) - 1, start=1):
        # probes > 0 (the mana bonus only applies to a value > 0) and, for a Max* column, above the Min* one
        g = _guess(fn, want, start, start + 1000) if want else 0
        return _search_int(fn, want, min(max(round(g), 0), hi), hi=hi)

    if "health" in groups:
        cols["MinLevelHealth"] = solve_int(lambda x: run(lo_l, MinLevelHealth=x, MaxLevelHealth=x)["health"],
                                           ref[lo_l]["health"])
        cols["MaxLevelHealth"] = solve_int(lambda x: run(hi_l, MaxLevelHealth=x)["health"], ref[hi_l]["health"],
                                           start=max(cols["MinLevelHealth"], 1))
    if "mana" in groups:
        cols["MinLevelMana"] = solve_int(lambda x: run(lo_l, MinLevelMana=x, MaxLevelMana=x)["mana"], ref[lo_l]["mana"])
        cols["MaxLevelMana"] = solve_int(lambda x: run(hi_l, MaxLevelMana=x)["mana"], ref[hi_l]["mana"],
                                         start=max(cols["MinLevelMana"], 1))
    if "armor" in groups:
        cols["Armor"] = solve_int(lambda x: run(level_a, Armor=x)["armor"], ref[level_a]["armor"])
    if "damage" in groups:
        r = ref[level_a]
        for col, fld in (("MeleeAttackPower", "melee_ap"), ("RangedAttackPower", "ranged_ap")):
            hi = 0xFFFF if col == "RangedAttackPower" else (1 << 32) - 1
            # t/w through a negative DamageMultiplier: AP field = -column x |multiplier|, only <= 0 reachable
            cols[col] = solve_int(lambda x, col=col, fld=fld: run(level_a, **{col: x})[fld], r[fld], hi)
        for col, fld in (("MinMeleeDmg", "melee_min"), ("MaxMeleeDmg", "melee_max"),
                         ("MinRangedDmg", "ranged_min"), ("MaxRangedDmg", "ranged_max")):
            fn = (lambda x, col=col, fld=fld: run(level_a, **{col: x})[fld])
            cols[col] = _search_float(fn, r[fld], _guess(fn, r[fld], 0.0, 1000.0))
    p = Projection(exp, cols, frozenset(groups), level_a)
    if check:
        p.mismatches = check_projection(exp, info, table, ov, p)
    return p


def old_core_stats(exp: str, info: dict, table: ClsTable, columns: dict, level: int) -> dict:
    """Final stats the core of `exp` gives a creature whose old-format row carries `columns`."""
    i2 = {**info, **{s: columns[s] for s in SELECTORS}}
    return finals(exp, i2, select_level(exp, i2, level, table, columns))


def check_projection(exp: str, info: dict, table: ClsTable, override: dict | None, p: Projection) -> list:
    """Every level of the creature: the old core on the projected row vs reference() (all final fields)."""
    out = []
    for lv in range(info["MinLevel"], info["MaxLevel"] + 1):
        want = reference(exp, info, table, override, lv)
        got = old_core_stats(exp, info, table, p.columns, lv)
        for k in FINAL_FIELDS:
            if want[k] != got[k]:
                out.append((lv, k, want[k], got[k]))
    return out
