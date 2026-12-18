# transport

The ships and zeppelins that travel between continents. The path comes from the game client; this table says which game object travels and how long a full trip takes. [`taxi_shortcut`](#taxi_shortcut) belongs to the other way of travel, the flights.

- **Key:** `gameobject_id`, `expansion_mask`.
- **Expansions:** one row per version: see [Tables with versions](../concepts.md#tables-with-versions).

| Column | Type | Meaning |
|---|---|---|
| `gameobject_id` | integer | The ship or zeppelin: a row of [`gameobject_template`](../tables/gameobject_template.md), of the type of moving transports. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `name` | text, optional | Name, for humans. |
| `period_ms` | integer | Time of a full trip along the path, back to the start, in milliseconds. |

## taxi_shortcut

A flight that goes through several paths would land and take off at each stop on the way. These rows say how many points at the start of a path are its takeoff and how many at the end are its landing, so that the server skips them at the stops where the flight goes on. Without a row, the server guesses where to cut.

- **Key:** `path_id`, `expansion_mask`: one row per version.

| Column | Type | Meaning |
|---|---|---|
| `path_id` | integer | The flight path: a row of [TaxiPath](../client/TaxiPath.md). |
| `expansion_mask` | integer | Expansions this row counts for. |
| `takeoff_node` | integer | Number of points at the start of the path that make its takeoff. 0 = unknown. |
| `landing_node` | integer | Number of points at the end of the path that make its landing. 0 = unknown. |
| `comment` | text, optional | Comment, for humans. |
