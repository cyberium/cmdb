# CreatureMovementInfo (game client file)

`CreatureMovementInfo.dbc` is a file of the game client, not of the database. It says how fast a creature turns to face what it chases. The servers do not read it: they send the number to the game client with the other details of the creature. The database only stores the number of a row.

**Used by:** [`creature_template.movement_info_id`](../tables/creature_template.md#movement). 0 = default.

WotLK only: the Vanilla 1.12.1 and TBC 2.4.3 clients have no such file.

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| SmoothFacingChaseRate | How fast the creature turns to face what it chases. |

## The rows

The file has 254 rows: 1, 41 to 273, then 301 to 821 with gaps. Only 13 of them hold a value other than 0:

| ID | SmoothFacingChaseRate (WotLK 3.3.5a) |
|---|---|
| 1 | 2.0 |
| 321 | 4.0 |
| 341 | 5.0 |
| 381 | 6.0 |
| 401 | 5.0 |
| 441 | 10.0 |
| 541 | 10.0 |
| 661 | 5.0 |
| 681 | 5.0 |
| 721 | 10.0 |
| 741 | 10.0 |
| 781 | 1.0 |
| 801 | 0.25 |

Field names: [WoWDBDefs, CreatureMovementInfo](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/CreatureMovementInfo.dbd).
