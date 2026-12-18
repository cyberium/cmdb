# ItemClass (game client file)

`ItemClass.dbc` is a file of the game client, not of the database. It lists the classes of items: the broad kind of an item (weapon, armor, consumable, recipe…). Each class is split into subclasses, listed in [ItemSubClass](ItemSubClass.md). The database only stores the number of a class.

**Used by:** [`item_template.item_class`](../tables/item_template.md#identity).

## What a row holds

| Field | Meaning |
|---|---|
| ClassID | The number stored in the database. |
| ClassName | Name of the class, as the client writes it. |

## The classes

| ID | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|
| 0 | Consumable | Consumable | Consumable |
| 1 | Container | Container | Container |
| 2 | Weapon | Weapon | Weapon |
| 3 | Jewelry(OBSOLETE) | Gem | Gem |
| 4 | Armor | Armor | Armor |
| 5 | Reagent | Reagent | Reagent |
| 6 | Projectile | Projectile | Projectile |
| 7 | Trade Goods | Trade Goods | Trade Goods |
| 8 | Generic(OBSOLETE) | Generic(OBSOLETE) | Generic(OBSOLETE) |
| 9 | Recipe | Recipe | Recipe |
| 10 | Money(OBSOLETE) | Money(OBSOLETE) | Money |
| 11 | Quiver | Quiver | Quiver |
| 12 | Quest | Quest | Quest |
| 13 | Key | Key | Key |
| 14 | Permanent(OBSOLETE) | Permanent(OBSOLETE) | Permanent(OBSOLETE) |
| 15 | Miscellaneous | Miscellaneous | Miscellaneous |
| 16 | — | — | Glyph |

Differences: 3 is *Jewelry(OBSOLETE)* in Vanilla and *Gem* in TBC and WotLK; 10 loses *(OBSOLETE)* in WotLK; 16 *Glyph* is new in WotLK.

Field names: [WoWDBDefs, ItemClass](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/ItemClass.dbd).
