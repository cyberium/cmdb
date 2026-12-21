-- =====================================================================================
-- cmdb schema -- unified CMaNGOS world DB (Vanilla 1.12.1 / TBC 2.4.3 / WotLK 3.3.5a)
-- Single source of truth of the DDL (docs/tables/ describes every table and column).
-- Dialect: SQLite. Portable subset: INTEGER, BIGINT, DOUBLE PRECISION, TEXT, VARCHAR(n); no auto-increment, no
-- sign-less or enumerated types; no DEFAULT on TEXT; textual keys are VARCHAR(n); one index per FK.
-- Every type and expression is spelled the same in SQLite, MariaDB / MySQL and PostgreSQL (lint: tools/portable_sql.py,
-- D47), except: PRAGMA foreign_keys (SQLite only), TEXT = LONGTEXT in MariaDB / MySQL (D40). This SQLite file may
-- reference a table before creating it. Server dialects, generated from the same model (schema/dialects.py, D60):
-- db/schema.mariadb.sql and db/schema.postgresql.sql (foreign keys added after the data, text compared
-- byte for byte as here), proven cell by cell on real servers by tools/server_check.py.
--
-- Conventions
--   expansion_mask : bit set of the expansions a row belongs to (1 vanilla, 2 tbc, 4 wotlk).
--                    Non-contiguous masks are normal (5 = vanilla + wotlk). Domain 1..255 (D24).
--   Pattern A       : <t> = one canonical row per key (values of the most recent expansion that has
--                    the key, existence in expansion_mask) + <t>_override (other expansions).
--   identity       : <t>(id) = PK only, FK target; versions in <t>_version(id, expansion_mask, ...).
--   race_mask / class_mask : NULL = no restriction, 0 = nobody (D20).
--   Flags          : semantic bits 0..62 (registry meta_flag_bit / meta_flag_legacy).
--   Comments       : '-- <- table.column' = source column; '-- x table.column: reason' = source
--                    column not kept as such (reason); '-- x table <name>: reason' = source table dropped.
-- =====================================================================================

PRAGMA foreign_keys = ON;

-- ---------------------------------------------------------------- source tables not kept
-- x table creature_ai_scripts: D4 legacy script (unified engine: cmangos-review/analyse-moteur/)
-- x table creature_ai_summons: D4 legacy script (unified engine: cmangos-review/analyse-moteur/)
-- x table creature_ai_texts: D4 legacy script (unified engine: cmangos-review/analyse-moteur/)
-- x table dbscripts_on_creature_death: D4 legacy script (unified engine: cmangos-review/analyse-moteur/)
-- x table dbscripts_on_creature_movement: D4 legacy script (unified engine: cmangos-review/analyse-moteur/)
-- x table dbscripts_on_event: D4 legacy script (unified engine: cmangos-review/analyse-moteur/)
-- x table dbscripts_on_go_template_use: D4 legacy script (unified engine: cmangos-review/analyse-moteur/)
-- x table dbscripts_on_go_use: D4 legacy script (unified engine: cmangos-review/analyse-moteur/)
-- x table dbscripts_on_gossip: D4 legacy script (unified engine: cmangos-review/analyse-moteur/)
-- x table dbscripts_on_quest_end: D4 legacy script (unified engine: cmangos-review/analyse-moteur/)
-- x table dbscripts_on_quest_start: D4 legacy script (unified engine: cmangos-review/analyse-moteur/)
-- x table dbscripts_on_relay: D4 legacy script (unified engine: cmangos-review/analyse-moteur/)
-- x table dbscripts_on_spell: D4 legacy script (unified engine: cmangos-review/analyse-moteur/)
-- x table dbscript_random_templates: D4 legacy script (unified engine: cmangos-review/analyse-moteur/)
-- x table dbscript_string: D4 legacy script (unified engine: cmangos-review/analyse-moteur/)
-- x table dbscript_string_template: D4 legacy script (unified engine: cmangos-review/analyse-moteur/)
-- x table creature_spell_list_entry: D4 legacy script (unified engine: cmangos-review/analyse-moteur/)
-- x table creature_spell_targeting: D4 legacy script (unified engine: cmangos-review/analyse-moteur/)
-- x table creature_cooldowns: D4 legacy script (unified engine: cmangos-review/analyse-moteur/)
-- x table combat_condition: D4 legacy script (unified engine: cmangos-review/analyse-moteur/)
-- x table unit_condition: D4 legacy script (unified engine: cmangos-review/analyse-moteur/)
-- x table script_texts: D4 legacy script (unified engine: cmangos-review/analyse-moteur/)
-- x table custom_texts: D4 legacy script (unified engine: cmangos-review/analyse-moteur/)
-- x table gossip_texts: D4 legacy script (unified engine: cmangos-review/analyse-moteur/)
-- x table scripted_areatrigger: D4 legacy script (unified engine: cmangos-review/analyse-moteur/)
-- x table scripted_event_id: D4 legacy script (unified engine: cmangos-review/analyse-moteur/)
-- x table world_template: D4 legacy script (unified engine: cmangos-review/analyse-moteur/)
-- x table creature_spell_list: D4 legacy script; only the lists pointed to by creature_template.CharmedSpellList are kept (Position, SpellId) in creature_action_spell (D16)
-- x table spell_scripts: D13: no spell_script, binding by the future unified engine
-- x table creature_movement: D4 movement (deferred, movement_path* anchor reserved)
-- x table creature_movement_template: D4 movement (deferred, movement_path* anchor reserved)
-- x table waypoint_path: D4 movement (deferred, movement_path* anchor reserved)
-- x table waypoint_path_name: D4 movement (deferred, movement_path* anchor reserved)
-- x table script_waypoint: D4 movement (deferred, movement_path* anchor reserved)
-- x table pool_template: D5 pools & linking (loss accepted)
-- x table pool_creature: D5 pools & linking (loss accepted)
-- x table pool_creature_template: D5 pools & linking (loss accepted)
-- x table pool_gameobject: D5 pools & linking (loss accepted)
-- x table pool_gameobject_template: D5 pools & linking (loss accepted)
-- x table pool_pool: D5 pools & linking (loss accepted)
-- x table creature_linking: D5 pools & linking (loss accepted)
-- x table creature_linking_template: D5 pools & linking (loss accepted)
-- x table spell_template: world DB copy: the source of the spells is the spell DB (DBC + cmangos_fixes) -> spell
-- x table creature_template_armor: working copy, 0 C++ reference
-- x table pet_levelstats_copy: working copy, 0 C++ reference
-- x table creature_zone: dev export, 0 rows
-- x table gameobject_zone: dev export, 0 rows
-- x table auction: runtime, outside the world DB
-- x table bugreport: runtime, outside the world DB
-- x table logs_anticheat: runtime, outside the world DB
-- x table logs_db_version: runtime, outside the world DB
-- x table logs_spamdetect: runtime, outside the world DB
-- x table db_version: replaced by meta_release (D62, D64)
-- x table achievement_criteria_data: D17: incompatible TrinityCore enum, 0 C++ reference
-- x table spell_bonus_data: D32: removed by the cores themselves (tbc s2475, wotlk 12943/14082: coefficients in spell_template), 0 C++ reference; remnant of sql/base/mangos.sql (135 t, 147 w)
-- x table pet_familystats: D17: 0 C++ reference
-- x table locales_npc_text: 0 rows in the 3 databases and in the 54 locales/ files; the translations of the options go through broadcast_text_locale (D9d)

-- =====================================================================================
-- 0. Foundation: registries, release, conditions
-- =====================================================================================

-- Known expansions. expansion_mask columns accept bits 1..128 (no table rebuild for a 4th expansion, D24);
-- the auditor rejects any bit absent from this table.
CREATE TABLE meta_expansion (
    expansion_bit INTEGER NOT NULL CHECK (expansion_bit IN (1, 2, 4, 8, 16, 32, 64, 128)),  -- bit used in every expansion_mask
    code VARCHAR(8) NOT NULL,  -- 'vanilla' | 'tbc' | 'wotlk'
    client_build INTEGER NOT NULL,
    PRIMARY KEY (expansion_bit),
    UNIQUE (code)
);

-- Identity of the base (D62, D67): its state CMDB-SS.RR[-AASS[.NNNN]], channel and content fingerprint, compared
-- by a core with the manifest of its channel. Written as a local build, completed by tools/release.py.
-- source: db_version (replaced, D62/D64)
CREATE TABLE meta_release (
    release_id INTEGER NOT NULL CHECK (release_id = 1),  -- always 1: a single row
    version_major INTEGER NOT NULL CHECK (version_major >= 1),  -- SS of CMDB-SS.RR-AASS.NNNN: + 1 at each human release
    version_minor INTEGER NOT NULL CHECK (version_minor >= 0),  -- RR: the schema revision within SS
    prerelease_week INTEGER CHECK (prerelease_week >= 0),  -- AASS: the week of the series (prerelease, nightly); NULL in a release
    channel VARCHAR(10) NOT NULL CHECK (channel IN ('dev', 'release', 'prerelease', 'nightly')),  -- 'release' (by hand), 'prerelease' (Sunday), 'nightly' (each applied update), 'dev' = a local build
    build_date VARCHAR(20),  -- ISO-8601 UTC, NULL in a local build
    title VARCHAR(80) NOT NULL,
    pending_updates INTEGER NOT NULL CHECK (pending_updates >= 0),  -- NNNN: updates applied since the latest anchor (nightly); 0 otherwise
    content_sha256 VARCHAR(64),  -- fingerprint of every table but this one (tools/release.py)
    commit_sha VARCHAR(40),  -- commit of the cmdb repository the release was built from
    PRIMARY KEY (release_id)
);

-- Semantic flag registry (D7, D20, D31), filled from schema/flags (meta_rows()): bit k of a cmdb flag column
-- means the same thing in every expansion. Flags never stored (deprecated_noop, reserved) have no bit.
CREATE TABLE meta_flag_bit (
    table_name VARCHAR(64) NOT NULL,
    column_name VARCHAR(64) NOT NULL,
    bit_index INTEGER NOT NULL CHECK (bit_index BETWEEN 0 AND 62),
    flag_name VARCHAR(96) NOT NULL,  -- snake_case semantic name, unique in the column
    bit_value BIGINT NOT NULL,  -- 2^bit_index: test a value with (value & bit_value) <> 0, no shift (portable, D47)
    status VARCHAR(16) NOT NULL CHECK (status IN ('mapped', 'client_only', 'derived', 'deprecated_noop', 'reserved')),  -- default status: mapped / client_only stored; derived = runtime state, never stored (D31)
    meaning TEXT,
    PRIMARY KEY (table_name, column_name, bit_index),
    UNIQUE (table_name, column_name, flag_name)
);

-- Projection of every flag into each expansion: legacy bit (or value) <-> semantic bit, a bijection on the stored
-- bits (an unmapped legacy bit blocks generation, D7). A legacy column may feed two cmdb columns (UnitFlags 0x1000
-- = pvp_flags in 1.12 / 2.4.3, D31 Q2).
CREATE TABLE meta_flag_legacy (
    table_name VARCHAR(64) NOT NULL,
    column_name VARCHAR(64) NOT NULL,
    expansion_bit INTEGER NOT NULL,
    legacy_column VARCHAR(64) NOT NULL,  -- e.g. creature_template.NpcFlags
    legacy_kind VARCHAR(8) NOT NULL CHECK (legacy_kind IN ('bit', 'value', 'bool')),  -- bit = legacy_bit is a bit number; value = one id per value (BagFamily, School 1.12); bool = 0/1 column
    legacy_bit INTEGER NOT NULL CHECK (legacy_bit BETWEEN 0 AND 63),  -- legacy bit (or value)
    legacy_value BIGINT NOT NULL,  -- value added to legacy_column: 2^legacy_bit ('bit'), legacy_bit ('value'), 1 ('bool'); 2^63 in two's complement
    flag_name VARCHAR(96) NOT NULL,
    bit_index INTEGER,  -- semantic bit; NULL = never stored (deprecated_noop / reserved: R-FLAG-NOOP)
    bit_value BIGINT,  -- 2^bit_index (NULL with bit_index): no shift needed (portable, D47)
    status VARCHAR(16) NOT NULL CHECK (status IN ('mapped', 'client_only', 'derived', 'deprecated_noop', 'reserved')),  -- status of the flag in this expansion
    PRIMARY KEY (table_name, column_name, expansion_bit, legacy_column, legacy_bit),
    FOREIGN KEY (expansion_bit) REFERENCES meta_expansion (expansion_bit),
    FOREIGN KEY (table_name, column_name, bit_index) REFERENCES meta_flag_bit (table_name, column_name, bit_index)
);
CREATE INDEX ix_meta_flag_legacy__table_name_column_name_bit_index ON meta_flag_legacy (table_name, column_name, bit_index);
CREATE INDEX ix_meta_flag_legacy__expansion_bit ON meta_flag_legacy (expansion_bit);

-- Numbered flags absent from an expansion (no projection), with the policy the auditor applies (D31 Q1).
CREATE TABLE meta_flag_absence (
    table_name VARCHAR(64) NOT NULL,
    column_name VARCHAR(64) NOT NULL,
    bit_index INTEGER NOT NULL,
    expansion_bit INTEGER NOT NULL,
    absent_policy VARCHAR(8) NOT NULL CHECK (absent_policy IN ('reject', 'inert')),  -- reject: a value of this expansion holding the flag is invalid; inert: column absent from the expansion (D31 Q1)
    PRIMARY KEY (table_name, column_name, bit_index, expansion_bit),
    FOREIGN KEY (expansion_bit) REFERENCES meta_expansion (expansion_bit),
    FOREIGN KEY (table_name, column_name, bit_index) REFERENCES meta_flag_bit (table_name, column_name, bit_index)
);
CREATE INDEX ix_meta_flag_absence__expansion_bit ON meta_flag_absence (expansion_bit);

-- Stable bit of each overridable column of the Pattern A tables, frozen in schema/override_bits.py (D50):
-- append-only, a dropped column retires its bit, at most 126 columns (2 words).
CREATE TABLE meta_override_column (
    table_name VARCHAR(64) NOT NULL,
    column_name VARCHAR(64) NOT NULL,
    mask_word INTEGER NOT NULL CHECK (mask_word IN (1, 2)),  -- 1 = override_mask, 2 = override_mask_2
    bit_index INTEGER NOT NULL CHECK (bit_index BETWEEN 0 AND 62),
    bit_value BIGINT NOT NULL,  -- 2^bit_index: override_mask | bit_value sets it, (override_mask & bit_value) <> 0 tests it (no shift, D47)
    PRIMARY KEY (table_name, column_name),
    UNIQUE (table_name, mask_word, bit_index)
);

-- Columns "without object" for an expansion (D24, D48): no source column of that expansion feeds them, the core of
-- that expansion has nothing to read there; never overridden for it. Columns without any source column (keys,
-- masks, ids made by cmdb) are not listed: they apply to every expansion.
CREATE TABLE meta_absent_column (
    table_name VARCHAR(64) NOT NULL,
    column_name VARCHAR(64) NOT NULL,
    expansion_bit INTEGER NOT NULL,
    PRIMARY KEY (table_name, column_name, expansion_bit),
    FOREIGN KEY (expansion_bit) REFERENCES meta_expansion (expansion_bit)
);
CREATE INDEX ix_meta_absent_column__expansion_bit ON meta_absent_column (expansion_bit);

-- ID ranges reserved by cmdb (synthetic rows that do not come from Blizzard or the legacy DBs).
CREATE TABLE meta_id_range (
    table_name VARCHAR(64) NOT NULL,
    range_start INTEGER NOT NULL,
    range_end INTEGER NOT NULL,
    meaning TEXT NOT NULL,
    PRIMARY KEY (table_name, range_start),
    CHECK (range_end >= range_start)
);

-- Every legacy ID that changes in cmdb (content-addressed conditions and equipment, personal vendor/trainer lists).
-- Used by the key-coverage audit (D23) and by tools; not read by the core.
CREATE TABLE meta_id_remap (
    source_table VARCHAR(64) NOT NULL,  -- legacy table, e.g. conditions
    source_id INTEGER NOT NULL,
    expansion_bit INTEGER NOT NULL,
    target_table VARCHAR(64) NOT NULL,
    target_id INTEGER NOT NULL,
    PRIMARY KEY (source_table, source_id, expansion_bit),
    FOREIGN KEY (expansion_bit) REFERENCES meta_expansion (expansion_bit)
);
CREATE INDEX ix_meta_id_remap__expansion_bit ON meta_id_remap (expansion_bit);

-- IDs reused by Blizzard for a different entity (creature 29 Dragon Spawn v -> Kanrethad w).
-- No row, child or translation may span two lineages (auditor); locale propagation stops at a lineage (D21).
CREATE TABLE meta_recycled_id (
    table_name VARCHAR(64) NOT NULL,
    entity_id INTEGER NOT NULL,
    lineage INTEGER NOT NULL CHECK (lineage >= 1),  -- 1 = oldest entity behind this ID
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),
    label TEXT NOT NULL,
    PRIMARY KEY (table_name, entity_id, lineage)
);

-- Meaning of gameobject_template data0..23 per type and expansion (D14).
-- source: GameObject.h unions of the 3 cores (D14)
CREATE TABLE meta_go_type_field (
    go_type INTEGER NOT NULL CHECK (go_type BETWEEN 0 AND 63),
    data_index INTEGER NOT NULL CHECK (data_index BETWEEN 0 AND 23),
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),
    field_name VARCHAR(64) NOT NULL,
    unit VARCHAR(16),  -- 'ms' for normalised durations, NULL = raw
    ref_kind VARCHAR(32),  -- promoted FK column name, or referenced store (e.g. 'spell')
    PRIMARY KEY (go_type, data_index, expansion_mask)
);

-- Content-addressed: one row per distinct (type, values, flags) over the 3 expansions, no expansion_mask
-- (a condition is a value; the rows that reference it carry the mask). Legacy id kept when free (w > t > v),
-- otherwise reallocated; every change is in meta_id_remap. Types -1/-2 (AND/OR) reference other ids in
-- value_1..value_4 (value_3 / value_4 optional, 0 = unused: Conditions.cpp Meets), type -3 (NOT) in value_1;
-- all remapped, acyclic (auditor).
-- source: conditions (v/t/w), content-addressed
-- x conditions.condition_entry: -> conditions.id (canonical key, remap traced in meta_id_remap)
CREATE TABLE conditions (
    id INTEGER NOT NULL,
    condition_type INTEGER NOT NULL,  -- <- conditions.type
    value_1 BIGINT NOT NULL,  -- <- conditions.value1
    value_2 BIGINT NOT NULL,  -- <- conditions.value2
    value_3 BIGINT NOT NULL,  -- <- conditions.value3
    value_4 BIGINT NOT NULL,  -- <- conditions.value4
    flags BIGINT NOT NULL,  -- <- conditions.flags | semantic flags (registry conditions.flags)
    comment TEXT,  -- <- conditions.comments | every distinct comment of the merged source rows, one per line (v, t, w order; R-COND-COMMENT)
    PRIMARY KEY (id),
    UNIQUE (condition_type, value_1, value_2, value_3, value_4, flags)
);

-- source: string_id
CREATE TABLE string_id (
    id BIGINT NOT NULL,  -- <- string_id.Id
    PRIMARY KEY (id)
);

-- source: string_id
CREATE TABLE string_id_version (
    string_id BIGINT NOT NULL,  -- <- string_id.Id
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    name VARCHAR(255) NOT NULL,  -- <- string_id.Name
    PRIMARY KEY (string_id, expansion_mask),
    FOREIGN KEY (string_id) REFERENCES string_id (id)
);

-- source: worldstate_name
CREATE TABLE worldstate_name (
    worldstate_id INTEGER NOT NULL,  -- <- worldstate_name.Id
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    name TEXT NOT NULL,  -- <- worldstate_name.Name
    PRIMARY KEY (worldstate_id, expansion_mask)
);

-- source: worldstate_expression
CREATE TABLE worldstate_expression (
    id INTEGER NOT NULL,  -- <- worldstate_expression.Id
    PRIMARY KEY (id)
);

-- source: worldstate_expression
CREATE TABLE worldstate_expression_version (
    worldstate_expression_id INTEGER NOT NULL,  -- <- worldstate_expression.Id
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    expression TEXT NOT NULL,  -- <- worldstate_expression.Expression
    PRIMARY KEY (worldstate_expression_id, expansion_mask),
    FOREIGN KEY (worldstate_expression_id) REFERENCES worldstate_expression (id)
);

-- source: command
CREATE TABLE command (
    name VARCHAR(64) NOT NULL,  -- <- command.name
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    security INTEGER NOT NULL,  -- <- command.security
    help TEXT,  -- <- command.help
    PRIMARY KEY (name, expansion_mask)
);

-- source: reserved_name (0 rows)
CREATE TABLE reserved_name (
    name VARCHAR(16) NOT NULL,  -- <- reserved_name.name
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    PRIMARY KEY (name)
);

-- Client memory offsets differ per client build: one version per expansion, no remap needed.
-- source: warden_scans
CREATE TABLE warden_scan (
    id INTEGER NOT NULL,  -- <- warden_scans.id
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    scan_type INTEGER NOT NULL,  -- <- warden_scans.type
    target_text TEXT,  -- <- warden_scans.str
    data_hex TEXT,  -- <- warden_scans.data
    address BIGINT NOT NULL,  -- <- warden_scans.address
    length INTEGER,  -- <- warden_scans.length
    expected_result TEXT,  -- <- warden_scans.result
    flags BIGINT NOT NULL,  -- <- warden_scans.flags | semantic flags: build bits differ per expansion (v 0x4 = Windows 1.12.2, t/w 0x4 = Mac), D31
    comment TEXT,  -- <- warden_scans.comment
    PRIMARY KEY (id, expansion_mask)
);

-- source: mangos_string
CREATE TABLE server_string (
    id INTEGER NOT NULL,  -- <- mangos_string.entry
    PRIMARY KEY (id)
);

-- source: mangos_string
CREATE TABLE server_string_version (
    server_string_id INTEGER NOT NULL,  -- <- mangos_string.entry
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    content TEXT NOT NULL,  -- <- mangos_string.content_default
    PRIMARY KEY (server_string_id, expansion_mask),
    FOREIGN KEY (server_string_id) REFERENCES server_string (id)
);

-- =====================================================================================
-- 1. Texts and dialogues
-- =====================================================================================

-- source: broadcast_text (+ npc_text slots without exact match, id >= 1000000, D9d)
CREATE TABLE broadcast_text (
    id INTEGER NOT NULL,  -- <- broadcast_text.Id
    PRIMARY KEY (id)
);

-- source: broadcast_text
-- x broadcast_text.VerifiedBuild: sniff metadata, 0 C++ read
CREATE TABLE broadcast_text_version (
    broadcast_text_id INTEGER NOT NULL,  -- <- broadcast_text.Id
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    text_male TEXT,  -- <- broadcast_text.Text, npc_text.text0_0..text7_0
    text_female TEXT,  -- <- broadcast_text.Text1, npc_text.text0_1..text7_1
    chat_type INTEGER NOT NULL,  -- <- broadcast_text.ChatTypeID
    language_id INTEGER NOT NULL,  -- <- broadcast_text.LanguageID, npc_text.lang0..lang7
    player_condition_id INTEGER NOT NULL,  -- <- broadcast_text.ConditionID | PlayerCondition (client), not cmdb conditions
    emotes_id INTEGER NOT NULL,  -- <- broadcast_text.EmotesID
    flags BIGINT NOT NULL,  -- <- broadcast_text.Flags | semantic flags (retail mirror, client_only)
    sound_id_1 INTEGER NOT NULL,  -- <- broadcast_text.SoundEntriesID1
    sound_id_2 INTEGER NOT NULL,  -- <- broadcast_text.SoundEntriesID2
    emote_id_1 INTEGER NOT NULL,  -- <- broadcast_text.EmoteID1, npc_text.em0_1..em7_1
    emote_id_2 INTEGER NOT NULL,  -- <- broadcast_text.EmoteID2, npc_text.em0_3..em7_3
    emote_id_3 INTEGER NOT NULL,  -- <- broadcast_text.EmoteID3, npc_text.em0_5..em7_5
    emote_delay_1 INTEGER NOT NULL,  -- <- broadcast_text.EmoteDelay1, npc_text.em0_0..em7_0
    emote_delay_2 INTEGER NOT NULL,  -- <- broadcast_text.EmoteDelay2, npc_text.em0_2..em7_2
    emote_delay_3 INTEGER NOT NULL,  -- <- broadcast_text.EmoteDelay3, npc_text.em0_4..em7_4
    PRIMARY KEY (broadcast_text_id, expansion_mask),
    FOREIGN KEY (broadcast_text_id) REFERENCES broadcast_text (id)
);

-- source: npc_text + npc_text_broadcast_text (disjoint ids)
CREATE TABLE npc_text (
    id INTEGER NOT NULL,  -- <- npc_text.ID, npc_text_broadcast_text.Id
    PRIMARY KEY (id)
);

-- Header of an ordered list (8 gossip options): the list is versioned as a whole (D25).
-- source: npc_text, npc_text_broadcast_text
CREATE TABLE npc_text_version (
    npc_text_id INTEGER NOT NULL,  -- <- npc_text.ID, npc_text_broadcast_text.Id
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    PRIMARY KEY (npc_text_id, expansion_mask),
    FOREIGN KEY (npc_text_id) REFERENCES npc_text (id)
);

-- source: npc_text, npc_text_broadcast_text
CREATE TABLE npc_text_option (
    npc_text_id INTEGER NOT NULL,  -- <- npc_text.ID, npc_text_broadcast_text.Id
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    slot INTEGER NOT NULL CHECK (slot BETWEEN 0 AND 7),  -- option index 0..7 (sent in order)
    broadcast_text_id INTEGER NOT NULL,  -- <- npc_text_broadcast_text.BroadcastTextId0..7, npc_text.text*_*, lang*, em*_* (exact match, D9d)
    probability DOUBLE PRECISION NOT NULL,  -- <- npc_text.prob0..prob7, npc_text_broadcast_text.Prob0..Prob7
    PRIMARY KEY (npc_text_id, expansion_mask, slot),
    FOREIGN KEY (broadcast_text_id) REFERENCES broadcast_text (id),
    FOREIGN KEY (npc_text_id, expansion_mask) REFERENCES npc_text_version (npc_text_id, expansion_mask)
);
CREATE INDEX ix_npc_text_option__broadcast_text_id ON npc_text_option (broadcast_text_id);

-- source: gossip_menu.entry (+ every id referenced by creature/GO templates and options)
CREATE TABLE gossip_menu (
    id INTEGER NOT NULL,  -- <- gossip_menu.entry
    PRIMARY KEY (id)
);

-- source: gossip_menu
-- x gossip_menu.script_id: D4 (dbscripts_on_gossip)
CREATE TABLE gossip_menu_text (
    gossip_menu_id INTEGER NOT NULL,  -- <- gossip_menu.entry
    npc_text_id INTEGER NOT NULL,  -- <- gossip_menu.text_id
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    condition_id INTEGER,  -- <- gossip_menu.condition_id
    check_order INTEGER NOT NULL CHECK (check_order >= 1),  -- <- gossip_menu.condition_id | texts tried from 1 up, the first met is shown
    PRIMARY KEY (gossip_menu_id, npc_text_id, expansion_mask),
    FOREIGN KEY (gossip_menu_id) REFERENCES gossip_menu (id),
    FOREIGN KEY (npc_text_id) REFERENCES npc_text (id),
    FOREIGN KEY (condition_id) REFERENCES conditions (id)
);
CREATE INDEX ix_gossip_menu_text__npc_text_id ON gossip_menu_text (npc_text_id);
CREATE INDEX ix_gossip_menu_text__condition_id ON gossip_menu_text (condition_id);

-- source: gossip_menu_option
-- x gossip_menu_option.action_script_id: D4 (dbscripts_on_gossip)
CREATE TABLE gossip_menu_option (
    gossip_menu_id INTEGER NOT NULL,  -- <- gossip_menu_option.menu_id
    option_index INTEGER NOT NULL,  -- <- gossip_menu_option.id
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    option_icon INTEGER NOT NULL,  -- <- gossip_menu_option.option_icon
    option_text TEXT,  -- <- gossip_menu_option.option_text
    option_broadcast_text_id INTEGER,  -- <- gossip_menu_option.option_broadcast_text
    option_type INTEGER NOT NULL,  -- <- gossip_menu_option.option_id
    required_npc_flags BIGINT NOT NULL,  -- <- gossip_menu_option.npc_option_npcflag | semantic flags (npc_flags bits)
    action_menu_id INTEGER,  -- <- gossip_menu_option.action_menu_id | NULL = none
    action_closes_gossip INTEGER NOT NULL CHECK (action_closes_gossip IN (0, 1)),  -- <- gossip_menu_option.action_menu_id | legacy -1
    action_poi_id INTEGER,  -- <- gossip_menu_option.action_poi_id
    box_coded INTEGER NOT NULL CHECK (box_coded IN (0, 1)),  -- <- gossip_menu_option.box_coded
    box_money BIGINT NOT NULL,  -- <- gossip_menu_option.box_money
    box_text TEXT,  -- <- gossip_menu_option.box_text
    box_broadcast_text_id INTEGER,  -- <- gossip_menu_option.box_broadcast_text
    condition_id INTEGER,  -- <- gossip_menu_option.condition_id
    PRIMARY KEY (gossip_menu_id, option_index, expansion_mask),
    FOREIGN KEY (gossip_menu_id) REFERENCES gossip_menu (id),
    FOREIGN KEY (option_broadcast_text_id) REFERENCES broadcast_text (id),
    FOREIGN KEY (action_menu_id) REFERENCES gossip_menu (id),
    FOREIGN KEY (action_poi_id) REFERENCES point_of_interest (id),
    FOREIGN KEY (box_broadcast_text_id) REFERENCES broadcast_text (id),
    FOREIGN KEY (condition_id) REFERENCES conditions (id),
    CHECK (NOT (action_closes_gossip = 1 AND action_menu_id IS NOT NULL))
);
CREATE INDEX ix_gossip_menu_option__option_broadcast_text_id ON gossip_menu_option (option_broadcast_text_id);
CREATE INDEX ix_gossip_menu_option__action_menu_id ON gossip_menu_option (action_menu_id);
CREATE INDEX ix_gossip_menu_option__action_poi_id ON gossip_menu_option (action_poi_id);
CREATE INDEX ix_gossip_menu_option__box_broadcast_text_id ON gossip_menu_option (box_broadcast_text_id);
CREATE INDEX ix_gossip_menu_option__condition_id ON gossip_menu_option (condition_id);

-- source: page_text
CREATE TABLE page_text (
    id INTEGER NOT NULL,  -- <- page_text.entry
    PRIMARY KEY (id)
);

-- source: page_text
CREATE TABLE page_text_version (
    page_text_id INTEGER NOT NULL,  -- <- page_text.entry
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    text TEXT NOT NULL,  -- <- page_text.text
    next_page_id INTEGER,  -- <- page_text.next_page
    PRIMARY KEY (page_text_id, expansion_mask),
    FOREIGN KEY (page_text_id) REFERENCES page_text (id),
    FOREIGN KEY (next_page_id) REFERENCES page_text (id)
);
CREATE INDEX ix_page_text_version__next_page_id ON page_text_version (next_page_id);

-- source: points_of_interest
CREATE TABLE point_of_interest (
    id INTEGER NOT NULL,  -- <- points_of_interest.entry
    PRIMARY KEY (id)
);

-- source: points_of_interest
CREATE TABLE point_of_interest_version (
    point_of_interest_id INTEGER NOT NULL,  -- <- points_of_interest.entry
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    pos_x DOUBLE PRECISION NOT NULL,  -- <- points_of_interest.x
    pos_y DOUBLE PRECISION NOT NULL,  -- <- points_of_interest.y
    icon INTEGER NOT NULL,  -- <- points_of_interest.icon
    flags BIGINT NOT NULL,  -- <- points_of_interest.flags | semantic flags (retail POI flags, client_only)
    importance INTEGER NOT NULL,  -- <- points_of_interest.data
    icon_name TEXT NOT NULL,  -- <- points_of_interest.icon_name
    PRIMARY KEY (point_of_interest_id, expansion_mask),
    FOREIGN KEY (point_of_interest_id) REFERENCES point_of_interest (id)
);

-- source: questgiver_greeting (Type 0)
-- x questgiver_greeting.Type: scission into two tables (D17)
CREATE TABLE creature_quest_greeting (
    creature_id INTEGER NOT NULL,  -- <- questgiver_greeting.Entry | Type = 0
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    text TEXT NOT NULL,  -- <- questgiver_greeting.Text
    emote_id BIGINT NOT NULL,  -- <- questgiver_greeting.EmoteId
    emote_delay_ms BIGINT NOT NULL,  -- <- questgiver_greeting.EmoteDelay
    PRIMARY KEY (creature_id, expansion_mask),
    FOREIGN KEY (creature_id) REFERENCES creature_template (entry)
);

-- source: questgiver_greeting (Type 1)
CREATE TABLE gameobject_quest_greeting (
    gameobject_id INTEGER NOT NULL,  -- <- questgiver_greeting.Entry | Type = 1
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    text TEXT NOT NULL,  -- <- questgiver_greeting.Text
    emote_id BIGINT NOT NULL,  -- <- questgiver_greeting.EmoteId
    emote_delay_ms BIGINT NOT NULL,  -- <- questgiver_greeting.EmoteDelay
    PRIMARY KEY (gameobject_id, expansion_mask),
    FOREIGN KEY (gameobject_id) REFERENCES gameobject_template (entry)
);

-- source: trainer_greeting
CREATE TABLE trainer_greeting (
    creature_id INTEGER NOT NULL,  -- <- trainer_greeting.Entry
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    text TEXT NOT NULL,  -- <- trainer_greeting.Text
    PRIMARY KEY (creature_id, expansion_mask),
    FOREIGN KEY (creature_id) REFERENCES creature_template (entry)
);

-- =====================================================================================
-- 2. Creatures: templates, CLS, equipment, satellites
-- =====================================================================================

-- Pattern A (D19): one canonical row per entry, values of the most recent expansion that has it;
-- creature_template_override holds the other expansions. expansion_mask = existence.
-- source: creature_template + creature_template_addon (1-1)
-- x creature_template.Timeout: constant 0 and 0 C++ read (member never read)
-- x creature_template.MovementType: D4 mouvement
-- x creature_template.SpellList: D4 (creature_spell_list)
-- x creature_template.AIName: D4
-- x creature_template.ScriptName: D4
-- x creature_template.TrainerTemplateId: -> creature_trainer_list (D9a)
-- x creature_template.VendorTemplateId: -> creature_vendor_list (D9a)
-- x creature_template.CharmedSpellList: -> creature_action_spell bar_kind 'charmed' (D16)
-- x creature_template.DisplayId1: -> creature_model
-- x creature_template.DisplayId2: -> creature_model
-- x creature_template.DisplayId3: -> creature_model
-- x creature_template.DisplayId4: -> creature_model
-- x creature_template.DisplayIdProbability1: -> creature_model
-- x creature_template.DisplayIdProbability2: -> creature_model
-- x creature_template.DisplayIdProbability3: -> creature_model
-- x creature_template.DisplayIdProbability4: -> creature_model
-- x creature_template.ResistanceHoly: -> creature_resistance
-- x creature_template.ResistanceFire: -> creature_resistance
-- x creature_template.ResistanceNature: -> creature_resistance
-- x creature_template.ResistanceFrost: -> creature_resistance
-- x creature_template.ResistanceShadow: -> creature_resistance
-- x creature_template.ResistanceArcane: -> creature_resistance
-- x creature_template.HeroicEntry: -> creature_difficulty
-- x creature_template.DifficultyEntry1: -> creature_difficulty
-- x creature_template.DifficultyEntry2: -> creature_difficulty
-- x creature_template.DifficultyEntry3: -> creature_difficulty
-- x creature_template.QuestItem1: -> creature_quest_item
-- x creature_template.QuestItem2: -> creature_quest_item
-- x creature_template.QuestItem3: -> creature_quest_item
-- x creature_template.QuestItem4: -> creature_quest_item
-- x creature_template.QuestItem5: -> creature_quest_item
-- x creature_template.QuestItem6: -> creature_quest_item
-- x creature_template_addon.entry: = creature_template.entry (fusion 1-1)
-- x creature_template_addon.auras: -> creature_template_aura
CREATE TABLE creature_template (
    entry INTEGER NOT NULL,  -- <- creature_template.Entry
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    name TEXT NOT NULL,  -- <- creature_template.Name
    subname TEXT,  -- <- creature_template.SubName
    icon_name TEXT,  -- <- creature_template.IconName
    min_level INTEGER NOT NULL,  -- <- creature_template.MinLevel
    max_level INTEGER NOT NULL,  -- <- creature_template.MaxLevel
    faction INTEGER NOT NULL,  -- <- creature_template.Faction
    scale DOUBLE PRECISION NOT NULL,  -- <- creature_template.Scale
    family INTEGER NOT NULL,  -- <- creature_template.Family
    creature_type INTEGER NOT NULL,  -- <- creature_template.CreatureType
    inhabit_flags BIGINT NOT NULL,  -- <- creature_template.InhabitType | semantic flags
    regen_flags BIGINT NOT NULL,  -- <- creature_template.RegenerateStats | semantic flags
    racial_leader INTEGER NOT NULL CHECK (racial_leader IN (0, 1)),  -- <- creature_template.RacialLeader
    npc_flags BIGINT NOT NULL,  -- <- creature_template.NpcFlags | semantic flags
    unit_flags BIGINT NOT NULL,  -- <- creature_template.UnitFlags | semantic flags (v/t: 0x1000 PvP -> pvp_flags, D31 Q2)
    unit_flags_2 BIGINT NOT NULL,  -- <- creature_template.UnitFlags2 | semantic flags (w only; inert in v/t, D31 Q1)
    dynamic_flags BIGINT NOT NULL,  -- <- creature_template.DynamicFlags | semantic flags
    creature_flags BIGINT NOT NULL,  -- <- creature_template.ExtraFlags, creature_template.Civilian | semantic flags (server)
    creature_type_flags BIGINT NOT NULL,  -- <- creature_template.CreatureTypeFlags | semantic flags (client)
    static_flags_1 BIGINT NOT NULL,  -- <- creature_template.StaticFlags1 | semantic flags
    static_flags_2 BIGINT NOT NULL,  -- <- creature_template.StaticFlags2 | semantic flags
    static_flags_3 BIGINT NOT NULL,  -- <- creature_template.StaticFlags3 | semantic flags
    static_flags_4 BIGINT NOT NULL,  -- <- creature_template.StaticFlags4 | semantic flags
    immunity_flags BIGINT NOT NULL,  -- <- creature_template.ImmunityFlags | semantic flags (server: area / chain effect immunity)
    speed_walk DOUBLE PRECISION NOT NULL,  -- <- creature_template.SpeedWalk
    speed_run DOUBLE PRECISION NOT NULL,  -- <- creature_template.SpeedRun
    hover_height DOUBLE PRECISION NOT NULL,  -- <- creature_template.HoverHeight
    detection_range DOUBLE PRECISION NOT NULL,  -- <- creature_template.Detection
    call_for_help_range DOUBLE PRECISION NOT NULL,  -- <- creature_template.CallForHelp
    pursuit_ms BIGINT NOT NULL,  -- <- creature_template.Pursuit
    leash_range DOUBLE PRECISION NOT NULL,  -- <- creature_template.Leash
    unit_class INTEGER NOT NULL,  -- <- creature_template.UnitClass
    creature_rank INTEGER NOT NULL,  -- <- creature_template.Rank
    expansion INTEGER NOT NULL,  -- <- creature_template.Expansion | CLS expansion column
    health_multiplier DOUBLE PRECISION NOT NULL CHECK (health_multiplier >= 0),  -- <- creature_template.HealthMultiplier
    power_multiplier DOUBLE PRECISION NOT NULL CHECK (power_multiplier >= 0),  -- <- creature_template.PowerMultiplier
    damage_multiplier DOUBLE PRECISION NOT NULL CHECK (damage_multiplier >= 0),  -- <- creature_template.DamageMultiplier
    damage_variance DOUBLE PRECISION NOT NULL,  -- <- creature_template.DamageVariance
    armor_multiplier DOUBLE PRECISION NOT NULL CHECK (armor_multiplier >= 0),  -- <- creature_template.ArmorMultiplier
    experience_multiplier DOUBLE PRECISION NOT NULL,  -- <- creature_template.ExperienceMultiplier
    strength_multiplier DOUBLE PRECISION NOT NULL,  -- <- creature_template.StrengthMultiplier
    agility_multiplier DOUBLE PRECISION NOT NULL,  -- <- creature_template.AgilityMultiplier
    stamina_multiplier DOUBLE PRECISION NOT NULL,  -- <- creature_template.StaminaMultiplier
    intellect_multiplier DOUBLE PRECISION NOT NULL,  -- <- creature_template.IntellectMultiplier
    spirit_multiplier DOUBLE PRECISION NOT NULL,  -- <- creature_template.SpiritMultiplier
    melee_attack_time_ms BIGINT NOT NULL,  -- <- creature_template.MeleeBaseAttackTime
    ranged_attack_time_ms BIGINT NOT NULL,  -- <- creature_template.RangedBaseAttackTime
    damage_school INTEGER NOT NULL,  -- <- creature_template.DamageSchool
    min_loot_gold INTEGER NOT NULL,  -- <- creature_template.MinLootGold
    max_loot_gold INTEGER NOT NULL,  -- <- creature_template.MaxLootGold
    loot_id INTEGER,  -- <- creature_template.LootId | loot_item/loot_reference_link where loot_type = 'creature'
    pickpocket_loot_id INTEGER,  -- <- creature_template.PickpocketLootId
    skinning_loot_id INTEGER,  -- <- creature_template.SkinningLootId
    kill_credit_1 INTEGER,  -- <- creature_template.KillCredit1
    kill_credit_2 INTEGER,  -- <- creature_template.KillCredit2
    mechanic_immune_mask BIGINT NOT NULL,  -- <- creature_template.MechanicImmuneMask | semantic flags: bit = SpellMechanic id - 1, one bit per id (D31 Q6)
    school_immune_mask BIGINT NOT NULL,  -- <- creature_template.SchoolImmuneMask | semantic flags: bit = school id
    pet_spell_data_id INTEGER NOT NULL,  -- <- creature_template.PetSpellDataId | CreatureSpellData.dbc
    trainer_type INTEGER NOT NULL,  -- <- creature_template.TrainerType
    trainer_spell_id INTEGER,  -- <- creature_template.TrainerSpell
    trainer_class INTEGER NOT NULL,  -- <- creature_template.TrainerClass
    trainer_race INTEGER NOT NULL,  -- <- creature_template.TrainerRace
    gossip_menu_id INTEGER,  -- <- creature_template.GossipMenuId
    interaction_pause_ms INTEGER NOT NULL,  -- <- creature_template.InteractionPauseTimer
    corpse_decay_sec BIGINT NOT NULL,  -- <- creature_template.CorpseDecay
    string_id_1 BIGINT,  -- <- creature_template.StringId1
    string_id_2 BIGINT,  -- <- creature_template.StringId2
    equipment_id INTEGER,  -- <- creature_template.EquipmentTemplateId | content-addressed id (meta_id_remap)
    movement_info_id BIGINT NOT NULL,  -- <- creature_template.MovementTemplateId | CreatureMovementInfo.dbc, sent to client (D15)
    vehicle_id INTEGER NOT NULL,  -- <- creature_template.VehicleTemplateId | Vehicle.dbc
    mount_display_id INTEGER NOT NULL,  -- <- creature_template_addon.mount
    stand_state INTEGER NOT NULL,  -- <- creature_template_addon.stand_state
    sheath_state INTEGER NOT NULL,  -- <- creature_template_addon.sheath_state
    emote_id INTEGER NOT NULL,  -- <- creature_template_addon.emote
    move_flags BIGINT NOT NULL,  -- <- creature_template_addon.moveflags | semantic flags: levitate only (w SPLINEFLAG_FLYING), other bits R-FLAG-NOOP (D31 Q3)
    pvp_flags BIGINT NOT NULL,  -- <- creature_template_addon.pvp_flags, creature_template.UnitFlags | semantic flags: the single PvP flag (v/t UnitFlags 0x1000, w pvp_flags 0x1) + UNIT_FIELD_BYTES_2 bits; exact per expansion (D31 Q1, Q2)
    has_addon INTEGER NOT NULL CHECK (has_addon IN (0, 1)),  -- 1 = a creature_template_addon row exists: the core writes its sheath state and a difficulty entry does not inherit the addon of its normal entry; 0 = no row (addon columns at zero, R-ADDON0)
    PRIMARY KEY (entry),
    FOREIGN KEY (kill_credit_1) REFERENCES creature_template (entry),
    FOREIGN KEY (kill_credit_2) REFERENCES creature_template (entry),
    FOREIGN KEY (gossip_menu_id) REFERENCES gossip_menu (id),
    FOREIGN KEY (string_id_1) REFERENCES string_id (id),
    FOREIGN KEY (string_id_2) REFERENCES string_id (id),
    FOREIGN KEY (equipment_id) REFERENCES creature_equipment (id)
);
CREATE INDEX ix_creature_template__kill_credit_1 ON creature_template (kill_credit_1);
CREATE INDEX ix_creature_template__kill_credit_2 ON creature_template (kill_credit_2);
CREATE INDEX ix_creature_template__gossip_menu_id ON creature_template (gossip_menu_id);
CREATE INDEX ix_creature_template__string_id_1 ON creature_template (string_id_1);
CREATE INDEX ix_creature_template__string_id_2 ON creature_template (string_id_2);
CREATE INDEX ix_creature_template__equipment_id ON creature_template (equipment_id);

-- Pattern A override of creature_template: one row per (key, expansion subset) whose values differ from the base row.
-- A column is overridden iff its bit is set in the override mask (NULL is then a real value).
-- source: generated from creature_template (Pattern A, D19)
CREATE TABLE creature_template_override (
    entry INTEGER NOT NULL,
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansions this override applies to
    override_mask BIGINT NOT NULL CHECK (override_mask >= 0),  -- bit k set = the column of (mask_word 1, bit_index k) overridden (meta_override_column)
    override_mask_2 BIGINT NOT NULL DEFAULT 0 CHECK (override_mask_2 >= 0),  -- bit k set = the column of (mask_word 2, bit_index k) overridden
    name TEXT,
    subname TEXT,
    icon_name TEXT,
    min_level INTEGER,
    max_level INTEGER,
    faction INTEGER,
    scale DOUBLE PRECISION,
    family INTEGER,
    creature_type INTEGER,
    inhabit_flags BIGINT,
    regen_flags BIGINT,
    racial_leader INTEGER CHECK (racial_leader IN (0, 1)),
    npc_flags BIGINT,
    unit_flags BIGINT,
    unit_flags_2 BIGINT,
    dynamic_flags BIGINT,
    creature_flags BIGINT,
    creature_type_flags BIGINT,
    static_flags_1 BIGINT,
    static_flags_2 BIGINT,
    static_flags_3 BIGINT,
    static_flags_4 BIGINT,
    immunity_flags BIGINT,
    speed_walk DOUBLE PRECISION,
    speed_run DOUBLE PRECISION,
    hover_height DOUBLE PRECISION,
    detection_range DOUBLE PRECISION,
    call_for_help_range DOUBLE PRECISION,
    pursuit_ms BIGINT,
    leash_range DOUBLE PRECISION,
    unit_class INTEGER,
    creature_rank INTEGER,
    expansion INTEGER,
    health_multiplier DOUBLE PRECISION CHECK (health_multiplier >= 0),
    power_multiplier DOUBLE PRECISION CHECK (power_multiplier >= 0),
    damage_multiplier DOUBLE PRECISION CHECK (damage_multiplier >= 0),
    damage_variance DOUBLE PRECISION,
    armor_multiplier DOUBLE PRECISION CHECK (armor_multiplier >= 0),
    experience_multiplier DOUBLE PRECISION,
    strength_multiplier DOUBLE PRECISION,
    agility_multiplier DOUBLE PRECISION,
    stamina_multiplier DOUBLE PRECISION,
    intellect_multiplier DOUBLE PRECISION,
    spirit_multiplier DOUBLE PRECISION,
    melee_attack_time_ms BIGINT,
    ranged_attack_time_ms BIGINT,
    damage_school INTEGER,
    min_loot_gold INTEGER,
    max_loot_gold INTEGER,
    loot_id INTEGER,
    pickpocket_loot_id INTEGER,
    skinning_loot_id INTEGER,
    kill_credit_1 INTEGER,
    kill_credit_2 INTEGER,
    mechanic_immune_mask BIGINT,
    school_immune_mask BIGINT,
    pet_spell_data_id INTEGER,
    trainer_type INTEGER,
    trainer_spell_id INTEGER,
    trainer_class INTEGER,
    trainer_race INTEGER,
    gossip_menu_id INTEGER,
    interaction_pause_ms INTEGER,
    corpse_decay_sec BIGINT,
    string_id_1 BIGINT,
    string_id_2 BIGINT,
    equipment_id INTEGER,
    movement_info_id BIGINT,
    vehicle_id INTEGER,
    mount_display_id INTEGER,
    stand_state INTEGER,
    sheath_state INTEGER,
    emote_id INTEGER,
    move_flags BIGINT,
    pvp_flags BIGINT,
    has_addon INTEGER CHECK (has_addon IN (0, 1)),
    PRIMARY KEY (entry, expansion_mask),
    FOREIGN KEY (kill_credit_1) REFERENCES creature_template (entry),
    FOREIGN KEY (kill_credit_2) REFERENCES creature_template (entry),
    FOREIGN KEY (gossip_menu_id) REFERENCES gossip_menu (id),
    FOREIGN KEY (string_id_1) REFERENCES string_id (id),
    FOREIGN KEY (string_id_2) REFERENCES string_id (id),
    FOREIGN KEY (equipment_id) REFERENCES creature_equipment (id),
    FOREIGN KEY (entry) REFERENCES creature_template (entry),
    CHECK (override_mask > 0 OR override_mask_2 > 0),
    CHECK ((name IS NULL AND (override_mask & 1) = 0) OR (name IS NOT NULL AND (override_mask & 1) <> 0)),
    CHECK (subname IS NULL OR (override_mask & 2) <> 0),
    CHECK (icon_name IS NULL OR (override_mask & 4) <> 0),
    CHECK ((min_level IS NULL AND (override_mask & 8) = 0) OR (min_level IS NOT NULL AND (override_mask & 8) <> 0)),
    CHECK ((max_level IS NULL AND (override_mask & 16) = 0) OR (max_level IS NOT NULL AND (override_mask & 16) <> 0)),
    CHECK ((faction IS NULL AND (override_mask & 32) = 0) OR (faction IS NOT NULL AND (override_mask & 32) <> 0)),
    CHECK ((scale IS NULL AND (override_mask & 64) = 0) OR (scale IS NOT NULL AND (override_mask & 64) <> 0)),
    CHECK ((family IS NULL AND (override_mask & 128) = 0) OR (family IS NOT NULL AND (override_mask & 128) <> 0)),
    CHECK ((creature_type IS NULL AND (override_mask & 256) = 0) OR (creature_type IS NOT NULL AND (override_mask & 256) <> 0)),
    CHECK ((inhabit_flags IS NULL AND (override_mask & 512) = 0) OR (inhabit_flags IS NOT NULL AND (override_mask & 512) <> 0)),
    CHECK ((regen_flags IS NULL AND (override_mask & 1024) = 0) OR (regen_flags IS NOT NULL AND (override_mask & 1024) <> 0)),
    CHECK ((racial_leader IS NULL AND (override_mask & 2048) = 0) OR (racial_leader IS NOT NULL AND (override_mask & 2048) <> 0)),
    CHECK ((npc_flags IS NULL AND (override_mask & 4096) = 0) OR (npc_flags IS NOT NULL AND (override_mask & 4096) <> 0)),
    CHECK ((unit_flags IS NULL AND (override_mask & 8192) = 0) OR (unit_flags IS NOT NULL AND (override_mask & 8192) <> 0)),
    CHECK ((unit_flags_2 IS NULL AND (override_mask & 16384) = 0) OR (unit_flags_2 IS NOT NULL AND (override_mask & 16384) <> 0)),
    CHECK ((dynamic_flags IS NULL AND (override_mask & 32768) = 0) OR (dynamic_flags IS NOT NULL AND (override_mask & 32768) <> 0)),
    CHECK ((creature_flags IS NULL AND (override_mask & 65536) = 0) OR (creature_flags IS NOT NULL AND (override_mask & 65536) <> 0)),
    CHECK ((creature_type_flags IS NULL AND (override_mask & 131072) = 0) OR (creature_type_flags IS NOT NULL AND (override_mask & 131072) <> 0)),
    CHECK ((static_flags_1 IS NULL AND (override_mask & 262144) = 0) OR (static_flags_1 IS NOT NULL AND (override_mask & 262144) <> 0)),
    CHECK ((static_flags_2 IS NULL AND (override_mask & 524288) = 0) OR (static_flags_2 IS NOT NULL AND (override_mask & 524288) <> 0)),
    CHECK ((static_flags_3 IS NULL AND (override_mask & 1048576) = 0) OR (static_flags_3 IS NOT NULL AND (override_mask & 1048576) <> 0)),
    CHECK ((static_flags_4 IS NULL AND (override_mask & 2097152) = 0) OR (static_flags_4 IS NOT NULL AND (override_mask & 2097152) <> 0)),
    CHECK ((immunity_flags IS NULL AND (override_mask & 4194304) = 0) OR (immunity_flags IS NOT NULL AND (override_mask & 4194304) <> 0)),
    CHECK ((speed_walk IS NULL AND (override_mask & 8388608) = 0) OR (speed_walk IS NOT NULL AND (override_mask & 8388608) <> 0)),
    CHECK ((speed_run IS NULL AND (override_mask & 16777216) = 0) OR (speed_run IS NOT NULL AND (override_mask & 16777216) <> 0)),
    CHECK ((hover_height IS NULL AND (override_mask & 33554432) = 0) OR (hover_height IS NOT NULL AND (override_mask & 33554432) <> 0)),
    CHECK ((detection_range IS NULL AND (override_mask & 67108864) = 0) OR (detection_range IS NOT NULL AND (override_mask & 67108864) <> 0)),
    CHECK ((call_for_help_range IS NULL AND (override_mask & 134217728) = 0) OR (call_for_help_range IS NOT NULL AND (override_mask & 134217728) <> 0)),
    CHECK ((pursuit_ms IS NULL AND (override_mask & 268435456) = 0) OR (pursuit_ms IS NOT NULL AND (override_mask & 268435456) <> 0)),
    CHECK ((leash_range IS NULL AND (override_mask & 536870912) = 0) OR (leash_range IS NOT NULL AND (override_mask & 536870912) <> 0)),
    CHECK ((unit_class IS NULL AND (override_mask & 1073741824) = 0) OR (unit_class IS NOT NULL AND (override_mask & 1073741824) <> 0)),
    CHECK ((creature_rank IS NULL AND (override_mask & 2147483648) = 0) OR (creature_rank IS NOT NULL AND (override_mask & 2147483648) <> 0)),
    CHECK ((expansion IS NULL AND (override_mask & 4294967296) = 0) OR (expansion IS NOT NULL AND (override_mask & 4294967296) <> 0)),
    CHECK ((health_multiplier IS NULL AND (override_mask & 8589934592) = 0) OR (health_multiplier IS NOT NULL AND (override_mask & 8589934592) <> 0)),
    CHECK ((power_multiplier IS NULL AND (override_mask & 17179869184) = 0) OR (power_multiplier IS NOT NULL AND (override_mask & 17179869184) <> 0)),
    CHECK ((damage_multiplier IS NULL AND (override_mask & 34359738368) = 0) OR (damage_multiplier IS NOT NULL AND (override_mask & 34359738368) <> 0)),
    CHECK ((damage_variance IS NULL AND (override_mask & 68719476736) = 0) OR (damage_variance IS NOT NULL AND (override_mask & 68719476736) <> 0)),
    CHECK ((armor_multiplier IS NULL AND (override_mask & 137438953472) = 0) OR (armor_multiplier IS NOT NULL AND (override_mask & 137438953472) <> 0)),
    CHECK ((experience_multiplier IS NULL AND (override_mask & 274877906944) = 0) OR (experience_multiplier IS NOT NULL AND (override_mask & 274877906944) <> 0)),
    CHECK ((strength_multiplier IS NULL AND (override_mask & 549755813888) = 0) OR (strength_multiplier IS NOT NULL AND (override_mask & 549755813888) <> 0)),
    CHECK ((agility_multiplier IS NULL AND (override_mask & 1099511627776) = 0) OR (agility_multiplier IS NOT NULL AND (override_mask & 1099511627776) <> 0)),
    CHECK ((stamina_multiplier IS NULL AND (override_mask & 2199023255552) = 0) OR (stamina_multiplier IS NOT NULL AND (override_mask & 2199023255552) <> 0)),
    CHECK ((intellect_multiplier IS NULL AND (override_mask & 4398046511104) = 0) OR (intellect_multiplier IS NOT NULL AND (override_mask & 4398046511104) <> 0)),
    CHECK ((spirit_multiplier IS NULL AND (override_mask & 8796093022208) = 0) OR (spirit_multiplier IS NOT NULL AND (override_mask & 8796093022208) <> 0)),
    CHECK ((melee_attack_time_ms IS NULL AND (override_mask & 17592186044416) = 0) OR (melee_attack_time_ms IS NOT NULL AND (override_mask & 17592186044416) <> 0)),
    CHECK ((ranged_attack_time_ms IS NULL AND (override_mask & 35184372088832) = 0) OR (ranged_attack_time_ms IS NOT NULL AND (override_mask & 35184372088832) <> 0)),
    CHECK ((damage_school IS NULL AND (override_mask & 70368744177664) = 0) OR (damage_school IS NOT NULL AND (override_mask & 70368744177664) <> 0)),
    CHECK ((min_loot_gold IS NULL AND (override_mask & 140737488355328) = 0) OR (min_loot_gold IS NOT NULL AND (override_mask & 140737488355328) <> 0)),
    CHECK ((max_loot_gold IS NULL AND (override_mask & 281474976710656) = 0) OR (max_loot_gold IS NOT NULL AND (override_mask & 281474976710656) <> 0)),
    CHECK (loot_id IS NULL OR (override_mask & 562949953421312) <> 0),
    CHECK (pickpocket_loot_id IS NULL OR (override_mask & 1125899906842624) <> 0),
    CHECK (skinning_loot_id IS NULL OR (override_mask & 2251799813685248) <> 0),
    CHECK (kill_credit_1 IS NULL OR (override_mask & 4503599627370496) <> 0),
    CHECK (kill_credit_2 IS NULL OR (override_mask & 9007199254740992) <> 0),
    CHECK ((mechanic_immune_mask IS NULL AND (override_mask & 18014398509481984) = 0) OR (mechanic_immune_mask IS NOT NULL AND (override_mask & 18014398509481984) <> 0)),
    CHECK ((school_immune_mask IS NULL AND (override_mask & 36028797018963968) = 0) OR (school_immune_mask IS NOT NULL AND (override_mask & 36028797018963968) <> 0)),
    CHECK ((pet_spell_data_id IS NULL AND (override_mask & 72057594037927936) = 0) OR (pet_spell_data_id IS NOT NULL AND (override_mask & 72057594037927936) <> 0)),
    CHECK ((trainer_type IS NULL AND (override_mask & 144115188075855872) = 0) OR (trainer_type IS NOT NULL AND (override_mask & 144115188075855872) <> 0)),
    CHECK (trainer_spell_id IS NULL OR (override_mask & 288230376151711744) <> 0),
    CHECK ((trainer_class IS NULL AND (override_mask & 576460752303423488) = 0) OR (trainer_class IS NOT NULL AND (override_mask & 576460752303423488) <> 0)),
    CHECK ((trainer_race IS NULL AND (override_mask & 1152921504606846976) = 0) OR (trainer_race IS NOT NULL AND (override_mask & 1152921504606846976) <> 0)),
    CHECK (gossip_menu_id IS NULL OR (override_mask & 2305843009213693952) <> 0),
    CHECK ((interaction_pause_ms IS NULL AND (override_mask & 4611686018427387904) = 0) OR (interaction_pause_ms IS NOT NULL AND (override_mask & 4611686018427387904) <> 0)),
    CHECK ((corpse_decay_sec IS NULL AND (override_mask_2 & 1) = 0) OR (corpse_decay_sec IS NOT NULL AND (override_mask_2 & 1) <> 0)),
    CHECK (string_id_1 IS NULL OR (override_mask_2 & 2) <> 0),
    CHECK (string_id_2 IS NULL OR (override_mask_2 & 4) <> 0),
    CHECK (equipment_id IS NULL OR (override_mask_2 & 8) <> 0),
    CHECK ((movement_info_id IS NULL AND (override_mask_2 & 16) = 0) OR (movement_info_id IS NOT NULL AND (override_mask_2 & 16) <> 0)),
    CHECK ((vehicle_id IS NULL AND (override_mask_2 & 32) = 0) OR (vehicle_id IS NOT NULL AND (override_mask_2 & 32) <> 0)),
    CHECK ((mount_display_id IS NULL AND (override_mask_2 & 64) = 0) OR (mount_display_id IS NOT NULL AND (override_mask_2 & 64) <> 0)),
    CHECK ((stand_state IS NULL AND (override_mask_2 & 128) = 0) OR (stand_state IS NOT NULL AND (override_mask_2 & 128) <> 0)),
    CHECK ((sheath_state IS NULL AND (override_mask_2 & 256) = 0) OR (sheath_state IS NOT NULL AND (override_mask_2 & 256) <> 0)),
    CHECK ((emote_id IS NULL AND (override_mask_2 & 512) = 0) OR (emote_id IS NOT NULL AND (override_mask_2 & 512) <> 0)),
    CHECK ((move_flags IS NULL AND (override_mask_2 & 1024) = 0) OR (move_flags IS NOT NULL AND (override_mask_2 & 1024) <> 0)),
    CHECK ((pvp_flags IS NULL AND (override_mask_2 & 2048) = 0) OR (pvp_flags IS NOT NULL AND (override_mask_2 & 2048) <> 0)),
    CHECK ((has_addon IS NULL AND (override_mask_2 & 4096) = 0) OR (has_addon IS NOT NULL AND (override_mask_2 & 4096) <> 0))
);
CREATE INDEX ix_creature_template_override__kill_credit_1 ON creature_template_override (kill_credit_1);
CREATE INDEX ix_creature_template_override__kill_credit_2 ON creature_template_override (kill_credit_2);
CREATE INDEX ix_creature_template_override__gossip_menu_id ON creature_template_override (gossip_menu_id);
CREATE INDEX ix_creature_template_override__string_id_1 ON creature_template_override (string_id_1);
CREATE INDEX ix_creature_template_override__string_id_2 ON creature_template_override (string_id_2);
CREATE INDEX ix_creature_template_override__equipment_id ON creature_template_override (equipment_id);

-- Row only for a slot whose (display, probability) is not (0, 0).
-- source: creature_template.DisplayId1..4, DisplayIdProbability1..4
CREATE TABLE creature_model (
    creature_id INTEGER NOT NULL,  -- <- creature_template.Entry
    slot INTEGER NOT NULL CHECK (slot BETWEEN 1 AND 4),
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    display_id INTEGER NOT NULL,  -- <- creature_template.DisplayId1, creature_template.DisplayId2, creature_template.DisplayId3, creature_template.DisplayId4
    probability DOUBLE PRECISION NOT NULL,  -- <- creature_template.DisplayIdProbability1, creature_template.DisplayIdProbability2, creature_template.DisplayIdProbability3, creature_template.DisplayIdProbability4
    PRIMARY KEY (creature_id, slot, expansion_mask),
    FOREIGN KEY (creature_id) REFERENCES creature_template (entry)
);

-- source: HeroicEntry (t) = difficulty 1; DifficultyEntry1..3 (w)
CREATE TABLE creature_difficulty (
    creature_id INTEGER NOT NULL,  -- <- creature_template.Entry
    difficulty INTEGER NOT NULL CHECK (difficulty BETWEEN 1 AND 3),
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    difficulty_entry INTEGER NOT NULL,  -- <- creature_template.HeroicEntry, creature_template.DifficultyEntry1, creature_template.DifficultyEntry2, creature_template.DifficultyEntry3
    PRIMARY KEY (creature_id, difficulty, expansion_mask),
    FOREIGN KEY (creature_id) REFERENCES creature_template (entry),
    FOREIGN KEY (difficulty_entry) REFERENCES creature_template (entry)
);
CREATE INDEX ix_creature_difficulty__difficulty_entry ON creature_difficulty (difficulty_entry);

-- source: creature_template.Resistance*
CREATE TABLE creature_resistance (
    creature_id INTEGER NOT NULL,  -- <- creature_template.Entry
    school INTEGER NOT NULL CHECK (school BETWEEN 1 AND 6),  -- 1 holy .. 6 arcane (SpellSchools)
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    resistance INTEGER NOT NULL,  -- <- creature_template.ResistanceHoly, creature_template.ResistanceFire, creature_template.ResistanceNature, creature_template.ResistanceFrost, creature_template.ResistanceShadow, creature_template.ResistanceArcane
    PRIMARY KEY (creature_id, school, expansion_mask),
    FOREIGN KEY (creature_id) REFERENCES creature_template (entry)
);

-- source: creature_template.QuestItem1..6 (w)
CREATE TABLE creature_quest_item (
    creature_id INTEGER NOT NULL,  -- <- creature_template.Entry
    slot INTEGER NOT NULL CHECK (slot BETWEEN 1 AND 6),
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    item_id INTEGER NOT NULL,  -- <- creature_template.QuestItem1, creature_template.QuestItem2, creature_template.QuestItem3, creature_template.QuestItem4, creature_template.QuestItem5, creature_template.QuestItem6
    PRIMARY KEY (creature_id, slot, expansion_mask),
    FOREIGN KEY (creature_id) REFERENCES creature_template (entry),
    FOREIGN KEY (item_id) REFERENCES item_template (entry)
);
CREATE INDEX ix_creature_quest_item__item_id ON creature_quest_item (item_id);

-- source: creature_template_addon.auras (space-separated list)
CREATE TABLE creature_template_aura (
    creature_id INTEGER NOT NULL,  -- <- creature_template_addon.entry
    spell_id BIGINT NOT NULL,  -- <- creature_template_addon.auras
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    PRIMARY KEY (creature_id, spell_id),
    FOREIGN KEY (creature_id) REFERENCES creature_template (entry),
    FOREIGN KEY (spell_id) REFERENCES spell (id)
);
CREATE INDEX ix_creature_template_aura__spell_id ON creature_template_aura (spell_id);

-- source: creature_immunities
CREATE TABLE creature_immunity (
    creature_id INTEGER NOT NULL,  -- <- creature_immunities.Entry
    set_id BIGINT NOT NULL,  -- <- creature_immunities.SetId
    immunity_type INTEGER NOT NULL,  -- <- creature_immunities.Type
    immunity_value BIGINT NOT NULL,  -- <- creature_immunities.Value
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    PRIMARY KEY (creature_id, set_id, immunity_type, immunity_value),
    FOREIGN KEY (creature_id) REFERENCES creature_template (entry)
);

-- source: creature_template_spells + creature_spell_list rows of CharmedSpellList
-- x creature_spell_list.Id: D4 (spell list AI)
-- x creature_spell_list.Flags: D4 (spell list AI)
-- x creature_spell_list.CombatCondition: D4 (spell list AI)
-- x creature_spell_list.TargetId: D4 (spell list AI)
-- x creature_spell_list.ScriptId: D4 (spell list AI)
-- x creature_spell_list.Availability: D4 (spell list AI)
-- x creature_spell_list.Probability: D4 (spell list AI)
-- x creature_spell_list.InitialMin: D4 (spell list AI)
-- x creature_spell_list.InitialMax: D4 (spell list AI)
-- x creature_spell_list.RepeatMin: D4 (spell list AI)
-- x creature_spell_list.RepeatMax: D4 (spell list AI)
-- x creature_spell_list.Comments: D4 (spell list AI)
CREATE TABLE creature_action_spell (
    creature_id INTEGER NOT NULL,  -- <- creature_template_spells.entry, creature_template.CharmedSpellList
    bar_kind VARCHAR(8) NOT NULL CHECK (bar_kind IN ('template', 'charmed')),  -- D16
    set_id BIGINT NOT NULL,  -- <- creature_template_spells.setId | 0 for charmed
    slot INTEGER NOT NULL,  -- <- creature_template_spells.spell1..spell10 (index), creature_spell_list.Position
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    action_type VARCHAR(8) NOT NULL CHECK (action_type IN ('spell', 'attack')),  -- 'attack' = legacy spell id 2 (COMMAND_ATTACK)
    spell_id BIGINT,  -- <- creature_template_spells.spell1..spell10, creature_spell_list.SpellId
    PRIMARY KEY (creature_id, bar_kind, set_id, slot, expansion_mask),
    FOREIGN KEY (creature_id) REFERENCES creature_template (entry),
    FOREIGN KEY (spell_id) REFERENCES spell (id),
    CHECK ((action_type = 'spell' AND spell_id IS NOT NULL) OR (action_type = 'attack' AND spell_id IS NULL))
);
CREATE INDEX ix_creature_action_spell__spell_id ON creature_action_spell (spell_id);

-- source: creature_onkill_reputation
CREATE TABLE creature_onkill_reputation (
    creature_id INTEGER NOT NULL,  -- <- creature_onkill_reputation.creature_id
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    faction_id_1 INTEGER,  -- <- creature_onkill_reputation.RewOnKillRepFaction1
    max_standing_1 INTEGER NOT NULL,  -- <- creature_onkill_reputation.MaxStanding1
    is_team_award_1 INTEGER NOT NULL CHECK (is_team_award_1 IN (0, 1)),  -- <- creature_onkill_reputation.IsTeamAward1 | 127 -> 1 (R-BOOL)
    value_1 INTEGER NOT NULL,  -- <- creature_onkill_reputation.RewOnKillRepValue1
    faction_id_2 INTEGER,  -- <- creature_onkill_reputation.RewOnKillRepFaction2
    max_standing_2 INTEGER NOT NULL,  -- <- creature_onkill_reputation.MaxStanding2
    is_team_award_2 INTEGER NOT NULL CHECK (is_team_award_2 IN (0, 1)),  -- <- creature_onkill_reputation.IsTeamAward2 | 127 -> 1 (R-BOOL)
    value_2 INTEGER NOT NULL,  -- <- creature_onkill_reputation.RewOnKillRepValue2
    team_dependent INTEGER NOT NULL CHECK (team_dependent IN (0, 1)),  -- <- creature_onkill_reputation.TeamDependent
    PRIMARY KEY (creature_id, expansion_mask),
    FOREIGN KEY (creature_id) REFERENCES creature_template (entry)
);

-- source: creature_template_classlevelstats (CLS; values of cmangos-review/cls/ integrated at stage 3)
CREATE TABLE creature_classlevelstats (
    unit_class INTEGER NOT NULL,  -- <- creature_template_classlevelstats.Class
    level INTEGER NOT NULL,  -- <- creature_template_classlevelstats.Level
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    base_health_exp0 INTEGER NOT NULL,  -- <- creature_template_classlevelstats.BaseHealthExp0
    base_health_exp1 INTEGER NOT NULL,  -- <- creature_template_classlevelstats.BaseHealthExp1
    base_health_exp2 INTEGER NOT NULL,  -- <- creature_template_classlevelstats.BaseHealthExp2
    base_mana INTEGER NOT NULL,  -- <- creature_template_classlevelstats.BaseMana
    base_damage_exp0 DOUBLE PRECISION NOT NULL,  -- <- creature_template_classlevelstats.BaseDamageExp0
    base_damage_exp1 DOUBLE PRECISION NOT NULL,  -- <- creature_template_classlevelstats.BaseDamageExp1
    base_damage_exp2 DOUBLE PRECISION NOT NULL,  -- <- creature_template_classlevelstats.BaseDamageExp2
    base_melee_ap DOUBLE PRECISION NOT NULL,  -- <- creature_template_classlevelstats.BaseMeleeAttackPower
    base_ranged_ap DOUBLE PRECISION NOT NULL,  -- <- creature_template_classlevelstats.BaseRangedAttackPower
    base_armor INTEGER NOT NULL,  -- <- creature_template_classlevelstats.BaseArmor
    strength INTEGER NOT NULL,  -- <- creature_template_classlevelstats.Strength
    agility INTEGER NOT NULL,  -- <- creature_template_classlevelstats.Agility
    stamina INTEGER NOT NULL,  -- <- creature_template_classlevelstats.Stamina
    intellect INTEGER NOT NULL,  -- <- creature_template_classlevelstats.Intellect
    spirit INTEGER NOT NULL,  -- <- creature_template_classlevelstats.Spirit
    PRIMARY KEY (unit_class, level, expansion_mask)
);

-- ARCHIVE (D42), never read by a core: the pre-CLS stats and *OLD columns of creature_template, exact per expansion
-- (identical rows merged). Reference for tools/cls_check.py; the capability of fixed stats is creature_cls_override.
-- source: creature_template (pre-CLS columns and *OLD, D41 / D42)
CREATE TABLE legacy_creature_stats (
    creature_id INTEGER NOT NULL,  -- <- creature_template.Entry
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    min_level_health BIGINT NOT NULL,  -- <- creature_template.MinLevelHealth
    max_level_health BIGINT NOT NULL,  -- <- creature_template.MaxLevelHealth
    min_level_mana BIGINT NOT NULL,  -- <- creature_template.MinLevelMana
    max_level_mana BIGINT NOT NULL,  -- <- creature_template.MaxLevelMana
    min_melee_dmg DOUBLE PRECISION NOT NULL,  -- <- creature_template.MinMeleeDmg
    max_melee_dmg DOUBLE PRECISION NOT NULL,  -- <- creature_template.MaxMeleeDmg
    min_ranged_dmg DOUBLE PRECISION NOT NULL,  -- <- creature_template.MinRangedDmg
    max_ranged_dmg DOUBLE PRECISION NOT NULL,  -- <- creature_template.MaxRangedDmg
    armor BIGINT NOT NULL,  -- <- creature_template.Armor
    melee_attack_power BIGINT NOT NULL,  -- <- creature_template.MeleeAttackPower
    ranged_attack_power INTEGER NOT NULL,  -- <- creature_template.RangedAttackPower
    damage_multiplier_old DOUBLE PRECISION NOT NULL,  -- <- creature_template.DamageMultiplierOLD
    damage_variance_old DOUBLE PRECISION NOT NULL,  -- <- creature_template.DamageVarianceOLD
    PRIMARY KEY (creature_id, expansion_mask),
    FOREIGN KEY (creature_id) REFERENCES creature_template (entry)
);

-- ARCHIVE (D45), never read by a core: the base damage of the CLS table before the 2026 rework (*OLD), exact per
-- expansion; with legacy_creature_stats.damage_*_old it gives back the old damage formula.
-- source: creature_template_classlevelstats (*OLD, D7 / D45)
CREATE TABLE legacy_classlevelstats (
    unit_class INTEGER NOT NULL,  -- <- creature_template_classlevelstats.Class
    level INTEGER NOT NULL,  -- <- creature_template_classlevelstats.Level
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    base_damage_exp0_old DOUBLE PRECISION NOT NULL,  -- <- creature_template_classlevelstats.BaseDamageExp0OLD
    base_damage_exp1_old DOUBLE PRECISION NOT NULL,  -- <- creature_template_classlevelstats.BaseDamageExp1OLD
    base_damage_exp2_old DOUBLE PRECISION NOT NULL,  -- <- creature_template_classlevelstats.BaseDamageExp2OLD
    PRIMARY KEY (unit_class, level, expansion_mask)
);

-- Explicit corrections of the CLS result (D42): final stats without auras; NULL = the value CLS computes.
-- At first only the creatures whose source selects the pre-CLS fallback (R-CLS-FALLBACK-KEPT, D44); corrections
-- after verification (tools/cls_check.py). Semantics and projection to the old cores (their fallback: negative
-- multiplier + fixed columns): tools/cls.py.
CREATE TABLE creature_cls_override (
    creature_id INTEGER NOT NULL,
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    health_min BIGINT CHECK (health_min >= 0),  -- max health at min_level (old format: linear between the two ends)
    health_max BIGINT CHECK (health_max >= 0),  -- max health at max_level
    mana_min BIGINT CHECK (mana_min >= 0),  -- max mana at min_level
    mana_max BIGINT CHECK (mana_max >= 0),  -- max mana at max_level
    armor BIGINT CHECK (armor >= 0),  -- armor, every level
    melee_damage_min DOUBLE PRECISION,  -- main hand min damage per hit, every level
    melee_damage_max DOUBLE PRECISION,  -- main hand max damage per hit, every level
    ranged_damage_min DOUBLE PRECISION,  -- ranged min damage per hit, every level
    ranged_damage_max DOUBLE PRECISION,  -- ranged max damage per hit, every level
    melee_attack_power BIGINT,  -- melee attack power (UNIT_FIELD_ATTACK_POWER), every level
    ranged_attack_power BIGINT,  -- ranged attack power (UNIT_FIELD_RANGED_ATTACK_POWER), every level
    PRIMARY KEY (creature_id, expansion_mask),
    FOREIGN KEY (creature_id) REFERENCES creature_template (entry),
    CHECK (health_min IS NOT NULL OR health_max IS NOT NULL OR mana_min IS NOT NULL OR mana_max IS NOT NULL OR armor IS NOT NULL OR melee_damage_min IS NOT NULL OR melee_damage_max IS NOT NULL OR ranged_damage_min IS NOT NULL OR ranged_damage_max IS NOT NULL OR melee_attack_power IS NOT NULL OR ranged_attack_power IS NOT NULL)
);

-- Content-addressed: one row per distinct item triplet, no expansion_mask (the referencing rows carry it).
-- A raw row (2.4.3 creature_equip_template_raw, deprecated format still read by the core: display id, packed item
-- info and inventory slot per hand) has its item ids NULL and its raw_* columns filled (D34).
-- Uniqueness of the triplet is guaranteed by the generator and the auditor: a SQL UNIQUE would not see
-- duplicates with NULL slots (B5). Legacy ids in meta_id_remap.
-- source: creature_equip_template (v/t/w) + creature_equip_template_raw (t), content-addressed
-- x creature_equip_template.entry: -> creature_equipment.id (canonical key, meta_id_remap)
-- x creature_equip_template_raw.entry: -> creature_equipment.id (canonical key, meta_id_remap)
CREATE TABLE creature_equipment (
    id INTEGER NOT NULL,
    main_hand_item_id INTEGER,  -- <- creature_equip_template.equipentry1
    off_hand_item_id INTEGER,  -- <- creature_equip_template.equipentry2
    ranged_item_id INTEGER,  -- <- creature_equip_template.equipentry3
    raw_display_id_1 INTEGER,  -- <- creature_equip_template_raw.equipmodel1
    raw_display_id_2 INTEGER,  -- <- creature_equip_template_raw.equipmodel2
    raw_display_id_3 INTEGER,  -- <- creature_equip_template_raw.equipmodel3
    raw_info_1 BIGINT,  -- <- creature_equip_template_raw.equipinfo1
    raw_info_2 BIGINT,  -- <- creature_equip_template_raw.equipinfo2
    raw_info_3 BIGINT,  -- <- creature_equip_template_raw.equipinfo3
    raw_slot_1 INTEGER,  -- <- creature_equip_template_raw.equipslot1
    raw_slot_2 INTEGER,  -- <- creature_equip_template_raw.equipslot2
    raw_slot_3 INTEGER,  -- <- creature_equip_template_raw.equipslot3
    PRIMARY KEY (id),
    FOREIGN KEY (main_hand_item_id) REFERENCES item_template (entry),
    FOREIGN KEY (off_hand_item_id) REFERENCES item_template (entry),
    FOREIGN KEY (ranged_item_id) REFERENCES item_template (entry)
);
CREATE INDEX ix_creature_equipment__main_hand_item_id ON creature_equipment (main_hand_item_id);
CREATE INDEX ix_creature_equipment__off_hand_item_id ON creature_equipment (off_hand_item_id);
CREATE INDEX ix_creature_equipment__ranged_item_id ON creature_equipment (ranged_item_id);

-- source: creature_model_info
CREATE TABLE creature_model_info (
    display_id INTEGER NOT NULL,  -- <- creature_model_info.modelid
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    bounding_radius DOUBLE PRECISION NOT NULL,  -- <- creature_model_info.bounding_radius
    combat_reach DOUBLE PRECISION NOT NULL,  -- <- creature_model_info.combat_reach
    speed_walk DOUBLE PRECISION NOT NULL,  -- <- creature_model_info.SpeedWalk
    speed_run DOUBLE PRECISION NOT NULL,  -- <- creature_model_info.SpeedRun
    gender INTEGER NOT NULL,  -- <- creature_model_info.gender
    other_gender_display_id INTEGER NOT NULL,  -- <- creature_model_info.modelid_other_gender
    alternative_display_id INTEGER NOT NULL,  -- <- creature_model_info.modelid_alternative
    PRIMARY KEY (display_id, expansion_mask)
);

-- source: creature_model_race
CREATE TABLE creature_model_race (
    display_id INTEGER NOT NULL,  -- <- creature_model_race.modelid
    race_mask BIGINT NOT NULL,  -- <- creature_model_race.racemask | semantic flags: bit = race id - 1, absent races dropped (D31 Q8); key column
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    creature_id INTEGER,  -- <- creature_model_race.creature_entry
    racial_display_id INTEGER NOT NULL,  -- <- creature_model_race.modelid_racial
    PRIMARY KEY (display_id, race_mask, expansion_mask),
    FOREIGN KEY (creature_id) REFERENCES creature_template (entry)
);
CREATE INDEX ix_creature_model_race__creature_id ON creature_model_race (creature_id);

-- source: pet_autocast_spell_list
-- x pet_autocast_spell_list.CombatCondition: constant -1 (no condition); combat_condition dropped (D4)
CREATE TABLE pet_autocast_spell (
    creature_id INTEGER NOT NULL,  -- <- pet_autocast_spell_list.CreatureEntry
    spell_id BIGINT NOT NULL,  -- <- pet_autocast_spell_list.SpellId
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    target_id INTEGER NOT NULL,  -- <- pet_autocast_spell_list.TargetId
    comment TEXT,  -- <- pet_autocast_spell_list.Comments
    PRIMARY KEY (creature_id, spell_id, expansion_mask),
    FOREIGN KEY (creature_id) REFERENCES creature_template (entry),
    FOREIGN KEY (spell_id) REFERENCES spell (id)
);
CREATE INDEX ix_pet_autocast_spell__spell_id ON pet_autocast_spell (spell_id);

-- =====================================================================================
-- 3. Gameobjects (templates)
-- =====================================================================================

-- source: gameobject_template
-- x gameobject_template.ScriptName: D4
-- x gameobject_template.data0: -> promoted columns or gameobject_template_data (D14)
-- x gameobject_template.data1: -> promoted columns or gameobject_template_data (D14)
-- x gameobject_template.data2: -> promoted columns or gameobject_template_data (D14)
-- x gameobject_template.data3: -> promoted columns or gameobject_template_data (D14)
-- x gameobject_template.data4: -> promoted columns or gameobject_template_data (D14)
-- x gameobject_template.data5: -> promoted columns or gameobject_template_data (D14)
-- x gameobject_template.data6: -> promoted columns or gameobject_template_data (D14)
-- x gameobject_template.data7: -> promoted columns or gameobject_template_data (D14)
-- x gameobject_template.data8: -> promoted columns or gameobject_template_data (D14)
-- x gameobject_template.data9: -> promoted columns or gameobject_template_data (D14)
-- x gameobject_template.data10: -> promoted columns or gameobject_template_data (D14)
-- x gameobject_template.data11: -> promoted columns or gameobject_template_data (D14)
-- x gameobject_template.data12: -> promoted columns or gameobject_template_data (D14)
-- x gameobject_template.data13: -> promoted columns or gameobject_template_data (D14)
-- x gameobject_template.data14: -> promoted columns or gameobject_template_data (D14)
-- x gameobject_template.data15: -> promoted columns or gameobject_template_data (D14)
-- x gameobject_template.data16: -> promoted columns or gameobject_template_data (D14)
-- x gameobject_template.data17: -> promoted columns or gameobject_template_data (D14)
-- x gameobject_template.data18: -> promoted columns or gameobject_template_data (D14)
-- x gameobject_template.data19: -> promoted columns or gameobject_template_data (D14)
-- x gameobject_template.data20: -> promoted columns or gameobject_template_data (D14)
-- x gameobject_template.data21: -> promoted columns or gameobject_template_data (D14)
-- x gameobject_template.data22: -> promoted columns or gameobject_template_data (D14)
-- x gameobject_template.data23: -> promoted columns or gameobject_template_data (D14)
-- x gameobject_template.questItem1: -> gameobject_template_quest_item
-- x gameobject_template.questItem2: -> gameobject_template_quest_item
-- x gameobject_template.questItem3: -> gameobject_template_quest_item
-- x gameobject_template.questItem4: -> gameobject_template_quest_item
-- x gameobject_template.questItem5: -> gameobject_template_quest_item
-- x gameobject_template.questItem6: -> gameobject_template_quest_item
CREATE TABLE gameobject_template (
    entry INTEGER NOT NULL,  -- <- gameobject_template.entry
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    go_type INTEGER NOT NULL CHECK (go_type BETWEEN 0 AND 63),  -- <- gameobject_template.type
    display_id INTEGER NOT NULL,  -- <- gameobject_template.displayId
    name TEXT NOT NULL,  -- <- gameobject_template.name
    icon_name TEXT,  -- <- gameobject_template.IconName
    opening_text TEXT,  -- <- gameobject_template.OpeningText
    closing_text TEXT,  -- <- gameobject_template.ClosingText
    faction INTEGER NOT NULL,  -- <- gameobject_template.faction
    go_flags BIGINT NOT NULL,  -- <- gameobject_template.flags | semantic flags
    go_extra_flags BIGINT NOT NULL,  -- <- gameobject_template.ExtraFlags | semantic flags
    size DOUBLE PRECISION NOT NULL,  -- <- gameobject_template.size
    min_money_loot INTEGER NOT NULL,  -- <- gameobject_template.mingold
    max_money_loot INTEGER NOT NULL,  -- <- gameobject_template.maxgold
    lock_id INTEGER,  -- <- gameobject_template.data0..23 (lockId) | Lock.dbc (D14 promoted field)
    loot_id INTEGER,  -- <- gameobject_template.data0..23 (lootId) | loot_type 'gameobject' (D14)
    linked_trap_id INTEGER,  -- <- gameobject_template.data0..23 (linkedTrapId)
    page_text_id INTEGER,  -- <- gameobject_template.data0..23 (pageId)
    gossip_menu_id INTEGER,  -- <- gameobject_template.data0..23 (gossipID)
    custom_data_1 BIGINT NOT NULL,  -- <- gameobject_template.CustomData1 | server-only, not sent
    string_id BIGINT,  -- <- gameobject_template.StringId
    auto_close_ms DOUBLE PRECISION,  -- <- gameobject_template.data0..23 (autoCloseTime) | ms, exact: 1.12 / 2.4.3 store 1/65536 s, raw * 1000 / 65536 is a binary fraction (R-AUTOCLOSE); NULL = 0
    PRIMARY KEY (entry),
    FOREIGN KEY (linked_trap_id) REFERENCES gameobject_template (entry),
    FOREIGN KEY (page_text_id) REFERENCES page_text (id),
    FOREIGN KEY (gossip_menu_id) REFERENCES gossip_menu (id),
    FOREIGN KEY (string_id) REFERENCES string_id (id)
);
CREATE INDEX ix_gameobject_template__linked_trap_id ON gameobject_template (linked_trap_id);
CREATE INDEX ix_gameobject_template__page_text_id ON gameobject_template (page_text_id);
CREATE INDEX ix_gameobject_template__gossip_menu_id ON gameobject_template (gossip_menu_id);
CREATE INDEX ix_gameobject_template__string_id ON gameobject_template (string_id);

-- Pattern A override of gameobject_template: one row per (key, expansion subset) whose values differ from the base row.
-- A column is overridden iff its bit is set in the override mask (NULL is then a real value).
-- source: generated from gameobject_template (Pattern A, D19)
CREATE TABLE gameobject_template_override (
    entry INTEGER NOT NULL,
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansions this override applies to
    override_mask BIGINT NOT NULL CHECK (override_mask >= 0),  -- bit k set = the column of (mask_word 1, bit_index k) overridden (meta_override_column)
    go_type INTEGER CHECK (go_type BETWEEN 0 AND 63),
    display_id INTEGER,
    name TEXT,
    icon_name TEXT,
    opening_text TEXT,
    closing_text TEXT,
    faction INTEGER,
    go_flags BIGINT,
    go_extra_flags BIGINT,
    size DOUBLE PRECISION,
    min_money_loot INTEGER,
    max_money_loot INTEGER,
    lock_id INTEGER,
    loot_id INTEGER,
    linked_trap_id INTEGER,
    page_text_id INTEGER,
    gossip_menu_id INTEGER,
    custom_data_1 BIGINT,
    string_id BIGINT,
    auto_close_ms DOUBLE PRECISION,
    PRIMARY KEY (entry, expansion_mask),
    FOREIGN KEY (linked_trap_id) REFERENCES gameobject_template (entry),
    FOREIGN KEY (page_text_id) REFERENCES page_text (id),
    FOREIGN KEY (gossip_menu_id) REFERENCES gossip_menu (id),
    FOREIGN KEY (string_id) REFERENCES string_id (id),
    FOREIGN KEY (entry) REFERENCES gameobject_template (entry),
    CHECK (override_mask > 0),
    CHECK ((go_type IS NULL AND (override_mask & 1) = 0) OR (go_type IS NOT NULL AND (override_mask & 1) <> 0)),
    CHECK ((display_id IS NULL AND (override_mask & 2) = 0) OR (display_id IS NOT NULL AND (override_mask & 2) <> 0)),
    CHECK ((name IS NULL AND (override_mask & 4) = 0) OR (name IS NOT NULL AND (override_mask & 4) <> 0)),
    CHECK (icon_name IS NULL OR (override_mask & 8) <> 0),
    CHECK (opening_text IS NULL OR (override_mask & 16) <> 0),
    CHECK (closing_text IS NULL OR (override_mask & 32) <> 0),
    CHECK ((faction IS NULL AND (override_mask & 64) = 0) OR (faction IS NOT NULL AND (override_mask & 64) <> 0)),
    CHECK ((go_flags IS NULL AND (override_mask & 128) = 0) OR (go_flags IS NOT NULL AND (override_mask & 128) <> 0)),
    CHECK ((go_extra_flags IS NULL AND (override_mask & 256) = 0) OR (go_extra_flags IS NOT NULL AND (override_mask & 256) <> 0)),
    CHECK ((size IS NULL AND (override_mask & 512) = 0) OR (size IS NOT NULL AND (override_mask & 512) <> 0)),
    CHECK ((min_money_loot IS NULL AND (override_mask & 1024) = 0) OR (min_money_loot IS NOT NULL AND (override_mask & 1024) <> 0)),
    CHECK ((max_money_loot IS NULL AND (override_mask & 2048) = 0) OR (max_money_loot IS NOT NULL AND (override_mask & 2048) <> 0)),
    CHECK (lock_id IS NULL OR (override_mask & 4096) <> 0),
    CHECK (loot_id IS NULL OR (override_mask & 8192) <> 0),
    CHECK (linked_trap_id IS NULL OR (override_mask & 16384) <> 0),
    CHECK (page_text_id IS NULL OR (override_mask & 32768) <> 0),
    CHECK (gossip_menu_id IS NULL OR (override_mask & 65536) <> 0),
    CHECK ((custom_data_1 IS NULL AND (override_mask & 131072) = 0) OR (custom_data_1 IS NOT NULL AND (override_mask & 131072) <> 0)),
    CHECK (string_id IS NULL OR (override_mask & 262144) <> 0),
    CHECK (auto_close_ms IS NULL OR (override_mask & 524288) <> 0)
);
CREATE INDEX ix_gameobject_template_override__linked_trap_id ON gameobject_template_override (linked_trap_id);
CREATE INDEX ix_gameobject_template_override__page_text_id ON gameobject_template_override (page_text_id);
CREATE INDEX ix_gameobject_template_override__gossip_menu_id ON gameobject_template_override (gossip_menu_id);
CREATE INDEX ix_gameobject_template_override__string_id ON gameobject_template_override (string_id);

-- Non-zero data fields that are not promoted to a gameobject_template column (D14); meaning in meta_go_type_field.
-- source: gameobject_template.data0..23
CREATE TABLE gameobject_template_data (
    gameobject_id INTEGER NOT NULL,  -- <- gameobject_template.entry
    data_index INTEGER NOT NULL CHECK (data_index BETWEEN 0 AND 23),
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    value BIGINT NOT NULL,  -- <- gameobject_template.data0, gameobject_template.data1, gameobject_template.data2, gameobject_template.data3, gameobject_template.data4, gameobject_template.data5, gameobject_template.data6, gameobject_template.data7, gameobject_template.data8, gameobject_template.data9, gameobject_template.data10, gameobject_template.data11, gameobject_template.data12, gameobject_template.data13, gameobject_template.data14, gameobject_template.data15, gameobject_template.data16, gameobject_template.data17, gameobject_template.data18, gameobject_template.data19, gameobject_template.data20, gameobject_template.data21, gameobject_template.data22, gameobject_template.data23 | autoCloseTime in ms (R-AUTOCLOSE)
    PRIMARY KEY (gameobject_id, data_index, expansion_mask),
    FOREIGN KEY (gameobject_id) REFERENCES gameobject_template (entry)
);

-- source: gameobject_template.questItem1..6 (w)
CREATE TABLE gameobject_template_quest_item (
    gameobject_id INTEGER NOT NULL,  -- <- gameobject_template.entry
    slot INTEGER NOT NULL CHECK (slot BETWEEN 1 AND 6),
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    item_id INTEGER NOT NULL,  -- <- gameobject_template.questItem1, gameobject_template.questItem2, gameobject_template.questItem3, gameobject_template.questItem4, gameobject_template.questItem5, gameobject_template.questItem6
    PRIMARY KEY (gameobject_id, slot, expansion_mask),
    FOREIGN KEY (gameobject_id) REFERENCES gameobject_template (entry),
    FOREIGN KEY (item_id) REFERENCES item_template (entry)
);
CREATE INDEX ix_gameobject_template_quest_item__item_id ON gameobject_template_quest_item (item_id);

-- source: gameobject_template_addon
CREATE TABLE gameobject_template_artkit (
    gameobject_id INTEGER NOT NULL,  -- <- gameobject_template_addon.Entry
    slot INTEGER NOT NULL CHECK (slot BETWEEN 0 AND 3),
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    artkit_id INTEGER NOT NULL,  -- <- gameobject_template_addon.Artkit0, gameobject_template_addon.Artkit1, gameobject_template_addon.Artkit2, gameobject_template_addon.Artkit3
    PRIMARY KEY (gameobject_id, slot, expansion_mask),
    FOREIGN KEY (gameobject_id) REFERENCES gameobject_template (entry)
);

-- =====================================================================================
-- 4. Spawns and spawn groups
-- =====================================================================================

-- Pattern A. A guid reused for another spawn in another expansion is an override, not a remap (exact per expansion).
-- source: creature
-- x creature.spawndist: D4 mouvement
-- x creature.MovementType: D4 mouvement
CREATE TABLE creature (
    guid BIGINT NOT NULL,  -- <- creature.guid
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    creature_id INTEGER,  -- <- creature.id | NULL = entry from creature_spawn_entry / spawn group (legacy 0)
    map_id INTEGER NOT NULL,  -- <- creature.map
    spawn_mask INTEGER NOT NULL,  -- <- creature.spawnMask
    phase_mask INTEGER NOT NULL,  -- <- creature.phaseMask
    pos_x DOUBLE PRECISION NOT NULL,  -- <- creature.position_x
    pos_y DOUBLE PRECISION NOT NULL,  -- <- creature.position_y
    pos_z DOUBLE PRECISION NOT NULL,  -- <- creature.position_z
    orientation DOUBLE PRECISION NOT NULL,  -- <- creature.orientation
    respawn_min_sec BIGINT NOT NULL,  -- <- creature.spawntimesecsmin
    respawn_max_sec BIGINT NOT NULL,  -- <- creature.spawntimesecsmax
    PRIMARY KEY (guid),
    FOREIGN KEY (creature_id) REFERENCES creature_template (entry)
);
CREATE INDEX ix_creature__creature_id ON creature (creature_id);

-- Pattern A override of creature: one row per (key, expansion subset) whose values differ from the base row.
-- A column is overridden iff its bit is set in the override mask (NULL is then a real value).
-- source: generated from creature (Pattern A, D19)
CREATE TABLE creature_override (
    guid BIGINT NOT NULL,
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansions this override applies to
    override_mask BIGINT NOT NULL CHECK (override_mask >= 0),  -- bit k set = the column of (mask_word 1, bit_index k) overridden (meta_override_column)
    creature_id INTEGER,
    map_id INTEGER,
    spawn_mask INTEGER,
    phase_mask INTEGER,
    pos_x DOUBLE PRECISION,
    pos_y DOUBLE PRECISION,
    pos_z DOUBLE PRECISION,
    orientation DOUBLE PRECISION,
    respawn_min_sec BIGINT,
    respawn_max_sec BIGINT,
    PRIMARY KEY (guid, expansion_mask),
    FOREIGN KEY (creature_id) REFERENCES creature_template (entry),
    FOREIGN KEY (guid) REFERENCES creature (guid),
    CHECK (override_mask > 0),
    CHECK (creature_id IS NULL OR (override_mask & 1) <> 0),
    CHECK ((map_id IS NULL AND (override_mask & 2) = 0) OR (map_id IS NOT NULL AND (override_mask & 2) <> 0)),
    CHECK ((spawn_mask IS NULL AND (override_mask & 4) = 0) OR (spawn_mask IS NOT NULL AND (override_mask & 4) <> 0)),
    CHECK ((phase_mask IS NULL AND (override_mask & 8) = 0) OR (phase_mask IS NOT NULL AND (override_mask & 8) <> 0)),
    CHECK ((pos_x IS NULL AND (override_mask & 16) = 0) OR (pos_x IS NOT NULL AND (override_mask & 16) <> 0)),
    CHECK ((pos_y IS NULL AND (override_mask & 32) = 0) OR (pos_y IS NOT NULL AND (override_mask & 32) <> 0)),
    CHECK ((pos_z IS NULL AND (override_mask & 64) = 0) OR (pos_z IS NOT NULL AND (override_mask & 64) <> 0)),
    CHECK ((orientation IS NULL AND (override_mask & 128) = 0) OR (orientation IS NOT NULL AND (override_mask & 128) <> 0)),
    CHECK ((respawn_min_sec IS NULL AND (override_mask & 256) = 0) OR (respawn_min_sec IS NOT NULL AND (override_mask & 256) <> 0)),
    CHECK ((respawn_max_sec IS NULL AND (override_mask & 512) = 0) OR (respawn_max_sec IS NOT NULL AND (override_mask & 512) <> 0))
);
CREATE INDEX ix_creature_override__creature_id ON creature_override (creature_id);

-- source: creature_spawn_entry
CREATE TABLE creature_spawn_entry (
    guid BIGINT NOT NULL,  -- <- creature_spawn_entry.guid
    creature_id INTEGER NOT NULL,  -- <- creature_spawn_entry.entry
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    PRIMARY KEY (guid, creature_id),
    FOREIGN KEY (guid) REFERENCES creature (guid),
    FOREIGN KEY (creature_id) REFERENCES creature_template (entry)
);
CREATE INDEX ix_creature_spawn_entry__creature_id ON creature_spawn_entry (creature_id);

-- source: creature_conditional_spawn (w)
CREATE TABLE creature_conditional_spawn (
    guid BIGINT NOT NULL,  -- <- creature_conditional_spawn.Guid
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    alliance_creature_id INTEGER,  -- <- creature_conditional_spawn.EntryAlliance
    horde_creature_id INTEGER,  -- <- creature_conditional_spawn.EntryHorde
    comment TEXT,  -- <- creature_conditional_spawn.Comments
    PRIMARY KEY (guid, expansion_mask),
    FOREIGN KEY (guid) REFERENCES creature (guid),
    FOREIGN KEY (alliance_creature_id) REFERENCES creature_template (entry),
    FOREIGN KEY (horde_creature_id) REFERENCES creature_template (entry)
);
CREATE INDEX ix_creature_conditional_spawn__alliance_creature_id ON creature_conditional_spawn (alliance_creature_id);
CREATE INDEX ix_creature_conditional_spawn__horde_creature_id ON creature_conditional_spawn (horde_creature_id);

-- A row (even all zero) overrides the template addon: existence is meaningful, kept as is.
-- source: creature_addon
-- x creature_addon.auras: -> creature_spawn_aura
CREATE TABLE creature_spawn_addon (
    guid BIGINT NOT NULL,  -- <- creature_addon.guid
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    mount_display_id INTEGER NOT NULL,  -- <- creature_addon.mount
    stand_state INTEGER NOT NULL,  -- <- creature_addon.stand_state
    sheath_state INTEGER NOT NULL,  -- <- creature_addon.sheath_state
    emote_id BIGINT NOT NULL,  -- <- creature_addon.emote
    move_flags BIGINT NOT NULL,  -- <- creature_addon.moveflags | semantic flags: levitate only (D31 Q3)
    pvp_flags BIGINT NOT NULL,  -- <- creature_addon.pvp_flags | semantic flags (w only; exact: 0 in v/t, D31 Q1)
    PRIMARY KEY (guid, expansion_mask),
    FOREIGN KEY (guid) REFERENCES creature (guid)
);

-- source: creature_addon.auras
CREATE TABLE creature_spawn_aura (
    guid BIGINT NOT NULL,  -- <- creature_addon.guid
    spell_id BIGINT NOT NULL,  -- <- creature_addon.auras
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    PRIMARY KEY (guid, spell_id),
    FOREIGN KEY (guid) REFERENCES creature (guid),
    FOREIGN KEY (spell_id) REFERENCES spell (id)
);
CREATE INDEX ix_creature_spawn_aura__spell_id ON creature_spawn_aura (spell_id);

-- source: creature_spawn_data_template
CREATE TABLE creature_spawn_template (
    id BIGINT NOT NULL,  -- <- creature_spawn_data_template.Entry
    PRIMARY KEY (id)
);

-- source: creature_spawn_data_template
-- x creature_spawn_data_template.RelayId: D4 (dbscripts_on_relay)
CREATE TABLE creature_spawn_template_version (
    creature_spawn_template_id BIGINT NOT NULL,  -- <- creature_spawn_data_template.Entry
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    npc_flags BIGINT,  -- <- creature_spawn_data_template.NpcFlags | NULL = inherit (legacy -1); semantic flags
    unit_flags BIGINT,  -- <- creature_spawn_data_template.UnitFlags | NULL = inherit (legacy -1); semantic flags (keeps pvp, sem 36)
    faction BIGINT,  -- <- creature_spawn_data_template.Faction | NULL = inherit (legacy 0)
    display_id INTEGER,  -- <- creature_spawn_data_template.ModelId | NULL = inherit (legacy 0)
    equipment_mode VARCHAR(8) NOT NULL CHECK (equipment_mode IN ('inherit', 'none', 'set')),  -- <- creature_spawn_data_template.EquipmentId | -1 / 0 / id (B2.8)
    equipment_id INTEGER,  -- <- creature_spawn_data_template.EquipmentId
    cur_health BIGINT NOT NULL,  -- <- creature_spawn_data_template.CurHealth
    cur_mana BIGINT NOT NULL,  -- <- creature_spawn_data_template.CurMana
    spawn_flags BIGINT NOT NULL,  -- <- creature_spawn_data_template.SpawnFlags | semantic flags
    string_id BIGINT,  -- <- creature_spawn_data_template.StringId
    name TEXT,  -- <- creature_spawn_data_template.Name
    PRIMARY KEY (creature_spawn_template_id, expansion_mask),
    FOREIGN KEY (creature_spawn_template_id) REFERENCES creature_spawn_template (id),
    FOREIGN KEY (equipment_id) REFERENCES creature_equipment (id),
    FOREIGN KEY (string_id) REFERENCES string_id (id),
    CHECK ((equipment_mode = 'set') = (equipment_id IS NOT NULL))
);
CREATE INDEX ix_creature_spawn_template_version__equipment_id ON creature_spawn_template_version (equipment_id);
CREATE INDEX ix_creature_spawn_template_version__string_id ON creature_spawn_template_version (string_id);

-- source: creature_spawn_data
CREATE TABLE creature_spawn_data (
    guid BIGINT NOT NULL,  -- <- creature_spawn_data.Guid
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    creature_spawn_template_id BIGINT NOT NULL,  -- <- creature_spawn_data.Id
    PRIMARY KEY (guid, expansion_mask),
    FOREIGN KEY (guid) REFERENCES creature (guid),
    FOREIGN KEY (creature_spawn_template_id) REFERENCES creature_spawn_template (id)
);
CREATE INDEX ix_creature_spawn_data__creature_spawn_template_id ON creature_spawn_data (creature_spawn_template_id);

-- source: npc_gossip
CREATE TABLE creature_spawn_gossip (
    guid BIGINT NOT NULL,  -- <- npc_gossip.npc_guid
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    npc_text_id INTEGER NOT NULL,  -- <- npc_gossip.textid
    PRIMARY KEY (guid, expansion_mask),
    FOREIGN KEY (guid) REFERENCES creature (guid),
    FOREIGN KEY (npc_text_id) REFERENCES npc_text (id)
);
CREATE INDEX ix_creature_spawn_gossip__npc_text_id ON creature_spawn_gossip (npc_text_id);

-- source: creature_battleground
CREATE TABLE creature_battleground (
    guid BIGINT NOT NULL,  -- <- creature_battleground.guid
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    event_1 INTEGER NOT NULL,  -- <- creature_battleground.event1
    event_2 INTEGER NOT NULL,  -- <- creature_battleground.event2
    PRIMARY KEY (guid, expansion_mask),
    FOREIGN KEY (guid) REFERENCES creature (guid)
);

-- source: gameobject
CREATE TABLE gameobject (
    guid BIGINT NOT NULL,  -- <- gameobject.guid
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    gameobject_id INTEGER,  -- <- gameobject.id | NULL = entry from gameobject_spawn_entry (legacy 0)
    map_id INTEGER NOT NULL,  -- <- gameobject.map
    spawn_mask INTEGER NOT NULL,  -- <- gameobject.spawnMask
    phase_mask INTEGER NOT NULL,  -- <- gameobject.phaseMask
    pos_x DOUBLE PRECISION NOT NULL,  -- <- gameobject.position_x
    pos_y DOUBLE PRECISION NOT NULL,  -- <- gameobject.position_y
    pos_z DOUBLE PRECISION NOT NULL,  -- <- gameobject.position_z
    orientation DOUBLE PRECISION NOT NULL,  -- <- gameobject.orientation
    rotation_0 DOUBLE PRECISION NOT NULL,  -- <- gameobject.rotation0
    rotation_1 DOUBLE PRECISION NOT NULL,  -- <- gameobject.rotation1
    rotation_2 DOUBLE PRECISION NOT NULL,  -- <- gameobject.rotation2
    rotation_3 DOUBLE PRECISION NOT NULL,  -- <- gameobject.rotation3 | quaternion, sign canonical (R-QUAT, D20)
    respawn_min_sec INTEGER NOT NULL,  -- <- gameobject.spawntimesecsmin
    respawn_max_sec INTEGER NOT NULL,  -- <- gameobject.spawntimesecsmax
    PRIMARY KEY (guid),
    FOREIGN KEY (gameobject_id) REFERENCES gameobject_template (entry)
);
CREATE INDEX ix_gameobject__gameobject_id ON gameobject (gameobject_id);

-- Pattern A override of gameobject: one row per (key, expansion subset) whose values differ from the base row.
-- A column is overridden iff its bit is set in the override mask (NULL is then a real value).
-- source: generated from gameobject (Pattern A, D19)
CREATE TABLE gameobject_override (
    guid BIGINT NOT NULL,
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansions this override applies to
    override_mask BIGINT NOT NULL CHECK (override_mask >= 0),  -- bit k set = the column of (mask_word 1, bit_index k) overridden (meta_override_column)
    gameobject_id INTEGER,
    map_id INTEGER,
    spawn_mask INTEGER,
    phase_mask INTEGER,
    pos_x DOUBLE PRECISION,
    pos_y DOUBLE PRECISION,
    pos_z DOUBLE PRECISION,
    orientation DOUBLE PRECISION,
    rotation_0 DOUBLE PRECISION,
    rotation_1 DOUBLE PRECISION,
    rotation_2 DOUBLE PRECISION,
    rotation_3 DOUBLE PRECISION,
    respawn_min_sec INTEGER,
    respawn_max_sec INTEGER,
    PRIMARY KEY (guid, expansion_mask),
    FOREIGN KEY (gameobject_id) REFERENCES gameobject_template (entry),
    FOREIGN KEY (guid) REFERENCES gameobject (guid),
    CHECK (override_mask > 0),
    CHECK (gameobject_id IS NULL OR (override_mask & 1) <> 0),
    CHECK ((map_id IS NULL AND (override_mask & 2) = 0) OR (map_id IS NOT NULL AND (override_mask & 2) <> 0)),
    CHECK ((spawn_mask IS NULL AND (override_mask & 4) = 0) OR (spawn_mask IS NOT NULL AND (override_mask & 4) <> 0)),
    CHECK ((phase_mask IS NULL AND (override_mask & 8) = 0) OR (phase_mask IS NOT NULL AND (override_mask & 8) <> 0)),
    CHECK ((pos_x IS NULL AND (override_mask & 16) = 0) OR (pos_x IS NOT NULL AND (override_mask & 16) <> 0)),
    CHECK ((pos_y IS NULL AND (override_mask & 32) = 0) OR (pos_y IS NOT NULL AND (override_mask & 32) <> 0)),
    CHECK ((pos_z IS NULL AND (override_mask & 64) = 0) OR (pos_z IS NOT NULL AND (override_mask & 64) <> 0)),
    CHECK ((orientation IS NULL AND (override_mask & 128) = 0) OR (orientation IS NOT NULL AND (override_mask & 128) <> 0)),
    CHECK ((rotation_0 IS NULL AND (override_mask & 256) = 0) OR (rotation_0 IS NOT NULL AND (override_mask & 256) <> 0)),
    CHECK ((rotation_1 IS NULL AND (override_mask & 512) = 0) OR (rotation_1 IS NOT NULL AND (override_mask & 512) <> 0)),
    CHECK ((rotation_2 IS NULL AND (override_mask & 1024) = 0) OR (rotation_2 IS NOT NULL AND (override_mask & 1024) <> 0)),
    CHECK ((rotation_3 IS NULL AND (override_mask & 2048) = 0) OR (rotation_3 IS NOT NULL AND (override_mask & 2048) <> 0)),
    CHECK ((respawn_min_sec IS NULL AND (override_mask & 4096) = 0) OR (respawn_min_sec IS NOT NULL AND (override_mask & 4096) <> 0)),
    CHECK ((respawn_max_sec IS NULL AND (override_mask & 8192) = 0) OR (respawn_max_sec IS NOT NULL AND (override_mask & 8192) <> 0))
);
CREATE INDEX ix_gameobject_override__gameobject_id ON gameobject_override (gameobject_id);

-- source: gameobject_spawn_entry
CREATE TABLE gameobject_spawn_entry (
    guid BIGINT NOT NULL,  -- <- gameobject_spawn_entry.guid
    gameobject_id INTEGER NOT NULL,  -- <- gameobject_spawn_entry.entry
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    PRIMARY KEY (guid, gameobject_id),
    FOREIGN KEY (guid) REFERENCES gameobject (guid),
    FOREIGN KEY (gameobject_id) REFERENCES gameobject_template (entry)
);
CREATE INDEX ix_gameobject_spawn_entry__gameobject_id ON gameobject_spawn_entry (gameobject_id);

-- source: gameobject_addon
CREATE TABLE gameobject_spawn_addon (
    guid BIGINT NOT NULL,  -- <- gameobject_addon.guid
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    anim_progress INTEGER NOT NULL,  -- <- gameobject_addon.animprogress
    go_state INTEGER NOT NULL,  -- <- gameobject_addon.state
    string_id BIGINT,  -- <- gameobject_addon.StringId
    path_rotation_0 DOUBLE PRECISION NOT NULL,  -- <- gameobject_addon.path_rotation0
    path_rotation_1 DOUBLE PRECISION NOT NULL,  -- <- gameobject_addon.path_rotation1
    path_rotation_2 DOUBLE PRECISION NOT NULL,  -- <- gameobject_addon.path_rotation2
    path_rotation_3 DOUBLE PRECISION NOT NULL,  -- <- gameobject_addon.path_rotation3
    PRIMARY KEY (guid, expansion_mask),
    FOREIGN KEY (guid) REFERENCES gameobject (guid),
    FOREIGN KEY (string_id) REFERENCES string_id (id)
);
CREATE INDEX ix_gameobject_spawn_addon__string_id ON gameobject_spawn_addon (string_id);

-- source: gameobject_battleground
CREATE TABLE gameobject_battleground (
    guid BIGINT NOT NULL,  -- <- gameobject_battleground.guid
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    event_1 INTEGER NOT NULL,  -- <- gameobject_battleground.event1
    event_2 INTEGER NOT NULL,  -- <- gameobject_battleground.event2
    PRIMARY KEY (guid, expansion_mask),
    FOREIGN KEY (guid) REFERENCES gameobject (guid)
);

-- source: spawn_group
CREATE TABLE spawn_group (
    id INTEGER NOT NULL,  -- <- spawn_group.Id
    PRIMARY KEY (id)
);

-- source: spawn_group
CREATE TABLE spawn_group_version (
    spawn_group_id INTEGER NOT NULL,  -- <- spawn_group.Id
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    name TEXT NOT NULL,  -- <- spawn_group.Name
    group_type INTEGER NOT NULL,  -- <- spawn_group.Type
    max_count INTEGER NOT NULL,  -- <- spawn_group.MaxCount
    condition_id INTEGER,  -- <- spawn_group.WorldState | condition id despite the legacy name (IsConditionSatisfied(m_entry.WorldStateCondition)), re-allocated by R-COND
    worldstate_expression_id INTEGER,  -- <- spawn_group.WorldStateExpression
    flags BIGINT NOT NULL,  -- <- spawn_group.Flags | semantic flags
    string_id BIGINT,  -- <- spawn_group.StringId
    respawn_override_min_sec BIGINT,  -- <- spawn_group.RespawnOverrideMin
    respawn_override_max_sec BIGINT,  -- <- spawn_group.RespawnOverrideMax
    PRIMARY KEY (spawn_group_id, expansion_mask),
    FOREIGN KEY (spawn_group_id) REFERENCES spawn_group (id),
    FOREIGN KEY (condition_id) REFERENCES conditions (id),
    FOREIGN KEY (worldstate_expression_id) REFERENCES worldstate_expression (id),
    FOREIGN KEY (string_id) REFERENCES string_id (id)
);
CREATE INDEX ix_spawn_group_version__condition_id ON spawn_group_version (condition_id);
CREATE INDEX ix_spawn_group_version__worldstate_expression_id ON spawn_group_version (worldstate_expression_id);
CREATE INDEX ix_spawn_group_version__string_id ON spawn_group_version (string_id);

-- source: spawn_group_entry
CREATE TABLE spawn_group_entry (
    spawn_group_id INTEGER NOT NULL,  -- <- spawn_group_entry.Id
    entry INTEGER NOT NULL,  -- <- spawn_group_entry.Entry | creature or gameobject template, per group type (auditor)
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    min_count INTEGER NOT NULL,  -- <- spawn_group_entry.MinCount
    max_count INTEGER NOT NULL,  -- <- spawn_group_entry.MaxCount
    chance INTEGER NOT NULL,  -- <- spawn_group_entry.Chance
    PRIMARY KEY (spawn_group_id, entry, expansion_mask),
    FOREIGN KEY (spawn_group_id) REFERENCES spawn_group (id)
);

-- source: spawn_group_spawn
CREATE TABLE spawn_group_spawn (
    spawn_group_id INTEGER NOT NULL,  -- <- spawn_group_spawn.Id
    guid INTEGER NOT NULL,  -- <- spawn_group_spawn.Guid | creature or gameobject guid, per group type (auditor)
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    slot_id INTEGER NOT NULL,  -- <- spawn_group_spawn.SlotId
    chance BIGINT NOT NULL,  -- <- spawn_group_spawn.Chance
    PRIMARY KEY (spawn_group_id, guid, expansion_mask),
    FOREIGN KEY (spawn_group_id) REFERENCES spawn_group (id)
);

-- source: spawn_group_formation
-- x spawn_group_formation.PathId: D4 mouvement (waypoint_path)
-- x spawn_group_formation.MovementType: D4 mouvement
CREATE TABLE spawn_group_formation (
    spawn_group_id INTEGER NOT NULL,  -- <- spawn_group_formation.Id
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    formation_type INTEGER NOT NULL,  -- <- spawn_group_formation.FormationType
    formation_spread DOUBLE PRECISION NOT NULL,  -- <- spawn_group_formation.FormationSpread
    formation_options INTEGER NOT NULL,  -- <- spawn_group_formation.FormationOptions
    comment TEXT,  -- <- spawn_group_formation.Comment
    PRIMARY KEY (spawn_group_id, expansion_mask),
    FOREIGN KEY (spawn_group_id) REFERENCES spawn_group (id)
);

-- source: spawn_group_linked_group
CREATE TABLE spawn_group_link (
    spawn_group_id INTEGER NOT NULL,  -- <- spawn_group_linked_group.Id
    linked_spawn_group_id INTEGER NOT NULL,  -- <- spawn_group_linked_group.LinkedId
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    PRIMARY KEY (spawn_group_id, linked_spawn_group_id),
    FOREIGN KEY (spawn_group_id) REFERENCES spawn_group (id),
    FOREIGN KEY (linked_spawn_group_id) REFERENCES spawn_group (id)
);
CREATE INDEX ix_spawn_group_link__linked_spawn_group_id ON spawn_group_link (linked_spawn_group_id);

-- source: spawn_group_squad (t)
CREATE TABLE spawn_group_squad (
    spawn_group_id INTEGER NOT NULL,  -- <- spawn_group_squad.Id
    squad_id INTEGER NOT NULL,  -- <- spawn_group_squad.SquadId
    guid INTEGER NOT NULL,  -- <- spawn_group_squad.Guid
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    entry INTEGER NOT NULL,  -- <- spawn_group_squad.Entry
    PRIMARY KEY (spawn_group_id, squad_id, guid, expansion_mask),
    FOREIGN KEY (spawn_group_id) REFERENCES spawn_group (id)
);

-- =====================================================================================
-- 5. Items and professions
-- =====================================================================================

-- source: item_template
-- x item_template.ScriptName: D4
-- x item_template.stat_type1: -> item_stat
-- x item_template.stat_type2: -> item_stat
-- x item_template.stat_type3: -> item_stat
-- x item_template.stat_type4: -> item_stat
-- x item_template.stat_type5: -> item_stat
-- x item_template.stat_type6: -> item_stat
-- x item_template.stat_type7: -> item_stat
-- x item_template.stat_type8: -> item_stat
-- x item_template.stat_type9: -> item_stat
-- x item_template.stat_type10: -> item_stat
-- x item_template.stat_value1: -> item_stat
-- x item_template.stat_value2: -> item_stat
-- x item_template.stat_value3: -> item_stat
-- x item_template.stat_value4: -> item_stat
-- x item_template.stat_value5: -> item_stat
-- x item_template.stat_value6: -> item_stat
-- x item_template.stat_value7: -> item_stat
-- x item_template.stat_value8: -> item_stat
-- x item_template.stat_value9: -> item_stat
-- x item_template.stat_value10: -> item_stat
-- x item_template.dmg_min1: -> item_damage
-- x item_template.dmg_min2: -> item_damage
-- x item_template.dmg_min3: -> item_damage
-- x item_template.dmg_min4: -> item_damage
-- x item_template.dmg_min5: -> item_damage
-- x item_template.dmg_max1: -> item_damage
-- x item_template.dmg_max2: -> item_damage
-- x item_template.dmg_max3: -> item_damage
-- x item_template.dmg_max4: -> item_damage
-- x item_template.dmg_max5: -> item_damage
-- x item_template.dmg_type1: -> item_damage
-- x item_template.dmg_type2: -> item_damage
-- x item_template.dmg_type3: -> item_damage
-- x item_template.dmg_type4: -> item_damage
-- x item_template.dmg_type5: -> item_damage
-- x item_template.holy_res: -> item_resistance
-- x item_template.fire_res: -> item_resistance
-- x item_template.nature_res: -> item_resistance
-- x item_template.frost_res: -> item_resistance
-- x item_template.shadow_res: -> item_resistance
-- x item_template.arcane_res: -> item_resistance
-- x item_template.spellid_1: -> item_spell
-- x item_template.spellid_2: -> item_spell
-- x item_template.spellid_3: -> item_spell
-- x item_template.spellid_4: -> item_spell
-- x item_template.spellid_5: -> item_spell
-- x item_template.spelltrigger_1: -> item_spell
-- x item_template.spelltrigger_2: -> item_spell
-- x item_template.spelltrigger_3: -> item_spell
-- x item_template.spelltrigger_4: -> item_spell
-- x item_template.spelltrigger_5: -> item_spell
-- x item_template.spellcharges_1: -> item_spell
-- x item_template.spellcharges_2: -> item_spell
-- x item_template.spellcharges_3: -> item_spell
-- x item_template.spellcharges_4: -> item_spell
-- x item_template.spellcharges_5: -> item_spell
-- x item_template.spellppmRate_1: -> item_spell
-- x item_template.spellppmRate_2: -> item_spell
-- x item_template.spellppmRate_3: -> item_spell
-- x item_template.spellppmRate_4: -> item_spell
-- x item_template.spellppmRate_5: -> item_spell
-- x item_template.spellcooldown_1: -> item_spell
-- x item_template.spellcooldown_2: -> item_spell
-- x item_template.spellcooldown_3: -> item_spell
-- x item_template.spellcooldown_4: -> item_spell
-- x item_template.spellcooldown_5: -> item_spell
-- x item_template.spellcategory_1: -> item_spell
-- x item_template.spellcategory_2: -> item_spell
-- x item_template.spellcategory_3: -> item_spell
-- x item_template.spellcategory_4: -> item_spell
-- x item_template.spellcategory_5: -> item_spell
-- x item_template.spellcategorycooldown_1: -> item_spell
-- x item_template.spellcategorycooldown_2: -> item_spell
-- x item_template.spellcategorycooldown_3: -> item_spell
-- x item_template.spellcategorycooldown_4: -> item_spell
-- x item_template.spellcategorycooldown_5: -> item_spell
-- x item_template.socketColor_1: -> item_socket
-- x item_template.socketColor_2: -> item_socket
-- x item_template.socketColor_3: -> item_socket
-- x item_template.socketContent_1: constant 0 in t/w, 0 C++ read
-- x item_template.socketContent_2: constant 0 in t/w, 0 C++ read
-- x item_template.socketContent_3: constant 0 in t/w, 0 C++ read
CREATE TABLE item_template (
    entry INTEGER NOT NULL,  -- <- item_template.entry
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    item_class INTEGER NOT NULL,  -- <- item_template.class
    item_subclass INTEGER NOT NULL,  -- <- item_template.subclass
    sound_override_subclass INTEGER NOT NULL,  -- <- item_template.unk0
    name TEXT NOT NULL,  -- <- item_template.name
    display_id INTEGER NOT NULL,  -- <- item_template.displayid
    quality INTEGER NOT NULL,  -- <- item_template.Quality
    item_flags BIGINT NOT NULL,  -- <- item_template.Flags | semantic flags
    item_flags_2 BIGINT NOT NULL,  -- <- item_template.Flags2 | semantic flags (w only; inert in v/t, D31 Q1)
    item_extra_flags BIGINT NOT NULL,  -- <- item_template.ExtraFlags | semantic flags (server)
    buy_count INTEGER NOT NULL,  -- <- item_template.BuyCount
    buy_price BIGINT NOT NULL,  -- <- item_template.BuyPrice
    sell_price BIGINT NOT NULL,  -- <- item_template.SellPrice
    inventory_type INTEGER NOT NULL,  -- <- item_template.InventoryType
    class_mask BIGINT,  -- <- item_template.AllowableClass | semantic flags: bit = class id - 1; NULL = no restriction (legacy -1 or every playable class, R-MASK-ALL), 0 = nobody (D20, D31 Q8)
    race_mask BIGINT,  -- <- item_template.AllowableRace | semantic flags: bit = race id - 1; NULL = no restriction (legacy -1 or every playable race, R-MASK-ALL), 0 = nobody (D20, D31 Q8)
    item_level INTEGER NOT NULL,  -- <- item_template.ItemLevel
    required_level INTEGER NOT NULL,  -- <- item_template.RequiredLevel
    required_skill INTEGER NOT NULL,  -- <- item_template.RequiredSkill
    required_skill_rank INTEGER NOT NULL,  -- <- item_template.RequiredSkillRank
    required_spell_id INTEGER NOT NULL,  -- <- item_template.requiredspell
    required_honor_rank INTEGER NOT NULL,  -- <- item_template.requiredhonorrank
    required_city_rank INTEGER NOT NULL,  -- <- item_template.RequiredCityRank
    required_reputation_faction INTEGER NOT NULL,  -- <- item_template.RequiredReputationFaction
    required_reputation_rank INTEGER NOT NULL,  -- <- item_template.RequiredReputationRank
    max_count INTEGER NOT NULL,  -- <- item_template.maxcount
    stackable INTEGER NOT NULL,  -- <- item_template.stackable
    container_slots INTEGER NOT NULL,  -- <- item_template.ContainerSlots
    stats_count INTEGER NOT NULL,  -- <- item_template.StatsCount | sent as is (w), not derived
    scaling_stat_distribution INTEGER NOT NULL,  -- <- item_template.ScalingStatDistribution
    scaling_stat_value BIGINT NOT NULL,  -- <- item_template.ScalingStatValue
    armor INTEGER NOT NULL,  -- <- item_template.armor
    delay_ms INTEGER NOT NULL,  -- <- item_template.delay
    ammo_type INTEGER NOT NULL,  -- <- item_template.ammo_type
    ranged_mod_range DOUBLE PRECISION NOT NULL,  -- <- item_template.RangedModRange
    bonding INTEGER NOT NULL,  -- <- item_template.bonding
    description TEXT,  -- <- item_template.description
    page_text_id INTEGER,  -- <- item_template.PageText
    language_id INTEGER NOT NULL,  -- <- item_template.LanguageID
    page_material INTEGER NOT NULL,  -- <- item_template.PageMaterial
    start_quest_id INTEGER,  -- <- item_template.startquest | quest id, kept even when the quest is absent from the expansion: sent as is to the client (D34, no FK)
    lock_id INTEGER NOT NULL,  -- <- item_template.lockid
    material INTEGER NOT NULL,  -- <- item_template.Material
    sheath INTEGER NOT NULL,  -- <- item_template.sheath
    random_property INTEGER NOT NULL,  -- <- item_template.RandomProperty
    random_suffix INTEGER NOT NULL,  -- <- item_template.RandomSuffix
    block INTEGER NOT NULL,  -- <- item_template.block
    item_set INTEGER NOT NULL,  -- <- item_template.itemset
    max_durability INTEGER NOT NULL,  -- <- item_template.MaxDurability
    area_id INTEGER NOT NULL,  -- <- item_template.area
    map_id INTEGER NOT NULL,  -- <- item_template.Map
    bag_family BIGINT NOT NULL,  -- <- item_template.BagFamily | semantic flags: bit = bag family id - 1 (v legacy: one id, t/w: a mask), D31
    totem_category INTEGER NOT NULL,  -- <- item_template.TotemCategory
    socket_bonus INTEGER NOT NULL,  -- <- item_template.socketBonus
    gem_properties INTEGER NOT NULL,  -- <- item_template.GemProperties
    required_disenchant_skill INTEGER NOT NULL,  -- <- item_template.RequiredDisenchantSkill
    armor_damage_modifier DOUBLE PRECISION NOT NULL,  -- <- item_template.ArmorDamageModifier
    duration BIGINT NOT NULL,  -- <- item_template.Duration
    item_limit_category INTEGER NOT NULL,  -- <- item_template.ItemLimitCategory
    holiday_id BIGINT NOT NULL,  -- <- item_template.HolidayId
    disenchant_loot_id INTEGER,  -- <- item_template.DisenchantID | loot_type 'disenchant'
    food_type INTEGER NOT NULL,  -- <- item_template.FoodType
    min_money_loot BIGINT NOT NULL,  -- <- item_template.minMoneyLoot
    max_money_loot BIGINT NOT NULL,  -- <- item_template.maxMoneyLoot
    PRIMARY KEY (entry),
    FOREIGN KEY (page_text_id) REFERENCES page_text (id)
);
CREATE INDEX ix_item_template__page_text_id ON item_template (page_text_id);

-- Pattern A override of item_template: one row per (key, expansion subset) whose values differ from the base row.
-- A column is overridden iff its bit is set in the override mask (NULL is then a real value).
-- source: generated from item_template (Pattern A, D19)
CREATE TABLE item_template_override (
    entry INTEGER NOT NULL,
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansions this override applies to
    override_mask BIGINT NOT NULL CHECK (override_mask >= 0),  -- bit k set = the column of (mask_word 1, bit_index k) overridden (meta_override_column)
    item_class INTEGER,
    item_subclass INTEGER,
    sound_override_subclass INTEGER,
    name TEXT,
    display_id INTEGER,
    quality INTEGER,
    item_flags BIGINT,
    item_flags_2 BIGINT,
    item_extra_flags BIGINT,
    buy_count INTEGER,
    buy_price BIGINT,
    sell_price BIGINT,
    inventory_type INTEGER,
    class_mask BIGINT,
    race_mask BIGINT,
    item_level INTEGER,
    required_level INTEGER,
    required_skill INTEGER,
    required_skill_rank INTEGER,
    required_spell_id INTEGER,
    required_honor_rank INTEGER,
    required_city_rank INTEGER,
    required_reputation_faction INTEGER,
    required_reputation_rank INTEGER,
    max_count INTEGER,
    stackable INTEGER,
    container_slots INTEGER,
    stats_count INTEGER,
    scaling_stat_distribution INTEGER,
    scaling_stat_value BIGINT,
    armor INTEGER,
    delay_ms INTEGER,
    ammo_type INTEGER,
    ranged_mod_range DOUBLE PRECISION,
    bonding INTEGER,
    description TEXT,
    page_text_id INTEGER,
    language_id INTEGER,
    page_material INTEGER,
    start_quest_id INTEGER,
    lock_id INTEGER,
    material INTEGER,
    sheath INTEGER,
    random_property INTEGER,
    random_suffix INTEGER,
    block INTEGER,
    item_set INTEGER,
    max_durability INTEGER,
    area_id INTEGER,
    map_id INTEGER,
    bag_family BIGINT,
    totem_category INTEGER,
    socket_bonus INTEGER,
    gem_properties INTEGER,
    required_disenchant_skill INTEGER,
    armor_damage_modifier DOUBLE PRECISION,
    duration BIGINT,
    item_limit_category INTEGER,
    holiday_id BIGINT,
    disenchant_loot_id INTEGER,
    food_type INTEGER,
    min_money_loot BIGINT,
    max_money_loot BIGINT,
    PRIMARY KEY (entry, expansion_mask),
    FOREIGN KEY (page_text_id) REFERENCES page_text (id),
    FOREIGN KEY (entry) REFERENCES item_template (entry),
    CHECK (override_mask > 0),
    CHECK ((item_class IS NULL AND (override_mask & 1) = 0) OR (item_class IS NOT NULL AND (override_mask & 1) <> 0)),
    CHECK ((item_subclass IS NULL AND (override_mask & 2) = 0) OR (item_subclass IS NOT NULL AND (override_mask & 2) <> 0)),
    CHECK ((sound_override_subclass IS NULL AND (override_mask & 4) = 0) OR (sound_override_subclass IS NOT NULL AND (override_mask & 4) <> 0)),
    CHECK ((name IS NULL AND (override_mask & 8) = 0) OR (name IS NOT NULL AND (override_mask & 8) <> 0)),
    CHECK ((display_id IS NULL AND (override_mask & 16) = 0) OR (display_id IS NOT NULL AND (override_mask & 16) <> 0)),
    CHECK ((quality IS NULL AND (override_mask & 32) = 0) OR (quality IS NOT NULL AND (override_mask & 32) <> 0)),
    CHECK ((item_flags IS NULL AND (override_mask & 64) = 0) OR (item_flags IS NOT NULL AND (override_mask & 64) <> 0)),
    CHECK ((item_flags_2 IS NULL AND (override_mask & 128) = 0) OR (item_flags_2 IS NOT NULL AND (override_mask & 128) <> 0)),
    CHECK ((item_extra_flags IS NULL AND (override_mask & 256) = 0) OR (item_extra_flags IS NOT NULL AND (override_mask & 256) <> 0)),
    CHECK ((buy_count IS NULL AND (override_mask & 512) = 0) OR (buy_count IS NOT NULL AND (override_mask & 512) <> 0)),
    CHECK ((buy_price IS NULL AND (override_mask & 1024) = 0) OR (buy_price IS NOT NULL AND (override_mask & 1024) <> 0)),
    CHECK ((sell_price IS NULL AND (override_mask & 2048) = 0) OR (sell_price IS NOT NULL AND (override_mask & 2048) <> 0)),
    CHECK ((inventory_type IS NULL AND (override_mask & 4096) = 0) OR (inventory_type IS NOT NULL AND (override_mask & 4096) <> 0)),
    CHECK (class_mask IS NULL OR (override_mask & 8192) <> 0),
    CHECK (race_mask IS NULL OR (override_mask & 16384) <> 0),
    CHECK ((item_level IS NULL AND (override_mask & 32768) = 0) OR (item_level IS NOT NULL AND (override_mask & 32768) <> 0)),
    CHECK ((required_level IS NULL AND (override_mask & 65536) = 0) OR (required_level IS NOT NULL AND (override_mask & 65536) <> 0)),
    CHECK ((required_skill IS NULL AND (override_mask & 131072) = 0) OR (required_skill IS NOT NULL AND (override_mask & 131072) <> 0)),
    CHECK ((required_skill_rank IS NULL AND (override_mask & 262144) = 0) OR (required_skill_rank IS NOT NULL AND (override_mask & 262144) <> 0)),
    CHECK ((required_spell_id IS NULL AND (override_mask & 524288) = 0) OR (required_spell_id IS NOT NULL AND (override_mask & 524288) <> 0)),
    CHECK ((required_honor_rank IS NULL AND (override_mask & 1048576) = 0) OR (required_honor_rank IS NOT NULL AND (override_mask & 1048576) <> 0)),
    CHECK ((required_city_rank IS NULL AND (override_mask & 2097152) = 0) OR (required_city_rank IS NOT NULL AND (override_mask & 2097152) <> 0)),
    CHECK ((required_reputation_faction IS NULL AND (override_mask & 4194304) = 0) OR (required_reputation_faction IS NOT NULL AND (override_mask & 4194304) <> 0)),
    CHECK ((required_reputation_rank IS NULL AND (override_mask & 8388608) = 0) OR (required_reputation_rank IS NOT NULL AND (override_mask & 8388608) <> 0)),
    CHECK ((max_count IS NULL AND (override_mask & 16777216) = 0) OR (max_count IS NOT NULL AND (override_mask & 16777216) <> 0)),
    CHECK ((stackable IS NULL AND (override_mask & 33554432) = 0) OR (stackable IS NOT NULL AND (override_mask & 33554432) <> 0)),
    CHECK ((container_slots IS NULL AND (override_mask & 67108864) = 0) OR (container_slots IS NOT NULL AND (override_mask & 67108864) <> 0)),
    CHECK ((stats_count IS NULL AND (override_mask & 134217728) = 0) OR (stats_count IS NOT NULL AND (override_mask & 134217728) <> 0)),
    CHECK ((scaling_stat_distribution IS NULL AND (override_mask & 268435456) = 0) OR (scaling_stat_distribution IS NOT NULL AND (override_mask & 268435456) <> 0)),
    CHECK ((scaling_stat_value IS NULL AND (override_mask & 536870912) = 0) OR (scaling_stat_value IS NOT NULL AND (override_mask & 536870912) <> 0)),
    CHECK ((armor IS NULL AND (override_mask & 1073741824) = 0) OR (armor IS NOT NULL AND (override_mask & 1073741824) <> 0)),
    CHECK ((delay_ms IS NULL AND (override_mask & 2147483648) = 0) OR (delay_ms IS NOT NULL AND (override_mask & 2147483648) <> 0)),
    CHECK ((ammo_type IS NULL AND (override_mask & 4294967296) = 0) OR (ammo_type IS NOT NULL AND (override_mask & 4294967296) <> 0)),
    CHECK ((ranged_mod_range IS NULL AND (override_mask & 8589934592) = 0) OR (ranged_mod_range IS NOT NULL AND (override_mask & 8589934592) <> 0)),
    CHECK ((bonding IS NULL AND (override_mask & 17179869184) = 0) OR (bonding IS NOT NULL AND (override_mask & 17179869184) <> 0)),
    CHECK (description IS NULL OR (override_mask & 34359738368) <> 0),
    CHECK (page_text_id IS NULL OR (override_mask & 68719476736) <> 0),
    CHECK ((language_id IS NULL AND (override_mask & 137438953472) = 0) OR (language_id IS NOT NULL AND (override_mask & 137438953472) <> 0)),
    CHECK ((page_material IS NULL AND (override_mask & 274877906944) = 0) OR (page_material IS NOT NULL AND (override_mask & 274877906944) <> 0)),
    CHECK (start_quest_id IS NULL OR (override_mask & 549755813888) <> 0),
    CHECK ((lock_id IS NULL AND (override_mask & 1099511627776) = 0) OR (lock_id IS NOT NULL AND (override_mask & 1099511627776) <> 0)),
    CHECK ((material IS NULL AND (override_mask & 2199023255552) = 0) OR (material IS NOT NULL AND (override_mask & 2199023255552) <> 0)),
    CHECK ((sheath IS NULL AND (override_mask & 4398046511104) = 0) OR (sheath IS NOT NULL AND (override_mask & 4398046511104) <> 0)),
    CHECK ((random_property IS NULL AND (override_mask & 8796093022208) = 0) OR (random_property IS NOT NULL AND (override_mask & 8796093022208) <> 0)),
    CHECK ((random_suffix IS NULL AND (override_mask & 17592186044416) = 0) OR (random_suffix IS NOT NULL AND (override_mask & 17592186044416) <> 0)),
    CHECK ((block IS NULL AND (override_mask & 35184372088832) = 0) OR (block IS NOT NULL AND (override_mask & 35184372088832) <> 0)),
    CHECK ((item_set IS NULL AND (override_mask & 70368744177664) = 0) OR (item_set IS NOT NULL AND (override_mask & 70368744177664) <> 0)),
    CHECK ((max_durability IS NULL AND (override_mask & 140737488355328) = 0) OR (max_durability IS NOT NULL AND (override_mask & 140737488355328) <> 0)),
    CHECK ((area_id IS NULL AND (override_mask & 281474976710656) = 0) OR (area_id IS NOT NULL AND (override_mask & 281474976710656) <> 0)),
    CHECK ((map_id IS NULL AND (override_mask & 562949953421312) = 0) OR (map_id IS NOT NULL AND (override_mask & 562949953421312) <> 0)),
    CHECK ((bag_family IS NULL AND (override_mask & 1125899906842624) = 0) OR (bag_family IS NOT NULL AND (override_mask & 1125899906842624) <> 0)),
    CHECK ((totem_category IS NULL AND (override_mask & 2251799813685248) = 0) OR (totem_category IS NOT NULL AND (override_mask & 2251799813685248) <> 0)),
    CHECK ((socket_bonus IS NULL AND (override_mask & 4503599627370496) = 0) OR (socket_bonus IS NOT NULL AND (override_mask & 4503599627370496) <> 0)),
    CHECK ((gem_properties IS NULL AND (override_mask & 9007199254740992) = 0) OR (gem_properties IS NOT NULL AND (override_mask & 9007199254740992) <> 0)),
    CHECK ((required_disenchant_skill IS NULL AND (override_mask & 18014398509481984) = 0) OR (required_disenchant_skill IS NOT NULL AND (override_mask & 18014398509481984) <> 0)),
    CHECK ((armor_damage_modifier IS NULL AND (override_mask & 36028797018963968) = 0) OR (armor_damage_modifier IS NOT NULL AND (override_mask & 36028797018963968) <> 0)),
    CHECK ((duration IS NULL AND (override_mask & 72057594037927936) = 0) OR (duration IS NOT NULL AND (override_mask & 72057594037927936) <> 0)),
    CHECK ((item_limit_category IS NULL AND (override_mask & 144115188075855872) = 0) OR (item_limit_category IS NOT NULL AND (override_mask & 144115188075855872) <> 0)),
    CHECK ((holiday_id IS NULL AND (override_mask & 288230376151711744) = 0) OR (holiday_id IS NOT NULL AND (override_mask & 288230376151711744) <> 0)),
    CHECK (disenchant_loot_id IS NULL OR (override_mask & 576460752303423488) <> 0),
    CHECK ((food_type IS NULL AND (override_mask & 1152921504606846976) = 0) OR (food_type IS NOT NULL AND (override_mask & 1152921504606846976) <> 0)),
    CHECK ((min_money_loot IS NULL AND (override_mask & 2305843009213693952) = 0) OR (min_money_loot IS NOT NULL AND (override_mask & 2305843009213693952) <> 0)),
    CHECK ((max_money_loot IS NULL AND (override_mask & 4611686018427387904) = 0) OR (max_money_loot IS NOT NULL AND (override_mask & 4611686018427387904) <> 0))
);
CREATE INDEX ix_item_template_override__page_text_id ON item_template_override (page_text_id);

-- source: item_template.stat_type1..10, stat_value1..10
CREATE TABLE item_stat (
    item_id INTEGER NOT NULL,  -- <- item_template.entry
    slot INTEGER NOT NULL CHECK (slot BETWEEN 1 AND 10),  -- kept: order and duplicates matter (A3)
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    stat_type INTEGER NOT NULL,  -- <- item_template.stat_type1, item_template.stat_type2, item_template.stat_type3, item_template.stat_type4, item_template.stat_type5, item_template.stat_type6, item_template.stat_type7, item_template.stat_type8, item_template.stat_type9, item_template.stat_type10
    stat_value INTEGER NOT NULL,  -- <- item_template.stat_value1, item_template.stat_value2, item_template.stat_value3, item_template.stat_value4, item_template.stat_value5, item_template.stat_value6, item_template.stat_value7, item_template.stat_value8, item_template.stat_value9, item_template.stat_value10
    PRIMARY KEY (item_id, slot, expansion_mask),
    FOREIGN KEY (item_id) REFERENCES item_template (entry)
);

-- source: item_template.*_res
CREATE TABLE item_resistance (
    item_id INTEGER NOT NULL,  -- <- item_template.entry
    school INTEGER NOT NULL CHECK (school BETWEEN 1 AND 6),  -- 1 holy .. 6 arcane
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    resistance INTEGER NOT NULL,  -- <- item_template.holy_res, item_template.fire_res, item_template.nature_res, item_template.frost_res, item_template.shadow_res, item_template.arcane_res
    PRIMARY KEY (item_id, school, expansion_mask),
    FOREIGN KEY (item_id) REFERENCES item_template (entry)
);

-- source: item_template.dmg_*1..5
CREATE TABLE item_damage (
    item_id INTEGER NOT NULL,  -- <- item_template.entry
    slot INTEGER NOT NULL CHECK (slot BETWEEN 1 AND 5),
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    damage_min DOUBLE PRECISION NOT NULL,  -- <- item_template.dmg_min1, item_template.dmg_min2, item_template.dmg_min3, item_template.dmg_min4, item_template.dmg_min5
    damage_max DOUBLE PRECISION NOT NULL,  -- <- item_template.dmg_max1, item_template.dmg_max2, item_template.dmg_max3, item_template.dmg_max4, item_template.dmg_max5
    damage_school INTEGER NOT NULL,  -- <- item_template.dmg_type1, item_template.dmg_type2, item_template.dmg_type3, item_template.dmg_type4, item_template.dmg_type5
    PRIMARY KEY (item_id, slot, expansion_mask),
    FOREIGN KEY (item_id) REFERENCES item_template (entry)
);

-- Row only for a slot different from the empty slot (0, 0, 0, 0, -1, 0, -1).
-- source: item_template.spell*_1..5
CREATE TABLE item_spell (
    item_id INTEGER NOT NULL,  -- <- item_template.entry
    slot INTEGER NOT NULL CHECK (slot BETWEEN 1 AND 5),
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    spell_id INTEGER NOT NULL,  -- <- item_template.spellid_1, item_template.spellid_2, item_template.spellid_3, item_template.spellid_4, item_template.spellid_5 | raw: 0 kept when the slot only carries other values
    trigger_type INTEGER NOT NULL,  -- <- item_template.spelltrigger_1, item_template.spelltrigger_2, item_template.spelltrigger_3, item_template.spelltrigger_4, item_template.spelltrigger_5
    charges INTEGER NOT NULL,  -- <- item_template.spellcharges_1, item_template.spellcharges_2, item_template.spellcharges_3, item_template.spellcharges_4, item_template.spellcharges_5
    ppm_rate DOUBLE PRECISION NOT NULL,  -- <- item_template.spellppmRate_1, item_template.spellppmRate_2, item_template.spellppmRate_3, item_template.spellppmRate_4, item_template.spellppmRate_5
    cooldown_ms INTEGER NOT NULL,  -- <- item_template.spellcooldown_1, item_template.spellcooldown_2, item_template.spellcooldown_3, item_template.spellcooldown_4, item_template.spellcooldown_5
    category INTEGER NOT NULL,  -- <- item_template.spellcategory_1, item_template.spellcategory_2, item_template.spellcategory_3, item_template.spellcategory_4, item_template.spellcategory_5
    category_cooldown_ms INTEGER NOT NULL,  -- <- item_template.spellcategorycooldown_1, item_template.spellcategorycooldown_2, item_template.spellcategorycooldown_3, item_template.spellcategorycooldown_4, item_template.spellcategorycooldown_5
    PRIMARY KEY (item_id, slot, expansion_mask),
    FOREIGN KEY (item_id) REFERENCES item_template (entry)
);

-- source: item_template.socketColor_1..3
CREATE TABLE item_socket (
    item_id INTEGER NOT NULL,  -- <- item_template.entry
    slot INTEGER NOT NULL CHECK (slot BETWEEN 1 AND 3),
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    socket_color INTEGER NOT NULL,  -- <- item_template.socketColor_1, item_template.socketColor_2, item_template.socketColor_3
    PRIMARY KEY (item_id, slot, expansion_mask),
    FOREIGN KEY (item_id) REFERENCES item_template (entry)
);

-- source: item_convert + item_expire_convert (w; v rows not read by the v core: R-UNREAD)
CREATE TABLE item_conversion (
    item_id INTEGER NOT NULL,  -- <- item_convert.entry, item_expire_convert.entry
    conversion_kind VARCHAR(8) NOT NULL CHECK (conversion_kind IN ('faction', 'expire')),
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    target_item_id INTEGER NOT NULL,  -- <- item_convert.item, item_expire_convert.item
    PRIMARY KEY (item_id, conversion_kind, expansion_mask),
    FOREIGN KEY (item_id) REFERENCES item_template (entry),
    FOREIGN KEY (target_item_id) REFERENCES item_template (entry)
);
CREATE INDEX ix_item_conversion__target_item_id ON item_conversion (target_item_id);

-- source: item_enchantment_template
CREATE TABLE item_random_enchantment (
    group_id INTEGER NOT NULL,  -- <- item_enchantment_template.entry | RandomProperty / RandomSuffix group
    enchant_id INTEGER NOT NULL,  -- <- item_enchantment_template.ench
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    chance DOUBLE PRECISION NOT NULL,  -- <- item_enchantment_template.chance
    PRIMARY KEY (group_id, enchant_id, expansion_mask)
);

-- source: item_required_target
CREATE TABLE item_required_target (
    item_id INTEGER NOT NULL,  -- <- item_required_target.entry
    target_type INTEGER NOT NULL,  -- <- item_required_target.type
    target_entry INTEGER NOT NULL,  -- <- item_required_target.targetEntry
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    PRIMARY KEY (item_id, target_type, target_entry),
    FOREIGN KEY (item_id) REFERENCES item_template (entry)
);

-- source: skill_discovery_template
CREATE TABLE skill_discovery (
    spell_id BIGINT NOT NULL,  -- <- skill_discovery_template.spellId
    required_spell_id INTEGER NOT NULL,  -- <- skill_discovery_template.reqSpell | 0 = none, or a spell
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    required_skill_value INTEGER NOT NULL,  -- <- skill_discovery_template.reqSkillValue
    chance DOUBLE PRECISION NOT NULL,  -- <- skill_discovery_template.chance
    PRIMARY KEY (spell_id, required_spell_id, expansion_mask),
    FOREIGN KEY (spell_id) REFERENCES spell (id)
);

-- source: skill_extra_item_template
CREATE TABLE skill_extra_item (
    spell_id BIGINT NOT NULL,  -- <- skill_extra_item_template.spellId
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    required_specialization INTEGER NOT NULL,  -- <- skill_extra_item_template.requiredSpecialization
    additional_chance DOUBLE PRECISION NOT NULL,  -- <- skill_extra_item_template.additionalCreateChance
    additional_max_num INTEGER NOT NULL,  -- <- skill_extra_item_template.additionalMaxNum
    PRIMARY KEY (spell_id, expansion_mask),
    FOREIGN KEY (spell_id) REFERENCES spell (id)
);

-- source: skill_fishing_base_level
CREATE TABLE skill_fishing_base_level (
    area_id INTEGER NOT NULL,  -- <- skill_fishing_base_level.entry
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    skill_level INTEGER NOT NULL,  -- <- skill_fishing_base_level.skill
    PRIMARY KEY (area_id, expansion_mask)
);

-- =====================================================================================
-- 6. Quests
-- =====================================================================================

-- source: quest_template
-- x quest_template.StartScript: D4
-- x quest_template.CompleteScript: D4
-- x quest_template.RewFactionFlags: constant 0 (t/w)
-- x quest_template.RewUnk: constant 8 (w)
-- x quest_template.RewArenaPoints: constant 0 (w)
-- x quest_template.ReqItemId1: -> quest_req_item
-- x quest_template.ReqItemId2: -> quest_req_item
-- x quest_template.ReqItemId3: -> quest_req_item
-- x quest_template.ReqItemId4: -> quest_req_item
-- x quest_template.ReqItemId5: -> quest_req_item
-- x quest_template.ReqItemId6: -> quest_req_item
-- x quest_template.ReqItemCount1: -> quest_req_item
-- x quest_template.ReqItemCount2: -> quest_req_item
-- x quest_template.ReqItemCount3: -> quest_req_item
-- x quest_template.ReqItemCount4: -> quest_req_item
-- x quest_template.ReqItemCount5: -> quest_req_item
-- x quest_template.ReqItemCount6: -> quest_req_item
-- x quest_template.ReqSourceId1: -> quest_req_item
-- x quest_template.ReqSourceId2: -> quest_req_item
-- x quest_template.ReqSourceId3: -> quest_req_item
-- x quest_template.ReqSourceId4: -> quest_req_item
-- x quest_template.ReqSourceCount1: -> quest_req_item
-- x quest_template.ReqSourceCount2: -> quest_req_item
-- x quest_template.ReqSourceCount3: -> quest_req_item
-- x quest_template.ReqSourceCount4: -> quest_req_item
-- x quest_template.ReqCreatureOrGOId1: -> quest_req_goal
-- x quest_template.ReqCreatureOrGOId2: -> quest_req_goal
-- x quest_template.ReqCreatureOrGOId3: -> quest_req_goal
-- x quest_template.ReqCreatureOrGOId4: -> quest_req_goal
-- x quest_template.ReqCreatureOrGOCount1: -> quest_req_goal
-- x quest_template.ReqCreatureOrGOCount2: -> quest_req_goal
-- x quest_template.ReqCreatureOrGOCount3: -> quest_req_goal
-- x quest_template.ReqCreatureOrGOCount4: -> quest_req_goal
-- x quest_template.ReqSpellCast1: -> quest_req_goal
-- x quest_template.ReqSpellCast2: -> quest_req_goal
-- x quest_template.ReqSpellCast3: -> quest_req_goal
-- x quest_template.ReqSpellCast4: -> quest_req_goal
-- x quest_template.ObjectiveText1: -> quest_req_goal
-- x quest_template.ObjectiveText2: -> quest_req_goal
-- x quest_template.ObjectiveText3: -> quest_req_goal
-- x quest_template.ObjectiveText4: -> quest_req_goal
-- x quest_template.RewChoiceItemId1: -> quest_reward_item
-- x quest_template.RewChoiceItemId2: -> quest_reward_item
-- x quest_template.RewChoiceItemId3: -> quest_reward_item
-- x quest_template.RewChoiceItemId4: -> quest_reward_item
-- x quest_template.RewChoiceItemId5: -> quest_reward_item
-- x quest_template.RewChoiceItemId6: -> quest_reward_item
-- x quest_template.RewChoiceItemCount1: -> quest_reward_item
-- x quest_template.RewChoiceItemCount2: -> quest_reward_item
-- x quest_template.RewChoiceItemCount3: -> quest_reward_item
-- x quest_template.RewChoiceItemCount4: -> quest_reward_item
-- x quest_template.RewChoiceItemCount5: -> quest_reward_item
-- x quest_template.RewChoiceItemCount6: -> quest_reward_item
-- x quest_template.RewItemId1: -> quest_reward_item
-- x quest_template.RewItemId2: -> quest_reward_item
-- x quest_template.RewItemId3: -> quest_reward_item
-- x quest_template.RewItemId4: -> quest_reward_item
-- x quest_template.RewItemCount1: -> quest_reward_item
-- x quest_template.RewItemCount2: -> quest_reward_item
-- x quest_template.RewItemCount3: -> quest_reward_item
-- x quest_template.RewItemCount4: -> quest_reward_item
-- x quest_template.RewRepFaction1: -> quest_reward_reputation
-- x quest_template.RewRepFaction2: -> quest_reward_reputation
-- x quest_template.RewRepFaction3: -> quest_reward_reputation
-- x quest_template.RewRepFaction4: -> quest_reward_reputation
-- x quest_template.RewRepFaction5: -> quest_reward_reputation
-- x quest_template.RewRepValue1: -> quest_reward_reputation
-- x quest_template.RewRepValue2: -> quest_reward_reputation
-- x quest_template.RewRepValue3: -> quest_reward_reputation
-- x quest_template.RewRepValue4: -> quest_reward_reputation
-- x quest_template.RewRepValue5: -> quest_reward_reputation
-- x quest_template.RewRepValueId1: -> quest_reward_reputation
-- x quest_template.RewRepValueId2: -> quest_reward_reputation
-- x quest_template.RewRepValueId3: -> quest_reward_reputation
-- x quest_template.RewRepValueId4: -> quest_reward_reputation
-- x quest_template.RewRepValueId5: -> quest_reward_reputation
-- x quest_template.RewMaxRepValue1: -> quest_reward_reputation
-- x quest_template.RewMaxRepValue2: -> quest_reward_reputation
-- x quest_template.RewMaxRepValue3: -> quest_reward_reputation
-- x quest_template.RewMaxRepValue4: -> quest_reward_reputation
-- x quest_template.RewMaxRepValue5: -> quest_reward_reputation
-- x quest_template.DetailsEmote1: -> quest_emote
-- x quest_template.DetailsEmote2: -> quest_emote
-- x quest_template.DetailsEmote3: -> quest_emote
-- x quest_template.DetailsEmote4: -> quest_emote
-- x quest_template.DetailsEmoteDelay1: -> quest_emote
-- x quest_template.DetailsEmoteDelay2: -> quest_emote
-- x quest_template.DetailsEmoteDelay3: -> quest_emote
-- x quest_template.DetailsEmoteDelay4: -> quest_emote
-- x quest_template.OfferRewardEmote1: -> quest_emote
-- x quest_template.OfferRewardEmote2: -> quest_emote
-- x quest_template.OfferRewardEmote3: -> quest_emote
-- x quest_template.OfferRewardEmote4: -> quest_emote
-- x quest_template.OfferRewardEmoteDelay1: -> quest_emote
-- x quest_template.OfferRewardEmoteDelay2: -> quest_emote
-- x quest_template.OfferRewardEmoteDelay3: -> quest_emote
-- x quest_template.OfferRewardEmoteDelay4: -> quest_emote
-- x quest_template.IncompleteEmote: -> quest_emote
-- x quest_template.IncompleteEmoteDelay: -> quest_emote
-- x quest_template.CompleteEmote: -> quest_emote
-- x quest_template.CompleteEmoteDelay: -> quest_emote
CREATE TABLE quest_template (
    entry INTEGER NOT NULL,  -- <- quest_template.entry
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    method INTEGER NOT NULL,  -- <- quest_template.Method
    zone_or_sort INTEGER NOT NULL,  -- <- quest_template.ZoneOrSort
    min_level INTEGER NOT NULL,  -- <- quest_template.MinLevel
    max_level INTEGER NOT NULL,  -- <- quest_template.MaxLevel
    quest_level INTEGER NOT NULL,  -- <- quest_template.QuestLevel
    quest_type INTEGER NOT NULL,  -- <- quest_template.Type
    class_mask BIGINT,  -- <- quest_template.RequiredClasses | semantic flags: bit = class id - 1; NULL = no restriction (legacy 0, every or no playable class, R-MASK-ALL), D31 Q8
    race_mask BIGINT,  -- <- quest_template.RequiredRaces | semantic flags: bit = race id - 1; NULL = no restriction (legacy 0, every or no playable race, R-MASK-ALL), D31 Q8
    required_skill INTEGER NOT NULL,  -- <- quest_template.RequiredSkill
    required_skill_value INTEGER NOT NULL,  -- <- quest_template.RequiredSkillValue
    required_condition_id INTEGER,  -- <- quest_template.RequiredCondition
    rep_objective_faction INTEGER NOT NULL,  -- <- quest_template.RepObjectiveFaction
    rep_objective_value INTEGER NOT NULL,  -- <- quest_template.RepObjectiveValue
    required_min_rep_faction INTEGER NOT NULL,  -- <- quest_template.RequiredMinRepFaction
    required_min_rep_value INTEGER NOT NULL,  -- <- quest_template.RequiredMinRepValue
    required_max_rep_faction INTEGER NOT NULL,  -- <- quest_template.RequiredMaxRepFaction
    required_max_rep_value INTEGER NOT NULL,  -- <- quest_template.RequiredMaxRepValue
    suggested_players INTEGER NOT NULL,  -- <- quest_template.SuggestedPlayers
    limit_time_sec BIGINT NOT NULL,  -- <- quest_template.LimitTime
    quest_flags BIGINT NOT NULL,  -- <- quest_template.QuestFlags | semantic flags
    quest_special_flags BIGINT NOT NULL,  -- <- quest_template.SpecialFlags | semantic flags
    prev_quest_id INTEGER,  -- <- quest_template.PrevQuestId | abs(legacy)
    prev_quest_active INTEGER NOT NULL CHECK (prev_quest_active IN (0, 1)),  -- <- quest_template.PrevQuestId | 1 = legacy negative
    next_quest_id INTEGER,  -- <- quest_template.NextQuestId | abs(legacy)
    next_quest_active INTEGER NOT NULL CHECK (next_quest_active IN (0, 1)),  -- <- quest_template.NextQuestId | 1 = legacy negative
    exclusive_group INTEGER NOT NULL,  -- <- quest_template.ExclusiveGroup
    breadcrumb_for_quest_id INTEGER,  -- <- quest_template.BreadcrumbForQuestId
    next_quest_in_chain INTEGER,  -- <- quest_template.NextQuestInChain
    src_item_id INTEGER,  -- <- quest_template.SrcItemId
    src_item_count INTEGER NOT NULL,  -- <- quest_template.SrcItemCount
    src_spell_id INTEGER NOT NULL,  -- <- quest_template.SrcSpell
    title TEXT NOT NULL,  -- <- quest_template.Title
    details TEXT,  -- <- quest_template.Details
    objectives TEXT,  -- <- quest_template.Objectives
    offer_reward_text TEXT,  -- <- quest_template.OfferRewardText
    request_items_text TEXT,  -- <- quest_template.RequestItemsText
    end_text TEXT,  -- <- quest_template.EndText
    completed_text TEXT,  -- <- quest_template.CompletedText
    char_title_id INTEGER NOT NULL,  -- <- quest_template.CharTitleId
    players_slain INTEGER NOT NULL,  -- <- quest_template.PlayersSlain
    bonus_talents INTEGER NOT NULL,  -- <- quest_template.BonusTalents
    reward_xp_id INTEGER NOT NULL,  -- <- quest_template.RewXPId
    reward_or_required_money INTEGER NOT NULL,  -- <- quest_template.RewOrReqMoney
    reward_money_max_level BIGINT NOT NULL,  -- <- quest_template.RewMoneyMaxLevel
    reward_spell_id INTEGER NOT NULL,  -- <- quest_template.RewSpell
    reward_spell_cast_id INTEGER NOT NULL,  -- <- quest_template.RewSpellCast
    reward_mail_template_id INTEGER NOT NULL,  -- <- quest_template.RewMailTemplateId
    reward_mail_delay_sec BIGINT NOT NULL,  -- <- quest_template.RewMailDelaySecs
    reward_honor_addition BIGINT NOT NULL,  -- <- quest_template.RewHonorAddition
    reward_honor_multiplier DOUBLE PRECISION NOT NULL,  -- <- quest_template.RewHonorMultiplier
    reward_honorable_kills BIGINT NOT NULL,  -- <- quest_template.RewHonorableKills
    point_map_id INTEGER NOT NULL,  -- <- quest_template.PointMapId
    point_x DOUBLE PRECISION NOT NULL,  -- <- quest_template.PointX
    point_y DOUBLE PRECISION NOT NULL,  -- <- quest_template.PointY
    point_opt INTEGER NOT NULL,  -- <- quest_template.PointOpt
    PRIMARY KEY (entry),
    FOREIGN KEY (required_condition_id) REFERENCES conditions (id),
    FOREIGN KEY (prev_quest_id) REFERENCES quest_template (entry),
    FOREIGN KEY (next_quest_id) REFERENCES quest_template (entry),
    FOREIGN KEY (breadcrumb_for_quest_id) REFERENCES quest_template (entry),
    FOREIGN KEY (next_quest_in_chain) REFERENCES quest_template (entry),
    FOREIGN KEY (src_item_id) REFERENCES item_template (entry)
);
CREATE INDEX ix_quest_template__required_condition_id ON quest_template (required_condition_id);
CREATE INDEX ix_quest_template__prev_quest_id ON quest_template (prev_quest_id);
CREATE INDEX ix_quest_template__next_quest_id ON quest_template (next_quest_id);
CREATE INDEX ix_quest_template__breadcrumb_for_quest_id ON quest_template (breadcrumb_for_quest_id);
CREATE INDEX ix_quest_template__next_quest_in_chain ON quest_template (next_quest_in_chain);
CREATE INDEX ix_quest_template__src_item_id ON quest_template (src_item_id);

-- Pattern A override of quest_template: one row per (key, expansion subset) whose values differ from the base row.
-- A column is overridden iff its bit is set in the override mask (NULL is then a real value).
-- source: generated from quest_template (Pattern A, D19)
CREATE TABLE quest_template_override (
    entry INTEGER NOT NULL,
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansions this override applies to
    override_mask BIGINT NOT NULL CHECK (override_mask >= 0),  -- bit k set = the column of (mask_word 1, bit_index k) overridden (meta_override_column)
    method INTEGER,
    zone_or_sort INTEGER,
    min_level INTEGER,
    max_level INTEGER,
    quest_level INTEGER,
    quest_type INTEGER,
    class_mask BIGINT,
    race_mask BIGINT,
    required_skill INTEGER,
    required_skill_value INTEGER,
    required_condition_id INTEGER,
    rep_objective_faction INTEGER,
    rep_objective_value INTEGER,
    required_min_rep_faction INTEGER,
    required_min_rep_value INTEGER,
    required_max_rep_faction INTEGER,
    required_max_rep_value INTEGER,
    suggested_players INTEGER,
    limit_time_sec BIGINT,
    quest_flags BIGINT,
    quest_special_flags BIGINT,
    prev_quest_id INTEGER,
    prev_quest_active INTEGER CHECK (prev_quest_active IN (0, 1)),
    next_quest_id INTEGER,
    next_quest_active INTEGER CHECK (next_quest_active IN (0, 1)),
    exclusive_group INTEGER,
    breadcrumb_for_quest_id INTEGER,
    next_quest_in_chain INTEGER,
    src_item_id INTEGER,
    src_item_count INTEGER,
    src_spell_id INTEGER,
    title TEXT,
    details TEXT,
    objectives TEXT,
    offer_reward_text TEXT,
    request_items_text TEXT,
    end_text TEXT,
    completed_text TEXT,
    char_title_id INTEGER,
    players_slain INTEGER,
    bonus_talents INTEGER,
    reward_xp_id INTEGER,
    reward_or_required_money INTEGER,
    reward_money_max_level BIGINT,
    reward_spell_id INTEGER,
    reward_spell_cast_id INTEGER,
    reward_mail_template_id INTEGER,
    reward_mail_delay_sec BIGINT,
    reward_honor_addition BIGINT,
    reward_honor_multiplier DOUBLE PRECISION,
    reward_honorable_kills BIGINT,
    point_map_id INTEGER,
    point_x DOUBLE PRECISION,
    point_y DOUBLE PRECISION,
    point_opt INTEGER,
    PRIMARY KEY (entry, expansion_mask),
    FOREIGN KEY (required_condition_id) REFERENCES conditions (id),
    FOREIGN KEY (prev_quest_id) REFERENCES quest_template (entry),
    FOREIGN KEY (next_quest_id) REFERENCES quest_template (entry),
    FOREIGN KEY (breadcrumb_for_quest_id) REFERENCES quest_template (entry),
    FOREIGN KEY (next_quest_in_chain) REFERENCES quest_template (entry),
    FOREIGN KEY (src_item_id) REFERENCES item_template (entry),
    FOREIGN KEY (entry) REFERENCES quest_template (entry),
    CHECK (override_mask > 0),
    CHECK ((method IS NULL AND (override_mask & 1) = 0) OR (method IS NOT NULL AND (override_mask & 1) <> 0)),
    CHECK ((zone_or_sort IS NULL AND (override_mask & 2) = 0) OR (zone_or_sort IS NOT NULL AND (override_mask & 2) <> 0)),
    CHECK ((min_level IS NULL AND (override_mask & 4) = 0) OR (min_level IS NOT NULL AND (override_mask & 4) <> 0)),
    CHECK ((max_level IS NULL AND (override_mask & 8) = 0) OR (max_level IS NOT NULL AND (override_mask & 8) <> 0)),
    CHECK ((quest_level IS NULL AND (override_mask & 16) = 0) OR (quest_level IS NOT NULL AND (override_mask & 16) <> 0)),
    CHECK ((quest_type IS NULL AND (override_mask & 32) = 0) OR (quest_type IS NOT NULL AND (override_mask & 32) <> 0)),
    CHECK (class_mask IS NULL OR (override_mask & 64) <> 0),
    CHECK (race_mask IS NULL OR (override_mask & 128) <> 0),
    CHECK ((required_skill IS NULL AND (override_mask & 256) = 0) OR (required_skill IS NOT NULL AND (override_mask & 256) <> 0)),
    CHECK ((required_skill_value IS NULL AND (override_mask & 512) = 0) OR (required_skill_value IS NOT NULL AND (override_mask & 512) <> 0)),
    CHECK (required_condition_id IS NULL OR (override_mask & 1024) <> 0),
    CHECK ((rep_objective_faction IS NULL AND (override_mask & 2048) = 0) OR (rep_objective_faction IS NOT NULL AND (override_mask & 2048) <> 0)),
    CHECK ((rep_objective_value IS NULL AND (override_mask & 4096) = 0) OR (rep_objective_value IS NOT NULL AND (override_mask & 4096) <> 0)),
    CHECK ((required_min_rep_faction IS NULL AND (override_mask & 8192) = 0) OR (required_min_rep_faction IS NOT NULL AND (override_mask & 8192) <> 0)),
    CHECK ((required_min_rep_value IS NULL AND (override_mask & 16384) = 0) OR (required_min_rep_value IS NOT NULL AND (override_mask & 16384) <> 0)),
    CHECK ((required_max_rep_faction IS NULL AND (override_mask & 32768) = 0) OR (required_max_rep_faction IS NOT NULL AND (override_mask & 32768) <> 0)),
    CHECK ((required_max_rep_value IS NULL AND (override_mask & 65536) = 0) OR (required_max_rep_value IS NOT NULL AND (override_mask & 65536) <> 0)),
    CHECK ((suggested_players IS NULL AND (override_mask & 131072) = 0) OR (suggested_players IS NOT NULL AND (override_mask & 131072) <> 0)),
    CHECK ((limit_time_sec IS NULL AND (override_mask & 262144) = 0) OR (limit_time_sec IS NOT NULL AND (override_mask & 262144) <> 0)),
    CHECK ((quest_flags IS NULL AND (override_mask & 524288) = 0) OR (quest_flags IS NOT NULL AND (override_mask & 524288) <> 0)),
    CHECK ((quest_special_flags IS NULL AND (override_mask & 1048576) = 0) OR (quest_special_flags IS NOT NULL AND (override_mask & 1048576) <> 0)),
    CHECK (prev_quest_id IS NULL OR (override_mask & 2097152) <> 0),
    CHECK ((prev_quest_active IS NULL AND (override_mask & 4194304) = 0) OR (prev_quest_active IS NOT NULL AND (override_mask & 4194304) <> 0)),
    CHECK (next_quest_id IS NULL OR (override_mask & 8388608) <> 0),
    CHECK ((next_quest_active IS NULL AND (override_mask & 16777216) = 0) OR (next_quest_active IS NOT NULL AND (override_mask & 16777216) <> 0)),
    CHECK ((exclusive_group IS NULL AND (override_mask & 33554432) = 0) OR (exclusive_group IS NOT NULL AND (override_mask & 33554432) <> 0)),
    CHECK (breadcrumb_for_quest_id IS NULL OR (override_mask & 67108864) <> 0),
    CHECK (next_quest_in_chain IS NULL OR (override_mask & 134217728) <> 0),
    CHECK (src_item_id IS NULL OR (override_mask & 268435456) <> 0),
    CHECK ((src_item_count IS NULL AND (override_mask & 536870912) = 0) OR (src_item_count IS NOT NULL AND (override_mask & 536870912) <> 0)),
    CHECK ((src_spell_id IS NULL AND (override_mask & 1073741824) = 0) OR (src_spell_id IS NOT NULL AND (override_mask & 1073741824) <> 0)),
    CHECK ((title IS NULL AND (override_mask & 2147483648) = 0) OR (title IS NOT NULL AND (override_mask & 2147483648) <> 0)),
    CHECK (details IS NULL OR (override_mask & 4294967296) <> 0),
    CHECK (objectives IS NULL OR (override_mask & 8589934592) <> 0),
    CHECK (offer_reward_text IS NULL OR (override_mask & 17179869184) <> 0),
    CHECK (request_items_text IS NULL OR (override_mask & 34359738368) <> 0),
    CHECK (end_text IS NULL OR (override_mask & 68719476736) <> 0),
    CHECK (completed_text IS NULL OR (override_mask & 137438953472) <> 0),
    CHECK ((char_title_id IS NULL AND (override_mask & 274877906944) = 0) OR (char_title_id IS NOT NULL AND (override_mask & 274877906944) <> 0)),
    CHECK ((players_slain IS NULL AND (override_mask & 549755813888) = 0) OR (players_slain IS NOT NULL AND (override_mask & 549755813888) <> 0)),
    CHECK ((bonus_talents IS NULL AND (override_mask & 1099511627776) = 0) OR (bonus_talents IS NOT NULL AND (override_mask & 1099511627776) <> 0)),
    CHECK ((reward_xp_id IS NULL AND (override_mask & 2199023255552) = 0) OR (reward_xp_id IS NOT NULL AND (override_mask & 2199023255552) <> 0)),
    CHECK ((reward_or_required_money IS NULL AND (override_mask & 4398046511104) = 0) OR (reward_or_required_money IS NOT NULL AND (override_mask & 4398046511104) <> 0)),
    CHECK ((reward_money_max_level IS NULL AND (override_mask & 8796093022208) = 0) OR (reward_money_max_level IS NOT NULL AND (override_mask & 8796093022208) <> 0)),
    CHECK ((reward_spell_id IS NULL AND (override_mask & 17592186044416) = 0) OR (reward_spell_id IS NOT NULL AND (override_mask & 17592186044416) <> 0)),
    CHECK ((reward_spell_cast_id IS NULL AND (override_mask & 35184372088832) = 0) OR (reward_spell_cast_id IS NOT NULL AND (override_mask & 35184372088832) <> 0)),
    CHECK ((reward_mail_template_id IS NULL AND (override_mask & 70368744177664) = 0) OR (reward_mail_template_id IS NOT NULL AND (override_mask & 70368744177664) <> 0)),
    CHECK ((reward_mail_delay_sec IS NULL AND (override_mask & 140737488355328) = 0) OR (reward_mail_delay_sec IS NOT NULL AND (override_mask & 140737488355328) <> 0)),
    CHECK ((reward_honor_addition IS NULL AND (override_mask & 281474976710656) = 0) OR (reward_honor_addition IS NOT NULL AND (override_mask & 281474976710656) <> 0)),
    CHECK ((reward_honor_multiplier IS NULL AND (override_mask & 562949953421312) = 0) OR (reward_honor_multiplier IS NOT NULL AND (override_mask & 562949953421312) <> 0)),
    CHECK ((reward_honorable_kills IS NULL AND (override_mask & 1125899906842624) = 0) OR (reward_honorable_kills IS NOT NULL AND (override_mask & 1125899906842624) <> 0)),
    CHECK ((point_map_id IS NULL AND (override_mask & 2251799813685248) = 0) OR (point_map_id IS NOT NULL AND (override_mask & 2251799813685248) <> 0)),
    CHECK ((point_x IS NULL AND (override_mask & 4503599627370496) = 0) OR (point_x IS NOT NULL AND (override_mask & 4503599627370496) <> 0)),
    CHECK ((point_y IS NULL AND (override_mask & 9007199254740992) = 0) OR (point_y IS NOT NULL AND (override_mask & 9007199254740992) <> 0)),
    CHECK ((point_opt IS NULL AND (override_mask & 18014398509481984) = 0) OR (point_opt IS NOT NULL AND (override_mask & 18014398509481984) <> 0))
);
CREATE INDEX ix_quest_template_override__required_condition_id ON quest_template_override (required_condition_id);
CREATE INDEX ix_quest_template_override__prev_quest_id ON quest_template_override (prev_quest_id);
CREATE INDEX ix_quest_template_override__next_quest_id ON quest_template_override (next_quest_id);
CREATE INDEX ix_quest_template_override__breadcrumb_for_quest_id ON quest_template_override (breadcrumb_for_quest_id);
CREATE INDEX ix_quest_template_override__next_quest_in_chain ON quest_template_override (next_quest_in_chain);
CREATE INDEX ix_quest_template_override__src_item_id ON quest_template_override (src_item_id);

-- source: quest_template.ReqItem*1..6, ReqSource*1..4 (B6)
CREATE TABLE quest_req_item (
    quest_id INTEGER NOT NULL,  -- <- quest_template.entry
    item_kind VARCHAR(8) NOT NULL CHECK (item_kind IN ('required', 'source')),
    slot INTEGER NOT NULL CHECK (slot BETWEEN 1 AND 6),
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    item_id INTEGER,  -- <- quest_template.ReqItemId1, quest_template.ReqItemId2, quest_template.ReqItemId3, quest_template.ReqItemId4, quest_template.ReqItemId5, quest_template.ReqItemId6, quest_template.ReqSourceId1, quest_template.ReqSourceId2, quest_template.ReqSourceId3, quest_template.ReqSourceId4
    item_count INTEGER NOT NULL,  -- <- quest_template.ReqItemCount1, quest_template.ReqItemCount2, quest_template.ReqItemCount3, quest_template.ReqItemCount4, quest_template.ReqItemCount5, quest_template.ReqItemCount6, quest_template.ReqSourceCount1, quest_template.ReqSourceCount2, quest_template.ReqSourceCount3, quest_template.ReqSourceCount4
    PRIMARY KEY (quest_id, item_kind, slot, expansion_mask),
    FOREIGN KEY (quest_id) REFERENCES quest_template (entry),
    FOREIGN KEY (item_id) REFERENCES item_template (entry)
);
CREATE INDEX ix_quest_req_item__item_id ON quest_req_item (item_id);

-- source: quest_template.ReqCreatureOrGO*, ReqSpellCast*, ObjectiveText* (same index j, B6)
CREATE TABLE quest_req_goal (
    quest_id INTEGER NOT NULL,  -- <- quest_template.entry
    slot INTEGER NOT NULL CHECK (slot BETWEEN 1 AND 4),
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    creature_id INTEGER,  -- <- quest_template.ReqCreatureOrGOId1, quest_template.ReqCreatureOrGOId2, quest_template.ReqCreatureOrGOId3, quest_template.ReqCreatureOrGOId4 | legacy > 0
    gameobject_id INTEGER,  -- <- quest_template.ReqCreatureOrGOId1, quest_template.ReqCreatureOrGOId2, quest_template.ReqCreatureOrGOId3, quest_template.ReqCreatureOrGOId4 | legacy < 0
    target_count INTEGER NOT NULL,  -- <- quest_template.ReqCreatureOrGOCount1, quest_template.ReqCreatureOrGOCount2, quest_template.ReqCreatureOrGOCount3, quest_template.ReqCreatureOrGOCount4
    spell_cast_id INTEGER,  -- <- quest_template.ReqSpellCast1, quest_template.ReqSpellCast2, quest_template.ReqSpellCast3, quest_template.ReqSpellCast4
    objective_text TEXT,  -- <- quest_template.ObjectiveText1, quest_template.ObjectiveText2, quest_template.ObjectiveText3, quest_template.ObjectiveText4
    PRIMARY KEY (quest_id, slot, expansion_mask),
    FOREIGN KEY (quest_id) REFERENCES quest_template (entry),
    FOREIGN KEY (creature_id) REFERENCES creature_template (entry),
    FOREIGN KEY (gameobject_id) REFERENCES gameobject_template (entry),
    CHECK (creature_id IS NULL OR gameobject_id IS NULL)
);
CREATE INDEX ix_quest_req_goal__creature_id ON quest_req_goal (creature_id);
CREATE INDEX ix_quest_req_goal__gameobject_id ON quest_req_goal (gameobject_id);

-- source: quest_template.RewItem*, RewChoiceItem*
CREATE TABLE quest_reward_item (
    quest_id INTEGER NOT NULL,  -- <- quest_template.entry
    reward_kind VARCHAR(8) NOT NULL CHECK (reward_kind IN ('fixed', 'choice')),
    slot INTEGER NOT NULL CHECK (slot BETWEEN 1 AND 6),
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    item_id INTEGER,  -- <- quest_template.RewItemId1, quest_template.RewItemId2, quest_template.RewItemId3, quest_template.RewItemId4, quest_template.RewChoiceItemId1, quest_template.RewChoiceItemId2, quest_template.RewChoiceItemId3, quest_template.RewChoiceItemId4, quest_template.RewChoiceItemId5, quest_template.RewChoiceItemId6
    item_count INTEGER NOT NULL,  -- <- quest_template.RewItemCount1, quest_template.RewItemCount2, quest_template.RewItemCount3, quest_template.RewItemCount4, quest_template.RewChoiceItemCount1, quest_template.RewChoiceItemCount2, quest_template.RewChoiceItemCount3, quest_template.RewChoiceItemCount4, quest_template.RewChoiceItemCount5, quest_template.RewChoiceItemCount6
    PRIMARY KEY (quest_id, reward_kind, slot, expansion_mask),
    FOREIGN KEY (quest_id) REFERENCES quest_template (entry),
    FOREIGN KEY (item_id) REFERENCES item_template (entry)
);
CREATE INDEX ix_quest_reward_item__item_id ON quest_reward_item (item_id);

-- source: quest_template.RewRep*1..5
CREATE TABLE quest_reward_reputation (
    quest_id INTEGER NOT NULL,  -- <- quest_template.entry
    slot INTEGER NOT NULL CHECK (slot BETWEEN 1 AND 5),
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    faction_id INTEGER NOT NULL,  -- <- quest_template.RewRepFaction1, quest_template.RewRepFaction2, quest_template.RewRepFaction3, quest_template.RewRepFaction4, quest_template.RewRepFaction5
    value_id INTEGER NOT NULL,  -- <- quest_template.RewRepValueId1, quest_template.RewRepValueId2, quest_template.RewRepValueId3, quest_template.RewRepValueId4, quest_template.RewRepValueId5
    value INTEGER NOT NULL,  -- <- quest_template.RewRepValue1, quest_template.RewRepValue2, quest_template.RewRepValue3, quest_template.RewRepValue4, quest_template.RewRepValue5
    max_value INTEGER NOT NULL,  -- <- quest_template.RewMaxRepValue1, quest_template.RewMaxRepValue2, quest_template.RewMaxRepValue3, quest_template.RewMaxRepValue4, quest_template.RewMaxRepValue5
    PRIMARY KEY (quest_id, slot, expansion_mask),
    FOREIGN KEY (quest_id) REFERENCES quest_template (entry)
);

-- source: quest_template.*Emote*
CREATE TABLE quest_emote (
    quest_id INTEGER NOT NULL,  -- <- quest_template.entry
    phase VARCHAR(16) NOT NULL CHECK (phase IN ('details', 'offer_reward', 'incomplete', 'complete')),
    slot INTEGER NOT NULL CHECK (slot BETWEEN 1 AND 4),
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    emote_id INTEGER NOT NULL,  -- <- quest_template.DetailsEmote1, quest_template.DetailsEmote2, quest_template.DetailsEmote3, quest_template.DetailsEmote4, quest_template.OfferRewardEmote1, quest_template.OfferRewardEmote2, quest_template.OfferRewardEmote3, quest_template.OfferRewardEmote4, quest_template.IncompleteEmote, quest_template.CompleteEmote
    delay_ms BIGINT NOT NULL,  -- <- quest_template.DetailsEmoteDelay1, quest_template.DetailsEmoteDelay2, quest_template.DetailsEmoteDelay3, quest_template.DetailsEmoteDelay4, quest_template.OfferRewardEmoteDelay1, quest_template.OfferRewardEmoteDelay2, quest_template.OfferRewardEmoteDelay3, quest_template.OfferRewardEmoteDelay4, quest_template.IncompleteEmoteDelay, quest_template.CompleteEmoteDelay
    PRIMARY KEY (quest_id, phase, slot, expansion_mask),
    FOREIGN KEY (quest_id) REFERENCES quest_template (entry)
);

-- source: creature_questrelation (start) + creature_involvedrelation (end)
CREATE TABLE creature_quest (
    creature_id INTEGER NOT NULL,  -- <- creature_questrelation.id, creature_involvedrelation.id
    quest_id INTEGER NOT NULL,  -- <- creature_questrelation.quest, creature_involvedrelation.quest
    role VARCHAR(8) NOT NULL CHECK (role IN ('start', 'end')),
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    PRIMARY KEY (creature_id, quest_id, role),
    FOREIGN KEY (creature_id) REFERENCES creature_template (entry),
    FOREIGN KEY (quest_id) REFERENCES quest_template (entry)
);
CREATE INDEX ix_creature_quest__quest_id ON creature_quest (quest_id);

-- source: gameobject_questrelation (start) + gameobject_involvedrelation (end)
CREATE TABLE gameobject_quest (
    gameobject_id INTEGER NOT NULL,  -- <- gameobject_questrelation.id, gameobject_involvedrelation.id
    quest_id INTEGER NOT NULL,  -- <- gameobject_questrelation.quest, gameobject_involvedrelation.quest
    role VARCHAR(8) NOT NULL CHECK (role IN ('start', 'end')),
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    PRIMARY KEY (gameobject_id, quest_id, role),
    FOREIGN KEY (gameobject_id) REFERENCES gameobject_template (entry),
    FOREIGN KEY (quest_id) REFERENCES quest_template (entry)
);
CREATE INDEX ix_gameobject_quest__quest_id ON gameobject_quest (quest_id);

-- source: areatrigger_involvedrelation
CREATE TABLE areatrigger_quest (
    areatrigger_id INTEGER NOT NULL,  -- <- areatrigger_involvedrelation.id | AreaTrigger.dbc
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    quest_id INTEGER NOT NULL,  -- <- areatrigger_involvedrelation.quest
    PRIMARY KEY (areatrigger_id, expansion_mask),
    FOREIGN KEY (quest_id) REFERENCES quest_template (entry)
);
CREATE INDEX ix_areatrigger_quest__quest_id ON areatrigger_quest (quest_id);

-- Header of an ordered list: a POI version = its attributes + its whole polygon (D25).
-- source: quest_poi (w; v rows not read: R-UNREAD)
CREATE TABLE quest_poi (
    quest_id INTEGER NOT NULL,  -- <- quest_poi.questId
    poi_id INTEGER NOT NULL,  -- <- quest_poi.poiId
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    objective_index INTEGER NOT NULL,  -- <- quest_poi.objIndex
    map_id BIGINT NOT NULL,  -- <- quest_poi.mapId
    area_id INTEGER NOT NULL,  -- <- quest_poi.mapAreaId
    floor_id INTEGER NOT NULL,  -- <- quest_poi.floorId
    unk_3 BIGINT NOT NULL,  -- <- quest_poi.unk3
    unk_4 BIGINT NOT NULL,  -- <- quest_poi.unk4
    PRIMARY KEY (quest_id, poi_id, expansion_mask),
    FOREIGN KEY (quest_id) REFERENCES quest_template (entry)
);

-- source: quest_poi_points
CREATE TABLE quest_poi_point (
    quest_id INTEGER NOT NULL,  -- <- quest_poi_points.questId
    poi_id INTEGER NOT NULL,  -- <- quest_poi_points.poiId
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    point_index INTEGER NOT NULL CHECK (point_index >= 0),  -- legacy row order (the table has no key)
    x INTEGER NOT NULL,  -- <- quest_poi_points.x
    y INTEGER NOT NULL,  -- <- quest_poi_points.y
    PRIMARY KEY (quest_id, poi_id, expansion_mask, point_index),
    FOREIGN KEY (quest_id, poi_id, expansion_mask) REFERENCES quest_poi (quest_id, poi_id, expansion_mask)
);

-- =====================================================================================
-- 7. Butin
-- =====================================================================================

-- source: reference_loot_template(_names) entries + every referenced id
CREATE TABLE loot_reference (
    id BIGINT NOT NULL,  -- <- reference_loot_template.entry, reference_loot_template_names.entry
    PRIMARY KEY (id)
);

-- source: reference_loot_template_names
CREATE TABLE loot_reference_name (
    loot_reference_id BIGINT NOT NULL,  -- <- reference_loot_template_names.entry
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    name TEXT NOT NULL,  -- <- reference_loot_template_names.name
    PRIMARY KEY (loot_reference_id, expansion_mask),
    FOREIGN KEY (loot_reference_id) REFERENCES loot_reference (id)
);

-- Unified loot (D9). Sum of chances per (loot, group) is checked per expansion by the auditor.
-- source: 12 *_loot_template, rows with mincountOrRef >= 0
CREATE TABLE loot_item (
    loot_type VARCHAR(16) NOT NULL CHECK (loot_type IN ('creature', 'disenchant', 'fishing', 'gameobject', 'item', 'mail', 'milling', 'pickpocketing', 'prospecting', 'reference', 'skinning', 'spell')),  -- source table; 'reference' = content of a loot_reference
    loot_id INTEGER NOT NULL,  -- <- creature_loot_template.entry, disenchant_loot_template.entry, fishing_loot_template.entry, gameobject_loot_template.entry, item_loot_template.entry, mail_loot_template.entry, milling_loot_template.entry, pickpocketing_loot_template.entry, prospecting_loot_template.entry, reference_loot_template.entry, skinning_loot_template.entry, spell_loot_template.entry
    item_id INTEGER NOT NULL,  -- <- creature_loot_template.item, disenchant_loot_template.item, fishing_loot_template.item, gameobject_loot_template.item, item_loot_template.item, mail_loot_template.item, milling_loot_template.item, pickpocketing_loot_template.item, prospecting_loot_template.item, reference_loot_template.item, skinning_loot_template.item, spell_loot_template.item
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    chance DOUBLE PRECISION NOT NULL CHECK (chance >= 0),  -- <- creature_loot_template.ChanceOrQuestChance, disenchant_loot_template.ChanceOrQuestChance, fishing_loot_template.ChanceOrQuestChance, gameobject_loot_template.ChanceOrQuestChance, item_loot_template.ChanceOrQuestChance, mail_loot_template.ChanceOrQuestChance, milling_loot_template.ChanceOrQuestChance, pickpocketing_loot_template.ChanceOrQuestChance, prospecting_loot_template.ChanceOrQuestChance, reference_loot_template.ChanceOrQuestChance, skinning_loot_template.ChanceOrQuestChance, spell_loot_template.ChanceOrQuestChance | abs(legacy)
    needs_quest INTEGER NOT NULL CHECK (needs_quest IN (0, 1)),  -- <- creature_loot_template.ChanceOrQuestChance, disenchant_loot_template.ChanceOrQuestChance, fishing_loot_template.ChanceOrQuestChance, gameobject_loot_template.ChanceOrQuestChance, item_loot_template.ChanceOrQuestChance, mail_loot_template.ChanceOrQuestChance, milling_loot_template.ChanceOrQuestChance, pickpocketing_loot_template.ChanceOrQuestChance, prospecting_loot_template.ChanceOrQuestChance, reference_loot_template.ChanceOrQuestChance, skinning_loot_template.ChanceOrQuestChance, spell_loot_template.ChanceOrQuestChance | 1 = legacy negative chance
    group_id INTEGER NOT NULL,  -- <- creature_loot_template.groupid, disenchant_loot_template.groupid, fishing_loot_template.groupid, gameobject_loot_template.groupid, item_loot_template.groupid, mail_loot_template.groupid, milling_loot_template.groupid, pickpocketing_loot_template.groupid, prospecting_loot_template.groupid, reference_loot_template.groupid, skinning_loot_template.groupid, spell_loot_template.groupid
    min_count INTEGER NOT NULL,  -- <- creature_loot_template.mincountOrRef, disenchant_loot_template.mincountOrRef, fishing_loot_template.mincountOrRef, gameobject_loot_template.mincountOrRef, item_loot_template.mincountOrRef, mail_loot_template.mincountOrRef, milling_loot_template.mincountOrRef, pickpocketing_loot_template.mincountOrRef, prospecting_loot_template.mincountOrRef, reference_loot_template.mincountOrRef, skinning_loot_template.mincountOrRef, spell_loot_template.mincountOrRef | legacy mincountOrRef >= 0
    max_count INTEGER NOT NULL,  -- <- creature_loot_template.maxcount, disenchant_loot_template.maxcount, fishing_loot_template.maxcount, gameobject_loot_template.maxcount, item_loot_template.maxcount, mail_loot_template.maxcount, milling_loot_template.maxcount, pickpocketing_loot_template.maxcount, prospecting_loot_template.maxcount, reference_loot_template.maxcount, skinning_loot_template.maxcount, spell_loot_template.maxcount
    condition_id INTEGER,  -- <- creature_loot_template.condition_id, disenchant_loot_template.condition_id, fishing_loot_template.condition_id, gameobject_loot_template.condition_id, item_loot_template.condition_id, mail_loot_template.condition_id, milling_loot_template.condition_id, pickpocketing_loot_template.condition_id, prospecting_loot_template.condition_id, reference_loot_template.condition_id, skinning_loot_template.condition_id, spell_loot_template.condition_id
    comment TEXT,  -- <- creature_loot_template.comments, disenchant_loot_template.comments, fishing_loot_template.comments, gameobject_loot_template.comments, item_loot_template.comments, mail_loot_template.comments, pickpocketing_loot_template.comments, prospecting_loot_template.comments, reference_loot_template.comments, skinning_loot_template.comments
    PRIMARY KEY (loot_type, loot_id, item_id, expansion_mask),
    FOREIGN KEY (item_id) REFERENCES item_template (entry),
    FOREIGN KEY (condition_id) REFERENCES conditions (id)
);
CREATE INDEX ix_loot_item__item_id ON loot_item (item_id);
CREATE INDEX ix_loot_item__condition_id ON loot_item (condition_id);

-- source: 12 *_loot_template, rows with mincountOrRef < 0
CREATE TABLE loot_reference_link (
    loot_type VARCHAR(16) NOT NULL CHECK (loot_type IN ('creature', 'disenchant', 'fishing', 'gameobject', 'item', 'mail', 'milling', 'pickpocketing', 'prospecting', 'reference', 'skinning', 'spell')),
    loot_id INTEGER NOT NULL,  -- <- creature_loot_template.entry, disenchant_loot_template.entry, fishing_loot_template.entry, gameobject_loot_template.entry, item_loot_template.entry, mail_loot_template.entry, milling_loot_template.entry, pickpocketing_loot_template.entry, prospecting_loot_template.entry, reference_loot_template.entry, skinning_loot_template.entry, spell_loot_template.entry
    loot_reference_id BIGINT NOT NULL,  -- <- creature_loot_template.mincountOrRef, disenchant_loot_template.mincountOrRef, fishing_loot_template.mincountOrRef, gameobject_loot_template.mincountOrRef, item_loot_template.mincountOrRef, mail_loot_template.mincountOrRef, milling_loot_template.mincountOrRef, pickpocketing_loot_template.mincountOrRef, prospecting_loot_template.mincountOrRef, reference_loot_template.mincountOrRef, skinning_loot_template.mincountOrRef, spell_loot_template.mincountOrRef | -legacy mincountOrRef
    occurrence INTEGER NOT NULL CHECK (occurrence >= 0),  -- same reference twice in one loot: canonical order (A2)
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    chance DOUBLE PRECISION NOT NULL CHECK (chance >= 0),  -- <- creature_loot_template.ChanceOrQuestChance, disenchant_loot_template.ChanceOrQuestChance, fishing_loot_template.ChanceOrQuestChance, gameobject_loot_template.ChanceOrQuestChance, item_loot_template.ChanceOrQuestChance, mail_loot_template.ChanceOrQuestChance, milling_loot_template.ChanceOrQuestChance, pickpocketing_loot_template.ChanceOrQuestChance, prospecting_loot_template.ChanceOrQuestChance, reference_loot_template.ChanceOrQuestChance, skinning_loot_template.ChanceOrQuestChance, spell_loot_template.ChanceOrQuestChance
    needs_quest INTEGER NOT NULL CHECK (needs_quest IN (0, 1)),
    group_id INTEGER NOT NULL,  -- <- creature_loot_template.groupid, disenchant_loot_template.groupid, fishing_loot_template.groupid, gameobject_loot_template.groupid, item_loot_template.groupid, mail_loot_template.groupid, milling_loot_template.groupid, pickpocketing_loot_template.groupid, prospecting_loot_template.groupid, reference_loot_template.groupid, skinning_loot_template.groupid, spell_loot_template.groupid
    max_count INTEGER NOT NULL,  -- <- creature_loot_template.maxcount, disenchant_loot_template.maxcount, fishing_loot_template.maxcount, gameobject_loot_template.maxcount, item_loot_template.maxcount, mail_loot_template.maxcount, milling_loot_template.maxcount, pickpocketing_loot_template.maxcount, prospecting_loot_template.maxcount, reference_loot_template.maxcount, skinning_loot_template.maxcount, spell_loot_template.maxcount | number of rolls
    condition_id INTEGER,  -- <- creature_loot_template.condition_id, disenchant_loot_template.condition_id, fishing_loot_template.condition_id, gameobject_loot_template.condition_id, item_loot_template.condition_id, mail_loot_template.condition_id, milling_loot_template.condition_id, pickpocketing_loot_template.condition_id, prospecting_loot_template.condition_id, reference_loot_template.condition_id, skinning_loot_template.condition_id, spell_loot_template.condition_id
    comment TEXT,
    placeholder_item_id INTEGER,  -- <- creature_loot_template.item, disenchant_loot_template.item, fishing_loot_template.item, gameobject_loot_template.item, item_loot_template.item, mail_loot_template.item, milling_loot_template.item, pickpocketing_loot_template.item, prospecting_loot_template.item, reference_loot_template.item, skinning_loot_template.item, spell_loot_template.item | item value of the legacy reference row, read by LootMgr for grouped references (IsItemAlreadyIn, HasQuestForItem); NULL = the reference id itself (R-LOOTREF)
    PRIMARY KEY (loot_type, loot_id, loot_reference_id, occurrence, expansion_mask),
    FOREIGN KEY (loot_reference_id) REFERENCES loot_reference (id),
    FOREIGN KEY (condition_id) REFERENCES conditions (id)
);
CREATE INDEX ix_loot_reference_link__loot_reference_id ON loot_reference_link (loot_reference_id);
CREATE INDEX ix_loot_reference_link__condition_id ON loot_reference_link (condition_id);

-- =====================================================================================
-- 8. Vendors and trainers
-- =====================================================================================

-- source: npc_vendor_template.entry (shared lists, id kept) + npc_vendor.entry (personal lists, id = 1000000 + creature entry)
CREATE TABLE vendor_list (
    id INTEGER NOT NULL,  -- <- npc_vendor_template.entry, npc_vendor.entry
    PRIMARY KEY (id)
);

-- source: npc_vendor + npc_vendor_template
CREATE TABLE vendor_list_item (
    vendor_list_id INTEGER NOT NULL,  -- <- npc_vendor.entry, npc_vendor_template.entry
    item_id INTEGER NOT NULL,  -- <- npc_vendor.item, npc_vendor_template.item
    extended_cost INTEGER NOT NULL,  -- <- npc_vendor.ExtendedCost, npc_vendor_template.ExtendedCost | 0 in vanilla
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    max_count INTEGER NOT NULL,  -- <- npc_vendor.maxcount, npc_vendor_template.maxcount
    restock_sec BIGINT NOT NULL,  -- <- npc_vendor.incrtime, npc_vendor_template.incrtime
    slot INTEGER NOT NULL,  -- <- npc_vendor.slot, npc_vendor_template.slot
    condition_id INTEGER,  -- <- npc_vendor.condition_id, npc_vendor_template.condition_id
    comment TEXT,  -- <- npc_vendor.comments, npc_vendor_template.comments
    PRIMARY KEY (vendor_list_id, item_id, extended_cost, expansion_mask),
    FOREIGN KEY (vendor_list_id) REFERENCES vendor_list (id),
    FOREIGN KEY (item_id) REFERENCES item_template (entry),
    FOREIGN KEY (condition_id) REFERENCES conditions (id)
);
CREATE INDEX ix_vendor_list_item__item_id ON vendor_list_item (item_id);
CREATE INDEX ix_vendor_list_item__condition_id ON vendor_list_item (condition_id);

-- source: creature_template.VendorTemplateId + npc_vendor (D9a: a creature sells its own list AND a shared one)
CREATE TABLE creature_vendor_list (
    creature_id INTEGER NOT NULL,  -- <- creature_template.VendorTemplateId, npc_vendor.entry
    vendor_list_id INTEGER NOT NULL,  -- <- creature_template.VendorTemplateId, npc_vendor.entry
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    PRIMARY KEY (creature_id, vendor_list_id),
    FOREIGN KEY (creature_id) REFERENCES creature_template (entry),
    FOREIGN KEY (vendor_list_id) REFERENCES vendor_list (id)
);
CREATE INDEX ix_creature_vendor_list__vendor_list_id ON creature_vendor_list (vendor_list_id);

-- source: npc_trainer_template.entry (id kept) + npc_trainer.entry (id = 1000000 + creature entry)
CREATE TABLE trainer_list (
    id INTEGER NOT NULL,  -- <- npc_trainer_template.entry, npc_trainer.entry
    PRIMARY KEY (id)
);

-- source: npc_trainer + npc_trainer_template
CREATE TABLE trainer_list_spell (
    trainer_list_id INTEGER NOT NULL,  -- <- npc_trainer.entry, npc_trainer_template.entry
    spell_id BIGINT NOT NULL,  -- <- npc_trainer.spell, npc_trainer_template.spell
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    spell_cost BIGINT NOT NULL,  -- <- npc_trainer.spellcost, npc_trainer_template.spellcost
    required_skill INTEGER NOT NULL,  -- <- npc_trainer.reqskill, npc_trainer_template.reqskill
    required_skill_value INTEGER NOT NULL,  -- <- npc_trainer.reqskillvalue, npc_trainer_template.reqskillvalue
    required_level INTEGER NOT NULL,  -- <- npc_trainer.reqlevel, npc_trainer_template.reqlevel
    required_ability_1 BIGINT,  -- <- npc_trainer.ReqAbility1, npc_trainer_template.ReqAbility1
    required_ability_2 BIGINT,  -- <- npc_trainer.ReqAbility2, npc_trainer_template.ReqAbility2
    required_ability_3 BIGINT,  -- <- npc_trainer.ReqAbility3, npc_trainer_template.ReqAbility3
    condition_id INTEGER,  -- <- npc_trainer.condition_id, npc_trainer_template.condition_id
    PRIMARY KEY (trainer_list_id, spell_id, expansion_mask),
    FOREIGN KEY (trainer_list_id) REFERENCES trainer_list (id),
    FOREIGN KEY (spell_id) REFERENCES spell (id),
    FOREIGN KEY (condition_id) REFERENCES conditions (id)
);
CREATE INDEX ix_trainer_list_spell__spell_id ON trainer_list_spell (spell_id);
CREATE INDEX ix_trainer_list_spell__condition_id ON trainer_list_spell (condition_id);

-- source: creature_template.TrainerTemplateId + npc_trainer (D9a)
CREATE TABLE creature_trainer_list (
    creature_id INTEGER NOT NULL,  -- <- creature_template.TrainerTemplateId, npc_trainer.entry
    trainer_list_id INTEGER NOT NULL,  -- <- creature_template.TrainerTemplateId, npc_trainer.entry
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    PRIMARY KEY (creature_id, trainer_list_id),
    FOREIGN KEY (creature_id) REFERENCES creature_template (entry),
    FOREIGN KEY (trainer_list_id) REFERENCES trainer_list (id)
);
CREATE INDEX ix_creature_trainer_list__trainer_list_id ON creature_trainer_list (trainer_list_id);

-- =====================================================================================
-- 9. World, instances, battlegrounds, events
-- =====================================================================================

-- source: instance_template
-- x instance_template.ScriptName: D4
CREATE TABLE instance_template (
    map_id INTEGER NOT NULL,  -- <- instance_template.map
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    parent_map_id INTEGER NOT NULL,  -- <- instance_template.parent
    level_min INTEGER NOT NULL,  -- <- instance_template.levelMin
    level_max INTEGER NOT NULL,  -- <- instance_template.levelMax
    max_players INTEGER NOT NULL,  -- <- instance_template.maxPlayers
    reset_delay_days BIGINT NOT NULL,  -- <- instance_template.reset_delay
    mount_allowed INTEGER NOT NULL CHECK (mount_allowed IN (0, 1)),  -- <- instance_template.mountAllowed
    PRIMARY KEY (map_id, expansion_mask)
);

-- Ghost entrance of an instance: read by the 1.12 core (corpse query, graveyard choice); 2.4.3 / 3.3.5a read it from Map.dbc (m_corpseMapID), so their rows never exist here.
-- source: instance_template.ghostEntrance* (1.12 only)
CREATE TABLE instance_ghost_entrance (
    map_id INTEGER NOT NULL,  -- <- instance_template.map
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    ghost_map_id INTEGER NOT NULL,  -- <- instance_template.ghostEntranceMap | map of the corpse / ghost entrance (0 is a map id)
    pos_x DOUBLE PRECISION NOT NULL,  -- <- instance_template.ghostEntranceX
    pos_y DOUBLE PRECISION NOT NULL,  -- <- instance_template.ghostEntranceY
    PRIMARY KEY (map_id, expansion_mask)
);

-- source: access_requirement (w, LFGMgr only ; portal locks stay on areatrigger_teleport, D9c/B7)
CREATE TABLE instance_access (
    map_id INTEGER NOT NULL,  -- <- access_requirement.mapId
    difficulty INTEGER NOT NULL,  -- <- access_requirement.difficulty
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    level_min INTEGER NOT NULL,  -- <- access_requirement.level_min
    level_max INTEGER NOT NULL,  -- <- access_requirement.level_max
    item_level INTEGER NOT NULL,  -- <- access_requirement.item_level
    item_id INTEGER,  -- <- access_requirement.item
    item_2_id INTEGER,  -- <- access_requirement.item2
    quest_done_alliance_id INTEGER,  -- <- access_requirement.quest_done_A
    quest_done_horde_id INTEGER,  -- <- access_requirement.quest_done_H
    completed_achievement_id INTEGER,  -- <- access_requirement.completed_achievement
    quest_failed_text TEXT,  -- <- access_requirement.quest_failed_text
    comment TEXT,  -- <- access_requirement.comment
    PRIMARY KEY (map_id, difficulty, expansion_mask),
    FOREIGN KEY (item_id) REFERENCES item_template (entry),
    FOREIGN KEY (item_2_id) REFERENCES item_template (entry),
    FOREIGN KEY (quest_done_alliance_id) REFERENCES quest_template (entry),
    FOREIGN KEY (quest_done_horde_id) REFERENCES quest_template (entry)
);
CREATE INDEX ix_instance_access__item_id ON instance_access (item_id);
CREATE INDEX ix_instance_access__item_2_id ON instance_access (item_2_id);
CREATE INDEX ix_instance_access__quest_done_alliance_id ON instance_access (quest_done_alliance_id);
CREATE INDEX ix_instance_access__quest_done_horde_id ON instance_access (quest_done_horde_id);

-- source: instance_dungeon_encounters
CREATE TABLE instance_encounter (
    id BIGINT NOT NULL,  -- <- instance_dungeon_encounters.Id
    PRIMARY KEY (id)
);

-- source: instance_dungeon_encounters (DungeonEncounter.dbc) + instance_encounters (D9)
-- x instance_dungeon_encounters.EncounterName2: -> instance_encounter_locale (0 non-empty values)
-- x instance_dungeon_encounters.EncounterName3: -> instance_encounter_locale (0 non-empty values)
-- x instance_dungeon_encounters.EncounterName4: -> instance_encounter_locale (0 non-empty values)
-- x instance_dungeon_encounters.EncounterName5: -> instance_encounter_locale (0 non-empty values)
-- x instance_dungeon_encounters.EncounterName6: -> instance_encounter_locale (0 non-empty values)
-- x instance_dungeon_encounters.EncounterName7: -> instance_encounter_locale (0 non-empty values)
-- x instance_dungeon_encounters.EncounterName8: -> instance_encounter_locale (0 non-empty values)
-- x instance_dungeon_encounters.EncounterName9: -> instance_encounter_locale (0 non-empty values)
-- x instance_dungeon_encounters.EncounterName10: -> instance_encounter_locale (0 non-empty values)
-- x instance_dungeon_encounters.EncounterName11: -> instance_encounter_locale (0 non-empty values)
-- x instance_dungeon_encounters.EncounterName12: -> instance_encounter_locale (0 non-empty values)
-- x instance_dungeon_encounters.EncounterName13: -> instance_encounter_locale (0 non-empty values)
-- x instance_dungeon_encounters.EncounterName14: -> instance_encounter_locale (0 non-empty values)
-- x instance_dungeon_encounters.EncounterName15: -> instance_encounter_locale (0 non-empty values)
-- x instance_dungeon_encounters.EncounterName16: -> instance_encounter_locale (0 non-empty values)
-- x instance_dungeon_encounters.NameLangFlags: DBC language mask, 0 C++ read
CREATE TABLE instance_encounter_version (
    instance_encounter_id BIGINT NOT NULL,  -- <- instance_dungeon_encounters.Id, instance_encounters.entry
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    map_id BIGINT NOT NULL,  -- <- instance_dungeon_encounters.MapId
    difficulty BIGINT NOT NULL,  -- <- instance_dungeon_encounters.Difficulty
    encounter_data BIGINT NOT NULL,  -- <- instance_dungeon_encounters.EncounterData
    encounter_index BIGINT NOT NULL,  -- <- instance_dungeon_encounters.EncounterIndex
    complete_worldstate_id BIGINT NOT NULL,  -- <- instance_dungeon_encounters.CompleteWorldStateID
    name TEXT NOT NULL,  -- <- instance_dungeon_encounters.EncounterName
    spell_icon_id BIGINT NOT NULL,  -- <- instance_dungeon_encounters.SpellIconID
    credit_type INTEGER,  -- <- instance_encounters.creditType | NULL = no instance_encounters row
    credit_entry BIGINT,  -- <- instance_encounters.creditEntry
    last_encounter_dungeon INTEGER,  -- <- instance_encounters.lastEncounterDungeon
    PRIMARY KEY (instance_encounter_id, expansion_mask),
    FOREIGN KEY (instance_encounter_id) REFERENCES instance_encounter (id),
    CHECK ((credit_type IS NULL) = (credit_entry IS NULL))
);

-- source: areatrigger_teleport
CREATE TABLE areatrigger_teleport (
    id INTEGER NOT NULL,  -- <- areatrigger_teleport.id
    PRIMARY KEY (id)
);

-- source: areatrigger_teleport
-- x areatrigger_teleport.status: constant 0 (t)
CREATE TABLE areatrigger_teleport_version (
    areatrigger_teleport_id INTEGER NOT NULL,  -- <- areatrigger_teleport.id
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    name TEXT,  -- <- areatrigger_teleport.name
    required_level INTEGER NOT NULL,  -- <- areatrigger_teleport.required_level
    required_item_id INTEGER,  -- <- areatrigger_teleport.required_item
    required_item_2_id INTEGER,  -- <- areatrigger_teleport.required_item2
    heroic_key_id INTEGER,  -- <- areatrigger_teleport.heroic_key
    heroic_key_2_id INTEGER,  -- <- areatrigger_teleport.heroic_key2
    required_quest_id INTEGER,  -- <- areatrigger_teleport.required_quest_done
    required_quest_heroic_id INTEGER,  -- <- areatrigger_teleport.required_quest_done_heroic
    target_map_id INTEGER NOT NULL,  -- <- areatrigger_teleport.target_map
    target_x DOUBLE PRECISION NOT NULL,  -- <- areatrigger_teleport.target_position_x
    target_y DOUBLE PRECISION NOT NULL,  -- <- areatrigger_teleport.target_position_y
    target_z DOUBLE PRECISION NOT NULL,  -- <- areatrigger_teleport.target_position_z
    target_orientation DOUBLE PRECISION NOT NULL,  -- <- areatrigger_teleport.target_orientation
    condition_id INTEGER,  -- <- areatrigger_teleport.condition_id
    failed_text TEXT,  -- <- areatrigger_teleport.status_failed_text
    PRIMARY KEY (areatrigger_teleport_id, expansion_mask),
    FOREIGN KEY (areatrigger_teleport_id) REFERENCES areatrigger_teleport (id),
    FOREIGN KEY (required_item_id) REFERENCES item_template (entry),
    FOREIGN KEY (required_item_2_id) REFERENCES item_template (entry),
    FOREIGN KEY (heroic_key_id) REFERENCES item_template (entry),
    FOREIGN KEY (heroic_key_2_id) REFERENCES item_template (entry),
    FOREIGN KEY (required_quest_id) REFERENCES quest_template (entry),
    FOREIGN KEY (required_quest_heroic_id) REFERENCES quest_template (entry),
    FOREIGN KEY (condition_id) REFERENCES conditions (id)
);
CREATE INDEX ix_areatrigger_teleport_version__required_item_id ON areatrigger_teleport_version (required_item_id);
CREATE INDEX ix_areatrigger_teleport_version__required_item_2_id ON areatrigger_teleport_version (required_item_2_id);
CREATE INDEX ix_areatrigger_teleport_version__heroic_key_id ON areatrigger_teleport_version (heroic_key_id);
CREATE INDEX ix_areatrigger_teleport_version__heroic_key_2_id ON areatrigger_teleport_version (heroic_key_2_id);
CREATE INDEX ix_areatrigger_teleport_version__required_quest_id ON areatrigger_teleport_version (required_quest_id);
CREATE INDEX ix_areatrigger_teleport_version__required_quest_heroic_id ON areatrigger_teleport_version (required_quest_heroic_id);
CREATE INDEX ix_areatrigger_teleport_version__condition_id ON areatrigger_teleport_version (condition_id);

-- source: areatrigger_tavern
CREATE TABLE areatrigger_tavern (
    areatrigger_id INTEGER NOT NULL,  -- <- areatrigger_tavern.id
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    name TEXT,  -- <- areatrigger_tavern.name
    PRIMARY KEY (areatrigger_id, expansion_mask)
);

-- source: world_safe_locs
CREATE TABLE world_safe_loc (
    id BIGINT NOT NULL,  -- <- world_safe_locs.id
    PRIMARY KEY (id)
);

-- source: world_safe_locs
CREATE TABLE world_safe_loc_version (
    world_safe_loc_id BIGINT NOT NULL,  -- <- world_safe_locs.id
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    map_id BIGINT NOT NULL,  -- <- world_safe_locs.map
    pos_x DOUBLE PRECISION NOT NULL,  -- <- world_safe_locs.x
    pos_y DOUBLE PRECISION NOT NULL,  -- <- world_safe_locs.y
    pos_z DOUBLE PRECISION NOT NULL,  -- <- world_safe_locs.z
    orientation DOUBLE PRECISION NOT NULL,  -- <- world_safe_locs.o
    name TEXT,  -- <- world_safe_locs.name
    PRIMARY KEY (world_safe_loc_id, expansion_mask),
    FOREIGN KEY (world_safe_loc_id) REFERENCES world_safe_loc (id)
);

-- source: game_graveyard_zone
CREATE TABLE graveyard_zone (
    world_safe_loc_id BIGINT NOT NULL,  -- <- game_graveyard_zone.id
    ghost_zone_id INTEGER NOT NULL,  -- <- game_graveyard_zone.ghost_loc
    link_kind INTEGER NOT NULL,  -- <- game_graveyard_zone.link_kind
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    faction INTEGER NOT NULL,  -- <- game_graveyard_zone.faction
    PRIMARY KEY (world_safe_loc_id, ghost_zone_id, link_kind, expansion_mask),
    FOREIGN KEY (world_safe_loc_id) REFERENCES world_safe_loc (id)
);

-- source: battleground_template
CREATE TABLE battleground_template (
    id INTEGER NOT NULL,  -- <- battleground_template.id
    PRIMARY KEY (id)
);

-- source: battleground_template
CREATE TABLE battleground_template_version (
    battleground_template_id INTEGER NOT NULL,  -- <- battleground_template.id
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    min_players_per_team INTEGER NOT NULL,  -- <- battleground_template.MinPlayersPerTeam
    max_players_per_team INTEGER NOT NULL,  -- <- battleground_template.MaxPlayersPerTeam
    min_level INTEGER NOT NULL,  -- <- battleground_template.MinLvl
    max_level INTEGER NOT NULL,  -- <- battleground_template.MaxLvl
    alliance_start_loc_id BIGINT,  -- <- battleground_template.AllianceStartLoc
    horde_start_loc_id BIGINT,  -- <- battleground_template.HordeStartLoc
    start_max_dist DOUBLE PRECISION NOT NULL,  -- <- battleground_template.StartMaxDist
    player_skin_loot_id INTEGER,  -- <- battleground_template.PlayerSkinReflootId | loot_reference id
    PRIMARY KEY (battleground_template_id, expansion_mask),
    FOREIGN KEY (battleground_template_id) REFERENCES battleground_template (id),
    FOREIGN KEY (alliance_start_loc_id) REFERENCES world_safe_loc (id),
    FOREIGN KEY (horde_start_loc_id) REFERENCES world_safe_loc (id)
);
CREATE INDEX ix_battleground_template_version__alliance_start_loc_id ON battleground_template_version (alliance_start_loc_id);
CREATE INDEX ix_battleground_template_version__horde_start_loc_id ON battleground_template_version (horde_start_loc_id);

-- source: battlemaster_entry
CREATE TABLE battlemaster (
    creature_id INTEGER NOT NULL,  -- <- battlemaster_entry.entry
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    battleground_template_id INTEGER NOT NULL,  -- <- battlemaster_entry.bg_template
    PRIMARY KEY (creature_id, expansion_mask),
    FOREIGN KEY (creature_id) REFERENCES creature_template (entry),
    FOREIGN KEY (battleground_template_id) REFERENCES battleground_template (id)
);
CREATE INDEX ix_battlemaster__battleground_template_id ON battlemaster (battleground_template_id);

-- source: battleground_events
CREATE TABLE battleground_event (
    map_id INTEGER NOT NULL,  -- <- battleground_events.map
    event_1 INTEGER NOT NULL,  -- <- battleground_events.event1
    event_2 INTEGER NOT NULL,  -- <- battleground_events.event2
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    description TEXT,  -- <- battleground_events.description
    PRIMARY KEY (map_id, event_1, event_2, expansion_mask)
);

-- Ids collide between expansions (266/438): one version per expansion, no remap (no FK points here).
-- source: game_tele
CREATE TABLE game_tele (
    id INTEGER NOT NULL,  -- <- game_tele.id
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    name VARCHAR(100) NOT NULL,  -- <- game_tele.name
    map_id INTEGER NOT NULL,  -- <- game_tele.map
    pos_x DOUBLE PRECISION NOT NULL,  -- <- game_tele.position_x
    pos_y DOUBLE PRECISION NOT NULL,  -- <- game_tele.position_y
    pos_z DOUBLE PRECISION NOT NULL,  -- <- game_tele.position_z
    orientation DOUBLE PRECISION NOT NULL,  -- <- game_tele.orientation
    PRIMARY KEY (id, expansion_mask)
);

-- source: game_weather (normalised per season, D9)
CREATE TABLE game_weather (
    zone_id INTEGER NOT NULL,  -- <- game_weather.zone
    season VARCHAR(8) NOT NULL CHECK (season IN ('spring', 'summer', 'fall', 'winter')),
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    rain_chance INTEGER NOT NULL,  -- <- game_weather.spring_rain_chance, game_weather.summer_rain_chance, game_weather.fall_rain_chance, game_weather.winter_rain_chance
    snow_chance INTEGER NOT NULL,  -- <- game_weather.spring_snow_chance, game_weather.summer_snow_chance, game_weather.fall_snow_chance, game_weather.winter_snow_chance
    storm_chance INTEGER NOT NULL,  -- <- game_weather.spring_storm_chance, game_weather.summer_storm_chance, game_weather.fall_storm_chance, game_weather.winter_storm_chance
    PRIMARY KEY (zone_id, season, expansion_mask)
);

-- source: taxi_shortcuts
CREATE TABLE taxi_shortcut (
    path_id BIGINT NOT NULL,  -- <- taxi_shortcuts.pathid
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    takeoff_node BIGINT NOT NULL,  -- <- taxi_shortcuts.takeoff
    landing_node BIGINT NOT NULL,  -- <- taxi_shortcuts.landing
    comment TEXT,  -- <- taxi_shortcuts.comments
    PRIMARY KEY (path_id, expansion_mask)
);

-- source: transports
CREATE TABLE transport (
    gameobject_id INTEGER NOT NULL,  -- <- transports.entry
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    name TEXT,  -- <- transports.name
    period_ms INTEGER NOT NULL,  -- <- transports.period
    PRIMARY KEY (gameobject_id, expansion_mask),
    FOREIGN KEY (gameobject_id) REFERENCES gameobject_template (entry)
);

-- source: game_event
CREATE TABLE game_event (
    id INTEGER NOT NULL,  -- <- game_event.entry
    PRIMARY KEY (id)
);

-- source: game_event + game_event_time (D9)
CREATE TABLE game_event_version (
    game_event_id INTEGER NOT NULL,  -- <- game_event.entry, game_event_time.entry
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    schedule_type INTEGER NOT NULL,  -- <- game_event.schedule_type
    occurrence_min BIGINT NOT NULL,  -- <- game_event.occurence
    length_min BIGINT NOT NULL,  -- <- game_event.length
    holiday_id INTEGER NOT NULL,  -- <- game_event.holiday
    linked_to INTEGER NOT NULL,  -- <- game_event.linkedTo
    event_group INTEGER NOT NULL,  -- <- game_event.EventGroup
    start_time VARCHAR(19),  -- <- game_event_time.start_time | 'YYYY-MM-DD hh:mm:ss', NULL = no game_event_time row
    end_time VARCHAR(19),  -- <- game_event_time.end_time
    description TEXT,  -- <- game_event.description
    PRIMARY KEY (game_event_id, expansion_mask),
    FOREIGN KEY (game_event_id) REFERENCES game_event (id)
);

-- source: game_event_creature
CREATE TABLE game_event_creature (
    guid BIGINT NOT NULL,  -- <- game_event_creature.guid
    game_event_id INTEGER NOT NULL,  -- <- game_event_creature.event | abs(legacy)
    despawn INTEGER NOT NULL CHECK (despawn IN (0, 1)),  -- <- game_event_creature.event | 1 = legacy negative event (despawn during event)
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    PRIMARY KEY (guid, game_event_id, despawn),
    FOREIGN KEY (guid) REFERENCES creature (guid),
    FOREIGN KEY (game_event_id) REFERENCES game_event (id)
);
CREATE INDEX ix_game_event_creature__game_event_id ON game_event_creature (game_event_id);

-- source: game_event_gameobject
CREATE TABLE game_event_gameobject (
    guid BIGINT NOT NULL,  -- <- game_event_gameobject.guid
    game_event_id INTEGER NOT NULL,  -- <- game_event_gameobject.event | abs(legacy)
    despawn INTEGER NOT NULL CHECK (despawn IN (0, 1)),  -- <- game_event_gameobject.event
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    PRIMARY KEY (guid, game_event_id, despawn),
    FOREIGN KEY (guid) REFERENCES gameobject (guid),
    FOREIGN KEY (game_event_id) REFERENCES game_event (id)
);
CREATE INDEX ix_game_event_gameobject__game_event_id ON game_event_gameobject (game_event_id);

-- source: game_event_creature_data
CREATE TABLE game_event_creature_data (
    guid BIGINT NOT NULL,  -- <- game_event_creature_data.guid
    game_event_id INTEGER NOT NULL,  -- <- game_event_creature_data.event
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    creature_id INTEGER,  -- <- game_event_creature_data.entry_id
    display_id INTEGER NOT NULL,  -- <- game_event_creature_data.modelid
    equipment_id INTEGER,  -- <- game_event_creature_data.equipment_id
    spell_start_id BIGINT,  -- <- game_event_creature_data.spell_start
    spell_end_id BIGINT,  -- <- game_event_creature_data.spell_end
    vendor_list_id INTEGER,  -- <- game_event_creature_data.vendor_id
    PRIMARY KEY (guid, game_event_id, expansion_mask),
    FOREIGN KEY (guid) REFERENCES creature (guid),
    FOREIGN KEY (game_event_id) REFERENCES game_event (id),
    FOREIGN KEY (creature_id) REFERENCES creature_template (entry),
    FOREIGN KEY (equipment_id) REFERENCES creature_equipment (id),
    FOREIGN KEY (spell_start_id) REFERENCES spell (id),
    FOREIGN KEY (spell_end_id) REFERENCES spell (id),
    FOREIGN KEY (vendor_list_id) REFERENCES vendor_list (id)
);
CREATE INDEX ix_game_event_creature_data__game_event_id ON game_event_creature_data (game_event_id);
CREATE INDEX ix_game_event_creature_data__creature_id ON game_event_creature_data (creature_id);
CREATE INDEX ix_game_event_creature_data__equipment_id ON game_event_creature_data (equipment_id);
CREATE INDEX ix_game_event_creature_data__spell_start_id ON game_event_creature_data (spell_start_id);
CREATE INDEX ix_game_event_creature_data__spell_end_id ON game_event_creature_data (spell_end_id);
CREATE INDEX ix_game_event_creature_data__vendor_list_id ON game_event_creature_data (vendor_list_id);

-- source: game_event_quest
CREATE TABLE game_event_quest (
    quest_id INTEGER NOT NULL,  -- <- game_event_quest.quest
    game_event_id INTEGER NOT NULL,  -- <- game_event_quest.event
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    PRIMARY KEY (quest_id, game_event_id),
    FOREIGN KEY (quest_id) REFERENCES quest_template (entry),
    FOREIGN KEY (game_event_id) REFERENCES game_event (id)
);
CREATE INDEX ix_game_event_quest__game_event_id ON game_event_quest (game_event_id);

-- source: game_event_mail
CREATE TABLE game_event_mail (
    game_event_id INTEGER NOT NULL,  -- <- game_event_mail.event
    race_mask BIGINT NOT NULL,  -- <- game_event_mail.raceMask | semantic flags: bit = race id - 1, absent races dropped (D31 Q8); key column
    quest_id INTEGER NOT NULL,  -- <- game_event_mail.quest | 0 = none (key column)
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    mail_template_id INTEGER NOT NULL,  -- <- game_event_mail.mailTemplateId
    sender_creature_id INTEGER NOT NULL,  -- <- game_event_mail.senderEntry
    PRIMARY KEY (game_event_id, race_mask, quest_id, expansion_mask),
    FOREIGN KEY (game_event_id) REFERENCES game_event (id),
    FOREIGN KEY (sender_creature_id) REFERENCES creature_template (entry)
);
CREATE INDEX ix_game_event_mail__sender_creature_id ON game_event_mail (sender_creature_id);

-- =====================================================================================
-- 10. Players, pets, reputations, vehicles, achievements, LFG
-- =====================================================================================

-- source: player_xp_for_level + exploration_basexp (D9 ; level 0 exists in exploration_basexp, B2.6)
CREATE TABLE player_level_xp (
    level BIGINT NOT NULL CHECK (level BETWEEN -128 AND 255),  -- <- player_xp_for_level.lvl, exploration_basexp.level | exploration_basexp.level is signed 8-bit in the source (D34)
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    xp_for_next_level BIGINT,  -- <- player_xp_for_level.xp_for_next_level
    exploration_base_xp INTEGER,  -- <- exploration_basexp.basexp
    PRIMARY KEY (level, expansion_mask),
    CHECK (xp_for_next_level IS NOT NULL OR exploration_base_xp IS NOT NULL)
);

-- source: player_classlevelstats
CREATE TABLE player_classlevelstats (
    unit_class INTEGER NOT NULL,  -- <- player_classlevelstats.class
    level INTEGER NOT NULL,  -- <- player_classlevelstats.level
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    base_health INTEGER NOT NULL,  -- <- player_classlevelstats.basehp
    base_mana INTEGER NOT NULL,  -- <- player_classlevelstats.basemana
    PRIMARY KEY (unit_class, level, expansion_mask)
);

-- source: player_levelstats
CREATE TABLE player_levelstats (
    race INTEGER NOT NULL,  -- <- player_levelstats.race
    unit_class INTEGER NOT NULL,  -- <- player_levelstats.class
    level INTEGER NOT NULL,  -- <- player_levelstats.level
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    strength INTEGER NOT NULL,  -- <- player_levelstats.str
    agility INTEGER NOT NULL,  -- <- player_levelstats.agi
    stamina INTEGER NOT NULL,  -- <- player_levelstats.sta
    intellect INTEGER NOT NULL,  -- <- player_levelstats.inte
    spirit INTEGER NOT NULL,  -- <- player_levelstats.spi
    PRIMARY KEY (race, unit_class, level, expansion_mask)
);

-- source: playercreateinfo
CREATE TABLE player_create_info (
    race INTEGER NOT NULL,  -- <- playercreateinfo.race
    unit_class INTEGER NOT NULL,  -- <- playercreateinfo.class
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    map_id INTEGER NOT NULL,  -- <- playercreateinfo.map
    zone_id INTEGER NOT NULL,  -- <- playercreateinfo.zone
    pos_x DOUBLE PRECISION NOT NULL,  -- <- playercreateinfo.position_x
    pos_y DOUBLE PRECISION NOT NULL,  -- <- playercreateinfo.position_y
    pos_z DOUBLE PRECISION NOT NULL,  -- <- playercreateinfo.position_z
    orientation DOUBLE PRECISION NOT NULL,  -- <- playercreateinfo.orientation
    PRIMARY KEY (race, unit_class, expansion_mask)
);

-- source: playercreateinfo_action
CREATE TABLE player_create_action (
    race INTEGER NOT NULL,  -- <- playercreateinfo_action.race
    unit_class INTEGER NOT NULL,  -- <- playercreateinfo_action.class
    button INTEGER NOT NULL,  -- <- playercreateinfo_action.button
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    action BIGINT NOT NULL,  -- <- playercreateinfo_action.action
    action_type INTEGER NOT NULL,  -- <- playercreateinfo_action.type
    PRIMARY KEY (race, unit_class, button, expansion_mask)
);

-- source: playercreateinfo_skills
CREATE TABLE player_create_skill (
    race_mask BIGINT NOT NULL,  -- <- playercreateinfo_skills.raceMask | semantic flags: bit = race id - 1, absent races dropped (D31 Q8); key column
    class_mask BIGINT NOT NULL,  -- <- playercreateinfo_skills.classMask | semantic flags: bit = class id - 1, absent classes dropped (D31 Q8); key column
    skill_id INTEGER NOT NULL,  -- <- playercreateinfo_skills.skill
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    step INTEGER NOT NULL,  -- <- playercreateinfo_skills.step
    note TEXT,  -- <- playercreateinfo_skills.note
    PRIMARY KEY (race_mask, class_mask, skill_id, expansion_mask)
);

-- source: playercreateinfo_spell
CREATE TABLE player_create_spell (
    race INTEGER NOT NULL,  -- <- playercreateinfo_spell.race
    unit_class INTEGER NOT NULL,  -- <- playercreateinfo_spell.class
    spell_id BIGINT NOT NULL,  -- <- playercreateinfo_spell.Spell
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    note TEXT,  -- <- playercreateinfo_spell.Note
    PRIMARY KEY (race, unit_class, spell_id, expansion_mask),
    FOREIGN KEY (spell_id) REFERENCES spell (id)
);
CREATE INDEX ix_player_create_spell__spell_id ON player_create_spell (spell_id);

-- creature_id 1 = generic hunter pet row (no creature_template 1 FK issue: auditor).
-- source: pet_levelstats
CREATE TABLE pet_levelstats (
    creature_id INTEGER NOT NULL,  -- <- pet_levelstats.creature_entry
    level INTEGER NOT NULL,  -- <- pet_levelstats.level
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    health INTEGER NOT NULL,  -- <- pet_levelstats.hp
    mana INTEGER NOT NULL,  -- <- pet_levelstats.mana
    armor BIGINT NOT NULL,  -- <- pet_levelstats.armor
    strength INTEGER NOT NULL,  -- <- pet_levelstats.str
    agility INTEGER NOT NULL,  -- <- pet_levelstats.agi
    stamina INTEGER NOT NULL,  -- <- pet_levelstats.sta
    intellect INTEGER NOT NULL,  -- <- pet_levelstats.inte
    spirit INTEGER NOT NULL,  -- <- pet_levelstats.spi
    PRIMARY KEY (creature_id, level, expansion_mask),
    FOREIGN KEY (creature_id) REFERENCES creature_template (entry)
);

-- source: pet_name_generation
CREATE TABLE pet_name_generation (
    id INTEGER NOT NULL,  -- <- pet_name_generation.id
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    word VARCHAR(255) NOT NULL,  -- <- pet_name_generation.word
    creature_id INTEGER NOT NULL,  -- <- pet_name_generation.entry
    half INTEGER NOT NULL CHECK (half IN (0, 1)),  -- <- pet_name_generation.half
    PRIMARY KEY (id, expansion_mask)
);

-- source: petcreateinfo_spell (v/t)
CREATE TABLE pet_create_spell (
    creature_id INTEGER NOT NULL,  -- <- petcreateinfo_spell.entry
    slot INTEGER NOT NULL CHECK (slot BETWEEN 1 AND 4),
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    spell_id BIGINT NOT NULL,  -- <- petcreateinfo_spell.Spell1, petcreateinfo_spell.Spell2, petcreateinfo_spell.Spell3, petcreateinfo_spell.Spell4
    PRIMARY KEY (creature_id, slot, expansion_mask),
    FOREIGN KEY (creature_id) REFERENCES creature_template (entry),
    FOREIGN KEY (spell_id) REFERENCES spell (id)
);
CREATE INDEX ix_pet_create_spell__spell_id ON pet_create_spell (spell_id);

-- source: reputation_reward_rate
CREATE TABLE reputation_reward_rate (
    faction_id INTEGER NOT NULL,  -- <- reputation_reward_rate.faction
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    quest_rate DOUBLE PRECISION NOT NULL,  -- <- reputation_reward_rate.quest_rate
    creature_rate DOUBLE PRECISION NOT NULL,  -- <- reputation_reward_rate.creature_rate
    spell_rate DOUBLE PRECISION NOT NULL,  -- <- reputation_reward_rate.spell_rate
    PRIMARY KEY (faction_id, expansion_mask)
);

-- source: reputation_spillover_template (D9)
CREATE TABLE reputation_spillover (
    faction_id INTEGER NOT NULL,  -- <- reputation_spillover_template.faction
    slot INTEGER NOT NULL CHECK (slot BETWEEN 1 AND 4),
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    target_faction_id INTEGER NOT NULL,  -- <- reputation_spillover_template.faction1, reputation_spillover_template.faction2, reputation_spillover_template.faction3, reputation_spillover_template.faction4
    rate DOUBLE PRECISION NOT NULL,  -- <- reputation_spillover_template.rate_1, reputation_spillover_template.rate_2, reputation_spillover_template.rate_3, reputation_spillover_template.rate_4
    max_rank INTEGER NOT NULL,  -- <- reputation_spillover_template.rank_1, reputation_spillover_template.rank_2, reputation_spillover_template.rank_3, reputation_spillover_template.rank_4
    PRIMARY KEY (faction_id, slot, expansion_mask)
);

-- source: mail_level_reward
CREATE TABLE mail_level_reward (
    level INTEGER NOT NULL,  -- <- mail_level_reward.level
    race_mask BIGINT NOT NULL,  -- <- mail_level_reward.raceMask | semantic flags: bit = race id - 1, absent races dropped (D31 Q8); key column
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    mail_template_id INTEGER NOT NULL,  -- <- mail_level_reward.mailTemplateId
    sender_creature_id INTEGER NOT NULL,  -- <- mail_level_reward.senderEntry
    PRIMARY KEY (level, race_mask, expansion_mask),
    FOREIGN KEY (sender_creature_id) REFERENCES creature_template (entry)
);
CREATE INDEX ix_mail_level_reward__sender_creature_id ON mail_level_reward (sender_creature_id);

-- Same (creature, spell, cast_flags) twice for Alliance/Horde quests (B2.3): technical key, natural tuple unique (auditor).
-- source: npc_spellclick_spells (w; v rows not read: R-UNREAD)
CREATE TABLE npc_spellclick_spell (
    id INTEGER NOT NULL,  -- technical key (generator, sorted by natural tuple); natural uniqueness: auditor
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),
    creature_id INTEGER NOT NULL,  -- <- npc_spellclick_spells.npc_entry
    spell_id BIGINT,  -- <- npc_spellclick_spells.spell_id | NULL = legacy 0: no spell, the click only runs the creature script (spell can be 0 for special or custom cases)
    quest_start_id INTEGER,  -- <- npc_spellclick_spells.quest_start
    quest_start_active INTEGER NOT NULL CHECK (quest_start_active IN (0, 1)),  -- <- npc_spellclick_spells.quest_start_active
    quest_end_id INTEGER,  -- <- npc_spellclick_spells.quest_end
    cast_flags BIGINT NOT NULL,  -- <- npc_spellclick_spells.cast_flags | semantic flags
    condition_id INTEGER,  -- <- npc_spellclick_spells.condition_id
    PRIMARY KEY (id),
    FOREIGN KEY (creature_id) REFERENCES creature_template (entry),
    FOREIGN KEY (spell_id) REFERENCES spell (id),
    FOREIGN KEY (quest_start_id) REFERENCES quest_template (entry),
    FOREIGN KEY (quest_end_id) REFERENCES quest_template (entry),
    FOREIGN KEY (condition_id) REFERENCES conditions (id)
);
CREATE INDEX ix_npc_spellclick_spell__creature_id_spell_id ON npc_spellclick_spell (creature_id, spell_id);
CREATE INDEX ix_npc_spellclick_spell__spell_id ON npc_spellclick_spell (spell_id);
CREATE INDEX ix_npc_spellclick_spell__quest_start_id ON npc_spellclick_spell (quest_start_id);
CREATE INDEX ix_npc_spellclick_spell__quest_end_id ON npc_spellclick_spell (quest_end_id);
CREATE INDEX ix_npc_spellclick_spell__condition_id ON npc_spellclick_spell (condition_id);

-- source: vehicle_accessory (w; v rows not read: R-UNREAD)
CREATE TABLE vehicle_accessory (
    vehicle_creature_id INTEGER NOT NULL,  -- <- vehicle_accessory.vehicle_entry
    seat_id INTEGER NOT NULL,  -- <- vehicle_accessory.seat
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    accessory_creature_id INTEGER NOT NULL,  -- <- vehicle_accessory.accessory_entry
    ride_spell_id BIGINT,  -- <- vehicle_accessory.RideSpellId
    comment TEXT,  -- <- vehicle_accessory.comment
    PRIMARY KEY (vehicle_creature_id, seat_id, expansion_mask),
    FOREIGN KEY (vehicle_creature_id) REFERENCES creature_template (entry),
    FOREIGN KEY (accessory_creature_id) REFERENCES creature_template (entry),
    FOREIGN KEY (ride_spell_id) REFERENCES spell (id)
);
CREATE INDEX ix_vehicle_accessory__accessory_creature_id ON vehicle_accessory (accessory_creature_id);
CREATE INDEX ix_vehicle_accessory__ride_spell_id ON vehicle_accessory (ride_spell_id);

-- source: vehicle_seat_addon (w)
CREATE TABLE vehicle_seat_addon (
    seat_id BIGINT NOT NULL,  -- <- vehicle_seat_addon.SeatEntry | VehicleSeat.dbc
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    seat_orientation DOUBLE PRECISION NOT NULL,  -- <- vehicle_seat_addon.SeatOrientation
    exit_x DOUBLE PRECISION NOT NULL,  -- <- vehicle_seat_addon.ExitParamX
    exit_y DOUBLE PRECISION NOT NULL,  -- <- vehicle_seat_addon.ExitParamY
    exit_z DOUBLE PRECISION NOT NULL,  -- <- vehicle_seat_addon.ExitParamZ
    exit_orientation DOUBLE PRECISION NOT NULL,  -- <- vehicle_seat_addon.ExitParamO
    exit_param_value INTEGER NOT NULL,  -- <- vehicle_seat_addon.ExitParamValue
    PRIMARY KEY (seat_id, expansion_mask)
);

-- source: achievement_criteria_requirement (w)
-- x achievement_criteria_requirement.ScriptName: D4 : script legacy
CREATE TABLE achievement_criteria_requirement (
    criteria_id INTEGER NOT NULL,  -- <- achievement_criteria_requirement.criteria_id
    requirement_type INTEGER NOT NULL,  -- <- achievement_criteria_requirement.type
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    value_1 INTEGER NOT NULL,  -- <- achievement_criteria_requirement.value1
    value_2 INTEGER NOT NULL,  -- <- achievement_criteria_requirement.value2
    PRIMARY KEY (criteria_id, requirement_type, expansion_mask)
);

-- source: achievement_reward (w)
CREATE TABLE achievement_reward (
    achievement_id INTEGER NOT NULL,  -- <- achievement_reward.entry
    gender INTEGER NOT NULL,  -- <- achievement_reward.gender
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    title_alliance_id INTEGER NOT NULL,  -- <- achievement_reward.title_A
    title_horde_id INTEGER NOT NULL,  -- <- achievement_reward.title_H
    item_id INTEGER,  -- <- achievement_reward.item
    sender_creature_id INTEGER,  -- <- achievement_reward.sender
    subject TEXT,  -- <- achievement_reward.subject
    text TEXT,  -- <- achievement_reward.text
    PRIMARY KEY (achievement_id, gender, expansion_mask),
    FOREIGN KEY (item_id) REFERENCES item_template (entry),
    FOREIGN KEY (sender_creature_id) REFERENCES creature_template (entry)
);
CREATE INDEX ix_achievement_reward__item_id ON achievement_reward (item_id);
CREATE INDEX ix_achievement_reward__sender_creature_id ON achievement_reward (sender_creature_id);

-- source: lfg_dungeon_template (w)
CREATE TABLE lfg_dungeon_template (
    dungeon_id BIGINT NOT NULL,  -- <- lfg_dungeon_template.dungeonId | LFGDungeons.dbc
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    name TEXT,  -- <- lfg_dungeon_template.name
    pos_x DOUBLE PRECISION NOT NULL,  -- <- lfg_dungeon_template.position_x
    pos_y DOUBLE PRECISION NOT NULL,  -- <- lfg_dungeon_template.position_y
    pos_z DOUBLE PRECISION NOT NULL,  -- <- lfg_dungeon_template.position_z
    orientation DOUBLE PRECISION NOT NULL,  -- <- lfg_dungeon_template.orientation
    PRIMARY KEY (dungeon_id, expansion_mask)
);

-- source: lfg_dungeon_rewards (w)
CREATE TABLE lfg_dungeon_reward (
    dungeon_id BIGINT NOT NULL,  -- <- lfg_dungeon_rewards.dungeonId | LFGDungeons.dbc, no FK to lfg_dungeon_template (B2.1)
    max_level INTEGER NOT NULL,  -- <- lfg_dungeon_rewards.maxLevel
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    first_quest_id INTEGER NOT NULL,  -- <- lfg_dungeon_rewards.firstQuestId
    other_quest_id INTEGER,  -- <- lfg_dungeon_rewards.otherQuestId
    PRIMARY KEY (dungeon_id, max_level, expansion_mask),
    FOREIGN KEY (first_quest_id) REFERENCES quest_template (entry),
    FOREIGN KEY (other_quest_id) REFERENCES quest_template (entry)
);
CREATE INDEX ix_lfg_dungeon_reward__first_quest_id ON lfg_dungeon_reward (first_quest_id);
CREATE INDEX ix_lfg_dungeon_reward__other_quest_id ON lfg_dungeon_reward (other_quest_id);

-- Faction.dbc of 2.4.3 as the tbc core reads it from the world DB (its DBC load is commented out); v / w read the DBC file.
-- source: faction_store (t: the 2.4.3 core loads Faction.dbc from this table, SQLStorage sFactionStore)
-- x faction_store.FactionName10: locale index >= MAX_LOCALE (9): never read (ChatHandler, name[loc])
-- x faction_store.FactionName11: locale index >= MAX_LOCALE (9): never read (ChatHandler, name[loc])
-- x faction_store.FactionName12: locale index >= MAX_LOCALE (9): never read (ChatHandler, name[loc])
-- x faction_store.FactionName13: locale index >= MAX_LOCALE (9): never read (ChatHandler, name[loc])
-- x faction_store.FactionName14: locale index >= MAX_LOCALE (9): never read (ChatHandler, name[loc])
-- x faction_store.FactionName15: locale index >= MAX_LOCALE (9): never read (ChatHandler, name[loc])
-- x faction_store.FactionName16: locale index >= MAX_LOCALE (9): never read (ChatHandler, name[loc])
CREATE TABLE faction (
    id BIGINT NOT NULL,  -- <- faction_store.Entry
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    reputation_list_id INTEGER NOT NULL,  -- <- faction_store.ReputationListID | -1 = no reputation
    base_rep_race_mask_1 BIGINT NOT NULL,  -- <- faction_store.BaseRepRaceMask1 | raw Faction.dbc mask, bit = race id - 1
    base_rep_race_mask_2 BIGINT NOT NULL,  -- <- faction_store.BaseRepRaceMask2 | raw Faction.dbc mask, bit = race id - 1
    base_rep_race_mask_3 BIGINT NOT NULL,  -- <- faction_store.BaseRepRaceMask3 | raw Faction.dbc mask, bit = race id - 1
    base_rep_race_mask_4 BIGINT NOT NULL,  -- <- faction_store.BaseRepRaceMask4 | raw Faction.dbc mask, bit = race id - 1
    base_rep_class_mask_1 BIGINT NOT NULL,  -- <- faction_store.BaseRepClassMask1 | raw Faction.dbc mask, bit = class id - 1
    base_rep_class_mask_2 BIGINT NOT NULL,  -- <- faction_store.BaseRepClassMask2 | raw Faction.dbc mask, bit = class id - 1
    base_rep_class_mask_3 BIGINT NOT NULL,  -- <- faction_store.BaseRepClassMask3 | raw Faction.dbc mask, bit = class id - 1
    base_rep_class_mask_4 BIGINT NOT NULL,  -- <- faction_store.BaseRepClassMask4 | raw Faction.dbc mask, bit = class id - 1
    base_rep_value_1 INTEGER NOT NULL,  -- <- faction_store.BaseRepValue1
    base_rep_value_2 INTEGER NOT NULL,  -- <- faction_store.BaseRepValue2
    base_rep_value_3 INTEGER NOT NULL,  -- <- faction_store.BaseRepValue3
    base_rep_value_4 INTEGER NOT NULL,  -- <- faction_store.BaseRepValue4
    reputation_flags_1 BIGINT NOT NULL,  -- <- faction_store.ReputationFlags1 | raw FactionFlags
    reputation_flags_2 BIGINT NOT NULL,  -- <- faction_store.ReputationFlags2 | raw FactionFlags
    reputation_flags_3 BIGINT NOT NULL,  -- <- faction_store.ReputationFlags3 | raw FactionFlags
    reputation_flags_4 BIGINT NOT NULL,  -- <- faction_store.ReputationFlags4 | raw FactionFlags
    team_id BIGINT NOT NULL,  -- <- faction_store.Team | parent faction (Faction.dbc)
    spillover_rate_in DOUBLE PRECISION NOT NULL,  -- <- faction_store.SpilloverRateIn
    spillover_rate_out DOUBLE PRECISION NOT NULL,  -- <- faction_store.SpilloverRateOut
    spillover_max_rank_in BIGINT NOT NULL,  -- <- faction_store.SpilloverMaxRankIn
    spillover_rank_unk BIGINT NOT NULL,  -- <- faction_store.SpilloverRank_unk
    name TEXT NOT NULL,  -- <- faction_store.FactionName1
    PRIMARY KEY (id, expansion_mask)
);

-- source: playercreateinfo_item (0 row in the 3 bases; read by the 3 cores)
CREATE TABLE player_create_item (
    race INTEGER NOT NULL,  -- <- playercreateinfo_item.race
    class INTEGER NOT NULL,  -- <- playercreateinfo_item.class
    item_id INTEGER NOT NULL,  -- <- playercreateinfo_item.itemid
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    amount INTEGER NOT NULL,  -- <- playercreateinfo_item.amount
    PRIMARY KEY (race, class, item_id, expansion_mask),
    FOREIGN KEY (item_id) REFERENCES item_template (entry)
);
CREATE INDEX ix_player_create_item__item_id ON player_create_item (item_id);

-- source: spam_records (0 row; read from the world DB by the 3 cores, World::LoadSpamRecords)
CREATE TABLE spam_record (
    id INTEGER NOT NULL,  -- <- spam_records.id
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    record TEXT NOT NULL,  -- <- spam_records.record | regular expression of the chat spam filter
    PRIMARY KEY (id, expansion_mask)
);

-- =====================================================================================
-- 11. spells/ module (same database, spell_* prefix, D18)
-- =====================================================================================

-- source: spell DB (Spell.dbc + cmangos_fixes) + spell_cone, spell_elixir, spell_threat, spell_facing (v)
-- x spell_template.CastUI: 0 C++ read (DBC member never read)
-- x spell_template.IsServerSide: 0 C++ read (DBC member never read)
-- x spell_template.MinFactionId: 0 C++ read (DBC member never read)
-- x spell_template.MinReputation: 0 C++ read (DBC member never read)
-- x spell_template.RequiredAuraVision: 0 C++ read (DBC member never read)
-- x spell_template.StanceBarOrder: 0 C++ read (DBC member never read)
-- x spell_template.ActiveIconID: 0 C++ read (DBC member never read)
-- x spell_template.PowerDisplayId: 0 C++ read (DBC member never read)
-- x spell_template.SpellDescriptionVariableID: 0 C++ read (DBC member never read)
-- x spell_template.SpellMissileID: 0 C++ read (DBC member never read)
-- x spell_template.ModalNextSpell: constant 0, 0 C++ read
-- x spell_template.Stances2: high word of the 64-bit form mask: Stances[1] / StancesNot[1] never read (forms <= 32)
-- x spell_template.StancesNot2: high word of the 64-bit form mask: Stances[1] / StancesNot[1] never read (forms <= 32)
-- x spell_template.SpellName2: -> spell_locale (0 non-empty values)
-- x spell_template.SpellName3: -> spell_locale (0 non-empty values)
-- x spell_template.SpellName4: -> spell_locale (0 non-empty values)
-- x spell_template.SpellName5: -> spell_locale (0 non-empty values)
-- x spell_template.SpellName6: -> spell_locale (0 non-empty values)
-- x spell_template.SpellName7: -> spell_locale (0 non-empty values)
-- x spell_template.SpellName8: -> spell_locale (0 non-empty values)
-- x spell_template.SpellName9: -> spell_locale (0 non-empty values)
-- x spell_template.SpellName10: -> spell_locale (0 non-empty values)
-- x spell_template.SpellName11: -> spell_locale (0 non-empty values)
-- x spell_template.SpellName12: -> spell_locale (0 non-empty values)
-- x spell_template.SpellName13: -> spell_locale (0 non-empty values)
-- x spell_template.SpellName14: -> spell_locale (0 non-empty values)
-- x spell_template.SpellName15: -> spell_locale (0 non-empty values)
-- x spell_template.SpellName16: -> spell_locale (0 non-empty values)
-- x spell_template.Rank2: -> spell_locale (0 non-empty values)
-- x spell_template.Rank3: -> spell_locale (0 non-empty values)
-- x spell_template.Rank4: -> spell_locale (0 non-empty values)
-- x spell_template.Rank5: -> spell_locale (0 non-empty values)
-- x spell_template.Rank6: -> spell_locale (0 non-empty values)
-- x spell_template.Rank7: -> spell_locale (0 non-empty values)
-- x spell_template.Rank8: -> spell_locale (0 non-empty values)
-- x spell_template.Rank9: -> spell_locale (0 non-empty values)
-- x spell_template.Rank10: -> spell_locale (0 non-empty values)
-- x spell_template.Rank11: -> spell_locale (0 non-empty values)
-- x spell_template.Rank12: -> spell_locale (0 non-empty values)
-- x spell_template.Rank13: -> spell_locale (0 non-empty values)
-- x spell_template.Rank14: -> spell_locale (0 non-empty values)
-- x spell_template.Rank15: -> spell_locale (0 non-empty values)
-- x spell_template.Rank16: -> spell_locale (0 non-empty values)
-- x spell_template.Reagent1: -> spell_reagent
-- x spell_template.Reagent2: -> spell_reagent
-- x spell_template.Reagent3: -> spell_reagent
-- x spell_template.Reagent4: -> spell_reagent
-- x spell_template.Reagent5: -> spell_reagent
-- x spell_template.Reagent6: -> spell_reagent
-- x spell_template.Reagent7: -> spell_reagent
-- x spell_template.Reagent8: -> spell_reagent
-- x spell_template.ReagentCount1: -> spell_reagent
-- x spell_template.ReagentCount2: -> spell_reagent
-- x spell_template.ReagentCount3: -> spell_reagent
-- x spell_template.ReagentCount4: -> spell_reagent
-- x spell_template.ReagentCount5: -> spell_reagent
-- x spell_template.ReagentCount6: -> spell_reagent
-- x spell_template.ReagentCount7: -> spell_reagent
-- x spell_template.ReagentCount8: -> spell_reagent
-- x spell_cone.Id: = spell.id
-- x spell_elixir.entry: = spell.id
-- x spell_threat.entry: = spell.id
-- x spell_facing.entry: = spell.id
CREATE TABLE spell (
    id BIGINT NOT NULL,  -- <- spell_template.Id
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    school_mask BIGINT NOT NULL,  -- <- spell_template.SchoolMask, spell_template.School | semantic flags (v: 1 << School, R-SCHOOL)
    category BIGINT NOT NULL,  -- <- spell_template.Category
    dispel BIGINT NOT NULL,  -- <- spell_template.Dispel
    mechanic BIGINT NOT NULL,  -- <- spell_template.Mechanic
    attributes BIGINT NOT NULL,  -- <- spell_template.Attributes | semantic flags
    attributes_ex_1 BIGINT NOT NULL,  -- <- spell_template.AttributesEx | semantic flags
    attributes_ex_2 BIGINT NOT NULL,  -- <- spell_template.AttributesEx2 | semantic flags
    attributes_ex_3 BIGINT NOT NULL,  -- <- spell_template.AttributesEx3 | semantic flags
    attributes_ex_4 BIGINT NOT NULL,  -- <- spell_template.AttributesEx4 | semantic flags
    attributes_ex_5 BIGINT NOT NULL,  -- <- spell_template.AttributesEx5 | semantic flags (t/w; inert in v, D31 Q1)
    attributes_ex_6 BIGINT NOT NULL,  -- <- spell_template.AttributesEx6 | semantic flags (t/w; inert in v, D31 Q1)
    attributes_ex_7 BIGINT NOT NULL,  -- <- spell_template.AttributesEx7 | semantic flags (w; inert in v/t, D31 Q1)
    attributes_server BIGINT NOT NULL,  -- <- spell_template.AttributesServerside | semantic flags (cmangos)
    stances BIGINT NOT NULL,  -- <- spell_template.Stances | semantic flags: bit = form id - 1
    stances_not BIGINT NOT NULL,  -- <- spell_template.StancesNot | semantic flags: bit = form id - 1
    targets BIGINT NOT NULL,  -- <- spell_template.Targets | semantic flags
    target_creature_type BIGINT NOT NULL,  -- <- spell_template.TargetCreatureType | semantic flags: bit = creature type id - 1
    requires_spell_focus BIGINT NOT NULL,  -- <- spell_template.RequiresSpellFocus
    facing_caster_flags BIGINT NOT NULL,  -- <- spell_template.FacingCasterFlags, spell_facing.facingcasterflag | semantic flags (v: spell_facing)
    caster_aura_state BIGINT NOT NULL,  -- <- spell_template.CasterAuraState
    target_aura_state BIGINT NOT NULL,  -- <- spell_template.TargetAuraState
    caster_aura_state_not BIGINT NOT NULL,  -- <- spell_template.CasterAuraStateNot
    target_aura_state_not BIGINT NOT NULL,  -- <- spell_template.TargetAuraStateNot
    caster_aura_spell BIGINT NOT NULL,  -- <- spell_template.CasterAuraSpell
    target_aura_spell BIGINT NOT NULL,  -- <- spell_template.TargetAuraSpell
    exclude_caster_aura_spell BIGINT NOT NULL,  -- <- spell_template.ExcludeCasterAuraSpell
    exclude_target_aura_spell BIGINT NOT NULL,  -- <- spell_template.ExcludeTargetAuraSpell
    casting_time_index BIGINT NOT NULL,  -- <- spell_template.CastingTimeIndex
    recovery_time BIGINT NOT NULL,  -- <- spell_template.RecoveryTime
    category_recovery_time BIGINT NOT NULL,  -- <- spell_template.CategoryRecoveryTime
    interrupt_flags BIGINT NOT NULL,  -- <- spell_template.InterruptFlags | semantic flags
    aura_interrupt_flags BIGINT NOT NULL,  -- <- spell_template.AuraInterruptFlags | semantic flags
    channel_interrupt_flags BIGINT NOT NULL,  -- <- spell_template.ChannelInterruptFlags | semantic flags
    proc_flags BIGINT NOT NULL,  -- <- spell_template.ProcFlags | semantic flags
    proc_chance BIGINT NOT NULL,  -- <- spell_template.ProcChance
    proc_charges BIGINT NOT NULL,  -- <- spell_template.ProcCharges
    max_level BIGINT NOT NULL,  -- <- spell_template.MaxLevel
    base_level BIGINT NOT NULL,  -- <- spell_template.BaseLevel
    spell_level BIGINT NOT NULL,  -- <- spell_template.SpellLevel
    duration_index BIGINT NOT NULL,  -- <- spell_template.DurationIndex
    power_type BIGINT NOT NULL,  -- <- spell_template.PowerType
    mana_cost BIGINT NOT NULL,  -- <- spell_template.ManaCost
    mana_cost_per_level BIGINT NOT NULL,  -- <- spell_template.ManaCostPerlevel
    mana_per_second BIGINT NOT NULL,  -- <- spell_template.ManaPerSecond
    mana_cost_percentage BIGINT NOT NULL,  -- <- spell_template.ManaCostPercentage
    rune_cost_id BIGINT NOT NULL,  -- <- spell_template.RuneCostID
    range_index BIGINT NOT NULL,  -- <- spell_template.RangeIndex
    speed DOUBLE PRECISION NOT NULL,  -- <- spell_template.Speed
    stack_amount BIGINT NOT NULL,  -- <- spell_template.StackAmount
    totem_1 BIGINT NOT NULL,  -- <- spell_template.Totem1
    totem_2 BIGINT NOT NULL,  -- <- spell_template.Totem2
    totem_category_1 BIGINT NOT NULL,  -- <- spell_template.TotemCategory1
    totem_category_2 BIGINT NOT NULL,  -- <- spell_template.TotemCategory2
    equipped_item_class INTEGER NOT NULL,  -- <- spell_template.EquippedItemClass
    equipped_item_subclass_mask BIGINT NOT NULL,  -- <- spell_template.EquippedItemSubClassMask
    equipped_item_inventory_type_mask BIGINT NOT NULL,  -- <- spell_template.EquippedItemInventoryTypeMask
    spell_visual_1 BIGINT NOT NULL,  -- <- spell_template.SpellVisual
    spell_visual_2 BIGINT NOT NULL,  -- <- spell_template.SpellVisual2
    spell_icon_id BIGINT NOT NULL,  -- <- spell_template.SpellIconID
    spell_priority BIGINT NOT NULL,  -- <- spell_template.SpellPriority
    name TEXT NOT NULL,  -- <- spell_template.SpellName
    rank_text TEXT,  -- <- spell_template.Rank1
    start_recovery_category BIGINT NOT NULL,  -- <- spell_template.StartRecoveryCategory
    start_recovery_time BIGINT NOT NULL,  -- <- spell_template.StartRecoveryTime
    max_target_level BIGINT NOT NULL,  -- <- spell_template.MaxTargetLevel
    spell_family_name BIGINT NOT NULL,  -- <- spell_template.SpellFamilyName
    spell_family_flags_0 BIGINT NOT NULL,  -- <- spell_template.SpellFamilyFlags | bits 0..31 of the 64-bit legacy mask
    spell_family_flags_1 BIGINT NOT NULL,  -- <- spell_template.SpellFamilyFlags | bits 32..63
    spell_family_flags_2 BIGINT NOT NULL,  -- <- spell_template.SpellFamilyFlags2 | w
    max_affected_targets BIGINT NOT NULL,  -- <- spell_template.MaxAffectedTargets
    dmg_class BIGINT NOT NULL,  -- <- spell_template.DmgClass
    prevention_type BIGINT NOT NULL,  -- <- spell_template.PreventionType
    area_id BIGINT NOT NULL,  -- <- spell_template.AreaId | AreaGroup id in w
    spell_difficulty_id BIGINT NOT NULL,  -- <- spell_template.SpellDifficultyId
    cone_degrees DOUBLE PRECISION,  -- <- spell_cone.ConeDegrees | NULL = no spell_cone row
    elixir_mask BIGINT,  -- <- spell_elixir.mask | semantic flags; NULL = no spell_elixir row
    threat_value INTEGER,  -- <- spell_threat.Threat | NULL = no spell_threat row
    threat_multiplier DOUBLE PRECISION,  -- <- spell_threat.multiplier
    threat_ap_bonus DOUBLE PRECISION,  -- <- spell_threat.ap_bonus
    threat_inverse_effect_mask BIGINT,  -- <- spell_threat.inverseEffectMask
    mana_per_second_per_level BIGINT NOT NULL,  -- <- spell_template.ManaPerSecondPerLevel | added per target level to mana_per_second (Aura::PeriodicTick / channel cost, the 3 cores, D34)
    PRIMARY KEY (id),
    CHECK ((threat_value IS NULL) = (threat_multiplier IS NULL))
);

-- Pattern A override of spell: one row per (key, expansion subset) whose values differ from the base row.
-- A column is overridden iff its bit is set in the override mask (NULL is then a real value).
-- source: generated from spell (Pattern A, D19)
CREATE TABLE spell_override (
    id BIGINT NOT NULL,
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansions this override applies to
    override_mask BIGINT NOT NULL CHECK (override_mask >= 0),  -- bit k set = the column of (mask_word 1, bit_index k) overridden (meta_override_column)
    override_mask_2 BIGINT NOT NULL DEFAULT 0 CHECK (override_mask_2 >= 0),  -- bit k set = the column of (mask_word 2, bit_index k) overridden
    school_mask BIGINT,
    category BIGINT,
    dispel BIGINT,
    mechanic BIGINT,
    attributes BIGINT,
    attributes_ex_1 BIGINT,
    attributes_ex_2 BIGINT,
    attributes_ex_3 BIGINT,
    attributes_ex_4 BIGINT,
    attributes_ex_5 BIGINT,
    attributes_ex_6 BIGINT,
    attributes_ex_7 BIGINT,
    attributes_server BIGINT,
    stances BIGINT,
    stances_not BIGINT,
    targets BIGINT,
    target_creature_type BIGINT,
    requires_spell_focus BIGINT,
    facing_caster_flags BIGINT,
    caster_aura_state BIGINT,
    target_aura_state BIGINT,
    caster_aura_state_not BIGINT,
    target_aura_state_not BIGINT,
    caster_aura_spell BIGINT,
    target_aura_spell BIGINT,
    exclude_caster_aura_spell BIGINT,
    exclude_target_aura_spell BIGINT,
    casting_time_index BIGINT,
    recovery_time BIGINT,
    category_recovery_time BIGINT,
    interrupt_flags BIGINT,
    aura_interrupt_flags BIGINT,
    channel_interrupt_flags BIGINT,
    proc_flags BIGINT,
    proc_chance BIGINT,
    proc_charges BIGINT,
    max_level BIGINT,
    base_level BIGINT,
    spell_level BIGINT,
    duration_index BIGINT,
    power_type BIGINT,
    mana_cost BIGINT,
    mana_cost_per_level BIGINT,
    mana_per_second BIGINT,
    mana_cost_percentage BIGINT,
    rune_cost_id BIGINT,
    range_index BIGINT,
    speed DOUBLE PRECISION,
    stack_amount BIGINT,
    totem_1 BIGINT,
    totem_2 BIGINT,
    totem_category_1 BIGINT,
    totem_category_2 BIGINT,
    equipped_item_class INTEGER,
    equipped_item_subclass_mask BIGINT,
    equipped_item_inventory_type_mask BIGINT,
    spell_visual_1 BIGINT,
    spell_visual_2 BIGINT,
    spell_icon_id BIGINT,
    spell_priority BIGINT,
    name TEXT,
    rank_text TEXT,
    start_recovery_category BIGINT,
    start_recovery_time BIGINT,
    max_target_level BIGINT,
    spell_family_name BIGINT,
    spell_family_flags_0 BIGINT,
    spell_family_flags_1 BIGINT,
    spell_family_flags_2 BIGINT,
    max_affected_targets BIGINT,
    dmg_class BIGINT,
    prevention_type BIGINT,
    area_id BIGINT,
    spell_difficulty_id BIGINT,
    cone_degrees DOUBLE PRECISION,
    elixir_mask BIGINT,
    threat_value INTEGER,
    threat_multiplier DOUBLE PRECISION,
    threat_ap_bonus DOUBLE PRECISION,
    threat_inverse_effect_mask BIGINT,
    mana_per_second_per_level BIGINT,
    PRIMARY KEY (id, expansion_mask),
    FOREIGN KEY (id) REFERENCES spell (id),
    CHECK (override_mask > 0 OR override_mask_2 > 0),
    CHECK ((school_mask IS NULL AND (override_mask & 1) = 0) OR (school_mask IS NOT NULL AND (override_mask & 1) <> 0)),
    CHECK ((category IS NULL AND (override_mask & 2) = 0) OR (category IS NOT NULL AND (override_mask & 2) <> 0)),
    CHECK ((dispel IS NULL AND (override_mask & 4) = 0) OR (dispel IS NOT NULL AND (override_mask & 4) <> 0)),
    CHECK ((mechanic IS NULL AND (override_mask & 8) = 0) OR (mechanic IS NOT NULL AND (override_mask & 8) <> 0)),
    CHECK ((attributes IS NULL AND (override_mask & 16) = 0) OR (attributes IS NOT NULL AND (override_mask & 16) <> 0)),
    CHECK ((attributes_ex_1 IS NULL AND (override_mask & 32) = 0) OR (attributes_ex_1 IS NOT NULL AND (override_mask & 32) <> 0)),
    CHECK ((attributes_ex_2 IS NULL AND (override_mask & 64) = 0) OR (attributes_ex_2 IS NOT NULL AND (override_mask & 64) <> 0)),
    CHECK ((attributes_ex_3 IS NULL AND (override_mask & 128) = 0) OR (attributes_ex_3 IS NOT NULL AND (override_mask & 128) <> 0)),
    CHECK ((attributes_ex_4 IS NULL AND (override_mask & 256) = 0) OR (attributes_ex_4 IS NOT NULL AND (override_mask & 256) <> 0)),
    CHECK ((attributes_ex_5 IS NULL AND (override_mask & 512) = 0) OR (attributes_ex_5 IS NOT NULL AND (override_mask & 512) <> 0)),
    CHECK ((attributes_ex_6 IS NULL AND (override_mask & 1024) = 0) OR (attributes_ex_6 IS NOT NULL AND (override_mask & 1024) <> 0)),
    CHECK ((attributes_ex_7 IS NULL AND (override_mask & 2048) = 0) OR (attributes_ex_7 IS NOT NULL AND (override_mask & 2048) <> 0)),
    CHECK ((attributes_server IS NULL AND (override_mask & 4096) = 0) OR (attributes_server IS NOT NULL AND (override_mask & 4096) <> 0)),
    CHECK ((stances IS NULL AND (override_mask & 8192) = 0) OR (stances IS NOT NULL AND (override_mask & 8192) <> 0)),
    CHECK ((stances_not IS NULL AND (override_mask & 16384) = 0) OR (stances_not IS NOT NULL AND (override_mask & 16384) <> 0)),
    CHECK ((targets IS NULL AND (override_mask & 32768) = 0) OR (targets IS NOT NULL AND (override_mask & 32768) <> 0)),
    CHECK ((target_creature_type IS NULL AND (override_mask & 65536) = 0) OR (target_creature_type IS NOT NULL AND (override_mask & 65536) <> 0)),
    CHECK ((requires_spell_focus IS NULL AND (override_mask & 131072) = 0) OR (requires_spell_focus IS NOT NULL AND (override_mask & 131072) <> 0)),
    CHECK ((facing_caster_flags IS NULL AND (override_mask & 262144) = 0) OR (facing_caster_flags IS NOT NULL AND (override_mask & 262144) <> 0)),
    CHECK ((caster_aura_state IS NULL AND (override_mask & 524288) = 0) OR (caster_aura_state IS NOT NULL AND (override_mask & 524288) <> 0)),
    CHECK ((target_aura_state IS NULL AND (override_mask & 1048576) = 0) OR (target_aura_state IS NOT NULL AND (override_mask & 1048576) <> 0)),
    CHECK ((caster_aura_state_not IS NULL AND (override_mask & 2097152) = 0) OR (caster_aura_state_not IS NOT NULL AND (override_mask & 2097152) <> 0)),
    CHECK ((target_aura_state_not IS NULL AND (override_mask & 4194304) = 0) OR (target_aura_state_not IS NOT NULL AND (override_mask & 4194304) <> 0)),
    CHECK ((caster_aura_spell IS NULL AND (override_mask & 8388608) = 0) OR (caster_aura_spell IS NOT NULL AND (override_mask & 8388608) <> 0)),
    CHECK ((target_aura_spell IS NULL AND (override_mask & 16777216) = 0) OR (target_aura_spell IS NOT NULL AND (override_mask & 16777216) <> 0)),
    CHECK ((exclude_caster_aura_spell IS NULL AND (override_mask & 33554432) = 0) OR (exclude_caster_aura_spell IS NOT NULL AND (override_mask & 33554432) <> 0)),
    CHECK ((exclude_target_aura_spell IS NULL AND (override_mask & 67108864) = 0) OR (exclude_target_aura_spell IS NOT NULL AND (override_mask & 67108864) <> 0)),
    CHECK ((casting_time_index IS NULL AND (override_mask & 134217728) = 0) OR (casting_time_index IS NOT NULL AND (override_mask & 134217728) <> 0)),
    CHECK ((recovery_time IS NULL AND (override_mask & 268435456) = 0) OR (recovery_time IS NOT NULL AND (override_mask & 268435456) <> 0)),
    CHECK ((category_recovery_time IS NULL AND (override_mask & 536870912) = 0) OR (category_recovery_time IS NOT NULL AND (override_mask & 536870912) <> 0)),
    CHECK ((interrupt_flags IS NULL AND (override_mask & 1073741824) = 0) OR (interrupt_flags IS NOT NULL AND (override_mask & 1073741824) <> 0)),
    CHECK ((aura_interrupt_flags IS NULL AND (override_mask & 2147483648) = 0) OR (aura_interrupt_flags IS NOT NULL AND (override_mask & 2147483648) <> 0)),
    CHECK ((channel_interrupt_flags IS NULL AND (override_mask & 4294967296) = 0) OR (channel_interrupt_flags IS NOT NULL AND (override_mask & 4294967296) <> 0)),
    CHECK ((proc_flags IS NULL AND (override_mask & 8589934592) = 0) OR (proc_flags IS NOT NULL AND (override_mask & 8589934592) <> 0)),
    CHECK ((proc_chance IS NULL AND (override_mask & 17179869184) = 0) OR (proc_chance IS NOT NULL AND (override_mask & 17179869184) <> 0)),
    CHECK ((proc_charges IS NULL AND (override_mask & 34359738368) = 0) OR (proc_charges IS NOT NULL AND (override_mask & 34359738368) <> 0)),
    CHECK ((max_level IS NULL AND (override_mask & 68719476736) = 0) OR (max_level IS NOT NULL AND (override_mask & 68719476736) <> 0)),
    CHECK ((base_level IS NULL AND (override_mask & 137438953472) = 0) OR (base_level IS NOT NULL AND (override_mask & 137438953472) <> 0)),
    CHECK ((spell_level IS NULL AND (override_mask & 274877906944) = 0) OR (spell_level IS NOT NULL AND (override_mask & 274877906944) <> 0)),
    CHECK ((duration_index IS NULL AND (override_mask & 549755813888) = 0) OR (duration_index IS NOT NULL AND (override_mask & 549755813888) <> 0)),
    CHECK ((power_type IS NULL AND (override_mask & 1099511627776) = 0) OR (power_type IS NOT NULL AND (override_mask & 1099511627776) <> 0)),
    CHECK ((mana_cost IS NULL AND (override_mask & 2199023255552) = 0) OR (mana_cost IS NOT NULL AND (override_mask & 2199023255552) <> 0)),
    CHECK ((mana_cost_per_level IS NULL AND (override_mask & 4398046511104) = 0) OR (mana_cost_per_level IS NOT NULL AND (override_mask & 4398046511104) <> 0)),
    CHECK ((mana_per_second IS NULL AND (override_mask & 8796093022208) = 0) OR (mana_per_second IS NOT NULL AND (override_mask & 8796093022208) <> 0)),
    CHECK ((mana_cost_percentage IS NULL AND (override_mask & 17592186044416) = 0) OR (mana_cost_percentage IS NOT NULL AND (override_mask & 17592186044416) <> 0)),
    CHECK ((rune_cost_id IS NULL AND (override_mask & 35184372088832) = 0) OR (rune_cost_id IS NOT NULL AND (override_mask & 35184372088832) <> 0)),
    CHECK ((range_index IS NULL AND (override_mask & 70368744177664) = 0) OR (range_index IS NOT NULL AND (override_mask & 70368744177664) <> 0)),
    CHECK ((speed IS NULL AND (override_mask & 140737488355328) = 0) OR (speed IS NOT NULL AND (override_mask & 140737488355328) <> 0)),
    CHECK ((stack_amount IS NULL AND (override_mask & 281474976710656) = 0) OR (stack_amount IS NOT NULL AND (override_mask & 281474976710656) <> 0)),
    CHECK ((totem_1 IS NULL AND (override_mask & 562949953421312) = 0) OR (totem_1 IS NOT NULL AND (override_mask & 562949953421312) <> 0)),
    CHECK ((totem_2 IS NULL AND (override_mask & 1125899906842624) = 0) OR (totem_2 IS NOT NULL AND (override_mask & 1125899906842624) <> 0)),
    CHECK ((totem_category_1 IS NULL AND (override_mask & 2251799813685248) = 0) OR (totem_category_1 IS NOT NULL AND (override_mask & 2251799813685248) <> 0)),
    CHECK ((totem_category_2 IS NULL AND (override_mask & 4503599627370496) = 0) OR (totem_category_2 IS NOT NULL AND (override_mask & 4503599627370496) <> 0)),
    CHECK ((equipped_item_class IS NULL AND (override_mask & 9007199254740992) = 0) OR (equipped_item_class IS NOT NULL AND (override_mask & 9007199254740992) <> 0)),
    CHECK ((equipped_item_subclass_mask IS NULL AND (override_mask & 18014398509481984) = 0) OR (equipped_item_subclass_mask IS NOT NULL AND (override_mask & 18014398509481984) <> 0)),
    CHECK ((equipped_item_inventory_type_mask IS NULL AND (override_mask & 36028797018963968) = 0) OR (equipped_item_inventory_type_mask IS NOT NULL AND (override_mask & 36028797018963968) <> 0)),
    CHECK ((spell_visual_1 IS NULL AND (override_mask & 72057594037927936) = 0) OR (spell_visual_1 IS NOT NULL AND (override_mask & 72057594037927936) <> 0)),
    CHECK ((spell_visual_2 IS NULL AND (override_mask & 144115188075855872) = 0) OR (spell_visual_2 IS NOT NULL AND (override_mask & 144115188075855872) <> 0)),
    CHECK ((spell_icon_id IS NULL AND (override_mask & 288230376151711744) = 0) OR (spell_icon_id IS NOT NULL AND (override_mask & 288230376151711744) <> 0)),
    CHECK ((spell_priority IS NULL AND (override_mask & 576460752303423488) = 0) OR (spell_priority IS NOT NULL AND (override_mask & 576460752303423488) <> 0)),
    CHECK ((name IS NULL AND (override_mask & 1152921504606846976) = 0) OR (name IS NOT NULL AND (override_mask & 1152921504606846976) <> 0)),
    CHECK (rank_text IS NULL OR (override_mask & 2305843009213693952) <> 0),
    CHECK ((start_recovery_category IS NULL AND (override_mask & 4611686018427387904) = 0) OR (start_recovery_category IS NOT NULL AND (override_mask & 4611686018427387904) <> 0)),
    CHECK ((start_recovery_time IS NULL AND (override_mask_2 & 1) = 0) OR (start_recovery_time IS NOT NULL AND (override_mask_2 & 1) <> 0)),
    CHECK ((max_target_level IS NULL AND (override_mask_2 & 2) = 0) OR (max_target_level IS NOT NULL AND (override_mask_2 & 2) <> 0)),
    CHECK ((spell_family_name IS NULL AND (override_mask_2 & 4) = 0) OR (spell_family_name IS NOT NULL AND (override_mask_2 & 4) <> 0)),
    CHECK ((spell_family_flags_0 IS NULL AND (override_mask_2 & 8) = 0) OR (spell_family_flags_0 IS NOT NULL AND (override_mask_2 & 8) <> 0)),
    CHECK ((spell_family_flags_1 IS NULL AND (override_mask_2 & 16) = 0) OR (spell_family_flags_1 IS NOT NULL AND (override_mask_2 & 16) <> 0)),
    CHECK ((spell_family_flags_2 IS NULL AND (override_mask_2 & 32) = 0) OR (spell_family_flags_2 IS NOT NULL AND (override_mask_2 & 32) <> 0)),
    CHECK ((max_affected_targets IS NULL AND (override_mask_2 & 64) = 0) OR (max_affected_targets IS NOT NULL AND (override_mask_2 & 64) <> 0)),
    CHECK ((dmg_class IS NULL AND (override_mask_2 & 128) = 0) OR (dmg_class IS NOT NULL AND (override_mask_2 & 128) <> 0)),
    CHECK ((prevention_type IS NULL AND (override_mask_2 & 256) = 0) OR (prevention_type IS NOT NULL AND (override_mask_2 & 256) <> 0)),
    CHECK ((area_id IS NULL AND (override_mask_2 & 512) = 0) OR (area_id IS NOT NULL AND (override_mask_2 & 512) <> 0)),
    CHECK ((spell_difficulty_id IS NULL AND (override_mask_2 & 1024) = 0) OR (spell_difficulty_id IS NOT NULL AND (override_mask_2 & 1024) <> 0)),
    CHECK (cone_degrees IS NULL OR (override_mask_2 & 2048) <> 0),
    CHECK (elixir_mask IS NULL OR (override_mask_2 & 4096) <> 0),
    CHECK (threat_value IS NULL OR (override_mask_2 & 8192) <> 0),
    CHECK (threat_multiplier IS NULL OR (override_mask_2 & 16384) <> 0),
    CHECK (threat_ap_bonus IS NULL OR (override_mask_2 & 32768) <> 0),
    CHECK (threat_inverse_effect_mask IS NULL OR (override_mask_2 & 65536) <> 0),
    CHECK ((mana_per_second_per_level IS NULL AND (override_mask_2 & 131072) = 0) OR (mana_per_second_per_level IS NOT NULL AND (override_mask_2 & 131072) <> 0))
);

-- One row per non-empty effect slot; a whole effect is versioned as one row (no Pattern A on children).
-- source: spell DB Effect*1..3
CREATE TABLE spell_effect (
    spell_id BIGINT NOT NULL,  -- <- spell_template.Id
    effect_index INTEGER NOT NULL CHECK (effect_index BETWEEN 0 AND 2),  -- DBC index, never compacted (A3)
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    effect BIGINT NOT NULL,  -- <- spell_template.Effect1, spell_template.Effect2, spell_template.Effect3
    die_sides INTEGER NOT NULL,  -- <- spell_template.EffectDieSides1, spell_template.EffectDieSides2, spell_template.EffectDieSides3
    base_dice BIGINT NOT NULL,  -- <- spell_template.EffectBaseDice1, spell_template.EffectBaseDice2, spell_template.EffectBaseDice3
    real_points_per_level DOUBLE PRECISION NOT NULL,  -- <- spell_template.EffectRealPointsPerLevel1, spell_template.EffectRealPointsPerLevel2, spell_template.EffectRealPointsPerLevel3
    base_points INTEGER NOT NULL,  -- <- spell_template.EffectBasePoints1, spell_template.EffectBasePoints2, spell_template.EffectBasePoints3
    mechanic BIGINT NOT NULL,  -- <- spell_template.EffectMechanic1, spell_template.EffectMechanic2, spell_template.EffectMechanic3
    implicit_target_a BIGINT NOT NULL,  -- <- spell_template.EffectImplicitTargetA1, spell_template.EffectImplicitTargetA2, spell_template.EffectImplicitTargetA3
    implicit_target_b BIGINT NOT NULL,  -- <- spell_template.EffectImplicitTargetB1, spell_template.EffectImplicitTargetB2, spell_template.EffectImplicitTargetB3
    radius_index BIGINT NOT NULL,  -- <- spell_template.EffectRadiusIndex1, spell_template.EffectRadiusIndex2, spell_template.EffectRadiusIndex3
    apply_aura_name BIGINT NOT NULL,  -- <- spell_template.EffectApplyAuraName1, spell_template.EffectApplyAuraName2, spell_template.EffectApplyAuraName3
    amplitude BIGINT NOT NULL,  -- <- spell_template.EffectAmplitude1, spell_template.EffectAmplitude2, spell_template.EffectAmplitude3
    multiple_value DOUBLE PRECISION NOT NULL,  -- <- spell_template.EffectMultipleValue1, spell_template.EffectMultipleValue2, spell_template.EffectMultipleValue3
    chain_target BIGINT NOT NULL,  -- <- spell_template.EffectChainTarget1, spell_template.EffectChainTarget2, spell_template.EffectChainTarget3
    item_type BIGINT NOT NULL,  -- <- spell_template.EffectItemType1, spell_template.EffectItemType2, spell_template.EffectItemType3
    misc_value INTEGER NOT NULL,  -- <- spell_template.EffectMiscValue1, spell_template.EffectMiscValue2, spell_template.EffectMiscValue3
    misc_value_b INTEGER NOT NULL,  -- <- spell_template.EffectMiscValueB1, spell_template.EffectMiscValueB2, spell_template.EffectMiscValueB3
    trigger_spell BIGINT NOT NULL,  -- <- spell_template.EffectTriggerSpell1, spell_template.EffectTriggerSpell2, spell_template.EffectTriggerSpell3
    points_per_combo_point DOUBLE PRECISION NOT NULL,  -- <- spell_template.EffectPointsPerComboPoint1, spell_template.EffectPointsPerComboPoint2, spell_template.EffectPointsPerComboPoint3
    dmg_multiplier DOUBLE PRECISION NOT NULL,  -- <- spell_template.DmgMultiplier1, spell_template.DmgMultiplier2, spell_template.DmgMultiplier3
    bonus_coefficient DOUBLE PRECISION NOT NULL,  -- <- spell_template.EffectBonusCoefficient1, spell_template.EffectBonusCoefficient2, spell_template.EffectBonusCoefficient3
    bonus_coefficient_from_ap DOUBLE PRECISION NOT NULL,  -- <- spell_template.EffectBonusCoefficientFromAP1, spell_template.EffectBonusCoefficientFromAP2, spell_template.EffectBonusCoefficientFromAP3
    misc_serverside BIGINT NOT NULL,  -- <- spell_template.EffectMiscServerside1, spell_template.EffectMiscServerside2, spell_template.EffectMiscServerside3
    dice_per_level DOUBLE PRECISION NOT NULL,  -- <- spell_template.EffectDicePerLevel1, spell_template.EffectDicePerLevel2, spell_template.EffectDicePerLevel3
    spell_class_mask_0 BIGINT NOT NULL,  -- <- spell_template.EffectSpellClassMask1_1, spell_template.EffectSpellClassMask2_1, spell_template.EffectSpellClassMask3_1
    spell_class_mask_1 BIGINT NOT NULL,  -- <- spell_template.EffectSpellClassMask1_2, spell_template.EffectSpellClassMask2_2, spell_template.EffectSpellClassMask3_2
    spell_class_mask_2 BIGINT NOT NULL,  -- <- spell_template.EffectSpellClassMask1_3, spell_template.EffectSpellClassMask2_3, spell_template.EffectSpellClassMask3_3
    PRIMARY KEY (spell_id, effect_index, expansion_mask),
    FOREIGN KEY (spell_id) REFERENCES spell (id)
);

-- source: spell DB Reagent1..8
CREATE TABLE spell_reagent (
    spell_id BIGINT NOT NULL,  -- <- spell_template.Id
    slot INTEGER NOT NULL CHECK (slot BETWEEN 1 AND 8),
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    item_id INTEGER NOT NULL,  -- <- spell_template.Reagent1, spell_template.Reagent2, spell_template.Reagent3, spell_template.Reagent4, spell_template.Reagent5, spell_template.Reagent6, spell_template.Reagent7, spell_template.Reagent8
    item_count BIGINT NOT NULL,  -- <- spell_template.ReagentCount1, spell_template.ReagentCount2, spell_template.ReagentCount3, spell_template.ReagentCount4, spell_template.ReagentCount5, spell_template.ReagentCount6, spell_template.ReagentCount7, spell_template.ReagentCount8
    PRIMARY KEY (spell_id, slot, expansion_mask),
    FOREIGN KEY (spell_id) REFERENCES spell (id)
);

-- source: spell_proc_event (masks unified: effect a/b/c x 32-bit words 0..2)
CREATE TABLE spell_proc (
    spell_id BIGINT NOT NULL,  -- <- spell_proc_event.entry
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    school_mask BIGINT NOT NULL,  -- <- spell_proc_event.SchoolMask | semantic flags
    spell_family_name INTEGER NOT NULL,  -- <- spell_proc_event.SpellFamilyName
    family_mask_a_0 BIGINT NOT NULL,  -- <- spell_proc_event.SpellFamilyMask0, spell_proc_event.SpellFamilyMaskA0 | v/t 64-bit mask split in words 0/1
    family_mask_a_1 BIGINT NOT NULL,  -- <- spell_proc_event.SpellFamilyMask0, spell_proc_event.SpellFamilyMaskB0 | v/t 64-bit mask split in words 0/1
    family_mask_a_2 BIGINT NOT NULL,  -- <- spell_proc_event.SpellFamilyMaskC0
    family_mask_b_0 BIGINT NOT NULL,  -- <- spell_proc_event.SpellFamilyMask1, spell_proc_event.SpellFamilyMaskA1 | v/t 64-bit mask split in words 0/1
    family_mask_b_1 BIGINT NOT NULL,  -- <- spell_proc_event.SpellFamilyMask1, spell_proc_event.SpellFamilyMaskB1 | v/t 64-bit mask split in words 0/1
    family_mask_b_2 BIGINT NOT NULL,  -- <- spell_proc_event.SpellFamilyMaskC1
    family_mask_c_0 BIGINT NOT NULL,  -- <- spell_proc_event.SpellFamilyMask2, spell_proc_event.SpellFamilyMaskA2 | v/t 64-bit mask split in words 0/1
    family_mask_c_1 BIGINT NOT NULL,  -- <- spell_proc_event.SpellFamilyMask2, spell_proc_event.SpellFamilyMaskB2 | v/t 64-bit mask split in words 0/1
    family_mask_c_2 BIGINT NOT NULL,  -- <- spell_proc_event.SpellFamilyMaskC2
    proc_flags BIGINT NOT NULL,  -- <- spell_proc_event.procFlags | semantic flags
    proc_ex BIGINT NOT NULL,  -- <- spell_proc_event.procEx | semantic flags
    ppm_rate DOUBLE PRECISION NOT NULL,  -- <- spell_proc_event.ppmRate
    custom_chance DOUBLE PRECISION NOT NULL,  -- <- spell_proc_event.CustomChance
    cooldown BIGINT NOT NULL,  -- <- spell_proc_event.Cooldown
    PRIMARY KEY (spell_id, expansion_mask),
    FOREIGN KEY (spell_id) REFERENCES spell (id)
);

-- source: spell_proc_item_enchant
CREATE TABLE spell_proc_item_enchant (
    spell_id BIGINT NOT NULL,  -- <- spell_proc_item_enchant.entry | spell cast by the enchantment, first rank
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    ppm_rate DOUBLE PRECISION NOT NULL,  -- <- spell_proc_item_enchant.ppmRate
    PRIMARY KEY (spell_id, expansion_mask),
    FOREIGN KEY (spell_id) REFERENCES spell (id)
);

-- source: spell_area
CREATE TABLE spell_area (
    id INTEGER NOT NULL,  -- technical key (generator); natural uniqueness: auditor
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),
    spell_id BIGINT NOT NULL,  -- <- spell_area.spell
    area_id INTEGER NOT NULL,  -- <- spell_area.area
    quest_start_id INTEGER,  -- <- spell_area.quest_start
    quest_start_active INTEGER NOT NULL CHECK (quest_start_active IN (0, 1)),  -- <- spell_area.quest_start_active
    quest_end_id INTEGER,  -- <- spell_area.quest_end
    condition_id INTEGER,  -- <- spell_area.condition_id
    aura_spell_id INTEGER NOT NULL,  -- <- spell_area.aura_spell | signed: < 0 = aura must be absent
    race_mask BIGINT,  -- <- spell_area.racemask | semantic flags: bit = race id - 1; NULL = no restriction (legacy 0 or every playable race, R-MASK-ALL), D31 Q8
    gender INTEGER NOT NULL,  -- <- spell_area.gender
    autocast INTEGER NOT NULL CHECK (autocast IN (0, 1)),  -- <- spell_area.autocast
    PRIMARY KEY (id),
    FOREIGN KEY (spell_id) REFERENCES spell (id),
    FOREIGN KEY (quest_start_id) REFERENCES quest_template (entry),
    FOREIGN KEY (quest_end_id) REFERENCES quest_template (entry),
    FOREIGN KEY (condition_id) REFERENCES conditions (id)
);
CREATE INDEX ix_spell_area__spell_id_area_id ON spell_area (spell_id, area_id);
CREATE INDEX ix_spell_area__quest_start_id ON spell_area (quest_start_id);
CREATE INDEX ix_spell_area__quest_end_id ON spell_area (quest_end_id);
CREATE INDEX ix_spell_area__condition_id ON spell_area (condition_id);

-- source: spell_chain
CREATE TABLE spell_chain (
    spell_id BIGINT NOT NULL,  -- <- spell_chain.spell_id
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    prev_spell_id BIGINT,  -- <- spell_chain.prev_spell
    first_spell_id BIGINT NOT NULL,  -- <- spell_chain.first_spell
    chain_rank INTEGER NOT NULL,  -- <- spell_chain.rank
    required_spell_id BIGINT,  -- <- spell_chain.req_spell
    PRIMARY KEY (spell_id, expansion_mask),
    FOREIGN KEY (spell_id) REFERENCES spell (id),
    FOREIGN KEY (prev_spell_id) REFERENCES spell (id),
    FOREIGN KEY (first_spell_id) REFERENCES spell (id),
    FOREIGN KEY (required_spell_id) REFERENCES spell (id)
);
CREATE INDEX ix_spell_chain__prev_spell_id ON spell_chain (prev_spell_id);
CREATE INDEX ix_spell_chain__first_spell_id ON spell_chain (first_spell_id);
CREATE INDEX ix_spell_chain__required_spell_id ON spell_chain (required_spell_id);

-- source: spell_group
CREATE TABLE spell_group (
    id INTEGER NOT NULL,  -- <- spell_group.Id
    PRIMARY KEY (id)
);

-- source: spell_group
CREATE TABLE spell_group_version (
    spell_group_id INTEGER NOT NULL,  -- <- spell_group.Id
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    stack_rule INTEGER NOT NULL,  -- <- spell_group.Rule
    name TEXT,  -- <- spell_group.Name
    PRIMARY KEY (spell_group_id, expansion_mask),
    FOREIGN KEY (spell_group_id) REFERENCES spell_group (id)
);

-- source: spell_group_spell
CREATE TABLE spell_group_spell (
    spell_group_id INTEGER NOT NULL,  -- <- spell_group_spell.Id
    spell_id BIGINT NOT NULL,  -- <- spell_group_spell.SpellId
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    PRIMARY KEY (spell_group_id, spell_id),
    FOREIGN KEY (spell_group_id) REFERENCES spell_group (id),
    FOREIGN KEY (spell_id) REFERENCES spell (id)
);
CREATE INDEX ix_spell_group_spell__spell_id ON spell_group_spell (spell_id);

-- source: spell_learn_spell
CREATE TABLE spell_learn_spell (
    spell_id BIGINT NOT NULL,  -- <- spell_learn_spell.entry
    learned_spell_id BIGINT NOT NULL,  -- <- spell_learn_spell.SpellID
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    active INTEGER NOT NULL CHECK (active IN (0, 1)),  -- <- spell_learn_spell.Active
    PRIMARY KEY (spell_id, learned_spell_id, expansion_mask),
    FOREIGN KEY (spell_id) REFERENCES spell (id),
    FOREIGN KEY (learned_spell_id) REFERENCES spell (id)
);
CREATE INDEX ix_spell_learn_spell__learned_spell_id ON spell_learn_spell (learned_spell_id);

-- source: spell_pet_auras
CREATE TABLE spell_pet_aura (
    spell_id BIGINT NOT NULL,  -- <- spell_pet_auras.spell
    effect_index INTEGER NOT NULL CHECK (effect_index BETWEEN 0 AND 2),  -- <- spell_pet_auras.effectId | v/t: index of the APPLY_PET_AURA effect (A6)
    pet_creature_id INTEGER NOT NULL,  -- <- spell_pet_auras.pet | 0 = any pet
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    aura_spell_id BIGINT NOT NULL,  -- <- spell_pet_auras.aura
    PRIMARY KEY (spell_id, effect_index, pet_creature_id, expansion_mask),
    FOREIGN KEY (spell_id) REFERENCES spell (id),
    FOREIGN KEY (aura_spell_id) REFERENCES spell (id)
);
CREATE INDEX ix_spell_pet_aura__aura_spell_id ON spell_pet_aura (aura_spell_id);

-- source: spell_target_position
CREATE TABLE spell_target_position (
    spell_id BIGINT NOT NULL,  -- <- spell_target_position.id
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    map_id INTEGER NOT NULL,  -- <- spell_target_position.target_map
    pos_x DOUBLE PRECISION NOT NULL,  -- <- spell_target_position.target_position_x
    pos_y DOUBLE PRECISION NOT NULL,  -- <- spell_target_position.target_position_y
    pos_z DOUBLE PRECISION NOT NULL,  -- <- spell_target_position.target_position_z
    orientation DOUBLE PRECISION NOT NULL,  -- <- spell_target_position.target_orientation
    PRIMARY KEY (spell_id, expansion_mask),
    FOREIGN KEY (spell_id) REFERENCES spell (id)
);

-- source: spell_script_target (renamed, D13)
CREATE TABLE spell_implicit_target (
    spell_id BIGINT NOT NULL,  -- <- spell_script_target.entry
    target_type INTEGER NOT NULL,  -- <- spell_script_target.type | 3/4 = creature/gameobject guid (no remap: guids are kept)
    target_entry INTEGER NOT NULL,  -- <- spell_script_target.targetEntry
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    inverse_effect_mask INTEGER NOT NULL,  -- <- spell_script_target.inverseEffectMask
    PRIMARY KEY (spell_id, target_type, target_entry, expansion_mask),
    FOREIGN KEY (spell_id) REFERENCES spell (id)
);

-- source: area_group_template (w: SQLStorage sAreaGroupStore, AreaGroup.dbc read from the world DB)
CREATE TABLE area_group (
    id BIGINT NOT NULL,  -- <- area_group_template.Id
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    area_id_1 BIGINT NOT NULL,  -- <- area_group_template.AreaId1 | AreaTable.dbc
    area_id_2 BIGINT NOT NULL,  -- <- area_group_template.AreaId2 | AreaTable.dbc
    area_id_3 BIGINT NOT NULL,  -- <- area_group_template.AreaId3 | AreaTable.dbc
    area_id_4 BIGINT NOT NULL,  -- <- area_group_template.AreaId4 | AreaTable.dbc
    area_id_5 BIGINT NOT NULL,  -- <- area_group_template.AreaId5 | AreaTable.dbc
    area_id_6 BIGINT NOT NULL,  -- <- area_group_template.AreaId6 | AreaTable.dbc
    next_group_id BIGINT NOT NULL,  -- <- area_group_template.NextGroup | 0 = none; chained group
    PRIMARY KEY (id, expansion_mask)
);

-- source: spell_affect (v/t, 0 row; read by SpellMgr::LoadSpellAffects)
CREATE TABLE spell_affect (
    spell_id BIGINT NOT NULL,  -- <- spell_affect.entry
    effect_index INTEGER NOT NULL,  -- <- spell_affect.effectId
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    spell_family_mask BIGINT NOT NULL,  -- <- spell_affect.SpellFamilyMask | 64-bit family mask (two's complement >= 2^63)
    PRIMARY KEY (spell_id, effect_index, expansion_mask),
    FOREIGN KEY (spell_id) REFERENCES spell (id)
);

-- =====================================================================================
-- 12. Translations (D12: English text in the main table, *_locale = other languages only)
-- =====================================================================================

-- source: broadcast_text_locale (locales/BroadcastTextLocales.sql of the 3 repositories)
-- x broadcast_text_locale.VerifiedBuild: sniff metadata, 0 C++ read
CREATE TABLE broadcast_text_locale (
    broadcast_text_id INTEGER NOT NULL,  -- <- broadcast_text_locale.Id
    locale VARCHAR(4) NOT NULL CHECK ((locale IN ('koKR','frFR','deDE','zhCN','zhTW','esES','esMX','ruRU','ptBR'))),  -- <- broadcast_text_locale.Locale | koKR=1 frFR=2 deDE=3 zhCN=4 zhTW=5 esES=6 esMX=7 ruRU=8 (legacy _locN); ptBR: no legacy column, read by no core (D56)
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    text_male TEXT,  -- <- broadcast_text_locale.Text_lang
    text_female TEXT,  -- <- broadcast_text_locale.Text1_lang
    PRIMARY KEY (broadcast_text_id, locale, expansion_mask),
    FOREIGN KEY (broadcast_text_id) REFERENCES broadcast_text (id)
);

-- source: locales_creature (tbc locales/OtherLocales.sql; locales/{German,Russian,Chinese}/ of the 3 repositories (generator/load_locales.py))
CREATE TABLE creature_template_locale (
    creature_id INTEGER NOT NULL,  -- <- locales_creature.entry
    locale VARCHAR(4) NOT NULL CHECK ((locale IN ('koKR','frFR','deDE','zhCN','zhTW','esES','esMX','ruRU','ptBR'))),  -- koKR=1 frFR=2 deDE=3 zhCN=4 zhTW=5 esES=6 esMX=7 ruRU=8 (legacy _locN); ptBR: no legacy column, read by no core (D56)
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    name TEXT,  -- <- locales_creature.name_loc1..8
    subname TEXT,  -- <- locales_creature.subname_loc1..8
    PRIMARY KEY (creature_id, locale, expansion_mask),
    FOREIGN KEY (creature_id) REFERENCES creature_template (entry)
);

-- source: locales_gameobject (tbc locales/OtherLocales.sql; locales/{German,Russian,Chinese}/ of the 3 repositories (generator/load_locales.py))
CREATE TABLE gameobject_template_locale (
    gameobject_id INTEGER NOT NULL,  -- <- locales_gameobject.entry
    locale VARCHAR(4) NOT NULL CHECK ((locale IN ('koKR','frFR','deDE','zhCN','zhTW','esES','esMX','ruRU','ptBR'))),  -- koKR=1 frFR=2 deDE=3 zhCN=4 zhTW=5 esES=6 esMX=7 ruRU=8 (legacy _locN); ptBR: no legacy column, read by no core (D56)
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    name TEXT,  -- <- locales_gameobject.name_loc1..8
    opening_text TEXT,  -- <- locales_gameobject.opening_text_loc1..8
    closing_text TEXT,  -- <- locales_gameobject.closing_text_loc1..8
    PRIMARY KEY (gameobject_id, locale, expansion_mask),
    FOREIGN KEY (gameobject_id) REFERENCES gameobject_template (entry)
);

-- source: locales_item (tbc locales/OtherLocales.sql; locales/{German,Russian,Chinese}/ of the 3 repositories (generator/load_locales.py))
CREATE TABLE item_template_locale (
    item_id INTEGER NOT NULL,  -- <- locales_item.entry
    locale VARCHAR(4) NOT NULL CHECK ((locale IN ('koKR','frFR','deDE','zhCN','zhTW','esES','esMX','ruRU','ptBR'))),  -- koKR=1 frFR=2 deDE=3 zhCN=4 zhTW=5 esES=6 esMX=7 ruRU=8 (legacy _locN); ptBR: no legacy column, read by no core (D56)
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    name TEXT,  -- <- locales_item.name_loc1..8
    description TEXT,  -- <- locales_item.description_loc1..8
    PRIMARY KEY (item_id, locale, expansion_mask),
    FOREIGN KEY (item_id) REFERENCES item_template (entry)
);

-- source: locales_quest (tbc locales/OtherLocales.sql; locales/{German,Russian,Chinese}/ of the 3 repositories (generator/load_locales.py))
CREATE TABLE quest_template_locale (
    quest_id INTEGER NOT NULL,  -- <- locales_quest.entry
    locale VARCHAR(4) NOT NULL CHECK ((locale IN ('koKR','frFR','deDE','zhCN','zhTW','esES','esMX','ruRU','ptBR'))),  -- koKR=1 frFR=2 deDE=3 zhCN=4 zhTW=5 esES=6 esMX=7 ruRU=8 (legacy _locN); ptBR: no legacy column, read by no core (D56)
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    title TEXT,  -- <- locales_quest.Title_loc1..8
    details TEXT,  -- <- locales_quest.Details_loc1..8
    objectives TEXT,  -- <- locales_quest.Objectives_loc1..8
    offer_reward_text TEXT,  -- <- locales_quest.OfferRewardText_loc1..8
    request_items_text TEXT,  -- <- locales_quest.RequestItemsText_loc1..8
    end_text TEXT,  -- <- locales_quest.EndText_loc1..8
    completed_text TEXT,  -- <- locales_quest.CompletedText_loc1..8
    PRIMARY KEY (quest_id, locale, expansion_mask),
    FOREIGN KEY (quest_id) REFERENCES quest_template (entry)
);

-- source: locales_quest.ObjectiveText* (tbc locales/OtherLocales.sql; locales/{German,Russian,Chinese}/ of the 3 repositories (generator/load_locales.py))
CREATE TABLE quest_req_goal_locale (
    quest_id INTEGER NOT NULL,  -- <- locales_quest.entry
    slot INTEGER NOT NULL CHECK (slot BETWEEN 1 AND 4),
    locale VARCHAR(4) NOT NULL CHECK ((locale IN ('koKR','frFR','deDE','zhCN','zhTW','esES','esMX','ruRU','ptBR'))),  -- koKR=1 frFR=2 deDE=3 zhCN=4 zhTW=5 esES=6 esMX=7 ruRU=8 (legacy _locN); ptBR: no legacy column, read by no core (D56)
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    objective_text TEXT NOT NULL,  -- <- locales_quest.ObjectiveText*_loc*
    PRIMARY KEY (quest_id, slot, locale, expansion_mask),
    FOREIGN KEY (quest_id) REFERENCES quest_template (entry)
);

-- source: locales_gossip_menu_option (0 rows)
CREATE TABLE gossip_menu_option_locale (
    gossip_menu_id INTEGER NOT NULL,  -- <- locales_gossip_menu_option.menu_id
    option_index INTEGER NOT NULL,  -- <- locales_gossip_menu_option.id
    locale VARCHAR(4) NOT NULL CHECK ((locale IN ('koKR','frFR','deDE','zhCN','zhTW','esES','esMX','ruRU','ptBR'))),  -- koKR=1 frFR=2 deDE=3 zhCN=4 zhTW=5 esES=6 esMX=7 ruRU=8 (legacy _locN); ptBR: no legacy column, read by no core (D56)
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    option_text TEXT,  -- <- locales_gossip_menu_option.option_text_loc1..8
    box_text TEXT,  -- <- locales_gossip_menu_option.box_text_loc1..8
    PRIMARY KEY (gossip_menu_id, option_index, locale, expansion_mask),
    FOREIGN KEY (gossip_menu_id) REFERENCES gossip_menu (id)
);

-- source: locales_page_text (tbc locales/OtherLocales.sql; locales/{German,Russian,Chinese}/ of the 3 repositories (generator/load_locales.py))
CREATE TABLE page_text_locale (
    page_text_id INTEGER NOT NULL,  -- <- locales_page_text.entry
    locale VARCHAR(4) NOT NULL CHECK ((locale IN ('koKR','frFR','deDE','zhCN','zhTW','esES','esMX','ruRU','ptBR'))),  -- koKR=1 frFR=2 deDE=3 zhCN=4 zhTW=5 esES=6 esMX=7 ruRU=8 (legacy _locN); ptBR: no legacy column, read by no core (D56)
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    text TEXT NOT NULL,  -- <- locales_page_text.Text_loc1..8
    PRIMARY KEY (page_text_id, locale, expansion_mask),
    FOREIGN KEY (page_text_id) REFERENCES page_text (id)
);

-- source: locales_points_of_interest (tbc locales/OtherLocales.sql)
CREATE TABLE point_of_interest_locale (
    point_of_interest_id INTEGER NOT NULL,  -- <- locales_points_of_interest.entry
    locale VARCHAR(4) NOT NULL CHECK ((locale IN ('koKR','frFR','deDE','zhCN','zhTW','esES','esMX','ruRU','ptBR'))),  -- koKR=1 frFR=2 deDE=3 zhCN=4 zhTW=5 esES=6 esMX=7 ruRU=8 (legacy _locN); ptBR: no legacy column, read by no core (D56)
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    icon_name TEXT NOT NULL,  -- <- locales_points_of_interest.icon_name_loc1..8
    PRIMARY KEY (point_of_interest_id, locale, expansion_mask),
    FOREIGN KEY (point_of_interest_id) REFERENCES point_of_interest (id)
);

-- source: locales_questgiver_greeting Type 0 (tbc locales/OtherLocales.sql, 1 row in t and in w)
CREATE TABLE creature_quest_greeting_locale (
    creature_id INTEGER NOT NULL,  -- <- locales_questgiver_greeting.Entry
    locale VARCHAR(4) NOT NULL CHECK ((locale IN ('koKR','frFR','deDE','zhCN','zhTW','esES','esMX','ruRU','ptBR'))),  -- koKR=1 frFR=2 deDE=3 zhCN=4 zhTW=5 esES=6 esMX=7 ruRU=8 (legacy _locN); ptBR: no legacy column, read by no core (D56)
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    text TEXT NOT NULL,  -- <- locales_questgiver_greeting.Text_loc1..8
    PRIMARY KEY (creature_id, locale, expansion_mask),
    FOREIGN KEY (creature_id) REFERENCES creature_template (entry)
);

-- source: locales_questgiver_greeting (Type 1)
-- x locales_questgiver_greeting.Type: scission creature/gameobject (D17)
CREATE TABLE gameobject_quest_greeting_locale (
    gameobject_id INTEGER NOT NULL,  -- <- locales_questgiver_greeting.Entry
    locale VARCHAR(4) NOT NULL CHECK ((locale IN ('koKR','frFR','deDE','zhCN','zhTW','esES','esMX','ruRU','ptBR'))),  -- koKR=1 frFR=2 deDE=3 zhCN=4 zhTW=5 esES=6 esMX=7 ruRU=8 (legacy _locN); ptBR: no legacy column, read by no core (D56)
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    text TEXT NOT NULL,  -- <- locales_questgiver_greeting.Text_loc1..8
    PRIMARY KEY (gameobject_id, locale, expansion_mask),
    FOREIGN KEY (gameobject_id) REFERENCES gameobject_template (entry)
);

-- source: locales_trainer_greeting (locales/German/ of classic-db and tbc-db)
CREATE TABLE trainer_greeting_locale (
    creature_id INTEGER NOT NULL,  -- <- locales_trainer_greeting.Entry
    locale VARCHAR(4) NOT NULL CHECK ((locale IN ('koKR','frFR','deDE','zhCN','zhTW','esES','esMX','ruRU','ptBR'))),  -- koKR=1 frFR=2 deDE=3 zhCN=4 zhTW=5 esES=6 esMX=7 ruRU=8 (legacy _locN); ptBR: no legacy column, read by no core (D56)
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    text TEXT NOT NULL,  -- <- locales_trainer_greeting.Text_loc1..8
    PRIMARY KEY (creature_id, locale, expansion_mask),
    FOREIGN KEY (creature_id) REFERENCES creature_template (entry)
);

-- source: locales_areatrigger_teleport (0 rows)
CREATE TABLE areatrigger_teleport_locale (
    areatrigger_teleport_id INTEGER NOT NULL,  -- <- locales_areatrigger_teleport.Entry
    locale VARCHAR(4) NOT NULL CHECK ((locale IN ('koKR','frFR','deDE','zhCN','zhTW','esES','esMX','ruRU','ptBR'))),  -- koKR=1 frFR=2 deDE=3 zhCN=4 zhTW=5 esES=6 esMX=7 ruRU=8 (legacy _locN); ptBR: no legacy column, read by no core (D56)
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    failed_text TEXT NOT NULL,  -- <- locales_areatrigger_teleport.Text_loc1..8
    PRIMARY KEY (areatrigger_teleport_id, locale, expansion_mask),
    FOREIGN KEY (areatrigger_teleport_id) REFERENCES areatrigger_teleport (id)
);

-- source: instance_dungeon_encounters.EncounterName2..16 (0 values)
CREATE TABLE instance_encounter_locale (
    instance_encounter_id BIGINT NOT NULL,  -- <- instance_dungeon_encounters.Id
    locale VARCHAR(4) NOT NULL CHECK ((locale IN ('koKR','frFR','deDE','zhCN','zhTW','esES','esMX','ruRU','ptBR'))),  -- koKR=1 frFR=2 deDE=3 zhCN=4 zhTW=5 esES=6 esMX=7 ruRU=8 (legacy _locN); ptBR: no legacy column, read by no core (D56)
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    name TEXT NOT NULL,  -- <- instance_dungeon_encounters.EncounterName2..16
    PRIMARY KEY (instance_encounter_id, locale, expansion_mask),
    FOREIGN KEY (instance_encounter_id) REFERENCES instance_encounter (id)
);

-- source: locales_achievement_reward (0 rows)
CREATE TABLE achievement_reward_locale (
    achievement_id INTEGER NOT NULL,  -- <- locales_achievement_reward.entry
    gender INTEGER NOT NULL,  -- <- locales_achievement_reward.gender
    locale VARCHAR(4) NOT NULL CHECK ((locale IN ('koKR','frFR','deDE','zhCN','zhTW','esES','esMX','ruRU','ptBR'))),  -- koKR=1 frFR=2 deDE=3 zhCN=4 zhTW=5 esES=6 esMX=7 ruRU=8 (legacy _locN); ptBR: no legacy column, read by no core (D56)
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    subject TEXT,  -- <- locales_achievement_reward.subject_loc1..8
    text TEXT,  -- <- locales_achievement_reward.text_loc1..8
    PRIMARY KEY (achievement_id, gender, locale, expansion_mask)
);

-- source: mangos_string.content_loc1..8
CREATE TABLE server_string_locale (
    server_string_id INTEGER NOT NULL,  -- <- mangos_string.entry
    locale VARCHAR(4) NOT NULL CHECK ((locale IN ('koKR','frFR','deDE','zhCN','zhTW','esES','esMX','ruRU','ptBR'))),  -- koKR=1 frFR=2 deDE=3 zhCN=4 zhTW=5 esES=6 esMX=7 ruRU=8 (legacy _locN); ptBR: no legacy column, read by no core (D56)
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    content TEXT NOT NULL,  -- <- mangos_string.content_loc1..8
    PRIMARY KEY (server_string_id, locale, expansion_mask),
    FOREIGN KEY (server_string_id) REFERENCES server_string (id)
);

-- source: spell_template.SpellName2..16, Rank2..16 (0 non-empty values)
CREATE TABLE spell_locale (
    spell_id BIGINT NOT NULL,  -- <- spell_template.Id
    locale VARCHAR(4) NOT NULL CHECK ((locale IN ('koKR','frFR','deDE','zhCN','zhTW','esES','esMX','ruRU','ptBR'))),  -- koKR=1 frFR=2 deDE=3 zhCN=4 zhTW=5 esES=6 esMX=7 ruRU=8 (legacy _locN); ptBR: no legacy column, read by no core (D56)
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    name TEXT,  -- <- spell_template.SpellName2..16
    rank_text TEXT,  -- <- spell_template.Rank2..16
    PRIMARY KEY (spell_id, locale, expansion_mask),
    FOREIGN KEY (spell_id) REFERENCES spell (id)
);

-- source: faction_store.FactionName2..9 (0 non-empty values)
CREATE TABLE faction_locale (
    faction_id BIGINT NOT NULL,  -- <- faction_store.Entry | faction.id (versioned table, no identity table)
    locale VARCHAR(4) NOT NULL CHECK ((locale IN ('koKR','frFR','deDE','zhCN','zhTW','esES','esMX','ruRU','ptBR'))),  -- koKR=1 frFR=2 deDE=3 zhCN=4 zhTW=5 esES=6 esMX=7 ruRU=8 (legacy _locN); ptBR: no legacy column, read by no core (D56)
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    name TEXT,  -- <- faction_store.FactionName2..9
    PRIMARY KEY (faction_id, locale, expansion_mask)
);

-- ARCHIVE (D59), never read by a core: every translated text of the sources that no *_locale table carries (orphan,
-- or beaten by D55 in every expansion of its English text), one row per source carrying it.
-- source: texts of the translation sources (first level, sub-folders) written in no *_locale table (D57, D59)
CREATE TABLE legacy_locale_text (
    locale_table VARCHAR(40) NOT NULL,  -- cmdb *_locale table the text was read for
    field_name VARCHAR(40) NOT NULL,  -- its text column
    entity_id INTEGER NOT NULL,  -- first key column of locale_table
    sub_id INTEGER NOT NULL,  -- second key column (quest goal slot, gossip option index, achievement gender), 0 if none
    locale VARCHAR(4) NOT NULL CHECK ((locale IN ('koKR','frFR','deDE','zhCN','zhTW','esES','esMX','ruRU','ptBR'))),
    source_version VARCHAR(12) NOT NULL,  -- first level: snapshot commit of the DB repository; sub-folder: sha256 prefix of the file
    expansion_mask INTEGER NOT NULL CHECK (expansion_mask BETWEEN 1 AND 255),  -- expansion bits (1 vanilla, 2 tbc, 4 wotlk)
    source VARCHAR(64) NOT NULL,  -- 'first level' or the sub-folder file (locales/<Language>/<file>.sql)
    source_date VARCHAR(10) NOT NULL,  -- ISO date of that commit (first level) or of the commit that produced the file version
    source_column VARCHAR(64) NOT NULL,  -- origin table.column (locales_quest.ObjectiveText1_loc6, broadcast_text_locale.Text_lang)
    reason VARCHAR(16) NOT NULL,  -- R-LOC-ORPHAN or R-LOC-PRIORITY
    detail VARCHAR(96) NOT NULL,  -- what is missing (orphan) or the D55 criterion that beat the text, per expansion if they differ
    text TEXT NOT NULL,
    PRIMARY KEY (locale_table, field_name, entity_id, sub_id, locale, source_version, expansion_mask)
);

-- =====================================================================================
-- Reserved anchor (D4, D25): movement paths are NOT created in V1.1. When D4 is lifted, a path is an
-- ordered list versioned as a whole, like npc_text_option and quest_poi_point:
--   movement_path(id)                                        -- identity, FK target of scripts / spawns
--   movement_path_version(movement_path_id, expansion_mask, ...)   PK (movement_path_id, expansion_mask)
--   movement_path_point(movement_path_id, expansion_mask, point_index, pos_x, pos_y, pos_z, orientation, wait_ms)
--       PK (movement_path_id, expansion_mask, point_index),
--       FK (movement_path_id, expansion_mask) -> movement_path_version
-- =====================================================================================

-- =====================================================================================
-- Contract rows (part of the schema, not generated content)
-- =====================================================================================
INSERT INTO meta_expansion (expansion_bit, code, client_build) VALUES (1, 'vanilla', 5875), (2, 'tbc', 8606), (4, 'wotlk', 12340);
INSERT INTO meta_id_range (table_name, range_start, range_end, meaning) VALUES
    ('broadcast_text', 1000000, 1999999, 'npc_text option without exact broadcast_text match (D9d), not Blizzard'),
    ('vendor_list', 1000000, 1999999, 'personal vendor list of creature (id - 1000000), D9a'),
    ('trainer_list', 1000000, 1999999, 'personal trainer list of creature (id - 1000000), D9a'),
    ('conditions', 9000000, 9499999, 'condition whose legacy id is taken by another tuple, or whose children got a higher id'),
    ('conditions', 9500000, 9999999, 'synthetic OR condition (gossip_menu rows merged, R-GOSSIP-OR)'),
    ('creature_equipment', 9000000, 9999999, 'equipment triplet whose legacy id is taken by another triplet');
INSERT INTO meta_override_column (table_name, column_name, mask_word, bit_index, bit_value) VALUES
    ('creature_template', 'name', 1, 0, 1),
    ('creature_template', 'subname', 1, 1, 2),
    ('creature_template', 'icon_name', 1, 2, 4),
    ('creature_template', 'min_level', 1, 3, 8),
    ('creature_template', 'max_level', 1, 4, 16),
    ('creature_template', 'faction', 1, 5, 32),
    ('creature_template', 'scale', 1, 6, 64),
    ('creature_template', 'family', 1, 7, 128),
    ('creature_template', 'creature_type', 1, 8, 256),
    ('creature_template', 'inhabit_flags', 1, 9, 512),
    ('creature_template', 'regen_flags', 1, 10, 1024),
    ('creature_template', 'racial_leader', 1, 11, 2048),
    ('creature_template', 'npc_flags', 1, 12, 4096),
    ('creature_template', 'unit_flags', 1, 13, 8192),
    ('creature_template', 'unit_flags_2', 1, 14, 16384),
    ('creature_template', 'dynamic_flags', 1, 15, 32768),
    ('creature_template', 'creature_flags', 1, 16, 65536),
    ('creature_template', 'creature_type_flags', 1, 17, 131072),
    ('creature_template', 'static_flags_1', 1, 18, 262144),
    ('creature_template', 'static_flags_2', 1, 19, 524288),
    ('creature_template', 'static_flags_3', 1, 20, 1048576),
    ('creature_template', 'static_flags_4', 1, 21, 2097152),
    ('creature_template', 'immunity_flags', 1, 22, 4194304),
    ('creature_template', 'speed_walk', 1, 23, 8388608),
    ('creature_template', 'speed_run', 1, 24, 16777216),
    ('creature_template', 'hover_height', 1, 25, 33554432),
    ('creature_template', 'detection_range', 1, 26, 67108864),
    ('creature_template', 'call_for_help_range', 1, 27, 134217728),
    ('creature_template', 'pursuit_ms', 1, 28, 268435456),
    ('creature_template', 'leash_range', 1, 29, 536870912),
    ('creature_template', 'unit_class', 1, 30, 1073741824),
    ('creature_template', 'creature_rank', 1, 31, 2147483648),
    ('creature_template', 'expansion', 1, 32, 4294967296),
    ('creature_template', 'health_multiplier', 1, 33, 8589934592),
    ('creature_template', 'power_multiplier', 1, 34, 17179869184),
    ('creature_template', 'damage_multiplier', 1, 35, 34359738368),
    ('creature_template', 'damage_variance', 1, 36, 68719476736),
    ('creature_template', 'armor_multiplier', 1, 37, 137438953472),
    ('creature_template', 'experience_multiplier', 1, 38, 274877906944),
    ('creature_template', 'strength_multiplier', 1, 39, 549755813888),
    ('creature_template', 'agility_multiplier', 1, 40, 1099511627776),
    ('creature_template', 'stamina_multiplier', 1, 41, 2199023255552),
    ('creature_template', 'intellect_multiplier', 1, 42, 4398046511104),
    ('creature_template', 'spirit_multiplier', 1, 43, 8796093022208),
    ('creature_template', 'melee_attack_time_ms', 1, 44, 17592186044416),
    ('creature_template', 'ranged_attack_time_ms', 1, 45, 35184372088832),
    ('creature_template', 'damage_school', 1, 46, 70368744177664),
    ('creature_template', 'min_loot_gold', 1, 47, 140737488355328),
    ('creature_template', 'max_loot_gold', 1, 48, 281474976710656),
    ('creature_template', 'loot_id', 1, 49, 562949953421312),
    ('creature_template', 'pickpocket_loot_id', 1, 50, 1125899906842624),
    ('creature_template', 'skinning_loot_id', 1, 51, 2251799813685248),
    ('creature_template', 'kill_credit_1', 1, 52, 4503599627370496),
    ('creature_template', 'kill_credit_2', 1, 53, 9007199254740992),
    ('creature_template', 'mechanic_immune_mask', 1, 54, 18014398509481984),
    ('creature_template', 'school_immune_mask', 1, 55, 36028797018963968),
    ('creature_template', 'pet_spell_data_id', 1, 56, 72057594037927936),
    ('creature_template', 'trainer_type', 1, 57, 144115188075855872),
    ('creature_template', 'trainer_spell_id', 1, 58, 288230376151711744),
    ('creature_template', 'trainer_class', 1, 59, 576460752303423488),
    ('creature_template', 'trainer_race', 1, 60, 1152921504606846976),
    ('creature_template', 'gossip_menu_id', 1, 61, 2305843009213693952),
    ('creature_template', 'interaction_pause_ms', 1, 62, 4611686018427387904),
    ('creature_template', 'corpse_decay_sec', 2, 0, 1),
    ('creature_template', 'string_id_1', 2, 1, 2),
    ('creature_template', 'string_id_2', 2, 2, 4),
    ('creature_template', 'equipment_id', 2, 3, 8),
    ('creature_template', 'movement_info_id', 2, 4, 16),
    ('creature_template', 'vehicle_id', 2, 5, 32),
    ('creature_template', 'mount_display_id', 2, 6, 64),
    ('creature_template', 'stand_state', 2, 7, 128),
    ('creature_template', 'sheath_state', 2, 8, 256),
    ('creature_template', 'emote_id', 2, 9, 512),
    ('creature_template', 'move_flags', 2, 10, 1024),
    ('creature_template', 'pvp_flags', 2, 11, 2048),
    ('creature_template', 'has_addon', 2, 12, 4096),
    ('gameobject_template', 'go_type', 1, 0, 1),
    ('gameobject_template', 'display_id', 1, 1, 2),
    ('gameobject_template', 'name', 1, 2, 4),
    ('gameobject_template', 'icon_name', 1, 3, 8),
    ('gameobject_template', 'opening_text', 1, 4, 16),
    ('gameobject_template', 'closing_text', 1, 5, 32),
    ('gameobject_template', 'faction', 1, 6, 64),
    ('gameobject_template', 'go_flags', 1, 7, 128),
    ('gameobject_template', 'go_extra_flags', 1, 8, 256),
    ('gameobject_template', 'size', 1, 9, 512),
    ('gameobject_template', 'min_money_loot', 1, 10, 1024),
    ('gameobject_template', 'max_money_loot', 1, 11, 2048),
    ('gameobject_template', 'lock_id', 1, 12, 4096),
    ('gameobject_template', 'loot_id', 1, 13, 8192),
    ('gameobject_template', 'linked_trap_id', 1, 14, 16384),
    ('gameobject_template', 'page_text_id', 1, 15, 32768),
    ('gameobject_template', 'gossip_menu_id', 1, 16, 65536),
    ('gameobject_template', 'custom_data_1', 1, 17, 131072),
    ('gameobject_template', 'string_id', 1, 18, 262144),
    ('gameobject_template', 'auto_close_ms', 1, 19, 524288),
    ('creature', 'creature_id', 1, 0, 1),
    ('creature', 'map_id', 1, 1, 2),
    ('creature', 'spawn_mask', 1, 2, 4),
    ('creature', 'phase_mask', 1, 3, 8),
    ('creature', 'pos_x', 1, 4, 16),
    ('creature', 'pos_y', 1, 5, 32),
    ('creature', 'pos_z', 1, 6, 64),
    ('creature', 'orientation', 1, 7, 128),
    ('creature', 'respawn_min_sec', 1, 8, 256),
    ('creature', 'respawn_max_sec', 1, 9, 512),
    ('gameobject', 'gameobject_id', 1, 0, 1),
    ('gameobject', 'map_id', 1, 1, 2),
    ('gameobject', 'spawn_mask', 1, 2, 4),
    ('gameobject', 'phase_mask', 1, 3, 8),
    ('gameobject', 'pos_x', 1, 4, 16),
    ('gameobject', 'pos_y', 1, 5, 32),
    ('gameobject', 'pos_z', 1, 6, 64),
    ('gameobject', 'orientation', 1, 7, 128),
    ('gameobject', 'rotation_0', 1, 8, 256),
    ('gameobject', 'rotation_1', 1, 9, 512),
    ('gameobject', 'rotation_2', 1, 10, 1024),
    ('gameobject', 'rotation_3', 1, 11, 2048),
    ('gameobject', 'respawn_min_sec', 1, 12, 4096),
    ('gameobject', 'respawn_max_sec', 1, 13, 8192),
    ('item_template', 'item_class', 1, 0, 1),
    ('item_template', 'item_subclass', 1, 1, 2),
    ('item_template', 'sound_override_subclass', 1, 2, 4),
    ('item_template', 'name', 1, 3, 8),
    ('item_template', 'display_id', 1, 4, 16),
    ('item_template', 'quality', 1, 5, 32),
    ('item_template', 'item_flags', 1, 6, 64),
    ('item_template', 'item_flags_2', 1, 7, 128),
    ('item_template', 'item_extra_flags', 1, 8, 256),
    ('item_template', 'buy_count', 1, 9, 512),
    ('item_template', 'buy_price', 1, 10, 1024),
    ('item_template', 'sell_price', 1, 11, 2048),
    ('item_template', 'inventory_type', 1, 12, 4096),
    ('item_template', 'class_mask', 1, 13, 8192),
    ('item_template', 'race_mask', 1, 14, 16384),
    ('item_template', 'item_level', 1, 15, 32768),
    ('item_template', 'required_level', 1, 16, 65536),
    ('item_template', 'required_skill', 1, 17, 131072),
    ('item_template', 'required_skill_rank', 1, 18, 262144),
    ('item_template', 'required_spell_id', 1, 19, 524288),
    ('item_template', 'required_honor_rank', 1, 20, 1048576),
    ('item_template', 'required_city_rank', 1, 21, 2097152),
    ('item_template', 'required_reputation_faction', 1, 22, 4194304),
    ('item_template', 'required_reputation_rank', 1, 23, 8388608),
    ('item_template', 'max_count', 1, 24, 16777216),
    ('item_template', 'stackable', 1, 25, 33554432),
    ('item_template', 'container_slots', 1, 26, 67108864),
    ('item_template', 'stats_count', 1, 27, 134217728),
    ('item_template', 'scaling_stat_distribution', 1, 28, 268435456),
    ('item_template', 'scaling_stat_value', 1, 29, 536870912),
    ('item_template', 'armor', 1, 30, 1073741824),
    ('item_template', 'delay_ms', 1, 31, 2147483648),
    ('item_template', 'ammo_type', 1, 32, 4294967296),
    ('item_template', 'ranged_mod_range', 1, 33, 8589934592),
    ('item_template', 'bonding', 1, 34, 17179869184),
    ('item_template', 'description', 1, 35, 34359738368),
    ('item_template', 'page_text_id', 1, 36, 68719476736),
    ('item_template', 'language_id', 1, 37, 137438953472),
    ('item_template', 'page_material', 1, 38, 274877906944),
    ('item_template', 'start_quest_id', 1, 39, 549755813888),
    ('item_template', 'lock_id', 1, 40, 1099511627776),
    ('item_template', 'material', 1, 41, 2199023255552),
    ('item_template', 'sheath', 1, 42, 4398046511104),
    ('item_template', 'random_property', 1, 43, 8796093022208),
    ('item_template', 'random_suffix', 1, 44, 17592186044416),
    ('item_template', 'block', 1, 45, 35184372088832),
    ('item_template', 'item_set', 1, 46, 70368744177664),
    ('item_template', 'max_durability', 1, 47, 140737488355328),
    ('item_template', 'area_id', 1, 48, 281474976710656),
    ('item_template', 'map_id', 1, 49, 562949953421312),
    ('item_template', 'bag_family', 1, 50, 1125899906842624),
    ('item_template', 'totem_category', 1, 51, 2251799813685248),
    ('item_template', 'socket_bonus', 1, 52, 4503599627370496),
    ('item_template', 'gem_properties', 1, 53, 9007199254740992),
    ('item_template', 'required_disenchant_skill', 1, 54, 18014398509481984),
    ('item_template', 'armor_damage_modifier', 1, 55, 36028797018963968),
    ('item_template', 'duration', 1, 56, 72057594037927936),
    ('item_template', 'item_limit_category', 1, 57, 144115188075855872),
    ('item_template', 'holiday_id', 1, 58, 288230376151711744),
    ('item_template', 'disenchant_loot_id', 1, 59, 576460752303423488),
    ('item_template', 'food_type', 1, 60, 1152921504606846976),
    ('item_template', 'min_money_loot', 1, 61, 2305843009213693952),
    ('item_template', 'max_money_loot', 1, 62, 4611686018427387904),
    ('quest_template', 'method', 1, 0, 1),
    ('quest_template', 'zone_or_sort', 1, 1, 2),
    ('quest_template', 'min_level', 1, 2, 4),
    ('quest_template', 'max_level', 1, 3, 8),
    ('quest_template', 'quest_level', 1, 4, 16),
    ('quest_template', 'quest_type', 1, 5, 32),
    ('quest_template', 'class_mask', 1, 6, 64),
    ('quest_template', 'race_mask', 1, 7, 128),
    ('quest_template', 'required_skill', 1, 8, 256),
    ('quest_template', 'required_skill_value', 1, 9, 512),
    ('quest_template', 'required_condition_id', 1, 10, 1024),
    ('quest_template', 'rep_objective_faction', 1, 11, 2048),
    ('quest_template', 'rep_objective_value', 1, 12, 4096),
    ('quest_template', 'required_min_rep_faction', 1, 13, 8192),
    ('quest_template', 'required_min_rep_value', 1, 14, 16384),
    ('quest_template', 'required_max_rep_faction', 1, 15, 32768),
    ('quest_template', 'required_max_rep_value', 1, 16, 65536),
    ('quest_template', 'suggested_players', 1, 17, 131072),
    ('quest_template', 'limit_time_sec', 1, 18, 262144),
    ('quest_template', 'quest_flags', 1, 19, 524288),
    ('quest_template', 'quest_special_flags', 1, 20, 1048576),
    ('quest_template', 'prev_quest_id', 1, 21, 2097152),
    ('quest_template', 'prev_quest_active', 1, 22, 4194304),
    ('quest_template', 'next_quest_id', 1, 23, 8388608),
    ('quest_template', 'next_quest_active', 1, 24, 16777216),
    ('quest_template', 'exclusive_group', 1, 25, 33554432),
    ('quest_template', 'breadcrumb_for_quest_id', 1, 26, 67108864),
    ('quest_template', 'next_quest_in_chain', 1, 27, 134217728),
    ('quest_template', 'src_item_id', 1, 28, 268435456),
    ('quest_template', 'src_item_count', 1, 29, 536870912),
    ('quest_template', 'src_spell_id', 1, 30, 1073741824),
    ('quest_template', 'title', 1, 31, 2147483648),
    ('quest_template', 'details', 1, 32, 4294967296),
    ('quest_template', 'objectives', 1, 33, 8589934592),
    ('quest_template', 'offer_reward_text', 1, 34, 17179869184),
    ('quest_template', 'request_items_text', 1, 35, 34359738368),
    ('quest_template', 'end_text', 1, 36, 68719476736),
    ('quest_template', 'completed_text', 1, 37, 137438953472),
    ('quest_template', 'char_title_id', 1, 38, 274877906944),
    ('quest_template', 'players_slain', 1, 39, 549755813888),
    ('quest_template', 'bonus_talents', 1, 40, 1099511627776),
    ('quest_template', 'reward_xp_id', 1, 41, 2199023255552),
    ('quest_template', 'reward_or_required_money', 1, 42, 4398046511104),
    ('quest_template', 'reward_money_max_level', 1, 43, 8796093022208),
    ('quest_template', 'reward_spell_id', 1, 44, 17592186044416),
    ('quest_template', 'reward_spell_cast_id', 1, 45, 35184372088832),
    ('quest_template', 'reward_mail_template_id', 1, 46, 70368744177664),
    ('quest_template', 'reward_mail_delay_sec', 1, 47, 140737488355328),
    ('quest_template', 'reward_honor_addition', 1, 48, 281474976710656),
    ('quest_template', 'reward_honor_multiplier', 1, 49, 562949953421312),
    ('quest_template', 'reward_honorable_kills', 1, 50, 1125899906842624),
    ('quest_template', 'point_map_id', 1, 51, 2251799813685248),
    ('quest_template', 'point_x', 1, 52, 4503599627370496),
    ('quest_template', 'point_y', 1, 53, 9007199254740992),
    ('quest_template', 'point_opt', 1, 54, 18014398509481984),
    ('spell', 'school_mask', 1, 0, 1),
    ('spell', 'category', 1, 1, 2),
    ('spell', 'dispel', 1, 2, 4),
    ('spell', 'mechanic', 1, 3, 8),
    ('spell', 'attributes', 1, 4, 16),
    ('spell', 'attributes_ex_1', 1, 5, 32),
    ('spell', 'attributes_ex_2', 1, 6, 64),
    ('spell', 'attributes_ex_3', 1, 7, 128),
    ('spell', 'attributes_ex_4', 1, 8, 256),
    ('spell', 'attributes_ex_5', 1, 9, 512),
    ('spell', 'attributes_ex_6', 1, 10, 1024),
    ('spell', 'attributes_ex_7', 1, 11, 2048),
    ('spell', 'attributes_server', 1, 12, 4096),
    ('spell', 'stances', 1, 13, 8192),
    ('spell', 'stances_not', 1, 14, 16384),
    ('spell', 'targets', 1, 15, 32768),
    ('spell', 'target_creature_type', 1, 16, 65536),
    ('spell', 'requires_spell_focus', 1, 17, 131072),
    ('spell', 'facing_caster_flags', 1, 18, 262144),
    ('spell', 'caster_aura_state', 1, 19, 524288),
    ('spell', 'target_aura_state', 1, 20, 1048576),
    ('spell', 'caster_aura_state_not', 1, 21, 2097152),
    ('spell', 'target_aura_state_not', 1, 22, 4194304),
    ('spell', 'caster_aura_spell', 1, 23, 8388608),
    ('spell', 'target_aura_spell', 1, 24, 16777216),
    ('spell', 'exclude_caster_aura_spell', 1, 25, 33554432),
    ('spell', 'exclude_target_aura_spell', 1, 26, 67108864),
    ('spell', 'casting_time_index', 1, 27, 134217728),
    ('spell', 'recovery_time', 1, 28, 268435456),
    ('spell', 'category_recovery_time', 1, 29, 536870912),
    ('spell', 'interrupt_flags', 1, 30, 1073741824),
    ('spell', 'aura_interrupt_flags', 1, 31, 2147483648),
    ('spell', 'channel_interrupt_flags', 1, 32, 4294967296),
    ('spell', 'proc_flags', 1, 33, 8589934592),
    ('spell', 'proc_chance', 1, 34, 17179869184),
    ('spell', 'proc_charges', 1, 35, 34359738368),
    ('spell', 'max_level', 1, 36, 68719476736),
    ('spell', 'base_level', 1, 37, 137438953472),
    ('spell', 'spell_level', 1, 38, 274877906944),
    ('spell', 'duration_index', 1, 39, 549755813888),
    ('spell', 'power_type', 1, 40, 1099511627776),
    ('spell', 'mana_cost', 1, 41, 2199023255552),
    ('spell', 'mana_cost_per_level', 1, 42, 4398046511104),
    ('spell', 'mana_per_second', 1, 43, 8796093022208),
    ('spell', 'mana_cost_percentage', 1, 44, 17592186044416),
    ('spell', 'rune_cost_id', 1, 45, 35184372088832),
    ('spell', 'range_index', 1, 46, 70368744177664),
    ('spell', 'speed', 1, 47, 140737488355328),
    ('spell', 'stack_amount', 1, 48, 281474976710656),
    ('spell', 'totem_1', 1, 49, 562949953421312),
    ('spell', 'totem_2', 1, 50, 1125899906842624),
    ('spell', 'totem_category_1', 1, 51, 2251799813685248),
    ('spell', 'totem_category_2', 1, 52, 4503599627370496),
    ('spell', 'equipped_item_class', 1, 53, 9007199254740992),
    ('spell', 'equipped_item_subclass_mask', 1, 54, 18014398509481984),
    ('spell', 'equipped_item_inventory_type_mask', 1, 55, 36028797018963968),
    ('spell', 'spell_visual_1', 1, 56, 72057594037927936),
    ('spell', 'spell_visual_2', 1, 57, 144115188075855872),
    ('spell', 'spell_icon_id', 1, 58, 288230376151711744),
    ('spell', 'spell_priority', 1, 59, 576460752303423488),
    ('spell', 'name', 1, 60, 1152921504606846976),
    ('spell', 'rank_text', 1, 61, 2305843009213693952),
    ('spell', 'start_recovery_category', 1, 62, 4611686018427387904),
    ('spell', 'start_recovery_time', 2, 0, 1),
    ('spell', 'max_target_level', 2, 1, 2),
    ('spell', 'spell_family_name', 2, 2, 4),
    ('spell', 'spell_family_flags_0', 2, 3, 8),
    ('spell', 'spell_family_flags_1', 2, 4, 16),
    ('spell', 'spell_family_flags_2', 2, 5, 32),
    ('spell', 'max_affected_targets', 2, 6, 64),
    ('spell', 'dmg_class', 2, 7, 128),
    ('spell', 'prevention_type', 2, 8, 256),
    ('spell', 'area_id', 2, 9, 512),
    ('spell', 'spell_difficulty_id', 2, 10, 1024),
    ('spell', 'cone_degrees', 2, 11, 2048),
    ('spell', 'elixir_mask', 2, 12, 4096),
    ('spell', 'threat_value', 2, 13, 8192),
    ('spell', 'threat_multiplier', 2, 14, 16384),
    ('spell', 'threat_ap_bonus', 2, 15, 32768),
    ('spell', 'threat_inverse_effect_mask', 2, 16, 65536),
    ('spell', 'mana_per_second_per_level', 2, 17, 131072);
