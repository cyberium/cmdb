"""Spawn groups, conditions and the small flag columns kept as is (identity domains)."""
from .model import Field, domain

VTW = "vtw"


def _all(table: str, column: str, exps: str = VTW, **kw) -> dict[str, list[Field]]:
    return {e: [Field(table, column, **kw)] for e in exps}


SPAWN_GROUP_FLAGS = domain("spawn_group_version.flags", fields=_all("spawn_group", "Flags"),
                           enums={e: ("CreatureGroupFlags", "SpawnGroupFlags") for e in VTW},
                           client="server only (cmangos SpawnGroupFlags + CreatureGroupFlags)", rows="""
# sem name                  v  t  w  status  meaning
0  aggro_together           0  0  0  mapped  Creature groups: the members aggro together {CREATURE_GROUP_AGGRO_TOGETHER}
1  respawn_together         1  1  1  mapped  Creature groups: the members respawn together {CREATURE_GROUP_RESPAWN_TOGETHER}
2  evade_together           2  2  2  mapped  Creature groups: the members evade together {CREATURE_GROUP_EVADE_TOGETHER}
3  despawn_on_cond_fail     3  3  3  mapped  Despawn the group when its condition fails {SPAWN_GROUP_DESPAWN_ON_COND_FAIL}
4  formation_mirroring      4  4  4  mapped  Creature groups: mirror positions on linear paths {CREATURE_GROUP_FORMATION_MIRRORING}
""")
CONDITION_FLAGS = domain("conditions.flags", fields=_all("conditions", "flags"), enums={e: ("ConditionFlags",) for e in VTW},
                         prefix="CONDITION_FLAG_", client="server only", rows="""
0  reverse_result  0  0  0  mapped  Negates the result
1  swap_targets    1  1  1  mapped  Swaps source and target
""")
UNIT_CONDITION_FLAGS = domain("unit_condition.flags", fields=_all("unit_condition", "Flags"),
                              enums={e: ("UnitConditionFlags",) for e in VTW}, prefix="UNIT_CONDITION_FLAG_",
                              client="server only", rows="""
0  or  0  0  0  mapped  Sub-conditions combined with OR instead of AND {UNIT_CONDITION_FLAG_OR}
""")
SPELLCLICK_CAST_FLAGS = domain("npc_spellclick_spell.cast_flags",
                               fields={"v": [Field("npc_spellclick_spells", "cast_flags")],
                                       "w": [Field("npc_spellclick_spells", "cast_flags")]},
                               client="server only (WorldSession::HandleSpellClick, raw 0x1 / 0x2, no enum); no table in t",
                               rows="""
0  caster_is_clicker  0  -  0  mapped  The clicking player casts (else the creature) {-}
1  target_is_clicker  1  -  1  mapped  The clicking player is the target (else the creature) {-}
""")
# Retail data mirrors with no enumerator: bit k kept as is (identity), meaning unknown.
POI_FLAGS = domain("point_of_interest_version.flags", fields=_all("points_of_interest", "flags"),
                   client="SMSG_GOSSIP_POI flags: sent as is (PlayerMenu::SendPointOfInterest), retail values",
                   rows="\n".join(f"{b} bit_{b} {b} {b} {b} client_only Retail POI flag 0x{1 << b:x}, meaning unknown {{-}}"
                                  for b in range(32)))
BROADCAST_TEXT_FLAGS = domain("broadcast_text_version.flags", fields=_all("broadcast_text", "Flags"),
                              client="none: BroadcastText.Flags is a retail data mirror, read by no core (commented out in ObjectMgr.h)",
                              rows="\n".join(f"{b} bit_{b} {b} {b} {b} client_only Retail BroadcastText flag 0x{1 << b:x}, read by no core {{-}}"
                                             for b in range(32)))
# Warden: the build bits differ per expansion (v: 3 Windows builds + Mac 1.12.1; t/w: Windows + Mac).
WARDEN_FLAGS = domain("warden_scan.flags", fields=_all("warden_scans", "flags"), enums={e: ("ScanFlags",) for e in VTW},
                      client="server only (anticheat Warden scans: which client builds a scan applies to)", rows="""
# sem name              v   t   w   status    meaning
0   from_database       0   0   0   derived   Set when loaded from the database (runtime) {FromDatabase}
1   win_main_build      1   1   1   mapped    Windows client of the expansion: 1.12.1 5875 / 2.4.3 8606 / 3.3.5a 12340 {v:WinBuild5875 t:WinBuild8606 w:WinBuild12340}
2   mac_main_build      4   2   2   mapped    Mac client of the expansion: 1.12.1 / 2.4.3 / 3.3.5a (v: 0x10, t/w: 0x4) {v:MacBuild5875 t:MacBuild8606 w:MacBuild12340}
3   win_build_6005      2   -   -   mapped    Windows 1.12.2 6005 (v: 0x4) {v:WinBuild6005}
4   win_build_6141      3   -   -   mapped    Windows 1.12.3 6141 (v: 0x8) {v:WinBuild6141}
5   initial_login       5   5   5   mapped    Scan when the session is created {InitialLogin}
6   in_world            6   6   6   mapped    Scan while in the world {InWorld}
7   advanced_scan       7   7   7   mapped    Not sent to low-level players {AdvancedScan}
""")
ELIXIR_MASK = domain("spell.elixir_mask", fields=_all("spell_elixir", "mask"), nullable=True,  # NULL: no spell_elixir row
                     client="server only (#define ELIXIR_*_MASK in SpellMgr.h, same in the three cores)", rows="""
0  battle     0  0  0  mapped  Battle elixir {-}
1  guardian   1  1  1  mapped  Guardian elixir (battle + guardian = flask) {-}
2  unstable   2  2  2  mapped  Unstable elixir (2.x) {-}
3  shattrath  3  3  3  mapped  Shattrath flask (2.x) {-}
4  well_fed   4  4  4  mapped  Well fed (foods with SPELLFAMILY_POTION) {-}
""")

DOMAINS = [SPAWN_GROUP_FLAGS, CONDITION_FLAGS, UNIT_CONDITION_FLAGS, SPELLCLICK_CAST_FLAGS, POI_FLAGS,
           BROADCAST_TEXT_FLAGS, WARDEN_FLAGS, ELIXIR_MASK]
