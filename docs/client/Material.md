# Material (game client file)

`Material.dbc` is a file of the game client, not of the database. It lists the materials of items: the client chooses from it the sounds an item makes. The database only stores the number of a material.

**Used by:** [`item_template.material`](../tables/item_template.md#look-and-sound). −1 (consumables) and 0 (none) are not rows of the file; the database uses both.

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| FoleySoundID | A sound of the item: a row of [SoundEntries](SoundEntries.md). 0 = none. |
| SheatheSoundID, UnsheatheSoundID | Sounds played when the item is put away and drawn: rows of [SoundEntries](SoundEntries.md). 0 = none. *TBC, WotLK* |

## The materials

The file has no names. The names below are the usual ones of the server tools (for example WowPacketParser); the sounds of the rows agree with them (metal and wood sheathing for 1 and 2, the chain, plate and leather sounds for 5, 6 and 8). The sounds are given by their name in SoundEntries. The three clients have the same rows, except that the Vanilla file has no sheathe sounds.

| ID | Name | FoleySoundID | Sheathe / unsheathe sounds (TBC, WotLK) |
|---|---|---|---|
| 1 | Metal | — | *SHEATHINGMETALWEAPONSHEATHE* / *SHEATHINGMETALWEAPONUNSHEATHE* |
| 2 | Wood | — | *SHEATHINGWOODWEAPONSHEATHE* / *SHEATHINGWOODWEAPONUNSHEATHE* |
| 3 | Liquid | — | — |
| 4 | Jewelry | — | — |
| 5 | Chain | *FoleySoundChain* | — |
| 6 | Plate | *FoleySoundPlate* | *SHEATHINGSHIELDSHEATHE* / *SHEATHINGSHIELDUNSHEATHE* |
| 7 | Cloth | — | *SheathTome* / *UnsheathTome* |
| 8 | Leather | *FoleySoundLeather* | — |

Field names: [WoWDBDefs, Material](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/Material.dbd).
