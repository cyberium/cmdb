# GameObjectDisplayInfo (game client file)

`GameObjectDisplayInfo.dbc` is a file of the game client, not of the database. It lists the 3D models of game objects (chests, doors, ore veins, mailboxes, buildings…) with their sounds. The database only stores the number of a model.

**Used by:** [`gameobject_template.display_id`](../tables/gameobject_template.md#look).

**Rows:** Vanilla 1.12.1: 1,638, TBC 2.4.3: 2,504, WotLK 3.3.5a: 3,790. Rows keep their number from one client to the next and each client adds rows; WotLK drops a few rows of TBC (306, 3674, 6614, 6741, 7198, 7252, 7381, 7453).

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. The servers also find the collision model of an object (a door, a gate) by this number. |
| ModelName | The model file (`.mdx` most often, `.wmo` for some large objects). |
| Sound (10 fields) | Sounds of the object: rows of [SoundEntries](SoundEntries.md). 0 = none. |
| GeoBoxMin, GeoBoxMax (3 fields each) | Corners of the box around the model (x, y, z, in yards, before the object's size is applied). The TBC and WotLK servers use this box, grown by the object's size and by the reach of the player, to tell whether a player is close enough to use the object. Some rows have a box of zeros (every `.wmo` model of TBC, for example). *TBC, WotLK* |
| ObjectEffectPackageID | Described in WoWDBDefs. *WotLK* |

## Some models

The model files are given without their folder.

| ID | Object | Model | Box (TBC) | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|---|---|---|
| 1947 | Mailbox | `PostBoxDwarf.mdx` | (-0.70, -0.70, 0.00) to (0.70, 0.70, 2.31) | yes | yes | yes |
| 310 | Copper Vein | `copper_Miningnode_01.mdx` | (-2.25, -2.50, -3.83) to (1.29, 2.06, 2.73) | yes | yes | yes |
| 166 | Anvil | `Anvil.mdx` | (-0.68, -0.35, 0.00) to (0.77, 0.36, 0.97) | yes | yes | yes |
| 209 | Forge | `OrcSmallFoundryPit.mdx` | (-0.97, -1.13, 0.00) to (0.97, 1.12, 1.57) | yes | yes | yes |
| 4691 | Moonwell | `DSNightElfMoonWellOrnate.wmo` | (0.00, 0.00, 0.00) to (0.00, 0.00, 0.00) | yes | yes | yes |
| 6799 | Fel Iron Deposit | `FelIron_Miningnode_01.mdx` | (-2.55, -2.68, -2.85) to (2.49, 2.99, 3.83) | — | yes | yes |

Field names: [WoWDBDefs, GameObjectDisplayInfo](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/GameObjectDisplayInfo.dbd).
