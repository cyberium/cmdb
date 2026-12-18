# ItemLimitCategory (game client file)

`ItemLimitCategory.dbc` is a file of the game client, not of the database. It lists groups of items that share a limit: a player may carry, or equip, only so many items of one group (one healthstone, three jeweler's gems). The database only stores the number of a group.

**Exists in:** WotLK 3.3.5a only.

**Used by:** [`item_template.item_limit_category`](../tables/item_template.md#price-and-stacks). 0 = none.

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| Name | Name of the group. |
| Quantity | How many items of the group a player may have. |
| Flags | What the limit counts: 0 the items carried (bags and bank), 1 the items equipped, gems set in sockets included. |

## The groups

| ID | Name | Quantity | Limit on items |
|---|---|---|---|
| 2 | Jeweler's Gems | 3 | equipped |
| 3 | Healthstone | 1 | carried |
| 4 | Mana Gem | 1 | carried |
| 6 | Stormjewel | 1 | equipped |
| 7 | Enchanted Pearl | 1 | equipped |
| 8 | Binding Light | 1 | equipped |
| 9 | Binding Stone | 1 | equipped |
| 10 | Death's Choice | 1 | equipped |
| 11 | Death's Verdict | 1 | equipped |
| 12 | Eitrigg's Oath | 1 | equipped |
| 13 | Fervor of the Frostborn | 1 | equipped |
| 14 | Fetish of Volatile Power | 1 | equipped |
| 15 | Juggernaut's Vitality | 1 | equipped |
| 16 | Reign of the Dead | 1 | equipped |
| 17 | Reign of the Unliving | 1 | equipped |
| 18 | Satrina's Impeding Scarab | 1 | equipped |
| 19 | Solace of the Defeated | 1 | equipped |
| 20 | Solace of the Fallen | 1 | equipped |
| 21 | Talisman of Volatile Power | 1 | equipped |
| 22 | Vengeance of the Forsaken | 1 | equipped |
| 23 | Victor's Call | 1 | equipped |
| 24 | Band of Callous Aggression | 1 | carried |
| 25 | Band of Deplorable Violence | 1 | equipped |
| 26 | Band of the Traitor King | 1 | carried |
| 27 | Band of the Twin Val'kyr | 1 | equipped |
| 28 | Band of the Violent Temperment | 1 | equipped |
| 29 | Carnivorous Band | 1 | equipped |
| 30 | Circle of the Darkmender | 1 | equipped |
| 31 | Firestorm Band | 1 | equipped |
| 32 | Firestorm Ring | 1 | equipped |
| 33 | Gormok's Band | 1 | equipped |
| 34 | Loop of the Twin Val'kyr | 1 | equipped |
| 35 | Lurid Manifestation | 1 | equipped |
| 36 | Planestalker Band | 1 | equipped |
| 37 | Planestalker Signet | 1 | equipped |
| 38 | Ring of Callous Aggression | 1 | equipped |
| 39 | Ring of Callous Aggression | 1 | equipped |
| 40 | Ring of the Darkmender | 1 | equipped |
| 41 | Ring of the Violent Temperament | 1 | equipped |
| 42 | Signet of the Traitor King | 1 | equipped |
| 43 | Test Ring Limit | 1 | equipped |
| 44 | Althor's Abacus | 1 | equipped |
| 45 | Bauble of True Blood | 1 | equipped |
| 46 | Corpse Tongue Coin | 1 | equipped |
| 47 | Deathbringer's Will | 1 | equipped |
| 48 | Dislodged Foreign Object | 1 | equipped |
| 49 | Phylactery of the Nameless Lich | 1 | equipped |
| 50 | Tiny Abomination in a Jar | 1 | equipped |
| 51 | Sindragosa's Flawless Fang | 1 | equipped |
| 52 | Abomination's Bloody Ring | 1 | equipped |
| 53 | Signet of Putrefaction | 1 | equipped |
| 54 | Cerise Coiled Ring | 1 | equipped |
| 55 | Rotface's Rupturing Ring | 1 | equipped |
| 56 | Saurfang's Cold-Forged Band | 1 | equipped |
| 57 | Seal of the Twilight Queen | 1 | equipped |
| 58 | Thrice Fanged Signet | 1 | equipped |
| 59 | Band of the Bone Colossus | 1 | equipped |
| 60 | Devium's Eternally Cold Ring | 1 | equipped |
| 61 | Seal of Many Mouths | 1 | equipped |
| 62 | Frostbrood Sapphire Ring | 1 | equipped |
| 63 | Juggernaut Band | 1 | equipped |
| 64 | Loop of the Endless Labyrinth | 1 | equipped |
| 65 | Marrowgar's Frigid Eye | 1 | equipped |
| 66 | Memory of Malygos | 1 | equipped |
| 67 | Might of Blight | 1 | equipped |
| 68 | Ring of Maddening Whispers | 1 | equipped |
| 69 | Ring of Rapid Ascent | 1 | equipped |
| 70 | Skeleton Lord's Circle | 1 | equipped |
| 71 | Valanar's Other Signet Ring | 1 | equipped |
| 72 | Incarnadine Band of Mending | 1 | equipped |
| 73 | Muradin's Spyglass | 1 | equipped |
| 74 | Sliver of Pure Ice | 1 | equipped |
| 75 | Unidentifiable Organ | 1 | equipped |
| 76 | Whispering Fanged Skull | 1 | equipped |
| 77 | Twilight Scale | 1 | equipped |
| 78 | Ring of Phased Regeneration | 1 | equipped |
| 79 | Saviana's Tribute | 1 | equipped |
| 80 | Signet of Twilight | 1 | equipped |
| 81 | Zarithrian's Offering | 1 | equipped |
| 82 | Sharpened Twilight Scale | 1 | equipped |
| 83 | Petrified Twilight Scale | 1 | equipped |
| 84 | Glowing Twilight Scale | 1 | equipped |
| 85 | Charred Twilight Scale | 1 | equipped |

Field names: [WoWDBDefs, ItemLimitCategory](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/ItemLimitCategory.dbd).
