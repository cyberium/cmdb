# ItemPetFood (game client file)

`ItemPetFood.dbc` is a file of the game client, not of the database. It lists the kinds of food a hunter's pet can eat. The database only stores the number of a kind.

**Used by:** [`item_template.food_type`](../tables/item_template.md#use). 0 = not food.

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| Name | Name of the kind of food. |

## The kinds of food

The three clients have the same rows.

| ID | Name | Bit in the diet of a family |
|---|---|---|
| 1 | Meat | 0x01 |
| 2 | Fish | 0x02 |
| 3 | Cheese | 0x04 |
| 4 | Bread | 0x08 |
| 5 | Fungus | 0x10 |
| 6 | Fruit | 0x20 |
| 7 | Raw Meat | 0x40 |
| 8 | Raw Fish | 0x80 |

A pet eats an item when the bit of the item's kind of food is set in the `PetFoodMask` of the pet's family (see [CreatureFamily](CreatureFamily.md)): kind *n* is the bit `1 << (n − 1)`.

Field names: [WoWDBDefs, ItemPetFood](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/ItemPetFood.dbd).
