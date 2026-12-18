# ItemSet (game client file)

`ItemSet.dbc` is a file of the game client, not of the database. It lists the sets of items: a player who wears several items of a set gets bonuses, more of them as more items of the set are worn. The database only stores the number of a set.

**Used by:** [`item_template.item_set`](../tables/item_template.md#equipment): the set an item belongs to. 0 = none.

**Rows:** Vanilla 1.12.1: 172, TBC 2.4.3: 373, WotLK 3.3.5a: 509.

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| Name | Name of the set. |
| ItemID (17 fields) | The items of the set. The servers do not read this list: an item is in a set by its own `item_template.item_set`. |
| SetSpellID (8 fields) | The bonuses: spells, rows of [`spell`](../tables/spell.md), applied to the player while enough items of the set are worn. 0 = none. |
| SetThreshold (8 fields) | For each bonus, how many items of the set the player must wear. |
| RequiredSkill, RequiredSkillRank | A skill (a row of [SkillLine](SkillLine.md)) and its level: a player below that level gets no bonus from the set. 0 = none. |

## Some sets

Each bonus is written *items worn: spell*.

| ID | Name | Items | Skill needed | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|---|---|---|
| 1 | The Gladiator | 5 | — | 2: 9761, 3: 7514, 4: 9140, 5: 7597 | 2: 41863, 3: 41864, 4: 41861, 5: 41862 | 2: 41863, 3: 41864, 4: 41861, 5: 41862 |
| 181 | Magister's Regalia | 8 | — | 2: 29091, 4: 30777, 6: 27867, 8: 18679 | 2: 29091, 4: 30777, 6: 27867, 8: 41822 | 2: 29091, 4: 30777, 6: 27867, 8: 41822 |
| 201 | Arcanist Regalia | 8 | — | 3: 9346, 5: 26175, 8: 23545 | 3: 41657, 5: 41656, 8: 23545 | 3: 41657, 5: 41656, 8: 23545 |
| 421 | Bloodvine Garb | 3 | Tailoring 300 | 3: 18382 | 3: 41676 | 3: 41676 |
| 883 | Bloodmage's Regalia | 5 | — | — | — | 2: 70752, 4: 70748 |

Rows keep their number from one client to the next. Many sets of Vanilla get other bonus spells in TBC (The Gladiator above); a few change again in WotLK.

Field names: [WoWDBDefs, ItemSet](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/ItemSet.dbd).
