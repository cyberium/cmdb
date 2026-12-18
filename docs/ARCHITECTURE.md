# Technical architecture — `cmdb`

Target design of the **`cmdb`** project (this repository) based on the drastic vision validated on 2026-12-15: **SQLite first** but portable multi-DBMS SQL, **zero duplicate**, **our own semantic flags**, **zero legacy script/movement/pool**, **`locales/` included**, **overwriting Python generator**, and **new migration engine (schema + content) that the core can run at startup**.

---

## 1. Multi-DBMS portability (starting with SQLite)

`cmdb` starts on **SQLite** (iteration in a few seconds, zero external server, instant CI tests, transactional DDL), while remaining compatible in the long run with **all the DBMSs supported by the core** (MariaDB/MySQL, PostgreSQL, etc.).

### Strict SQL portability rules
1. **Common standard types only**: `INTEGER`, `BIGINT` (for the 64-bit flag fields), `REAL`/`DOUBLE`, `TEXT` (or bounded `VARCHAR` for MariaDB keys/indexes), never proprietary `TINYINT(1)` / `ENUM` / `SET` / `UNSIGNED` in the logical definition.
2. **No dependency on implicit `AUTO_INCREMENT`**: canonical identifiers are explicit and deterministic.
3. **One DDL generator per dialect**: the canonical schema is described in a single definition (e.g. `schema/model.py` or a neutral DDL + SQLite / MariaDB dialect adapter) which emits exactly the valid SQL for SQLite today and MariaDB tomorrow (length of indexed `VARCHAR` keys, `ENGINE=InnoDB DEFAULT CHARSET=utf8mb4`, etc.).
4. **Explicit foreign keys and constraints**: `PRAGMA foreign_keys = ON` always enabled under SQLite; same FKs in MariaDB.
5. **DDL constraints compatible with MariaDB**: in MariaDB/MySQL, every `ALTER TABLE` triggers an **implicit commit** (unlike SQLite). The migration engine therefore enforces this constraint from V1 (see § 4).

---

## 2. Zero-duplicate model and per-expansion version management

Measurements on the 3 databases show that the differences between expansions on the wide tables are **very sparse** (e.g. on `gameobject_template`, 9,106/10,737 are identical and 1,204 differ on only 1 column; on `creature_template`, `ExperienceMultiplier` has only 1 `v!=w` difference and `LootId` 2.6 %).

`cmdb` therefore combines **two complementary patterns**, each adapted to the real shape of its tables:

### Pattern A — Canonical record + override with explicit mask (the 7 wide tables, D19)
Applied to `creature_template`, `gameobject_template`, `item_template`, `quest_template`, `spell`, `creature`, `gameobject` (DDL: `db/schema.sql`, explanations: § 2 of the V1.1 schema proposal, author's working notes, not published):

- **Base table**: 1 row per key; `expansion_mask` = expansions where the entity exists (non-contiguous masks allowed, e.g. `5` = Vanilla + WotLK); values of the **most recent expansion that has the key** (D24).
- **`<table>_override`**: PK `(key, expansion_mask)`, **all** the candidate columns (nullable) + `override_mask` (and `override_mask_2` beyond 63 columns): bit k set = column k overridden, `NULL` included (end of the `COALESCE` paradox, B1). One `CHECK` per column ties the bit and the value; the bit assignment is frozen in `meta_override_column` (append only). Flags are overridden as a whole integer value (no more `flags_add`/`flags_remove`, no more `~` operator).
- **Reading by the core**: 2 simple queries (`base WHERE expansion_mask & ? != 0`, then `override WHERE expansion_mask & ? != 0`) and application of the columns whose bit is set. The per-expansion views only serve humans and tools.

### Pattern B — Identity table + versioned table, set tables
- **Parent table** (FK target or carrier of translations): `<t>(id)` = PK only + `<t>_version(id, expansion_mask, …)` (D19).
- **Table without incoming FK**: PK `(key, expansion_mask)` directly (e.g. `game_tele`, `warden_scan`); **set table**: one row per fact, `expansion_mask` outside the key when the whole row is the key.
- **Ordered lists** (`npc_text` options, `quest_poi` polygons, future paths): versioned as a unit (versioned header, points attached to the version, D25).
- **Invariants checked by the auditor** (`tools/audit.py`): no overlapping masks per key, row of mask m ⇒ referenced entities present in m, overrides included in the base and never on the base expansion.

---

## 3. Our own semantic flag system (zero bit lost)

### Finding that justifies the redesign
Today, creature flags are scattered over 7+ columns (`UnitFlags`, `UnitFlags2`, `NpcFlags`, `ExtraFlags`, `CreatureTypeFlags`, `StaticFlags1..4`, `DynamicFlags`) whose bit positions change with the client versions:
- `NpcFlags`: `VENDOR` (`0x4` in 1.12 → `0x80` in 2.4.3/3.3.5a), `REPAIR` (`0x4000` → `0x1000`), `FLIGHTMASTER`, `TRAINER`…
- `UnitFlags`: bit `0x1000` (`UNIT_FLAG_PVP` → `UNIT_FLAG_PVP_DEPRECATED` in 3.0.3), bit `0x8000` (`UNIT_FLAG_SWIMMING` on 11,145 `wotlk-db` entries).
- `ItemFlags`/`Flags2` and `QuestFlags`/`SpecialFlags` suffer the same drift.

### Design retained in `cmdb`
1. **Canonical semantic flags per domain** (64-bit `BIGINT` integers or readable thematic columns, independent of the Blizzard bit numbers):
   - **Creatures**: e.g. `npc_roles` (vendor, repair, trainer, flightmaster, banker, questgiver, gossip, innkeeper, spirit_healer…), `unit_flags` (immune_to_player, immune_to_npc, untargetable, pacified, unattackable, cannot_swim…), `creature_flags` (civilian, no_xp, no_loot, no_taunt, guard, dungeon_boss, ghost_visible…).
   - **GameObjects**: `go_flags` (in_use, locked, untargetable, transport, no_despawn, triggered…).
   - **Items**: `item_flags` (conjured, openable, heroic, unique_equipped, bop, boe, account_bound…).
   - **Quests**: `quest_flags` (sharable, daily, weekly, raid, repeatable, escort, auto_complete…).
   - **Spells (`spells/` module)**: `spell_flags` (only the bits of `Attributes`..`Ex7` really read by the core + `AttributesServerside`, without carrying the ~150 purely client/tooltip bits).
   - **Addons & common masks**: `addon_flags` (replaces the packed `bytes1`/`bytes2` + `pvp_flags` + `moveflags`) and a single `race_mask` / `class_mask` convention everywhere (**`NULL` = unrestricted, `0` = nobody**, D20).

### 3.1 `spells/` module (logical module of `cmdb.sqlite`, D18)
In the **same database** as the rest (`spell_*` prefix, dedicated generator module; no more `cmdb-spells.sqlite`), `cmdb` replaces the old `spell_template` (205 columns) with its own module generated by the same Python pipeline:
- **Prior C++ audit**: only the `SpellEntry` columns and the `SPELL_ATTR*` bits really read by the 3 cores are retained (~45–60 useful columns instead of 205; out go `SpellName1..16`, `Rank1..16`, `SpellVisual`, `SpellIcon`, `StanceBarOrder`, etc.).
- **Normalization of the effects**: `spell` (+ sparse `spell_override` per expansion) + child table **`spell_effect (spell_id, effect_index, expansion_mask, ...)`** (72.1 % of WotLK spells have only 1 effect → removes ~46 null columns per spell and the false differences on non-existent effects).
- **Server fixes integrated cleanly**: the 7,762 rows of `cmangos_fixes/Spell.sql` + `spell_proc_event` (unified with semantic `proc_flags`) + `spell_cone` / `spell_facing` / `spell_elixir` / `spell_threat` are applied declaratively in this module (see § 1 of the table redesign audit, author's working notes, not published).
2. **Reference table / flag registry** (`meta_flag_definitions` or versioned declarative Python file):
   - Describes each semantic bit (name, domain, bit, description) **and its exact correspondence** `(expansion, legacy_column, legacy_bit)` in Vanilla, TBC and WotLK.
   - Works **in both directions**:
     - **Input (Python generator)**: translates the old fields of the 3 DBs to our canonical semantic flags;
     - **Output (future core)**: provides the exact projection of our semantic flags to the `UpdateFields` expected by the 1.12, 2.4.3 and 3.3.5a clients.
3. **"Zero information loss" guarantee**:
   - In the generator, **no legacy bit can be ignored silently**.
   - Each bit present in `v`, `t` or `w` must have an explicit status in the registry: `MAPPED(semantic_flag)`, `DERIVED` (computed at runtime, e.g. dynamic `UNIT_FLAG_SWIMMING`), or `DEPRECATED_NOOP(justification)` (e.g. `UNIT_FLAG_PVP_DEPRECATED`).
   - Any set bit without an explicit status **blocks the generation** and appears in the audit report.

---

## 4. The repository is the database; releases instead of migrations (D62, D64)

### 4.1 Current design

- **`db/` is the database**:
  - `db/VERSION` (`MAJOR.MINOR`);
  - `db/schema.sql`, generated from the model `schema/`, and its MariaDB and PostgreSQL dialects;
  - `db/data/<table>.sql`, one `INSERT` per row, sorted by key; `*_locale` tables are split by language.

  Version 1.0 is the conversion of the three official databases by `generator/`, proven value by value. The
  generator now becomes the **importer** of new official commits: it converts
  the official databases before and after them, and writes the difference as an update for review.
- **Updates** (D66): one update = one pull request adding `updates/pending/<name>.sql`, free SQL (`INSERT`, `UPDATE`,
  `DELETE`; a view `<table>_by_expansion` to change one expansion only). The robot (`tools/updates.py check`, no
  model) checks it against `main`: shape, rows changed, foreign keys, **normalization** of every touched entity or
  row into canonical form (`tools/canonical.py`), `tools/audit.py --invariants`, and an **independent proof** that
  each core reads the same thing (`tools/update_proof.py`). A maintainer's comment `/apply <sha>`, naming the reviewed commit (commit status `cmdb-robot`), applies it
  into `db/data/` (the SQL runs in a job without write access; the job that pushes checks the change) and moves it
  to `updates/applied/<NNNN>_<name>.sql`. No queue: each update applies on the base of the moment.
- **Versions** (D67, `schema/version.py`): `CMDB-SS.RR[-AASS[.NNNN]]`, ordered by its numbers. SS = the human
  release (`tools/db.py release`, workflow `release`, by hand); RR = the schema revision within SS (raised by the
  commit that changes `db/schema.sql`, checked by `tools/check.py`; 00 at a release whose schema is the previous
  release's); AASS = the week of the series, (ISO year - 2000) * 100 + ISO week (`tools/db.py prerelease`, workflow
  `prerelease`, every Sunday when updates were applied); NNNN = the updates applied since the latest anchor (release or
  prerelease), the files of `updates/applied/`. An anchor moves `updates/applied/` to `updates/<its name>/`.
- **Releases** (`tools/release.py`), every file in SQLite, MariaDB, MySQL 8 and PostgreSQL:
  - **release** `CMDB-02.00` ("latest" on GitHub): the full base and the diff from the previous release; full bases of
    the 10 newest kept;
  - **prerelease** `CMDB-02.00-2653`: the full base and the diff from the previous anchor; full bases of the 4 newest
    kept;
  - **nightly** `CMDB-02.00-2653.0003`: one rolling pre-release with the cumulative diff from the anchor and the
    incremental diffs since it; the full base only when the schema changed since the anchor.

  Every diff stays published; each manifest carries the chain of its channel and `schema_changes`.

  A **diff** (`tools/patch.py`) is computed between two states of `db/`: `DELETE` / `UPDATE` / `INSERT` by primary
  key in an order every foreign key accepts row by row, then the `meta_release` row; it names the `content_sha256`
  of its origin and target, and its first statement stops it on a base whose stored fingerprint is another (a base changed by hand that kept its
  `meta_release` is not seen: the client checks the fingerprint after applying). Every diff is applied to its origin
  and compared with its target, cell by cell, before publishing. The full MariaDB and PostgreSQL files are imported
  into throw-away servers (`tools/server_check.py --load-dump`) and compared cell by cell; MySQL is parsed back and
  compared offline (`tools/dump_check.py`).
- **Cores never migrate.** A core reads one schema and follows the channel chosen at its installation (release by
  default): it compares `meta_release` with the manifest of the GitHub "latest" release
  (`releases/latest/download/manifest.json`), or the nightly's (`releases/download/nightly/manifest.json`, whose
  `anchor` is the latest release or prerelease); with SQLite it applies the diff, or the chain of diffs, that starts
  from its `content_sha256`, checks the result, and falls back to the full base. A state of another schema (RR changed,
  or a new SS whose RR is not 00; over several steps, the manifest's `schema_changes`) needs a core that reads that
  schema: the core keeps its base until then. The world database holds content only and is opened read-only.
- **Checks.** `tools/check.py` checks what is published, without the source databases: `db/` built and canonical,
  the invariants of the format (`tools/audit.py --invariants`), the updates, and the release tools. It runs on every
  push (workflow `check`) and in every release. `tools/check.py --conversion` adds the conversion and every proof of
  it (workflow `conversion`, when the code, the model or the tests change).

### 4.2 History: the migration engine planned before D62

Kept for reference; replaced by 4.1. Originally meant to permanently replace `Full_DB` + `Updates/NNNN_*.sql` +
`InstallFullDB.sh` + `db_version`.

#### Goals
- Support both **schema migrations** (`ALTER TABLE`, creation/deletion of tables, indexes, views) and **content migrations** (`INSERT`/`UPDATE`/`DELETE`, added content, data fixes).
- Allow **the core itself** to upgrade the DB automatically at startup (and a Python CLI tool to do exactly the same thing outside the server).
- Remain portable between **SQLite** and **MariaDB/MySQL**.

#### Specification of the mechanism
1. **Tracking table `db_migrations`** (present from the creation of the database):
   ```sql
   CREATE TABLE db_migrations (
       id          TEXT PRIMARY KEY,          -- e.g. '0001_init_schema', '0002_seed_base', '0003_fix_onyxia_loot'
       kind        TEXT NOT NULL,             -- 'schema' | 'content'
       checksum    TEXT NOT NULL,             -- SHA-256 of the normalized migration file/body
       applied_at  TEXT NOT NULL,             -- UTC ISO-8601 timestamp
       duration_ms INTEGER NOT NULL,
       applied_by  TEXT NOT NULL              -- 'cmdb-gen' | 'core-vanilla' | 'core-tbc' | 'core-wotlk' | 'cmdb-cli'
   );
   ```
   *(In the MariaDB dialect: `id VARCHAR(128) PRIMARY KEY`, `kind VARCHAR(16)`, `checksum CHAR(64)`, `applied_at VARCHAR(32)`, `applied_by VARCHAR(64)`.)*

2. **Format of the migrations in Git** (`migrations/`):
   - Files ordered in a strictly deterministic way: `NNNN_<kind>_<slug>.sql` (e.g. `0001_schema_core_tables.sql`, `0010_content_fix_deadmines.sql`), with a minimal metadata header (`-- cmdb-migration: id=... kind=schema|content`).
   - **Mandatory separation of `schema` and `content`**: a migration file is **either** `schema` **or** `content`, never both mixed — essential for MariaDB/MySQL compatibility, where an `ALTER TABLE` breaks the current transaction with an implicit commit.
   - **Portable dialect**: standard SQL by default; if an operation differs between SQLite and MariaDB (e.g. complex `ALTER TABLE`), rare possibility of conditional blocks or per-dialect files (`*.sqlite.sql` / `*.mysql.sql`) validated together by the CI.

3. **Life cycle: generator bootstrap vs incremental migrations**:
   - **Build phase (today)**: the Python generator **overwrites** and regenerates the complete `v0`/`0001` database at will while the schema, the flags and the trade-off rules are being worked out.
   - **Operation phase (once `cmdb` is frozen as the source of truth)**: the initial database carries the marker `0001_schema_initial` + `0002_content_initial` in `db_migrations`; all subsequent evolutions go exclusively through new `migrations/NNNN_*.sql` files.

4. **Execution algorithm at core startup** (C++ / Python CLI contract):
   1. Acquire an **exclusive lock** (`BEGIN IMMEDIATE` in SQLite, `GET_LOCK('cmdb_migrate', ...)` in MariaDB) so that a double startup cannot corrupt the database.
   2. Create `db_migrations` if absent (blank database detected → full initialization allowed).
   3. Read the migrations already applied and **verify the SHA-256 checksums**: if a migration already applied has been modified, **refuse to start** with a clear message (no silent divergence).
   4. Identify the pending migrations in strict lexical order of `id`.
   5. For each migration:
      - `content`: execute in a **single transaction** (`BEGIN` ... `INSERT INTO db_migrations` ... `COMMIT`), full rollback on error;
      - `schema`: execute in a transaction (SQLite) or in a verified atomic sequence (MariaDB), record in `db_migrations` only if 100 % successful; on failure, **stop the core startup** with the ID and the faulty line.
   6. Release the lock and continue the normal loading of the server.

5. **Hardening (D22)**:
   - **A single DDL per `schema` file** (MariaDB/MySQL implicitly commit each `ALTER`): an interrupted migration never leaves a file half applied.
   - **SQLite table rebuild** (change of `CHECK`/FK): `PRAGMA foreign_keys = OFF` **outside a transaction**, `BEGIN IMMEDIATE`, `CREATE new` → `INSERT` → `DROP` → `RENAME`, `PRAGMA foreign_key_check` (must be empty), `COMMIT`, `PRAGMA foreign_keys = ON`.
   - **Checksum**: SHA-256 of the normalized text (UTF-8 without BOM, LF line endings).
   - **Concurrency**: `PRAGMA busy_timeout` in SQLite; in MariaDB, an application lock compatible with several nodes (lease row in a dedicated table, or a `--migrate-only` mode run by a single node) rather than `GET_LOCK` alone.

---

## 5. Architecture of the overwriting Python generator

The generator is a pure Python tool (stdlib + `sqlite3`, zero heavy dependency) that rebuilds `cmdb.sqlite` **from scratch, overwriting the output** on each run.

### 4-stage pipeline
1. **Stage 1 — Source readers (read-only)**:
   - `generator/load_sources.py` replays the official installation of each expansion (`InstallFullDB.sh`, byte order D28, first-level translations included) into `out/sources/`; checked by `tools/cmdb.py release-check` against the official releases (D29).
   - `generator/reader.py` reads these sources read-only; the `FLOAT` and `DECIMAL` values take their short form there (D30). Still to be plugged in: `locales/` sub-folders (Step 5) and CLS values from `cls/` (Step 3).
2. **Stage 2 — Normalization, semantic flags and ID resolution**:
   - Normalizes according to declared and counted rules (`generator/rules.py`, output `out/rules.tsv`): `''`/`0` → `NULL` on the nullable columns, floating-point numbers in their short float32 form (D30; **no rounding** beyond that; sign of quaternions canonicalized, D20).
   - Translates all the legacy flag fields to our semantic flags via the bijective registry (**immediate error on an unknown bit**).
   - Integrates the CLS foundation and deletes the 11 pre-CLS columns.
   - Addresses `creature_equip_template` (item triplet) and `conditions` by content (topological sort, child < parent as `Conditions.cpp` requires); every changed ID goes into `meta_id_remap`. **No reallocation** of `spawn_group.Id`, `creature.guid`, `gameobject.guid`, `game_tele.id` or of the loot references: an ID reused for something else in another expansion becomes another version (override or row with a different mask), D24.
   - *(No more `pool_*`, no more `creature_linking*`, no more legacy scripts, no more movements → remapping surface cut by half!)*
3. **Stage 3 — Zero-duplicate merge & declarative trade-offs**:
   - Wide records (7 tables): produces the single canonical row + one `<table>_override` row per group of expansions having the same differences, with its `override_mask`.
   - Set tables (124 tables, including a possible merge of the 12 `*_loot_template` and `vendor`/`trainer`): merges the identical rows by `expansion_mask` (`1|2|4`).
   - `locales/`: normalizes, filters on the existing keys per expansion (**0 orphans**), deduplicates.
   - Applies a declarative file `rules/arbitrage.toml` (or `.py`) to settle the documented historical drifts; any conflict not covered goes into an **exception report** (`out/exceptions.md`) for an explicit decision.
4. **Stage 4 — Overwriting write + 100 % no-loss audit**:
   - Writes the new database `out/cmdb.sqlite` through the same schema/migrations `0001_schema` + `0002_content` (guarantees that the generator and the migration engine speak exactly the same language).
   - Runs the invariant suite: `PRAGMA foreign_key_check` = 0, `expansion_mask` non-overlap = 0 violations, flag coverage = 100 % of the bits explained, entity coverage = 100 % of the entities of the kept scope present.

---

## 6. Tree of the `cmdb` repository

```text
cmdb/
├── README.md, CONTRIBUTING.md, LICENSE (GPL-3.0), requirements-ci.txt (drivers of the server check only)
├── schema/                  # The model: tables (model_a/b/c.py, dsl.py), flag registry (flags/), descriptions of every
│   │                        # column (descriptions.py), meaning statuses (meaning.py), capability (capability*.py),
│   │                        # frozen override bits, schema version (version.py), dialects (dialects.py)
│   └── build.py             # -> db/schema.sql + .mariadb.sql + .postgresql.sql
├── generator/               # The conversion that made CMDB-01.00 (to be retired): -> out/cmdb.sqlite + out/rules.tsv
│   ├── load_sources.py      # Stage 1: official repositories -> out/sources/ (replayed installation, D28/D29)
│   ├── load_locales.py      # Stage 1: translation sub-folders of the three repositories
│   ├── reader.py, keys.py   # Stage 1: reading the sources, keys per expansion, D30
│   ├── normalize.py, flagmap.py, remap.py   # Stage 2: rules, semantic flags, content-addressed IDs
│   ├── merge_entities.py, merge_sets.py     # Stage 3: Pattern A (base + override), versioned rows
│   ├── tables/              # One builder per domain (creatures, items, quests, spells, loot, translations, release…)
│   ├── writer.py, rules.py  # Stage 4: database created from the DDL, named and counted rules
│   └── build.py             # Orchestration
├── tools/                   # check.py (every check), audit, value / meaning / capability checks, spec.py (docs/format),
│                            # cmdb_read.py (reference reader), release.py, patch.py, export_sql.py, dump_check.py,
│                            # server_check.py, db.py, updates.py (+ canonical.py, update_proof.py, pattern_a.py),
│                            # sources.py, cmdb.py (queries over the sources)
├── tests/                   # Unit tests and counter-proofs
├── db/                      # THE DATABASE: VERSION, schema.sql (+ dialects), data/<table>.sql
├── updates/                 # pending/ (one per pull request), applied/ (since the anchor), CMDB-<name>/ (archive)
├── docs/                    # Decisions, architecture, to-do list, flags, update client; format/ and the DDL (generated)
├── .github/workflows/       # check, conversion, robot-review, robot-apply, nightly, prerelease, release
└── out/                     # Ignored by git: sources, cmdb.sqlite, reports, release files
```
