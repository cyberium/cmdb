# Concepts

What every table of cmdb has in common. Read this page once; the table pages only link to it.

## Expansions

cmdb holds the world of three expansions in one database:

| Expansion | Bit | Game client |
|---|---|---|
| Vanilla | 1 | 1.12.1 |
| TBC | 2 | 2.4.3 |
| WotLK | 4 | 3.3.5a |

A column `expansion_mask` adds these bits together: 7 = all three, 6 = TBC and WotLK, 1 = Vanilla only. The table `meta_expansion` lists them.

## Values per expansion

A thing that exists in several expansions is stored once. Only what differs is stored again. There are three kinds of tables.

### Tables with an override table

The large tables keep one row per thing, with the values of the most recent expansion that has it, and a second table, `<table>_override`, for the older expansions that differ:

[`creature_template`](tables/creature_template.md), [`gameobject_template`](tables/gameobject_template.md), [`item_template`](tables/item_template.md), [`quest_template`](tables/quest_template.md), [`spell`](tables/spell.md), [`creature`](tables/creature.md#creature), [`gameobject`](tables/gameobject.md#gameobject).

An override row says for which expansions it counts (`expansion_mask`) and which of its columns replace the base values (`override_mask` and `override_mask_2`, one bit per column). The bit of each column is given by the table `meta_override_column`. A column whose bit is not set keeps the base value.

To read the values of one expansion, a core needs two queries, here for WotLK (bit 4):

```sql
SELECT * FROM creature_template          WHERE (expansion_mask & 4) != 0;
SELECT * FROM creature_template_override WHERE (expansion_mask & 4) != 0;
```

Then, for each override row, it replaces the columns whose bit is set, an empty value included. A thing has at most one override row for a given expansion.

Example (an illustration): a creature exists in the three expansions, with scale 1.0 in TBC and WotLK and 0.5 in Vanilla. Its row in `creature_template` holds 1.0 with `expansion_mask` 7; one row of [`creature_template_override`](tables/creature_template.md#creature_template_override) holds 0.5 with `expansion_mask` 1 and the bit of `scale` set.

### Tables with versions

Every other table that has an `expansion_mask` column keeps one row per version: a row counts for the expansions of its mask. A core reads the rows whose mask holds its bit:

```sql
SELECT * FROM loot_item WHERE (expansion_mask & 4) != 0;
```

For a given key, there is never more than one row for the same expansion.

### Shared tables

A few tables have no `expansion_mask`: they hold things shared by every expansion (for example [`conditions`](tables/conditions.md), [`creature_equipment`](tables/creature_equipment.md)). The rows that use them carry the mask.

## Columns that do not exist in an expansion

Some columns only exist in the later expansions (for example `creature_template.vehicle_id`, WotLK only). For the other expansions they hold a value, but it means nothing there. The table `meta_absent_column` lists them, and the table pages mark them *TBC, WotLK* or *WotLK*.

Some tables are read by the servers of some expansions only (for example `quest_poi`, WotLK only). For the other expansions, such a table has no row, and `meta_absent_column` lists its columns that hold game data. The table pages say which servers read them.

## Flags

A *flags* column holds named bits. In cmdb **a bit means the same thing in every expansion**, even where the game used another bit in another version.

- `meta_flag_bit` gives the name and meaning of each bit of each flags column. The same list is in [Flags](FLAGS.md).
- `meta_flag_legacy` gives, for each expansion, the bit the game uses for it. A core uses it to send the right bits to the game client.

## Translations

Texts are stored in English in the table itself (`name`, `title`, `text`…). The other languages are in a table of the same name ending in `_locale` (for example [`creature_template_locale`](tables/translations.md)), one row per language: `koKR`, `frFR`, `deDE`, `zhCN`, `zhTW`, `esES`, `esMX`, `ruRU`, `ptBR`. When a language has no row, the game shows the English text.

## Identifiers

- **The game's numbers.** Creatures, items, quests, spells, game objects… keep the numbers of the game, so a value seen in the game client or in a packet capture is the same here.
- **Numbers made by cmdb.** A few tables need numbers the game does not give (for example a text that has no official number). They are in ranges listed by `meta_id_range`: for example [`broadcast_text`](tables/broadcast_text.md#broadcast_text) from 1,000,000.
- **Numbers reused by the game.** Blizzard sometimes reused a number for another thing in a later expansion: creature 29 is a *Dragon Spawn* in Vanilla and TBC, and *Kanrethad* in WotLK. Each expansion simply has its own values, as above. `meta_recycled_id` lists these numbers, with a label for each.

## Values and units

- **Real numbers** are stored as double precision; the servers read them as 32-bit floats.
- **Texts** are UTF-8.
- **Times:** a column ending in `_ms` is in milliseconds, in `_sec` in seconds.
- **Distances** are in yards, **money** in copper (1 gold = 100 silver = 10,000 copper).
- **Optional** columns may be empty (NULL): the table pages say what an empty value means.

## Game client files

Many columns hold the number of a row of a file of the game client (`.dbc` files): factions, models, families… These files are not in cmdb: each server reads them from the game client of its expansion. Each file used has its page in [client/](client/), with what it holds in each expansion.

## Tables of the format

These tables describe the database itself. They are not changed by updates.

| Table | What it holds |
|---|---|
| `meta_expansion` | The expansions and their bits. |
| `meta_override_column` | The bit of each column in `override_mask` / `override_mask_2`. |
| `meta_absent_column` | The columns that do not exist in an expansion. |
| `meta_flag_bit`, `meta_flag_legacy` | The bits of the flags columns, and the game's bit for each expansion. |
| `meta_flag_absence` | The flag bits that do not exist in an expansion. |
| `meta_go_type_field` | What each data field of a game object means, for each type of game object and each expansion. |
| `meta_id_range` | The ranges of numbers made by cmdb. |
| `meta_recycled_id` | The numbers reused by the game for another thing. |
| `meta_release` | The version of this copy of the database: see [Updates](../updates/README.md). |
| `meta_id_remap` | The numbers that differ from the former CMaNGOS databases, for tools that read both. |

Tables whose name starts with `legacy_` are archives kept for reference: no server reads them.
