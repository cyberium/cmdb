# GameObjectArtKit (game client file)

`GameObjectArtKit.dbc` is a file of the game client, not of the database. It lists the art kits: models that the game client draws with a game object, so that one object can change its look while it stands in the world (for example a bonfire lit or out, rows 121 and 122). The database only stores the number of an art kit.

**Used by:** [`gameobject_template_artkit.artkit_id`](../tables/gameobject_template.md#gameobject_template_artkit).

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| TextureVariation (3 fields) | Texture files. Empty in every row of the three clients. |
| AttachModel (4 fields) | Model files attached to the object. |

## The art kits

The model files are given without their folder. A row present in several clients is the same in all of them.

| ID | Model attached | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|---|
| 1 | `BattlefieldBanner_State_FlagH_Plaguelands.mdx` | yes | yes | yes |
| 2 | `BattlefieldBanner_State_FlagA_Plaguelands.mdx` | yes | yes | yes |
| 21 | `BattlefieldBanner_State_FlagN_Plaguelands.mdx` | yes | yes | yes |
| 61 | `Hellfire_PVPFlags_NorthFortFlagsH.mdx` | — | yes | yes |
| 62 | `Hellfire_PVPFlags_NorthFortFlagsA.mdx` | — | yes | yes |
| 63 | `Hellfire_PVPFlags_NorthFortFlagsN.mdx` | — | yes | yes |
| 64 | `Hellfire_PVPFlags_SouthFortFlagsH.mdx` | — | yes | yes |
| 65 | `Hellfire_PVPFlags_SouthFortFlagsA.mdx` | — | yes | yes |
| 66 | `Hellfire_PVPFlags_SouthFortFlagsN.mdx` | — | yes | yes |
| 67 | `Hellfire_PVPFlags_WestFortFlagsA.mdx` | — | yes | yes |
| 68 | `Hellfire_PVPFlags_WestFortFlagsH.mdx` | — | yes | yes |
| 69 | `Hellfire_PVPFlags_WestFortFlagsN.mdx` | — | yes | yes |
| 81 | `LavaSplashParticle.mdx` (4 times) | — | yes | yes |
| 82 | `SpellObject_InvisibleTrap.mdx` | — | yes | yes |
| 101 | `Auchindoun_Ethereal_Ribbon_Type1.mdx` | — | yes | yes |
| 121 | `SummerFest_Bonfire_ON.mdx` | — | yes | yes |
| 122 | `SummerFest_Bonfire_OFF.mdx` | — | yes | yes |

Field names: [WoWDBDefs, GameObjectArtKit](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/GameObjectArtKit.dbd).
