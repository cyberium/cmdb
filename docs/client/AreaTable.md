# AreaTable (game client file)

`AreaTable.dbc` is a file of the game client, not of the database. It lists the zones of the world (Elwynn Forest, Orgrimmar, a dungeon…) and the smaller areas inside them (Goldshire in Elwynn Forest). The database only stores the number of a zone or an area.

**Used by:**

- [`spell_area.area_id`](../tables/spell_area.md#when-a-row-fits), [`area_group.area_id_1` to `area_id_6`](../tables/spell_area.md#area_group), [`spell.area_id`](../tables/spell.md#requirements) (TBC).
- [`graveyard_zone.ghost_zone_id`](../tables/world_safe_loc.md#graveyard_zone) when `link_kind` is 0.
- [`game_weather.zone_id`](../tables/game_weather.md).
- [`item_template.area_id`](../tables/item_template.md#who-can-use-it).
- The loot of kind `fishing` in [`loot_item`](../tables/loot_item.md#kinds-of-loot), and [`skill_fishing_base_level.area_id`](../tables/skill_discovery.md#skill_fishing_base_level).
- [`player_create_info.zone_id`](../tables/player_create_info.md).
- [`quest_template.zone_or_sort`](../tables/quest_template.md#identity), when above 0.
- [`conditions`](../tables/conditions.md#types) of types 4 and 13, and [`achievement_criteria_requirement`](../tables/achievement_reward.md#achievement_criteria_requirement) of type 6.

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| ContinentID | Map of the area: a row of [Map](Map.md). |
| ParentAreaID | Zone the area is part of: another row of this file. 0 = the row is a zone itself. |
| AreaBit | Bit of the area among the areas a player has discovered. |
| Flags | Properties of the area, as bits of the game. The servers read a few of them: 0x40 duels allowed, 0x80 arena (everyone may attack everyone), 0x100 capital city, 0x800 sanctuary, where players cannot fight each other (TBC, WotLK). Conditions of type 13 test these bits. Each expansion adds bits. |
| ExplorationLevel | Level of the area: the experience given for discovering it depends on it. |
| AreaName | Name of the zone or area. |
| FactionGroupMask | Team the zone belongs to: 2 Alliance, 4 Horde, 6 both (Shattrath City, Dalaran), 0 none. |

## The rows

| | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|
| Rows | 1,081 | 1,643 | 2,307 |
| Zones (ParentAreaID 0) | 122 | 176 | 220 |

Some rows:

| ID | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a | What it is |
|---|---|---|---|---|
| 12 | Elwynn Forest | Elwynn Forest | Elwynn Forest | Zone of Eastern Kingdoms (map 0), Alliance. |
| 87 | Goldshire | Goldshire | Goldshire | Area of zone 12. |
| 1519 | Stormwind City | Stormwind City | Stormwind City | Zone of map 0, capital city, Alliance. |
| 1637 | Orgrimmar | Orgrimmar | Orgrimmar | Zone of Kalimdor (map 1), capital city, Horde. |
| 3277 | Warsong Gulch | Warsong Gulch | Warsong Gulch | Zone of the battleground map 489. |
| 3703 | — | Shattrath City | Shattrath City | Zone of Outland (map 530), sanctuary, both teams. |
| 4395 | — | — | Dalaran | Zone of Northrend (map 571), sanctuary, both teams. |
| 2817 | ***On Map Dungeon*** | Reuse Me 4 | Crystalsong Forest | A number the game reused: on map 30 in Vanilla, 451 in TBC, a zone of Northrend in WotLK. |

Field names: [WoWDBDefs, AreaTable](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/AreaTable.dbd).
