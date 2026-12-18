"""World: instances, encounters, area triggers, graveyards, battlegrounds, teleports, weather, taxis,
transports, game events."""
from __future__ import annotations

from .. import merge_sets as sets
from ..normalize import same
from ..reader import EXPS

SEASONS = ("spring", "summer", "fall", "winter")


def _instances(ctx) -> None:
    n = ctx.norm
    sets.write(ctx, "instance_template", n.rows("instance_template", {
        "map_id": ("map", same), "parent_map_id": ("parent", same), "level_min": ("levelMin", same), "level_max": ("levelMax", same),
        "max_players": ("maxPlayers", same), "reset_delay_days": ("reset_delay", same), "mount_allowed": ("mountAllowed", n.boolv("instance_template.mountAllowed", positive=False))}))
    # 1.12 only: the 2.4.3 / 3.3.5a cores read the ghost entrance from Map.dbc (no such columns in their sources)
    sets.write(ctx, "instance_ghost_entrance", {e: [] if "ghostEntranceMap" not in ctx.src.cols(e, "instance_template") else rows
                                                for e, rows in n.rows("instance_template", {
        "map_id": ("map", same), "ghost_map_id": ("ghostEntranceMap", same), "pos_x": ("ghostEntranceX", same),
        "pos_y": ("ghostEntranceY", same)}).items()})
    sets.write(ctx, "instance_access", n.rows("access_requirement", {
        "map_id": ("mapId", same), "difficulty": ("difficulty", same), "level_min": ("level_min", same), "level_max": ("level_max", same),
        "item_level": ("item_level", same), "item_id": ("item", n.opt("item_template", "access_requirement.item")),
        "item_2_id": ("item2", n.opt("item_template", "access_requirement.item2")),
        "quest_done_alliance_id": ("quest_done_A", n.opt("quest_template", "access_requirement.quest_done_A")),
        "quest_done_horde_id": ("quest_done_H", n.opt("quest_template", "access_requirement.quest_done_H")),
        "completed_achievement_id": ("completed_achievement", n.nullz("access_requirement.completed_achievement")),
        "quest_failed_text": ("quest_failed_text", n.ntext("access_requirement.quest_failed_text")),
        "comment": ("comment", n.ntext("access_requirement.comment"))}))
    sets.identity(ctx, "instance_encounter", "instance_encounter")
    per = {e: [] for e in EXPS}
    for e in EXPS:   # instance_encounters (credit) folded into the DungeonEncounter rows
        ie = {r["entry"]: r for r in ctx.src.fetch(e, "instance_encounters", ["entry", "creditType", "creditEntry", "lastEncounterDungeon"])}
        for r in ctx.src.fetch(e, "instance_dungeon_encounters", ["Id", "MapId", "Difficulty", "EncounterData", "EncounterIndex",
                                                                  "CompleteWorldStateID", "EncounterName", "SpellIconID"]):
            x = ie.pop(r["Id"], None)
            per[e].append({"instance_encounter_id": r["Id"], "map_id": r["MapId"], "difficulty": r["Difficulty"],
                           "encounter_data": r["EncounterData"], "encounter_index": r["EncounterIndex"],
                           "complete_worldstate_id": r["CompleteWorldStateID"], "name": r["EncounterName"],
                           "spell_icon_id": r["SpellIconID"], "credit_type": x["creditType"] if x else None,
                           "credit_entry": x["creditEntry"] if x else None,
                           "last_encounter_dungeon": x["lastEncounterDungeon"] if x else None})
        if ie:
            ctx.rule("R-ORPHAN-ROW", e, len(ie), "instance_encounters without DungeonEncounter")
    sets.write(ctx, "instance_encounter_version", per)


def _locations(ctx) -> None:
    n = ctx.norm
    sets.identity(ctx, "areatrigger_teleport", "areatrigger_teleport")
    sets.write(ctx, "areatrigger_teleport_version", n.rows("areatrigger_teleport", {
        "areatrigger_teleport_id": ("id", same), "name": ("name", n.ntext("areatrigger_teleport.name")),
        "required_level": ("required_level", same),
        "required_item_id": ("required_item", n.opt("item_template", "at.required_item")),
        "required_item_2_id": ("required_item2", n.opt("item_template", "at.required_item2")),
        "heroic_key_id": ("heroic_key", n.opt("item_template", "at.heroic_key")),
        "heroic_key_2_id": ("heroic_key2", n.opt("item_template", "at.heroic_key2")),
        "required_quest_id": ("required_quest_done", n.opt("quest_template", "at.required_quest_done")),
        "required_quest_heroic_id": ("required_quest_done_heroic", n.opt("quest_template", "at.required_quest_done_heroic")),
        "target_map_id": ("target_map", same), "target_x": ("target_position_x", same), "target_y": ("target_position_y", same),
        "target_z": ("target_position_z", same), "target_orientation": ("target_orientation", same),
        "condition_id": ("condition_id", n.condition("areatrigger_teleport.condition_id")),
        "failed_text": ("status_failed_text", n.ntext("at.status_failed_text"))}),
        defaults={"heroic_key_id": None, "heroic_key_2_id": None, "required_quest_heroic_id": None, "failed_text": None})
    sets.write(ctx, "areatrigger_tavern", n.rows("areatrigger_tavern", {"areatrigger_id": ("id", same), "name": ("name", n.ntext("tavern.name"))}))
    sets.identity(ctx, "world_safe_loc", "world_safe_loc")
    sets.write(ctx, "world_safe_loc_version", n.rows("world_safe_locs", {
        "world_safe_loc_id": ("id", same), "map_id": ("map", same), "pos_x": ("x", same), "pos_y": ("y", same), "pos_z": ("z", same),
        "orientation": ("o", same), "name": ("name", n.ntext("wsl.name"))}))
    sets.write(ctx, "graveyard_zone", n.rows("game_graveyard_zone", {
        "world_safe_loc_id": ("id", n.need("world_safe_loc", "game_graveyard_zone.id")), "ghost_zone_id": ("ghost_loc", same),
        "link_kind": ("link_kind", same), "faction": ("faction", same)}))
    sets.identity(ctx, "battleground_template", "battleground_template")
    sets.write(ctx, "battleground_template_version", n.rows("battleground_template", {
        "battleground_template_id": ("id", same), "min_players_per_team": ("MinPlayersPerTeam", same),
        "max_players_per_team": ("MaxPlayersPerTeam", same), "min_level": ("MinLvl", same), "max_level": ("MaxLvl", same),
        "alliance_start_loc_id": ("AllianceStartLoc", n.opt("world_safe_loc", "bg.AllianceStartLoc")),
        "horde_start_loc_id": ("HordeStartLoc", n.opt("world_safe_loc", "bg.HordeStartLoc")),
        "start_max_dist": ("StartMaxDist", same), "player_skin_loot_id": ("PlayerSkinReflootId", n.nullz("bg.PlayerSkinReflootId"))}))
    sets.write(ctx, "battlemaster", n.rows("battlemaster_entry", {
        "creature_id": ("entry", n.need("creature_template", "battlemaster_entry.entry")),
        "battleground_template_id": ("bg_template", n.need("battleground_template", "battlemaster_entry.bg_template"))}))
    sets.write(ctx, "battleground_event", n.rows("battleground_events", {
        "map_id": ("map", same), "event_1": ("event1", same), "event_2": ("event2", same),
        "description": ("description", n.ntext("bg_events.description"))}))
    sets.write(ctx, "game_tele", n.rows("game_tele", {
        "id": ("id", same), "name": ("name", same), "map_id": ("map", same), "pos_x": ("position_x", same),
        "pos_y": ("position_y", same), "pos_z": ("position_z", same), "orientation": ("orientation", same)}))
    per = {e: [] for e in EXPS}
    for e in EXPS:
        for r in ctx.src.fetch(e, "game_weather", ["zone"] + [f"{s}_{w}_chance" for s in SEASONS for w in ("rain", "snow", "storm")]):
            for s in SEASONS:
                per[e].append({"zone_id": r["zone"], "season": s, "rain_chance": r[f"{s}_rain_chance"],
                               "snow_chance": r[f"{s}_snow_chance"], "storm_chance": r[f"{s}_storm_chance"]})
    sets.write(ctx, "game_weather", per)
    sets.write(ctx, "taxi_shortcut", n.rows("taxi_shortcuts", {
        "path_id": ("pathid", same), "takeoff_node": ("takeoff", same), "landing_node": ("landing", same),
        "comment": ("comments", n.ntext("taxi.comments"))}))
    sets.write(ctx, "transport", n.rows("transports", {
        "gameobject_id": ("entry", n.need("gameobject_template", "transports.entry")), "name": ("name", n.ntext("transports.name")),
        "period_ms": ("period", same)}))


def _events(ctx) -> None:
    n = ctx.norm
    sets.identity(ctx, "game_event", "game_event")
    per = {e: [] for e in EXPS}
    for e in EXPS:   # game_event_time folded into the event rows
        tm = {r["entry"]: r for r in ctx.src.fetch(e, "game_event_time", ["entry", "start_time", "end_time"])}
        for r in ctx.src.fetch(e, "game_event", ["entry", "schedule_type", "occurence", "length", "holiday", "linkedTo", "EventGroup", "description"]):
            t = tm.pop(r["entry"], None)
            per[e].append({"game_event_id": r["entry"], "schedule_type": r["schedule_type"], "occurrence_min": r["occurence"],
                           "length_min": r["length"], "holiday_id": r["holiday"], "linked_to": r["linkedTo"], "event_group": r["EventGroup"],
                           "start_time": t["start_time"] if t else None, "end_time": t["end_time"] if t else None,
                           "description": n.txt(r["description"], e, "game_event.description")})
        if tm:
            ctx.rule("R-ORPHAN-ROW", e, len(tm), "game_event_time without game_event")
    sets.write(ctx, "game_event_version", per)
    for tbl, key in (("game_event_creature", "creature"), ("game_event_gameobject", "gameobject")):
        per = {e: [] for e in EXPS}
        for e in EXPS:   # event < 0: spawned outside the event (despawn during it), R-SIGN
            for r in ctx.src.fetch(e, tbl, ["guid", "event"]):
                ev = abs(r["event"])
                if r["guid"] not in ctx.keys[key][e] or ev not in ctx.keys["game_event"][e]:
                    ctx.rule("R-ORPHAN-ROW", e, 1, tbl)
                    continue
                if r["event"] < 0:
                    ctx.rule("R-SIGN", e, 1, f"{tbl}.event < 0")
                per[e].append({"guid": r["guid"], "game_event_id": ev, "despawn": 1 if r["event"] < 0 else 0})
        sets.write(ctx, tbl, per)
    sets.write(ctx, "game_event_creature_data", n.rows("game_event_creature_data", {
        "guid": ("guid", n.need("creature", "game_event_creature_data.guid")),
        "game_event_id": ("event", n.need("game_event", "game_event_creature_data.event")),
        "creature_id": ("entry_id", n.opt("creature_template", "gecd.entry_id")), "display_id": ("modelid", same),
        "equipment_id": ("equipment_id", lambda v, e, r: n.equip(v, e, "gecd.equipment_id")),
        "spell_start_id": ("spell_start", n.opt("spell", "gecd.spell_start")), "spell_end_id": ("spell_end", n.opt("spell", "gecd.spell_end")),
        "vendor_list_id": ("vendor_id", n.opt("vendor_list", "gecd.vendor_id"))}), defaults={"vendor_list_id": None})
    sets.write(ctx, "game_event_quest", n.rows("game_event_quest", {
        "quest_id": ("quest", n.need("quest_template", "game_event_quest.quest")),
        "game_event_id": ("event", n.need("game_event", "game_event_quest.event"))}))
    sets.write(ctx, "game_event_mail", n.rows("game_event_mail", {
        "game_event_id": ("event", n.need("game_event", "game_event_mail.event")), "race_mask": ("raceMask", ctx.flags.fn("game_event_mail.race_mask")),
        "quest_id": ("quest", same), "mail_template_id": ("mailTemplateId", same),
        "sender_creature_id": ("senderEntry", n.need("creature_template", "game_event_mail.senderEntry"))}))


def build(ctx) -> None:
    _instances(ctx)
    _locations(ctx)
    _events(ctx)
