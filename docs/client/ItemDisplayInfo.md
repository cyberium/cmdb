# ItemDisplayInfo (game client file)

`ItemDisplayInfo.dbc` is a file of the game client, not of the database. It lists the looks of items: the icon in the bags, the 3D model of a weapon or a shoulder, the textures an armor paints on the character. The database only stores the number of a look.

**Used by:**

- [`item_template.display_id`](../tables/item_template.md#look-and-sound): the look of an item.
- [`creature_equipment.raw_display_id_1` to `raw_display_id_3`](../tables/creature_equipment.md#what-the-game-client-draws): the weapons drawn in a creature's hands. *TBC*

**Rows:** Vanilla 1.12.1: 29,604, TBC 2.4.3: 42,208, WotLK 3.3.5a: 57,986. Rows keep their number and content from one client to the next; each client adds rows (WotLK only empties a few textures of older rows).

## What a row holds

The main fields:

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| ModelName (2 fields) | Model files of the item. Shoulders have one model per shoulder. Empty for items without a model (a hearthstone, cloth). |
| ModelTexture (2 fields) | Textures of these models. |
| InventoryIcon | Icon of the item. TBC and WotLK have a second field, nearly always empty. |
| Texture (8 fields) | Textures an armor paints on the character: upper arm, lower arm, hand, upper torso, lower torso, upper leg, lower leg, foot. |

The other fields (geosets, flags, visual effects, sounds) are described in WoWDBDefs.

## Some looks

| ID | Item | Models | Icon | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|---|---|---|
| 1542 | Worn Shortsword | `Sword_1H_Short_A_02.mdx` | `INV_Sword_04` | yes | yes | yes |
| 6418 | Hearthstone | — | `INV_Misc_Rune_01` | yes | yes | yes |
| 7383 | Linen Cloth | — | `INV_Fabric_Linen_01` | yes | yes | yes |
| 1057 | a leather shoulder | `LShoulder_Leather_A_01.mdx`, `RShoulder_Leather_A_01.mdx` | `INV_Shoulder_08` | yes | yes | yes |
| 30606 | Thunderfury, Blessed Blade of the Windseeker | `Sword_2H_Ashbringer02.mdx` | `INV_Sword_39` | yes | yes | yes |
| 45479 | Warglaive of Azzinoth | `Glave_1H_DualBlade_D_02.mdx` | `INV_Weapon_Glave_01` | — | yes | yes |
| 65153 | Shadowmourne | `axe_2h_icecrownraid_e_01.mdx` | `inv_axe_113` | — | — | yes |

Field names: [WoWDBDefs, ItemDisplayInfo](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/ItemDisplayInfo.dbd).
