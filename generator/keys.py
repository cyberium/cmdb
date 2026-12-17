"""Existence keys of every referenced entity, per expansion, read before any child is built.

A reference is kept for expansion e only if its target exists in the source of e
(D23: a row of mask m only points to entities present in every expansion of m).
Builders may still add keys (extended broadcast_text) or remove them (dropped spawns).
"""
from __future__ import annotations

from collections import defaultdict

from .reader import EXPS, Sources

# key set name -> SQL giving its keys in one source (world DB, spell DB attached as `spell`)
KEY_SQL = {
    "creature_template": "SELECT Entry FROM creature_template",
    "gameobject_template": "SELECT entry FROM gameobject_template WHERE type BETWEEN 0 AND 35",
    "item_template": "SELECT entry FROM item_template",
    "quest_template": "SELECT entry FROM quest_template",
    "spell": "SELECT Id FROM spell.spell_template",
    "creature": "SELECT guid FROM creature",
    "gameobject": "SELECT guid FROM gameobject",
    "page_text": "SELECT entry FROM page_text",
    "point_of_interest": "SELECT entry FROM points_of_interest",
    "npc_text": "SELECT ID FROM npc_text UNION SELECT Id FROM npc_text_broadcast_text",
    "broadcast_text": "SELECT Id FROM broadcast_text",
    "gossip_menu": "SELECT entry FROM gossip_menu UNION SELECT menu_id FROM gossip_menu_option",
    "string_id": "SELECT Id FROM string_id",
    "worldstate_expression": "SELECT Id FROM worldstate_expression",
    "world_safe_loc": "SELECT id FROM world_safe_locs",
    "battleground_template": "SELECT id FROM battleground_template",
    "areatrigger_teleport": "SELECT id FROM areatrigger_teleport",
    "game_event": "SELECT entry FROM game_event",
    "spawn_group": "SELECT Id FROM spawn_group",
    "creature_spawn_template": "SELECT Entry FROM creature_spawn_data_template",
    "instance_encounter": "SELECT Id FROM instance_dungeon_encounters",
    "spell_group": "SELECT Id FROM spell_group",
    "server_string": "SELECT entry FROM mangos_string",
    "loot_reference": "SELECT entry FROM reference_loot_template UNION SELECT entry FROM reference_loot_template_names",
    # personal lists get the id 1000000 + creature entry (R-LIST)
    "vendor_list": "SELECT entry FROM npc_vendor_template UNION SELECT 1000000 + entry FROM npc_vendor",
    "trainer_list": "SELECT entry FROM npc_trainer_template UNION SELECT 1000000 + entry FROM npc_trainer",
    "creature_equip_legacy": "SELECT entry FROM creature_equip_template",
}


class KeySets:
    """keys[name][e]: set of keys of entity `name` in expansion e."""

    def __init__(self, sources: Sources) -> None:
        self.sets: dict[str, dict[str, set]] = defaultdict(lambda: {e: set() for e in EXPS})
        for name, sql in KEY_SQL.items():
            for e in EXPS:
                self.sets[name][e] |= sources.keys(e, sql)

    def __getitem__(self, name: str) -> dict[str, set]:
        return self.sets[name]

    def has(self, name: str, e: str, key) -> bool:
        return key in self.sets[name][e]

    def union(self, name: str) -> list:
        """Every key of `name`, all expansions, sorted (identity tables)."""
        return sorted(set().union(*self.sets[name].values()))
