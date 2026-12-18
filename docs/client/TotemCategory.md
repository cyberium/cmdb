# TotemCategory (game client file)

`TotemCategory.dbc` is a file of the game client, not of the database. It lists the kinds of tools a spell can require the caster to carry (a mining pick, a blacksmith hammer, a runed rod, a shaman's totem). Any item of the right kind will do. The database only stores the number of a kind.

**Exists in:** TBC 2.4.3 and WotLK 3.3.5a. The Vanilla client has no such file: its spells only name the tool items themselves ([`spell.totem_1`, `totem_2`](../tables/spell.md#requirements)).

**Used by:**

- [`item_template.totem_category`](../tables/item_template.md#use): the kind of tool an item counts as. 0 = none.
- [`spell.totem_category_1`, `spell.totem_category_2`](../tables/spell.md#requirements): the kinds of tool the caster must carry. 0 = none.

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| Name | Name of the kind of tool. |
| TotemCategoryType | Family of tools. A tool only counts for kinds of its own family. |
| TotemCategoryMask | Bits of the kind. An item counts as a required kind when both are of the same family and the item's mask holds every bit of the required mask. |

So a better tool replaces a lesser one: a *Runed Arcanite Rod* (mask 0x1F) counts as a *Runed Copper Rod* (0x1), a *Master Totem* (0xF) as each of the four totems, and in WotLK a *Gnomish Army Knife* (0x3F) as each of the tools 0x1 to 0x20 of family 24 (blacksmith hammer, mining pick, skinning knife, flint and tinder…).

## The kinds of tools

| ID | TBC 2.4.3 | WotLK 3.3.5a | Family | Mask |
|---|---|---|---|---|
| 1 | Skinning Knife | Skinning Knife (OLD) | 1 | 0x1 |
| 2 | Earth Totem | Earth Totem | 2 | 0x1 |
| 3 | Air Totem | Air Totem | 2 | 0x2 |
| 4 | Fire Totem | Fire Totem | 2 | 0x4 |
| 5 | Water Totem | Water Totem | 2 | 0x8 |
| 6 | Runed Copper Rod | Runed Copper Rod | 3 | 0x1 |
| 7 | Runed Silver Rod | Runed Silver Rod | 3 | 0x3 |
| 8 | Runed Golden Rod | Runed Golden Rod | 3 | 0x7 |
| 9 | Runed Truesilver Rod | Runed Truesilver Rod | 3 | 0xF |
| 10 | Runed Arcanite Rod | Runed Arcanite Rod | 3 | 0x1F |
| 11 | Mining Pick | Mining Pick (OLD) | 21 | 0x1 |
| 12 | Philosopher's Stone | Philosopher's Stone | 22 | 0x1 |
| 13 | Blacksmith Hammer | Blacksmith Hammer (OLD) | 23 | 0x1 |
| 14 | Arclight Spanner | Arclight Spanner | 24 | 0x1 |
| 15 | Gyromatic Micro-Adjustor | Gyromatic Micro-Adjustor | 24 | 0x2 |
| 21 | Master Totem | Master Totem | 2 | 0xF |
| 41 | Runed Fel Iron Rod | Runed Fel Iron Rod | 3 | 0x3F |
| 62 | Runed Adamantite Rod | Runed Adamantite Rod | 3 | 0x7F |
| 63 | Runed Eternium Rod | Runed Eternium Rod | 3 | 0xFF |
| 81 | — | Hollow Quill | 22 | 0x4 |
| 101 | — | Runed Azurite Rod | 3 | 0x1FF |
| 121 | — | Virtuoso Inking Set | 24 | 0x80000000 |
| 141 | — | Drums | 24 | 0x40000000 |
| 161 | — | Gnomish Army Knife | 24 | 0x3F |
| 162 | — | Blacksmith Hammer | 24 | 0x4 |
| 165 | — | Mining Pick | 24 | 0x8 |
| 166 | — | Skinning Knife | 24 | 0x10 |
| 167 | — | Hammer Pick | 24 | 0xC |
| 168 | — | Bladed Pickaxe | 24 | 0x18 |
| 169 | — | Flint and Tinder | 24 | 0x20 |
| 189 | — | Runed Cobalt Rod (DO NOT USE) | 3 | 0x1FF |
| 190 | — | Runed Titanium Rod | 3 | 0x3FF |

In WotLK the skinning knife, the mining pick and the blacksmith hammer move to family 24 under new numbers (166, 165, 162); their old rows 1, 11 and 13 are renamed *(OLD)*.

Field names: [WoWDBDefs, TotemCategory](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/TotemCategory.dbd).
