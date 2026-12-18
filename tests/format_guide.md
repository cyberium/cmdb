# `cmdb` implementation guide

[Specification index](README.md)

This guide explains how to **read** `cmdb` the way the core of an expansion would, and how to **write** to the database
without breaking its invariants. It complements the table-by-table specification (generated, see the [index](README.md)).
The reference library is [`tools/cmdb_read.py`](../../tools/cmdb_read.py): a core loader must return exactly the same
rows as it does.

**Checked examples.** Every ` ```sql check ` block is run by `python3 -I tools/spec.py --check` on an in-memory copy of
`out/cmdb.sqlite` (writes never touch the file), in the order of the guide; the ` ```text ` block that follows is the
expected result, compared line by line (`NULL` = NULL value). A block marked `reader=<table>` is run for each expansion
(`:b` = its bit) and compared, row for row, with `CmdbReader.rows(<table>, b)`; a block marked `flags=<table.column>` is
run for each value of the column present in the database and compared with `schema.flags.to_legacy`. If the database or
the code changes and an example no longer holds, the check fails.

## 1. Expansions

An expansion is a **bit** of `meta_expansion`. Every `expansion_mask` in the database is a set of these bits.

```sql check
SELECT expansion_bit, code, client_build FROM meta_expansion ORDER BY expansion_bit;
```
```text
expansion_bit | code | client_build
1 | vanilla | 5875
2 | tbc | 8606
4 | wotlk | 12340
```

A 4th expansion would be one more row (bit 8): no table is rebuilt (D24). A loader therefore reads the bit of its
expansion from `meta_expansion` (by its `code`), never a constant.

## 2. Reading an expansion

### 2.1 Three kinds of tables

The schema alone tells how to read a table (`CmdbReader.kind`):

1. **Pattern A**: the `<t>_override` table exists (7 wide tables);
2. **versioned**: the table has an `expansion_mask` column (identity + version, set tables, ordered lists, technical
   keys);
3. **maskless**: neither (registries and `meta_*` contracts except `meta_recycled_id` and `meta_go_type_field`, which
   have a mask; `conditions` and `creature_equipment`, addressed by content): every row applies to every expansion; the
   rows that reference them carry the mask.

`creature_cls_override` is a versioned table, not a Pattern A override (there is no `creature_cls` table): a loader
recognizes Pattern A by the existence of the base table. The `legacy_*` tables are **archives** (D42, D59): versioned
like the others, but **never read by a core** nor referenced by an FK.

The Pattern A tables are also those of the `meta_override_column` contract (each has its overridable columns there):
this query is portable, whereas the catalog differs from one engine to another (`sqlite_master`,
`information_schema.tables`).

```sql check
SELECT DISTINCT table_name AS pattern_a FROM meta_override_column ORDER BY table_name;
```
```text
pattern_a
creature
creature_template
gameobject
gameobject_template
item_template
quest_template
spell
```

### 2.2 Versioned tables and non-contiguous masks

A row applies to the expansion of bit `b` if and only if `(expansion_mask & b) <> 0`. Non-contiguous masks are normal
(5 = vanilla + wotlk: the TBC value differs): **never** test `expansion_mask = b` or `expansion_mask >= b`.

```sql check
SELECT expansion_mask, COUNT(*) AS versions FROM broadcast_text_version GROUP BY expansion_mask ORDER BY expansion_mask;
```
```text
expansion_mask | versions
1 | 1803
2 | 1539
3 | 148
4 | 2099
5 | 53
6 | 60665
7 | 11430
```

For the same logical key, two rows have disjoint masks (non-overlap, checked by `tools/audit.py`): a loader reads at
most one row per key and per expansion. Check query (no row expected):

```sql check
SELECT a.page_text_id FROM page_text_version a
  JOIN page_text_version b ON b.page_text_id = a.page_text_id AND b.expansion_mask > a.expansion_mask
 WHERE (a.expansion_mask & b.expansion_mask) <> 0;
```
```text
page_text_id
```

Ordered lists are versioned as a whole (D25): a header `(id, expansion_mask)` and elements attached to that header by a
composite foreign key (`npc_text_version` → `npc_text_option`, `quest_poi` → `quest_poi_point`). One reads the header of
the expansion, then its elements **with the same mask**.

### 2.3 Pattern A: canonical record + overrides

The 7 wide tables (`creature_template`, `gameobject_template`, `item_template`, `quest_template`, `spell`, `creature`,
`gameobject`) have one base row per key: its `expansion_mask` says where the entity exists, and its values are those of
**the most recent expansion** of that mask. The other expansions are in `<t>_override`: one row per (key, subset of
expansions), with `override_mask` (and `override_mask_2` beyond 63 columns) whose bit k says that the column of bit k
(`meta_override_column` contract) takes the value of the override, **NULL included**.

Exact algorithm of `CmdbReader.rows` (and of the future loaders) for the expansion of bit `b`:

1. `SELECT * FROM <t> WHERE (expansion_mask & :b) <> 0`: the records of the expansion;
2. `SELECT * FROM <t>_override WHERE (expansion_mask & :b) <> 0`: at most one override per key, and always on a record
   from step 1 (otherwise the database is invalid: `CmdbReadError`);
3. for each column `c` of bit `k` of word `w` (`meta_override_column`): if bit `k` of word `w` of the override is set,
   `c` takes the value of the override, even NULL; otherwise that of the record.

An override column without a bit in `meta_override_column`, or a set bit without a column, or an expansion bit absent
from `meta_expansion`, is an error: the loader rejects the database (`CmdbReadError`, auditor [10] and [11]). The bits
are **frozen** in the model (`schema/override_bits.py`, D50) and do not depend on the column order: an added column takes
the next free bit of its table, a removed column retires its bit, which is never given again; two words of 63 bits, hence
at most 126 overridable columns per table (schema generation fails beyond that, nothing is silently written into a
nonexistent word). `meta_override_column.bit_value` = 2^`bit_index`: a bit is tested with
`(override_mask & bit_value) <> 0` and set with `override_mask | bit_value`, without shifting in SQL (D47).

```sql check
SELECT column_name, mask_word, bit_index FROM meta_override_column
 WHERE table_name = 'creature_template' AND column_name IN ('name', 'subname', 'faction', 'npc_flags', 'pvp_flags')
 ORDER BY mask_word, bit_index;
```
```text
column_name | mask_word | bit_index
name | 1 | 0
subname | 1 | 1
faction | 1 | 5
npc_flags | 1 | 12
pvp_flags | 2 | 11
```

The same read in a single query (selected columns; a column of word 2 tests `override_mask_2`). This block is compared
with `CmdbReader.rows('creature_template', b)` on **all** the records of the 3 expansions:

```sql check reader=creature_template
SELECT b.entry,
       CASE WHEN (o.override_mask & 1) <> 0 THEN o.name ELSE b.name END AS name,
       CASE WHEN (o.override_mask & 2) <> 0 THEN o.subname ELSE b.subname END AS subname,
       CASE WHEN (o.override_mask & 32) <> 0 THEN o.faction ELSE b.faction END AS faction,
       CASE WHEN (o.override_mask & 4096) <> 0 THEN o.npc_flags ELSE b.npc_flags END AS npc_flags,
       CASE WHEN (o.override_mask_2 & 2048) <> 0 THEN o.pvp_flags ELSE b.pvp_flags END AS pvp_flags
  FROM creature_template b
  LEFT JOIN creature_template_override o ON o.entry = b.entry AND (o.expansion_mask & :b) <> 0
 WHERE (b.expansion_mask & :b) <> 0
```

Example: creature 29 is an ID recycled by Blizzard (Dragon Spawn in 1.12 and 2.4.3, Kanrethad in 3.3.5a); the record
carries the WotLK values, the override those of the other two:

```sql check
SELECT x.code, b.entry,
       CASE WHEN (o.override_mask & 1) <> 0 THEN o.name ELSE b.name END AS name,
       CASE WHEN (o.override_mask & 2) <> 0 THEN o.subname ELSE b.subname END AS subname
  FROM meta_expansion x
  JOIN creature_template b ON b.entry = 29 AND (b.expansion_mask & x.expansion_bit) <> 0
  LEFT JOIN creature_template_override o ON o.entry = b.entry AND (o.expansion_mask & x.expansion_bit) <> 0
 ORDER BY x.expansion_bit;
```
```text
code | entry | name | subname
vanilla | 29 | Dragon Spawn | NULL
tbc | 29 | Dragon Spawn | NULL
wotlk | 29 | Kanrethad | Master of Death
```

In Python: `CmdbReader("out/cmdb.sqlite").rows("creature_template", "v", "entry = 29")`.

### 2.4 "Not applicable" columns (D24)

A column absent from the source of an expansion (e.g. `creature_template.hover_height`, 3.3.5a only) is never
overridden for it: the reader returns the value of the record, and the core of that expansion simply has no column to
read. The specification of each column says "present in the sources of …; not applicable to …", and the list is
machine-readable in `meta_absent_column` (D48; recomputed from the sources by `tools/value_check.py`):

```sql check
SELECT a.column_name, x.code FROM meta_absent_column a JOIN meta_expansion x ON x.expansion_bit = a.expansion_bit
 WHERE a.table_name = 'creature_template' AND a.column_name IN ('hover_height', 'expansion')
 ORDER BY a.column_name, x.expansion_bit;
```
```text
column_name | code
expansion | vanilla
hover_height | vanilla
hover_height | tbc
```

### 2.5 Order of lists

A core reads some lists in an order that changes the game; cmdb keeps it that way (checked by `tools/audit.py` [5b] and
`tools/value_check.py`):

- **Loot**: the cores load `*_loot_template` without `ORDER BY`, hence in the order of the primary key `(entry, item)`:
  items and reference calls **interleaved** by item number. This order decides the display and which items are cut
  beyond `MAX_NR_LOOT_ITEMS` = 16 (`LootMgr.cpp`). cmdb separates items (`loot_item`) and references
  (`loot_reference_link`): the load order of a loot is rebuilt by merging both by increasing **order number**, `item_id`
  for an item, `COALESCE(placeholder_item_id, loot_reference_id)` for a reference (R-LOOTREF). This number is unique per
  (loot, expansion): auditor [5b] checks it.
- **Vendors**: **personal list first** (id = 1,000,000 + entry, range of `meta_id_range`), then the shared list; in each
  list, increasing `slot` (`ORDER BY slot` of the cores); at most one list of each kind per creature and expansion
  (`uint8` counter of the packet: at most 255 items sent). Same for trainers.
- **Spell effects**: `spell_effect.effect_index` = index in the DBC (0..2), never compacted (D20).
- **Points of an objective area**: increasing `quest_poi_point.point_index`, within the version of `quest_poi` (D25).

```sql check
SELECT n, kind, id FROM (
  SELECT item_id AS n, 'item' AS kind, item_id AS id FROM loot_item
   WHERE loot_type = 'creature' AND loot_id = 16845 AND (expansion_mask & 4) <> 0
  UNION ALL
  SELECT COALESCE(placeholder_item_id, loot_reference_id), 'reference', loot_reference_id FROM loot_reference_link
   WHERE loot_type = 'creature' AND loot_id = 16845 AND (expansion_mask & 4) <> 0) q
 ORDER BY n;
```
```text
n | kind | id
21877 | item | 21877
24035 | reference | 24035
27860 | item | 27860
50501 | reference | 50501
```

## 3. Flags

A flag column of cmdb (`BIGINT`, bits 0..62) has **the same meaning in every expansion** (D7, D31). The core of an
expansion rebuilds its original bits with `meta_flag_legacy`: for each flag stored in the expansion (`bit_index` not
NULL, status `mapped` or `client_only`), the semantic bit `bit_index` set gives bit `legacy_bit` of `legacy_column`
(`legacy_kind = 'bit'`), or the value `legacy_bit` (`'value'`: a single possible value), or 1 (`'bool'`). An original
column with no flag set is 0. This block is compared with `schema.flags.to_legacy` for each value of
`creature_template.npc_flags` of the 3 expansions:

```sql check flags=creature_template.npc_flags
SELECT l.legacy_column, SUM(l.legacy_value) AS legacy_value
  FROM meta_flag_legacy l
 WHERE l.table_name = 'creature_template' AND l.column_name = 'npc_flags' AND l.expansion_bit = :b
   AND l.bit_index IS NOT NULL AND l.status IN ('mapped', 'client_only')
   AND (:value & l.bit_value) <> 0
 GROUP BY l.legacy_column
```

`legacy_value` (what the flag adds to the original column: 2^`legacy_bit`, the value, or 1) and `bit_value`
(2^`bit_index`) are precomputed: no `<<` / `>>` shift has to be written; it would be wrong beyond 31 bits with a 32-bit
integer of PostgreSQL (D47).

Example: Corina Steele (creature 54) sells and repairs; `npc_flags = 4224` (semantic bits 7 and 12) gives
`NpcFlags = 0x4004` in 1.12 and `0x1080` in 2.4.3 / 3.3.5a:

```sql check
SELECT x.code, l.flag_name, l.bit_index, l.legacy_column, l.legacy_bit
  FROM meta_expansion x
  JOIN meta_flag_legacy l ON l.expansion_bit = x.expansion_bit
 WHERE l.table_name = 'creature_template' AND l.column_name = 'npc_flags'
   AND l.bit_index IS NOT NULL AND l.status IN ('mapped', 'client_only')
   AND (4224 & l.bit_value) <> 0
 ORDER BY x.expansion_bit, l.bit_index;
```
```text
code | flag_name | bit_index | legacy_column | legacy_bit
vanilla | vendor | 7 | creature_template.NpcFlags | 2
vanilla | repair | 12 | creature_template.NpcFlags | 14
tbc | vendor | 7 | creature_template.NpcFlags | 7
tbc | repair | 12 | creature_template.NpcFlags | 12
wotlk | vendor | 7 | creature_template.NpcFlags | 7
wotlk | repair | 12 | creature_template.NpcFlags | 12
```

What a loader needs to know:

- **Reverse direction** (original bits → cmdb, for an import tool): same table; an original bit absent from
  `meta_flag_legacy` is an error (D7: no bit silently lost); a `deprecated_noop` flag (no effect in the expansion,
  `bit_index` NULL) is removed (rule `R-FLAG-NOOP`).
- **Absence**: `meta_flag_absence` lists the numbered flags absent from an expansion: `reject` = a value of that
  expansion that carries it is invalid; `inert` = the whole column does not exist in the expansion (e.g. `unit_flags_2`
  before 3.3.5a), nothing is projected (D31 Q1).
- **One original column, two cmdb columns**: in 1.12 / 2.4.3, `UnitFlags` receives the bits of `unit_flags` **and** the
  PvP flag of `pvp_flags` (original bit 0x1000, D31 Q2): the core ORs the two projections.
- **NULL sentinel and sign**: a few original columns have a sentinel for NULL (spawn templates: -1 = inherit; item
  masks: -1; quest masks: 0) or are signed; the specification of each flag column says so ("NULL ↔ …", "signed").

The complete table of each flag column (name, status, original bit per expansion, number of rows) is in
[`docs/FLAGS.md`](../FLAGS.md), appendix B.

## 4. Floating-point numbers (D30)

- Every floating-point number is stored as `DOUBLE PRECISION` (a double in the 3 dialects: REAL affinity in SQLite,
  `DOUBLE` in MariaDB / MySQL, `float8` in PostgreSQL), **never `FLOAT` or `REAL`** (D30, D47: `REAL` is a 32-bit float
  in PostgreSQL; MySQL converts a `FLOAT` column to text with 6 significant digits, `-7710.2456` read as `-7710.25`).
- The cores and the clients hold these values as 32-bit floats: a loader reads the `DOUBLE` then converts it to
  `float`. For each value that comes from a `FLOAT` column (or a position `DECIMAL`) of the sources, the database
  contains **the shortest decimal representation that gives back the same float32**: readable, and the core lands
  exactly on its float.
- To write a value: compute its float32, then the shortest representation that maps back to it (try 1 to 9 significant
  digits; reference: `shortest_f32` in [`generator/floats.py`](../../generator/floats.py)). Two values are equal for the
  game if their float32 are equal.

```sql check
SELECT guid, pos_x, pos_y, pos_z FROM creature WHERE guid = 334;
```
```text
guid | pos_x | pos_y | pos_z
334 | -6236.7344 | 321.1015 | 382.64227
```

## 5. Race and class masks

- `race_mask` / `class_mask`: bit = race (or class) id − 1; **NULL = unrestricted**, **0 = nobody** (D20).
- A mask that covers all the playable races (or classes) of the expansion is stored as NULL (rule `R-MASK-ALL`): to
  write "everyone", write NULL.
- Towards the expansion: a bit with no projection stored in the expansion is rejected by the auditor (e.g. blood elf and
  draenei in the 1.12 quests: their original bits there are `deprecated_noop`, removed at import); NULL becomes the
  original sentinel again (items: -1; quests, spell areas: 0). The masks of **items**, on the contrary, keep all their
  bits, unplayable races included: they go as they are to the client, whose tooltip tests the whole mask (D34).
  Original bit of each quest race per expansion (NULL = rejected):

```sql check
SELECT b.bit_index, b.flag_name,
       MAX(CASE WHEN l.expansion_bit = 1 THEN l.legacy_bit END) AS v,
       MAX(CASE WHEN l.expansion_bit = 2 THEN l.legacy_bit END) AS t,
       MAX(CASE WHEN l.expansion_bit = 4 THEN l.legacy_bit END) AS w
  FROM meta_flag_bit b
  LEFT JOIN meta_flag_legacy l ON l.table_name = b.table_name AND l.column_name = b.column_name
       AND l.bit_index = b.bit_index AND l.status IN ('mapped', 'client_only')
 WHERE b.table_name = 'quest_template' AND b.column_name = 'race_mask'
 GROUP BY b.bit_index, b.flag_name ORDER BY b.bit_index;
```
```text
bit_index | flag_name | v | t | w
0 | human | 0 | 0 | 0
1 | orc | 1 | 1 | 1
2 | dwarf | 2 | 2 | 2
3 | nightelf | 3 | 3 | 3
4 | undead | 4 | 4 | 4
5 | tauren | 5 | 5 | 5
6 | gnome | 6 | 6 | 6
7 | troll | 7 | 7 | 7
9 | bloodelf | NULL | 9 | 9
10 | draenei | NULL | 10 | 10
```

## 6. Reassigned identifiers and recycled IDs

**`meta_id_remap`**: the only original identifiers that change in cmdb (conditions and equipment addressed by content,
personal lists of vendors and trainers = 1,000,000 + entry). A tool that receives an original identifier of an expansion
translates it this way (absent from the table = unchanged); the core, for its part, only reads cmdb identifiers.

```sql check
SELECT r.source_id, COALESCE(r.target_id, 3) AS cmdb_id
  FROM (SELECT 3 AS id) q
  LEFT JOIN meta_id_remap r ON r.source_table = 'conditions' AND r.source_id = q.id AND r.expansion_bit = 2;
```
```text
source_id | cmdb_id
3 | 21
```

**`meta_recycled_id`**: an identifier reused by Blizzard for another entity keeps the same identifier in cmdb, in two
**lineages** with disjoint masks (D24, D37); lineage 1 = that of the oldest expansion, `label` = name of the entity in
the first expansion of the lineage. Invariant (D49, auditor [14]): a **reference** to a recycled ID may span two
lineages (in each expansion, the id designates what that expansion calls by it: a quest that asks for item 6082 in the 3
expansions); but an entity's **own data** (row of a table whose key starts with that of the entity: child, override,
translation) never serves two lineages: with equal content, it is written once per lineage (R-LINEAGE-SPLIT). An editor
that adds a child or a translation to such an entity limits its `expansion_mask` to one lineage.

```sql check
SELECT entity_id, lineage, expansion_mask, label FROM meta_recycled_id
 WHERE table_name = 'creature_template' AND entity_id = 29 ORDER BY lineage;
```
```text
entity_id | lineage | expansion_mask | label
29 | 1 | 3 | Dragon Spawn
29 | 2 | 4 | Kanrethad
```

`meta_id_range` lists the ranges reserved for synthetic rows (created texts, personal lists, reassigned conditions and
equipment): an editor does not create identifiers there by hand.

## 7. Translations

The English text is only in the main table (or its per-expansion version); `<table>_locale` only contains the other
languages (`koKR`, `frFR`, `deDE`, `zhCN`, `zhTW`, `esES`, `esMX`, `ruRU`, and `ptBR` in `broadcast_text_locale`, which
no core reads: D56), one row per (entity, language, expansion mask); a NULL field = no translation of that field: the
core shows the English text (D12). A translation applies to the expansions whose English text of the field is
**exactly** the one it translates, within the same lineage of a recycled ID (D21, D49, D54); between sources that
contradict each other, a single text per expansion (D55). A first-level text of an expansion that its core displays over
an empty English text is always written there (D58: R-LOC-FL-SHOWN, R-LOC-GOAL-KEPT). Sources, rules and figures:
`generator/load_locales.py`, `generator/locales.py` and `python3 -I tools/cmdb.py locales`. Example: the recycled
creature 29 (Dragon Spawn in v / t, Kanrethad in w) has no translation row shared by its two lineages; the first-level
subtitle "Master of Death" of t translates that of Kanrethad, but the 2.4.3 core shows it on Dragon Spawn, whose English
subtitle is empty: it is also written in t.

```sql check
SELECT locale, expansion_mask, name, subname FROM creature_template_locale
 WHERE creature_id = 29 AND locale IN ('frFR', 'deDE') ORDER BY locale, expansion_mask;
```
```text
locale | expansion_mask | name | subname
deDE | 2 | NULL | Meister des Todes
deDE | 4 | Kanrethad | Meister des Todes
frFR | 1 | Jeune dragon | NULL
frFR | 2 | Jeune dragon | Maître de la mort
frFR | 4 | NULL | Maître de la mort
```

Reading with fallback to English (the English value is the effective value of Pattern A, § 2.3): see recipe 8.8.

A text of the sources that no `*_locale` table carries (orphan, or beaten by D55 in every expansion of its English text)
is kept in the archive `legacy_locale_text` (D59), one row per source that carries it, **never read by a core**.
Example: the German name "Corina Steele" of the two versions of the German file, a copy of the English, beaten by
"Corina Stähler":

```sql check
SELECT field_name, locale, source, expansion_mask, source_date, reason, detail, text FROM legacy_locale_text
 WHERE locale_table = 'creature_template_locale' AND entity_id = 54 ORDER BY expansion_mask;
```
```text
field_name | locale | source | expansion_mask | source_date | reason | detail | text
name | deDE | locales/German/locales_creature_german.sql | 3 | 2025-10-21 | R-LOC-PRIORITY | not a copy of the English text | Corina Steele
name | deDE | locales/German/locales_creature_german.sql | 4 | 2023-06-25 | R-LOC-PRIORITY | not a copy of the English text | Corina Steele
```

A quest objective without English text in an expansion (no `quest_req_goal` row in that expansion) may carry a
translation if the first level of that expansion provides one and the quest exists there: its core sends it in place of
the empty English objective (R-LOC-GOAL-KEPT when no expansion has the objective, 6 in t; R-LOC-FL-SHOWN otherwise, e.g.
quest 8353 in t and w). The sub-folder texts for these slots are in the archive.

## 8. Writing to the database

Invariants to respect (SQL only checks part of them; `python3 -I tools/audit.py <base>` checks the rest):

1. every `expansion_mask` is in 1..255 and only has bits of `meta_expansion` (auditor [10]);
2. Pattern A: an override is included in the mask of its record, two overrides of a key are disjoint, an override has
   at least one bit, only sets bits of `meta_override_column` (auditor [11]), and a NOT NULL column of the record is
   never NULL when its bit is set (CHECK);
3. versioned tables: for the same logical key, disjoint masks; a child (row of a child table, element of a list) is
   included in the mask of its parent;
4. a row of mask m only references entities present in m (FK + auditor [3], [13]); the own data of a recycled ID stays
   within one lineage (auditor [14], § 6);
5. **canonical form** (auditor [12]): no override bit whose value equals that of the record, no two equal overrides of
   the same key, no two identical versions (up to the expansion_mask) of the same key: their masks are merged (only
   exception: the own data of a recycled ID, written once per lineage);
6. no identifier created in a range of `meta_id_range`; floating-point numbers written according to D30; race and class
   masks according to § 5; flags by their semantic bits; `conditions` and `creature_equipment` never modified in place
   (§ 8.10);
7. portable SQL (D47, D60): no bit shift, cast, `||` or dialect-specific function, no `LIKE` (ASCII case-insensitive in
   SQLite only), `length()` (bytes in MariaDB), engine-specific catalog (`sqlite_master`, `information_schema`),
   `CREATE TEMP` or `DROP TABLE` inside a transaction (`tools/portable_sql.py` rejects these forms in the DDL and in this
   guide); a bit is tested with `(x & m) <> 0` and a value is composed with bits 0..62 only (MariaDB returns `&`, `|`,
   `~` as an unsigned 64-bit integer: `-1 & -1` is 18446744073709551615 there); a sort on a column that can be NULL is
   written `ORDER BY CASE WHEN c IS NULL THEN 0 ELSE 1 END, c` (PostgreSQL puts the NULLs last, SQLite and MariaDB
   first). The blocks of this guide give the same results on MariaDB 11.8 and PostgreSQL 17 (`tools/server_check.py`).

The following recipes are chained (same session) and checked by the effective read of each expansion.

### 8.1 Adding an entity present in a single expansion

A creature that only exists in TBC: a record of mask 2, without override (here copied from an existing record so as not
to write its 77 columns). Its possible children (`creature_model`, `creature_resistance`…) take a mask included in 2.
The work table is temporary: `CREATE TEMPORARY TABLE` (MariaDB rejects `TEMP`), without `DROP TABLE`, which commits the
current transaction in MariaDB (`DROP TEMPORARY TABLE` only exists in MariaDB / MySQL); it disappears at the end of the
session.

```sql check reset
CREATE TEMPORARY TABLE new_creature AS SELECT * FROM creature_template WHERE entry = 54;
UPDATE new_creature SET entry = 990001, expansion_mask = 2, name = 'Test Smith';
INSERT INTO creature_template SELECT * FROM new_creature;
SELECT x.code, b.entry, b.name
  FROM meta_expansion x
  LEFT JOIN creature_template b ON b.entry = 990001 AND (b.expansion_mask & x.expansion_bit) <> 0
 ORDER BY x.expansion_bit;
```
```text
code | entry | name
vanilla | NULL | NULL
tbc | 990001 | Test Smith
wotlk | NULL | NULL
```

### 8.2 Overriding a value for one expansion

Corina Steele (54) already has an override specific to vanilla (mask 1) that does not touch `faction`: we put the value
there and set the bit of the column (word 1 here; a column of word 2 sets `override_mask_2`).

```sql check
UPDATE creature_template_override
   SET faction = 35,
       override_mask = override_mask | (SELECT bit_value FROM meta_override_column
                                         WHERE table_name = 'creature_template' AND column_name = 'faction')
 WHERE entry = 54 AND expansion_mask = 1;
SELECT x.code,
       CASE WHEN (o.override_mask & 32) <> 0 THEN o.faction ELSE b.faction END AS faction,
       CASE WHEN (o.override_mask & 2) <> 0 THEN o.subname ELSE b.subname END AS subname
  FROM meta_expansion x
  JOIN creature_template b ON b.entry = 54 AND (b.expansion_mask & x.expansion_bit) <> 0
  LEFT JOIN creature_template_override o ON o.entry = b.entry AND (o.expansion_mask & x.expansion_bit) <> 0
 ORDER BY x.expansion_bit;
```
```text
code | faction | subname
vanilla | 35 | Weaponsmith
tbc | 12 | Weaponsmith
wotlk | 12 | Weaponsmith
```

Without an override for the expansion, we create one: only the key, the mask, `override_mask` and the overridden columns
are filled (the others stay NULL, bit cleared). Item 36 (Worn Mace) has no override; sell price specific to vanilla:

```sql check
INSERT INTO item_template_override (entry, expansion_mask, override_mask, sell_price)
VALUES (36, 1, (SELECT bit_value FROM meta_override_column WHERE table_name = 'item_template' AND column_name = 'sell_price'), 10);
SELECT x.code, CASE WHEN (o.override_mask & 2048) <> 0 THEN o.sell_price ELSE b.sell_price END AS sell_price
  FROM meta_expansion x
  JOIN item_template b ON b.entry = 36 AND (b.expansion_mask & x.expansion_bit) <> 0
  LEFT JOIN item_template_override o ON o.entry = b.entry AND (o.expansion_mask & x.expansion_bit) <> 0
 ORDER BY x.expansion_bit;
```
```text
code | sell_price
vanilla | 10
tbc | 7
wotlk | 7
```

### 8.3 Setting a value to NULL for one expansion

Same move, with NULL and the bit set: the override says "NULL for this expansion" (bit cleared = "value of the record").
Rejected by CHECK for a NOT NULL column of the record.

```sql check
UPDATE creature_template_override SET subname = NULL, override_mask = override_mask | 2
 WHERE entry = 54 AND expansion_mask = 2;
SELECT x.code,
       CASE WHEN (o.override_mask & 32) <> 0 THEN o.faction ELSE b.faction END AS faction,
       CASE WHEN (o.override_mask & 2) <> 0 THEN o.subname ELSE b.subname END AS subname
  FROM meta_expansion x
  JOIN creature_template b ON b.entry = 54 AND (b.expansion_mask & x.expansion_bit) <> 0
  LEFT JOIN creature_template_override o ON o.entry = b.entry AND (o.expansion_mask & x.expansion_bit) <> 0
 ORDER BY x.expansion_bit;
```
```text
code | faction | subname
vanilla | 35 | Weaponsmith
tbc | 12 | NULL
wotlk | 12 | Weaponsmith
```

### 8.4 Changing the value of the most recent expansion only

The record carries the values of the most recent expansion of its mask: modifying it also changes every expansion whose
override does not set the bit of the column. First "pin" the old value in those overrides (and create an override for an
expansion of the mask that has none), then modify the record.

```sql check
UPDATE creature_template_override
   SET faction = (SELECT faction FROM creature_template WHERE entry = 54), override_mask = override_mask | 32
 WHERE entry = 54 AND (override_mask & 32) = 0;
UPDATE creature_template SET faction = 1 WHERE entry = 54;
SELECT x.code,
       CASE WHEN (o.override_mask & 32) <> 0 THEN o.faction ELSE b.faction END AS faction
  FROM meta_expansion x
  JOIN creature_template b ON b.entry = 54 AND (b.expansion_mask & x.expansion_bit) <> 0
  LEFT JOIN creature_template_override o ON o.entry = b.entry AND (o.expansion_mask & x.expansion_bit) <> 0
 ORDER BY x.expansion_bit;
```
```text
code | faction
vanilla | 35
tbc | 12
wotlk | 1
```

### 8.5 Splitting an override that covers several expansions

Creature 1586 has a single override for vanilla and TBC (mask 3). To change its faction in vanilla only: copy the
override for TBC (mask 2), then reduce the original to vanilla (mask 1) and modify it.

```sql check
CREATE TEMPORARY TABLE split AS SELECT * FROM creature_template_override WHERE entry = 1586 AND expansion_mask = 3;
UPDATE split SET expansion_mask = 2;
INSERT INTO creature_template_override SELECT * FROM split;
UPDATE creature_template_override SET expansion_mask = 1, faction = 1, override_mask = override_mask | 32
 WHERE entry = 1586 AND expansion_mask = 3;
SELECT x.code, o.expansion_mask AS override_of,
       CASE WHEN (o.override_mask & 32) <> 0 THEN o.faction ELSE b.faction END AS faction
  FROM meta_expansion x
  JOIN creature_template b ON b.entry = 1586 AND (b.expansion_mask & x.expansion_bit) <> 0
  LEFT JOIN creature_template_override o ON o.entry = b.entry AND (o.expansion_mask & x.expansion_bit) <> 0
 ORDER BY x.expansion_bit;
```
```text
code | override_of | faction
vanilla | 1 | 1
tbc | 2 | 7
wotlk | NULL | 35
```

### 8.6 Versioned table: changing a value for one expansion

Split the version: a new row for the target expansion, and the old one loses that bit. For an ordered list
(`npc_text_version`, `quest_poi`), the elements of the header are copied with the new mask (composite FK).

```sql check
INSERT INTO page_text_version (page_text_id, expansion_mask, text, next_page_id)
SELECT page_text_id, 1, 'Hello Morgan (vanilla text)', next_page_id FROM page_text_version
 WHERE page_text_id = 15 AND expansion_mask = 7;
UPDATE page_text_version SET expansion_mask = 6 WHERE page_text_id = 15 AND expansion_mask = 7;
SELECT x.code, p.expansion_mask, substr(p.text, 1, 12) AS text
  FROM meta_expansion x
  JOIN page_text_version p ON p.page_text_id = 15 AND (p.expansion_mask & x.expansion_bit) <> 0
 ORDER BY x.expansion_bit;
```
```text
code | expansion_mask | text
vanilla | 1 | Hello Morgan
tbc | 6 | Hello Morgan
wotlk | 6 | Hello Morgan
```

### 8.7 Writing a floating-point number

Write the short form of its float32 (§ 4): `-6236.7344` and not `-6236.734375`.

```sql check
UPDATE creature SET pos_x = -6236.7344 WHERE guid = 351;
SELECT guid, pos_x FROM creature WHERE guid IN (334, 351) ORDER BY guid;
```
```text
guid | pos_x
334 | -6236.7344
351 | -6236.7344
```

### 8.8 Adding or fixing a translation

One row per (entity, language, mask); the mask stays within that of the entity, within a single lineage (§ 6), and only
covers expansions where the English text of the field is the same (D21): an expansion whose English differs has its own
row. Fix the job title of Corina Steele (a woman) in French, then read with fallback to English (no Portuguese for her):

```sql check
UPDATE creature_template_locale SET subname = 'Fabricante d''armes'
 WHERE creature_id = 54 AND locale = 'frFR' AND (expansion_mask & 4) <> 0;
SELECT q.locale, b.entry,
       COALESCE(l.name, b.name) AS name,
       COALESCE(l.subname, CASE WHEN (o.override_mask & 2) <> 0 THEN o.subname ELSE b.subname END) AS subname
  FROM (SELECT 'frFR' AS locale UNION ALL SELECT 'ptBR') q
  JOIN creature_template b ON b.entry = 54 AND (b.expansion_mask & 4) <> 0
  LEFT JOIN creature_template_override o ON o.entry = b.entry AND (o.expansion_mask & 4) <> 0
  LEFT JOIN creature_template_locale l ON l.creature_id = b.entry AND l.locale = q.locale AND (l.expansion_mask & 4) <> 0
 ORDER BY q.locale;
```
```text
locale | entry | name | subname
frFR | 54 | Corina Steele | Fabricante d'armes
ptBR | 54 | Corina Steele | Weaponsmith
```

### 8.9 Fixing the CLS statistics of a creature (D42)

After verification (`tools/cls_check.py`), a fix is a row of `creature_cls_override` for the target expansions: final
values without aura, `NULL` = CLS value. The archive `legacy_creature_stats` gives the old values for comparison (never
read by a core). Towards an old core, `tools/cls.py` (`project`) translates the row into a negative multiplier + fixed
columns.

```sql check
INSERT INTO creature_cls_override (creature_id, expansion_mask, health_min, health_max)
SELECT 7037, 1, min_level_health, max_level_health FROM legacy_creature_stats
 WHERE creature_id = 7037 AND (expansion_mask & 1) <> 0;
SELECT x.code, o.health_min, o.health_max, o.armor
  FROM meta_expansion x
  LEFT JOIN creature_cls_override o ON o.creature_id = 7037 AND (o.expansion_mask & x.expansion_bit) <> 0
 ORDER BY x.expansion_bit;
```
```text
code | health_min | health_max | armor
vanilla | 3188 | 3398 | NULL
tbc | NULL | NULL | NULL
wotlk | NULL | NULL | NULL
```

### 8.10 Modifying a condition or an equipment (content-addressed tables)

`conditions` and `creature_equipment` have no `expansion_mask`: one row = one content, **shared** by all its referrers
in every expansion (D24, R-COND, R-EQUIP). Never modify them in place (`UPDATE` changes the game everywhere). To change
the content seen by a referrer in one expansion:

1. look for a row that already has the desired content (the content is unique: auditor [12]); compare the optional
   columns with `IS NULL`;
2. otherwise, create a row with that content under a free id **outside the ranges of `meta_id_range`** (below their
   start);
3. redirect the referrer for that expansion only: override (8.2) for a Pattern A table, split version (8.6) for a
   versioned table.

The Defias Thug (38) carries equipment 1 (item 1896); in vanilla only, item 1899 (a row with this content already
exists, so the `INSERT` adds nothing):

```sql check
INSERT INTO creature_equipment (id, main_hand_item_id)
SELECT (SELECT MAX(id) + 1 FROM creature_equipment
         WHERE id < (SELECT MIN(range_start) FROM meta_id_range WHERE table_name = 'creature_equipment')), 1899
  FROM meta_expansion WHERE expansion_bit = 1
   AND NOT EXISTS (SELECT 1 FROM creature_equipment WHERE main_hand_item_id = 1899 AND off_hand_item_id IS NULL
                      AND ranged_item_id IS NULL AND raw_display_id_1 IS NULL);
UPDATE creature_template_override
   SET equipment_id = (SELECT id FROM creature_equipment WHERE main_hand_item_id = 1899 AND off_hand_item_id IS NULL
                          AND ranged_item_id IS NULL AND raw_display_id_1 IS NULL),
       override_mask_2 = override_mask_2 | (SELECT bit_value FROM meta_override_column
                                           WHERE table_name = 'creature_template' AND column_name = 'equipment_id')
 WHERE entry = 38 AND expansion_mask = 1;
SELECT x.code, CASE WHEN (o.override_mask_2 & c.bit_value) <> 0 THEN o.equipment_id ELSE b.equipment_id END AS equipment_id,
       e.main_hand_item_id
  FROM meta_expansion x
  JOIN meta_override_column c ON c.table_name = 'creature_template' AND c.column_name = 'equipment_id'
  JOIN creature_template b ON b.entry = 38 AND (b.expansion_mask & x.expansion_bit) <> 0
  LEFT JOIN creature_template_override o ON o.entry = b.entry AND (o.expansion_mask & x.expansion_bit) <> 0
  JOIN creature_equipment e ON e.id = CASE WHEN (o.override_mask_2 & c.bit_value) <> 0 THEN o.equipment_id ELSE b.equipment_id END
 ORDER BY x.expansion_bit;
```
```text
code | equipment_id | main_hand_item_id
vanilla | 54 | 1899
tbc | 1 | 1896
wotlk | 1 | 1896
```

A condition is handled the same way (`condition_type`, `value_1..4`, `flags` form the content; a logical AND / OR / NOT
condition only references conditions with a smaller id, auditor [4]): create the new one under the last free id before
the reserved range, then redirect the row of the target expansion.

### 8.11 Checking after writing

Overrides included in their record and disjoint, disjoint versions (no row expected); then
`python3 -I tools/audit.py <base>` for the per-expansion invariants (foreign keys, references, children, flags, `meta_*`
contracts, canonical form, lineages). Foreign keys are checked depending on the dialect: MariaDB and PostgreSQL enforce
them on write; SQLite only with `PRAGMA foreign_keys = ON`, or afterwards with this SQLite-specific block (marked
`dialect=sqlite`, the only non-portable block of the guide):

```sql check dialect=sqlite
SELECT COUNT(*) AS fk_violations FROM pragma_foreign_key_check;
```
```text
fk_violations
0
```

```sql check
SELECT o.entry FROM creature_template_override o JOIN creature_template b ON b.entry = o.entry
 WHERE (o.expansion_mask & ~b.expansion_mask) <> 0;
SELECT a.entry FROM creature_template_override a
  JOIN creature_template_override b ON b.entry = a.entry AND b.expansion_mask > a.expansion_mask
 WHERE (a.expansion_mask & b.expansion_mask) <> 0;
```
```text
entry

entry
```
