# CreatureDisplayInfo (game client file)

`CreatureDisplayInfo.dbc` is a file of the game client, not of the database. It lists the looks of the creatures: which 3D model, which skin, which size. The database only stores the number of a look, called a model or a display in the database.

**Used by:**

- [`creature_model.display_id`](../tables/creature_model.md#creature_model): the models a creature draws from.
- [`creature_model_info.display_id`, `other_gender_display_id`, `alternative_display_id`](../tables/creature_model.md#creature_model_info).
- [`creature_model_race.display_id`, `racial_display_id`](../tables/creature_model.md#creature_model_race).
- [`creature_template.scale`](../tables/creature_template.md#look) (0 = the size of the model, from this file) and [`creature_template.mount_display_id`](../tables/creature_template.md#look).
- [`creature_spawn_addon.mount_display_id`](../tables/creature.md#creature_spawn_addon).
- [`creature_spawn_template_version.display_id`](../tables/creature_spawn_template.md#creature_spawn_template_version).
- [`game_event_creature_data.display_id`](../tables/game_event.md#game_event_creature_data).

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| ModelID | The 3D model: a row of the client file `CreatureModelData`, which names the model file and gives its size for collisions. |
| SoundID | Sounds of the creature: a row of the client file `CreatureSoundData`. |
| ExtendedDisplayInfoID | For a model built on the body of a player race (a human, an orc…): its race, gender, skin, face, hair and the items it wears, a row of the client file `CreatureDisplayInfoExtra`. 0 for the other models. |
| CreatureModelScale | Size of the model. 1.0 = the size of the model file. A creature whose `scale` is 0 takes this size. |
| CreatureModelAlpha | Opacity: 255 = opaque, lower = see-through (ghosts, spirits). |
| TextureVariation (3 fields) | Skins: names of the textures painted on the model. |

The other fields (blood, particle colours, portrait…) only change what the game client shows: see WoWDBDefs.

## The rows

| | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|
| Rows | 10,534 | 17,001 | 24,262 |
| Highest ID | 17,548 | 25,958 | 32,754 |

Almost every look keeps its number and its model from one expansion to the next: a few dozen rows change model. Some rows (the creatures come from the database):

| ID | Expansions | Model file | Scale | Used by |
|---|---|---|---|---|
| 384 | all | `Creature\GnollMelee\GnollMelee.mdx`, skin `RiverPawGnollFighterSkin` | 1.15 | Hogger (creature 448). |
| 11121 | all | `Creature\Ragnaros\Ragnaros.mdx` | 1.0 | Ragnaros (creature 11502). |
| 3167 | all | `Character\Human\Male\HumanMale.mdx`, look 346 of `CreatureDisplayInfoExtra` | 1.0 | One of the looks of the Stormwind City Guard (creature 68). |
| 21135 | TBC, WotLK | `Creature\Illidan\Illidan.mdx` | 1.5 | Illidan Stormrage (creature 22917). |
| 30721 | WotLK | `Creature\ArthasLichKing\ArthasLichKing_Unarmed.mdx` | 2.75 | The Lich King (creature 36597). |

Field names: [WoWDBDefs, CreatureDisplayInfo](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/CreatureDisplayInfo.dbd).
