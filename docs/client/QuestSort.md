# QuestSort (game client file)

`QuestSort.dbc` is a file of the game client, not of the database. It lists the headings of the quest log that are not zones: classes, professions, holidays, special quests. The database only stores the number of a heading.

**Used by:** [`quest_template.zone_or_sort`](../tables/quest_template.md#identity), as a negative number: −82 is heading 82, *Shaman*. A positive number there is a zone, not a row of this file.

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number of the heading. The database stores minus this number. |
| SortName | Name of the heading in the quest log. |

## The headings

| ID | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|
| 1 | Epic | Epic | Epic |
| 21 | REUSE - old wailing caverns | REUSE - old wailing caverns | REUSE - old wailing caverns |
| 22 | Seasonal | Seasonal | Seasonal |
| 23 | REUSE - old undercity one | REUSE - old undercity one | REUSE - old undercity one |
| 24 | Herbalism | Herbalism | Herbalism |
| 25 | REUSE - old scarlet monastery | Battlegrounds | Battlegrounds |
| 41 | REUSE - old uldaman | REUSE - old uldaman | Day of the Dead |
| 61 | Warlock | Warlock | Warlock |
| 81 | Warrior | Warrior | Warrior |
| 82 | Shaman | Shaman | Shaman |
| 101 | Fishing | Fishing | Fishing |
| 121 | Blacksmithing | Blacksmithing | Blacksmithing |
| 141 | Paladin | Paladin | Paladin |
| 161 | Mage | Mage | Mage |
| 162 | Rogue | Rogue | Rogue |
| 181 | Alchemy | Alchemy | Alchemy |
| 182 | Leatherworking | Leatherworking | Leatherworking |
| 201 | Engineering | Engineering | Engineering |
| 221 | Treasure Map | Treasure Map | Treasure Map |
| 241 | REUSE - old sunken temple | REUSE - old sunken temple | Tournament |
| 261 | Hunter | Hunter | Hunter |
| 262 | Priest | Priest | Priest |
| 263 | Druid | Druid | Druid |
| 264 | Tailoring | Tailoring | Tailoring |
| 284 | Special | Special | Special |
| 304 | Cooking | Cooking | Cooking |
| 324 | First Aid | First Aid | First Aid |
| 344 | Legendary | Legendary | Legendary |
| 364 | Darkmoon Faire | Darkmoon Faire | Darkmoon Faire |
| 365 | Ahn'Qiraj War | Ahn'Qiraj War | Ahn'Qiraj War |
| 366 | Lunar Festival | Lunar Festival | Lunar Festival |
| 367 | Reputation | Reputation | Reputation |
| 368 | Invasion | Invasion | Invasion |
| 369 | Midsummer | Midsummer | Midsummer |
| 370 | — | Brewfest | Brewfest |
| 371 | — | — | Inscription |
| 372 | — | — | Death Knight |
| 373 | — | — | Jewelcrafting |
| 374 | — | — | Noblegarden |
| 375 | — | — | Pilgrim's Bounty |
| 376 | — | — | Love is in the Air |

The names that start with *REUSE* are the names written in the client file. Heading 25 becomes *Battlegrounds* in TBC; 41 becomes *Day of the Dead* and 241 *Tournament* in WotLK.

Field names: [WoWDBDefs, QuestSort](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/QuestSort.dbd).
