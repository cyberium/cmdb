# gameobject_template

One row per kind of game object: doors, chests, herbs and ore veins, traps, chairs, signs, mailboxes… Every object placed in the world (table [`gameobject`](../tables/gameobject.md#gameobject)) points to one of these templates.

- **Key:** `entry`.
- **Expansions:** `expansion_mask` says in which expansions the object exists (1 = Vanilla, 2 = TBC, 4 = WotLK, added together). The values below are the ones the most recent of these expansions uses. When an older expansion uses other values, they are in [`gameobject_template_override`](#gameobject_template_override): see [Values per expansion](../concepts.md#values-per-expansion).
- **Type:** `go_type` decides what the object does, and what its data fields mean: see [gameobject_template_data](#gameobject_template_data).
- **Flags:** a *flags* column holds named bits. A bit means the same thing in every expansion. The names are listed in [Flags](../FLAGS.md).

A column marked *TBC, WotLK* or *WotLK* does not exist in the older expansions.

## Identity

| Column | Type | Meaning |
|---|---|---|
| `entry` | integer | Identifier of the template. |
| `expansion_mask` | integer | Expansions where the object exists (see above). |
| `go_type` | integer | What the object is: 0 door, 3 chest, 6 trap… See [Types](#types). |
| `name` | text | Name shown in game, in English. Other languages: [`gameobject_template_locale`](../tables/translations.md). |
| `icon_name` | text, optional | Mouse cursor shown over the object, for example `Point` or `Quest`. Empty = the default cursor. |
| `opening_text` | text, optional | Text of the cast bar while a player opens it. Empty = the default text. *TBC, WotLK* |
| `closing_text` | text, optional | Text of the cast bar while a player closes it. Empty = the default text. *TBC, WotLK* |

## Look

| Column | Type | Meaning |
|---|---|---|
| `display_id` | integer | Its 3D model: a row of [GameObjectDisplayInfo](../client/GameObjectDisplayInfo.md). |
| `size` | real | Size of the model. 1.0 = normal size. |

The other looks a spell can give it are in [`gameobject_template_artkit`](#gameobject_template_artkit).

## Use

| Column | Type | Meaning |
|---|---|---|
| [`faction`](../tables/faction.md) | integer | Who can use it, and who its traps attack: a row of [FactionTemplate](../client/FactionTemplate.md). 0 = none. |
| `lock_id` | integer, optional | What opening it needs (a key, a skill such as mining or lockpicking, a spell): a row of [Lock](../client/Lock.md). Empty = no lock. |
| `linked_trap_id` | integer, optional | Trap set off together with this object: another `entry` of this table. Empty = none. |
| `page_text_id` | integer, optional | First page of text it shows (books, plaques): a row of [`page_text`](../tables/page_text.md#page_text). Empty = none. |
| `gossip_menu_id` | integer, optional | Dialogue menu it opens: a row of [`gossip_menu`](../tables/gossip_menu.md#gossip_menu). Empty = none. |
| `auto_close_ms` | real, optional | How long it stays open or active after use before it resets by itself, in milliseconds (doors, buttons, traps…). It may have a fraction. Empty = it does not reset by itself. |
| `custom_data_1` | integer | A value used only by the server, with a meaning that depends on the type. Trap (type 6): who sets it off: 0 hostile units, 1 friendly units, 2 everyone. Summoning ritual (type 18): delay before the summoning once enough players have joined, in milliseconds; 0 = at once. Other types: not used. |
| [`string_id`](../tables/string_id.md) | integer, optional | Tag that scripts use to find this object: a row of `string_id`. |

In the game data of Vanilla and TBC, the closing time counts in 1/65,536 of a second: the number sent to the game client is `auto_close_ms` × 65.536. In WotLK it counts in milliseconds, as here.

## Loot

| Column | Type | Meaning |
|---|---|---|
| `loot_id` | integer, optional | Items inside: the rows of [`loot_item`](loot_item.md) with `loot_type = 'gameobject'` and this id. Empty = no item. |
| `min_money_loot` | integer | Smallest amount of money inside, in copper (1 gold = 10,000 copper). |
| `max_money_loot` | integer | Largest amount of money inside, in copper. |

## Flags

| Column | Meaning |
|---|---|
| `go_flags` | State sent to the game client: in use, locked, cannot be selected, triggered, damaged… |
| `go_extra_flags` | Behaviour on the server: always active, custom animation on use… |

## Types

`go_type` uses the game's numbers:

| Type | Object | Type | Object |
|---|---|---|---|
| 0 | door | 18 | summoning ritual |
| 1 | button | 19 | mailbox |
| 2 | quest giver | 20 | auction house |
| 3 | chest (also herbs and ore veins) | 21 | guard post |
| 4 | binder | 22 | spell caster |
| 5 | generic | 23 | meeting stone |
| 6 | trap | 24 | flag stand |
| 7 | chair | 25 | fishing hole |
| 8 | spell focus (forge, anvil, fire…) | 26 | flag drop |
| 9 | text (books, plaques) | 27 | mini game |
| 10 | goober (an object the player clicks) | 28 | lottery kiosk |
| 11 | transport (elevator) | 29 | capture point |
| 12 | area damage | 30 | aura generator |
| 13 | camera | 31 | dungeon difficulty *TBC, WotLK* |
| 14 | map object | 32 | barber chair *TBC, WotLK* |
| 15 | moving transport (ship, zeppelin) | 33 | destructible building *TBC, WotLK* |
| 16 | duel flag | 34 | guild bank *TBC, WotLK* |
| 17 | fishing bobber | 35 | trap door *WotLK* |

## gameobject_template_override

The values of the older expansions, when they differ from the base row: see [Tables with an override table](../concepts.md#tables-with-an-override-table).

| Column | Type | Meaning |
|---|---|---|
| `entry` | integer | The template (`gameobject_template.entry`). |
| `expansion_mask` | integer | Expansions this row counts for. |
| `override_mask` | integer | Which columns of this row replace the base values: one bit per column, given by `meta_override_column`. |
| every other column | | Same name and meaning as in `gameobject_template`. Read only when its bit is set in `override_mask`. |

## gameobject_template_data

The data fields of the object. The game gives every object 24 numbered fields (0 to 23), whose meaning depends on `go_type`: for a chest, field 2 is the restock time; for a trap, field 2 is the size of the area that sets it off. This table holds the fields that are not 0 and that have no column of their own in `gameobject_template`.

- **Key:** `gameobject_id`, `data_index`, `expansion_mask`.
- **Expansions:** a row counts for the expansions of its mask: see [Tables with versions](../concepts.md#tables-with-versions).

| Column | Type | Meaning |
|---|---|---|
| `gameobject_id` | integer | The template (`gameobject_template.entry`). |
| `data_index` | integer | Number of the field, 0 to 23. |
| `expansion_mask` | integer | Expansions this value counts for. |
| `value` | integer | Value of the field, as the game sends it to the client. Never 0: a field without a row is 0. |

### Reading the data fields

The table `meta_go_type_field` names every field of every type, for each expansion:

| Column | Meaning |
|---|---|
| `go_type`, `data_index` | The type and the field. |
| `expansion_mask` | Expansions where the field has this name. A field can change meaning from one expansion to the next. |
| `field_name` | The game's name of the field, for example `lockId`, `lootId`, `chestRestockTime`, `diameter`. A name `dataN` means the field has no known use for this type. |
| `unit` | `ms` when the field is a time in milliseconds. Empty = the game's own number. |
| `ref_kind` | When set, the field is not in `gameobject_template_data` but in the column of `gameobject_template` named here (`lock_id`, `loot_id`, `linked_trap_id`, `page_text_id`, `gossip_menu_id`, `auto_close_ms`). |

To rebuild the 24 fields of one object for one expansion: start with 24 zeros, put the values of `gameobject_template_data`, then put each column named by `ref_kind` into its field, when that column is not empty. A column that is empty leaves the field as it is: when the number names nothing that exists in that expansion, it stays in `gameobject_template_data`.

Example, the named fields of one object in WotLK (bit 4):

```sql
SELECT f.data_index, f.field_name, d.value
FROM gameobject_template g
JOIN gameobject_template_data d ON d.gameobject_id = g.entry AND (d.expansion_mask & 4) != 0
JOIN meta_go_type_field f ON f.go_type = g.go_type AND f.data_index = d.data_index AND (f.expansion_mask & 4) != 0
WHERE g.entry = ?;
```

For an older expansion, take `go_type` from the override row when its bit is set.

## gameobject_template_quest_item

Items for quests that the object can hold, sent to the game client with the description of the object. *WotLK*

- **Key:** `gameobject_id`, `slot`, `expansion_mask`.

| Column | Type | Meaning |
|---|---|---|
| `gameobject_id` | integer | The template (`gameobject_template.entry`). |
| `slot` | integer | Position in the list, 1 to 6. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `item_id` | integer | The item: a row of [`item_template`](item_template.md). |

## gameobject_template_artkit

Other looks (art kits) that a spell can give the object. Only the TBC and WotLK servers read this table.

- **Key:** `gameobject_id`, `slot`, `expansion_mask`.

| Column | Type | Meaning |
|---|---|---|
| `gameobject_id` | integer | The template (`gameobject_template.entry`). |
| `slot` | integer | Number of the look, 0 to 3. A spell that tells the object to use look *n* takes the row of slot *n*. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `artkit_id` | integer | The look: a row of [GameObjectArtKit](../client/GameObjectArtKit.md). |

## Related tables

| Table | What it holds |
|---|---|
| `gameobject_template_locale` | Name and cast bar texts in other languages. |
| [`loot_item`](loot_item.md) | What it contains (through `loot_id`). |
| `gameobject` | Each object placed in the world. |
| [`gameobject_quest`](../tables/quest_template.md#gameobject_quest) | Quests it gives and takes back. |
| [`gameobject_quest_greeting`](../tables/creature_quest_greeting.md#gameobject_quest_greeting) | Greeting text of an object that gives quests. |
| [`quest_req_goal`](../tables/quest_template.md#quest_req_goal) | Quests that ask a player to use it. |
| [`transport`](../tables/transport.md) | Ships and zeppelins that use it. |
