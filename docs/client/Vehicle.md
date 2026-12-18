# Vehicle (game client file)

`Vehicle.dbc` is a file of the game client, not of the database. It lists the vehicles: creatures that players or other creatures ride as passengers, such as siege engines, drakes and quest mounts. A row gives the seats of the vehicle and how it moves and aims. The database only stores the number of a vehicle.

**Used by:** [`creature_template.vehicle_id`](../tables/creature_template.md#movement) (0 = not a vehicle), and [`vehicle_accessory.seat_id`](../tables/npc_spellclick_spell.md#vehicle_accessory), which is a place in the list of seats of this file.

WotLK only: the Vanilla 1.12.1 and TBC 2.4.3 clients have no such file.

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| Flags | How the vehicle moves, as bits: no sideways steps, no jumping, can aim up and down, stays in place (cannons)… |
| TurnSpeed, PitchSpeed | How fast it turns, and how fast it aims up and down. |
| PitchMin, PitchMax | Lowest and highest angle of aim. |
| SeatID (8 fields) | The seats, in places 0 to 7: rows of [VehicleSeat](VehicleSeat.md). 0 = no seat at this place. `vehicle_accessory.seat_id` is the place, not the seat. |
| VehicleUIIndicatorID | Picture of the vehicle and its seats shown to the passengers: a row of the client file `VehicleUIIndicator`. 0 = none. |
| PowerDisplayID (3 fields) | Kind of power shown for the vehicle: a row of the client file `PowerDisplay`, such as 61 steam (the siege engines), 41 pyrite, 101 heat. |

The other fields set the camera and the aiming of missiles in the game client: see WoWDBDefs.

## The rows

The file has 412 rows, numbered up to 774. Most vehicles (287) have a single seat; 5 have eight. Some rows (the creatures come from the database; "drives" = the passenger of this seat controls the vehicle):

| ID | Used by | Seats (place: seat) |
|---|---|---|
| 117 | Wintergrasp Siege Engine (creature 28312) | 0: 1648 (drives), 1: 1649, 2: 1650, 7: 1652 |
| 336 | Salvaged Siege Engine (creature 33060) | 0: 3006 (drives), 1: 4026, 2: 4027, 7: 3009 |
| 387 | Flame Leviathan (creature 33113) | 2: 3832, 3: 3833, 7: 3834 |
| 349 | Argent Warhorse (creature 33782) | 0: 3129 (drives) |

Field names: [WoWDBDefs, Vehicle](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/Vehicle.dbd).
