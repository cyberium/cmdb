# world_safe_loc

The safe locations of the world: the graveyards where a dead player's ghost appears, and the starting points of the teams in the battlegrounds. The servers read them from this table instead of the game client's [WorldSafeLocs](../client/WorldSafeLocs.md). [`graveyard_zone`](#graveyard_zone) says which graveyard serves which zone.

- **Key:** `id`.
- **Expansions:** `world_safe_loc` holds the identifier only; the values are in [`world_safe_loc_version`](#world_safe_loc_version), one row per version: see [Tables with versions](../concepts.md#tables-with-versions).

| Column | Type | Meaning |
|---|---|---|
| `id` | integer | Identifier of the location: the game's number, as in the game client's [WorldSafeLocs](../client/WorldSafeLocs.md). |

## world_safe_loc_version

- **Key:** `world_safe_loc_id`, `expansion_mask`.

| Column | Type | Meaning |
|---|---|---|
| `world_safe_loc_id` | integer | The location. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `map_id` | integer | Map: a row of [Map](../client/Map.md). |
| `pos_x`, `pos_y`, `pos_z` | real | Position, in yards. |
| `orientation` | real | Direction faced, in radians. |
| `name` | text, optional | Name, for humans. |

## graveyard_zone

The graveyards a dead player can be sent to. The server looks first for the graveyards linked to the area where the player died, then to the zone, then to the map, and takes the closest one the player's team may use.

- **Key:** `world_safe_loc_id`, `ghost_zone_id`, `link_kind`, `expansion_mask`: one row per version.

| Column | Type | Meaning |
|---|---|---|
| `world_safe_loc_id` | integer | The graveyard: a location of `world_safe_loc`. |
| `ghost_zone_id` | integer | Where it serves: a zone or an area ([AreaTable](../client/AreaTable.md)) or a map ([Map](../client/Map.md)), as `link_kind` says. |
| `link_kind` | integer | 0 = `ghost_zone_id` is a zone or an area; 1 = it is a map. |
| `expansion_mask` | integer | Expansions this row counts for. |
| [`faction`](../tables/faction.md) | integer | Team that may use it: 469 Alliance, 67 Horde, 0 both. |

## Related tables

| Table | What it holds |
|---|---|
| [`battleground_template_version`](battleground_template.md#battleground_template_version) | Starting points of the teams in a battleground. |
