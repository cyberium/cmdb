# CreatureFamily (game client file)

`CreatureFamily.dbc` is a file of the game client, not of the database. It lists the families of beasts and demons: the pets a hunter can tame, the demons a warlock can summon. The database only stores the number of a family.

**Used by:** [`creature_template.family`](../tables/creature_template.md#look). 0 = no family.

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| Name | Name of the family. |
| MinScale, MinScaleLevel, MaxScale, MaxScaleLevel | Size of a pet of this family: it grows from MinScale at level MinScaleLevel to MaxScale at level MaxScaleLevel. |
| SkillLine (2 fields) | The pet's skill lines (its abilities). |
| PetFoodMask | Kinds of food the pet eats. |
| PetTalentType | Talent tree of the pet: 0 Ferocity, 1 Tenacity, 2 Cunning. *WotLK* |
| CategoryEnumID | Category of the family. *WotLK* |
| IconFile | Icon of the family. |

## The families

| ID | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a | Pet talents (WotLK) |
|---|---|---|---|---|
| 1 | Wolf | Wolf | Wolf | Ferocity |
| 2 | Cat | Cat | Cat | Ferocity |
| 3 | Spider | Spider | Spider | Cunning |
| 4 | Bear | Bear | Bear | Tenacity |
| 5 | Boar | Boar | Boar | Tenacity |
| 6 | Crocolisk | Crocolisk | Crocolisk | Tenacity |
| 7 | Carrion Bird | Carrion Bird | Carrion Bird | Ferocity |
| 8 | Crab | Crab | Crab | Tenacity |
| 9 | Gorilla | Gorilla | Gorilla | Tenacity |
| 11 | Raptor | Raptor | Raptor | Ferocity |
| 12 | Tallstrider | Tallstrider | Tallstrider | Ferocity |
| 15 | Felhunter | Felhunter | Felhunter | — |
| 16 | Voidwalker | Voidwalker | Voidwalker | — |
| 17 | Succubus | Succubus | Succubus | — |
| 19 | Doomguard | Doomguard | Doomguard | — |
| 20 | Scorpid | Scorpid | Scorpid | Tenacity |
| 21 | Turtle | Turtle | Turtle | Tenacity |
| 23 | Imp | Imp | Imp | — |
| 24 | Bat | Bat | Bat | Cunning |
| 25 | Hyena | Hyena | Hyena | Ferocity |
| 26 | Owl | Owl | Bird of Prey | Cunning |
| 27 | Wind Serpent | Wind Serpent | Wind Serpent | Cunning |
| 28 | Remote Control | Remote Control | Remote Control | — |
| 29 | — | Felguard | Felguard | — |
| 30 | — | Dragonhawk | Dragonhawk | Cunning |
| 31 | — | Ravager | Ravager | Cunning |
| 32 | — | Warp Stalker | Warp Stalker | Tenacity |
| 33 | — | Sporebat | Sporebat | Cunning |
| 34 | — | Nether Ray | Nether Ray | Cunning |
| 35 | — | Serpent | Serpent | Cunning |
| 36 | — | Sea Lion | — | — |
| 37 | — | — | Moth | Ferocity |
| 38 | — | — | Chimaera | Cunning |
| 39 | — | — | Devilsaur | Ferocity |
| 40 | — | — | Ghoul | — |
| 41 | — | — | Silithid | Cunning |
| 42 | — | — | Worm | Tenacity |
| 43 | — | — | Rhino | Tenacity |
| 44 | — | — | Wasp | Ferocity |
| 45 | — | — | Core Hound | Ferocity |
| 46 | — | — | Spirit Beast | Ferocity |

**10** is in no client file, but a few creatures of the database use it: the servers name it *horse (custom)*.


Field names: [WoWDBDefs, CreatureFamily](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/CreatureFamily.dbd).
