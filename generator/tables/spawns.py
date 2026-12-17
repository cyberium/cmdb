"""Spawns: creature and gameobject (Pattern A by guid), their addons, spawn templates, spawn groups.

Positions and rotations come from DECIMAL source columns: kept as written (no float32
quantisation), compared as float32 between expansions. Quaternions kept as stored (no canonical sign, D34).
"""
from __future__ import annotations

from .. import merge_entities as entities
from .. import merge_sets as sets
from ..normalize import same
from ..reader import EXPS

CREATURE_SRC = ["guid", "id", "map", "spawnMask", "phaseMask", "position_x", "position_y", "position_z", "orientation",
                "spawntimesecsmin", "spawntimesecsmax"]
GAMEOBJECT_SRC = CREATURE_SRC + ["rotation0", "rotation1", "rotation2", "rotation3"]


def _spawn(ctx, e, r, key_set, id_col, detail):
    """Common part of a creature / gameobject spawn; None if its template is absent (row dropped)."""
    tid = r["id"]
    if tid == 0:
        ctx.rule("R-NULL0", e, 1, f"{detail}.id = 0" + (" (spawn_entry / group)" if detail == "creature" else ""))
        tid = None
    elif tid not in ctx.keys[key_set][e]:
        ctx.rule("R-ORPHAN-ROW", e, 1, f"{detail}.id")
        ctx.keys[detail][e].discard(r["guid"])
        return None
    return {"guid": r["guid"], id_col: tid, "map_id": r["map"], "spawn_mask": r["spawnMask"], "phase_mask": r["phaseMask"],
            "pos_x": r["position_x"], "pos_y": r["position_y"], "pos_z": r["position_z"], "orientation": r["orientation"],
            "respawn_min_sec": r["spawntimesecsmin"], "respawn_max_sec": r["spawntimesecsmax"]}


def _canonical_quaternion(ctx, e, r) -> list:
    """The quaternion as the source stores it. q and -q are the same rotation, but not the same values sent to the
    client (v/t GAMEOBJECT_ROTATION floats, w packed rotation when w = 0): no canonical sign (D34, R-QUAT removed)."""
    return [r[f"rotation{i}"] for i in range(4)]


def _creatures(ctx) -> None:
    n = ctx.norm
    per = {}
    for e in EXPS:
        rows = (_spawn(ctx, e, r, "creature_template", "creature_id", "creature") for r in ctx.src.fetch(e, "creature", CREATURE_SRC))
        per[e] = {d["guid"]: d for d in rows if d}
    entities.write(ctx, "creature", per, "guid")
    sets.write(ctx, "creature_spawn_entry", n.rows("creature_spawn_entry", {
        "guid": ("guid", n.need("creature", "creature_spawn_entry.guid")),
        "creature_id": ("entry", n.need("creature_template", "creature_spawn_entry.entry"))}))
    sets.write(ctx, "creature_conditional_spawn", n.rows("creature_conditional_spawn", {
        "guid": ("Guid", n.need("creature", "creature_conditional_spawn.Guid")),
        "alliance_creature_id": ("EntryAlliance", n.opt("creature_template", "conditional.EntryAlliance")),
        "horde_creature_id": ("EntryHorde", n.opt("creature_template", "conditional.EntryHorde")),
        "comment": ("Comments", n.ntext("conditional.Comments"))}))
    addons = {e: [] for e in EXPS}
    auras = {e: [] for e in EXPS}
    for e in EXPS:
        for r in ctx.src.fetch(e, "creature_addon", ["guid", "mount", "stand_state", "sheath_state", "emote", "moveflags", "pvp_flags", "auras"]):
            if r["guid"] not in ctx.keys["creature"][e]:
                ctx.rule("R-ORPHAN-ROW", e, 1, "creature_addon.guid")
                continue
            addons[e].append({"guid": r["guid"], "mount_display_id": r["mount"], "stand_state": r["stand_state"],
                              "sheath_state": r["sheath_state"], "emote_id": r["emote"],
                              "move_flags": ctx.flags.value("creature_spawn_addon.move_flags", e, r),
                              "pvp_flags": ctx.flags.value("creature_spawn_addon.pvp_flags", e, r)})
            for sp in (r["auras"] or "").split():
                if int(sp) in ctx.keys["spell"][e]:
                    auras[e].append({"guid": r["guid"], "spell_id": int(sp)})
                else:
                    ctx.rule("R-ORPHAN-ROW", e, 1, "creature_addon.auras")
    sets.write(ctx, "creature_spawn_addon", addons)
    sets.write(ctx, "creature_spawn_aura", auras)
    _spawn_templates(ctx)
    sets.write(ctx, "creature_spawn_data", n.rows("creature_spawn_data", {
        "guid": ("Guid", n.need("creature", "creature_spawn_data.Guid")),
        "creature_spawn_template_id": ("Id", n.need("creature_spawn_template", "creature_spawn_data.Id"))}))
    sets.write(ctx, "creature_spawn_gossip", n.rows("npc_gossip", {
        "guid": ("npc_guid", n.need("creature", "npc_gossip.npc_guid")), "npc_text_id": ("textid", n.need("npc_text", "npc_gossip.textid"))}))
    sets.write(ctx, "creature_battleground", n.rows("creature_battleground", {
        "guid": ("guid", n.need("creature", "creature_battleground.guid")), "event_1": ("event1", same), "event_2": ("event2", same)}))


def _anim_progress(ctx):
    """R-ANIMPROGRESS: 1.12 / 2.4.3 animprogress is a percentage (GO_ANIMPROGRESS_DEFAULT 100, uint32 field), 3.3.5a a
    byte (0xFF, GAMEOBJECT_BYTES_1): one unit, the byte. 0..100 -> (255 p + 50) // 100 (injective: steps of 2.55);
    above 100 (outside the percentage) -> p + 155 (>= 256, disjoint from the first range), reported by R-CLAMP."""
    def fn(v, e, r):
        if e == "w" or v is None:
            return v
        if v > 100:
            ctx.rule("R-CLAMP", e, 1, "gameobject_addon.animprogress > 100")      # outside the percentage
            new = v + 155
        else:
            new = (255 * v + 50) // 100
        if new != v:
            ctx.rule("R-ANIMPROGRESS", e, 1, "gameobject_addon.animprogress")
        return new
    return fn


def _spawn_templates(ctx) -> None:
    """creature_spawn_data_template: -1 / 0 mean 'inherit from the creature template'."""
    n, flags, ids = ctx.norm, ctx.flags, ctx.ids
    sets.identity(ctx, "creature_spawn_template", "creature_spawn_template")

    def inherit(neg, col):
        def fn(v, e, r):
            if v == neg:
                ctx.rule("R-NULL0", e, 1, f"creature_spawn_data_template.{col}")     # sentinel: inherit -> NULL
                return None
            return v
        return fn

    def inherit_flags(dom, col):
        conv = flags.fn(dom)

        def fn(v, e, r):
            if v == -1:                                          # -1 = inherit -> NULL (registry null_value)
                ctx.rule("R-NULL0", e, 1, f"creature_spawn_data_template.{col}")
            return conv(v, e, r)
        return fn

    def eqmode(v, e, r):
        if v < -1 or (v > 0 and not ids.has_equip(e, v)):
            # no equipment row: Creature::LoadEquipment() returns before changing anything, exactly like 0 (D34)
            ctx.rule("R-ORPHAN-REF", e, 1, "spawn_template.EquipmentId")
            return "none"
        if v in (-1, 0):
            ctx.rule("R-EQUIP-MODE", e, 1, "creature_spawn_data_template.EquipmentId")
        return "inherit" if v == -1 else "none" if v == 0 else "set"
    sets.write(ctx, "creature_spawn_template_version", n.rows("creature_spawn_data_template", {
        "creature_spawn_template_id": ("Entry", same),
        "npc_flags": ("NpcFlags", inherit_flags("creature_spawn_template_version.npc_flags", "NpcFlags")),
        "unit_flags": ("UnitFlags", inherit_flags("creature_spawn_template_version.unit_flags", "UnitFlags")),
        "faction": ("Faction", inherit(0, "Faction")), "display_id": ("ModelId", inherit(0, "ModelId")),
        "equipment_mode": ("EquipmentId", eqmode),
        "equipment_id": ("EquipmentId", lambda v, e, r: ids.equip_of[(e, v)] if v > 0 and ids.has_equip(e, v) else None),
        "cur_health": ("CurHealth", same), "cur_mana": ("CurMana", same), "spawn_flags": ("SpawnFlags", flags.fn("creature_spawn_template_version.spawn_flags")),
        "string_id": ("StringId", n.opt("string_id", "spawn_template.StringId")), "name": ("Name", n.ntext("spawn_template.Name"))}))


def _gameobjects(ctx) -> None:
    n = ctx.norm
    per = {}
    for e in EXPS:
        rows = {}
        for r in ctx.src.fetch(e, "gameobject", GAMEOBJECT_SRC):
            d = _spawn(ctx, e, r, "gameobject_template", "gameobject_id", "gameobject")
            if d:
                d["rotation_0"], d["rotation_1"], d["rotation_2"], d["rotation_3"] = _canonical_quaternion(ctx, e, r)
                rows[r["guid"]] = d
        per[e] = rows
    entities.write(ctx, "gameobject", per, "guid")
    sets.write(ctx, "gameobject_spawn_entry", n.rows("gameobject_spawn_entry", {
        "guid": ("guid", n.need("gameobject", "gameobject_spawn_entry.guid")),
        "gameobject_id": ("entry", n.need("gameobject_template", "gameobject_spawn_entry.entry"))}))
    sets.write(ctx, "gameobject_spawn_addon", n.rows("gameobject_addon", {
        "guid": ("guid", n.need("gameobject", "gameobject_addon.guid")), "anim_progress": ("animprogress", _anim_progress(ctx)), "go_state": ("state", same),
        "string_id": ("StringId", n.opt("string_id", "gameobject_addon.StringId")),
        **{f"path_rotation_{i}": (f"path_rotation{i}", same) for i in range(4)}}),
        defaults={f"path_rotation_{i}": 0.0 for i in range(4)})
    sets.write(ctx, "gameobject_battleground", n.rows("gameobject_battleground", {
        "guid": ("guid", n.need("gameobject", "gameobject_battleground.guid")), "event_1": ("event1", same), "event_2": ("event2", same)}))


def _spawn_groups(ctx) -> None:
    n = ctx.norm
    sets.identity(ctx, "spawn_group", "spawn_group")
    sets.write(ctx, "spawn_group_version", n.rows("spawn_group", {
        "spawn_group_id": ("Id", same), "name": ("Name", same), "group_type": ("Type", same), "max_count": ("MaxCount", same),
        # a condition id despite its name (IsConditionSatisfied(m_entry.WorldStateCondition)): re-allocated like every
        # condition reference (R-COND); copying it raw pointed at another condition in cmdb
        "condition_id": ("WorldState", n.condition("spawn_group.WorldState")),
        "worldstate_expression_id": ("WorldStateExpression", n.opt("worldstate_expression", "spawn_group.WorldStateExpression")),
        "flags": ("Flags", ctx.flags.fn("spawn_group_version.flags")), "string_id": ("StringId", n.opt("string_id", "spawn_group.StringId")),
        "respawn_override_min_sec": ("RespawnOverrideMin", n.nullz("spawn_group.RespawnOverrideMin")),
        "respawn_override_max_sec": ("RespawnOverrideMax", n.nullz("spawn_group.RespawnOverrideMax"))}))
    sg = n.need("spawn_group", "spawn_group child")
    sets.write(ctx, "spawn_group_entry", n.rows("spawn_group_entry", {
        "spawn_group_id": ("Id", sg), "entry": ("Entry", same), "min_count": ("MinCount", same),
        "max_count": ("MaxCount", same), "chance": ("Chance", same)}))
    sets.write(ctx, "spawn_group_spawn", n.rows("spawn_group_spawn", {
        "spawn_group_id": ("Id", sg), "guid": ("Guid", same), "slot_id": ("SlotId", same), "chance": ("Chance", same)}))
    sets.write(ctx, "spawn_group_formation", n.rows("spawn_group_formation", {
        "spawn_group_id": ("Id", sg), "formation_type": ("FormationType", same), "formation_spread": ("FormationSpread", same),
        "formation_options": ("FormationOptions", same), "comment": ("Comment", n.ntext("formation.Comment"))}))
    sets.write(ctx, "spawn_group_link", n.rows("spawn_group_linked_group", {"spawn_group_id": ("Id", sg), "linked_spawn_group_id": ("LinkedId", sg)}))
    sets.write(ctx, "spawn_group_squad", n.rows("spawn_group_squad", {
        "spawn_group_id": ("Id", sg), "squad_id": ("SquadId", same), "guid": ("Guid", same), "entry": ("Entry", same)}))
    _spawn_group_orphans(ctx)


# polymorphic references of a spawn group, by the group's Type (0 creature, else gameobject): (table, column, targets)
SG_REFS = (("spawn_group_spawn", "Guid", ("creature", "gameobject")),
           ("spawn_group_entry", "Entry", ("creature_template", "gameobject_template")),
           ("spawn_group_squad", "Guid", ("creature", "gameobject")),
           ("spawn_group_squad", "Entry", ("creature_template", "gameobject_template")))


def _spawn_group_orphans(ctx) -> None:
    """A member or entry whose target (creature or gameobject, by the group type of its expansion) is absent from the
    same expansion of the source is kept as is (D35, D49): the core of that expansion skips it ('Invalid
    spawn_group_spawn guid. Skipping.'), exactly as with the source. Counted R-ORPHAN-KEPT; the auditor checks it."""
    for e in EXPS:
        if not ctx.src.has_table(e, "spawn_group"):
            continue
        gtype = {r["Id"]: r["Type"] for r in ctx.src.fetch(e, "spawn_group", ["Id", "Type"])}
        for table, col, targets in SG_REFS:
            if not ctx.src.has_table(e, table) or col not in ctx.src.cols(e, table):
                continue
            for r in ctx.src.fetch(e, table, ["Id", col]):
                v = r[col]
                if r["Id"] not in gtype or not v:
                    continue
                target = targets[0] if gtype[r["Id"]] == 0 else targets[1]
                if v not in ctx.keys[target][e]:
                    ctx.rule("R-ORPHAN-KEPT", e, 1, f"{table}.{col.lower()}")


def build(ctx) -> None:
    _creatures(ctx)
    _gameobjects(ctx)
    _spawn_groups(ctx)
