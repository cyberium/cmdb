"""Descriptions of every table and column of cmdb (D34 (1)): the meaning part of the format specification.

Declarative data, read by tools/spec.py (private, out/format/). The schema model (schema/model_*.py) gives types,
keys and sources; the flag registry (schema/flags), the meaning statuses (schema/meaning.py), the coverage
matrix and the generator rules give the rest. This file only says what the model cannot: what a value MEANS.

    TABLES['creature_template'] = "role of the table"
    COLUMNS['creature_template.faction'] = D(meaning, unit=..., values=..., null=..., proof=...)

Fields of D (English prose, identifiers as in the code):
  meaning  meaning of the column (mandatory)
  unit     unit (ms, s, yards, copper coins, percentage...) when there is one
  values   allowed values: enumeration, range, or client DBC table (per expansion if it changes)
  null     meaning of NULL (mandatory for a nullable column)
  proof    proof: file:line of a core of the snapshot (path relative to src/game, prefixed with the
           expansion: 'w:Globals/ObjectMgr.cpp:8860'), DBC table, or decision (D19...). May stay empty
           when a source column is read by a core: tools/spec.py then adds the loader line of
           each core (tools/cpp_columns.py), which proves the read.
  unknown  non-empty = "meaning not established": what is known, and what is missing (counted by spec.py --check)

Generic descriptions (expansion_mask by table kind, `locale` of the *_locale tables, override bookkeeping)
are at the end: GENERIC_MASK, LOCALE, OVERRIDE. Never invent: an unproven meaning goes in `unknown`.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class D:
    meaning: str
    unit: str = ""
    values: str = ""
    null: str = ""
    proof: str = ""
    unknown: str = ""


TABLES: dict[str, str] = {}
COLUMNS: dict[str, D] = {}


def tab(name: str, text: str) -> None:
    if name in TABLES:
        raise ValueError(f"two descriptions for table {name}")
    TABLES[name] = text


def col(table: str, column: str, meaning: str, **kw) -> None:
    key = f"{table}.{column}"
    if key in COLUMNS:
        raise ValueError(f"two descriptions for {key}")
    COLUMNS[key] = D(meaning, **kw)


def cols(table: str, spec: dict[str, D]) -> None:
    for c, d in spec.items():
        key = f"{table}.{c}"
        if key in COLUMNS:
            raise ValueError(f"two descriptions for {key}")
        COLUMNS[key] = d


# Common phrases ------------------------------------------------------------------------------------
DBC = "id in `{}` of the client of each expansion (client data, absent from cmdb)"
COND_NULL = "no condition (always true)"
NO_REF = "none"
F32 = "floating-point number (32-bit float for the core, D30)"
FLAGS = ("semantic flags of cmdb (D7, D31): one bit = one meaning in every expansion; exact projection "
         "to the original bits of each expansion in `meta_flag_legacy` and the domain table in `docs/FLAGS.md`")
TEXT_EN = "English text (enUS); the other languages are in the matching `*_locale` table (D12)"
COPPER = "copper coins (1 gold = 10,000)"
LOCALES = ("`koKR`, `frFR`, `deDE`, `zhCN`, `zhTW`, `esES`, `esMX`, `ruRU`, `ptBR` (never `enUS`, D12; `ptBR`: "
           "`broadcast_text_locale` only, without an original `_locN` column, read by no core, kept: D56)")


# =================================================================================================
# 0. Foundation: registries, migrations, conditions
# =================================================================================================
tab("meta_expansion", "Registry of the known expansions. Every bit of `expansion_mask` (everywhere in the database) "
    "must be listed here: a 4th expansion is one more row, with no table rebuild (D24).")
cols("meta_expansion", {
    "expansion_bit": D("Bit of the expansion in every `expansion_mask`.", values="1 vanilla, 2 tbc, 4 wotlk "
                       "(bits 8..128 reserved for future expansions)", proof="D24; contract rows of db/schema.sql"),
    "code": D("Short code of the expansion.", values="`vanilla`, `tbc`, `wotlk`", proof="D24; contract rows"),
    "client_build": D("Build number of the client served by this expansion.",
                      values="5875 (1.12.1), 8606 (2.4.3), 12340 (3.3.5a)", proof="contract rows of db/schema.sql"),
})

tab("meta_release", "Identity of the base (D62, D67), one row: its state `CMDB-SS.RR[-AASS[.NNNN]]` (schema/version.py), "
    "its channel and the fingerprint of its content. A core compares it with the manifest of the channel it follows "
    "(release, prerelease or nightly). A local build holds a `dev` row; `tools/release.py` completes it for a "
    "release. Replaces `db_version`.")
cols("meta_release", {
    "release_id": D("Key of the single row.", values="1", proof="CHECK release_id = 1"),
    "version_major": D("SS: the human release. One more at each release made by hand (workflow `release`).",
                       values=">= 1", proof="db/VERSION; D67"),
    "version_minor": D("RR: the schema revision within SS. 00 at a release whose schema is the previous release's "
                       "(01 otherwise); one more at each change of the schema (`tools/db.py schema-revision`, checked by "
                       "`tools/check.py`). A core reads the schema of the state where it appeared.",
                       values=">= 0", proof="db/VERSION; D67"),
    "prerelease_week": D("AASS: the week of the series, (ISO year - 2000) * 100 + ISO week (2652, 2653, 2701...). A "
                         "release opens the series of its week, a Sunday prerelease a new one.",
                         values=">= 0, e.g. `2653`", null="a release, and a local build before the first series",
                         proof="db/VERSION; D67"),
    "channel": D("How the base was built: `release` (a version made by hand, the default channel of the cores), "
                 "`prerelease` (the Sunday version, when updates were applied that week), `nightly` (the state after "
                 "each applied update), `dev` (a local build).",
                 values="`release`, `prerelease`, `nightly`, `dev`", proof="tools/release.py; D67"),
    "build_date": D("Date and time the release was built.", values="ISO-8601 UTC, e.g. `2026-12-17T05:31:02Z`",
                    null="a local build", proof="tools/release.py"),
    "title": D("Title of the release: its name (schema/version.py).",
               values="`CMDB-02.00`, `CMDB-02.00-2653 (prerelease)`, `CMDB-02.00-2653.0003 (nightly)`; "
                      "`CMDB-02.00-2653 (local build)`", proof="tools/release.py, tools/db.py"),
    "pending_updates": D("NNNN: the updates applied since the latest anchor (release or prerelease), i.e. the files of "
                         "`updates/applied/` (one more after each update applied by the robot).",
                         values=">= 0; 0 in a release, a prerelease and a local build", proof="tools/release.py; D67"),
    "content_sha256": D("Fingerprint of the content: SHA-256 of a canonical encoding of every table but this one "
                        "(definition in tools/release.py, recomputed independently by tools/audit.py). Two bases with "
                        "the same fingerprint hold the same data.", values="64 lower-case hexadecimal digits",
                        null="a local build", proof="tools/release.py; D64"),
    "commit_sha": D("Commit of the cmdb repository the release was built from.", values="40 hexadecimal digits",
                    null="a local build, or a release built outside a git checkout", proof="tools/release.py"),
})

tab("meta_flag_bit", "Registry of the semantic flags (D7, D20, D31): for each flag column of cmdb, the meaning "
    "of each stored bit. Filled from `schema/flags` (`meta_rows()`). Flags never stored "
    "(`deprecated_noop`, `reserved`) have no bit.")
cols("meta_flag_bit", {
    "table_name": D("cmdb table of the flag column.", proof="D31"),
    "column_name": D("Flag column of cmdb (e.g. `npc_flags`).", proof="D31"),
    "bit_index": D("Number of the semantic bit in the column.", values="0..62 (at most 63 bits per column, D20)", proof="D20"),
    "flag_name": D("Semantic name of the flag, in snake_case, unique in the column.", proof="D31"),
    "bit_value": D("Value of the bit, 2^`bit_index`: a value carries the flag if `(value & bit_value) <> 0`; no "
                   "`<<` shift to write in SQL (wrong beyond 31 bits with a 32-bit PostgreSQL integer, D47).",
                   values="power of 2, 1..2^62", proof="D47; checked equal to 2^bit_index (audit [9])"),
    "status": D("Default status of the flag.", values="`mapped` (proven server effect), `client_only` (relayed to the client), "
                "`derived` (runtime state, never stored), `deprecated_noop` (no effect, removed: R-FLAG-NOOP), "
                "`reserved`", proof="schema/flags/model.py (STATUSES), D31"),
    "meaning": D("Explanation of the flag (English), with its original enumerators when they differ.",
                 null="no explanation beyond the name", proof="schema/flags"),
})

tab("meta_flag_legacy", "Projection of each flag to each expansion: original bit (or value) ↔ semantic bit. "
    "This is the table an adapted core uses to rebuild its original bits (bijection on the stored bits, D7).")
cols("meta_flag_legacy", {
    "table_name": D("cmdb table of the flag column.", proof="D31"),
    "column_name": D("Flag column of cmdb.", proof="D31"),
    "expansion_bit": D("Expansion of the projection.", values="bit of `meta_expansion`", proof="D24"),
    "legacy_column": D("Original column `table.column` that carries this flag in the expansion (e.g. `creature_template.NpcFlags`). "
                       "One original column can feed two cmdb columns (UnitFlags 0x1000 = `pvp_flags` in 1.12 / 2.4.3, D31 Q2).",
                       proof="D31 Q2"),
    "legacy_kind": D("Shape of the original field.", values="`bit` (`legacy_bit` = bit number), `value` (one value per flag: "
                     "BagFamily, School 1.12), `bool` (0/1 column)", proof="schema/flags/__init__.py (LEGACY_KIND)"),
    "legacy_bit": D("Original bit (or original value if `legacy_kind = 'value'`).", values="0..63", proof="D31"),
    "legacy_value": D("What the flag adds to the original column: 2^`legacy_bit` (`bit`), `legacy_bit` (`value`), 1 "
                      "(`bool`); rebuilding an original value = sum of the `legacy_value` of its set flags, with no "
                      "shift in SQL (D47).", values="signed 64-bit integer; 2^63 in two's complement",
                      proof="D47; checked (audit [9])"),
    "flag_name": D("Semantic name of the flag (the one of `meta_flag_bit`).", proof="D31"),
    "bit_index": D("Matching semantic bit.", values="0..62", null="flag never stored (`deprecated_noop` or "
                   "`reserved`): the original bit is removed at generation (R-FLAG-NOOP)", proof="D31, R-FLAG-NOOP"),
    "bit_value": D("2^`bit_index` (like `meta_flag_bit.bit_value`): tests a cmdb value without a shift (D47).",
                   values="power of 2, 1..2^62", null="with `bit_index` (flag never stored)", proof="D47"),
    "status": D("Status of the flag in this expansion.", values="as `meta_flag_bit.status`", proof="D31"),
})

tab("meta_flag_absence", "Numbered flags absent from an expansion (no projection), with the policy applied "
    "by the auditor (D31 Q1).")
cols("meta_flag_absence", {
    "table_name": D("cmdb table of the flag column.", proof="D31"),
    "column_name": D("Flag column of cmdb.", proof="D31"),
    "bit_index": D("Semantic bit absent from the expansion.", values="0..62", proof="D31"),
    "expansion_bit": D("Expansion where the flag does not exist.", values="bit of `meta_expansion`", proof="D24"),
    "absent_policy": D("What this bit means for the expansion.", values="`reject`: a value of the expansion that carries this bit "
                       "is invalid; `inert`: the whole column does not exist in the expansion, the bit is ignored at "
                       "projection (D31 Q1)", proof="D31 Q1"),
})

tab("meta_override_column", "Contract of Pattern A (D19): the stable bit of each overridable column of the 7 wide "
    "tables in `override_mask` / `override_mask_2`, frozen in `schema/override_bits.py` (D50): additions only, a "
    "dropped column withdraws its bit, no bit is reassigned or shifted by the column order; 126 columns at "
    "most per table (schema generation fails beyond). Equal to the frozen registry (audit [9]).")
cols("meta_override_column", {
    "table_name": D("Pattern A table (without the `_override` suffix).", proof="D19"),
    "column_name": D("Overridable column.", proof="D19"),
    "mask_word": D("Word of the mask that carries the bit.", values="1 = `override_mask`, 2 = `override_mask_2`", proof="D19"),
    "bit_index": D("Bit of the column in this word.", values="0..62", proof="D19, D20, D46"),
    "bit_value": D("Value of the bit, 2^`bit_index`: `override_mask | bit_value` sets the column, "
                   "`(override_mask & bit_value) <> 0` tests it; no shift in SQL (portable, D47).",
                   values="power of 2, 1..2^62", proof="D47; checked equal to 2^bit_index (audit [9])"),
})

tab("meta_absent_column", "Columns \"not applicable\" to an expansion (D24, D48), machine-readable: no "
    "column of the source of this expansion feeds them (coverage matrix), the core of this expansion has nothing "
    "to read there and they are never overridden for it. A column without a source column (keys, masks, ids created "
    "by cmdb) is not listed: it applies to every expansion.")
cols("meta_absent_column", {
    "table_name": D("cmdb table.", proof="D48"),
    "column_name": D("Column not applicable to the expansion.", proof="D48; recomputed from the sources (value_check)"),
    "expansion_bit": D("Expansion to which the column does not apply.", values="bit of `meta_expansion`", proof="D24"),
})

tab("meta_id_range", "Identifier ranges reserved by cmdb for synthetic rows (neither Blizzard nor the original "
    "databases). An editor must not create an identifier there by hand.")
cols("meta_id_range", {
    "table_name": D("Table whose identifier range is reserved.", proof="D9a, D9d, D24"),
    "range_start": D("First identifier of the range (inclusive).", proof="contract rows of db/schema.sql"),
    "range_end": D("Last identifier of the range (inclusive).", values=">= range_start", proof="CHECK of the model"),
    "meaning": D("What the identifiers of the range are (English).", proof="contract rows"),
})

tab("meta_id_remap", "Every original identifier that changes in cmdb, per expansion: content-addressed conditions "
    "and equipment, personal lists of vendors and trainers (D24). Used by the tools and by the key coverage "
    "audit; the core does not read it.")
cols("meta_id_remap", {
    "source_table": D("Original table of the identifier (e.g. `conditions`, `creature_equip_template`, `npc_vendor`).", proof="D24"),
    "source_id": D("Identifier in the original database of the expansion.", proof="D24"),
    "expansion_bit": D("Expansion of the original database.", values="bit of `meta_expansion`", proof="D24"),
    "target_table": D("cmdb table of the reassigned identifier.", proof="D24"),
    "target_id": D("Identifier in cmdb.", proof="D24, R-COND, R-EQUIP, R-LIST"),
})

tab("meta_recycled_id", "Lineages of identifiers recycled by Blizzard for another entity (creature 29: "
    "Dragon Spawn in v/t, Kanrethad in w). No row, child or translation covers two lineages; the "
    "propagation of translations stops at a lineage (D21, D37).")
cols("meta_recycled_id", {
    "table_name": D("Table of the entity (`creature_template`, `gameobject_template`, `item_template`, `quest_template`, `spell`).", proof="D24, D37"),
    "entity_id": D("Recycled identifier.", proof="D24"),
    "lineage": D("Number of the lineage behind this identifier, 1 = the oldest.", values=">= 1", proof="D37 (R-RECYCLED)"),
    "expansion_mask": D("Expansions where the identifier designates this lineage.", values="expansion mask (D24), disjoint "
                        "between lineages of the same identifier", proof="D24, D37"),
    "label": D("Name of the entity in this lineage (for humans).", proof="D37"),
})

tab("meta_go_type_field", "Catalog of the meaning of the `data0..23` slots of the gameobject templates, per type and per "
    "expansion (D14): the reading key of `gameobject_template_data`. Filled from the `GameObjectInfo` unions "
    "of `GameObject.h` of the 3 cores.")
cols("meta_go_type_field", {
    "go_type": D("Gameobject type (`GameobjectTypes`).", values="0..63", proof="GameObject.h of the 3 cores (D14)"),
    "data_index": D("Index of the `dataN` slot.", values="0..23", proof="D14"),
    "expansion_mask": D("Expansions where the slot has this meaning.", values="expansion mask (D24)", proof="D14, D24"),
    "field_name": D("Name of the member of the core's `GameObjectInfo` union (e.g. `lockId`, `autoCloseTime`).", proof="GameObject.h (D14)"),
    "unit": D("Unit of the stored value when cmdb normalized it.", values="`ms` (converted durations, R-AUTOCLOSE)",
              null="raw value, as the core reads it", proof="D14, R-AUTOCLOSE"),
    "ref_kind": D("Column the slot is promoted to (`lock_id`, `loot_id`, `linked_trap_id`, `page_text_id`, `gossip_menu_id`, "
                  "`auto_close_ms`) or referenced store (e.g. `spell`).",
                  null="plain value, not a reference", proof="D14, D35"),
})

tab("conditions", "Content-addressed conditions (D9): one row per distinct tuple (type, values, flags) "
    "of the 3 expansions, without `expansion_mask` (a condition is a value; the rows that reference it carry "
    "the mask). Original identifier kept when it is free (w > t > v), otherwise reassigned (`meta_id_remap`, "
    "R-COND). Types -1 / -2 (AND / OR): `value_1..4` are other conditions (`value_3`, `value_4` at 0 = unused); "
    "-3 (NOT): `value_1`. Acyclic graph (auditor).")
cols("conditions", {
    "id": D("Identifier of the condition, referenced by the `condition_id` columns of the other tables.",
            values="original identifier, or 9,000,000..9,499,999 (reassigned) / 9,500,000..9,999,999 (synthetic OR, "
                   "R-GOSSIP-OR), see `meta_id_range`", proof="D24, R-COND"),
    "condition_type": D("Type of the condition: selects the test and the meaning of `value_1..4`.",
                        values="`enum ConditionType` of the core (`Globals/Conditions.h`); -1 AND, -2 OR, -3 NOT",
                        proof="w:Globals/Conditions.h:27"),
    "value_1": D("First parameter of the test, depending on `condition_type` (entity, spell or quest identifier, value…).",
                 values="depends on the type: `ConditionEntry::Meets` (`Globals/Conditions.cpp`); for -1/-2/-3, id in `conditions`",
                 proof="w:Globals/Conditions.cpp"),
    "value_2": D("Second parameter of the test, depending on `condition_type`.", values="depends on the type (`Globals/Conditions.cpp`)",
                 proof="w:Globals/Conditions.cpp"),
    "value_3": D("Third parameter of the test, depending on `condition_type`.", values="depends on the type; 0 = unused for -1/-2",
                 proof="w:Globals/Conditions.cpp"),
    "value_4": D("Fourth parameter of the test, depending on `condition_type`.", values="depends on the type; 0 = unused for -1/-2",
                 proof="w:Globals/Conditions.cpp"),
    "flags": D("Modifiers of the test (inversion of the result, source / target swap).", values=FLAGS,
               proof="w:Globals/Conditions.h:85 (ConditionFlags)"),
    "comment": D("Original comments of the merged rows, one per line, in the order v, t, w (R-COND-COMMENT).",
                 null="no comment in the sources", proof="R-COND-COMMENT"),
})

tab("string_id", "Identity of the textual identifiers (`StringId`) that tag creatures, gameobjects and spawns "
    "for the scripts.")
col("string_id", "id", "Numeric identifier of the `StringId` (target of the `string_id_*` FKs).",
    proof="w:DBScripts/ScriptMgr.cpp:1178")
tab("string_id_version", "Name of each `StringId`, per expansion.")
cols("string_id_version", {
    "string_id": D("Described `StringId`.", proof="w:DBScripts/ScriptMgr.cpp:1178"),
    "name": D("Textual name of the `StringId`, used by the scripts to find the tagged entities.",
              proof="w:DBScripts/ScriptMgr.cpp:1178 (m_stringIdsByString)"),
})

tab("worldstate_name", "Readable name of each world state (for commands and logs).")
cols("worldstate_name", {
    "worldstate_id": D("Identifier of the world state (state variable shared with the client).",
                       proof="w:Globals/ObjectMgr.cpp:6147 (LoadWorldStateNames)"),
    "name": D("Readable name of the world state.", proof="w:Globals/ObjectMgr.cpp:6147"),
})

tab("worldstate_expression", "Identity of the world state expressions.")
col("worldstate_expression", "id", "Identifier of the expression, referenced by the conditions and the scripts.",
    proof="w:World/WorldStateExpression.cpp:389")
tab("worldstate_expression_version", "Text of each world state expression, per expansion.")
cols("worldstate_expression_version", {
    "worldstate_expression_id": D("Described expression.", proof="w:World/WorldStateExpression.cpp:389"),
    "expression": D("Encoded expression (format of the retail client's `WorldStateExpression.db2`, in hexadecimal), "
                    "evaluated by `WorldStateExpressionMgr` against the world states of the map.",
                    proof="w:World/WorldStateExpression.cpp:389-410"),
})

tab("command", "Game commands (`.command`): required security level and help, per expansion.")
cols("command", {
    "name": D("Full name of the command (sub-commands separated by spaces).", proof="w:Chat/Chat.cpp:1113"),
    "security": D("Minimum account level to use the command.", values="`AccountTypes`: 0 player, "
                  "1 moderator, 2 game master, 3 administrator, 4 console", proof="w:Chat/Chat.cpp:1113 (SetDataForCommandInTable)"),
    "help": D("Help text shown by `.help`.", null="no help in the database (help from the code, if any)",
              proof="w:Chat/Chat.cpp:1113"),
})

tab("reserved_name", "Character names forbidden at creation (empty in the 3 original databases).")
col("reserved_name", "name", "Reserved character name.", proof="w:Globals/ObjectMgr.cpp:9107")

tab("warden_scan", "Warden anti-cheat checks sent to the client. The memory addresses depend on the client "
    "build: one version per expansion, without remap.")
cols("warden_scan", {
    "id": D("Identifier of the check in the list of the expansion (counter specific to each expansion).",
            proof="w:Anticheat/module/Warden/wardenscanmgr.cpp:66"),
    "scan_type": D("Type of Warden check.", values="`ScanType` of the core (API_CHECK, FIND_CODE_BY_HASH, "
                   "FIND_DRIVER_BY_NAME, FIND_MEM_IMAGE_CODE_BY_HASH, FIND_MODULE_BY_NAME, …)", proof="w:Anticheat/module/Warden/wardenscanmgr.cpp:66"),
    "target_text": D("String targeted by the check depending on the type (name of a module, file, Lua variable, driver).",
                     null="type without a string", proof="w:Anticheat/module/Warden/wardenscanmgr.cpp:66"),
    "data_hex": D("Data of the check depending on the type (pattern, expected hash, path).", null="type without data",
                  proof="w:Anticheat/module/Warden/wardenscanmgr.cpp:66"),
    "address": D("Memory address read in the client (memory read checks).", values="32-bit address of the build "
                 "of the expansion", proof="w:Anticheat/module/Warden/wardenscanmgr.cpp:66"),
    "length": D("Number of bytes read or compared.", unit="bytes", null="type without a length", proof="w:Anticheat/module/Warden/wardenscanmgr.cpp:66"),
    "expected_result": D("Expected result (hexadecimal bytes or boolean depending on the type).", null="no expected result",
                         proof="w:Anticheat/module/Warden/wardenscanmgr.cpp:66"),
    "flags": D("Builds and platforms targeted by the check.", values=FLAGS + " (the original bit 0x4 = Windows 1.12.2 in v, "
               "Mac in t/w)", proof="registry warden_scan.flags (D31)"),
    "comment": D("Free comment.", null="none", proof="w:Anticheat/module/Warden/wardenscanmgr.cpp:66"),
})

tab("server_string", "Identity of the server strings (`mangos_string`): messages of the commands and of the system.")
col("server_string", "id", "Identifier of the string (`entry` of `mangos_string`), used by `GetMangosString`.",
    proof="w:Chat/Level3.cpp:591 (reload of mangos_string)")
tab("server_string_version", "English text of each server string, per expansion.")
cols("server_string_version", {
    "server_string_id": D("Described string.", proof="mangos_string.entry"),
    "content": D("English text, with its `printf` format markers (`%s`, `%u`…): " + TEXT_EN + ".",
                 proof="mangos_string.content_default"),
})


# =================================================================================================
# 1. Texts and dialogues
# =================================================================================================
tab("broadcast_text", "Identity of the broadcast texts (`broadcast_text`), the single store of NPC texts (D9d): "
    "Blizzard identifiers, plus the `npc_text` options without an exact match (>= 1,000,000, not Blizzard).")
col("broadcast_text", "id", "Identifier of the text.", values="Blizzard id, or 1,000,000..1,999,999 (created by cmdb, "
    "R-BTEXT-NEW, `meta_id_range`)", proof="w:Globals/ObjectMgr.cpp:8833, D9d")
tab("broadcast_text_version", "Content of a broadcast text, per expansion: male / female texts, language, chat "
    "type, emotes and sounds. A version exists in an expansion only if the source of this expansion has this text, "
    "or if an `npc_text` option of this expansion has exactly its content (R-BTEXT-EXT, R-BTEXT-NEW); its "
    "attributes are those of this expansion: a version made from an option carries the content of the option and the neutral "
    "value 0 in `chat_type`, `player_condition_id`, `emotes_id`, `flags`, `sound_id_1`, `sound_id_2`, never a value "
    "copied from another expansion (D46).")
cols("broadcast_text_version", {
    "broadcast_text_id": D("Described text.", proof="w:Globals/ObjectMgr.cpp:8833"),
    "text_male": D("Text said by a male (or neutral) speaker: " + TEXT_EN + ".", null="no male version",
                   proof="w:Globals/ObjectMgr.cpp:8833 (maleText)"),
    "text_female": D("Text said by a female speaker: " + TEXT_EN + ".", null="no female version",
                     proof="w:Globals/ObjectMgr.cpp:8833 (femaleText)"),
    "chat_type": D("Channel the text is broadcast on (say, yell, whisper, emote…).", values="`enum ChatType` of the core",
                   proof="w:Globals/ObjectMgr.cpp:8860 (bct.chatTypeId = ChatType(...))"),
    "language_id": D("Language of the text (common, orcish, universal language…).", values="`enum Language` of the core (0 universal, "
                     "1 orcish, 7 common…), id in `Languages.dbc`", proof="w:Globals/ObjectMgr.cpp:8833"),
    "player_condition_id": D("Player condition of the retail client (PlayerCondition); this is not an id in `conditions`.",
                             values=DBC.format("PlayerCondition.db2 (retail)"), proof="meaning.py (dbc broadcast_text.ConditionID)",
                             unknown="none of the 3 cores reads the column (copy of the retail client): its effect on 1.12 / "
                                     "2.4.3 / 3.3.5a is not established"),
    "emotes_id": D("Associated text emote (EmotesText) of the retail client.", values=DBC.format("EmotesText.dbc"),
                   proof="meaning.py (dbc broadcast_text.EmotesID)",
                   unknown="not read by the 3 cores (copy of the retail client): effect not established"),
    "flags": D("Flags of the text, copied from the retail client.", values=FLAGS, proof="registry broadcast_text_version.flags (client_only)",
               unknown="not read by the 3 cores: meaning of the bits for the server not established"),
    "sound_id_1": D("Sound played with the text.", values=DBC.format("SoundEntries.dbc") + "; 0 = none",
                    proof="w:Globals/ObjectMgr.cpp:8833 (soundId1, sSoundEntriesStore)"),
    "sound_id_2": D("Second sound of the text (retail client).", values=DBC.format("SoundEntries.dbc") + "; 0 = none",
                    proof="meaning.py (dbc broadcast_text.SoundEntriesID2)",
                    unknown="not read by the 3 cores (the SELECT reads only SoundEntriesID1)"),
    "emote_id_1": D("First emote played by the speaker.", values=DBC.format("Emotes.dbc") + "; 0 = none",
                    proof="w:Globals/ObjectMgr.cpp:8833 (emoteIds)"),
    "emote_id_2": D("Second emote.", values=DBC.format("Emotes.dbc") + "; 0 = none", proof="w:Globals/ObjectMgr.cpp:8833"),
    "emote_id_3": D("Third emote.", values=DBC.format("Emotes.dbc") + "; 0 = none", proof="w:Globals/ObjectMgr.cpp:8833"),
    "emote_delay_1": D("Delay before the first emote, relayed to the client (gossip menu).", unit="ms (client unit)",
                       proof="w:Globals/ObjectMgr.cpp:6326 then w:Entities/QueryHandler.cpp:419 (data << Emote._Delay)"),
    "emote_delay_2": D("Delay before the second emote.", unit="ms (client unit)", proof="w:Entities/QueryHandler.cpp:419"),
    "emote_delay_3": D("Delay before the third emote.", unit="ms (client unit)", proof="w:Entities/QueryHandler.cpp:419"),
})

tab("npc_text", "Identity of the gossip menu texts (`npc_text`): the page shown when an NPC opens a menu.")
col("npc_text", "id", "Identifier of the menu text (`text_id` of `gossip_menu`).", proof="npc_text.ID, npc_text_broadcast_text.Id")
tab("npc_text_version", "Header of an ordered list of 8 text options, versioned as a whole (D25): "
    "the options are in `npc_text_option`.")
col("npc_text_version", "npc_text_id", "Described menu text.", proof="D25")
tab("npc_text_option", "Options of a menu text: each slot points to a `broadcast_text` (D9d); the client "
    "picks one at random according to the probabilities.")
cols("npc_text_option", {
    "npc_text_id": D("Parent menu text (with `expansion_mask`, FK to `npc_text_version`).", proof="D25"),
    "slot": D("Rank of the option, sent in order to the client.", values="0..7", proof="w:Entities/QueryHandler.cpp:403"),
    "broadcast_text_id": D("Text of the option. Option of an original `npc_text` (inline texts): exact match "
                           "(texts, language, emotes, delays) chosen as follows (D46, D53): among the identical texts, the "
                           "best translated (the most languages, then the most translated fields for these English texts; a "
                           "female translation counts only if the English has a female text), then the smallest id: 1. "
                           "in the source of the same expansion (R-BTEXT); 2. otherwise among the Blizzard ids of another "
                           "expansion absent from this source and not targeted by an orphan option of the expansion "
                           "(R-BTEXT-EXT); 3. otherwise the "
                           "synthetic text of this content, range of `meta_id_range` (R-BTEXT-NEW). Option of "
                           "`npc_text_broadcast_text`: the original id, kept even if the text is missing from the expansion "
                           "(R-ORPHAN-KEPT: the core then shows the option empty, as with the source).",
                           values="id in `broadcast_text`; a target without a version in the expansion = option shown empty",
                           proof="D9d, D46; v:Globals/ObjectMgr.cpp:5680 (text not found → empty option)"),
    "probability": D("Draw weight of the option, sent to the client.", values=F32,
                     proof="w:Entities/QueryHandler.cpp:403 (data << gossip->Options[i].Probability)"),
})

tab("gossip_menu", "Identity of the gossip menus (target of NPCs, gameobjects and options).")
col("gossip_menu", "id", "Identifier of the menu.", proof="gossip_menu.entry")
tab("gossip_menu_text", "Possible texts of a menu, an ordered list: the core tries them by check_order and shows the "
    "first whose condition is met or empty.")
cols("gossip_menu_text", {
    "gossip_menu_id": D("Menu.", proof="gossip_menu.entry"),
    "npc_text_id": D("Menu text shown.", proof="gossip_menu.text_id"),
    "condition_id": D("Display condition of this text.", null=COND_NULL, proof="gossip_menu.condition_id (R-COND)"),
    "check_order": D("Place of the text in the list of its menu: the texts are tried from 1 up, the first whose "
                     "condition is met or empty is shown; unique per menu and expansion. The legacy order: the greatest "
                     "condition_id met, else the last unconditional row loaded (primary key order).", values=">= 1",
                     proof="gossip_menu.condition_id order (R-GOSSIP-ORDER; Player::GetGossipTextId pinned)"),
})

tab("gossip_menu_option", "Options (clickable lines) of a gossip menu.")
cols("gossip_menu_option", {
    "gossip_menu_id": D("Menu that contains the option.", proof="gossip_menu_option.menu_id"),
    "option_index": D("Number of the option in the menu (sent back by the client on click).", values=">= 0",
                      proof="gossip_menu_option.id"),
    "option_icon": D("Icon shown before the option.", values="`enum GossipOptionIcon` of the core (< GOSSIP_ICON_MAX, otherwise "
                     "replaced by GOSSIP_ICON_CHAT)", proof="w:Globals/ObjectMgr.cpp:10551"),
    "option_text": D("Text of the option: " + TEXT_EN + ".", null="no text in the database (text of the broadcast_text)",
                     proof="gossip_menu_option.option_text"),
    "option_broadcast_text_id": D("Broadcast text that provides the text of the option (and its translations).",
                                  null="none: `option_text` alone", proof="gossip_menu_option.option_broadcast_text"),
    "option_type": D("Action of the option (vendor, trainer, banker, plain dialogue…).",
                     values="`enum Gossip_Option` of the core (GOSSIP_OPTION_*)", proof="gossip_menu_option.option_id"),
    "required_npc_flags": D("NPC role required to show the option (the option appears only if the NPC carries these flags).",
                            values=FLAGS + " (bits of `creature_template.npc_flags`)", proof="registry gossip_menu_option.required_npc_flags"),
    "action_menu_id": D("Menu opened by the option.", null="no menu: the option does not change the menu (see "
                        "`action_closes_gossip`)", proof="gossip_menu_option.action_menu_id (R-SIGN, R-NULL0)"),
    "action_closes_gossip": D("1 if the option closes the gossip window (original value `action_menu_id = -1`).",
                              values="0, 1", proof="R-SIGN (gossip action_menu_id -1 = close the gossip)"),
    "action_poi_id": D("Point of interest marked on the player's map by the option.", null=NO_REF,
                       proof="w:Globals/ObjectMgr.cpp:10584"),
    "box_coded": D("1 if the option asks for a text input (code) before acting.", values="0, 1",
                   proof="gossip_menu_option.box_coded"),
    "box_money": D("Amount asked in the confirmation box.", unit=COPPER, values=">= 0",
                   proof="w:Globals/ObjectMgr.cpp:10529"),
    "box_text": D("Text of the confirmation box: " + TEXT_EN + ".", null="no confirmation box",
                  proof="gossip_menu_option.box_text"),
    "box_broadcast_text_id": D("Broadcast text of the confirmation box.", null="none", proof="gossip_menu_option.box_broadcast_text"),
    "condition_id": D("Display condition of the option.", null=COND_NULL, proof="gossip_menu_option.condition_id (R-COND)"),
})

tab("page_text", "Identity of the text pages (books, plaques, letters).")
col("page_text", "id", "Identifier of the page.", proof="page_text.entry")
tab("page_text_version", "Content of a text page, per expansion, and link to the next page.")
cols("page_text_version", {
    "page_text_id": D("Described page.", proof="page_text.entry"),
    "text": D("Text of the page: " + TEXT_EN + ".", proof="page_text.text"),
    "next_page_id": D("Next page.", null="last page", proof="page_text.next_page (sPageTextStore)"),
})

tab("point_of_interest", "Identity of the points of interest (markers placed on the map by a gossip option).")
col("point_of_interest", "id", "Identifier of the point of interest.", proof="points_of_interest.entry")
tab("point_of_interest_version", "Position and look of a point of interest, per expansion.")
cols("point_of_interest_version", {
    "point_of_interest_id": D("Described point.", proof="points_of_interest.entry"),
    "pos_x": D("X coordinate of the marker on the player's map.", unit="yards", values=F32, proof="points_of_interest.x"),
    "pos_y": D("Y coordinate of the marker.", unit="yards", values=F32, proof="points_of_interest.y"),
    "icon": D("Icon of the marker, in the 3.3.5a enumeration (a single unit, D36).", values="`enum Poi_Icon` of the 3.3.5a core "
              "(0 = ICON_POI_BLANK); the 1.12 / 2.4.3 core applies the inverse of R-POI-ICON (k → k − 1 for 1..15, 0 → 15)",
              proof="D36, R-POI-ICON"),
    "flags": D("Flags of the marker, relayed to the client.", values=FLAGS, proof="registry point_of_interest_version.flags (client_only)"),
    "importance": D("Importance of the marker, relayed to the client (original `data` field).", proof="points_of_interest.data",
                    unknown="value relayed to the client without a server read: exact meaning on the client side not established"),
    "icon_name": D("Label of the marker shown on hover: " + TEXT_EN + ".", proof="points_of_interest.icon_name"),
})

for _t, _k, _src in (("creature_quest_greeting", "creature_id", "Type 0, creature"),
                     ("gameobject_quest_greeting", "gameobject_id", "Type 1, gameobject")):
    tab(_t, f"Greeting of a quest giver ({_src}) shown above its quest list, per expansion "
        "(`questgiver_greeting` split, D17).")
    cols(_t, {
        _k: D("Quest giver.", proof="questgiver_greeting.Entry"),
        "text": D("Greeting: " + TEXT_EN + ".", proof="questgiver_greeting.Text"),
        "emote_id": D("Emote played by the quest giver on opening.", values=DBC.format("Emotes.dbc") + "; 0 = none",
                      proof="questgiver_greeting.EmoteId (sEmotesStore)"),
        "emote_delay_ms": D("Delay before the emote, relayed to the client.", unit="ms (client unit)",
                            proof="w:Entities/GossipDef.cpp:311 (data << uint32(eEmote._Delay))"),
    })
del _t, _k, _src
tab("trainer_greeting", "Greeting of a trainer (at the top of its spell list), per expansion.")
cols("trainer_greeting", {
    "creature_id": D("Trainer.", proof="trainer_greeting.Entry"),
    "text": D("Greeting: " + TEXT_EN + ".", proof="trainer_greeting.Text"),
})


# =================================================================================================
# 2. Creatures: templates, CLS, equipment, satellites
# =================================================================================================
CT = "w:Entities/Creature.h:95-185 (struct CreatureInfo)"
CLSU = ("Multiplier of the matching CLS statistic (`creature_classlevelstats`): >= 0, the CLS value of the level "
        "and class is used; > 0, it is multiplied by this factor; < 0, the CLS statistic is not applied")
CLSP = "w:Entities/Creature.cpp:1388-1440 (cCLS, `if (cinfo->XxxMultiplier >= 0)`)"
tab("creature_template", "Creature templates (NPCs, monsters, pets, vehicles), 1-1 merge of `creature_template` and "
    "`creature_template_addon` (R-ADDON0). Pattern A (D19): one canonical record per `entry`, values of the most "
    "recent expansion that has it; the other expansions in `creature_template_override`.")
cols("creature_template", {
    "entry": D("Identifier of the creature template (entry).", proof=CT),
    "name": D("Displayed name: " + TEXT_EN + ".", proof=CT),
    "subname": D("Subtitle shown under the name (e.g. \"Blacksmithing Trainer\"): " + TEXT_EN + ".", null="no subtitle",
                 proof=CT + "; R-EMPTY"),
    "icon_name": D("Name of the cursor shown on hover (e.g. `Speak`, `Repair`), relayed to the client.", null="default cursor",
                   values="cursor names of the client", proof="t/w: SubName/IconName sent in SMSG_CREATURE_QUERY_RESPONSE; R-EMPTY"),
    "min_level": D("Minimum level; the level of a spawn is drawn between `min_level` and `max_level`.", values="1..255",
                   proof=CT),
    "max_level": D("Maximum level.", values=">= min_level", proof=CT),
    "faction": D("Faction of the creature (hostility, reputation).", values=DBC.format("FactionTemplate.dbc"),
                 proof="sFactionTemplateStore (loader of each core)"),
    "scale": D("Scale of the 3D model.", values=F32 + "; <= 0 = scale of CreatureDisplayInfo.dbc (or 1)",
               proof="w:Globals/ObjectMgr.cpp:745-751; w:Entities/Creature.cpp:354"),
    "family": D("Beast family (hunter pets, demons…).", values="`enum CreatureFamily` of the core; "
                + DBC.format("CreatureFamily.dbc") + "; 0 = none", proof="sCreatureFamilyStore"),
    "creature_type": D("Creature type (beast, dragonkin, demon, elemental, giant, undead, humanoid, critter, "
                       "mechanical…).", values="`enum CreatureType` of the core; " + DBC.format("CreatureType.dbc"),
                       proof="sCreatureTypeStore"),
    "inhabit_flags": D("Environments where the creature can move (ground, water, air).", values=FLAGS,
                       proof="registry creature_template.inhabit_flags (INHABIT_*)"),
    "regen_flags": D("What the creature regenerates (health, power, power in combat).", values=FLAGS,
                     proof="registry creature_template.regen_flags (REGEN_FLAG_*)"),
    "racial_leader": D("1 if the creature is a racial leader (counts for leader achievements / honor), relayed to the client.",
                       values="0, 1", proof="w:Entities/QueryHandler.cpp:222"),
    "npc_flags": D("NPC roles (vendor, trainer, quest giver, banker…).", values=FLAGS,
                   proof="registry creature_template.npc_flags (UNIT_NPC_FLAG_*)"),
    "unit_flags": D("Unit flags (not attackable, pacified, immune to NPCs / players…). The PvP bit 0x1000 of the 1.12 / "
                    "2.4.3 cores is in `pvp_flags` (D31 Q2).", values=FLAGS, proof="registry creature_template.unit_flags (UNIT_FLAG_*)"),
    "unit_flags_2": D("Second unit flags (3.3.5a only; inert in v/t, D31 Q1).", values=FLAGS,
                      proof="registry creature_template.unit_flags_2"),
    "dynamic_flags": D("Dynamic flags sent to the client (trackable, apparently dead, lootable…).", values=FLAGS,
                       proof="registry creature_template.dynamic_flags"),
    "creature_flags": D("Server flags of the creature (`ExtraFlags`, plus `Civilian` of 1.12): active, aggro zone, "
                        "civilian, forced dual wield…", values=FLAGS, proof="registry creature_template.creature_flags (CREATURE_EXTRA_FLAG_*)"),
    "creature_type_flags": D("Type flags relayed to the client (skinnable by a herbalist, showable…).", values=FLAGS,
                             proof="registry creature_template.creature_type_flags (CreatureTypeFlags)"),
    "static_flags_1": D("First word of the static flags (retail model of the \"static flags\").", values=FLAGS,
                        proof="registry creature_template.static_flags_1"),
    "static_flags_2": D("Second word of the static flags.", values=FLAGS, proof="registry creature_template.static_flags_2"),
    "static_flags_3": D("Third word of the static flags.", values=FLAGS, proof="registry creature_template.static_flags_3"),
    "static_flags_4": D("Fourth word of the static flags.", values=FLAGS, proof="registry creature_template.static_flags_4"),
    "immunity_flags": D("Server immunities to area and chain effects (restored by D39).", values=FLAGS,
                        proof="registry creature_template.immunity_flags; D39"),
    "speed_walk": D("Walk speed multiplier (1 = base speed).", values=F32, proof=CT),
    "speed_run": D("Run speed multiplier (1 = base speed).", values=F32, proof=CT),
    "hover_height": D("Hover height (3.3.5a, `UNIT_FIELD_HOVERHEIGHT`).", unit="yards", values=F32,
                      proof="w:Entities/Creature.cpp:356"),
    "detection_range": D("Detection radius (line-of-sight aggro).", unit="yards", values=F32,
                         proof="w:Entities/Creature.cpp:485 (SetDetectionRange)"),
    "call_for_help_range": D("Call-for-help radius; 0 = default radius of the configuration.", unit="yards", values=F32,
                             proof="w:Entities/Creature.cpp:2391"),
    "pursuit_ms": D("Pursuit duration without being hit before evading (leash timer).", unit="ms",
                    proof="w:Combat/CombatManager.cpp:35 and :200 (m_combatTimer = GetPursuit())"),
    "leash_range": D("Maximum distance from the point where combat started before evading; 0 = no distance leash.",
                     unit="yards", values=F32, proof="w:Combat/CombatManager.cpp:139-144 (GetDistance2d > Leash)"),
    "unit_class": D("Class of the unit (sets the power and the CLS row).", values="`enum Classes`: 1 warrior, "
                    "2 paladin, 4 rogue, 8 mage (the only creature classes)", proof=CT + " (\"only 4 classes are known for creatures\")"),
    "creature_rank": D("Rank: normal, elite, rare elite, boss, rare.", values="`enum CreatureEliteType`: 0 normal, 1 elite, "
                       "2 rare elite, 3 boss, 4 rare", proof=CT + "; w:Entities/Creature.cpp:495-511"),
    "expansion": D("Expansion of the CLS statistics of the creature: selects the `*_exp0..2` columns of "
                   "`creature_classlevelstats`.", values="0 classic, 1 TBC, 2 WotLK; -1 = no CLS statistics "
                   "(marker of the cores: pre-CLS fallback; 4 t creatures, stats kept in `creature_cls_override`, D44)", proof="w:Globals/ObjectMgr.cpp:645-667; w:Entities/Creature.cpp:1388"),
    "health_multiplier": D("Health multiplier. " + CLSU + ".", values=F32, proof=CLSP),
    "power_multiplier": D("Mana multiplier. " + CLSU + ".", values=F32, proof=CLSP),
    "damage_multiplier": D("Damage multiplier. " + CLSU + ".", values=F32, proof=CLSP),
    "damage_variance": D("Spread of the damage around the base value: min = base × (1 − v/2), max = base × (1 + v/2).",
                         values=F32, proof="w:Entities/Creature.cpp:1412-1414"),
    "armor_multiplier": D("Armor multiplier. " + CLSU + ".", values=F32, proof=CLSP),
    "experience_multiplier": D("Multiplier of the experience given on death.", values=F32, proof=CT),
    "strength_multiplier": D("Strength multiplier. " + CLSU + ".", values=F32, proof=CLSP),
    "agility_multiplier": D("Agility multiplier. " + CLSU + ".", values=F32, proof=CLSP),
    "stamina_multiplier": D("Stamina multiplier. " + CLSU + ".", values=F32, proof=CLSP),
    "intellect_multiplier": D("Intellect multiplier. " + CLSU + ".", values=F32, proof=CLSP),
    "spirit_multiplier": D("Spirit multiplier. " + CLSU + ".", values=F32, proof=CLSP),
    "melee_attack_time_ms": D("Interval between two melee attacks.", unit="ms", proof=CT + "; w:Entities/Creature.cpp:1418 (/ 1000.0f)"),
    "ranged_attack_time_ms": D("Interval between two ranged attacks.", unit="ms", proof=CT),
    "damage_school": D("School of the melee damage.", values="`enum SpellSchools`: 0 physical, 1 holy, 2 fire, 3 nature, "
                       "4 frost, 5 shadow, 6 arcane", proof="casts=SpellSchools (loader of each core)"),
    "min_loot_gold": D("Minimum money of the loot.", unit=COPPER, proof="w:Loot/LootMgr.cpp:1901 (GenerateMoneyLoot)"),
    "max_loot_gold": D("Maximum money of the loot.", unit=COPPER, proof="w:Loot/LootMgr.cpp:1901"),
    "loot_id": D("Loot table of the corpse: `loot_item` / `loot_reference_link` with `loot_type = 'creature'` and this `loot_id`.",
                 null="no item loot", proof=CT + "; R-NULL0"),
    "pickpocket_loot_id": D("Loot table of pickpocketing (`loot_type = 'pickpocketing'`).", null="cannot be pickpocketed",
                            proof=CT + "; R-NULL0"),
    "skinning_loot_id": D("Loot table of skinning (`loot_type = 'skinning'`).", null="cannot be skinned",
                          proof="w:Spells/SpellAuras.cpp:1539-1542; R-NULL0"),
    "kill_credit_1": D("Creature credited (quest objective) when this one is killed.", null=NO_REF, proof=CT + " (KillCredit[0])"),
    "kill_credit_2": D("Second creature credited on death.", null=NO_REF, proof=CT + " (KillCredit[1])"),
    "mechanic_immune_mask": D("Spell mechanics the creature is immune to. **Semantic** representation (one bit "
                              "= one meaning in every expansion), whereas `spell.mechanic` / `spell_effect.mechanic` "
                              "keep the id of the `enum Mechanics` of each expansion: to compare the two, convert the id "
                              "through `meta_flag_legacy` of this mask (`legacy_kind`, `legacy_bit` = id − 1 of the expansion), not "
                              "through `1 << (id − 1)` (F7 of the V2 review).", values=FLAGS + "; bit = id of "
                              "SpellMechanic − 1 (D31 Q6)", proof="registry creature_template.mechanic_immune_mask"),
    "school_immune_mask": D("Magic schools the creature is immune to.", values=FLAGS + "; bit = school id",
                            proof="registry creature_template.school_immune_mask"),
    "pet_spell_data_id": D("Default spells when the creature becomes a pet or is controlled.",
                           values=DBC.format("CreatureSpellData.dbc") + "; 0 = none", proof="w:Spells/SpellMgr.cpp:2207-2215"),
    "trainer_type": D("Trainer type.", values="`TrainerType`: 0 class, 1 mounts, 2 professions, 3 pets",
                      proof="enums TRAINER_TYPE_* (loader of each core)"),
    "trainer_spell_id": D("Spell the player must know to use this trainer (profession trainers).",
                          null="no prerequisite", proof=CT + " (TrainerSpell); R-NULL0"),
    "trainer_class": D("Class served by a class or pet trainer.", values="`enum Classes`; 0 = none",
                       proof="enum CLASS_* (loader)"),
    "trainer_race": D("Race served by a mount trainer.", values="`enum Races`; 0 = none", proof=CT),
    "gossip_menu_id": D("Gossip menu opened by the creature.", null="no menu", proof=CT + "; R-NULL0"),
    "interaction_pause_ms": D("Duration of the movement pause when a player interacts with the creature.", unit="ms",
                              values="-1 = value of the configuration (`InteractionPauseTimer`, 180,000 by default)",
                              proof="w:Entities/Creature.cpp:516-519; w:World/World.cpp:816"),
    "corpse_decay_sec": D("Time the corpse stays.", unit="s", values="0 = value of the configuration according to the rank "
                          "(1 h for an encounter boss)", proof="w:Entities/Creature.cpp:486-511"),
    "string_id_1": D("First `StringId` of the creature (tag for the scripts).", null=NO_REF, proof=CT + " (StringID1)"),
    "string_id_2": D("Second `StringId`.", null=NO_REF, proof=CT + " (StringID2)"),
    "equipment_id": D("Visible equipment (weapons) of the creature.", null="no equipment",
                      proof=CT + " (EquipmentTemplateId, GetEquipmentInfo); R-EQUIP, R-EQRAW"),
    "movement_info_id": D("Movement information of the 3.3.5a client (only `SmoothFacingChaseRate` is read by the client), "
                          "relayed in SMSG_CREATURE_QUERY_RESPONSE.", values=DBC.format("CreatureMovementInfo.dbc") + "; 0 = none",
                          proof="D15"),
    "vehicle_id": D("Vehicle (seats, control) of the creature (3.3.5a).", values=DBC.format("Vehicle.dbc") + "; 0 = not a vehicle",
                    proof="sVehicleStore (w loader)"),
    "mount_display_id": D("Mount model shown under the creature.", values=DBC.format("CreatureDisplayInfo.dbc") +
                          "; 0 = none", proof="creature_template_addon.mount (sCreatureDisplayInfoStore); R-ADDON0"),
    "stand_state": D("Resting posture (standing, sitting, lying, kneeling…).", values="`enum UnitStandStateType` of the core",
                     proof="creature_template_addon.stand_state; R-ADDON0"),
    "sheath_state": D("Weapons sheathed, in hand or ranged.", values="`enum SheathState`: 0 sheathed, 1 melee, 2 ranged",
                      proof="creature_template_addon.sheath_state; R-ADDON0"),
    "emote_id": D("Emote played in a loop.", values=DBC.format("Emotes.dbc") + "; 0 = none",
                  proof="creature_template_addon.emote (sEmotesStore); R-ADDON0"),
    "move_flags": D("Movement flags of the template: only levitation remains (SPLINEFLAG_FLYING in 3.3.5a), the other original "
                    "bits have no effect (R-FLAG-NOOP, D31 Q3).", values=FLAGS, proof="registry creature_template.move_flags"),
    "pvp_flags": D("PvP state (the single PvP flag: UnitFlags 0x1000 in v/t, pvp_flags 0x1 in w) and other bits of "
                   "UNIT_FIELD_BYTES_2; exact per expansion (D31 Q1, Q2).", values=FLAGS, proof="registry creature_template.pvp_flags"),
    "has_addon": D("1 = the template has a `creature_template_addon` row in the source of the expansion: the core writes its "
                   "sheath state (even 0 = sheathed) and a difficulty entry without its own addon does not inherit the one of "
                   "the normal entry; 0 = no row (addon columns at zero, sheath state left drawn, inheritance possible).",
                   values="0, 1", proof="v:Entities/Creature.cpp:2382-2396, t:Entities/Creature.cpp:2438-2467, "
                   "w:Entities/Creature.cpp:2527-2556; R-ADDON0 (D34)"),
})

tab("creature_model", "Possible 3D models of a creature (up to 4), with their draw weight; a row only "
    "for a slot whose (model, weight) is not (0, 0).")
cols("creature_model", {
    "creature_id": D("Creature.", proof=CT),
    "slot": D("Rank of the model (original DisplayId1..4).", values="1..4", proof="CHECK of the model; R-EMPTYSLOT"),
    "display_id": D("3D model.", values=DBC.format("CreatureDisplayInfo.dbc"), proof="sCreatureDisplayInfoStore"),
    "probability": D("Draw weight of the model: the core draws a number within the sum of the weights of the slots.",
                     values="integer >= 0 (read as uint32), stored as a floating-point number; relative weights", proof="w:Entities/Creature.cpp:727-740"),
})
tab("creature_difficulty", "Difficulty variants of a creature (heroic, 10/25 raids): the creature to spawn "
    "instead according to the difficulty of the map.")
cols("creature_difficulty", {
    "creature_id": D("Base creature (normal difficulty).", proof=CT),
    "difficulty": D("Map difficulty of the variant.", values="1..3: `HeroicEntry` (t) = 1; `DifficultyEntry1..3` (w) = "
                    "difficulty 1..3 (dungeon: 1 heroic; raid: 1 = 25 players, 2 = 10 heroic, 3 = 25 heroic)",
                    proof="w:Entities/Creature.h:96 (DifficultyEntry[MAX_DIFFICULTY - 1])"),
    "difficulty_entry": D("Creature used for this difficulty.", proof="t:HeroicEntry, w:DifficultyEntry[]"),
})
tab("creature_resistance", "Magic resistances of a creature, one row per non-zero school.")
cols("creature_resistance", {
    "creature_id": D("Creature.", proof=CT),
    "school": D("Magic school.", values="1 holy, 2 fire, 3 nature, 4 frost, 5 shadow, 6 arcane (`SpellSchools`)",
                proof="CHECK of the model; Resistance{Holy..Arcane}"),
    "resistance": D("Resistance value (negative allowed).", proof=CT + " (int32 Resistance*)"),
})
tab("creature_quest_item", "Quest items a creature can have in its loot (3.3.5a, `QuestItem1..6`, relayed to the "
    "client).")
cols("creature_quest_item", {
    "creature_id": D("Creature.", proof=CT),
    "slot": D("Rank of the item.", values="1..6", proof="CHECK of the model"),
    "item_id": D("Quest item.", proof=CT + " (QuestItems[6])"),
})
tab("creature_template_aura", "Permanent auras of a creature template (`auras` list of `creature_template_addon`).")
cols("creature_template_aura", {
    "creature_id": D("Creature.", proof="creature_template_addon.entry"),
    "spell_id": D("Spell applied as an aura at spawn.", proof="creature_template_addon.auras"),
})
tab("creature_immunity", "Immunity sets of a creature: the creature activates a set (`set_id`) and receives all "
    "its immunities.")
cols("creature_immunity", {
    "creature_id": D("Creature.", proof="w:Globals/ObjectMgr.cpp:1206"),
    "set_id": D("Number of the immunity set (chosen by the creature or a script).", proof="w:Entities/Creature.cpp:2711-2731"),
    "immunity_type": D("Kind of immunity.", values="`enum SpellImmunity` (< MAX_SPELL_IMMUNITY): 0 effect, 1 aura type, "
                       "2 school (every spell), 3 damage of a school, 4 dispel type, 5 mechanic", proof="w:Globals/ObjectMgr.cpp:1221"),
    "immunity_value": D("Immune value, depending on `immunity_type` (effect id, aura id, school mask, mechanic, spell id…).",
                        proof="w:Globals/ObjectMgr.cpp:1226"),
})
tab("creature_action_spell", "Action bars of a creature (D16): spells of the bar when it is possessed, controlled "
    "or driven (`template` = `creature_template_spells`, `charmed` = `CharmedSpellList` list). No AI.")
cols("creature_action_spell", {
    "creature_id": D("Creature.", proof="creature_template_spells.entry, creature_template.CharmedSpellList"),
    "bar_kind": D("Origin of the bar.", values="`template` (creature_template_spells), `charmed` (CharmedSpellList)",
                  proof="D16"),
    "set_id": D("Spell set (`setId` of creature_template_spells); 0 for `charmed`.", proof="creature_template_spells.setId"),
    "slot": D("Position in the bar.", values="0..9 (`spell1..10`) or `Position` of the list", proof="creature_spell_list.Position"),
    "action_type": D("Kind of button.", values="`spell`; `attack` = hard-coded id 2 (melee attack, no spell 2 "
                     "in the Spell.dbc files) (R-ACTION-ATTACK)", proof="R-ACTION-ATTACK"),
    "spell_id": D("Spell of the button.", null="`attack` button (R-ACTION-ATTACK)", proof="sSpellTemplate (loader)"),
})
tab("creature_onkill_reputation", "Reputation gained by killing a creature (two possible factions).")
_rep = {
    "creature_id": D("Killed creature.", proof="creature_onkill_reputation.creature_id"),
    "team_dependent": D("1: the first faction applies only to the Alliance, the second to the Horde.", values="0, 1",
                        proof="w:Entities/Player.cpp:7444, :7462"),
}
for _i in (1, 2):
    _rep.update({
        f"faction_id_{_i}": D(f"Faction {_i} that gains (or loses) reputation.", values=DBC.format("Faction.dbc"),
                              null="no faction", proof="sFactionStore; R-NULL0"),
        f"max_standing_{_i}": D(f"Reputation rank beyond which gain {_i} no longer applies.",
                                values="`enum ReputationRank`: 0 hated … 7 exalted", proof="creature_onkill_reputation.MaxStanding"),
        f"is_team_award_{_i}": D(f"1: the parent faction (`Faction.team`) of faction {_i} also receives half of the gain.",
                                 values="0, 1 (original 127 → 1, R-BOOL)", proof="w:Entities/Player.cpp:7453-7458; R-BOOL (GetBool)"),
        f"value_{_i}": D(f"Reputation points of gain {_i} (negative = loss).", unit="reputation points",
                         proof="creature_onkill_reputation.RewOnKillRepValue"),
    })
cols("creature_onkill_reputation", _rep)
tab("creature_classlevelstats", "Base statistics of the creatures per class and level (CLS): the creature record "
    "multiplies them (`*_multiplier`). Columns `*_exp0..2` selected by `creature_template.expansion`.")
_cls = {
    "unit_class": D("Class of the creature.", values="1, 2, 4, 8 (`enum Classes`)", proof="creature_template_classlevelstats.Class"),
    "level": D("Level.", values="1..83", proof="creature_template_classlevelstats.Level"),
    "base_mana": D("Base mana.", proof="BaseMana"),
    "base_melee_ap": D("Base melee attack power.", values=F32, proof="BaseMeleeAttackPower; " + CLSP),
    "base_ranged_ap": D("Base ranged attack power.", values=F32, proof="BaseRangedAttackPower; " + CLSP),
    "base_armor": D("Base armor.", proof="BaseArmor"),
    "strength": D("Base strength.", proof="Strength"), "agility": D("Base agility.", proof="Agility"),
    "stamina": D("Base stamina.", proof="Stamina"), "intellect": D("Base intellect.", proof="Intellect"),
    "spirit": D("Base spirit.", proof="Spirit"),
}
for _i, _n in ((0, "classic"), (1, "TBC"), (2, "WotLK")):
    _cls[f"base_health_exp{_i}"] = D(f"Base health for a creature of expansion {_i} ({_n}).", proof="w:Globals/ObjectMgr.cpp:928")
    _cls[f"base_damage_exp{_i}"] = D(f"Base damage for a creature of expansion {_i} ({_n}).", values=F32,
                                     proof="w:Globals/ObjectMgr.cpp:928; " + CLSP)
cols("creature_classlevelstats", _cls)
ARCH = "archive, not read by the cores, D42"
ARCHP = ("v:Entities/Creature.cpp:1388-1427; t:Entities/Creature.cpp:1416-1455; w:Entities/Creature.cpp:1446-1485 "
         "(fallback of Creature::SelectLevel)")
tab("legacy_creature_stats", "Pre-CLS statistics removed from `creature_template` by D41 (" + ARCH + "): "
    "the 11 fixed columns (health, mana, armor, damage, attack power) and the `*OLD` ones, exact values of each "
    "expansion (identical rows merged), original names in `snake_case`. Reference of `tools/cls_check.py`; the "
    "\"fixed stats\" capability is provided by `creature_cls_override`. The `legacy_` prefix is reserved for archives: "
    "no FK enters them, no core reads them (capability check, full_cls section).")
_lg = {
    "creature_id": D("Archived creature template.", proof="creature_template.Entry"),
    "min_level_health": D("Health at the minimum level in the old format (fallback: `min(Min, Max) + rellevel × spread`).",
                          values="0..4,294,967,295 (MySQL `int unsigned`)", proof=ARCHP + "; " + ARCH),
    "max_level_health": D("Health at the maximum level in the old format.", values="0..4,294,967,295 (MySQL `int unsigned`)",
                          proof=ARCHP + "; " + ARCH),
    "min_level_mana": D("Mana at the minimum level in the old format.", values="0..4,294,967,295 (MySQL `int unsigned`)",
                        proof=ARCHP + "; " + ARCH),
    "max_level_mana": D("Mana at the maximum level in the old format.", values="0..4,294,967,295 (MySQL `int unsigned`)",
                        proof=ARCHP + "; " + ARCH),
    "min_melee_dmg": D("Fixed minimum melee damage (the fallback multiplies it by `DamageMultiplier`).", values=F32 + " (MySQL `float`)",
                       proof=ARCHP + "; " + ARCH),
    "max_melee_dmg": D("Fixed maximum melee damage.", values=F32 + " (MySQL `float`)", proof=ARCHP + "; " + ARCH),
    "min_ranged_dmg": D("Fixed minimum ranged damage.", values=F32 + " (MySQL `float`)", proof=ARCHP + "; " + ARCH),
    "max_ranged_dmg": D("Fixed maximum ranged damage.", values=F32 + " (MySQL `float`)", proof=ARCHP + "; " + ARCH),
    "armor": D("Fixed armor (the fallback adds 2 × agility to it, `Creature::UpdateArmor`).",
               values="0..16,777,215 in v/t (MySQL `mediumint unsigned`), 0..4,294,967,295 in w (`int unsigned`)",
               proof=ARCHP + "; " + ARCH),
    "melee_attack_power": D("Fixed melee attack power (`m_baseAP` of the fallback).", values="0..4,294,967,295 (MySQL `int unsigned`)",
                            proof=ARCHP + "; " + ARCH),
    "ranged_attack_power": D("Fixed ranged attack power (`m_baseRAP` of the fallback).", values="0..65,535 (MySQL `smallint unsigned`)",
                             proof=ARCHP + "; " + ARCH),
    "damage_multiplier_old": D("Damage multiplier from before the 2026 CLS rework (with `BaseDamageExp*OLD`, not kept). "
                               "The cores of the snapshot read it without effect (variables `damageMultiOLD`, `oldMainMinDmg` never "
                               "used).", values=F32 + " (MySQL `float`)",
                               proof="t:Entities/Creature.cpp:1355, 1393-1396 (commented-out printf); " + ARCH),
    "damage_variance_old": D("Damage variance from before the 2026 CLS rework; read without effect like `damage_multiplier_old`.",
                             values=F32 + " (MySQL `float`)", proof="t:Entities/Creature.cpp:1393-1394; " + ARCH),
}
cols("legacy_creature_stats", _lg)
tab("legacy_classlevelstats", "Base damage of the CLS table from before the 2026 rework (`BaseDamageExp*OLD`, removed by D7; "
    "archive, not read by the cores, D45), exact values of each expansion. With `legacy_creature_stats.damage_multiplier_old` "
    "/ `damage_variance_old`, `creature_template.melee_attack_time_ms` and `creature_classlevelstats.base_melee_ap`, it "
    "gives back the old damage formula (`oldMainMinDmg`, computed without effect by the cores of the snapshot).")
_OLDP = "t:Entities/Creature.cpp:1393-1394 (oldMainMinDmg / oldMainMaxDmg, never used); archive, not read by the cores, D45"
cols("legacy_classlevelstats", {
    "unit_class": D("Class of the creature.", values="1, 2, 4, 8 (`enum Classes`)", proof="creature_template_classlevelstats.Class"),
    "level": D("Level.", values="1..83", proof="creature_template_classlevelstats.Level"),
    "base_damage_exp0_old": D("Old base damage, creature of expansion 0 (classic).", values=F32 + " (MySQL `float`)",
                              proof=_OLDP),
    "base_damage_exp1_old": D("Old base damage, creature of expansion 1 (TBC); 0 in v (column absent from the source).",
                              values=F32 + " (MySQL `float`)", proof=_OLDP),
    "base_damage_exp2_old": D("Old base damage, creature of expansion 2 (WotLK); 0 in v / t (column absent from the source).",
                              values=F32 + " (MySQL `float`)", proof=_OLDP),
})
OVP = "D42; semantics and projection: tools/cls.py (reference, project), verification: tools/cls_check.py"
OVN = "value computed by CLS (no correction)"
tab("creature_cls_override", "Explicit corrections of the CLS result of a creature, per expansion (D42): final values "
    "without auras (at configuration rate 1); each non-NULL column replaces that field, the others stay computed by CLS. "
    "At the start, only the creatures whose source selects the pre-CLS fallback (tbc-db `Expansion = -1`) keep the "
    "final values of that fallback there (R-CLS-FALLBACK-KEPT, D44); corrections come after verification "
    "(`tools/cls_check.py`). A creature that reaches the fallback must have a row there covering its groups (capability "
    "check, full_cls section). Provides the \"fixed stats\" capability of the "
    "old databases (D34): towards an old core, the override is projected onto its fallback (negative multiplier + fixed "
    "columns), the non-overridden fields of a switched group receiving their CLS value there (`tools/cls.py`, `project`).")
_ov = {
    "creature_id": D("Corrected creature.", proof="D42"),
    "health_min": D("Maximum health at level `min_level`; between the two ends, interpolation of the old format "
                    "(`min + uint32(rellevel × spread)`, ends sorted).", unit="health points", values=">= 0", null=OVN, proof=OVP),
    "health_max": D("Maximum health at level `max_level`.", unit="health points", values=">= 0", null=OVN, proof=OVP),
    "mana_min": D("Maximum mana at level `min_level` (interpolation like health). In w, a creature without power "
                  "regeneration (`regen_flags`) keeps 0 mana, as with CLS (w:Entities/Creature.cpp:1529).", unit="mana points",
                  values=">= 0", null=OVN, proof=OVP),
    "mana_max": D("Maximum mana at level `max_level`.", unit="mana points", values=">= 0", null=OVN, proof=OVP),
    "armor": D("Armor (agility included), same value at every level.", values=">= 0", null=OVN, proof=OVP),
    "melee_damage_min": D("Minimum damage of a main-hand melee hit (attack power and multiplier included), "
                          "at every level; the off hand deals half, as with CLS.", values=F32, null=OVN, proof=OVP),
    "melee_damage_max": D("Maximum damage of a main-hand melee hit.", values=F32, null=OVN, proof=OVP),
    "ranged_damage_min": D("Minimum damage of a ranged hit.", values=F32, null=OVN, proof=OVP),
    "ranged_damage_max": D("Maximum damage of a ranged hit.", values=F32, null=OVN, proof=OVP),
    "melee_attack_power": D("Melee attack power (`UNIT_FIELD_ATTACK_POWER` field), at every level.",
                            values="signed 32-bit integer (negative: possible behavior of the fallback of the old t/w cores)",
                            null=OVN, proof=OVP),
    "ranged_attack_power": D("Ranged attack power (`UNIT_FIELD_RANGED_ATTACK_POWER`), at every level.",
                             values="signed 32-bit integer", null=OVN, proof=OVP),
}
cols("creature_cls_override", _ov)
tab("creature_equipment", "Visible equipment of the creatures, content-addressed (D24): one row per distinct item "
    "triplet, without `expansion_mask` (the rows that reference it carry the mask). Original identifiers in "
    "`meta_id_remap` (R-EQUIP).")
cols("creature_equipment", {
    "id": D("Identifier of the equipment.", values="original id, or 9,000,000..9,999,999 (reassigned, `meta_id_range`)",
            proof="R-EQUIP"),
    "main_hand_item_id": D("Main-hand weapon.", null="empty hand", proof="creature_equip_template.equipentry1; R-NULL0"),
    "off_hand_item_id": D("Off-hand weapon or shield.", null="empty hand", proof="creature_equip_template.equipentry2; R-NULL0"),
    "ranged_item_id": D("Ranged weapon.", null="none", proof="creature_equip_template.equipentry3; R-NULL0"),
    **{f"raw_display_id_{i}": D(f"Raw 2.4.3 format (`creature_equip_template_raw`), hand {i}: display model sent as is "
                                "to the client (VIRTUAL_ITEM_SLOT_DISPLAY); a raw row has its items at NULL.",
                                values=DBC.format("ItemDisplayInfo.dbc"), null="normal row, or empty hand (original 0, R-NULL0)",
                                proof="t:Entities/Creature.cpp:1899 (Creature::LoadEquipment, fallback to the raw format); D34")
       for i in (1, 2, 3)},
    **{f"raw_info_{i}": D(f"Raw 2.4.3 format, hand {i}: class / subclass / material / slot type bytes of the item "
                          "(VIRTUAL_ITEM_INFO), sent as is.", values="packed 32-bit integer",
                          null="normal row, or original 0 (R-NULL0)", proof="t:Entities/Creature.cpp:1899; D34") for i in (1, 2, 3)},
    **{f"raw_slot_{i}": D(f"Raw 2.4.3 format, hand {i}: inventory slot of the displayed item.", values="`InventoryType`",
                          null="normal row, or original 0 (R-NULL0)", proof="t:Entities/Creature.cpp:1899; D34") for i in (1, 2, 3)},
})
tab("creature_model_info", "Physical properties of each 3D model (radius, reach, speeds, gender, associated models).")
cols("creature_model_info", {
    "display_id": D("Described 3D model.", values=DBC.format("CreatureDisplayInfo.dbc"), proof="creature_model_info.modelid"),
    "bounding_radius": D("Radius of the bounding box.", unit="yards", values=F32, proof="creature_model_info.bounding_radius"),
    "combat_reach": D("Combat reach.", unit="yards", values=F32, proof="creature_model_info.combat_reach"),
    "speed_walk": D("Walk speed of the model (multiplier).", values=F32, proof="creature_model_info.SpeedWalk"),
    "speed_run": D("Run speed of the model (multiplier).", values=F32, proof="creature_model_info.SpeedRun"),
    "gender": D("Gender of the model.", values="0 male, 1 female, 2 none (`enum Gender`)", proof="GENDER_* (loader)"),
    "other_gender_display_id": D("Model of the other gender; the core may choose either one.",
                                 values=DBC.format("CreatureDisplayInfo.dbc") + "; 0 = none", proof="creature_model_info.modelid_other_gender"),
    "alternative_display_id": D("Replacement model (1.12: model of the other faction, e.g. totems; 2.4.3 / 3.3.5a: "
                                "alternative model of the same gender).", values=DBC.format("CreatureDisplayInfo.dbc") + "; 0 = none",
                                proof="comments of the modelid_alternative members of the cores (v and t/w differ)"),
})
tab("creature_model_race", "Model substituted when a player of a given race takes the shape of a model (mounts, "
    "transformations); read by the 2.4.3 and 3.3.5a cores (R-UNREAD for 1.12).")
cols("creature_model_race", {
    "display_id": D("Starting model.", values=DBC.format("CreatureDisplayInfo.dbc"), proof="creature_model_race.modelid"),
    "race_mask": D("Player races concerned (part of the key).", values=FLAGS + "; bit = race id − 1",
                   proof="registry creature_model_race.race_mask"),
    "creature_id": D("Creature whose model is taken.", null="none: `racial_display_id` is used",
                     proof="creature_model_race.creature_entry; R-NULL0"),
    "racial_display_id": D("Explicit model, used when `creature_id` is NULL.", values=DBC.format("CreatureDisplayInfo.dbc"),
                           proof="creature_model_race.modelid_racial"),
})
tab("pet_autocast_spell", "Spells the pet casts automatically (autocast), per creature.")
cols("pet_autocast_spell", {
    "creature_id": D("Pet (creature template).", proof="w:Globals/ObjectMgr.cpp:8130"),
    "spell_id": D("Spell cast automatically.", proof="w:Globals/ObjectMgr.cpp:8140-8145"),
    "target_id": D("Targeting of the spell: identifier of a `creature_spell_targeting` row (table dropped by D4 with "
                   "the scripts); the core refuses a row whose targeting does not exist.", proof="w:Globals/ObjectMgr.cpp:8152-8157",
                   unknown="the targeting table is not in cmdb (D4): the value cannot be interpreted with cmdb alone"),
    "comment": D("Free comment.", null="none", proof="pet_autocast_spell_list.Comments"),
})
del _rep, _cls, _i, _n


# =================================================================================================
# 3. Gameobjects (templates)
# =================================================================================================
GOI = "w:Entities/GameObject.h (struct GameObjectInfo)"
PROMO = ("Field of the `data0..23` union promoted to a column with an FK (D14): the original slot is given by "
         "`meta_go_type_field.ref_kind` (type, index)")
tab("gameobject_template", "Gameobject templates (doors, chests, traps, veins, signs…). Pattern A (D19). The "
    "`data0..23` slots of the `GameObjectInfo` union are in `gameobject_template_data` (meaning per type: `meta_go_type_field`), "
    "except the 5 references promoted to columns (D14).")
cols("gameobject_template", {
    "entry": D("Identifier of the gameobject template.", proof=GOI),
    "go_type": D("Type of the gameobject: selects the meaning of the `data` slots (`meta_go_type_field`).",
                 values="`enum GameobjectTypes` of the core: 0 door, 1 button, 2 quest giver, 3 chest, … 35 (w); "
                        "types > 35 purged (R-ORPHAN-ROW)", proof="casts=GameobjectTypes (loader of each core)"),
    "display_id": D("3D model.", values=DBC.format("GameObjectDisplayInfo.dbc"), proof="sGameObjectDisplayInfoStore"),
    "name": D("Displayed name: " + TEXT_EN + ".", proof=GOI),
    "icon_name": D("Name of the cursor on hover (e.g. `Point`, `Quest`), relayed to the client.", null="default cursor",
                   proof=GOI + " (IconName); R-EMPTY"),
    "opening_text": D("Text of the cast bar on opening (2.4.3 / 3.3.5a), relayed to the client.",
                      null="default text", proof="gameobject_template.OpeningText; R-EMPTY"),
    "closing_text": D("Text of the cast bar on closing (2.4.3 / 3.3.5a), relayed to the client.",
                      null="default text", proof="gameobject_template.ClosingText; R-EMPTY"),
    "faction": D("Faction of the gameobject (who can use it, hostility of traps).", values=DBC.format("FactionTemplate.dbc") +
                 "; 0 = none", proof=GOI),
    "go_flags": D("Gameobject flags relayed to the client (locked, not selectable, triggered…).", values=FLAGS,
                  proof="registry gameobject_template.go_flags"),
    "go_extra_flags": D("Server flags (active, custom animation on use, dynamic GUID).", values=FLAGS,
                        proof="registry gameobject_template.go_extra_flags (GAMEOBJECT_EXTRA_FLAG_*)"),
    "size": D("Scale of the model.", values=F32, proof=GOI),
    "min_money_loot": D("Minimum money of the loot (chests).", unit=COPPER, proof=GOI + " (MinMoneyLoot)"),
    "max_money_loot": D("Maximum money of the loot.", unit=COPPER, proof=GOI + " (MaxMoneyLoot)"),
    "lock_id": D("Lock (skill, key or spell required to open). " + PROMO + ".", values=DBC.format("Lock.dbc"),
                 null="no lock", proof="D14"),
    "loot_id": D("Loot table (`loot_type = 'gameobject'`). " + PROMO + ".", null="no loot", proof="D14"),
    "linked_trap_id": D("Linked trap, triggered with the gameobject. " + PROMO + ".",
                        null="none, or target absent from the expansion: the raw value stays in `gameobject_template_data` "
                             "(R-ORPHAN-RAW, D35)", proof="D14, D35"),
    "page_text_id": D("First text page shown (books, plaques). " + PROMO + ".",
                      null="none, or target absent: raw value in `gameobject_template_data` (R-ORPHAN-RAW)", proof="D14, D35"),
    "gossip_menu_id": D("Gossip menu opened. " + PROMO + ".",
                        null="none, or target absent: raw value in `gameobject_template_data` (R-ORPHAN-RAW)", proof="D14, D35"),
    "custom_data_1": D("Server-only data (not sent to the client), depending on the type: trap (6) `triggerOn` = who "
                       "triggers the trap; summoning ritual (18) `delay` = delay of the deferred action.",
                       values="type 6: 0 hostile, 1 friendly, 2 all", proof="w:Entities/GameObject.h:407-424; "
                       "w:Entities/GameObject.cpp:495-512 and :2025-2026"),
    "string_id": D("`StringId` of the template (tag for the scripts).", null=NO_REF, proof=GOI + " (StringId)"),
    "auto_close_ms": D("Automatic closing delay after use (`autoCloseTime` of the `GameObjectInfo` union, promoted to a "
                       "column, D14): slot data2 of types 0 (door), 1 (button) and 11 (transport), data3 of type 10 "
                       "(goober), data5 of type 12 (area damage), data6 of type 6 (trap).",
                       unit="ms; exact value: the 1.12 / 2.4.3 cores store 1/65,536 s (`GetAutoCloseTime`: / 0x10000), "
                            "3.3.5a stores ms (/ IN_MILLISECONDS); raw × 1000 / 65,536 is a binary fraction, kept without rounding",
                       null="original 0: no automatic closing", proof="schema/meaning.py (AUTOCLOSE); R-AUTOCLOSE; D14, D34"),
})
tab("gameobject_template_data", "Non-zero `data0..23` slots of a gameobject template that are not promoted to a column "
    "(D14); a promoted slot whose target is missing stays here (R-ORPHAN-RAW). Meaning: `meta_go_type_field` (type, index, "
    "expansion). An absent slot is 0.")
cols("gameobject_template_data", {
    "gameobject_id": D("Gameobject template.", proof=GOI),
    "data_index": D("Index of the slot.", values="0..23", proof="D14"),
    "value": D("Value of the slot, with the meaning given by `meta_go_type_field` for the type of the template and the expansion. The "
               "`autoCloseTime` durations are never here: promoted to `gameobject_template.auto_close_ms` (exact ms, R-AUTOCLOSE).",
               unit="according to `meta_go_type_field.unit` (ms for the normalized durations)", values="integer; 0 never stored",
               proof="D14, D36 (R-AUTOCLOSE), meaning.py (GO)"),
})
tab("gameobject_template_quest_item", "Quest items a gameobject can contain (3.3.5a, `questItem1..6`, relayed to the client).")
cols("gameobject_template_quest_item", {
    "gameobject_id": D("Gameobject template.", proof=GOI),
    "slot": D("Rank of the item.", values="1..6", proof="CHECK of the model"),
    "item_id": D("Quest item.", proof="gameobject_template.questItem1..6 (w)"),
})
tab("gameobject_template_artkit", "Appearance kits (art kits) a spell can apply to the gameobject "
    "(`gameobject_template_addon`, read by the 2.4.3 and 3.3.5a cores).")
cols("gameobject_template_artkit", {
    "gameobject_id": D("Gameobject template.", proof="w:Globals/ObjectMgr.cpp:2865"),
    "slot": D("Number of the kit (`artkit0..3`), chosen by the spell action USE_ART_KIT_0..3.", values="0..3",
              proof="w:Spells/SpellEffects.cpp:10800-10809"),
    "artkit_id": D("Appearance kit.", values=DBC.format("GameObjectArtKit.dbc"), proof="w:Globals/ObjectMgr.cpp:2896"),
})


# =================================================================================================
# 4. Spawns and spawn groups
# =================================================================================================
SGD = "w:Maps/SpawnGroupDefines.h"
tab("creature", "Creature spawns (position in the world). Pattern A (D19): a GUID reused for another spawn "
    "in another expansion is an override, not a remap (D24).")
cols("creature", {
    "guid": D("Database GUID of the spawn.", proof="creature.guid"),
    "creature_id": D("Creature template of the spawn.", null="entry drawn from `creature_spawn_entry` or from a spawn group "
                     "(original value 0)", proof="creature.id; R-NULL0"),
    "map_id": D("Map of the spawn.", values=DBC.format("Map.dbc"), proof="sMapStore"),
    "spawn_mask": D("Map difficulties where the spawn appears: bit n = difficulty n (0 = normal).",
                    values="1..255; 0 = never (refused by the core)", proof="w:Globals/ObjectMgr.cpp:1785"),
    "phase_mask": D("Phases where the spawn is visible (3.3.5a).", values="phase mask; 1 = default phase",
                    proof="creature.phaseMask (w)"),
    "pos_x": D("X coordinate.", unit="yards", values=F32, proof="creature.position_x; R-D30"),
    "pos_y": D("Y coordinate.", unit="yards", values=F32, proof="creature.position_y; R-D30"),
    "pos_z": D("Z coordinate.", unit="yards", values=F32, proof="creature.position_z; R-D30"),
    "orientation": D("Orientation.", unit="radians", values=F32 + " (0..2π)", proof="creature.orientation"),
    "respawn_min_sec": D("Minimum respawn delay.", unit="s", proof="creature.spawntimesecsmin (meaning.py: revised)"),
    "respawn_max_sec": D("Maximum respawn delay (drawn between min and max).", unit="s", proof="creature.spawntimesecsmax"),
})
tab("creature_spawn_entry", "Possible templates of a creature spawn whose `creature.creature_id` is NULL: the core draws "
    "one at random.")
cols("creature_spawn_entry", {
    "guid": D("Spawn.", proof="creature_spawn_entry.guid"),
    "creature_id": D("Possible template.", proof="creature_spawn_entry.entry (GetCreatureTemplate)"),
})
tab("creature_conditional_spawn", "Spawn whose template depends on the team (Alliance / Horde) of the map or instance.")
cols("creature_conditional_spawn", {
    "guid": D("Spawn.", proof="creature_conditional_spawn.Guid"),
    "alliance_creature_id": D("Template when the team is the Alliance.", null=NO_REF, proof="EntryAlliance; R-NULL0"),
    "horde_creature_id": D("Template when the team is the Horde.", null=NO_REF, proof="EntryHorde; R-NULL0"),
    "comment": D("Free comment.", null="none", proof="creature_conditional_spawn.Comments"),
})
tab("creature_spawn_addon", "Appearance and postures specific to a spawn; a row (even all zero) replaces those of the "
    "template (`creature_template`), its existence matters.")
cols("creature_spawn_addon", {
    "guid": D("Spawn.", proof="creature_addon.guid"),
    "mount_display_id": D("Mount model.", values=DBC.format("CreatureDisplayInfo.dbc") + "; 0 = none", proof="creature_addon.mount"),
    "stand_state": D("Resting posture.", values="`enum UnitStandStateType` of the core", proof="creature_addon.stand_state"),
    "sheath_state": D("Weapons sheathed, in hand or ranged.", values="`enum SheathState`: 0, 1, 2", proof="creature_addon.sheath_state"),
    "emote_id": D("Emote played in a loop.", values=DBC.format("Emotes.dbc") + "; 0 = none", proof="creature_addon.emote"),
    "move_flags": D("Movement flags: levitation only (D31 Q3).", values=FLAGS, proof="registry creature_spawn_addon.move_flags"),
    "pvp_flags": D("PvP byte of UNIT_FIELD_BYTES_2 (3.3.5a; 0 in v/t, D31 Q1).", values=FLAGS, proof="registry creature_spawn_addon.pvp_flags"),
})
tab("creature_spawn_aura", "Permanent auras of a spawn (`auras` list of `creature_addon`).")
cols("creature_spawn_aura", {
    "guid": D("Spawn.", proof="creature_addon.guid"),
    "spell_id": D("Spell applied as an aura.", proof="creature_addon.auras"),
})
tab("creature_spawn_template", "Identity of the spawn data templates (`creature_spawn_data_template`): overrides of "
    "flags, faction, model, equipment and initial state applied to spawns.")
col("creature_spawn_template", "id", "Identifier of the template.", proof="w:Globals/ObjectMgr.cpp:2188")
tab("creature_spawn_template_version", "Content of a spawn data template, per expansion. NULL = inherit from the creature "
    "template.")
cols("creature_spawn_template_version", {
    "creature_spawn_template_id": D("Described template.", proof="w:Globals/ObjectMgr.cpp:2188"),
    "npc_flags": D("NPC roles imposed on the spawn.", values=FLAGS, null="inherit from the template (original value -1, R-NULL0)",
                   proof="registry creature_spawn_template_version.npc_flags"),
    "unit_flags": D("Unit flags imposed on the spawn (PvP included, semantic bit 36).", values=FLAGS,
                    null="inherit from the template (original value -1, R-NULL0)", proof="registry creature_spawn_template_version.unit_flags"),
    "faction": D("Imposed faction.", values=DBC.format("FactionTemplate.dbc"), null="inherit from the template (original value 0)",
                 proof="creature_spawn_data_template.Faction; R-NULL0"),
    "display_id": D("Imposed 3D model.", values=DBC.format("CreatureDisplayInfo.dbc"), null="inherit (original value 0)",
                    proof="creature_spawn_data_template.ModelId; R-NULL0"),
    "equipment_mode": D("What happens to the equipment of the spawn.", values="`inherit` (keep the one of the template, original -1), "
                        "`none` (none: original 0, or id without equipment / negative other than -1, which the core treats "
                        "as 0, R-ORPHAN-REF), `set` (`equipment_id`)", proof="R-EQUIP-MODE (bijective), R-ORPHAN-REF; "
                        "w:Entities/Creature.cpp:442-445, 1988-1990"),
    "equipment_id": D("Imposed equipment when `equipment_mode = 'set'`.", null="`equipment_mode` is `inherit` or `none`",
                      proof="R-EQUIP-MODE, R-EQUIP, R-ORPHAN-REF"),
    "cur_health": D("Health at spawn; 0 = full health.", unit="health points", proof="creature_spawn_data_template.CurHealth"),
    "cur_mana": D("Mana at spawn; 0 = full.", unit="mana points", proof="creature_spawn_data_template.CurMana"),
    "spawn_flags": D("Flags of the spawn.", values=FLAGS, proof="registry creature_spawn_template_version.spawn_flags"),
    "string_id": D("`StringId` imposed on the spawn.", null=NO_REF, proof="creature_spawn_data_template.StringId"),
    "name": D("Name of the template (for humans).", null="none", proof="creature_spawn_data_template.Name"),
})
tab("creature_spawn_data", "Data template applied to a creature spawn.")
cols("creature_spawn_data", {
    "guid": D("Spawn.", proof="creature_spawn_data.Guid"),
    "creature_spawn_template_id": D("Applied template.", proof="creature_spawn_data.Id (GetCreatureSpawnTemplate)"),
})
tab("creature_spawn_gossip", "Menu text specific to a spawn (`npc_gossip`), instead of the one of the template's menu.")
cols("creature_spawn_gossip", {
    "guid": D("Spawn.", proof="npc_gossip.npc_guid"),
    "npc_text_id": D("Menu text shown by this spawn.", proof="npc_gossip.textid"),
})
_bg = {
    "event_1": D("First battleground event index (node, base…) that spawns or despawns the object.",
                 values="indexes specific to each battleground; `battleground_event` names them",
                 proof="w:BattleGround/BattleGround.cpp:1896-1899"),
    "event_2": D("Second event index (state of the node: neutral, contested, controlled…).", values="same",
                 proof="w:BattleGround/BattleGround.cpp:1899"),
}
tab("creature_battleground", "Attaches a creature spawn to a battleground event.")
cols("creature_battleground", {"guid": D("Creature spawn.", proof="w:BattleGround/BattleGroundMgr.cpp:1332"), **_bg})
tab("gameobject", "Gameobject spawns. Pattern A (D19). The rotation is a quaternion whose sign is canonicalized "
    "(`rotation_3 >= 0`, R-QUAT, D20); it is never rounded.")
cols("gameobject", {
    "guid": D("Database GUID of the spawn.", proof="gameobject.guid"),
    "gameobject_id": D("Gameobject template of the spawn.", null="entry drawn from `gameobject_spawn_entry` or from a group "
                       "(original value 0)", proof="gameobject.id; R-NULL0"),
    "map_id": D("Map of the spawn.", values=DBC.format("Map.dbc"), proof="sMapStore"),
    "spawn_mask": D("Map difficulties where the spawn appears (bit n = difficulty n).", values="1..255",
                    proof="w:Globals/ObjectMgr.cpp:1820"),
    "phase_mask": D("Phases where the spawn is visible (3.3.5a).", values="phase mask; 1 = default", proof="gameobject.phaseMask (w)"),
    "pos_x": D("X coordinate.", unit="yards", values=F32, proof="gameobject.position_x; R-D30"),
    "pos_y": D("Y coordinate.", unit="yards", values=F32, proof="gameobject.position_y; R-D30"),
    "pos_z": D("Z coordinate.", unit="yards", values=F32, proof="gameobject.position_z; R-D30"),
    "orientation": D("Orientation.", unit="radians", values=F32, proof="gameobject.orientation"),
    "rotation_0": D("Rotation quaternion, x component.", values=F32 + "; never rounded", proof="gameobject.rotation0; D20"),
    "rotation_1": D("Rotation quaternion, y component.", values=F32, proof="gameobject.rotation1; D20"),
    "rotation_2": D("Rotation quaternion, z component.", values=F32, proof="gameobject.rotation2; D20"),
    "rotation_3": D("Rotation quaternion, w component; canonical sign (q ≡ −q).", values=F32 + "; >= 0",
                    proof="gameobject.rotation3; R-QUAT, D20"),
    "respawn_min_sec": D("Minimum respawn delay; a negative value = the object does not spawn by itself (it "
                         "waits for a script), delay = absolute value.", unit="s",
                         proof="w:Entities/GameObject.cpp:886, :989-998 (spawntimesecsmin >= 0)"),
    "respawn_max_sec": D("Maximum respawn delay.", unit="s", proof="gameobject.spawntimesecsmax (int)"),
})
tab("gameobject_spawn_entry", "Possible templates of a gameobject spawn whose `gameobject.gameobject_id` is NULL.")
cols("gameobject_spawn_entry", {
    "guid": D("Spawn.", proof="gameobject_spawn_entry.guid"),
    "gameobject_id": D("Possible template.", proof="gameobject_spawn_entry.entry"),
})
tab("gameobject_spawn_addon", "Initial state and path rotation specific to a gameobject spawn.")
cols("gameobject_spawn_addon", {
    "guid": D("Spawn.", proof="gameobject_addon.guid"),
    "anim_progress": D("Animation progress, in the 3.3.5a unit (byte, 255 = complete; a single unit, D36).",
                       values="0..255; beyond 255: value outside the original domain (> 100 %) kept (R-CLAMP); "
                              "the 1.12 / 2.4.3 core applies the inverse of R-ANIMPROGRESS", proof="D36, R-ANIMPROGRESS"),
    "go_state": D("Initial state of the gameobject.", values="`GOState`: 0 active (open), 1 ready (closed), 2 alternative active",
                  proof="gameobject_addon.state"),
    "string_id": D("`StringId` of the spawn.", null=NO_REF, proof="gameobject_addon.StringId"),
    "path_rotation_0": D("Path rotation (transports, 3.3.5a), x component.", values=F32, proof="gameobject_addon.path_rotation0 (w)"),
    "path_rotation_1": D("Path rotation, y component.", values=F32, proof="gameobject_addon.path_rotation1 (w)"),
    "path_rotation_2": D("Path rotation, z component.", values=F32, proof="gameobject_addon.path_rotation2 (w)"),
    "path_rotation_3": D("Path rotation, w component.", values=F32, proof="gameobject_addon.path_rotation3 (w)"),
})
tab("gameobject_battleground", "Attaches a gameobject spawn to a battleground event.")
cols("gameobject_battleground", {"guid": D("Gameobject spawn.", proof="w:BattleGround/BattleGroundMgr.cpp:1340"), **_bg})
del _bg
tab("spawn_group", "Identity of the spawn groups (creatures or gameobjects spawning together, at random, in formation).")
col("spawn_group", "id", "Identifier of the group.", proof="w:Globals/ObjectMgr.cpp:1384")
tab("spawn_group_version", "Definition of a spawn group, per expansion.")
cols("spawn_group_version", {
    "spawn_group_id": D("Described group.", proof="w:Globals/ObjectMgr.cpp:1384"),
    "name": D("Name of the group (for humans and commands).", proof="spawn_group.Name"),
    "group_type": D("Kind of members.", values="`SpawnGroupType`: 0 creatures, 1 gameobjects", proof=SGD + ":63-66"),
    "max_count": D("Maximum number of members alive at the same time.", values="0 = unlimited", proof=SGD + ":97"),
    "condition_id": D("Condition (id in `conditions`, evaluated with CONDITION_FROM_WORLDSTATE) that activates the group; "
                       "exclusive with `worldstate_expression_id`. Original column `WorldState`: despite its name, a condition "
                       "id, reassigned like any condition reference (R-COND, `meta_id_remap`).",
                       null="no condition (original 0, R-NULL0)", proof="v:Maps/SpawnGroup.cpp:432-434, t/w:Maps/SpawnGroup.cpp:445-447 "
                       "(IsConditionSatisfied(m_entry.WorldStateCondition…))"),
    "worldstate_expression_id": D("World state expression that activates the group; exclusive with the condition.",
                                  null="no expression", proof="w:Maps/SpawnGroup.cpp:449-451"),
    "flags": D("Flags of the group (aggro, evade and respawn together, despawn if the condition fails…).",
               values=FLAGS, proof="registry spawn_group_version.flags; " + SGD + ":69-79"),
    "string_id": D("`StringId` of the group.", null=NO_REF, proof="spawn_group.StringId"),
    "respawn_override_min_sec": D("Minimum respawn delay of the whole group, instead of those of the members.", unit="s",
                                  null="no override (delays of the members)", proof="w:Maps/SpawnGroup.cpp:80-81"),
    "respawn_override_max_sec": D("Maximum respawn delay of the group.", unit="s", null="equal to the minimum",
                                  proof="w:Maps/SpawnGroup.cpp:81"),
})
tab("spawn_group_entry", "Templates drawn at random for the members of a spawn group that have no template of their own "
    "(no entry on the spawn, no creature_spawn_entry / gameobject_spawn_entry list).")
cols("spawn_group_entry", {
    "spawn_group_id": D("Group.", proof="spawn_group_entry.Id"),
    "entry": D("Creature or gameobject template depending on `group_type` (checked by the auditor, no FK).",
               proof="spawn_group_entry.Entry"),
    "min_count": D("Minimum number of this template before the random draw.", proof=SGD + ":42"),
    "max_count": D("Maximum number of this template alive at the same time.", values="0 = unlimited", proof=SGD + ":43"),
    "chance": D("Draw chance of this template; 0 = equiprobable draw among the templates without a chance.", unit="percentage",
                proof="w:Maps/SpawnGroup.cpp:136-139"),
})
tab("spawn_group_spawn", "Member spawns of a group.")
cols("spawn_group_spawn", {
    "spawn_group_id": D("Group.", proof="w:Globals/ObjectMgr.cpp:1510"),
    "guid": D("GUID of the member spawn (creature or gameobject depending on `group_type`, checked by the auditor).",
              proof="spawn_group_spawn.Guid"),
    "slot_id": D("Place of the member in the formation; -1 = outside the formation.", proof=SGD + ":51; GetFormationSlotId"),
    "chance": D("Spawn chance of the member; 0 = always.", unit="percentage", proof="w:Maps/SpawnGroup.cpp:338-344"),
})
tab("spawn_group_formation", "Movement formation of a creature group.")
cols("spawn_group_formation", {
    "spawn_group_id": D("Group.", proof="w:Globals/ObjectMgr.cpp:1452"),
    "formation_type": D("Shape of the formation.", values="`SpawnGroupFormationType`: 0 random, 1 single file, 2 side by "
                        "side, 3 V shape, 4 fan behind, 5 fan in front, 6 circle around the leader", proof=SGD + ":129-139"),
    "formation_spread": D("Spacing between the members.", unit="yards", values=F32, proof="spawn_group_formation.FormationSpread"),
    "formation_options": D("Formation options (mask).", values="0x01 the followers do not path-find (not "
                           "implemented), 0x02 stay compact", proof=SGD + ":151-153"),
    "comment": D("Free comment.", null="none", proof="spawn_group_formation.Comment"),
})
tab("spawn_group_link", "Linked groups: when a group with the flag aggro_together enters combat, its linked groups with "
    "the same flag enter combat too.")
cols("spawn_group_link", {
    "spawn_group_id": D("Group.", proof="spawn_group_linked_group.Id"),
    "linked_spawn_group_id": D("Linked group.", proof="spawn_group_linked_group.LinkedId"),
})
tab("spawn_group_squad", "Squads of a group: at each spawn, the core chooses a squad and gives each of its "
    "spawns the indicated template.")
cols("spawn_group_squad", {
    "spawn_group_id": D("Group.", proof="w:Globals/ObjectMgr.cpp:1686"),
    "squad_id": D("Number of the squad in the group.", proof=SGD + ":57-61"),
    "guid": D("Member spawn of the squad.", proof="spawn_group_squad.Guid"),
    "entry": D("Template given to this spawn when the squad is chosen.", proof=SGD + ":60 (GuidToEntry)"),
})


# =================================================================================================
# 5. Items and professions
# =================================================================================================
IP = "w:Entities/ItemPrototype.h:590-670 (struct ItemPrototype)"
tab("item_template", "Item templates. Pattern A (D19). The original flat arrays are split into child tables "
    "(`item_stat`, `item_resistance`, `item_damage`, `item_spell`, `item_socket`).")
cols("item_template", {
    "entry": D("Identifier of the item template.", proof=IP),
    "item_class": D("Item class (consumable, container, weapon, armor, reagent, projectile, trade goods, recipe, "
                    "quiver, quest, key, miscellaneous…).", values="`enum ItemClass` of the core; " + DBC.format("ItemClass.dbc"),
                    proof=IP + " (Class)"),
    "item_subclass": D("Subclass, with the meaning given by `item_class` (weapon type, armor type…).", values=DBC.format("ItemSubClass.dbc")
                       + "; ITEM_SUBCLASS_* enumerations of the core", proof=IP + " (SubClass)"),
    "sound_override_subclass": D("Subclass whose sounds the client plays (2.4.3 / 3.3.5a), relayed to the client.",
                                 values="-1 = sounds of its own subclass", proof="w:Entities/ItemHandler.cpp:327 (Unk0)"),
    "name": D("Displayed name: " + TEXT_EN + ".", proof=IP),
    "display_id": D("Appearance (icon and model).", values=DBC.format("ItemDisplayInfo.dbc"), proof=IP + " (DisplayInfoID)"),
    "quality": D("Quality (color of the name).", values="`enum ItemQualities`: 0 poor, 1 common, 2 uncommon, 3 rare, "
                 "4 epic, 5 legendary, 6 artifact, 7 heirloom (w)", proof=IP + " (Quality)"),
    "item_flags": D("Item flags (conjured, contains loot, wrapper, unique-equipped…).", values=FLAGS,
                    proof="registry item_template.item_flags (ITEM_FLAG_*)"),
    "item_flags_2": D("Second item flags (3.3.5a only: Horde / Alliance faction, greed only…; inert in v/t).",
                      values=FLAGS, proof="registry item_template.item_flags_2"),
    "item_extra_flags": D("Server flags of the item (real-time duration, ignore quest status…).", values=FLAGS,
                          proof="registry item_template.item_extra_flags (ITEM_EXTRA_*)"),
    "buy_count": D("Size of the stack sold by a vendor in one purchase.", values=">= 1", proof=IP + " (BuyCount)"),
    "buy_price": D("Purchase price at a vendor (for `buy_count` items).", unit=COPPER, proof=IP + " (BuyPrice)"),
    "sell_price": D("Resale price to a vendor; 0 = cannot be sold.", unit=COPPER, proof=IP + " (SellPrice)"),
    "inventory_type": D("Equipment slot (head, chest, two-handed weapon, bag…).", values="`enum InventoryType` "
                        "(INVTYPE_*); 0 = not equippable", proof=IP + " (InventoryType)"),
    "class_mask": D("Classes allowed to use the item.", values=FLAGS + "; bit = class id − 1; 0 = nobody",
                    null="unrestricted (original -1, or all playable classes of the expansion: R-MASK-ALL, D20)",
                    proof="registry item_template.class_mask; D20"),
    "race_mask": D("Races allowed to use the item.", values=FLAGS + "; bit = race id − 1; 0 = nobody",
                   null="unrestricted (original -1, or all playable races: R-MASK-ALL, D20)",
                   proof="registry item_template.race_mask; D20"),
    "item_level": D("Item level (repair costs, random properties).", proof=IP + " (ItemLevel, sDurabilityCostsStore)"),
    "required_level": D("Level required to use the item.", proof=IP),
    "required_skill": D("Required skill.", values=DBC.format("SkillLine.dbc") + "; 0 = none", proof=IP + " (RequiredSkill)"),
    "required_skill_rank": D("Rank of the required skill.", proof=IP),
    "required_spell_id": D("Spell the player must know; 0 = none.", values="id in `spell` or 0 (without FK)",
                           proof=IP + " (RequiredSpell)"),
    "required_honor_rank": D("Required PvP honor rank (1.12 rank system); 0 = none.", proof=IP),
    "required_city_rank": D("Required citizen rank, relayed to the client; 0 = none.", proof="w:Entities/ItemHandler.cpp:347",
                            unknown="only relayed to the client by the 3 cores (no server test): effect not established"),
    "required_reputation_faction": D("Faction whose reputation is required.", values=DBC.format("Faction.dbc") + "; 0 = none",
                                     proof=IP + " (sFactionStore)"),
    "required_reputation_rank": D("Required reputation rank with this faction.", values="`enum ReputationRank`: 0 hated … 7 exalted",
                                  proof=IP),
    "max_count": D("Maximum number of copies owned by a player.", values="<= 0 = unlimited", proof=IP + ":615"),
    "stackable": D("Maximum size of a stack.", values="0 = not stackable (treated as 1), -1 = stored in the currency "
                   "tab without limit (3.3.5a)", proof=IP + ":616 and :698"),
    "container_slots": D("Number of slots of a bag.", proof=IP),
    "stats_count": D("Number of statistics announced to the 3.3.5a client (relayed as is, not recomputed).", proof="item_template.StatsCount (w)"),
    "scaling_stat_distribution": D("Statistics distribution of heirloom items (3.3.5a).",
                                   values=DBC.format("ScalingStatDistribution.dbc") + "; 0 = none", proof=IP + " (sScalingStatDistributionStore)"),
    "scaling_stat_value": D("Mask that selects the column of `ScalingStatValues.dbc` (3.3.5a).", proof=IP + ":621"),
    "armor": D("Armor.", proof=IP),
    "delay_ms": D("Weapon speed (interval between two hits).", unit="ms", proof=IP + " (Delay, / 1000.0f)"),
    "ammo_type": D("Ammunition type used (projectile subclass: 2 arrows, 3 bullets); 0 = none.", proof=IP + ":631"),
    "ranged_mod_range": D("Range of ranged weapons, as a percentage of the maximum range of the shoot spell.",
                          unit="percentage", values=F32, proof="w:Spells/Spell.cpp:7501 (maxRange *= RangedModRange * 0.01f)"),
    "bonding": D("Binding of the item.", values="`enum ItemBondingType`: 0 none, 1 on pickup, 2 on equip, 3 on use, 4 quest "
                 "item, 5 quest item (unused in game)", proof="w:Entities/ItemPrototype.h:88-93"),
    "description": D("Yellow description text: " + TEXT_EN + ".", null="no description", proof=IP + "; R-EMPTY"),
    "page_text_id": D("First text page of the item (letters, books).", null="none", proof=IP + " (PageText); R-NULL0"),
    "language_id": D("Language of the text of the item.", values="`enum Language` of the core", proof=IP + " (LanguageID)"),
    "page_material": D("Background of the text pages.", values=DBC.format("PageTextMaterial.dbc"), proof=IP + ":638"),
    "start_quest_id": D("Quest offered when the item is used; may name a quest absent from the expansion (sent "
                        "as is to the client, which shows \"This Item Begins a Quest\"; no FK, D34).",
                        null="none (original 0, R-NULL0)", proof=IP + " (StartQuest); v:Entities/ItemHandler.cpp:401"),
    "lock_id": D("Lock of the item (lockboxes).", values=DBC.format("Lock.dbc") + "; 0 = none", proof=IP + " (sLockStore)"),
    "material": D("Material (sounds).", values=DBC.format("Material.dbc") + "; -1 = consumables", proof=IP + ":641"),
    "sheath": D("How the weapon is sheathed on the character.", values="`enum SheathTypes` of the core", proof=IP + ":642"),
    "random_property": D("Group of random properties (\"of the Eagle\"…): `item_random_enchantment.group_id`.",
                         values="0 = none", proof=IP + " (RandomProperty)"),
    "random_suffix": D("Group of random suffixes (2.4.3 / 3.3.5a): `item_random_enchantment.group_id`.",
                       values="0 = none", proof="item_template.RandomSuffix (t/w)"),
    "block": D("Block value of a shield.", proof=IP + ":645"),
    "item_set": D("Item set.", values=DBC.format("ItemSet.dbc") + "; 0 = none", proof=IP + " (sItemSetStore)"),
    "max_durability": D("Maximum durability; 0 = unbreakable.", proof=IP),
    "area_id": D("Zone outside of which the item cannot be used.", values=DBC.format("AreaTable.dbc") + "; 0 = everywhere",
                 proof=IP + " (Area)"),
    "map_id": D("Map outside of which the item cannot be used.", values=DBC.format("Map.dbc") + "; 0 = everywhere",
                proof=IP + " (Map)"),
    "bag_family": D("Families of specialized bags that can hold the item (arrows, herbs, gems…).",
                    values=FLAGS + "; bit = id of ItemBagFamily − 1 (1.12: a single family; 2.4.3 / 3.3.5a: a mask)",
                    proof="registry item_template.bag_family"),
    "totem_category": D("Tool category (2.4.3 / 3.3.5a).", values=DBC.format("TotemCategory.dbc") + "; 0 = none",
                        proof="sTotemCategoryStore"),
    "socket_bonus": D("Bonus when all the sockets have the right color (2.4.3 / 3.3.5a).",
                      values=DBC.format("SpellItemEnchantment.dbc") + "; 0 = none", proof="item_template.socketBonus"),
    "gem_properties": D("Gem properties (2.4.3 / 3.3.5a).", values=DBC.format("GemProperties.dbc") + "; 0 = not a gem",
                        proof="sGemPropertiesStore"),
    "required_disenchant_skill": D("Enchanting level required to disenchant (2.4.3 / 3.3.5a).",
                                   values="-1 = cannot be disenchanted", proof="w:Spells/Spell.cpp:8109; w:Loot/LootMgr.cpp:827"),
    "armor_damage_modifier": D("Armor bonus of the item, computed by the client (2.4.3 / 3.3.5a); the core does not add it "
                               "(disabled code: \"the member is used by client to determine bonus armor\").", values=F32,
                               proof="w:Entities/Player.cpp:8320-8322; t:Entities/Player.cpp:7605-7607"),
    "duration": D("Lifetime of the item, counted down in game (or in real time with ITEM_EXTRA_REAL_TIME_DURATION); 0 = unlimited.",
                  unit="s", proof="w:Entities/Item.cpp:241 and w:Entities/Player.cpp:1553 (UpdateItemDuration(now - m_Last_tick))"),
    "item_limit_category": D("Ownership limit category (3.3.5a).", values=DBC.format("ItemLimitCategory.dbc") + "; 0 = none",
                             proof=IP + " (sItemLimitCategoryStore)"),
    "holiday_id": D("Holiday outside of which the item cannot be used (3.3.5a).", values=DBC.format("Holidays.dbc") + "; 0 = none",
                    proof=IP + " (sHolidaysStore)"),
    "disenchant_loot_id": D("Loot table of disenchanting (`loot_type = 'disenchant'`).", null="cannot be disenchanted",
                            proof=IP + " (DisenchantID); R-NULL0"),
    "food_type": D("Pet food type.", values="`PetDiet`: 1 meat, 2 fish, 3 cheese, 4 bread, "
                   "5 fungus, 6 fruit, 7 raw meat, 8 raw fish; 0 = not food",
                   proof="w:Globals/SharedDefines.h:1775-1785"),
    "min_money_loot": D("Minimum money contained (openable items).", unit=COPPER, proof=IP),
    "max_money_loot": D("Maximum money contained.", unit=COPPER, proof=IP),
})
tab("item_stat", "Statistics of an item (`stat_type1..10`, `stat_value1..10`); the order and the duplicates matter (A3).")
cols("item_stat", {
    "item_id": D("Item.", proof=IP),
    "slot": D("Rank of the statistic, kept in the key.", values="1..10", proof="D20 (item_stat slot kept in the PK)"),
    "stat_type": D("Modified statistic.", values="`enum ItemModType` of the core of the expansion (ITEM_MOD_*); 3.0 merged "
                   "spell power and melee power (meaning.py: revised)", proof=IP + " (ItemStat[].ItemStatType)"),
    "stat_value": D("Added value (negative allowed).", proof=IP + " (ItemStatValue)"),
})
tab("item_resistance", "Resistances of an item, one row per non-zero school.")
cols("item_resistance", {
    "item_id": D("Item.", proof=IP),
    "school": D("School.", values="1 holy, 2 fire, 3 nature, 4 frost, 5 shadow, 6 arcane", proof="CHECK of the model"),
    "resistance": D("Added resistance.", proof="item_template.*_res"),
})
tab("item_damage", "Damage of a weapon (`dmg_*1..5`; 3.3.5a has only 2).")
cols("item_damage", {
    "item_id": D("Item.", proof=IP),
    "slot": D("Rank of the damage row.", values="1..5 (1..2 in 3.3.5a)", proof="CHECK of the model"),
    "damage_min": D("Minimum damage.", values=F32, proof=IP + " (Damage[].DamageMin)"),
    "damage_max": D("Maximum damage.", values=F32, proof=IP + " (Damage[].DamageMax)"),
    "damage_school": D("School of the damage.", values="`enum SpellSchools`: 0 physical … 6 arcane", proof=IP + " (DamageType)"),
})
tab("item_spell", "Spells carried by an item (`spell*_1..5`); a row only for a slot different from the empty slot.")
cols("item_spell", {
    "item_id": D("Item.", proof=IP),
    "slot": D("Rank of the spell.", values="1..5", proof="CHECK of the model"),
    "spell_id": D("Spell; 0 kept when the slot carries only other values.", proof=IP + " (Spells[].SpellId)"),
    "trigger_type": D("Trigger of the spell.", values="`enum ItemSpelltriggerType`: 0 on use, 1 on equip, 2 chance "
                      "on hit, 4 soulstone, 5 on entering the inventory, 6 learn the spell", proof="w:Entities/ItemPrototype.h:74-81"),
    "charges": D("Charges; 0 = unlimited, < 0 = the item disappears at the last charge.", proof=IP + " (SpellCharges)"),
    "ppm_rate": D("Procs per minute (\"chance on hit\" trigger).", values=F32, proof=IP + " (SpellPPMRate)"),
    "cooldown_ms": D("Cooldown specific to the item.", unit="ms", values="-1 = the one of the spell", proof=IP + " (SpellCooldown)"),
    "category": D("Shared cooldown category.", values=DBC.format("SpellCategory.dbc") + "; 0 = none", proof=IP),
    "category_cooldown_ms": D("Cooldown of the category.", unit="ms", values="-1 = the one of the spell", proof=IP + " (SpellCategoryCooldown)"),
})
tab("item_socket", "Sockets of an item (2.4.3 / 3.3.5a, `socketColor_1..3`).")
cols("item_socket", {
    "item_id": D("Item.", proof=IP),
    "slot": D("Rank of the socket.", values="1..3", proof="CHECK of the model"),
    "socket_color": D("Color of the socket.", values="`SocketColor` mask: 1 meta, 2 red, 4 yellow, 8 blue",
                      proof=IP + " (Socket[].Color)"),
})
tab("item_conversion", "Automatic item conversions (3.3.5a; 1.12 rows not read, R-UNREAD): faction item "
    "replaced when the player changes faction, expired item replaced.")
cols("item_conversion", {
    "item_id": D("Converted item.", proof="item_convert.entry / item_expire_convert.entry"),
    "conversion_kind": D("Kind of conversion.", values="`faction` (item_convert), `expire` (item_expire_convert)",
                         proof="source of the model"),
    "target_item_id": D("Obtained item.", proof="item_convert.item / item_expire_convert.item"),
})
tab("item_random_enchantment", "Random enchantments of a group (`RandomProperty` / `RandomSuffix` of the items).")
cols("item_random_enchantment", {
    "group_id": D("Group (value of `item_template.random_property` or `random_suffix`).", proof="item_enchantment_template.entry"),
    "enchant_id": D("Drawn property or suffix.", values=DBC.format("ItemRandomProperties.dbc") + " or of `ItemRandomSuffix.dbc`",
                    proof="item_enchantment_template.ench"),
    "chance": D("Draw chance.", unit="percentage", values=F32, proof="item_enchantment_template.chance"),
})
tab("item_required_target", "Allowed targets of a usable item (living or dead creature).")
cols("item_required_target", {
    "item_id": D("Item.", proof="item_required_target.entry"),
    "target_type": D("Requirement on the target.", values="`ItemRequiredTargetType`: 1 living creature, 2 dead creature",
                     proof="w:Entities/Item.h:257-258"),
    "target_entry": D("Targeted creature template.", proof="item_required_target.targetEntry (sCreatureStorage)"),
})
tab("skill_discovery", "Recipe discoveries (read by the 2.4.3 and 3.3.5a cores; R-UNREAD for 1.12).")
cols("skill_discovery", {
    "spell_id": D("Discovered recipe.", proof="skill_discovery_template.spellId"),
    "required_spell_id": D("Spell whose use allows the discovery; 0 = none (no negative value in the sources).",
                           values="id in `spell` or 0 (without FK)", proof="skill_discovery_template.reqSpell (reqSkillOrSpell)"),
    "required_skill_value": D("Required skill level (3.3.5a).", proof="skill_discovery_template.reqSkillValue (w)"),
    "chance": D("Discovery chance.", unit="percentage", values=F32, proof="skill_discovery_template.chance"),
})
tab("skill_extra_item", "Extra items created thanks to a profession specialization (2.4.3 / 3.3.5a).")
cols("skill_extra_item", {
    "spell_id": D("Crafting spell.", proof="skill_extra_item_template.spellId"),
    "required_specialization": D("Required specialization spell.", values="id in `spell`", proof="skill_extra_item_template.requiredSpecialization"),
    "additional_chance": D("Chance to create extra items.", unit="percentage", values=F32,
                           proof="skill_extra_item_template.additionalCreateChance"),
    "additional_max_num": D("Maximum number of extra items.", proof="skill_extra_item_template.additionalMaxNum"),
})
tab("skill_fishing_base_level", "Base fishing level of a zone.")
cols("skill_fishing_base_level", {
    "area_id": D("Zone.", values=DBC.format("AreaTable.dbc"), proof="skill_fishing_base_level.entry"),
    "skill_level": D("Base fishing skill level of the zone (negative allowed).", proof="skill_fishing_base_level.skill"),
})


# =================================================================================================
# 6. Quests
# =================================================================================================
QD = "w:Quests/QuestDef.h:300-405 (class Quest)"
tab("quest_template", "Quest templates. Pattern A (D19). Objectives, rewards and emotes are split into child tables "
    "(`quest_req_item`, `quest_req_goal`, `quest_reward_item`, `quest_reward_reputation`, `quest_emote`).")
cols("quest_template", {
    "entry": D("Identifier of the quest.", proof=QD),
    "method": D("Mode of the quest: 0 = completed automatically (objectives and details skipped); 1 and 2 relayed to the client.",
                values="0, 1, 2 (the core refuses >= 3)", proof="w:Quests/QuestDef.h:281 (IsAutoComplete); w:Globals/ObjectMgr.cpp:5125"),
    "zone_or_sort": D("Category of the quest in the quest log: zone (> 0) or theme (< 0, e.g. class, profession, holiday).",
                      values="> 0: " + DBC.format("AreaTable.dbc") + "; < 0: −id in `QuestSort.dbc`", proof=QD + " (sQuestSortStore)"),
    "min_level": D("Minimum level to take the quest.", proof=QD),
    "max_level": D("Highest level to take the quest; 0 is a real limit (the core refuses any higher level), the data "
                   "say 255 for no limit.", proof=QD),
    "quest_level": D("Level of the quest (color, experience); -1 = level of the player (2.4.3 / 3.3.5a).", proof=QD),
    "quest_type": D("Displayed type (elite, group, PvP, raid, dungeon, holiday…).", values="`enum QuestTypes`: 0 normal, 1 elite, "
                    "21 life, 41 PvP, 62 raid, 81 dungeon, 82 world event, 83 legendary, 84 escort, 85 heroic, …",
                    proof="w:Quests/QuestDef.h:128-138"),
    "class_mask": D("Allowed classes.", values=FLAGS + "; bit = class id − 1", null="unrestricted (original 0, or "
                    "all / no playable class: R-MASK-ALL, D20)", proof="registry quest_template.class_mask; D20"),
    "race_mask": D("Allowed races.", values=FLAGS + "; bit = race id − 1", null="unrestricted (R-MASK-ALL, D20)",
                   proof="registry quest_template.race_mask; D20"),
    "required_skill": D("Skill required to take the quest.", values=DBC.format("SkillLine.dbc") + "; 0 = none",
                        proof=QD + " (sSkillLineStore)"),
    "required_skill_value": D("Required skill value.", proof=QD),
    "required_condition_id": D("Additional condition to take the quest.", null=COND_NULL, proof=QD + " (sConditionStorage); R-COND"),
    "rep_objective_faction": D("Faction with which a reputation must be reached (objective).", values=DBC.format("Faction.dbc") + "; 0 = none",
                               proof=QD + " (sFactionStore)"),
    "rep_objective_value": D("Reputation to reach with `rep_objective_faction`.", unit="reputation points", proof=QD),
    "required_min_rep_faction": D("Faction with which a minimum reputation is required.", values=DBC.format("Faction.dbc") + "; 0 = none",
                                  proof=QD),
    "required_min_rep_value": D("Required minimum reputation.", unit="reputation points", proof=QD),
    "required_max_rep_faction": D("Faction with which the reputation must stay under a maximum.", values=DBC.format("Faction.dbc") + "; 0 = none",
                                  proof=QD),
    "required_max_rep_value": D("Maximum allowed reputation.", unit="reputation points", proof=QD),
    "suggested_players": D("Suggested number of players (displayed).", proof="w:Quests/QuestDef.h:235"),
    "limit_time_sec": D("Time limit; 0 = unlimited.", unit="s", proof="w:Quests/QuestDef.h:236"),
    "quest_flags": D("Client flags of the quest (sharable, epic, daily…).", values=FLAGS,
                     proof="registry quest_template.quest_flags"),
    "quest_special_flags": D("Server flags of the quest (repeatable, scripted objective, timed…).", values=FLAGS,
                             proof="registry quest_template.quest_special_flags"),
    "prev_quest_id": D("Prerequisite quest (absolute value of `PrevQuestId`).", null="none", proof="w:Entities/Player.cpp:15085-15100; R-SIGN"),
    "prev_quest_active": D("Kind of prerequisite: 0 = the prerequisite quest must be turned in; 1 = it must be in progress "
                           "(original negative `PrevQuestId`).", values="0, 1", proof="w:Entities/Player.cpp:15099 (*iter > 0 && m_rewarded); R-SIGN"),
    "next_quest_id": D("Quest for which this one is the prerequisite (absolute value of `NextQuestId`).", null="none", proof="R-SIGN; w:Entities/Player.cpp:15146"),
    "next_quest_active": D("1 = this one must be in progress (and not turned in) for the next one (original negative `NextQuestId`).",
                           values="0, 1", proof="R-SIGN"),
    "exclusive_group": D("Exclusivity group: > 0, only one quest of the group can be done; < 0, all the quests of the group "
                         "must be turned in for the next one; 0 = none.", proof="w:Entities/Player.cpp:15308-15311"),
    "breadcrumb_for_quest_id": D("Quest this one leads to (\"breadcrumb\" quest): unavailable if the target is taken.",
                                 null="none", proof="w:Entities/Player.cpp:15187; R-NULL0"),
    "next_quest_in_chain": D("Quest offered automatically at the end of this one.", null="none", proof=QD + "; R-NULL0"),
    "src_item_id": D("Item given to the player when they take the quest.", null="none", proof=QD + " (sItemStorage); R-NULL0"),
    "src_item_count": D("Number of items given.", proof=QD),
    "src_spell_id": D("Spell cast on the player when they take the quest; 0 = none.", values="id in `spell` or 0", proof=QD + " (sSpellTemplate)"),
    "title": D("Title: " + TEXT_EN + ".", proof=QD),
    "details": D("Presentation text: " + TEXT_EN + ".", null="none", proof=QD + "; R-EMPTY"),
    "objectives": D("Objectives text: " + TEXT_EN + ".", null="none", proof=QD + "; R-EMPTY"),
    "offer_reward_text": D("Text when the quest is turned in: " + TEXT_EN + ".", null="none", proof=QD + "; R-EMPTY"),
    "request_items_text": D("Text when the player comes back without having finished: " + TEXT_EN + ".", null="none", proof=QD + "; R-EMPTY"),
    "end_text": D("End text (scripted objective): " + TEXT_EN + ".", null="none", proof=QD + "; R-EMPTY"),
    "completed_text": D("Text shown in the quest log when the quest is complete (3.3.5a): " + TEXT_EN + ".", null="none",
                        proof="w:Quests/QuestDef.h:255; R-EMPTY"),
    "char_title_id": D("Character title given as a reward (2.4.3 / 3.3.5a).", values=DBC.format("CharTitles.dbc") + "; 0 = none",
                       proof=QD + " (sCharTitlesStore)"),
    "players_slain": D("Number of players to kill (PvP objective, 3.3.5a); 0 = none.", proof="w:Entities/Player.cpp:14417"),
    "bonus_talents": D("Talent points given as a reward (3.3.5a).", proof="w:Entities/Player.cpp:14810-14812"),
    "reward_xp_id": D("Column of `QuestXP.dbc` that gives the experience (row = level of the quest, 3.3.5a).",
                      values="column index of QuestXP.dbc", proof="w:Quests/QuestDef.cpp:260; w:Quests/QuestHandler.cpp:279"),
    "reward_or_required_money": D("Money given (> 0) or asked (< 0) when the quest is turned in.", unit=COPPER, proof="w:Quests/QuestDef.h:256"),
    "reward_money_max_level": D("Money given instead of experience at the maximum level.", unit=COPPER, proof="w:Quests/QuestDef.h:259"),
    "reward_spell_id": D("Spell learned (or shown) as a reward; 0 = none.", values="id in `spell` or 0", proof=QD + " (sSpellTemplate)"),
    "reward_spell_cast_id": D("Spell cast on the player as a reward; 0 = none.", values="id in `spell` or 0", proof=QD + " (sSpellTemplate)"),
    "reward_mail_template_id": D("Mail sent after the quest is turned in.", values=DBC.format("MailTemplate.dbc") + "; 0 = none",
                                 proof=QD + " (sMailTemplateStore)"),
    "reward_mail_delay_sec": D("Delay before the mail is sent.", unit="s", proof="w:Quests/QuestDef.h:267"),
    "reward_honor_addition": D("Honor given, as a number of honorable kills at the level of the player (3.3.5a).",
                               proof="w:Entities/GossipDef.cpp:567 (hk_honor_at_level)"),
    "reward_honor_multiplier": D("Honor multiplier relayed to the client (3.3.5a).", values=F32, proof="w:Entities/GossipDef.cpp:444"),
    "reward_honorable_kills": D("Honorable kills given as a reward (2.4.3 only).", proof="quest_template.RewHonorableKills (t)"),
    "point_map_id": D("Map of the objective point shown to the client.", values=DBC.format("Map.dbc"), proof="w:Quests/QuestHandler.cpp:334"),
    "point_x": D("X coordinate of the objective point.", unit="yards", values=F32, proof="w:Quests/QuestHandler.cpp:334-337"),
    "point_y": D("Y coordinate of the objective point.", unit="yards", values=F32, proof="w:Quests/QuestHandler.cpp:334-337"),
    "point_opt": D("Option of the objective point, relayed to the client.", proof="w:Quests/QuestHandler.cpp:337",
                   unknown="relayed to the client without a server read: exact meaning not established"),
})
tab("quest_req_item", "Items of a quest: items to bring back (`required`, `ReqItem*`) and needed source items "
    "(`source`, `ReqSource*`), independent parallel arrays (D9b).")
cols("quest_req_item", {
    "quest_id": D("Quest.", proof=QD),
    "item_kind": D("Original list.", values="`required` (ReqItemId/Count 1..6), `source` (ReqSourceId/Count 1..4)", proof="D9b"),
    "slot": D("Rank in the list.", values="1..6 (`required`, 1..4 before 3.3.5a), 1..4 (`source`)", proof="CHECK of the model"),
    "item_id": D("Item.", null="slot that carries only a count (original item 0)", proof=QD + " (ReqItemId, ReqSourceId); R-NULL0"),
    "item_count": D("Number of items.", proof=QD + " (ReqItemCount, ReqSourceCount)"),
})
tab("quest_req_goal", "Creature, gameobject and spell objectives of a quest, at the same index j (D9b).")
cols("quest_req_goal", {
    "quest_id": D("Quest.", proof=QD),
    "slot": D("Index of the objective.", values="1..4", proof="CHECK of the model"),
    "creature_id": D("Creature to kill or to target (original `ReqCreatureOrGOId` > 0).", null="not a creature",
                     proof=QD + " (ReqCreatureOrGOId: > 0 creature); R-SIGN"),
    "gameobject_id": D("Gameobject to use (original `ReqCreatureOrGOId` < 0).", null="not a gameobject",
                       proof=QD + " (< 0 gameobject); R-SIGN"),
    "target_count": D("Required number of targets.", proof=QD + " (ReqCreatureOrGOCount)"),
    "spell_cast_id": D("Spell to cast on the target (the objective counts on the cast, not on death).", null="none",
                       proof=QD + ":307 (ReqSpell); R-NULL0"),
    "objective_text": D("Text of the objective in the quest log: " + TEXT_EN + ".", null="default text of the client",
                        proof=QD + " (ObjectiveText); R-EMPTY"),
})
tab("quest_reward_item", "Reward items: given outright (`fixed`) or by choice (`choice`).")
cols("quest_reward_item", {
    "quest_id": D("Quest.", proof=QD),
    "reward_kind": D("Original list.", values="`fixed` (RewItemId 1..4), `choice` (RewChoiceItemId 1..6)", proof="source of the model"),
    "slot": D("Rank in the list.", values="1..4 (`fixed`), 1..6 (`choice`)", proof="CHECK of the model"),
    "item_id": D("Item.", null="slot that carries only a count", proof=QD + "; R-NULL0"),
    "item_count": D("Number of items.", proof=QD),
})
tab("quest_reward_reputation", "Reputations given when the quest is turned in (`RewRep*1..5`).")
cols("quest_reward_reputation", {
    "quest_id": D("Quest.", proof=QD),
    "slot": D("Rank of the reward; bit (slot − 1) of `RewFactionFlags` = without spillover.", values="1..5", proof="w:Entities/Player.cpp:7495"),
    "faction_id": D("Rewarded faction.", values=DBC.format("Faction.dbc") + "; 0 = none", proof="sFactionStore"),
    "value_id": D("Tabulated reward (3.3.5a): column of `QuestFactionReward.dbc` (negative = second row), used when "
                  "`value` is 0.", proof="w:Entities/Player.cpp:7499-7511; w:Quests/QuestHandler.cpp:328"),
    "value": D("Reputation given, in hundredths of a point (3.3.5a unit, a single unit: D36). The 1.12 / 2.4.3 core divides "
               "by 100 (inverse of R-REP-X100).", unit="hundredths of a reputation point",
               proof="w:Entities/Player.cpp:7491-7493 (RewRepValue / 100); D36, R-REP-X100"),
    "max_value": D("Reputation the quest gives no gain beyond (2.4.3 / 3.3.5a): the gain stops at this value; 0 is a "
                   "real cap (neutral, e.g. quest 10870), 42999 (the top of Exalted) sets none.",
                   unit="reputation points", proof="w:Entities/Player.cpp:7493 (RewMaxRepValue)"),
})
tab("quest_emote", "Emotes played by the quest giver at the different steps of the quest dialogue.")
cols("quest_emote", {
    "quest_id": D("Quest.", proof=QD),
    "phase": D("Step of the dialogue.", values="`details` (presentation, 1..4), `offer_reward` (turn-in, 1..4), `incomplete` "
               "(return without having finished, 1), `complete` (end, 1)", proof="source of the model"),
    "slot": D("Rank of the emote in the step.", values="1..4", proof="CHECK of the model"),
    "emote_id": D("Emote.", values=DBC.format("Emotes.dbc"), proof=QD + " (DetailsEmote, OfferRewardEmote, …)"),
    "delay_ms": D("Delay before the emote, relayed to the client.", unit="ms (client unit)", proof=QD + " (…EmoteDelay)"),
})
for _t, _k, _w in (("creature_quest", "creature_id", "creature"), ("gameobject_quest", "gameobject_id", "gameobject")):
    tab(_t, f"Quests a {_w} gives (`start`, `*_questrelation`) or takes back (`end`, `*_involvedrelation`).")
    cols(_t, {
        _k: D(f"Giver or receiver ({_w}).", proof=f"{_w}_questrelation.id / *_involvedrelation.id"),
        "quest_id": D("Quest.", proof="*_questrelation.quest / *_involvedrelation.quest"),
        "role": D("Role.", values="`start` (gives the quest), `end` (takes it back)", proof="source of the model"),
    })
del _t, _k, _w
tab("areatrigger_quest", "Area trigger that completes the exploration objective of a quest.")
cols("areatrigger_quest", {
    "areatrigger_id": D("Area trigger.", values=DBC.format("AreaTrigger.dbc"), proof="areatrigger_involvedrelation.id (sAreaTriggerStore)"),
    "quest_id": D("Completed quest.", proof="areatrigger_involvedrelation.quest"),
})
tab("quest_poi", "Quest objective areas shown on the map (3.3.5a; 1.12 rows not read, R-UNREAD). Header of an "
    "ordered list: a version = its attributes + its whole polygon (D25).")
cols("quest_poi", {
    "quest_id": D("Quest.", proof="w:Globals/ObjectMgr.cpp:8560"),
    "poi_id": D("Number of the area in the quest.", proof="quest_poi.poiId"),
    "objective_index": D("Objective of the quest the area is about, relayed to the client; -1 = turn-in area (convention of the "
                         "3.3.5a client).", proof="quest_poi.objIndex (int)"),
    "map_id": D("Map.", values=DBC.format("Map.dbc"), proof="quest_poi.mapId"),
    "area_id": D("Zone of the world map.", values=DBC.format("WorldMapArea.dbc"), proof="quest_poi.mapAreaId"),
    "floor_id": D("Floor of the map (multi-level zones); 0 = none.", proof="w:Globals/ObjectMgr.cpp:8583"),
    "unk_3": D("Value relayed to the client.", proof="w:Globals/ObjectMgr.cpp:8584",
               unknown="named `unk3` in the sources and the core: meaning not established"),
    "unk_4": D("Value relayed to the client.", proof="w:Globals/ObjectMgr.cpp:8585",
               unknown="named `unk4` in the sources and the core: meaning not established"),
})
tab("quest_poi_point", "Vertices of the polygon of an objective area, in order.")
cols("quest_poi_point", {
    "quest_id": D("Quest (with `poi_id` and `expansion_mask`: the version of `quest_poi`).", proof="quest_poi_points.questId"),
    "poi_id": D("Objective area.", proof="quest_poi_points.poiId"),
    "point_index": D("Rank of the vertex (order of the original rows: the table had no key).", values=">= 0", proof="D25"),
    "x": D("X coordinate of the vertex.", unit="yards (integer)", proof="quest_poi_points.x"),
    "y": D("Y coordinate of the vertex.", unit="yards (integer)", proof="quest_poi_points.y"),
})


# =================================================================================================
# 7. Loot
# =================================================================================================
LOOT_TYPES = ("`creature`, `disenchant`, `fishing`, `gameobject`, `item`, `mail`, `milling` (w), `pickpocketing`, "
              "`prospecting` (t/w), `reference`, `skinning`, `spell` (w; v not read): the original `*_loot_template` table")
LM = "w:Loot/LootMgr.cpp (LootTemplate, LoadLootTable)"
tab("loot_reference", "Identity of the reference loot tables (`reference_loot_template`), called by other loots "
    "(D27).")
col("loot_reference", "id", "Identifier of the reference (content in `loot_item` with `loot_type = 'reference'`).",
    proof="reference_loot_template.entry")
tab("loot_reference_name", "Name of a reference table (for humans), per expansion.")
cols("loot_reference_name", {
    "loot_reference_id": D("Named reference.", proof="reference_loot_template_names.entry"),
    "name": D("Name of the reference.", proof="reference_loot_template_names.name"),
})
_loot = {
    "loot_type": D("Kind of loot, i.e. the original table.", values=LOOT_TYPES, proof="D9, D27"),
    "loot_id": D("Identifier of the loot within its kind: `loot_id` of the creature or gameobject template, `disenchant_loot_id` "
                 "of the item, zone id (fishing), spell id, reference id…", proof="*_loot_template.entry"),
    "chance": D("Chance of the entry (absolute value of `ChanceOrQuestChance`). Outside a group: independent draw; in a "
                "group: the chances add up (<= 100) and the entries at 0 share the rest equally.",
                unit="percentage", values=">= 0, " + F32, proof=LM + "; R-SIGN"),
    "needs_quest": D("1 = quest item, visible only to the players who need it (original negative chance).",
                     values="0, 1", proof="R-SIGN (ChanceOrQuestChance < 0)"),
    "group_id": D("Draw group: only one entry per group is given; 0 = no group (independent draw).",
                  proof=LM + " (groupid)"),
    "max_count": D("Maximum number of copies (item entry) or number of draws of the reference.", proof=LM + " (maxcount)"),
    "condition_id": D("Condition for the entry to be drawn or visible.", null=COND_NULL, proof="*_loot_template.condition_id; R-COND"),
    "comment": D("Free comment.", null="none", proof="*_loot_template.comments; R-EMPTY"),
}
tab("loot_item", "Unified loot (D9, D27): one row = one possible item of a loot. The sum of the chances per (loot, group) "
    "is checked per expansion by the auditor.")
cols("loot_item", {
    **{k: _loot[k] for k in ("loot_type", "loot_id", "chance", "needs_quest", "group_id", "condition_id", "comment")},
    "item_id": D("Given item.", proof="*_loot_template.item"),
    "min_count": D("Minimum number of copies (original `mincountOrRef` >= 0).", values=">= 0", proof="R-SIGN"),
    "max_count": D("Maximum number of copies.", proof=LM + " (maxcount)"),
})
tab("loot_reference_link", "Calls of a reference table from a loot (D27): the reference is drawn `max_count` times.")
cols("loot_reference_link", {
    **{k: _loot[k] for k in ("loot_type", "loot_id", "group_id", "condition_id")},
    "loot_reference_id": D("Called reference (original −`mincountOrRef`).", proof="R-SIGN; D27"),
    "occurrence": D("Rank of the call when the same reference is called twice by the same loot (canonical order).",
                    values=">= 0", proof="D20 (A2); R-LOOTREF"),
    "chance": D("Chance to call the reference (same group rule as `loot_item.chance`).", unit="percentage",
                values=">= 0", proof=LM + "; R-SIGN"),
    "needs_quest": D("1 = call reserved for the players who need it (original negative chance).", values="0, 1", proof="R-SIGN"),
    "max_count": D("Number of draws of the reference.", proof=LM + " (maxcount)"),
    "comment": D("Free comment.", null="none", proof="*_loot_template.comments; R-EMPTY"),
    "placeholder_item_id": D("`item` value of the original reference row: LootMgr reads it for a grouped reference "
                             "(IsItemAlreadyIn in the equal-chance draw, HasQuestForItem for the sparkle of a chest).",
                             null="equal to the id of the reference (usual case, R-LOOTREF)",
                             proof="v:Loot/LootMgr.cpp:2751, 2788; t:Loot/LootMgr.cpp:2789, 2826; w:Loot/LootMgr.cpp:2921, 2958"),
})
del _loot


# =================================================================================================
# 8. Vendors and trainers
# =================================================================================================
tab("vendor_list", "Identity of the vendor lists (D9a): shared lists (`npc_vendor_template`, id kept) and personal "
    "lists (`npc_vendor`, id = 1,000,000 + entry of the creature, R-LIST).")
col("vendor_list", "id", "Identifier of the list.", values="id in `npc_vendor_template`, or 1,000,000 + creature entry "
    "(`meta_id_range`)", proof="D9a, R-LIST")
tab("vendor_list_item", "Items of a vendor list.")
cols("vendor_list_item", {
    "vendor_list_id": D("List.", proof="npc_vendor.entry / npc_vendor_template.entry; R-LIST"),
    "item_id": D("Sold item.", proof="w:Globals/ObjectMgr.cpp:10160"),
    "extended_cost": D("Extended cost (honor, arena, items, 2.4.3 / 3.3.5a); 0 = money price only (and always 0 in 1.12).",
                       values=DBC.format("ItemExtendedCost.dbc"), proof="w:Globals/ObjectMgr.cpp:10160 (ExtendedCost)"),
    "max_count": D("Limited stock; 0 = unlimited.", proof="w:Globals/ObjectMgr.cpp:10160 (maxcount)"),
    "restock_sec": D("Restock delay of a limited stock.", unit="s", proof="w:Globals/ObjectMgr.cpp:10183 (incrtime)"),
    "slot": D("Display order in the list (the cores read the list `ORDER BY slot`).", proof="w:Globals/ObjectMgr.cpp:10160"),
    "condition_id": D("Condition for the item to be offered.", null=COND_NULL, proof="w:Globals/ObjectMgr.cpp:10160; R-COND"),
    "comment": D("Free comment.", null="none", proof="npc_vendor.comments"),
})
tab("creature_vendor_list", "Vendor lists of a creature: its personal list and/or a shared list (D9a, a "
    "creature can have both).")
cols("creature_vendor_list", {
    "creature_id": D("Vendor.", proof="npc_vendor.entry, creature_template.VendorTemplateId"),
    "vendor_list_id": D("Sold list.", proof="D9a"),
})
tab("trainer_list", "Identity of the trainer spell lists (D9a): shared (`npc_trainer_template`) and personal "
    "(`npc_trainer`, id = 1,000,000 + entry, R-LIST).")
col("trainer_list", "id", "Identifier of the list.", values="id in `npc_trainer_template`, or 1,000,000 + creature entry",
    proof="D9a, R-LIST")
tab("trainer_list_spell", "Spells taught by a trainer list.")
cols("trainer_list_spell", {
    "trainer_list_id": D("List.", proof="w:Globals/ObjectMgr.cpp:9963"),
    "spell_id": D("Taught spell (learning spell).", proof="w:Globals/ObjectMgr.cpp:9963"),
    "spell_cost": D("Price of the training.", unit=COPPER, proof="npc_trainer.spellcost"),
    "required_skill": D("Required skill.", values=DBC.format("SkillLine.dbc") + "; 0 = none", proof="npc_trainer.reqskill"),
    "required_skill_value": D("Required skill value.", proof="npc_trainer.reqskillvalue"),
    "required_level": D("Required level.", proof="npc_trainer.reqlevel"),
    "required_ability_1": D("First spell the player must know.", null="none", proof="w:Entities/Player.cpp:4741-4742; R-NULL0"),
    "required_ability_2": D("Second required spell.", null="none", proof="w:Entities/Player.cpp:4741-4742; R-NULL0"),
    "required_ability_3": D("Third required spell.", null="none", proof="w:Entities/Player.cpp:4741-4742; R-NULL0"),
    "condition_id": D("Condition for the spell to be offered.", null=COND_NULL, proof="npc_trainer.condition_id; R-COND"),
})
tab("creature_trainer_list", "Spell lists of a trainer: personal and/or shared (D9a).")
cols("creature_trainer_list", {
    "creature_id": D("Trainer.", proof="npc_trainer.entry, creature_template.TrainerTemplateId"),
    "trainer_list_id": D("Taught list.", proof="D9a"),
})


# =================================================================================================
# 9. World, instances, battlegrounds, events
# =================================================================================================
tab("instance_template", "Server parameters of the instances (instance map), per expansion.")
cols("instance_template", {
    "map_id": D("Instance map.", values=DBC.format("Map.dbc"), proof="instance_template.map (sMapStore)"),
    "parent_map_id": D("Parent instance when the entrance is inside another instance (not a continent); 0 = none.",
                       values=DBC.format("Map.dbc"), proof="instance_template.parent (comment of the member)"),
    "level_min": D("Minimum entry level; 0 = none.", proof="instance_template.levelMin"),
    "level_max": D("Maximum entry level; 0 = none.", proof="instance_template.levelMax"),
    "max_players": D("Maximum number of players (1.12 / 2.4.3; 3.3.5a reads it in MapDifficulty.dbc); 0 = value of the client.",
                     proof="instance_template.maxPlayers (v/t)"),
    "reset_delay_days": D("Reset delay of the instance (1.12 / 2.4.3; 3.3.5a: MapDifficulty.dbc); 0 = no "
                          "periodic reset.", unit="days", proof="instance_template.reset_delay (factors=*DAY)"),
    "mount_allowed": D("1 = mounts allowed in the instance.", values="0, 1", proof="instance_template.mountAllowed"),
})
tab("instance_ghost_entrance", "Ghost entrance of an instance (where the ghost of a player who died inside reappears): read by the "
    "1.12 core only; 2.4.3 / 3.3.5a read it in Map.dbc, hence no row for them (restored by D39).")
cols("instance_ghost_entrance", {
    "map_id": D("Instance map.", values=DBC.format("Map.dbc"), proof="instance_template.map"),
    "ghost_map_id": D("Map of the ghost entrance (0 is a valid map: Eastern Kingdoms).", values=DBC.format("Map.dbc"),
                      proof="instance_template.ghostEntranceMap (v); D39"),
    "pos_x": D("X coordinate of the ghost entrance.", unit="yards", values=F32, proof="instance_template.ghostEntranceX (v)"),
    "pos_y": D("Y coordinate of the ghost entrance.", unit="yards", values=F32, proof="instance_template.ghostEntranceY (v)"),
})
tab("instance_access", "Access rules of an instance per (map, difficulty): read by the LFG of the 3.3.5a core "
    "(`access_requirement`). The locks of the portals stay on `areatrigger_teleport_version` (D9c).")
cols("instance_access", {
    "map_id": D("Instance map.", values=DBC.format("Map.dbc"), proof="access_requirement.mapId (w)"),
    "difficulty": D("Difficulty of the map.", values="3.3.5a `enum Difficulty`: dungeon 0 normal, 1 heroic; raid 0 = 10 "
                    "players, 1 = 25, 2 = 10 heroic, 3 = 25 heroic", proof="access_requirement.difficulty"),
    "level_min": D("Minimum level.", proof="access_requirement.level_min"),
    "level_max": D("Maximum level; 0 = none.", proof="access_requirement.level_max"),
    "item_level": D("Required average item level; 0 = none.", proof="access_requirement.item_level"),
    "item_id": D("Required item.", null="none", proof="access_requirement.item; R-NULL0"),
    "item_2_id": D("Second required item (either one).", null="none", proof="access_requirement.item2; R-NULL0"),
    "quest_done_alliance_id": D("Quest the Alliance players must have turned in.", null="none",
                                proof="access_requirement.quest_done_A; R-NULL0"),
    "quest_done_horde_id": D("Quest the Horde players must have turned in.", null="none",
                             proof="access_requirement.quest_done_H; R-NULL0"),
    "completed_achievement_id": D("Required achievement (no FK: achievements are client data).",
                                  values=DBC.format("Achievement.dbc"), null="none", proof="access_requirement.completed_achievement; R-NULL0"),
    "quest_failed_text": D("Message shown when the required quest is missing.", null="none", proof="access_requirement.quest_failed_text"),
    "comment": D("Free comment.", null="none", proof="access_requirement.comment"),
})
tab("instance_encounter", "Identity of the instance encounters (DungeonEncounter.dbc).")
col("instance_encounter", "id", "Identifier of the encounter (id in `DungeonEncounter.dbc`).", proof="instance_dungeon_encounters.Id")
tab("instance_encounter_version", "Instance encounter, per expansion: copy of DungeonEncounter.dbc (`instance_dungeon_encounters`) "
    "and credit of the encounter (`instance_encounters`, merged by D9).")
cols("instance_encounter_version", {
    "instance_encounter_id": D("Described encounter.", proof="instance_dungeon_encounters.Id"),
    "map_id": D("Map of the encounter.", values=DBC.format("Map.dbc"), proof="DungeonEncounter.m_mapID"),
    "difficulty": D("Difficulty of the map.", values="`enum Difficulty` of the core", proof="DungeonEncounter.m_difficulty"),
    "encounter_data": D("Order of the encounter in the instance (`m_orderIndex`).", proof="DungeonEncounter.m_orderIndex"),
    "encounter_index": D("Bit of the encounter in the mask of completed encounters of the instance (`m_Bit`).",
                         values="0..31", proof="DungeonEncounter.m_Bit; w:Maps/MapPersistentStateMgr.cpp:310-333"),
    "complete_worldstate_id": D("World state set when the encounter is completed (field of DungeonEncounter).",
                                proof="DungeonEncounter.m_CompleteWorldStateID"),
    "name": D("Name of the encounter: " + TEXT_EN + ".", proof="DungeonEncounter.m_name_lang"),
    "spell_icon_id": D("Icon of the encounter.", values=DBC.format("SpellIcon.dbc"), proof="DungeonEncounter.m_spellIconID"),
    "credit_type": D("What completes the encounter.", values="`EncounterCreditType`: 0 kill a creature, 1 cast a spell, "
                     "2 script", null="no `instance_encounters` row: the encounter is not credited automatically",
                     proof="instance_encounters.creditType"),
    "credit_entry": D("Creature to kill or spell to cast, depending on `credit_type`.", null="same as `credit_type`",
                      proof="instance_encounters.creditEntry (sCreatureStorage, sSpellTemplate)"),
    "last_encounter_dungeon": D("LFG dungeon completed by this encounter (last encounter); 0 = none.",
                                null="same as `credit_type`", proof="w:Maps/MapPersistentStateMgr.cpp:336-339"),
})
tab("areatrigger_teleport", "Identity of the teleport triggers (instance portals, entrances).")
col("areatrigger_teleport", "id", "Identifier of the area trigger.", values=DBC.format("AreaTrigger.dbc"), proof="areatrigger_teleport.id")
tab("areatrigger_teleport_version", "Destination and prerequisites of a teleport trigger, per expansion (the access locks "
    "of the portals live here, D9c).")
cols("areatrigger_teleport_version", {
    "areatrigger_teleport_id": D("Trigger.", proof="areatrigger_teleport.id"),
    "name": D("Name (for humans).", null="none", proof="areatrigger_teleport.name"),
    "required_level": D("Required level; 0 = none.", proof="areatrigger_teleport.required_level"),
    "required_item_id": D("Required item (key).", null="none", proof="areatrigger_teleport.required_item; R-NULL0"),
    "required_item_2_id": D("Second accepted item.", null="none", proof="areatrigger_teleport.required_item2; R-NULL0"),
    "heroic_key_id": D("Required heroic key (2.4.3 / 3.3.5a).", null="none", proof="areatrigger_teleport.heroic_key; R-NULL0"),
    "heroic_key_2_id": D("Second accepted heroic key.", null="none", proof="areatrigger_teleport.heroic_key2; R-NULL0"),
    "required_quest_id": D("Quest that must have been turned in.", null="none", proof="areatrigger_teleport.required_quest_done; R-NULL0"),
    "required_quest_heroic_id": D("Quest that must have been turned in for the heroic mode.", null="none",
                                  proof="areatrigger_teleport.required_quest_done_heroic; R-NULL0"),
    "target_map_id": D("Destination map.", values=DBC.format("Map.dbc"), proof="areatrigger_teleport.target_map"),
    "target_x": D("Destination X coordinate.", unit="yards", values=F32, proof="areatrigger_teleport.target_position_x"),
    "target_y": D("Destination Y coordinate.", unit="yards", values=F32, proof="areatrigger_teleport.target_position_y"),
    "target_z": D("Destination Z coordinate.", unit="yards", values=F32, proof="areatrigger_teleport.target_position_z"),
    "target_orientation": D("Orientation on arrival.", unit="radians", values=F32, proof="areatrigger_teleport.target_orientation"),
    "condition_id": D("Additional condition.", null=COND_NULL, proof="areatrigger_teleport.condition_id; R-COND"),
    "failed_text": D("Message on failure (1.12 / 2.4.3).", null="default message", proof="areatrigger_teleport.status_failed_text"),
})
tab("areatrigger_tavern", "Inn area triggers (rest area).")
cols("areatrigger_tavern", {
    "areatrigger_id": D("Area trigger.", values=DBC.format("AreaTrigger.dbc"), proof="areatrigger_tavern.id (sAreaTriggerStore)"),
    "name": D("Name (for humans).", null="none", proof="areatrigger_tavern.name"),
})
tab("world_safe_loc", "Identity of the safe locations (graveyards, battleground starting points).")
col("world_safe_loc", "id", "Identifier of the location (id in `WorldSafeLocs.dbc`, or a server-specific location).", proof="world_safe_locs.id")
tab("world_safe_loc_version", "Safe location, per expansion.")
cols("world_safe_loc_version", {
    "world_safe_loc_id": D("Described location.", proof="world_safe_locs.id"),
    "map_id": D("Map.", values=DBC.format("Map.dbc"), proof="world_safe_locs.map"),
    "pos_x": D("X coordinate.", unit="yards", values=F32, proof="world_safe_locs.x"),
    "pos_y": D("Y coordinate.", unit="yards", values=F32, proof="world_safe_locs.y"),
    "pos_z": D("Z coordinate.", unit="yards", values=F32, proof="world_safe_locs.z"),
    "orientation": D("Orientation.", unit="radians", values=F32, proof="world_safe_locs.o"),
    "name": D("Name (for humans).", null="none", proof="world_safe_locs.name"),
})
tab("graveyard_zone", "Graveyards usable from a zone or a map, per team.")
cols("graveyard_zone", {
    "world_safe_loc_id": D("Graveyard (safe location).", proof="game_graveyard_zone.id"),
    "ghost_zone_id": D("Zone (`link_kind` 0, id in AreaTable.dbc) or map (`link_kind` 1, id in Map.dbc) served.",
                       proof="w:Globals/GraveyardManager.cpp:149-161, :205-207"),
    "link_kind": D("Kind of `ghost_zone_id`.", values="0 zone (GRAVEYARD_AREALINK), 1 map (GRAVEYARD_MAPLINK)",
                   proof="w:Globals/GraveyardManager.h:41-42"),
    "faction": D("Team that can use the graveyard.", values="469 Alliance, 67 Horde, 0 both (`Team`)",
                 proof="game_graveyard_zone.faction (casts=Team)"),
})
tab("battleground_template", "Identity of the battlegrounds and arenas (battleground type).")
col("battleground_template", "id", "Battleground type.", values="`BattleGroundTypeId` of the core (1 Alterac Valley, 2 Warsong Gulch, 3 Arathi Basin…)",
    proof="battleground_template.id (casts=BattleGroundTypeId)")
tab("battleground_template_version", "Parameters of a battleground, per expansion.")
cols("battleground_template_version", {
    "battleground_template_id": D("Battleground.", proof="battleground_template.id"),
    "min_players_per_team": D("Minimum players per team to start.", proof="battleground_template.MinPlayersPerTeam"),
    "max_players_per_team": D("Maximum players per team.", proof="battleground_template.MaxPlayersPerTeam"),
    "min_level": D("Minimum level (1.12 / 2.4.3; 3.3.5a: PvPDifficulty.dbc).", proof="battleground_template.MinLvl (v/t)"),
    "max_level": D("Maximum level (1.12 / 2.4.3).", proof="battleground_template.MaxLvl (v/t)"),
    "alliance_start_loc_id": D("Starting point of the Alliance.", null="none", proof="battleground_template.AllianceStartLoc; R-NULL0"),
    "horde_start_loc_id": D("Starting point of the Horde.", null="none", proof="battleground_template.HordeStartLoc; R-NULL0"),
    "start_max_dist": D("Maximum distance from the starting point during the preparation.", unit="yards", values=F32,
                        proof="w:BattleGround/BattleGroundMgr.cpp:560"),
    "player_skin_loot_id": D("Loot reference of the body of a dead enemy player when it is looted (insignias, Alterac); "
                             "not skinning.", null="none",
                             proof="w:BattleGround/BattleGroundMgr.cpp:562; R-NULL0"),
})
tab("battlemaster", "Battlemasters: creature → offered battleground.")
cols("battlemaster", {
    "creature_id": D("Battlemaster.", proof="battlemaster_entry.entry"),
    "battleground_template_id": D("Offered battleground.", proof="battlemaster_entry.bg_template"),
})
tab("battleground_event", "Names of the battleground events (pairs of indexes used by `creature_battleground` "
    "and `gameobject_battleground`).")
cols("battleground_event", {
    "map_id": D("Map of the battleground.", values=DBC.format("Map.dbc"), proof="battleground_events.map"),
    "event_1": D("First event index.", proof="w:BattleGround/BattleGroundMgr.cpp:1340"),
    "event_2": D("Second event index.", proof="w:BattleGround/BattleGroundMgr.cpp:1340"),
    "description": D("Description (for humans).", null="none", proof="battleground_events.description"),
})
tab("game_tele", "Destinations of the `.tele` command. The identifiers collide between expansions: one version "
    "per expansion, without remap.")
cols("game_tele", {
    "id": D("Identifier (specific to each expansion).", proof="game_tele.id"),
    "name": D("Name of the destination (argument of `.tele`).", proof="game_tele.name"),
    "map_id": D("Map.", values=DBC.format("Map.dbc"), proof="game_tele.map"),
    "pos_x": D("X coordinate.", unit="yards", values=F32, proof="game_tele.position_x"),
    "pos_y": D("Y coordinate.", unit="yards", values=F32, proof="game_tele.position_y"),
    "pos_z": D("Z coordinate.", unit="yards", values=F32, proof="game_tele.position_z"),
    "orientation": D("Orientation.", unit="radians", values=F32, proof="game_tele.orientation"),
})
tab("game_weather", "Weather probabilities of a zone, per season (normalized per season, D9).")
cols("game_weather", {
    "zone_id": D("Zone.", values=DBC.format("AreaTable.dbc"), proof="game_weather.zone"),
    "season": D("Season.", values="`spring`, `summer`, `fall`, `winter`", proof="game_weather.*_rain_chance"),
    "rain_chance": D("Chance of rain.", unit="percentage", proof="game_weather.<season>_rain_chance"),
    "snow_chance": D("Chance of snow.", unit="percentage", proof="game_weather.<season>_snow_chance"),
    "storm_chance": D("Chance of storm.", unit="percentage", proof="game_weather.<season>_storm_chance"),
})
tab("taxi_shortcut", "Shortcuts of gryphon flights: number of takeoff and landing nodes of a path.")
cols("taxi_shortcut", {
    "path_id": D("Flight path.", values=DBC.format("TaxiPath.dbc"), proof="w:Globals/ObjectMgr.cpp:7001"),
    "takeoff_node": D("Length of the takeoff, in number of nodes of the path.", values="< number of nodes of the path",
                      proof="w:Globals/ObjectMgr.cpp:7024-7045"),
    "landing_node": D("Length of the landing, in number of nodes of the path.", values="< number of nodes of the path",
                      proof="w:Globals/ObjectMgr.cpp:7025-7045"),
    "comment": D("Free comment.", null="none", proof="taxi_shortcuts.comments"),
})
tab("transport", "Transports (ships, zeppelins): gameobject of transport type and duration of a round trip.")
cols("transport", {
    "gameobject_id": D("Gameobject template of the transport.", proof="w:Entities/Transports.cpp:43"),
    "name": D("Name (for humans).", null="none", proof="transports.name"),
    "period_ms": D("Duration of a full round trip of the route.", unit="ms", proof="w:Entities/Transports.cpp:66-93 (pathTime)"),
})
GE = "w:GameEvents/GameEventMgr.h:33-62"
tab("game_event", "Identity of the game events (holidays, Darkmoon Faire, rotations).")
col("game_event", "id", "Identifier of the event.", proof="w:GameEvents/GameEventMgr.cpp:107")
tab("game_event_version", "Scheduling of a game event, per expansion (`game_event` + `game_event_time`, D9).")
cols("game_event_version", {
    "game_event_id": D("Event.", proof="w:GameEvents/GameEventMgr.cpp:107"),
    "schedule_type": D("Scheduling mode.", values="`GameEventScheduleType`: 0 server side, 1 dates, 2..4 Darkmoon "
                       "Faire, 5..10 building of the Faire, 11 yearly, 12 Lunar New Year, 13 Easter", proof=GE),
    "occurrence_min": D("Interval between two occurrences.", unit="minutes", proof=GE + " (occurence)"),
    "length_min": D("Duration of an occurrence (1440 = daily, 10080 = weekly for the rotations).", unit="minutes",
                    proof=GE + " (length); w:World/World.cpp:2505-2507"),
    "holiday_id": D("Associated client holiday.", values="`HolidayIds` of the core; " + DBC.format("Holidays.dbc") + "; 0 = none",
                    proof=GE + " (holiday_id)"),
    "linked_to": D("Event that must be active for this one to start; 0 = none.", proof="w:GameEvents/GameEventMgr.cpp:800"),
    "event_group": D("Rotation group (2.4.3 / 3.3.5a): at each daily or weekly reset, the core chooses "
                     "one event of the group; 0 = none.", proof="w:World/World.cpp:2499-2520"),
    "start_time": D("Start of the first occurrence.", values="'YYYY-MM-DD hh:mm:ss'", null="no `game_event_time` row",
                    proof="game_event_time.start_time"),
    "end_time": D("End of the scheduling.", values="'YYYY-MM-DD hh:mm:ss'", null="no `game_event_time` row",
                  proof="game_event_time.end_time"),
    "description": D("Description (for humans).", null="none", proof="game_event.description"),
})
for _t, _g, _w in (("game_event_creature", "guid", "Creature"), ("game_event_gameobject", "guid", "Gameobject")):
    tab(_t, f"{_w} spawns that appear (or disappear) during an event.")
    cols(_t, {
        _g: D(f"{_w} spawn.", proof=f"{_t}.guid"),
        "game_event_id": D("Event (original absolute value).", proof=f"{_t}.event; R-SIGN"),
        "despawn": D("1 = the spawn disappears during the event (original negative event); 0 = it appears.",
                     values="0, 1", proof=f"{_t}.event < 0; R-SIGN"),
    })
del _t, _g, _w
tab("game_event_creature_data", "Changes applied to a creature spawn during an event.")
cols("game_event_creature_data", {
    "guid": D("Spawn.", proof="game_event_creature_data.guid"),
    "game_event_id": D("Event.", proof="game_event_creature_data.event"),
    "creature_id": D("Replacement template.", null="template unchanged", proof="game_event_creature_data.entry_id; R-NULL0"),
    "display_id": D("Replacement 3D model; 0 = unchanged.", values=DBC.format("CreatureDisplayInfo.dbc"), proof="game_event_creature_data.modelid"),
    "equipment_id": D("Replacement equipment.", null="unchanged", proof="game_event_creature_data.equipment_id; R-NULL0, R-EQUIP"),
    "spell_start_id": D("Spell cast on the spawn at the start of the event.", null="none", proof="game_event_creature_data.spell_start; R-NULL0"),
    "spell_end_id": D("Spell cast at the end of the event.", null="none", proof="game_event_creature_data.spell_end; R-NULL0"),
    "vendor_list_id": D("Vendor list during the event (2.4.3 only).", null="unchanged", proof="game_event_creature_data.vendor_id (t)"),
})
tab("game_event_quest", "Quests available only during an event.")
cols("game_event_quest", {
    "quest_id": D("Quest.", proof="game_event_quest.quest"),
    "game_event_id": D("Event.", proof="game_event_quest.event"),
})
tab("game_event_mail", "Mails sent to the players at the start of an event.")
cols("game_event_mail", {
    "game_event_id": D("Event.", proof="game_event_mail.event"),
    "race_mask": D("Recipient races (part of the key).", values=FLAGS + "; bit = race id − 1", proof="registry game_event_mail.race_mask"),
    "quest_id": D("Quest the player must have turned in; 0 = none (part of the key, hence not NULL).",
                  proof="game_event_mail.quest"),
    "mail_template_id": D("Sent mail.", values=DBC.format("MailTemplate.dbc"), proof="game_event_mail.mailTemplateId (sMailTemplateStore)"),
    "sender_creature_id": D("Sender NPC.", proof="game_event_mail.senderEntry"),
})


# =================================================================================================
# 10. Players, pets, reputations, vehicles, achievements, LFG
# =================================================================================================
RACE = "`enum Races`: 1 human, 2 orc, 3 dwarf, 4 night elf, 5 undead, 6 tauren, 7 gnome, 8 troll, 10 blood elf (t/w), 11 draenei (t/w)"
CLASS = "`enum Classes`: 1 warrior, 2 paladin, 3 hunter, 4 rogue, 5 priest, 6 death knight (w), 7 shaman, 8 mage, 9 warlock, 11 druid"
tab("player_level_xp", "Experience per player level (`player_xp_for_level` + `exploration_basexp`, D9).")
cols("player_level_xp", {
    "level": D("Level (0 exists in `exploration_basexp`).", values="0..255", proof="player_xp_for_level.lvl / exploration_basexp.level"),
    "xp_for_next_level": D("Experience needed to reach the next level.", unit="experience points",
                           null="no `player_xp_for_level` row for this level", proof="player_xp_for_level.xp_for_next_level"),
    "exploration_base_xp": D("Base experience of discovering a zone of this level.", unit="experience points",
                             null="no `exploration_basexp` row for this level", proof="exploration_basexp.basexp"),
})
tab("player_classlevelstats", "Base health and mana of the players per class and level.")
cols("player_classlevelstats", {
    "unit_class": D("Class.", values=CLASS, proof="player_classlevelstats.class (sChrClassesStore)"),
    "level": D("Level.", proof="player_classlevelstats.level"),
    "base_health": D("Base health.", proof="player_classlevelstats.basehp"),
    "base_mana": D("Base mana.", proof="player_classlevelstats.basemana"),
})
tab("player_levelstats", "Base attributes of the players per race, class and level.")
cols("player_levelstats", {
    "race": D("Race.", values=RACE, proof="player_levelstats.race (sChrRacesStore)"),
    "unit_class": D("Class.", values=CLASS, proof="player_levelstats.class"),
    "level": D("Level.", proof="player_levelstats.level"),
    "strength": D("Strength.", proof="player_levelstats.str"), "agility": D("Agility.", proof="player_levelstats.agi"),
    "stamina": D("Stamina.", proof="player_levelstats.sta"), "intellect": D("Intellect.", proof="player_levelstats.inte"),
    "spirit": D("Spirit.", proof="player_levelstats.spi"),
})
tab("player_create_info", "Starting position of a created character, per race and class.")
cols("player_create_info", {
    "race": D("Race.", values=RACE, proof="playercreateinfo.race"),
    "unit_class": D("Class.", values=CLASS, proof="playercreateinfo.class"),
    "map_id": D("Starting map.", values=DBC.format("Map.dbc"), proof="playercreateinfo.map"),
    "zone_id": D("Starting zone.", values=DBC.format("AreaTable.dbc"), proof="playercreateinfo.zone"),
    "pos_x": D("X coordinate.", unit="yards", values=F32, proof="playercreateinfo.position_x"),
    "pos_y": D("Y coordinate.", unit="yards", values=F32, proof="playercreateinfo.position_y"),
    "pos_z": D("Z coordinate.", unit="yards", values=F32, proof="playercreateinfo.position_z"),
    "orientation": D("Orientation.", unit="radians", values=F32, proof="playercreateinfo.orientation"),
})
tab("player_create_item", "Extra items given at the creation of a character (`playercreateinfo_item`, 0 rows in "
    "the 3 databases, read by the 3 cores: capability kept, D34).")
cols("player_create_item", {
    "race": D("Race of the character.", values="id in `ChrRaces.dbc` (0 refused by the core)", proof="t:Globals/ObjectMgr.cpp:3752-3779"),
    "class": D("Class of the character.", values="id in `ChrClasses.dbc`", proof="t:Globals/ObjectMgr.cpp:3786"),
    "item_id": D("Given item.", proof="t:Globals/ObjectMgr.cpp:3796"),
    "amount": D("Number of copies (0 refused by the core).", proof="t:Globals/ObjectMgr.cpp:3804"),
})
tab("faction", "Faction.dbc of 2.4.3 as the TBC core reads it from the world database (`faction_store`, its loading of the DBC "
    "is commented out); v and w read the DBC file of the client. Exact copy, raw masks of the DBC (D34).")
cols("faction", {
    "id": D("Identifier of the faction (Faction.dbc).", proof="t:Server/SQLStorages.cpp:61"),
    "reputation_list_id": D("Index in the reputation list of the player.", values="-1 = no reputation", proof="faction_store.ReputationListID"),
    **{f"base_rep_race_mask_{i}": D(f"Races of base reputation line {i} (raw mask of the DBC, bit = race - 1).",
                                    proof="t:Reputation/ReputationMgr.cpp:52-89") for i in range(1, 5)},
    **{f"base_rep_class_mask_{i}": D(f"Classes of base reputation line {i} (raw mask of the DBC, bit = class - 1).",
                                     proof="t:Reputation/ReputationMgr.cpp:52-89") for i in range(1, 5)},
    **{f"base_rep_value_{i}": D(f"Starting reputation of line {i}.", unit="reputation points",
                                proof=f"faction_store.BaseRepValue{i}") for i in range(1, 5)},
    **{f"reputation_flags_{i}": D(f"Starting reputation flags of line {i} (FactionFlags of the client, raw).",
                                  proof=f"faction_store.ReputationFlags{i}") for i in range(1, 5)},
    "team_id": D("Parent faction (reputation spillover).", values="faction id, 0 = none", proof="faction_store.Team"),
    "spillover_rate_in": D("Share of reputation received from the parent faction.", proof="faction_store.SpilloverRateIn"),
    "spillover_rate_out": D("Share of reputation passed on to the parent faction.", proof="faction_store.SpilloverRateOut"),
    "spillover_max_rank_in": D("Maximum rank reached through spillover.", proof="faction_store.SpilloverMaxRankIn"),
    "spillover_rank_unk": D("Field of the DBC without a known meaning, kept as is.", proof="faction_store.SpilloverRank_unk",
                            unknown="unnamed field of the 2.4.3 DBC"),
    "name": D("English (enUS) name of the faction (GM commands).", proof="t:Chat/Level2.cpp:1459"),
})
tab("faction_locale", "Translated names of the 2.4.3 factions (name slots 2..9 of Faction.dbc; 0 non-empty values today).")
cols("faction_locale", {"faction_id": D("Translated faction.", proof="faction_store.Entry"),
                        "name": D("Translated name.", null="no translation for this language", proof="faction_store.FactionName2..9")})
tab("area_group", "AreaGroup.dbc of 3.3.5a as the WotLK core reads it from the world database (`area_group_template`): "
    "zone groups of the spells (`spell.area_id`), chained by `next_group_id` (D34).")
cols("area_group", {
    "id": D("Identifier of the group.", proof="w:Server/SQLStorages.cpp:62"),
    **{f"area_id_{i}": D(f"Zone {i} of the group.", values=DBC.format("AreaTable.dbc") + "; 0 = empty slot",
                         proof="w:Spells/SpellMgr.cpp:2582-2591") for i in range(1, 7)},
    "next_group_id": D("Next group of the chain.", values="id in `area_group`, 0 = end", proof="w:Spells/SpellMgr.cpp:2591"),
})
tab("spell_affect", "Family masks of the spells affected by the effect of a spell (1.12 / 2.4.3, `spell_affect`, 0 rows, read "
    "by SpellMgr: capability kept, D34).")
cols("spell_affect", {
    "spell_id": D("Spell.", proof="spell_affect.entry"),
    "effect_index": D("Index of the effect.", values="0..2", proof="spell_affect.effectId"),
    "spell_family_mask": D("64-bit family mask of the affected spells.", values="64-bit mask (two's complement beyond 2^63)",
                           proof="spell_affect.SpellFamilyMask"),
})
tab("spam_record", "Expressions of the chat anti-spam filter (`spam_records`, read from the world database by the 3 cores; 0 rows).")
cols("spam_record", {"id": D("Identifier.", proof="t:World/World.cpp:2451"),
                     "record": D("Regular expression compared to the messages.", proof="t:World/World.cpp:2451")})
tab("player_create_action", "Initial action bar of a created character.")
cols("player_create_action", {
    "race": D("Race.", values=RACE, proof="playercreateinfo_action.race"),
    "unit_class": D("Class.", values=CLASS, proof="playercreateinfo_action.class"),
    "button": D("Slot of the action bar.", values="0..MAX_ACTION_BUTTONS − 1 of the core of the expansion",
                proof="playercreateinfo_action.button"),
    "action": D("Content of the button: spell, item or macro id depending on `action_type`.", proof="playercreateinfo_action.action"),
    "action_type": D("Kind of button.", values="`ActionButtonType`: 0 spell, 0x40 macro, 0x80 item", proof="w:Entities/Player.h:157-162"),
})
tab("player_create_skill", "Initial skills of a created character, per race and class masks.")
cols("player_create_skill", {
    "race_mask": D("Races concerned (part of the key).", values=FLAGS + "; bit = race id − 1", proof="registry player_create_skill.race_mask"),
    "class_mask": D("Classes concerned (part of the key).", values=FLAGS + "; bit = class id − 1", proof="registry player_create_skill.class_mask"),
    "skill_id": D("Skill.", values=DBC.format("SkillLine.dbc"), proof="w:Globals/ObjectMgr.cpp:4195"),
    "step": D("Tier of the skill (initial rank).", values="0..MAX_SKILL_STEP", proof="w:Globals/ObjectMgr.cpp:4218-4220"),
    "note": D("Free comment.", null="none", proof="playercreateinfo_skills.note"),
})
tab("player_create_spell", "Initial spells of a created character, per race and class.")
cols("player_create_spell", {
    "race": D("Race.", values=RACE, proof="playercreateinfo_spell.race"),
    "unit_class": D("Class.", values=CLASS, proof="playercreateinfo_spell.class"),
    "spell_id": D("Spell learned at creation.", proof="playercreateinfo_spell.Spell"),
    "note": D("Free comment.", null="none", proof="playercreateinfo_spell.Note"),
})
tab("pet_levelstats", "Statistics of the pets per creature and level; `creature_id` 1 = generic row of the hunter "
    "pets.")
cols("pet_levelstats", {
    "creature_id": D("Pet creature (1 = generic hunter pet).", proof="pet_levelstats.creature_entry"),
    "level": D("Level.", proof="pet_levelstats.level"),
    "health": D("Health.", proof="pet_levelstats.hp"), "mana": D("Mana.", proof="pet_levelstats.mana"),
    "armor": D("Armor.", proof="pet_levelstats.armor"), "strength": D("Strength.", proof="pet_levelstats.str"),
    "agility": D("Agility.", proof="pet_levelstats.agi"), "stamina": D("Stamina.", proof="pet_levelstats.sta"),
    "intellect": D("Intellect.", proof="pet_levelstats.inte"), "spirit": D("Spirit.", proof="pet_levelstats.spi"),
})
tab("pet_name_generation", "Syllables for generating pet names (warlock demons).")
cols("pet_name_generation", {
    "id": D("Identifier of the syllable.", proof="pet_name_generation.id"),
    "word": D("Syllable.", proof="pet_name_generation.word"),
    "creature_id": D("Pet creature concerned.", proof="pet_name_generation.entry"),
    "half": D("Half of the name: 0 = first half, 1 = second (the name = one syllable from each list).", values="0, 1",
              proof="w:Globals/ObjectMgr.cpp:8098-8101, :8184-8185"),
})
tab("pet_create_spell", "Spells given to a created pet (1.12 / 2.4.3, `petcreateinfo_spell`).")
cols("pet_create_spell", {
    "creature_id": D("Pet creature.", proof="petcreateinfo_spell.entry"),
    "slot": D("Rank of the spell.", values="1..4", proof="CHECK of the model"),
    "spell_id": D("Given spell.", proof="petcreateinfo_spell.Spell1..4"),
})
tab("reputation_reward_rate", "Reputation gain multipliers per faction.")
cols("reputation_reward_rate", {
    "faction_id": D("Faction.", values=DBC.format("Faction.dbc"), proof="reputation_reward_rate.faction"),
    "quest_rate": D("Multiplier of the quest gains; 0 = no gain.", values=F32, proof="reputation_reward_rate.quest_rate"),
    "creature_rate": D("Multiplier of the gains per killed creature; 0 = no gain.", values=F32, proof="reputation_reward_rate.creature_rate"),
    "spell_rate": D("Multiplier of the spell gains; 0 = no gain.", values=F32, proof="reputation_reward_rate.spell_rate"),
})
tab("reputation_spillover", "Spillover of a reputation gain to other factions (D9).")
cols("reputation_spillover", {
    "faction_id": D("Faction that gains the reputation.", values=DBC.format("Faction.dbc"), proof="reputation_spillover_template.faction"),
    "slot": D("Rank of the spillover.", values="1..4", proof="CHECK of the model"),
    "target_faction_id": D("Faction that receives a share of the gain.", values=DBC.format("Faction.dbc"), proof="reputation_spillover_template.factionN"),
    "rate": D("Share of the gain passed on (multiplier).", values=F32, proof="reputation_spillover_template.rate_N"),
    "max_rank": D("Rank beyond which the spillover stops.", values="`enum ReputationRank`: 0 hated … 7 exalted",
                  proof="reputation_spillover_template.rank_N"),
})
tab("mail_level_reward", "Mails sent when a player reaches a level (read by 2.4.3 / 3.3.5a; R-UNREAD for 1.12).")
cols("mail_level_reward", {
    "level": D("Level reached.", proof="mail_level_reward.level"),
    "race_mask": D("Recipient races (part of the key).", values=FLAGS + "; bit = race id − 1", proof="registry mail_level_reward.race_mask"),
    "mail_template_id": D("Sent mail.", values=DBC.format("MailTemplate.dbc"), proof="mail_level_reward.mailTemplateId"),
    "sender_creature_id": D("Sender NPC.", proof="mail_level_reward.senderEntry"),
})
tab("npc_spellclick_spell", "Spells cast when a player clicks a creature (vehicles, quest mounts; 3.3.5a, "
    "R-UNREAD for 1.12). Technical key: the same tuple exists twice (Alliance / Horde quests).")
cols("npc_spellclick_spell", {
    "id": D("Technical key (generator, sorted by natural tuple); the natural uniqueness is checked by the auditor.", proof="D24 (B2.3)"),
    "creature_id": D("Clicked creature.", proof="npc_spellclick_spells.npc_entry"),
    "spell_id": D("Cast spell.", null="no spell (original 0): the click only runs the script of the creature, which still "
                  "receives UNIT_NPC_FLAG_SPELLCLICK", proof="w:Globals/ObjectMgr.cpp:8668-8669 (\"spell can be 0\")"),
    "quest_start_id": D("Quest that must be turned in (or in progress, see `quest_start_active`).", null="none",
                        proof="npc_spellclick_spells.quest_start; R-NULL0"),
    "quest_start_active": D("1 = the starting quest may also be merely in progress.", values="0, 1",
                            proof="npc_spellclick_spells.quest_start_active"),
    "quest_end_id": D("Quest that must not be turned in yet.", null="none", proof="npc_spellclick_spells.quest_end; R-NULL0"),
    "cast_flags": D("Who casts the spell on whom.", values=FLAGS, proof="registry npc_spellclick_spell.cast_flags"),
    "condition_id": D("Additional condition.", null=COND_NULL, proof="npc_spellclick_spells.condition_id; R-COND"),
})
tab("vehicle_accessory", "Passengers created with a vehicle (3.3.5a; R-UNREAD for 1.12).")
cols("vehicle_accessory", {
    "vehicle_creature_id": D("Vehicle.", proof="vehicle_accessory.vehicle_entry"),
    "seat_id": D("Seat of the vehicle (index in Vehicle.dbc).", proof="vehicle_accessory.seat"),
    "accessory_creature_id": D("Created passenger.", proof="vehicle_accessory.accessory_entry"),
    "ride_spell_id": D("Ride spell used (3.3.5a).", null="default spell", proof="vehicle_accessory.RideSpellId; R-NULL0"),
    "comment": D("Free comment.", null="none", proof="vehicle_accessory.comment; R-EMPTY"),
})
tab("vehicle_seat_addon", "Orientation and exit parameters of a vehicle seat (3.3.5a).")
cols("vehicle_seat_addon", {
    "seat_id": D("Seat.", values=DBC.format("VehicleSeat.dbc"), proof="vehicle_seat_addon.SeatEntry"),
    "seat_orientation": D("Orientation of the passenger on the seat.", unit="radians", values=F32, proof="vehicle_seat_addon.SeatOrientation"),
    "exit_x": D("Exit: X (offset or absolute position depending on `exit_param_value`).", unit="yards", values=F32, proof="vehicle_seat_addon.ExitParamX"),
    "exit_y": D("Exit: Y.", unit="yards", values=F32, proof="vehicle_seat_addon.ExitParamY"),
    "exit_z": D("Exit: Z.", unit="yards", values=F32, proof="vehicle_seat_addon.ExitParamZ"),
    "exit_orientation": D("Exit: orientation.", unit="radians", values=F32, proof="vehicle_seat_addon.ExitParamO"),
    "exit_param_value": D("Interpretation of the exit parameters.", values="1 offset (SEAT_EXIT_PARAMS_OFFSET), 2 absolute "
                          "position (SEAT_EXIT_PARAMS_ABSOLUTE_POS)", proof="w:Entities/Vehicle.h:57-58; w:Entities/Vehicle.cpp:561-566"),
})
tab("achievement_criteria_requirement", "Additional server requirements of an achievement criterion (3.3.5a).")
cols("achievement_criteria_requirement", {
    "criteria_id": D("Achievement criterion.", values=DBC.format("Achievement_Criteria.dbc"), proof="achievement_criteria_requirement.criteria_id"),
    "requirement_type": D("Type of requirement: selects the meaning of `value_1` and `value_2`.", values="`ACHIEVEMENT_CRITERIA_REQUIRE_*` "
                          "(0 none … 25 world state condition = id in `conditions`, 26 world state expression, 27 disabled)",
                          proof="w:Achievements/AchievementMgr.h:53-80"),
    "value_1": D("First parameter depending on the type (creature id, class, health percentage, spell, zone, condition…). "
                 "Type 25: id in `conditions` in the cmdb id space (reassigned by R-COND, polymorphic reference declared "
                 "in schema/capability.LOGICAL_REFS).",
                 proof="w:Achievements/AchievementMgr.h:53-80 (comments per type)"),
    "value_2": D("Second parameter depending on the type.", proof="w:Achievements/AchievementMgr.h:53-80"),
})
tab("achievement_reward", "Rewards of an achievement (3.3.5a): title, item and mail.")
cols("achievement_reward", {
    "achievement_id": D("Achievement.", values=DBC.format("Achievement.dbc"), proof="achievement_reward.entry"),
    "gender": D("Gender of the recipient.", values="0 male, 1 female, 2 all (`Gender`)", proof="achievement_reward.gender"),
    "title_alliance_id": D("Title given to an Alliance player; 0 = none.", values=DBC.format("CharTitles.dbc"), proof="achievement_reward.title_A"),
    "title_horde_id": D("Title given to a Horde player; 0 = none.", values=DBC.format("CharTitles.dbc"), proof="achievement_reward.title_H"),
    "item_id": D("Item sent by mail.", null="none", proof="achievement_reward.item; R-NULL0"),
    "sender_creature_id": D("Sender NPC of the mail.", null="none", proof="achievement_reward.sender; R-NULL0"),
    "subject": D("Subject of the mail: " + TEXT_EN + ".", null="no mail", proof="achievement_reward.subject; R-EMPTY"),
    "text": D("Body of the mail: " + TEXT_EN + ".", null="no body", proof="achievement_reward.text; R-EMPTY"),
})
tab("lfg_dungeon_template", "Entry point of the dungeons of the dungeon finder (3.3.5a).")
cols("lfg_dungeon_template", {
    "dungeon_id": D("LFG dungeon.", values=DBC.format("LFGDungeons.dbc"), proof="lfg_dungeon_template.dungeonId"),
    "name": D("Name (for humans).", null="none", proof="lfg_dungeon_template.name"),
    "pos_x": D("Arrival X coordinate.", unit="yards", values=F32, proof="lfg_dungeon_template.position_x"),
    "pos_y": D("Arrival Y coordinate.", unit="yards", values=F32, proof="lfg_dungeon_template.position_y"),
    "pos_z": D("Arrival Z coordinate.", unit="yards", values=F32, proof="lfg_dungeon_template.position_z"),
    "orientation": D("Orientation on arrival.", unit="radians", values=F32, proof="lfg_dungeon_template.orientation"),
})
tab("lfg_dungeon_reward", "Rewards of the dungeon finder per dungeon and maximum level (3.3.5a).")
cols("lfg_dungeon_reward", {
    "dungeon_id": D("LFG dungeon (no FK to `lfg_dungeon_template`).", values=DBC.format("LFGDungeons.dbc"), proof="lfg_dungeon_rewards.dungeonId"),
    "max_level": D("Maximum level of the player for this reward row.", proof="lfg_dungeon_rewards.maxLevel"),
    "first_quest_id": D("Reward quest of the first victory of the day.", proof="lfg_dungeon_rewards.firstQuestId"),
    "other_quest_id": D("Reward quest of the following victories.", null="none", proof="lfg_dungeon_rewards.otherQuestId; R-NULL0"),
})


# =================================================================================================
# 11. spells/ module (same database, spell_* prefix, D18)
# =================================================================================================
SE = "w:Server/DBCStructure.h:1801-1920 (struct SpellEntry, field names of the client)"
tab("spell", "Spells (D6, D18): Spell.dbc of each client + `cmangos_fixes`, plus the 1-1 server tables `spell_cone`, "
    "`spell_elixir`, `spell_threat`, `spell_facing` (1.12). Pattern A (D19). Effects and reagents in `spell_effect` and "
    "`spell_reagent`.")
cols("spell", {
    "id": D("Identifier of the spell (id in Spell.dbc).", proof=SE),
    "school_mask": D("Schools of the spell.", values=FLAGS + " (1.12: `1 << School`, R-SCHOOL)", proof="registry spell.school_mask; R-SCHOOL"),
    "category": D("Shared cooldown category.", values=DBC.format("SpellCategory.dbc") + "; 0 = none", proof=SE + " (Category)"),
    "dispel": D("Dispel type.", values="`enum DispelType`: 0 none, 1 magic, 2 curse, 3 disease, 4 poison, 5 stealth, "
                "6 invisibility, 9 enrage…", proof=SE + " (Dispel)"),
    "mechanic": D("Mechanic of the spell (stun, fear, root…). Id **specific to the expansion** (not converted), "
                  "whereas `creature_template.mechanic_immune_mask` is semantic: a unified core that compares the two "
                  "goes through `meta_flag_legacy` of that mask (F7 of the V2 review).", values="`enum Mechanics` of the core of the expansion "
                  "(ids 6 and 22 change meaning in 3.0, D31 Q6)", proof=SE + " (Mechanic)"),
    "attributes": D("Attributes of the spell (`Attributes`).", values=FLAGS, proof="registry spell.attributes"),
    "attributes_ex_1": D("Extended attributes 1.", values=FLAGS, proof="registry spell.attributes_ex_1"),
    "attributes_ex_2": D("Extended attributes 2.", values=FLAGS, proof="registry spell.attributes_ex_2"),
    "attributes_ex_3": D("Extended attributes 3.", values=FLAGS, proof="registry spell.attributes_ex_3"),
    "attributes_ex_4": D("Extended attributes 4.", values=FLAGS, proof="registry spell.attributes_ex_4"),
    "attributes_ex_5": D("Extended attributes 5 (2.4.3 / 3.3.5a; inert in 1.12).", values=FLAGS, proof="registry spell.attributes_ex_5"),
    "attributes_ex_6": D("Extended attributes 6 (2.4.3 / 3.3.5a).", values=FLAGS, proof="registry spell.attributes_ex_6"),
    "attributes_ex_7": D("Extended attributes 7 (3.3.5a).", values=FLAGS, proof="registry spell.attributes_ex_7"),
    "attributes_server": D("CMaNGOS server attributes (`AttributesServerside`).", values=FLAGS, proof="registry spell.attributes_server"),
    "stances": D("Required shapeshift forms (stances).", values=FLAGS + "; bit = form id − 1", proof="registry spell.stances"),
    "stances_not": D("Forbidden forms.", values=FLAGS + "; bit = form id − 1", proof="registry spell.stances_not"),
    "targets": D("Accepted targets (`Targets`, TARGET_FLAG_*).", values=FLAGS, proof="registry spell.targets"),
    "target_creature_type": D("Targetable creature types.", values=FLAGS + "; bit = creature type id − 1",
                              proof="registry spell.target_creature_type"),
    "requires_spell_focus": D("Focus object required nearby (forge, anvil, fire…).", values=DBC.format("SpellFocusObject.dbc") +
                              "; 0 = none", proof=SE + " (RequiresSpellFocus)"),
    "facing_caster_flags": D("Facing requirement of the caster (must face the target…); 1.12: `spell_facing` table.",
                             values=FLAGS, proof="registry spell.facing_caster_flags"),
    "caster_aura_state": D("Aura state required on the caster.", values="`enum AuraState` of the core of the expansion; 0 = none "
                           "(17..19 change meaning between t and w)", proof=SE + " (CasterAuraState)"),
    "target_aura_state": D("Aura state required on the target.", values="`enum AuraState` of the core; 0 = none", proof=SE + " (TargetAuraState)"),
    "caster_aura_state_not": D("Aura state forbidden on the caster (2.4.3 / 3.3.5a).", values="`enum AuraState`; 0 = none",
                               proof=SE + " (CasterAuraStateNot)"),
    "target_aura_state_not": D("Aura state forbidden on the target (2.4.3 / 3.3.5a).", values="`enum AuraState`; 0 = none",
                               proof=SE + " (TargetAuraStateNot)"),
    "caster_aura_spell": D("Aura the caster must have (3.3.5a); 0 = none.", values="id in `spell` or 0", proof=SE + " (CasterAuraSpell)"),
    "target_aura_spell": D("Aura the target must have (3.3.5a); 0 = none.", values="id in `spell` or 0", proof=SE + " (TargetAuraSpell)"),
    "exclude_caster_aura_spell": D("Aura the caster must not have (3.3.5a); 0 = none.", values="id in `spell` or 0",
                                   proof=SE + " (ExcludeCasterAuraSpell)"),
    "exclude_target_aura_spell": D("Aura the target must not have (3.3.5a); 0 = none.", values="id in `spell` or 0",
                                   proof=SE + " (ExcludeTargetAuraSpell)"),
    "casting_time_index": D("Casting time.", values=DBC.format("SpellCastTimes.dbc"), proof=SE + " (CastingTimeIndex)"),
    "recovery_time": D("Own cooldown.", unit="ms", proof=SE + ":1830 (m_recoveryTime)"),
    "category_recovery_time": D("Cooldown of the category.", unit="ms", proof=SE + ":1831"),
    "interrupt_flags": D("What interrupts the cast.", values=FLAGS, proof="registry spell.interrupt_flags"),
    "aura_interrupt_flags": D("What removes the aura.", values=FLAGS, proof="registry spell.aura_interrupt_flags"),
    "channel_interrupt_flags": D("What interrupts the channeling.", values=FLAGS, proof="registry spell.channel_interrupt_flags"),
    "proc_flags": D("Events that trigger the aura (procs).", values=FLAGS, proof="registry spell.proc_flags"),
    "proc_chance": D("Trigger chance.", unit="percentage", proof=SE + " (ProcChance)"),
    "proc_charges": D("Trigger charges; 0 = unlimited.", proof=SE + " (ProcCharges)"),
    "max_level": D("Level beyond which the effects no longer scale.", proof=SE + " (MaxLevel)"),
    "base_level": D("Base level of the scaling computation.", proof=SE + " (BaseLevel)"),
    "spell_level": D("Level of the spell (learning, computations).", proof=SE + " (SpellLevel)"),
    "duration_index": D("Duration.", values=DBC.format("SpellDuration.dbc") + "; 0 = none", proof=SE + " (DurationIndex)"),
    "power_type": D("Consumed resource.", values="`enum Powers` (unsigned integer): 0 mana, 1 rage, 2 focus, 3 energy, "
                    "4 happiness, 5 runes (w), 6 runic power (w), 4294967294 (= -2) health", proof=SE + " (PowerType)"),
    "mana_cost": D("Fixed cost.", unit="points of the resource", proof=SE + " (ManaCost)"),
    "mana_cost_per_level": D("Cost added per level.", unit="points of the resource", proof=SE + " (ManaCostPerlevel)"),
    "mana_per_second": D("Cost per second (channeled spells).", unit="points per second", proof=SE + " (ManaPerSecond)"),
    "mana_cost_percentage": D("Cost as a percentage of the base resource.", unit="percentage", proof=SE + " (ManaCostPercentage)"),
    "rune_cost_id": D("Rune cost (3.3.5a).", values=DBC.format("SpellRuneCost.dbc") + "; 0 = none", proof=SE + " (RuneCostID)"),
    "range_index": D("Range.", values=DBC.format("SpellRange.dbc"), proof=SE + " (RangeIndex)"),
    "speed": D("Speed of the projectile; 0 = instant.", unit="yards per second", values=F32, proof=SE + " (Speed)"),
    "stack_amount": D("Maximum number of stacks of the aura.", proof=SE + ":1850 (m_cumulativeAura)"),
    "totem_1": D("First required tool (item); 0 = none.", values="id in `item_template` or 0 (without FK)", proof=SE + " (Totem[0])"),
    "totem_2": D("Second required tool; 0 = none.", values="id in `item_template` or 0", proof=SE + " (Totem[1])"),
    "totem_category_1": D("First required tool category (2.4.3 / 3.3.5a).", values=DBC.format("TotemCategory.dbc") + "; 0 = none",
                          proof=SE + " (TotemCategory[0])"),
    "totem_category_2": D("Second required tool category.", values=DBC.format("TotemCategory.dbc") + "; 0 = none", proof=SE),
    "equipped_item_class": D("Item class to wear.", values="`enum ItemClass`; -1 = no requirement", proof=SE + " (EquippedItemClass)"),
    "equipped_item_subclass_mask": D("Accepted subclasses of `equipped_item_class` (mask); read only when a class is "
                                     "required (0 stored for \"all\" without a class, R-SUBCLASS-ANY).", proof=SE + "; D38"),
    "equipped_item_inventory_type_mask": D("Accepted equipment slots (InventoryType mask).", proof=SE),
    "spell_visual_1": D("Main visual effect.", values=DBC.format("SpellVisual.dbc"), proof=SE + ":1875 (SpellVisual[0])"),
    "spell_visual_2": D("Secondary visual effect (3.3.5a).", values=DBC.format("SpellVisual.dbc"), proof=SE + ":1875 (SpellVisual[1])"),
    "spell_icon_id": D("Icon.", values=DBC.format("SpellIcon.dbc"), proof=SE + " (SpellIconID)"),
    "spell_priority": D("Order of the modifiers: when several auras modify the same spell, the higher value is applied "
                        "first (field of the client DBC).", proof=SE + " (SpellPriority); v:Spells/SpellAuras.cpp:920, t:1101, w:1225 (Aura::HandleAddModifier)"),
    "name": D("Name of the spell: " + TEXT_EN + ".", proof=SE + " (SpellName)"),
    "rank_text": D("Text of the rank (\"Rank 3\"): " + TEXT_EN + ".", null="no rank shown", proof=SE + " (Rank); R-EMPTY"),
    "start_recovery_category": D("Category of the global cooldown.", values="id in `SpellCategory.dbc` (133 = GCD)",
                                 proof=SE + " (StartRecoveryCategory)"),
    "start_recovery_time": D("Global cooldown triggered.", unit="ms", proof=SE + ":1889"),
    "max_target_level": D("Maximum level of the target; 0 = none.", proof=SE + ":1890"),
    "spell_family_name": D("Spell family (class or generic) for the modifiers.", values="`enum SpellFamily`: 0 generic, "
                           "3 mage, 4 warrior, 5 warlock, 6 priest, 7 druid, 8 rogue, 9 hunter, 10 paladin, 11 shaman, 15 death "
                           "knight…", proof=SE + " (SpellFamilyName)"),
    "spell_family_flags_0": D("Bits 0..31 of the family mask (identifies the spell within its family for the modifiers).",
                              values="32-bit mask, specific to each expansion (Blizzard reassigns the bits)", proof=SE + " (SpellFamilyFlags)"),
    "spell_family_flags_1": D("Bits 32..63 of the family mask.", values="32-bit mask, specific to each expansion", proof=SE),
    "spell_family_flags_2": D("Third word of the family mask (3.3.5a).", values="32-bit mask", proof=SE + " (SpellFamilyFlags2)"),
    "max_affected_targets": D("Maximum number of targets; 0 = unlimited.", proof=SE + " (MaxAffectedTargets)"),
    "dmg_class": D("Damage class.", values="`enum SpellDmgClass`: 0 none, 1 magic, 2 melee, 3 ranged", proof=SE + " (DmgClass)"),
    "prevention_type": D("What prevents the cast (silence, pacify).", values="`enum SpellPreventionType`: 0 none, 1 silence, "
                         "2 pacify", proof=SE + " (PreventionType)"),
    "area_id": D("Zone where the spell can be used: id in AreaTable.dbc in 2.4.3, id in AreaGroup.dbc in 3.3.5a; 0 = everywhere.",
                 proof=SE + " (AreaId / AreaGroupId)"),
    "spell_difficulty_id": D("Difficulty variants of the spell (3.3.5a).", values=DBC.format("SpellDifficulty.dbc") + "; 0 = none",
                             proof=SE + ":1910"),
    "cone_degrees": D("Angle of the cone of cone spells (`spell_cone`).", unit="degrees", values=F32, null="no `spell_cone` row: "
                      "default angle of the core", proof="spell_cone.ConeDegrees"),
    "elixir_mask": D("Elixir kind (guardian, battle, flask) for the exclusivity (`spell_elixir`).", values=FLAGS,
                     null="no `spell_elixir` row: not an elixir", proof="registry spell.elixir_mask"),
    "threat_value": D("Fixed threat added (`spell_threat`).", unit="threat points", null="no `spell_threat` row: default threat",
                      proof="w:Spells/SpellMgr.cpp:1050-1110"),
    "threat_multiplier": D("Multiplier of the threat of the damage or healing of the spell.", values=F32, null="no `spell_threat` row",
                           proof="spell_threat.multiplier"),
    "threat_ap_bonus": D("Threat added, as a fraction of the attack power.", values=F32, null="no `spell_threat` row",
                         proof="spell_threat.ap_bonus"),
    "threat_inverse_effect_mask": D("Effects (bit = effect index) that do NOT generate this threat.", values="mask 0..7",
                                    null="no `spell_threat` row", proof="w:Spells/SpellMgr.h:2183-2185 (CanCauseThreatOnMask)"),
    "mana_per_second_per_level": D("Cost per second added per level of the target (channeled spells, periodic auras): "
                                   "`manaPerSecond + manaPerSecondPerLevel × level`.", unit="points per second and per level",
                                   proof="v:Spells/SpellAuras.cpp:5695, t:Spells/SpellAuras.cpp:8310, w:Spells/SpellAuras.cpp:10721; D34"),
})
tab("spell_effect", "Effects of a spell (`Effect*1..3`): one row per non-empty effect; an effect is versioned as a whole.")
cols("spell_effect", {
    "spell_id": D("Spell.", proof=SE),
    "effect_index": D("Index of the effect in the DBC, never compacted (D20).", values="0..2", proof="D20"),
    "effect": D("Kind of effect (damage, healing, aura, teleport…).", values="`enum SpellEffects` of the core of the expansion "
                "(ids removed or reassigned between expansions)", proof=SE + " (Effect)"),
    "die_sides": D("Die: random value added (1..die_sides).", proof=SE + ":1858 (m_effectDieSides)"),
    "base_dice": D("Number of dice (1.12 / 2.4.3).", proof="spell_template.EffectBaseDice (v/t)"),
    "real_points_per_level": D("Points added per level of the caster.", values=F32, proof=SE + ":1859"),
    "base_points": D("Base value of the effect: the applied value = `base_points` + die roll (1..`die_sides`) + "
                     "per-level scaling.", proof=SE + " (EffectBasePoints)"),
    "mechanic": D("Mechanic specific to the effect.", values="`enum Mechanics` of the core of the expansion", proof=SE + " (EffectMechanic)"),
    "implicit_target_a": D("Implicit targeting A.", values="`enum SpellTarget` (TARGET_*) of the core of the expansion", proof=SE + " (EffectImplicitTargetA)"),
    "implicit_target_b": D("Implicit targeting B.", values="`enum SpellTarget` of the core of the expansion", proof=SE + " (EffectImplicitTargetB)"),
    "radius_index": D("Area radius.", values=DBC.format("SpellRadius.dbc") + "; 0 = none", proof=SE + " (EffectRadiusIndex)"),
    "apply_aura_name": D("Applied aura (aura effects).", values="`enum AuraType` (SPELL_AURA_*) of the core of the expansion; 0 = none",
                         proof=SE + " (EffectApplyAuraName)"),
    "amplitude": D("Period of a periodic aura.", unit="ms", proof=SE + ":1866 (m_effectAuraPeriod)"),
    "multiple_value": D("Multiplier specific to the effect (mana leech, drain…).", values=F32, proof=SE + ":1867 (m_effectAmplitude)"),
    "chain_target": D("Number of chain targets.", proof=SE + ":1868"),
    "item_type": D("Created item (creation effects); in 1.12 / 2.4.3, for spell modifiers, 64-bit affect mask "
                   "(ex-`spell_affect`).", proof=SE + ":1869; D28 (SpellAffect.sql)"),
    "misc_value": D("Parameter of the effect, with the meaning given by `effect` / `apply_aura_name` (school, stat, creature id, item id…).",
                    proof=SE + " (EffectMiscValue); meaning.py (polymorphic)"),
    "misc_value_b": D("Second parameter of the effect (2.4.3 / 3.3.5a).", proof=SE + " (EffectMiscValueB)"),
    "trigger_spell": D("Spell triggered by the effect; 0 = none.", values="id in `spell` or 0 (without FK)", proof=SE + " (EffectTriggerSpell)"),
    "points_per_combo_point": D("Points added per combo point.", values=F32, proof=SE + ":1873"),
    "dmg_multiplier": D("Multiplier of the chain damage (next target).", values=F32, proof=SE + ":1897 (m_effectChainAmplitude)"),
    "bonus_coefficient": D("Spell power coefficient (CMaNGOS, replaces `spell_bonus_data`, D32).", values=F32,
                           proof="spell_template.EffectBonusCoefficient; D32"),
    "bonus_coefficient_from_ap": D("Attack power coefficient.", values=F32, proof="spell_template.EffectBonusCoefficientFromAP"),
    "misc_serverside": D("Server interpretation of the base value (2.4.3 / 3.3.5a).", values="`SpellEffectBasePointsAffect`: 0 none, "
                         "1 health, 2 number of units (min. 1), 3 seat number", proof="w:Spells/SpellDefines.h:325-330; w:Spells/SpellEffects.cpp:5625"),
    "dice_per_level": D("Random points added per level of the caster (`randomPoints += level × EffectDicePerLevel`, 1.12 / "
                        "2.4.3; 0 in 3.3.5a, where the column does not exist).", unit="points per level",
                        proof="v:Entities/Object.cpp:2974, 2990; t:Entities/Object.cpp:3086, 3102; D34"),
    "spell_class_mask_0": D("Family mask of the affected spells, word 0 (3.3.5a).", values="32-bit mask", proof="spell_template.EffectSpellClassMask*_1 (w)"),
    "spell_class_mask_1": D("Family mask of the affected spells, word 1 (3.3.5a).", values="32-bit mask", proof="spell_template.EffectSpellClassMask*_2 (w)"),
    "spell_class_mask_2": D("Family mask of the affected spells, word 2 (3.3.5a).", values="32-bit mask", proof="spell_template.EffectSpellClassMask*_3 (w)"),
})
tab("spell_reagent", "Reagents of a spell (`Reagent1..8`).")
cols("spell_reagent", {
    "spell_id": D("Spell.", proof=SE),
    "slot": D("Rank of the reagent.", values="1..8", proof="CHECK of the model"),
    "item_id": D("Consumed item (0 kept when the slot carries only a count).", values="id in `item_template` or 0", proof=SE + " (Reagent)"),
    "item_count": D("Number consumed.", proof=SE + " (ReagentCount)"),
})
SP = "spell_proc_event"
tab("spell_proc", "Server trigger conditions of a proc aura (`spell_proc_event`); family masks unified into "
    "3 effects × 3 words of 32 bits.")
cols("spell_proc", {
    "spell_id": D("Proc spell.", proof=SP + ".entry"),
    "school_mask": D("Schools of the triggering spell.", values=FLAGS, proof="registry spell_proc.school_mask"),
    "spell_family_name": D("Family of the triggering spell; 0 = any.", values="`enum SpellFamily`", proof=SP + ".SpellFamilyName"),
    **{f"family_mask_{x}_{w}": D(f"Family mask of the triggering spell for effect {x.upper()}, word {w} "
                                 f"({'bits 0..31' if w == 0 else 'bits 32..63' if w == 1 else 'third word, 3.3.5a'}).",
                                 values="32-bit mask specific to the expansion", proof=SP + ".SpellFamilyMask*")
       for x in "abc" for w in range(3)},
    "proc_flags": D("Triggering events (replace those of the spell).", values=FLAGS, proof="registry spell_proc.proc_flags"),
    "proc_ex": D("Additional conditions (critical, dodge, parry…).", values=FLAGS, proof="registry spell_proc.proc_ex"),
    "ppm_rate": D("Procs per minute; 0 = chance of the spell.", values=F32, proof=SP + ".ppmRate"),
    "custom_chance": D("Replacement trigger chance; 0 = chance of the spell.", unit="percentage", values=F32, proof=SP + ".CustomChance"),
    "cooldown": D("Minimum time between two triggers; 0 = none.", unit="ms",
                  proof="v:Spells/UnitAuraProcHandler.cpp:435, t:…:517, w:…:560 (SetProcCooldown(std::chrono::milliseconds(cooldown)))"),
})
tab("spell_proc_item_enchant", "Procs per minute of the weapon enchantments.")
cols("spell_proc_item_enchant", {
    "spell_id": D("Spell cast by the weapon enchantment when it triggers (SpellItemEnchantment spellid of a combat "
                  "spell), its first rank; the core looks the rate up by that spell.",
                  proof="spell_proc_item_enchant.entry; w:Entities/Player.cpp:8819 (GetItemEnchantProcChance(spellInfo->Id))"),
    "ppm_rate": D("Procs per minute.", values=F32, proof="spell_proc_item_enchant.ppmRate"),
})
tab("spell_area", "Spells applied automatically (or allowed) in a zone, depending on quests, aura, race and gender. Technical "
    "key; natural uniqueness checked by the auditor.")
cols("spell_area", {
    "id": D("Technical key (generator).", proof="D24"),
    "spell_id": D("Spell.", proof="spell_area.spell"),
    "area_id": D("Zone.", values=DBC.format("AreaTable.dbc"), proof="spell_area.area"),
    "quest_start_id": D("Quest that must be turned in (or in progress, see `quest_start_active`).", null="none", proof="spell_area.quest_start; R-NULL0"),
    "quest_start_active": D("1 = the starting quest may also be in progress.", values="0, 1", proof="spell_area.quest_start_active"),
    "quest_end_id": D("Quest that must not be turned in yet.", null="none", proof="spell_area.quest_end; R-NULL0"),
    "condition_id": D("Additional condition.", null=COND_NULL, proof="spell_area.condition_id; R-COND"),
    "aura_spell_id": D("Required (> 0) or forbidden (< 0) aura; 0 = none.", values="± id in `spell`", proof="spell_area.aura_spell"),
    "race_mask": D("Races concerned.", values=FLAGS + "; bit = race id − 1", null="unrestricted (R-MASK-ALL, D20)",
                   proof="registry spell_area.race_mask"),
    "gender": D("Gender concerned.", values="0 male, 1 female, 2 all", proof="spell_area.gender"),
    "autocast": D("1 = the spell is cast automatically on entering the zone.", values="0, 1", proof="spell_area.autocast"),
})
tab("spell_chain", "Spell ranks: rank chains and prerequisites.")
cols("spell_chain", {
    "spell_id": D("Spell (one rank).", proof="spell_chain.spell_id"),
    "prev_spell_id": D("Previous rank.", null="first rank", proof="spell_chain.prev_spell; R-NULL0"),
    "first_spell_id": D("First rank of the chain.", proof="spell_chain.first_spell"),
    "chain_rank": D("Rank number.", values=">= 1", proof="spell_chain.rank"),
    "required_spell_id": D("Spell required to learn this rank (another chain).", null="none", proof="spell_chain.req_spell; R-NULL0"),
})
tab("spell_group", "Identity of the spell groups for the stacking rules.")
col("spell_group", "id", "Identifier of the group.", proof="w:Spells/SpellStacking.cpp:39")
tab("spell_group_version", "Stacking rule of a spell group, per expansion.")
cols("spell_group_version", {
    "spell_group_id": D("Group.", proof="w:Spells/SpellStacking.cpp:39"),
    "stack_rule": D("Stacking rule.", values="`SpellGroupRule`: 1 unique (only one spell of the group on the target), 2 unique per caster",
                    proof="w:Spells/SpellStacking.h:32-37"),
    "name": D("Name (for humans).", null="none", proof="spell_group.Name"),
})
tab("spell_group_spell", "Member spells of a stacking group.")
cols("spell_group_spell", {
    "spell_group_id": D("Group.", proof="spell_group_spell.Id"),
    "spell_id": D("Member spell.", proof="spell_group_spell.SpellId"),
})
tab("spell_learn_spell", "Spells learned automatically when another spell is learned.")
cols("spell_learn_spell", {
    "spell_id": D("Learned spell.", proof="spell_learn_spell.entry"),
    "learned_spell_id": D("Spell learned in addition.", proof="spell_learn_spell.SpellID"),
    "active": D("1 = the learned spell is active (shown in the spellbook).", values="0, 1",
                proof="w:Spells/SpellMgr.h:2330-2333; w:Entities/Player.cpp:4000-4001"),
})
tab("spell_pet_aura", "Auras given to the pet by a spell of its master (APPLY_PET_AURA).")
cols("spell_pet_aura", {
    "spell_id": D("Spell of the master.", proof="spell_pet_auras.spell"),
    "effect_index": D("Effect of the spell that gives the aura (1.12 / 2.4.3: derived from the APPLY_PET_AURA effect, R-PETAURA).", values="0..2",
                      proof="spell_pet_auras.effectId (w); R-PETAURA"),
    "pet_creature_id": D("Pet concerned; 0 = any pet.", proof="spell_pet_auras.pet"),
    "aura_spell_id": D("Aura applied to the pet.", proof="spell_pet_auras.aura"),
})
tab("spell_target_position", "Destination of the teleport spells.")
cols("spell_target_position", {
    "spell_id": D("Spell.", proof="spell_target_position.id"),
    "map_id": D("Map.", values=DBC.format("Map.dbc"), proof="spell_target_position.target_map"),
    "pos_x": D("X coordinate.", unit="yards", values=F32, proof="spell_target_position.target_position_x"),
    "pos_y": D("Y coordinate.", unit="yards", values=F32, proof="spell_target_position.target_position_y"),
    "pos_z": D("Z coordinate.", unit="yards", values=F32, proof="spell_target_position.target_position_z"),
    "orientation": D("Orientation.", unit="radians", values=F32, proof="spell_target_position.target_orientation"),
})
tab("spell_implicit_target", "Implicit targets of the spells (`spell_script_target` renamed, D13): which entities a spell "
    "with \"script\" targeting can target.")
cols("spell_implicit_target", {
    "spell_id": D("Spell.", proof="spell_script_target.entry"),
    "target_type": D("Kind of `target_entry`.", values="`SpellTargetType`: 0 gameobject template, 1 creature template, 2 dead "
                     "creature, 3 creature GUID, 4 gameobject GUID (obsolete), 5 `StringId`", proof="w:Spells/SpellMgr.h:2195-2200"),
    "target_entry": D("Targeted entity, with the meaning given by `target_type` (no FK: polymorphic).", proof="spell_script_target.targetEntry"),
    "inverse_effect_mask": D("Effects (bit = index) for which this target does NOT apply.", values="mask 0..7",
                             proof="w:Spells/SpellMgr.h:2211-2213 (CanNotHitWithSpellEffect)"),
})


# =================================================================================================
# 12. Translations (D12: English text in the main table, *_locale = other languages only)
# =================================================================================================
TR_NULL = "no translation of this field in this language: the core shows the English text"
_LOC = [
    # (table, {key column: meaning}, {text column: translated column}, role)
    ("broadcast_text_locale", {"broadcast_text_id": "Translated broadcast text."},
     {"text_male": "broadcast_text_version.text_male", "text_female": "broadcast_text_version.text_female"},
     "Translations of the broadcast texts (`locales/BroadcastTextLocales.sql` of the 3 repositories), male and female."),
    ("creature_template_locale", {"creature_id": "Translated creature."},
     {"name": "creature_template.name", "subname": "creature_template.subname"}, "Translations of the creature names (`locales_creature`)."),
    ("gameobject_template_locale", {"gameobject_id": "Translated gameobject."},
     {"name": "gameobject_template.name", "opening_text": "gameobject_template.opening_text",
      "closing_text": "gameobject_template.closing_text"}, "Translations of the gameobjects (`locales_gameobject`)."),
    ("item_template_locale", {"item_id": "Translated item."},
     {"name": "item_template.name", "description": "item_template.description"}, "Translations of the items (`locales_item`)."),
    ("quest_template_locale", {"quest_id": "Translated quest."},
     {c: f"quest_template.{c}" for c in ("title", "details", "objectives", "offer_reward_text", "request_items_text",
                                         "end_text", "completed_text")}, "Translations of the quests (`locales_quest`)."),
    ("quest_req_goal_locale", {"quest_id": "Translated quest.", "slot": "Index of the objective (1..4), as `quest_req_goal.slot`."},
     {"objective_text": "quest_req_goal.objective_text"}, "Translations of the objective texts (`locales_quest.ObjectiveText*`)."),
    ("gossip_menu_option_locale", {"gossip_menu_id": "Menu of the translated option.", "option_index": "Translated option (`gossip_menu_option.option_index`)."},
     {"option_text": "gossip_menu_option.option_text", "box_text": "gossip_menu_option.box_text"},
     "Translations of the menu options (`locales_gossip_menu_option`, empty in the original)."),
    ("page_text_locale", {"page_text_id": "Translated page."}, {"text": "page_text_version.text"}, "Translations of the text pages."),
    ("point_of_interest_locale", {"point_of_interest_id": "Translated point of interest."},
     {"icon_name": "point_of_interest_version.icon_name"}, "Translations of the labels of the points of interest."),
    ("creature_quest_greeting_locale", {"creature_id": "Quest giver (creature)."},
     {"text": "creature_quest_greeting.text"}, "Translations of the greetings of the quest givers (creatures)."),
    ("gameobject_quest_greeting_locale", {"gameobject_id": "Quest giver (gameobject)."},
     {"text": "gameobject_quest_greeting.text"}, "Translations of the greetings of the quest givers (gameobjects)."),
    ("trainer_greeting_locale", {"creature_id": "Trainer."}, {"text": "trainer_greeting.text"}, "Translations of the greetings of the trainers."),
    ("areatrigger_teleport_locale", {"areatrigger_teleport_id": "Translated trigger."},
     {"failed_text": "areatrigger_teleport_version.failed_text"}, "Translations of the failure messages of the teleports (empty in the original)."),
    ("instance_encounter_locale", {"instance_encounter_id": "Translated encounter."},
     {"name": "instance_encounter_version.name"}, "Translations of the encounter names (`EncounterName2..16`, empty in the original)."),
    ("achievement_reward_locale", {"achievement_id": "Achievement (`achievement_reward.achievement_id`).",
                                   "gender": "Gender of the reward (`achievement_reward.gender`)."},
     {"subject": "achievement_reward.subject", "text": "achievement_reward.text"}, "Translations of the achievement mails (empty in the original)."),
    ("server_string_locale", {"server_string_id": "Translated server string."},
     {"content": "server_string_version.content"}, "Translations of the server strings (`mangos_string.content_loc1..8`)."),
    ("spell_locale", {"spell_id": "Translated spell."}, {"name": "spell.name", "rank_text": "spell.rank_text"},
     "Translations of the spells (`SpellName2..16`, `Rank2..16`, empty in the sources)."),
]
# single-text locale tables: the row exists only for a translation, the text is NOT NULL
_NN = {"quest_req_goal_locale.objective_text", "page_text_locale.text", "point_of_interest_locale.icon_name",
       "creature_quest_greeting_locale.text", "gameobject_quest_greeting_locale.text", "trainer_greeting_locale.text",
       "areatrigger_teleport_locale.failed_text", "instance_encounter_locale.name", "server_string_locale.content"}
for _t, _keys, _texts, _role in _LOC:
    tab(_t, _role + " Only the languages other than English (D12). Sources: first level of each expansion "
        "(official installation) and versions of the files of the `locales/German|Russian|Chinese/` sub-folders of the 3 repositories "
        "(D54); a translation applies to the expansions whose English text of the field is exactly the one it translates, "
        "never across a lineage of a recycled ID (D21, D49, D54); a single text per expansion between contradictory "
        "sources (D55); a first-level text that a core shows over an empty English text is written for "
        "its expansion (D58); no orphan row (D57), the texts written nowhere are in `legacy_locale_text` "
        "(D59). Implementation: `generator/locales.py`, `generator/tables/translations.py`.")
    for _k, _m in _keys.items():
        col(_t, _k, _m, proof="D12")
    for _c, _src in _texts.items():
        col(_t, _c, f"Translation of `{_src}` in the language `locale`: non-empty text, chosen for each expansion of the "
            f"mask among the sources anchored to its English text (D54, D55), or, over an empty English text, the "
            f"first-level text that the core of the expansion shows (D58).", null="" if f"{_t}.{_c}" in _NN else TR_NULL,
            proof="D12, D21, D54, D55, D58")
del _t, _keys, _texts, _role, _k, _m, _c, _src
ARCH_TR = "archive, not read by the cores, D59"
tab("legacy_locale_text", "Translated texts of the sources that no `*_locale` table carries (" + ARCH_TR + "): the orphans "
    "(R-LOC-ORPHAN: entity, child row or field that exists in no expansion) and the texts beaten by D55 in "
    "every expansion of their English text (R-LOC-PRIORITY), one row per source that carries the text (first "
    "level of an expansion, or version of a sub-folder file). With the `*_locale` tables, every text of every "
    "source is in cmdb (value check, D59). The `legacy_` prefix is reserved for archives: no FK enters "
    "or leaves it (an orphan has no entity), no core reads it. Implementation: `generator/tables/translations.py`.")
_ATP = "D59; generator/tables/translations.py, check value_check.spec_translations"
cols("legacy_locale_text", {
    "locale_table": D("cmdb translation table for which the text was read.",
                      values="name of a `*_locale` table (`creature_template_locale`, `quest_req_goal_locale`...)", proof=_ATP),
    "field_name": D("Text column of `locale_table` that the text translates.", values="name of a column of `locale_table`",
                    proof=_ATP),
    "entity_id": D("First key column of `locale_table` (creature, quest, broadcast text, page...); the entity may "
                   "exist in no expansion (orphan): no FK.", proof=_ATP),
    "sub_id": D("Second key column of `locale_table`: index of the objective (1..4) for `quest_req_goal_locale`, "
                "index of the option for `gossip_menu_option_locale`, gender for `achievement_reward_locale`; 0 otherwise.",
                proof=_ATP),
    "locale": D("Language of the text.", values=LOCALES, proof="D12; CHECK of the model"),
    "expansion_mask": D("Expansions the source claims (D54): the one of the first level, or the repositories that contain "
                        "this version of the sub-folder file. Not a row version: two sources of the same text "
                        "each have their own row.", values="expansion mask, 1..255", proof="D54, " + _ATP),
    "source_version": D("Version of the source: snapshot commit of the database repository (first level, "
                        "`tools/sources.SNAPSHOT`), or first 12 digits of the sha256 of the sub-folder file "
                        "(`subdir_file.sha256` of `out/sources/locales-subdirs.sqlite`).", proof=_ATP),
    "source": D("Source: `first level` (the database of the expansion as the official installation leaves it) or the "
                "sub-folder file (`locales/<Language>/<file>.sql`, never installed).", proof="D54, " + _ATP),
    "source_date": D("ISO date of the commit of the source: snapshot commit (first level), or commit that produced these "
                     "bytes of the file (`generator/load_locales.VERSION_DATES`).", values="YYYY-MM-DD", proof="D55, " + _ATP),
    "source_column": D("Original column `table.column` of the text (`locales_quest.ObjectiveText1_loc6`, "
                       "`broadcast_text_locale.Text_lang`...): with `entity_id` (and `sub_id`), finds the value in the source.",
                       proof=_ATP),
    "reason": D("Rule that sets the text aside.", values="`R-LOC-ORPHAN` (D57) or `R-LOC-PRIORITY` (D55)", proof="D55, D57, " + _ATP),
    "detail": D("Why: what an orphan lacks (`no creature_template row`, `no quest_req_goal row`: the quest "
                "exists but the objective exists in no expansion, `<table>.<column> absent`), or the D55 criterion that "
                "beat it (`digits and $-codes`, `not a copy of the English text`, `script`, `source`), per expansion "
                "if it differs (`v: ...; w: ...`).", proof="D55, D57, " + _ATP),
    "text": D("The text, exactly as in the source (non-empty).", proof=_ATP),
})


# =================================================================================================
# Generic descriptions (applied by tools/spec.py when no specific entry exists)
# =================================================================================================
GENERIC_MASK = {
    "A": D("Existence of the record: expansions that have this key. The base row carries the values of the most "
           "recent expansion of this mask (D24); the others are in `<table>_override`.",
           values="expansion mask: bits of `meta_expansion` (1 vanilla, 2 tbc, 4 wotlk), non-contiguous allowed (5 = v + w), 1..255",
           proof="D19, D24"),
    "override": D("Expansions this override applies to (subset of the mask of the base row; two overrides of the "
                  "same key are disjoint).", values="expansion mask, 1..255", proof="D19, D24"),
    "version": D("Expansions of this version of the row. Two versions of the same key have disjoint masks "
                 "(non-overlap, checked by the auditor).", values="expansion mask, 1..255", proof="D24"),
    "set": D("Expansions where this row exists. For the same logical key, the masks are disjoint.",
             values="expansion mask, 1..255", proof="D24"),
    "meta": D("Expansions the row applies to.", values="expansion mask, 1..255", proof="D24"),
}
LOCALE = D("Language of the translation (D12).", values=LOCALES + "; mapping to the original `_locN` columns: koKR = 1, "
           "frFR = 2, deDE = 3, zhCN = 4, zhTW = 5, esES = 6, esMX = 7, ruRU = 8", proof="D12; CHECK of the model")
OVERRIDE = {
    "override_mask": D("Overridden columns (bits 0..62): bit k set means that the column of bit k (see "
                       "`meta_override_column`, word 1) takes the value of this row, NULL included.", values=">= 0, at least one bit "
                       "set (or in `override_mask_2`)", proof="D19"),
    "override_mask_2": D("Second word of the mask: the columns whose frozen bit is in word 2 of `meta_override_column` "
                         "(`schema/override_bits.py`, D50; 126 overridable columns at most per table).",
                         values=">= 0", proof="D19, D50"),
    "_column": D("Overridden value of the column of the same name of the base table, for the expansions of `expansion_mask`; "
                 "read only if its bit is set in the mask.", null="if the bit is set: the value is really NULL "
                 "for these expansions (e.g. spawn without a fixed entry, missing description); if the bit is clear: column not "
                 "overridden, the value of the base row applies", proof="D19"),
}


# =================================================================================================
# Reversibility of the generator rules (generator/rules.py), for the specification (D34 (2) is checked elsewhere)
# kind: bijective | traced (reversible through a meta_* table) | no_effect (not reversible, proven without effect
#       on what the core reads) | loss (not reversible, possible effect: data dropped)
# =================================================================================================
REVERSIBILITY_KINDS = {
    "bijective": "exactly reversible: the original value is recomputed from cmdb",
    "traced": "reversible through a tracing table of cmdb (`meta_id_remap`, `meta_recycled_id`, raw value kept)",
    "no_effect": "not reversible, but proven without effect on what the core of the expansion reads",
    "loss": "not reversible: data removed (loss accepted by a decision, or to be reviewed)",
    "decision": "not reversible by decision of the user: translation added to an expansion, or set aside between "
                "contradictory sources; each application counted with its reason (D21, D54, D55, D57)",
}
RULE_REVERSIBILITY: dict[str, tuple[str, str]] = {
    "R-NULL0": ("bijective", "NULL ↔ the single original sentinel of the column (0, or -1: item masks, inheritance "
                "of the spawn templates)"),
    "R-EMPTY": ("bijective", "NULL ↔ '' (the source never contains NULL in these columns)"),
    "R-D30": ("no_effect", "same float32 as the source: the core reads the same value (D30)"),
    "R-F32-EQ": ("no_effect", "spellings equal in float32: the core reads the same value"),
    "R-BOOL": ("no_effect", "value read as a boolean brought back to 0 / 1 according to how its core reads it: GetBool() = x > 0 "
               "(a negative value reads as false), SQLStorage 'l' and GetUInt8() != 0 = x ≠ 0; 127 → 1"),
    "R-SIGN": ("bijective", "absolute value + boolean ↔ signed value"),
    "R-FLAG": ("bijective", "projection of the `schema/flags` registry per expansion (`meta_flag_legacy`)"),
    "R-FLAG-NOOP": ("no_effect", "no-op bits in their expansion (`deprecated_noop`, D31)"),
    "R-MASK-ALL": ("no_effect", "\"all playable races / classes\" and \"unrestricted\" are treated alike by the "
                   "cores (D32)"),
    "R-SCHOOL": ("bijective", "`School` ↔ `1 << School`"),
    "R-AUTOCLOSE": ("bijective", "ms in DOUBLE PRECISION (`auto_close_ms`): raw × 1000 / 65,536 is a binary fraction, exact in double; "
                    "the inverse ms × 65,536 / 1000 gives back raw over the whole 32-bit domain (D34, no rounding any more)"),
    "R-RECYCLED": ("traced", "lineages in `meta_recycled_id`; the values do not change"),
    "R-ORPHAN-ROW": ("no_effect", "row that the core of the expansion cannot attach: parent absent from the same expansion, "
                     "or gameobject type > 35 unknown to the 3 cores"),
    "R-ORPHAN-RAW": ("traced", "the value stays in its raw slot of `gameobject_template_data` (D35)"),
    "R-ORPHAN-REF": ("no_effect", "only allowed case: `EquipmentId` of a spawn template without equipment (or negative other than -1) "
                     "→ `equipment_mode = 'none'`; Creature::LoadEquipment() returns without changing anything, as for 0 "
                     "(`item_template.startquest` is now kept raw, D34)"),
    "R-UNREAD": ("no_effect", "rows of a table that the core of the expansion never reads"),
    "R-DUP": ("no_effect", "identical rows once the dropped columns are removed"),
    "R-SUBCLASS-ANY": ("no_effect", "never read when no item class is required (D38)"),
    "R-COND-COMMENT": ("bijective", "all the comments kept, one per line, in the order of the sources"),
    "R-COND": ("traced", "original identifier in `meta_id_remap` (source_table `conditions`)"),
    "R-EQUIP": ("traced", "original identifier in `meta_id_remap` (source_table `creature_equip_template`)"),
    "R-LIST": ("traced", "personal list = 1,000,000 + entry, in `meta_id_remap`"),
    "R-BTEXT": ("bijective", "exact match (texts, language, emotes, delays) with a text of the source of the same "
                "expansion, the best translated then the smallest id: the option is rebuilt (D46, D53)"),
    "R-BTEXT-NEW": ("bijective", "the synthetic text (range of `meta_id_range`, one id per content, assigned in the order "
                    "v, t, w then `npc_text` ID and slot) carries the exact content of the option, neutral attributes (D46)"),
    "R-BTEXT-EXT": ("bijective", "`npc_text` options only: identical Blizzard text of another expansion (the best "
                    "translated then the smallest id absent from the source of the expansion, excluding orphan targets, D53); its version in the expansion is made "
                    "from the option, attributes not carried by the option neutral (0), nothing is copied from another expansion (D46)"),
    "R-ORPHAN-KEPT": ("bijective", "identity: a reference whose target is missing from the same expansion of the source is kept "
                      "as is (option of `npc_text_broadcast_text`, member of `spawn_group_spawn`); the target stays "
                      "absent from the expansion, the core ignores it or shows it empty as with the source (D35, D46, D49)"),
    "R-LINEAGE-SPLIT": ("bijective", "row of data owned by a recycled entity (table whose key starts with that of "
                        "the entity) split into one row per lineage, same values: each expansion reads the same thing (D49)"),
    "R-LOOTREF": ("bijective", "NULL ↔ `item` value equal to the id of the reference; any other value kept in `placeholder_item_id` (LootMgr reads it for grouped references, D34)"),
    "R-EMPTYSLOT": ("bijective", "an absent slot has the original default values"),
    "R-ADDON0": ("bijective", "`has_addon = 0` ↔ no addon row (columns at zero); an addon row at zero keeps `has_addon = 1` (sheath state, inheritance of the difficulty entries, D34)"),
    "R-PETAURA": ("no_effect", "1.12 / 2.4.3: the source has no effect index, the core computes it itself (first dummy effect of the spell, SpellMgr::LoadSpellPetAuras); the index stored for v / t is read by no v / t core"),
    "R-CLAMP": ("bijective", "out-of-domain value kept as is and reported"),
    "R-ACTION-ATTACK": ("bijective", "`attack` ↔ hard-coded id 2"),
    "R-EQUIP-MODE": ("bijective", "`inherit` ↔ -1, `none` ↔ 0"),
    "R-POI-ICON": ("bijective", "k → k + 1 for k < 15, 15 → 0 (D36)"),
    "R-ANIMPROGRESS": ("bijective", "(255 p + 50) div 100 over 0..100, p + 155 beyond (D36)"),
    "R-REP-X100": ("bijective", "exact × 100 (D36)"),
    "R-CLS-FALLBACK-KEPT": ("bijective", "final values of the fallback of the source ↔ its old columns: projected to "
                           "the old core (`tools/cls.project`), they give back the same columns and the same stats (D44)"),
    "R-GOSSIP-OR": ("bijective", "rows merged under a synthetic OR condition (>= 9,500,000) that keeps each condition; "
                    "only the `script_id` column (dropped by D4) told them apart"),
    "R-GOSSIP-ORDER": ("bijective", "order in which the cores choose the text of a menu (greatest legacy `condition_id` "
                       "met, else the last row without condition in primary key order) ↔ `check_order` (first met "
                       "wins): the same text is shown for every assignment of the conditions of the menu (D70)"),
    "R-LOC-EMPTY": ("no_effect", "translation row without any text: the cores ignore an empty string at load time "
                    "(`if (!str.empty())`) and `BroadcastText::GetText` falls back to English (D57)"),
    "R-LOC-ORPHAN": ("traced", "translation of an entity, child row or field that exists in no expansion: "
                     "requirement of the user, no orphan row (D57); text counted per claimed expansion and "
                     "kept, with each source that carries it, in the `legacy_locale_text` archive (D59)"),
    "R-LOC-ANCHOR": ("decision", "the translation applies only to the English text it translates (D21, D54): it stays "
                     "written for the expansions of that text, not for the expansion that claimed it"),
    "R-LOC-PRIORITY": ("decision", "a single text per field, language and expansion between contradictory sources (D55); the "
                       "text set aside stays written where it wins; beaten everywhere, it is kept in the "
                       "`legacy_locale_text` archive (D59)"),
    "R-LOC-PROPAGATED": ("decision", "translation written for an expansion whose English text is identical, in the same "
                         "lineage (D21); no source claimed it for that expansion"),
    "R-LOC-FL-SHOWN": ("bijective", "identity: first-level text of an expansion whose English text is empty there "
                       "(or, for an objective, whose `quest_req_goal` row is missing there while the quest exists), anchored by D54 "
                       "to the English text of other expansions: also written for this expansion, because its core shows it instead "
                       "of the empty English (D58); never a female text of `broadcast_text_locale` over an empty female "
                       "English (the core then takes the male texts)"),
    "R-LOC-GOAL-KEPT": ("bijective", "identity: quest objective translated by the first level of an expansion for a "
                        "slot without an English objective (no `quest_req_goal` row in any expansion), kept for "
                        "that expansion only, where its quest exists: its core loads it and sends it instead of "
                        "the empty English objective (`SMSG_QUEST_QUERY_RESPONSE`); no D21 propagation, for lack of English "
                        "text (D59)"),
}
