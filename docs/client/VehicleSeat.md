# VehicleSeat (game client file)

`VehicleSeat.dbc` is a file of the game client, not of the database. It lists the seats of the vehicles: where a passenger sits on the model, what the passenger can do there (drive, get off, switch seats), and how they get on and off. Each [Vehicle](Vehicle.md) lists up to eight seats of this file. The database only stores the number of a seat.

**Used by:** [`vehicle_seat_addon.seat_id`](../tables/npc_spellclick_spell.md#vehicle_seat_addon).

WotLK only: the Vanilla 1.12.1 and TBC 2.4.3 clients have no such file.

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| Flags | What the passenger can do, as bits. Some of them: 0x200 the passenger is hidden, 0x800 the passenger drives the vehicle, 0x2000000 the passenger can get off, 0x4000000 the passenger can switch seats, 0x20000000 the passenger gets the vehicle's interface (its action bar). |
| AttachmentID | Point of the vehicle's model where the seat is. |
| AttachmentOffset (3 fields) | Shift of the seat from that point: x, y, z. |
| EnterSpeed, EnterGravity, EnterMinDuration, EnterMaxDuration, EnterMinArcHeight, EnterMaxArcHeight | How the passenger moves onto the seat: speed, gravity, duration and height of the jump. |
| ExitSpeed, ExitGravity, ExitMinDuration, ExitMaxDuration, ExitMinArcHeight, ExitMaxArcHeight | The same when getting off. |
| EnterAnim…, RideAnim…, ExitAnim…, VehicleEnterAnim, VehicleExitAnim, VehicleRideAnimLoop | Animations of the passenger and of the vehicle. |
| EnterUISoundID | Sound played when getting on: a row of [SoundEntries](SoundEntries.md). |
| FlagsB | More bits of the seat. |

In 3.3.5a, WoWDBDefs gives no name to the two fields of bits: Flags is the field just after ID, FlagsB the field just after UiSkin. It also reads them as real numbers, but they are whole numbers of bits.

## The rows

The file has 720 rows, numbered up to 7,770; 205 of the seats let their passenger drive. The seats of some vehicles:

| Seat | Vehicle (place) | Can do | AttachmentOffset |
|---|---|---|---|
| 1648 | 117, Wintergrasp Siege Engine (0) | drives, hidden, can get off, can switch seats, interface | 0.2, 0, 0 |
| 1649 | 117 (1) | hidden, can get off, can switch seats | 0, 0, 0 |
| 1652 | 117 (7) | can get off | 0, 0, 0 |
| 3832 | 387, Flame Leviathan (2) | can get off | 4.0, 1.6, 0 |
| 3129 | 349, Argent Warhorse (0) | drives, can get off, interface | 0, 0, 0 |

Field names: [WoWDBDefs, VehicleSeat](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/VehicleSeat.dbd).
