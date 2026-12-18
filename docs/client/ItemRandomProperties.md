# ItemRandomProperties (game client file)

`ItemRandomProperties.dbc` is a file of the game client, not of the database. It lists the random properties of items (*of the Bear*, *of the Eagle*…): a property adds its name to the item and gives it fixed bonuses. The database only stores the number of a property, in the groups of random enchantments.

**Used by:** [`item_random_enchantment.enchant_id`](../tables/item_template.md#item_random_enchantment), for a group named by `item_template.random_property`. The random suffixes of TBC and WotLK are another file: [ItemRandomSuffix](ItemRandomSuffix.md).

**Rows:** Vanilla 1.12.1: 2,012, TBC 2.4.3: 2,012, WotLK 3.3.5a: 2,012. The three clients have the same file.

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| Name | Internal name. |
| Enchantment (5 fields) | The bonuses: rows of [SpellItemEnchantment](SpellItemEnchantment.md). 0 = none. No row uses more than 3. |
| Name_lang | The name added to the item. |

## The properties

Each name comes in many rows, one per strength of its bonuses. For example:

| ID | Name | Bonuses |
|---|---|---|
| 5 | of Intellect | +1 Intellect |
| 584 | of the Monkey | +1 Agility, +1 Stamina |
| 585 | of the Monkey | +2 Agility, +1 Stamina |
| 1179 | of the Bear | +1 Stamina, +1 Strength |
| 1180 | of the Bear | +2 Stamina, +1 Strength |
| 1263 | of the Bear | +29 Stamina, +29 Strength |

The names, from the most rows to the fewest: *of the Bear*, *of the Boar*, *of the Eagle*, *of the Falcon*, *of the Gorilla*, *of the Monkey*, *of the Owl*, *of the Tiger*, *of the Whale*, *of the Wolf*, *of Proficiency*, *of Blocking*, *of Eluding*, *of Agility*, *of Arcane Resistance*, *of Fire Resistance*, *of Frost Resistance*, *of Intellect*, *of Nature Resistance*, *of Power*, *of Shadow Resistance*, *of Spirit*, *of Stamina*, *of Strength*, *of Arcane Wrath*, *of Concentration*, *of Defense*, *of Fiery Wrath*, *of Frozen Wrath*, *of Healing*, *of Holy Wrath*, *of Marksmanship*, *of Nature's Wrath*, *of Regeneration*, *of Shadow Wrath*, *of Toughness*, *of Beast Slaying*, *of Quality*, *of Restoration*, *of Sorcery*, *of Striking*, *of Retaliation*, *of Critical Strike*, *Stat Sta 15*, *of Twain*.

Field names: [WoWDBDefs, ItemRandomProperties](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/ItemRandomProperties.dbd).
