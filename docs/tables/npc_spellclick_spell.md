# npc_spellclick_spell

Spells cast when a player clicks a creature: getting on a vehicle or a mount of a quest, for example. A creature listed here can be clicked: the server gives it the matching role itself. The other tables of this page hold the vehicles: the passengers they carry from the start, and how a passenger sits and gets off.

- **Key:** `id`. The same creature can have several rows: each row whose requirements are met casts its spell.
- **Expansions:** WotLK only: no other server reads the tables of this page. Each row counts for the expansions of its `expansion_mask`: see [Tables with versions](../concepts.md#tables-with-versions).
- **Flags:** `cast_flags` holds named bits, listed in [Flags](../FLAGS.md).

| Column | Type | Meaning |
|---|---|---|
| `id` | integer | Identifier of the row. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `creature_id` | integer | The creature clicked: a row of [`creature_template`](../tables/creature_template.md). |
| `spell_id` | integer, optional | The spell cast: a row of [`spell`](../tables/spell.md). Empty = no spell: only a script of the creature can answer the click. |
| `cast_flags` | flags | Who casts the spell and on whom: the player who clicks or the creature. |
| `condition_id` | integer, optional | Requirement: a row of [`conditions`](conditions.md), with the player as target and the creature as source. When it is set, the three quest columns below are not used. Empty = none. |
| `quest_start_id` | integer, optional | Quest the player must have turned in (or have in the quest log, see `quest_start_active`): a row of [`quest_template`](quest_template.md). Empty = none. |
| `quest_start_active` | integer | 1 = `quest_start_id` may also be in the quest log, not yet turned in. 0 = it must be turned in. |
| `quest_end_id` | integer, optional | Quest the player must not have turned in yet. Empty = none. |

## vehicle_accessory

The passengers a vehicle carries from the moment it appears, for example the gunner of a siege engine.

- **Key:** `vehicle_creature_id`, `seat_id`, `expansion_mask`.

| Column | Type | Meaning |
|---|---|---|
| `vehicle_creature_id` | integer | The vehicle: a row of `creature_template` whose `vehicle_id` is set. |
| `seat_id` | integer | Seat of the passenger: its place, 0 to 7, in the list of seats of the vehicle in the game client's [Vehicle](../client/Vehicle.md). |
| `expansion_mask` | integer | Expansions this row counts for. |
| `accessory_creature_id` | integer | The passenger: a row of `creature_template`. |
| `ride_spell_id` | integer, optional | Spell the passenger casts to get on: a row of `spell`. Empty = the usual spell for riding a vehicle. |
| `comment` | text, optional | Comment, for humans. |

## vehicle_seat_addon

How a passenger sits on a seat, and where they land when they get off.

- **Key:** `seat_id`, `expansion_mask`.

| Column | Type | Meaning |
|---|---|---|
| `seat_id` | integer | The seat: a row of [VehicleSeat](../client/VehicleSeat.md). |
| `expansion_mask` | integer | Expansions this row counts for. |
| `seat_orientation` | real | Direction the passenger faces on the seat, in radians. |
| `exit_x`, `exit_y`, `exit_z` | real | Where the passenger lands when getting off, in yards: a shift from the vehicle or a position in the world, as `exit_param_value` says. |
| `exit_orientation` | real | Direction the passenger faces after getting off, in radians. |
| `exit_param_value` | integer | 1 = the exit values are a shift from the vehicle's position and direction. 2 = they are a position in the world. Any other value: the passenger gets off where the vehicle is. |

## Related tables

| Table | What it holds |
|---|---|
| `creature_template` | `vehicle_id`: the seats and controls of a vehicle. |
| [`conditions`](conditions.md) | The requirement of `condition_id`. |
