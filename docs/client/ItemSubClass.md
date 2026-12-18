# ItemSubClass (game client file)

`ItemSubClass.dbc` is a file of the game client, not of the database. It lists the subclasses of items: the kind of an item within its class (an axe or a sword among the weapons, cloth or plate among the armors). The database stores the class and the subclass of an item: the pair is the key of this file, and the same subclass number means different things in different classes.

**Used by:** [`item_template.item_subclass`](../tables/item_template.md#identity), together with [`item_template.item_class`](../tables/item_template.md#identity) (the class: a row of [ItemClass](ItemClass.md)).

## What a row holds

| Field | Meaning |
|---|---|
| ClassID, SubClassID | The key: the class (a row of [ItemClass](ItemClass.md)) and the subclass, as stored in the database. |
| DisplayName | Name of the subclass, shown in the tooltip of an item. |
| VerboseName | Longer name, given to the subclasses of weapons and armor (*One-Handed Axes*). Empty for most others. |

The other fields (flags, display flags, the weapon's animations, the links between the one-handed and two-handed kinds of a weapon) are described in WoWDBDefs.

## The subclasses

The Vanilla file also has a row −1 / −1 named *NewItem*. A few items of the Vanilla database use pairs that only the TBC and WotLK files list (for example consumable 3 *Flask*, trade goods 9 *Herb*).

### Class 0: Consumable

| Subclass | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|
| 0 | Consumable | Consumable | Consumable |
| 1 | Cheese/Bread(OBSOLETE) | Potion | Potion |
| 2 | Liquid(OBSOLETE) | Elixir | Elixir |
| 3 | — | Flask | Flask |
| 4 | — | Scroll | Scroll |
| 5 | — | Food & Drink | Food & Drink |
| 6 | — | Item Enhancement | Item Enhancement |
| 7 | — | Bandage | Bandage |
| 8 | — | Other | Other |

### Class 1: Container

| Subclass | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|
| 0 | Bag | Bag | Bag |
| 1 | Soul Bag | Soul Bag | Soul Bag |
| 2 | Herb Bag | Herb Bag | Herb Bag |
| 3 | Enchanting Bag | Enchanting Bag | Enchanting Bag |
| 4 | Engineering Bag | Engineering Bag | Engineering Bag |
| 5 | — | Gem Bag | Gem Bag |
| 6 | — | Mining Bag | Mining Bag |
| 7 | — | Leatherworking Bag | Leatherworking Bag |
| 8 | — | — | Inscription Bag |

### Class 2: Weapon

| Subclass | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a | Full name |
|---|---|---|---|---|
| 0 | Axe | Axe | Axe | One-Handed Axes |
| 1 | Axe | Axe | Axe | Two-Handed Axes |
| 2 | Bow | Bow | Bow | Bows |
| 3 | Gun | Gun | Gun | Guns |
| 4 | Mace | Mace | Mace | One-Handed Maces |
| 5 | Mace | Mace | Mace | Two-Handed Maces |
| 6 | Polearm | Polearm | Polearm | Polearms |
| 7 | Sword | Sword | Sword | One-Handed Swords |
| 8 | Sword | Sword | Sword | Two-Handed Swords |
| 9 | Obsolete | Obsolete | Obsolete | — |
| 10 | Staff | Staff | Staff | Staves |
| 11 | Exotic | Exotic | Exotic | One-Handed Exotics |
| 12 | Exotic | Exotic | Exotic | Two-Handed Exotics |
| 13 | Fist Weapon | Fist Weapon | Fist Weapon | Fist Weapons |
| 14 | Miscellaneous | Miscellaneous | Miscellaneous | — |
| 15 | Dagger | Dagger | Dagger | Daggers |
| 16 | Thrown | Thrown | Thrown | Thrown |
| 17 | Spear | Spear | Spear | Spears |
| 18 | Crossbow | Crossbow | Crossbow | Crossbows |
| 19 | Wand | Wand | Wand | Wands |
| 20 | Fishing Pole | Fishing Pole | Fishing Pole | Fishing Pole / Fishing Poles |

### Class 3: Gem

| Subclass | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|
| 0 | Jewelry(OBSOLETE) | Red | Red |
| 1 | — | Blue | Blue |
| 2 | — | Yellow | Yellow |
| 3 | — | Purple | Purple |
| 4 | — | Green | Green |
| 5 | — | Orange | Orange |
| 6 | — | Meta | Meta |
| 7 | — | Simple | Simple |
| 8 | — | Prismatic | Prismatic |

### Class 4: Armor

| Subclass | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a | Full name |
|---|---|---|---|---|
| 0 | Miscellaneous | Miscellaneous | Miscellaneous | — |
| 1 | Cloth | Cloth | Cloth | Cloth |
| 2 | Leather | Leather | Leather | Leather |
| 3 | Mail | Mail | Mail | Mail |
| 4 | Plate | Plate | Plate | Plate |
| 5 | Buckler(OBSOLETE) | Buckler(OBSOLETE) | Buckler(OBSOLETE) | Bucklers |
| 6 | Shield | Shield | Shield | Shields |
| 7 | Libram | Libram | Libram | Librams |
| 8 | Idol | Idol | Idol | Idols |
| 9 | Totem | Totem | Totem | Totems |
| 10 | — | — | Sigil | Sigils |

### Class 5: Reagent

| Subclass | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|
| 0 | Reagent | Reagent | Reagent |

### Class 6: Projectile

| Subclass | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|
| 0 | Wand(OBSOLETE) | Wand(OBSOLETE) | Wand(OBSOLETE) |
| 1 | Bolt(OBSOLETE) | Bolt(OBSOLETE) | Bolt(OBSOLETE) |
| 2 | Arrow | Arrow | Arrow |
| 3 | Bullet | Bullet | Bullet |
| 4 | Thrown(OBSOLETE) | Thrown(OBSOLETE) | Thrown(OBSOLETE) |

### Class 7: Trade Goods

| Subclass | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a | Full name |
|---|---|---|---|---|
| 0 | Trade Goods | Trade Goods | Trade Goods | — |
| 1 | Parts | Parts | Parts | — |
| 2 | Explosives | Explosives | Explosives | — |
| 3 | Devices | Devices | Devices | — |
| 4 | — | Jewelcrafting | Jewelcrafting | — |
| 5 | — | Cloth | Cloth | — |
| 6 | — | Leather | Leather | — |
| 7 | — | Metal & Stone | Metal & Stone | — |
| 8 | — | Meat | Meat | — |
| 9 | — | Herb | Herb | — |
| 10 | — | Elemental | Elemental | — |
| 11 | — | Other | Other | — |
| 12 | — | Enchanting | Enchanting | — |
| 13 | — | Materials | Materials | — |
| 14 | — | — | Armor Enchantment | Armor Enchantment |
| 15 | — | — | Weapon Enchantment | Weapon Enchantment |

### Class 8: Generic(OBSOLETE)

| Subclass | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|
| 0 | Generic(OBSOLETE) | Generic(OBSOLETE) | Generic(OBSOLETE) |

### Class 9: Recipe

| Subclass | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a | Full name |
|---|---|---|---|---|
| 0 | Book | Book | Book | — |
| 1 | Leatherworking | Leatherworking | Leatherworking | — |
| 2 | Tailoring | Tailoring | Tailoring | — |
| 3 | Engineering | Engineering | Engineering | — |
| 4 | Blacksmithing | Blacksmithing | Blacksmithing | — |
| 5 | Cooking | Cooking | Cooking | — |
| 6 | Alchemy | Alchemy | Alchemy | — |
| 7 | First Aid | First Aid | First Aid | — |
| 8 | Enchanting | Enchanting | Enchanting | — |
| 9 | Fishing | Fishing | Fishing | — |
| 10 | — | Jewelcrafting | Jewelcrafting | — |
| 11 | — | — | Inscription | Inscription |

### Class 10: Money

| Subclass | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|
| 0 | Money(OBSOLETE) | Money(OBSOLETE) | Money(OBSOLETE) |

### Class 11: Quiver

| Subclass | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|
| 0 | Quiver(OBSOLETE) | Quiver(OBSOLETE) | Quiver(OBSOLETE) |
| 1 | Quiver(OBSOLETE) | Quiver(OBSOLETE) | Quiver(OBSOLETE) |
| 2 | Quiver | Quiver | Quiver |
| 3 | Ammo Pouch | Ammo Pouch | Ammo Pouch |

### Class 12: Quest

| Subclass | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|
| 0 | Quest | Quest | Quest |

### Class 13: Key

| Subclass | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|
| 0 | Key | Key | Key |
| 1 | Lockpick | Lockpick | Lockpick |

### Class 14: Permanent(OBSOLETE)

| Subclass | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|
| 0 | Permanent | Permanent | Permanent |

### Class 15: Miscellaneous

| Subclass | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a | Full name |
|---|---|---|---|---|
| 0 | Junk | Junk | Junk | — |
| 1 | — | Reagent | Reagent | — |
| 2 | — | Pet | Pet | — |
| 3 | — | Holiday | Holiday | — |
| 4 | — | Other | Other | — |
| 5 | — | Mount | Mount | Mount |

### Class 16: Glyph

| Subclass | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a | Full name |
|---|---|---|---|---|
| 1 | — | — | Warrior | Warrior |
| 2 | — | — | Paladin | Paladin |
| 3 | — | — | Hunter | Hunter |
| 4 | — | — | Rogue | Rogue |
| 5 | — | — | Priest | Priest |
| 6 | — | — | Death Knight | Death Knight |
| 7 | — | — | Shaman | Shaman |
| 8 | — | — | Mage | Mage |
| 9 | — | — | Warlock | Warlock |
| 11 | — | — | Druid | Druid |

Field names: [WoWDBDefs, ItemSubClass](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/ItemSubClass.dbd).
