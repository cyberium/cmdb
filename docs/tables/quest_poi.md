# quest_poi

The areas of a quest shown on the world map of the game client: where to go for each objective, and where to turn the quest in. Each area is a polygon; its points are in [`quest_poi_point`](#quest_poi_point). The server only sends these values to the game client.

- **Key:** `quest_id`, `poi_id`, `expansion_mask`.
- **Expansions:** WotLK only: no other server reads this table. Each row counts for the expansions of its `expansion_mask`: see [Tables with versions](../concepts.md#tables-with-versions). A version of an area holds its values and all its points.

| Column | Type | Meaning |
|---|---|---|
| `quest_id` | integer | The quest: a row of [`quest_template`](quest_template.md). |
| `poi_id` | integer | Number of the area within the quest. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `objective_index` | integer | Objective of the quest the area is for, as the game client numbers it. −1 = the place where the quest is turned in. |
| `map_id` | integer | Map of the area: a row of [Map](../client/Map.md). |
| `area_id` | integer | Zone of the world map where the area is drawn: a row of [WorldMapArea](../client/WorldMapArea.md). |
| `floor_id` | integer | Floor of the map, for zones with several levels. 0 = none. |
| `unk_3`, `unk_4` | integer | Sent to the game client; their meaning is not known. |

## quest_poi_point

The points of the polygon of an area, in order.

- **Key:** `quest_id`, `poi_id`, `expansion_mask`, `point_index`: the first three name the version of the area in `quest_poi`.

| Column | Type | Meaning |
|---|---|---|
| `quest_id` | integer | The quest. |
| `poi_id` | integer | The area. |
| `expansion_mask` | integer | The version of the area. |
| `point_index` | integer | Order of the point in the polygon, from 0. |
| `x`, `y` | integer | Position of the point on the map, in yards. |

## Related tables

| Table | What it holds |
|---|---|
| [`quest_template`](quest_template.md) | The quests. |
