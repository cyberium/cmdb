# GemProperties (game client file)

`GemProperties.dbc` is a file of the game client, not of the database. It lists what a gem does once set in a socket of an item: its bonus and its colour. The database only stores the number of a row.

**Exists in:** TBC 2.4.3 and WotLK 3.3.5a. The Vanilla client has no such file: it has no gems.

**Used by:** [`item_template.gem_properties`](../tables/item_template.md#equipment): what the item does as a gem. 0 = not a gem.

**Rows:** TBC 2.4.3: 263, WotLK 3.3.5a: 626.

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| Enchant_ID | The bonus of the gem: a row of [SpellItemEnchantment](SpellItemEnchantment.md). |
| Type | The colour of the gem, in bits: 1 meta, 2 red, 4 yellow, 8 blue. A gem of two or three colours has their bits. |

The other fields (Maxcount_inv, Maxcount_item) are not read by the servers.

## The colours

A gem matches a socket when they share a colour bit (the colours of a socket: [`item_socket`](../tables/item_template.md#item_socket)). The socket bonus of an item needs every socket matched. The values of Type match the subclasses of gems in [ItemSubClass](ItemSubClass.md) (class 3):

| Type | Colours | Subclass of the gem |
|---|---|---|
| 1 | meta | Meta |
| 2 | red | Red |
| 4 | yellow | Yellow |
| 8 | blue | Blue |
| 6 | red and yellow | Orange |
| 10 | red and blue | Purple |
| 12 | yellow and blue | Green |
| 14 | red, yellow and blue | Prismatic |

## Some gems

| ID | Gem | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|
| 81 | Bold Living Ruby | +8 Strength (red) | +8 Strength (red) |
| 101 | Brilliant Dawnstone | +8 Intellect (yellow) | +8 Intellect (yellow) |
| 87 | Solid Star of Elune | +12 Stamina (blue) | +12 Stamina (blue) |
| 145 | Glinting Noble Topaz | +4 Hit Rating and +4 Agility (red, yellow) | +4 Hit Rating and +4 Agility (red, yellow) |
| 581 | Relentless Earthstorm Diamond | +12 Agility & 3% Increased Critical Damage (meta) | +12 Agility and 3% Increased Critical Damage (meta) |
| 1287 | Bold Cardinal Ruby | — | +20 Strength (red) |
| 1629 | Nightmare Tear | — | +10 All Stats (red, yellow, blue) |

Rows of TBC keep their number and content in WotLK; the bonus they point to may be renamed (*Spell Damage* becomes *Spell Power*, for example).

Field names: [WoWDBDefs, GemProperties](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/GemProperties.dbd).
