# TaxiPath (game client file)

`TaxiPath.dbc` is a file of the game client, not of the database. It lists the flight paths between two flight masters, with their price. The points along each path are in another client file, `TaxiPathNode`. The database only stores the number of a path.

**Used by:** [`taxi_shortcut.path_id`](../tables/transport.md#taxi_shortcut).

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| FromTaxiNode | Flight master where the path starts: a row of the client file `TaxiNodes`. |
| ToTaxiNode | Flight master where the path ends. |
| Cost | Price of the flight, in copper. |

## The rows

| | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|
| Rows | 287 | 514 | 915 |
| Highest ID | 500 | 807 | 1,978 |

Each direction is its own path. Some rows (names of the flight masters from `TaxiNodes`):

| ID | Expansions | From | To | Cost |
|---|---|---|---|---|
| 6 | all | Stormwind, Elwynn | Sentinel Hill, Westfall | 110 |
| 7 | all | Sentinel Hill, Westfall | Stormwind, Elwynn | 110 |
| 13 | all | Stormwind, Elwynn | Ironforge, Dun Morogh | 50 |
| 50 | all | Astranaar, Ashenvale | Auberdine, Darkshore | 330 |
| 517 | TBC, WotLK | Falcon Watch, Hellfire Peninsula | Thrallmar, Hellfire Peninsula | 1,020 |
| 1004 | WotLK | Light's Breach, Zul'Drak | Wintergarde Keep, Dragonblight | 6,000 |

Field names: [WoWDBDefs, TaxiPath](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/TaxiPath.dbd).
