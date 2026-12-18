# AreaTrigger (game client file)

`AreaTrigger.dbc` is a file of the game client, not of the database. It lists the area triggers: places of the world, a sphere or a box, that the game client watches. When a player walks into one, the client tells the server, which then does what the database says: teleport the player, let them rest, complete a quest objective. The database only stores the number of a trigger.

**Used by:** [`areatrigger_teleport.id`](../tables/areatrigger_teleport.md), [`areatrigger_tavern.areatrigger_id`](../tables/areatrigger_teleport.md#areatrigger_tavern), [`areatrigger_quest.areatrigger_id`](../tables/areatrigger_teleport.md#areatrigger_quest).

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| ContinentID | Map of the trigger: a row of [Map](Map.md). |
| Pos (3 fields) | Centre of the trigger: x, y, z, in yards. |
| Radius | Radius of the sphere, in yards. 0 = the trigger is a box. |
| Box_length, Box_width, Box_height | Size of the box, in yards, when Radius is 0. |
| Box_yaw | Rotation of the box around the vertical axis, in radians. |

## The rows

| | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|
| Rows | 432 | 755 | 1,220 |
| Spheres | 352 | 510 | 687 |
| Boxes | 80 | 245 | 533 |

Some rows (what they are comes from the names given in the database):

| ID | Expansions | Map | Shape | What it is |
|---|---|---|---|---|
| 78 | all | 0 | sphere of 7 yards | Entrance of the Deadmines. |
| 45 | all | 0 | sphere of 8 yards | Entrance of the Scarlet Monastery, Graveyard. |
| 562 | all | 0 | sphere of 30 yards | The inn of Goldshire. |
| 2214 | all | 0 | box of 10 × 10 × 10 yards | Back door of Stratholme. |
| 4354 | TBC, WotLK | 0 | box of 3.8 × 15.5 × 25.8 yards | The Dark Portal, to Outland. |

Field names: [WoWDBDefs, AreaTrigger](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/AreaTrigger.dbd).
