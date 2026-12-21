from dsl import *

# R: a double in every dialect (D30, D40): SQLite REAL affinity, MariaDB / MySQL DOUBLE, PostgreSQL float8 (REAL is float4 there)
I, B, R, X = 'INTEGER', 'BIGINT', 'DOUBLE PRECISION', 'TEXT'
V = lambda n: f'VARCHAR({n})'
# the 8 locales of the legacy _loc1.._loc8 columns, then ptBR (broadcast_text_locale only, read by no core: kept, D56)
LOCALES = "('koKR','frFR','deDE','zhCN','zhTW','esES','esMX','ruRU','ptBR')"
LOC_CHECK = f"CHECK (locale IN {LOCALES})"

# ---------------------------------------------------------------- tables dropped whole
for t, why in [
    # D4 legacy scripts
    *[(x, 'D4 legacy script (unified engine: cmangos-review/analyse-moteur/)') for x in [
        'creature_ai_scripts', 'creature_ai_summons', 'creature_ai_texts', 'dbscripts_on_creature_death',
        'dbscripts_on_creature_movement', 'dbscripts_on_event', 'dbscripts_on_go_template_use', 'dbscripts_on_go_use',
        'dbscripts_on_gossip', 'dbscripts_on_quest_end', 'dbscripts_on_quest_start', 'dbscripts_on_relay',
        'dbscripts_on_spell', 'dbscript_random_templates', 'dbscript_string', 'dbscript_string_template',
        'creature_spell_list_entry', 'creature_spell_targeting', 'creature_cooldowns', 'combat_condition',
        'unit_condition', 'script_texts', 'custom_texts', 'gossip_texts', 'scripted_areatrigger', 'scripted_event_id',
        'world_template']],
    ('creature_spell_list', "D4 legacy script; only the lists pointed to by creature_template.CharmedSpellList are kept (Position, SpellId) in creature_action_spell (D16)"),
    ('spell_scripts', 'D13: no spell_script, binding by the future unified engine'),
    # D4 movement
    *[(x, 'D4 movement (deferred, movement_path* anchor reserved)') for x in [
        'creature_movement', 'creature_movement_template', 'waypoint_path', 'waypoint_path_name', 'script_waypoint']],
    # D5
    *[(x, 'D5 pools & linking (loss accepted)') for x in [
        'pool_template', 'pool_creature', 'pool_creature_template', 'pool_gameobject', 'pool_gameobject_template',
        'pool_pool', 'creature_linking', 'creature_linking_template']],
    ('spell_template', "world DB copy: the source of the spells is the spell DB (DBC + cmangos_fixes) -> spell"),
    ('creature_template_armor', 'working copy, 0 C++ reference'),
    ('pet_levelstats_copy', 'working copy, 0 C++ reference'),
    ('creature_zone', 'dev export, 0 rows'), ('gameobject_zone', 'dev export, 0 rows'),
    ('auction', 'runtime, outside the world DB'), ('bugreport', 'runtime, outside the world DB'),
    ('logs_anticheat', 'runtime, outside the world DB'), ('logs_db_version', 'runtime, outside the world DB'),
    ('logs_spamdetect', 'runtime, outside the world DB'),
    ('db_version', 'replaced by meta_release (D62, D64)'),
    ('achievement_criteria_data', 'D17: incompatible TrinityCore enum, 0 C++ reference'),
    ('spell_bonus_data', 'D32: removed by the cores themselves (tbc s2475, wotlk 12943/14082: coefficients in spell_template), 0 C++ reference; remnant of sql/base/mangos.sql (135 t, 147 w)'),
    ('pet_familystats', 'D17: 0 C++ reference'),
    ('locales_npc_text', "0 rows in the 3 databases and in the 54 locales/ files; the translations of the options go through broadcast_text_locale (D9d)"),
]:
    drop_table(t, why)

# ================================================================= 0. foundation
domain('0. Foundation: registries, release, conditions')

T('meta_expansion', 'meta', [
    C('expansion_bit', I, check='expansion_bit IN (1, 2, 4, 8, 16, 32, 64, 128)', note='bit used in every expansion_mask'),
    C('code', V(8), note="'vanilla' | 'tbc' | 'wotlk'"),
    C('client_build', I),
], pk=['expansion_bit'], uniques=[['code']],
  doc='Known expansions. expansion_mask columns accept bits 1..128 (no table rebuild for a 4th expansion, D24);\nthe auditor rejects any bit absent from this table.')

T('meta_release', 'meta', [
    C('release_id', I, check='release_id = 1', note='always 1: a single row'),
    C('version_major', I, check='version_major >= 1', note='SS of CMDB-SS.RR-AASS.NNNN: + 1 at each human release'),
    C('version_minor', I, check='version_minor >= 0', note='RR: the schema revision within SS'),
    C('prerelease_week', I, null=True, check='prerelease_week >= 0',
      note='AASS: the week of the series (prerelease, nightly); NULL in a release'),
    C('channel', V(10), check="channel IN ('dev', 'release', 'prerelease', 'nightly')",
      note="'release' (by hand), 'prerelease' (Sunday), 'nightly' (each applied update), 'dev' = a local build"),
    C('build_date', V(20), null=True, note='ISO-8601 UTC, NULL in a local build'),
    C('title', V(80)),
    C('pending_updates', I, check='pending_updates >= 0',
      note='NNNN: updates applied since the latest anchor (nightly); 0 otherwise'),
    C('content_sha256', V(64), null=True, note='fingerprint of every table but this one (tools/release.py)'),
    C('commit_sha', V(40), null=True, note='commit of the cmdb repository the release was built from'),
], pk=['release_id'], src='db_version (replaced, D62/D64)',
  doc='Identity of the base (D62, D67): its state CMDB-SS.RR[-AASS[.NNNN]], channel and content fingerprint, compared\n'
      'by a core with the manifest of its channel. Written as a local build, completed by tools/release.py.')

_FLAG_STATUS = "status IN ('mapped', 'client_only', 'derived', 'deprecated_noop', 'reserved')"
T('meta_flag_bit', 'meta', [
    C('table_name', V(64)), C('column_name', V(64)),
    C('bit_index', I, check='bit_index BETWEEN 0 AND 62'),
    C('flag_name', V(96), note='snake_case semantic name, unique in the column'),
    C('bit_value', B, note='2^bit_index: test a value with (value & bit_value) <> 0, no shift (portable, D47)'),
    C('status', V(16), check=_FLAG_STATUS,
      note="default status: mapped / client_only stored; derived = runtime state, never stored (D31)"),
    C('meaning', X, null=True),
], pk=['table_name', 'column_name', 'bit_index'], uniques=[['table_name', 'column_name', 'flag_name']],
  doc='Semantic flag registry (D7, D20, D31), filled from schema/flags (meta_rows()): bit k of a cmdb flag column\n'
      'means the same thing in every expansion. Flags never stored (deprecated_noop, reserved) have no bit.')

T('meta_flag_legacy', 'meta', [
    C('table_name', V(64)), C('column_name', V(64)),
    C('expansion_bit', I, fk='meta_expansion(expansion_bit)'),
    C('legacy_column', V(64), note='e.g. creature_template.NpcFlags'),
    C('legacy_kind', V(8), check="legacy_kind IN ('bit', 'value', 'bool')",
      note="bit = legacy_bit is a bit number; value = one id per value (BagFamily, School 1.12); bool = 0/1 column"),
    C('legacy_bit', I, check='legacy_bit BETWEEN 0 AND 63', note='legacy bit (or value)'),
    C('legacy_value', B, note="value added to legacy_column: 2^legacy_bit ('bit'), legacy_bit ('value'), 1 ('bool'); 2^63 in two's complement"),
    C('flag_name', V(96)),
    C('bit_index', I, null=True, note='semantic bit; NULL = never stored (deprecated_noop / reserved: R-FLAG-NOOP)'),
    C('bit_value', B, null=True, note='2^bit_index (NULL with bit_index): no shift needed (portable, D47)'),
    C('status', V(16), check=_FLAG_STATUS, note='status of the flag in this expansion'),
], pk=['table_name', 'column_name', 'expansion_bit', 'legacy_column', 'legacy_bit'],
  fks=[(['table_name', 'column_name', 'bit_index'], 'meta_flag_bit', ['table_name', 'column_name', 'bit_index'])],
  indexes=[['table_name', 'column_name', 'bit_index']],
  doc='Projection of every flag into each expansion: legacy bit (or value) <-> semantic bit, a bijection on the stored\n'
      'bits (an unmapped legacy bit blocks generation, D7). A legacy column may feed two cmdb columns (UnitFlags 0x1000\n'
      '= pvp_flags in 1.12 / 2.4.3, D31 Q2).')

T('meta_flag_absence', 'meta', [
    C('table_name', V(64)), C('column_name', V(64)), C('bit_index', I),
    C('expansion_bit', I, fk='meta_expansion(expansion_bit)'),
    C('absent_policy', V(8), check="absent_policy IN ('reject', 'inert')",
      note='reject: a value of this expansion holding the flag is invalid; inert: column absent from the expansion (D31 Q1)'),
], pk=['table_name', 'column_name', 'bit_index', 'expansion_bit'],
  fks=[(['table_name', 'column_name', 'bit_index'], 'meta_flag_bit', ['table_name', 'column_name', 'bit_index'])],
  doc='Numbered flags absent from an expansion (no projection), with the policy the auditor applies (D31 Q1).')

T('meta_override_column', 'meta', [
    C('table_name', V(64)), C('column_name', V(64)),
    C('mask_word', I, check='mask_word IN (1, 2)', note='1 = override_mask, 2 = override_mask_2'),
    C('bit_index', I, check='bit_index BETWEEN 0 AND 62'),
    C('bit_value', B, note='2^bit_index: override_mask | bit_value sets it, (override_mask & bit_value) <> 0 tests it (no shift, D47)'),
], pk=['table_name', 'column_name'], uniques=[['table_name', 'mask_word', 'bit_index']],
  doc='Stable bit of each overridable column of the Pattern A tables, frozen in schema/override_bits.py (D50):\n'
      'append-only, a dropped column retires its bit, at most 126 columns (2 words).')

T('meta_absent_column', 'meta', [
    C('table_name', V(64)), C('column_name', V(64)),
    C('expansion_bit', I, fk='meta_expansion(expansion_bit)'),
], pk=['table_name', 'column_name', 'expansion_bit'],
  doc='Columns "without object" for an expansion (D24, D48): no source column of that expansion feeds them, the core of\n'
      'that expansion has nothing to read there; never overridden for it. Columns without any source column (keys,\n'
      'masks, ids made by cmdb) are not listed: they apply to every expansion.')

T('meta_id_range', 'meta', [
    C('table_name', V(64)), C('range_start', I), C('range_end', I), C('meaning', X),
], pk=['table_name', 'range_start'], checks=['range_end >= range_start'],
  doc='ID ranges reserved by cmdb (synthetic rows that do not come from Blizzard or the legacy DBs).')

T('meta_id_remap', 'meta', [
    C('source_table', V(64), note='legacy table, e.g. conditions'),
    C('source_id', I), C('expansion_bit', I, fk='meta_expansion(expansion_bit)'),
    C('target_table', V(64)), C('target_id', I),
], pk=['source_table', 'source_id', 'expansion_bit'],
  doc='Every legacy ID that changes in cmdb (content-addressed conditions and equipment, personal vendor/trainer lists).\nUsed by the key-coverage audit (D23) and by tools; not read by the core.')

T('meta_recycled_id', 'meta', [
    C('table_name', V(64)), C('entity_id', I),
    C('lineage', I, check='lineage >= 1', note='1 = oldest entity behind this ID'),
    C('expansion_mask', I, check=MASK_CHECK),
    C('label', X),
], pk=['table_name', 'entity_id', 'lineage'],
  doc='IDs reused by Blizzard for a different entity (creature 29 Dragon Spawn v -> Kanrethad w).\nNo row, child or translation may span two lineages (auditor); locale propagation stops at a lineage (D21).')

T('meta_go_type_field', 'meta', [
    C('go_type', I, check='go_type BETWEEN 0 AND 63'),
    C('data_index', I, check='data_index BETWEEN 0 AND 23'),
    C('expansion_mask', I, check=MASK_CHECK),
    C('field_name', V(64)),
    C('unit', V(16), null=True, note="'ms' for normalised durations, NULL = raw"),
    C('ref_kind', V(32), null=True, note="promoted FK column name, or referenced store (e.g. 'spell')"),
], pk=['go_type', 'data_index', 'expansion_mask'], src='GameObject.h unions of the 3 cores (D14)',
  doc='Meaning of gameobject_template data0..23 per type and expansion (D14).')

T('conditions', 'meta', [
    C('id', I),
    C('condition_type', I, src='conditions.type'),
    C('value_1', B, src='conditions.value1'), C('value_2', B, src='conditions.value2'),
    C('value_3', B, src='conditions.value3'), C('value_4', B, src='conditions.value4'),
    C('flags', B, src='conditions.flags', note='semantic flags (registry conditions.flags)'),
    C('comment', X, null=True, src='conditions.comments',
      note='every distinct comment of the merged source rows, one per line (v, t, w order; R-COND-COMMENT)'),
], pk=['id'], uniques=[['condition_type', 'value_1', 'value_2', 'value_3', 'value_4', 'flags']],
  src='conditions (v/t/w), content-addressed', doc=(
    'Content-addressed: one row per distinct (type, values, flags) over the 3 expansions, no expansion_mask\n'
    '(a condition is a value; the rows that reference it carry the mask). Legacy id kept when free (w > t > v),\n'
    'otherwise reallocated; every change is in meta_id_remap. Types -1/-2 (AND/OR) reference other ids in\n'
    'value_1..value_4 (value_3 / value_4 optional, 0 = unused: Conditions.cpp Meets), type -3 (NOT) in value_1;\n'
    'all remapped, acyclic (auditor).'),
  drops=[('conditions.condition_entry', '-> conditions.id (canonical key, remap traced in meta_id_remap)')])

T('string_id', 'identity', [C('id', I, src='string_id.Id')], pk=['id'], src='string_id')
T('string_id_version', 'version', [
    C('string_id', I, fk='string_id(id)', src='string_id.Id'),
    C('name', V(255), src='string_id.Name'),
], pk=['string_id'], src='string_id')

T('worldstate_name', 'version', [
    C('worldstate_id', I, src='worldstate_name.Id'),
    C('name', X, src='worldstate_name.Name'),
], pk=['worldstate_id'], src='worldstate_name')

T('worldstate_expression', 'identity', [C('id', I, src='worldstate_expression.Id')], pk=['id'], src='worldstate_expression')
T('worldstate_expression_version', 'version', [
    C('worldstate_expression_id', I, fk='worldstate_expression(id)', src='worldstate_expression.Id'),
    C('expression', X, src='worldstate_expression.Expression'),
], pk=['worldstate_expression_id'], src='worldstate_expression')

T('command', 'version', [
    C('name', V(64), src='command.name'),
    C('security', I, src='command.security'),
    C('help', X, null=True, src='command.help'),
], pk=['name'], src='command')

T('reserved_name', 'set', [C('name', V(16), src='reserved_name.name')], pk=['name'], src='reserved_name (0 rows)')

T('warden_scan', 'version', [
    C('id', I, src='warden_scans.id'),
    C('scan_type', I, src='warden_scans.type'),
    C('target_text', X, null=True, src='warden_scans.str'),
    C('data_hex', X, null=True, src='warden_scans.data'),
    C('address', B, src='warden_scans.address'),
    C('length', I, null=True, src='warden_scans.length'),
    C('expected_result', X, null=True, src='warden_scans.result'),
    C('flags', B, src='warden_scans.flags', note='semantic flags: build bits differ per expansion (v 0x4 = Windows 1.12.2, t/w 0x4 = Mac), D31'),
    C('comment', X, null=True, src='warden_scans.comment'),
], pk=['id'], src='warden_scans', doc='Client memory offsets differ per client build: one version per expansion, no remap needed.')

T('server_string', 'identity', [C('id', I, src='mangos_string.entry')], pk=['id'], src='mangos_string')
T('server_string_version', 'version', [
    C('server_string_id', I, fk='server_string(id)', src='mangos_string.entry'),
    C('content', X, src='mangos_string.content_default'),
], pk=['server_string_id'], src='mangos_string')

# ================================================================= 1. texts
domain('1. Texts and dialogues')

T('broadcast_text', 'identity', [C('id', I, src='broadcast_text.Id')], pk=['id'], src='broadcast_text (+ npc_text slots without exact match, id >= 1000000, D9d)')
T('broadcast_text_version', 'version', [
    C('broadcast_text_id', I, fk='broadcast_text(id)', src='broadcast_text.Id'),
    C('text_male', X, null=True, src=['broadcast_text.Text', 'npc_text.text0_0..text7_0']),
    C('text_female', X, null=True, src=['broadcast_text.Text1', 'npc_text.text0_1..text7_1']),
    C('chat_type', I, src='broadcast_text.ChatTypeID'),
    C('language_id', I, src=['broadcast_text.LanguageID', 'npc_text.lang0..lang7']),
    C('player_condition_id', I, src='broadcast_text.ConditionID', note='PlayerCondition (client), not cmdb conditions'),
    C('emotes_id', I, src='broadcast_text.EmotesID'),
    C('flags', B, src='broadcast_text.Flags', note='semantic flags (retail mirror, client_only)'),
    C('sound_id_1', I, src='broadcast_text.SoundEntriesID1'),
    C('sound_id_2', I, src='broadcast_text.SoundEntriesID2'),
    C('emote_id_1', I, src=['broadcast_text.EmoteID1', 'npc_text.em0_1..em7_1']),
    C('emote_id_2', I, src=['broadcast_text.EmoteID2', 'npc_text.em0_3..em7_3']),
    C('emote_id_3', I, src=['broadcast_text.EmoteID3', 'npc_text.em0_5..em7_5']),
    C('emote_delay_1', I, src=['broadcast_text.EmoteDelay1', 'npc_text.em0_0..em7_0']),
    C('emote_delay_2', I, src=['broadcast_text.EmoteDelay2', 'npc_text.em0_2..em7_2']),
    C('emote_delay_3', I, src=['broadcast_text.EmoteDelay3', 'npc_text.em0_4..em7_4']),
], pk=['broadcast_text_id'], src='broadcast_text',
  drops=[('broadcast_text.VerifiedBuild', 'sniff metadata, 0 C++ read')])

T('npc_text', 'identity', [C('id', I, src=['npc_text.ID', 'npc_text_broadcast_text.Id'])], pk=['id'],
  src='npc_text + npc_text_broadcast_text (disjoint ids)')
T('npc_text_version', 'version', [
    C('npc_text_id', I, fk='npc_text(id)', src=['npc_text.ID', 'npc_text_broadcast_text.Id']),
], pk=['npc_text_id'], src='npc_text, npc_text_broadcast_text',
  doc='Header of an ordered list (8 gossip options): the list is versioned as a whole (D25).')
T('npc_text_option', 'set', [
    C('npc_text_id', I, src=['npc_text.ID', 'npc_text_broadcast_text.Id']),
    C('slot', I, check='slot BETWEEN 0 AND 7', note='option index 0..7 (sent in order)'),
    C('broadcast_text_id', I, fk='broadcast_text(id)', src=['npc_text_broadcast_text.BroadcastTextId0..7', 'npc_text.text*_*, lang*, em*_* (exact match, D9d)']),
    C('probability', R, src=['npc_text.prob0..prob7', 'npc_text_broadcast_text.Prob0..Prob7']),
], pk=['npc_text_id', 'expansion_mask', 'slot'], mask_after='npc_text_id',
  fks=[(['npc_text_id', 'expansion_mask'], 'npc_text_version', ['npc_text_id', 'expansion_mask'])],
  src='npc_text, npc_text_broadcast_text')

T('gossip_menu', 'identity', [C('id', I, src='gossip_menu.entry')], pk=['id'],
  src='gossip_menu.entry (+ every id referenced by creature/GO templates and options)')
T('gossip_menu_text', 'set', [
    C('gossip_menu_id', I, fk='gossip_menu(id)', src='gossip_menu.entry'),
    C('npc_text_id', I, fk='npc_text(id)', src='gossip_menu.text_id'),
    C('condition_id', I, null=True, fk='conditions(id)', src='gossip_menu.condition_id'),
    C('check_order', I, check='check_order >= 1', src='gossip_menu.condition_id', note='texts tried from 1 up, the first met is shown'),
], pk=['gossip_menu_id', 'npc_text_id', 'expansion_mask'], src='gossip_menu',
  drops=[('gossip_menu.script_id', 'D4 (dbscripts_on_gossip)')])

T('gossip_menu_option', 'set', [
    C('gossip_menu_id', I, fk='gossip_menu(id)', src='gossip_menu_option.menu_id'),
    C('option_index', I, src='gossip_menu_option.id'),
    C('option_icon', I, src='gossip_menu_option.option_icon'),
    C('option_text', X, null=True, src='gossip_menu_option.option_text'),
    C('option_broadcast_text_id', I, null=True, fk='broadcast_text(id)', src='gossip_menu_option.option_broadcast_text'),
    C('option_type', I, src='gossip_menu_option.option_id'),
    C('required_npc_flags', B, src='gossip_menu_option.npc_option_npcflag', note='semantic flags (npc_flags bits)'),
    C('action_menu_id', I, null=True, fk='gossip_menu(id)', src='gossip_menu_option.action_menu_id', note='NULL = none'),
    C('action_closes_gossip', I, check='action_closes_gossip IN (0, 1)', src='gossip_menu_option.action_menu_id', note='legacy -1'),
    C('action_poi_id', I, null=True, fk='point_of_interest(id)', src='gossip_menu_option.action_poi_id'),
    C('box_coded', I, check='box_coded IN (0, 1)', src='gossip_menu_option.box_coded'),
    C('box_money', I, src='gossip_menu_option.box_money'),
    C('box_text', X, null=True, src='gossip_menu_option.box_text'),
    C('box_broadcast_text_id', I, null=True, fk='broadcast_text(id)', src='gossip_menu_option.box_broadcast_text'),
    C('condition_id', I, null=True, fk='conditions(id)', src='gossip_menu_option.condition_id'),
], pk=['gossip_menu_id', 'option_index', 'expansion_mask'], mask_after='option_index', src='gossip_menu_option',
  checks=['NOT (action_closes_gossip = 1 AND action_menu_id IS NOT NULL)'],
  drops=[('gossip_menu_option.action_script_id', 'D4 (dbscripts_on_gossip)')])

T('page_text', 'identity', [C('id', I, src='page_text.entry')], pk=['id'], src='page_text')
T('page_text_version', 'version', [
    C('page_text_id', I, fk='page_text(id)', src='page_text.entry'),
    C('text', X, src='page_text.text'),
    C('next_page_id', I, null=True, fk='page_text(id)', src='page_text.next_page'),
], pk=['page_text_id'], src='page_text')

T('point_of_interest', 'identity', [C('id', I, src='points_of_interest.entry')], pk=['id'], src='points_of_interest')
T('point_of_interest_version', 'version', [
    C('point_of_interest_id', I, fk='point_of_interest(id)', src='points_of_interest.entry'),
    C('pos_x', R, src='points_of_interest.x'), C('pos_y', R, src='points_of_interest.y'),
    C('icon', I, src='points_of_interest.icon'), C('flags', B, src='points_of_interest.flags', note='semantic flags (retail POI flags, client_only)'),
    C('importance', I, src='points_of_interest.data'),
    C('icon_name', X, src='points_of_interest.icon_name'),
], pk=['point_of_interest_id'], src='points_of_interest')

T('creature_quest_greeting', 'version', [
    C('creature_id', I, fk='creature_template(entry)', src='questgiver_greeting.Entry', note='Type = 0'),
    C('text', X, src='questgiver_greeting.Text'),
    C('emote_id', I, src='questgiver_greeting.EmoteId'),
    C('emote_delay_ms', I, src='questgiver_greeting.EmoteDelay'),
], pk=['creature_id'], src='questgiver_greeting (Type 0)', drops=[('questgiver_greeting.Type', 'scission into two tables (D17)')])
T('gameobject_quest_greeting', 'version', [
    C('gameobject_id', I, fk='gameobject_template(entry)', src='questgiver_greeting.Entry', note='Type = 1'),
    C('text', X, src='questgiver_greeting.Text'),
    C('emote_id', I, src='questgiver_greeting.EmoteId'),
    C('emote_delay_ms', I, src='questgiver_greeting.EmoteDelay'),
], pk=['gameobject_id'], src='questgiver_greeting (Type 1)')
T('trainer_greeting', 'version', [
    C('creature_id', I, fk='creature_template(entry)', src='trainer_greeting.Entry'),
    C('text', X, src='trainer_greeting.Text'),
], pk=['creature_id'], src='trainer_greeting')

# ================================================================= 2. creatures
domain('2. Creatures: templates, CLS, equipment, satellites')

ct = 'creature_template'
T('creature_template', 'A', [
    C('entry', I, src=f'{ct}.Entry'),
    C('name', X, src=f'{ct}.Name'),
    C('subname', X, null=True, src=f'{ct}.SubName'),
    C('icon_name', X, null=True, src=f'{ct}.IconName'),
    C('min_level', I, src=f'{ct}.MinLevel'), C('max_level', I, src=f'{ct}.MaxLevel'),
    C('faction', I, src=f'{ct}.Faction'),
    C('scale', R, src=f'{ct}.Scale'),
    C('family', I, src=f'{ct}.Family'), C('creature_type', I, src=f'{ct}.CreatureType'),
    C('inhabit_flags', B, src=f'{ct}.InhabitType', note='semantic flags'),
    C('regen_flags', B, src=f'{ct}.RegenerateStats', note='semantic flags'),
    C('racial_leader', I, check='racial_leader IN (0, 1)', src=f'{ct}.RacialLeader'),
    C('npc_flags', B, src=f'{ct}.NpcFlags', note='semantic flags'),
    C('unit_flags', B, src=f'{ct}.UnitFlags', note='semantic flags (v/t: 0x1000 PvP -> pvp_flags, D31 Q2)'),
    C('unit_flags_2', B, src=f'{ct}.UnitFlags2', note='semantic flags (w only; inert in v/t, D31 Q1)'),
    C('dynamic_flags', B, src=f'{ct}.DynamicFlags', note='semantic flags'),
    C('creature_flags', B, src=[f'{ct}.ExtraFlags', f'{ct}.Civilian'], note='semantic flags (server)'),
    C('creature_type_flags', B, src=f'{ct}.CreatureTypeFlags', note='semantic flags (client)'),
    C('static_flags_1', B, src=f'{ct}.StaticFlags1', note='semantic flags'),
    C('static_flags_2', B, src=f'{ct}.StaticFlags2', note='semantic flags'),
    C('static_flags_3', B, src=f'{ct}.StaticFlags3', note='semantic flags'),
    C('static_flags_4', B, src=f'{ct}.StaticFlags4', note='semantic flags'),
    C('immunity_flags', B, src=f'{ct}.ImmunityFlags', note='semantic flags (server: area / chain effect immunity)'),
    C('speed_walk', R, src=f'{ct}.SpeedWalk'), C('speed_run', R, src=f'{ct}.SpeedRun'),
    C('hover_height', R, src=f'{ct}.HoverHeight'),
    C('detection_range', R, src=f'{ct}.Detection'), C('call_for_help_range', R, src=f'{ct}.CallForHelp'),
    C('pursuit_ms', I, src=f'{ct}.Pursuit'), C('leash_range', R, src=f'{ct}.Leash'),
    C('unit_class', I, src=f'{ct}.UnitClass'), C('creature_rank', I, src=f'{ct}.Rank'),
    C('expansion', I, src=f'{ct}.Expansion', note='CLS expansion column'),
    C('health_multiplier', R, src=f'{ct}.HealthMultiplier', check='health_multiplier >= 0'),
    C('power_multiplier', R, src=f'{ct}.PowerMultiplier', check='power_multiplier >= 0'),
    C('damage_multiplier', R, src=f'{ct}.DamageMultiplier', check='damage_multiplier >= 0'),
    C('damage_variance', R, src=f'{ct}.DamageVariance'),
    C('armor_multiplier', R, src=f'{ct}.ArmorMultiplier', check='armor_multiplier >= 0'),
    C('experience_multiplier', R, src=f'{ct}.ExperienceMultiplier'),
    C('strength_multiplier', R, src=f'{ct}.StrengthMultiplier'), C('agility_multiplier', R, src=f'{ct}.AgilityMultiplier'),
    C('stamina_multiplier', R, src=f'{ct}.StaminaMultiplier'), C('intellect_multiplier', R, src=f'{ct}.IntellectMultiplier'),
    C('spirit_multiplier', R, src=f'{ct}.SpiritMultiplier'),
    C('melee_attack_time_ms', I, src=f'{ct}.MeleeBaseAttackTime'), C('ranged_attack_time_ms', I, src=f'{ct}.RangedBaseAttackTime'),
    C('damage_school', I, src=f'{ct}.DamageSchool'),
    C('min_loot_gold', I, src=f'{ct}.MinLootGold'), C('max_loot_gold', I, src=f'{ct}.MaxLootGold'),
    C('loot_id', I, null=True, src=f'{ct}.LootId', note="loot_item/loot_reference_link where loot_type = 'creature'"),
    C('pickpocket_loot_id', I, null=True, src=f'{ct}.PickpocketLootId'),
    C('skinning_loot_id', I, null=True, src=f'{ct}.SkinningLootId'),
    C('kill_credit_1', I, null=True, fk='creature_template(entry)', src=f'{ct}.KillCredit1'),
    C('kill_credit_2', I, null=True, fk='creature_template(entry)', src=f'{ct}.KillCredit2'),
    C('mechanic_immune_mask', B, src=f'{ct}.MechanicImmuneMask', note='semantic flags: bit = SpellMechanic id - 1, one bit per id (D31 Q6)'),
    C('school_immune_mask', B, src=f'{ct}.SchoolImmuneMask', note='semantic flags: bit = school id'),
    C('pet_spell_data_id', I, src=f'{ct}.PetSpellDataId', note='CreatureSpellData.dbc'),
    C('trainer_type', I, src=f'{ct}.TrainerType'), C('trainer_spell_id', I, null=True, src=f'{ct}.TrainerSpell'),
    C('trainer_class', I, src=f'{ct}.TrainerClass'), C('trainer_race', I, src=f'{ct}.TrainerRace'),
    C('gossip_menu_id', I, null=True, fk='gossip_menu(id)', src=f'{ct}.GossipMenuId'),
    C('interaction_pause_ms', I, src=f'{ct}.InteractionPauseTimer'),
    C('corpse_decay_sec', I, src=f'{ct}.CorpseDecay'),
    C('string_id_1', I, null=True, fk='string_id(id)', src=f'{ct}.StringId1'),
    C('string_id_2', I, null=True, fk='string_id(id)', src=f'{ct}.StringId2'),
    C('equipment_id', I, null=True, fk='creature_equipment(id)', src=f'{ct}.EquipmentTemplateId', note='content-addressed id (meta_id_remap)'),
    C('movement_info_id', I, src=f'{ct}.MovementTemplateId', note='CreatureMovementInfo.dbc, sent to client (D15)'),
    C('vehicle_id', I, src=f'{ct}.VehicleTemplateId', note='Vehicle.dbc'),
    C('mount_display_id', I, src='creature_template_addon.mount'),
    C('stand_state', I, src='creature_template_addon.stand_state'),
    C('sheath_state', I, src='creature_template_addon.sheath_state'),
    C('emote_id', I, src='creature_template_addon.emote'),
    C('move_flags', B, src='creature_template_addon.moveflags', note='semantic flags: levitate only (w SPLINEFLAG_FLYING), other bits R-FLAG-NOOP (D31 Q3)'),
    C('pvp_flags', B, src=['creature_template_addon.pvp_flags', f'{ct}.UnitFlags'], note='semantic flags: the single PvP flag (v/t UnitFlags 0x1000, w pvp_flags 0x1) + UNIT_FIELD_BYTES_2 bits; exact per expansion (D31 Q1, Q2)'),
    C('has_addon', I, check='has_addon IN (0, 1)',
      note='1 = a creature_template_addon row exists: the core writes its sheath state and a difficulty entry does not inherit the addon of its normal entry; 0 = no row (addon columns at zero, R-ADDON0)'),
], pk=['entry'], src='creature_template + creature_template_addon (1-1)', drops=[
    (f'{ct}.Timeout', 'constant 0 and 0 C++ read (member never read)'),
    (f'{ct}.MovementType', 'D4 mouvement'), (f'{ct}.SpellList', 'D4 (creature_spell_list)'),
    (f'{ct}.AIName', 'D4'), (f'{ct}.ScriptName', 'D4'),
    (f'{ct}.TrainerTemplateId', '-> creature_trainer_list (D9a)'), (f'{ct}.VendorTemplateId', '-> creature_vendor_list (D9a)'),
    (f'{ct}.CharmedSpellList', "-> creature_action_spell bar_kind 'charmed' (D16)"),
    *[(f'{ct}.DisplayId{i}', '-> creature_model') for i in range(1, 5)],
    *[(f'{ct}.DisplayIdProbability{i}', '-> creature_model') for i in range(1, 5)],
    *[(f'{ct}.Resistance{s}', '-> creature_resistance') for s in ['Holy', 'Fire', 'Nature', 'Frost', 'Shadow', 'Arcane']],
    (f'{ct}.HeroicEntry', '-> creature_difficulty'), *[(f'{ct}.DifficultyEntry{i}', '-> creature_difficulty') for i in range(1, 4)],
    *[(f'{ct}.QuestItem{i}', '-> creature_quest_item') for i in range(1, 7)],
    ('creature_template_addon.entry', '= creature_template.entry (fusion 1-1)'),
    ('creature_template_addon.auras', '-> creature_template_aura'),
], doc='Pattern A (D19): one canonical row per entry, values of the most recent expansion that has it;\ncreature_template_override holds the other expansions. expansion_mask = existence.')

T('creature_model', 'set', [
    C('creature_id', I, fk='creature_template(entry)', src=f'{ct}.Entry'),
    C('slot', I, check='slot BETWEEN 1 AND 4'),
    C('display_id', I, src=r(ct + '.DisplayId{}', 1, 4)),
    C('probability', R, src=r(ct + '.DisplayIdProbability{}', 1, 4)),
], pk=['creature_id', 'slot', 'expansion_mask'], mask_after='slot', src='creature_template.DisplayId1..4, DisplayIdProbability1..4',
  doc='Row only for a slot whose (display, probability) is not (0, 0).')

T('creature_difficulty', 'set', [
    C('creature_id', I, fk='creature_template(entry)', src=f'{ct}.Entry'),
    C('difficulty', I, check='difficulty BETWEEN 1 AND 3'),
    C('difficulty_entry', I, fk='creature_template(entry)', src=[f'{ct}.HeroicEntry', *r(ct + '.DifficultyEntry{}', 1, 3)]),
], pk=['creature_id', 'difficulty', 'expansion_mask'], mask_after='difficulty', src='HeroicEntry (t) = difficulty 1; DifficultyEntry1..3 (w)')

T('creature_resistance', 'set', [
    C('creature_id', I, fk='creature_template(entry)', src=f'{ct}.Entry'),
    C('school', I, check='school BETWEEN 1 AND 6', note='1 holy .. 6 arcane (SpellSchools)'),
    C('resistance', I, src=r(ct + '.Resistance{}', 1, 0) + [f'{ct}.Resistance{s}' for s in ['Holy', 'Fire', 'Nature', 'Frost', 'Shadow', 'Arcane']]),
], pk=['creature_id', 'school', 'expansion_mask'], mask_after='school', src='creature_template.Resistance*')

T('creature_quest_item', 'set', [
    C('creature_id', I, fk='creature_template(entry)', src=f'{ct}.Entry'),
    C('slot', I, check='slot BETWEEN 1 AND 6'),
    C('item_id', I, fk='item_template(entry)', src=r(ct + '.QuestItem{}', 1, 6)),
], pk=['creature_id', 'slot', 'expansion_mask'], mask_after='slot', src='creature_template.QuestItem1..6 (w)')

T('creature_template_aura', 'set', [
    C('creature_id', I, fk='creature_template(entry)', src='creature_template_addon.entry'),
    C('spell_id', I, fk='spell(id)', src='creature_template_addon.auras'),
], pk=['creature_id', 'spell_id'], src='creature_template_addon.auras (space-separated list)')

T('creature_immunity', 'set', [
    C('creature_id', I, fk='creature_template(entry)', src='creature_immunities.Entry'),
    C('set_id', I, src='creature_immunities.SetId'),
    C('immunity_type', I, src='creature_immunities.Type'),
    C('immunity_value', I, src='creature_immunities.Value'),
], pk=['creature_id', 'set_id', 'immunity_type', 'immunity_value'], src='creature_immunities')

T('creature_action_spell', 'set', [
    C('creature_id', I, fk='creature_template(entry)', src=['creature_template_spells.entry', f'{ct}.CharmedSpellList']),
    C('bar_kind', V(8), check="bar_kind IN ('template', 'charmed')", note='D16'),
    C('set_id', I, src='creature_template_spells.setId', note='0 for charmed'),
    C('slot', I, src=['creature_template_spells.spell1..spell10 (index)', 'creature_spell_list.Position']),
    C('action_type', V(8), check="action_type IN ('spell', 'attack')", note="'attack' = legacy spell id 2 (COMMAND_ATTACK)"),
    C('spell_id', I, null=True, fk='spell(id)', src=['creature_template_spells.spell1..spell10', 'creature_spell_list.SpellId']),
], pk=['creature_id', 'bar_kind', 'set_id', 'slot', 'expansion_mask'], mask_after='slot',
  checks=["(action_type = 'spell' AND spell_id IS NOT NULL) OR (action_type = 'attack' AND spell_id IS NULL)"],
  src='creature_template_spells + creature_spell_list rows of CharmedSpellList', drops=[
    *[(f'creature_spell_list.{c}', 'D4 (spell list AI)') for c in ['Id', 'Flags', 'CombatCondition', 'TargetId', 'ScriptId', 'Availability', 'Probability', 'InitialMin', 'InitialMax', 'RepeatMin', 'RepeatMax', 'Comments']],
  ])

T('creature_onkill_reputation', 'version', [
    C('creature_id', I, fk='creature_template(entry)', src='creature_onkill_reputation.creature_id'),
    C('faction_id_1', I, null=True, src='creature_onkill_reputation.RewOnKillRepFaction1'),
    C('max_standing_1', I, src='creature_onkill_reputation.MaxStanding1'),
    C('is_team_award_1', I, check='is_team_award_1 IN (0, 1)', src='creature_onkill_reputation.IsTeamAward1', note='127 -> 1 (R-BOOL)'),
    C('value_1', I, src='creature_onkill_reputation.RewOnKillRepValue1'),
    C('faction_id_2', I, null=True, src='creature_onkill_reputation.RewOnKillRepFaction2'),
    C('max_standing_2', I, src='creature_onkill_reputation.MaxStanding2'),
    C('is_team_award_2', I, check='is_team_award_2 IN (0, 1)', src='creature_onkill_reputation.IsTeamAward2', note='127 -> 1 (R-BOOL)'),
    C('value_2', I, src='creature_onkill_reputation.RewOnKillRepValue2'),
    C('team_dependent', I, check='team_dependent IN (0, 1)', src='creature_onkill_reputation.TeamDependent'),
], pk=['creature_id'], src='creature_onkill_reputation')

T('creature_classlevelstats', 'version', [
    C('unit_class', I, src='creature_template_classlevelstats.Class'),
    C('level', I, src='creature_template_classlevelstats.Level'),
    C('base_health_exp0', I, src='creature_template_classlevelstats.BaseHealthExp0'),
    C('base_health_exp1', I, src='creature_template_classlevelstats.BaseHealthExp1'),
    C('base_health_exp2', I, src='creature_template_classlevelstats.BaseHealthExp2'),
    C('base_mana', I, src='creature_template_classlevelstats.BaseMana'),
    C('base_damage_exp0', R, src='creature_template_classlevelstats.BaseDamageExp0'),
    C('base_damage_exp1', R, src='creature_template_classlevelstats.BaseDamageExp1'),
    C('base_damage_exp2', R, src='creature_template_classlevelstats.BaseDamageExp2'),
    C('base_melee_ap', R, src='creature_template_classlevelstats.BaseMeleeAttackPower'),
    C('base_ranged_ap', R, src='creature_template_classlevelstats.BaseRangedAttackPower'),
    C('base_armor', I, src='creature_template_classlevelstats.BaseArmor'),
    C('strength', I, src='creature_template_classlevelstats.Strength'),
    C('agility', I, src='creature_template_classlevelstats.Agility'),
    C('stamina', I, src='creature_template_classlevelstats.Stamina'),
    C('intellect', I, src='creature_template_classlevelstats.Intellect'),
    C('spirit', I, src='creature_template_classlevelstats.Spirit'),
], pk=['unit_class', 'level'], src='creature_template_classlevelstats (CLS; values of cmangos-review/cls/ integrated at stage 3)')

# D42: archive of the pre-CLS stats dropped from creature_template by D41 (never read by a core: the prefix legacy_
# is reserved to archives), and the explicit corrections of the CLS result (empty at first; projection to the old
# cores: tools/cls.py).
T('legacy_creature_stats', 'version', [
    C('creature_id', I, fk='creature_template(entry)', src=f'{ct}.Entry'),
    C('min_level_health', B, src=f'{ct}.MinLevelHealth'),
    C('max_level_health', B, src=f'{ct}.MaxLevelHealth'),
    C('min_level_mana', B, src=f'{ct}.MinLevelMana'),
    C('max_level_mana', B, src=f'{ct}.MaxLevelMana'),
    C('min_melee_dmg', R, src=f'{ct}.MinMeleeDmg'),
    C('max_melee_dmg', R, src=f'{ct}.MaxMeleeDmg'),
    C('min_ranged_dmg', R, src=f'{ct}.MinRangedDmg'),
    C('max_ranged_dmg', R, src=f'{ct}.MaxRangedDmg'),
    C('armor', B, src=f'{ct}.Armor'),
    C('melee_attack_power', B, src=f'{ct}.MeleeAttackPower'),
    C('ranged_attack_power', I, src=f'{ct}.RangedAttackPower'),
    C('damage_multiplier_old', R, src=f'{ct}.DamageMultiplierOLD'),
    C('damage_variance_old', R, src=f'{ct}.DamageVarianceOLD'),
], pk=['creature_id'], src='creature_template (pre-CLS columns and *OLD, D41 / D42)',
  doc='ARCHIVE (D42), never read by a core: the pre-CLS stats and *OLD columns of creature_template, exact per expansion\n'
      '(identical rows merged). Reference for tools/cls_check.py; the capability of fixed stats is creature_cls_override.')

T('legacy_classlevelstats', 'version', [
    C('unit_class', I, src='creature_template_classlevelstats.Class'),
    C('level', I, src='creature_template_classlevelstats.Level'),
    C('base_damage_exp0_old', R, src='creature_template_classlevelstats.BaseDamageExp0OLD'),
    C('base_damage_exp1_old', R, src='creature_template_classlevelstats.BaseDamageExp1OLD'),
    C('base_damage_exp2_old', R, src='creature_template_classlevelstats.BaseDamageExp2OLD'),
], pk=['unit_class', 'level'], src='creature_template_classlevelstats (*OLD, D7 / D45)',
  doc='ARCHIVE (D45), never read by a core: the base damage of the CLS table before the 2026 rework (*OLD), exact per\n'
      'expansion; with legacy_creature_stats.damage_*_old it gives back the old damage formula.')

T('creature_cls_override', 'version', [
    C('creature_id', I, fk='creature_template(entry)'),
    C('health_min', B, null=True, check='health_min >= 0', note='max health at min_level (old format: linear between the two ends)'),
    C('health_max', B, null=True, check='health_max >= 0', note='max health at max_level'),
    C('mana_min', B, null=True, check='mana_min >= 0', note='max mana at min_level'),
    C('mana_max', B, null=True, check='mana_max >= 0', note='max mana at max_level'),
    C('armor', B, null=True, check='armor >= 0', note='armor, every level'),
    C('melee_damage_min', R, null=True, note='main hand min damage per hit, every level'),
    C('melee_damage_max', R, null=True, note='main hand max damage per hit, every level'),
    C('ranged_damage_min', R, null=True, note='ranged min damage per hit, every level'),
    C('ranged_damage_max', R, null=True, note='ranged max damage per hit, every level'),
    C('melee_attack_power', B, null=True, note='melee attack power (UNIT_FIELD_ATTACK_POWER), every level'),
    C('ranged_attack_power', B, null=True, note='ranged attack power (UNIT_FIELD_RANGED_ATTACK_POWER), every level'),
], pk=['creature_id'], checks=[
    'health_min IS NOT NULL OR health_max IS NOT NULL OR mana_min IS NOT NULL OR mana_max IS NOT NULL OR armor IS NOT NULL '
    'OR melee_damage_min IS NOT NULL OR melee_damage_max IS NOT NULL OR ranged_damage_min IS NOT NULL '
    'OR ranged_damage_max IS NOT NULL OR melee_attack_power IS NOT NULL OR ranged_attack_power IS NOT NULL'],
  doc='Explicit corrections of the CLS result (D42): final stats without auras; NULL = the value CLS computes.\n'
      'At first only the creatures whose source selects the pre-CLS fallback (R-CLS-FALLBACK-KEPT, D44); corrections\n'
      'after verification (tools/cls_check.py). Semantics and projection to the old cores (their fallback: negative\n'
      'multiplier + fixed columns): tools/cls.py.')

T('creature_equipment', 'meta', [
    C('id', I),
    C('main_hand_item_id', I, null=True, fk='item_template(entry)', src='creature_equip_template.equipentry1'),
    C('off_hand_item_id', I, null=True, fk='item_template(entry)', src='creature_equip_template.equipentry2'),
    C('ranged_item_id', I, null=True, fk='item_template(entry)', src='creature_equip_template.equipentry3'),
    *[C(f'raw_display_id_{i}', I, null=True, src=f'creature_equip_template_raw.equipmodel{i}') for i in (1, 2, 3)],
    *[C(f'raw_info_{i}', B, null=True, src=f'creature_equip_template_raw.equipinfo{i}') for i in (1, 2, 3)],
    *[C(f'raw_slot_{i}', I, null=True, src=f'creature_equip_template_raw.equipslot{i}') for i in (1, 2, 3)],
], pk=['id'], src='creature_equip_template (v/t/w) + creature_equip_template_raw (t), content-addressed', doc=(
    'Content-addressed: one row per distinct item triplet, no expansion_mask (the referencing rows carry it).\n'
    'A raw row (2.4.3 creature_equip_template_raw, deprecated format still read by the core: display id, packed item\n'
    'info and inventory slot per hand) has its item ids NULL and its raw_* columns filled (D34).\n'
    'Uniqueness of the triplet is guaranteed by the generator and the auditor: a SQL UNIQUE would not see\n'
    'duplicates with NULL slots (B5). Legacy ids in meta_id_remap.'),
  drops=[('creature_equip_template.entry', '-> creature_equipment.id (canonical key, meta_id_remap)'),
         ('creature_equip_template_raw.entry', '-> creature_equipment.id (canonical key, meta_id_remap)')])

T('creature_model_info', 'version', [
    C('display_id', I, src='creature_model_info.modelid'),
    C('bounding_radius', R, src='creature_model_info.bounding_radius'),
    C('combat_reach', R, src='creature_model_info.combat_reach'),
    C('speed_walk', R, src='creature_model_info.SpeedWalk'), C('speed_run', R, src='creature_model_info.SpeedRun'),
    C('gender', I, src='creature_model_info.gender'),
    C('other_gender_display_id', I, src='creature_model_info.modelid_other_gender'),
    C('alternative_display_id', I, src='creature_model_info.modelid_alternative'),
], pk=['display_id'], src='creature_model_info')

T('creature_model_race', 'version', [
    C('display_id', I, src='creature_model_race.modelid'),
    C('race_mask', B, src='creature_model_race.racemask', note='semantic flags: bit = race id - 1, absent races dropped (D31 Q8); key column'),
    C('creature_id', I, null=True, fk='creature_template(entry)', src='creature_model_race.creature_entry'),
    C('racial_display_id', I, src='creature_model_race.modelid_racial'),
], pk=['display_id', 'race_mask'], src='creature_model_race')

T('pet_autocast_spell', 'version', [
    C('creature_id', I, fk='creature_template(entry)', src='pet_autocast_spell_list.CreatureEntry'),
    C('spell_id', I, fk='spell(id)', src='pet_autocast_spell_list.SpellId'),
    C('target_id', I, src='pet_autocast_spell_list.TargetId'),
    C('comment', X, null=True, src='pet_autocast_spell_list.Comments'),
], pk=['creature_id', 'spell_id'], src='pet_autocast_spell_list',
  drops=[('pet_autocast_spell_list.CombatCondition', 'constant -1 (no condition); combat_condition dropped (D4)')])

# ================================================================= 3. gameobject templates
domain('3. Gameobjects (templates)')
gt = 'gameobject_template'
T('gameobject_template', 'A', [
    C('entry', I, src=f'{gt}.entry'),
    C('go_type', I, check='go_type BETWEEN 0 AND 63', src=f'{gt}.type'),
    C('display_id', I, src=f'{gt}.displayId'),
    C('name', X, src=f'{gt}.name'),
    C('icon_name', X, null=True, src=f'{gt}.IconName'),
    C('opening_text', X, null=True, src=f'{gt}.OpeningText'),
    C('closing_text', X, null=True, src=f'{gt}.ClosingText'),
    C('faction', I, src=f'{gt}.faction'),
    C('go_flags', B, src=f'{gt}.flags', note='semantic flags'),
    C('go_extra_flags', B, src=f'{gt}.ExtraFlags', note='semantic flags'),
    C('size', R, src=f'{gt}.size'),
    C('min_money_loot', I, src=f'{gt}.mingold'), C('max_money_loot', I, src=f'{gt}.maxgold'),
    C('lock_id', I, null=True, src=f'{gt}.data0..23 (lockId)', note='Lock.dbc (D14 promoted field)'),
    C('loot_id', I, null=True, src=f'{gt}.data0..23 (lootId)', note="loot_type 'gameobject' (D14)"),
    C('linked_trap_id', I, null=True, fk='gameobject_template(entry)', src=f'{gt}.data0..23 (linkedTrapId)'),
    C('page_text_id', I, null=True, fk='page_text(id)', src=f'{gt}.data0..23 (pageId)'),
    C('gossip_menu_id', I, null=True, fk='gossip_menu(id)', src=f'{gt}.data0..23 (gossipID)'),
    C('custom_data_1', I, src=f'{gt}.CustomData1', note='server-only, not sent'),
    C('string_id', I, null=True, fk='string_id(id)', src=f'{gt}.StringId'),
    C('auto_close_ms', R, null=True, src=f'{gt}.data0..23 (autoCloseTime)',
      note='ms, exact: 1.12 / 2.4.3 store 1/65536 s, raw * 1000 / 65536 is a binary fraction (R-AUTOCLOSE); NULL = 0'),
], pk=['entry'], src='gameobject_template', drops=[
    (f'{gt}.ScriptName', 'D4'),
    *[(f'{gt}.data{i}', '-> promoted columns or gameobject_template_data (D14)') for i in range(24)],
    *[(f'{gt}.questItem{i}', '-> gameobject_template_quest_item') for i in range(1, 7)],
])
T('gameobject_template_data', 'set', [
    C('gameobject_id', I, fk='gameobject_template(entry)', src=f'{gt}.entry'),
    C('data_index', I, check='data_index BETWEEN 0 AND 23'),
    C('value', B, src=r(gt + '.data{}', 0, 23), note='autoCloseTime in ms (R-AUTOCLOSE)'),
], pk=['gameobject_id', 'data_index', 'expansion_mask'], mask_after='data_index', src='gameobject_template.data0..23',
  doc='Non-zero data fields that are not promoted to a gameobject_template column (D14); meaning in meta_go_type_field.')
T('gameobject_template_quest_item', 'set', [
    C('gameobject_id', I, fk='gameobject_template(entry)', src=f'{gt}.entry'),
    C('slot', I, check='slot BETWEEN 1 AND 6'),
    C('item_id', I, fk='item_template(entry)', src=r(gt + '.questItem{}', 1, 6)),
], pk=['gameobject_id', 'slot', 'expansion_mask'], mask_after='slot', src='gameobject_template.questItem1..6 (w)')
T('gameobject_template_artkit', 'set', [
    C('gameobject_id', I, fk='gameobject_template(entry)', src='gameobject_template_addon.Entry'),
    C('slot', I, check='slot BETWEEN 0 AND 3'),
    C('artkit_id', I, src=r('gameobject_template_addon.Artkit{}', 0, 3)),
], pk=['gameobject_id', 'slot', 'expansion_mask'], mask_after='slot', src='gameobject_template_addon')

# ================================================================= 4. spawns
domain('4. Spawns and spawn groups')
T('creature', 'A', [
    C('guid', I, src='creature.guid'),
    C('creature_id', I, null=True, fk='creature_template(entry)', src='creature.id', note='NULL = entry from creature_spawn_entry / spawn group (legacy 0)'),
    C('map_id', I, src='creature.map'),
    C('spawn_mask', I, src='creature.spawnMask'), C('phase_mask', I, src='creature.phaseMask'),
    C('pos_x', R, src='creature.position_x'), C('pos_y', R, src='creature.position_y'), C('pos_z', R, src='creature.position_z'),
    C('orientation', R, src='creature.orientation'),
    C('respawn_min_sec', I, src='creature.spawntimesecsmin'), C('respawn_max_sec', I, src='creature.spawntimesecsmax'),
], pk=['guid'], src='creature', drops=[('creature.spawndist', 'D4 mouvement'), ('creature.MovementType', 'D4 mouvement')],
  doc='Pattern A. A guid reused for another spawn in another expansion is an override, not a remap (exact per expansion).')
T('creature_spawn_entry', 'set', [
    C('guid', I, fk='creature(guid)', src='creature_spawn_entry.guid'),
    C('creature_id', I, fk='creature_template(entry)', src='creature_spawn_entry.entry'),
], pk=['guid', 'creature_id'], src='creature_spawn_entry')
T('creature_conditional_spawn', 'version', [
    C('guid', I, fk='creature(guid)', src='creature_conditional_spawn.Guid'),
    C('alliance_creature_id', I, null=True, fk='creature_template(entry)', src='creature_conditional_spawn.EntryAlliance'),
    C('horde_creature_id', I, null=True, fk='creature_template(entry)', src='creature_conditional_spawn.EntryHorde'),
    C('comment', X, null=True, src='creature_conditional_spawn.Comments'),
], pk=['guid'], src='creature_conditional_spawn (w)')
T('creature_spawn_addon', 'version', [
    C('guid', I, fk='creature(guid)', src='creature_addon.guid'),
    C('mount_display_id', I, src='creature_addon.mount'),
    C('stand_state', I, src='creature_addon.stand_state'),
    C('sheath_state', I, src='creature_addon.sheath_state'),
    C('emote_id', I, src='creature_addon.emote'),
    C('move_flags', B, src='creature_addon.moveflags', note='semantic flags: levitate only (D31 Q3)'),
    C('pvp_flags', B, src='creature_addon.pvp_flags', note='semantic flags (w only; exact: 0 in v/t, D31 Q1)'),
], pk=['guid'], src='creature_addon', drops=[('creature_addon.auras', '-> creature_spawn_aura')],
  doc='A row (even all zero) overrides the template addon: existence is meaningful, kept as is.')
T('creature_spawn_aura', 'set', [
    C('guid', I, fk='creature(guid)', src='creature_addon.guid'),
    C('spell_id', I, fk='spell(id)', src='creature_addon.auras'),
], pk=['guid', 'spell_id'], src='creature_addon.auras')
T('creature_spawn_template', 'identity', [C('id', I, src='creature_spawn_data_template.Entry')], pk=['id'], src='creature_spawn_data_template')
T('creature_spawn_template_version', 'version', [
    C('creature_spawn_template_id', I, fk='creature_spawn_template(id)', src='creature_spawn_data_template.Entry'),
    C('npc_flags', B, null=True, src='creature_spawn_data_template.NpcFlags', note='NULL = inherit (legacy -1); semantic flags'),
    C('unit_flags', B, null=True, src='creature_spawn_data_template.UnitFlags', note='NULL = inherit (legacy -1); semantic flags (keeps pvp, sem 36)'),
    C('faction', I, null=True, src='creature_spawn_data_template.Faction', note='NULL = inherit (legacy 0)'),
    C('display_id', I, null=True, src='creature_spawn_data_template.ModelId', note='NULL = inherit (legacy 0)'),
    C('equipment_mode', V(8), check="equipment_mode IN ('inherit', 'none', 'set')", src='creature_spawn_data_template.EquipmentId', note='-1 / 0 / id (B2.8)'),
    C('equipment_id', I, null=True, fk='creature_equipment(id)', src='creature_spawn_data_template.EquipmentId'),
    C('cur_health', I, src='creature_spawn_data_template.CurHealth'),
    C('cur_mana', I, src='creature_spawn_data_template.CurMana'),
    C('spawn_flags', B, src='creature_spawn_data_template.SpawnFlags', note='semantic flags'),
    C('string_id', I, null=True, fk='string_id(id)', src='creature_spawn_data_template.StringId'),
    C('name', X, null=True, src='creature_spawn_data_template.Name'),
], pk=['creature_spawn_template_id'], src='creature_spawn_data_template',
  checks=["(equipment_mode = 'set') = (equipment_id IS NOT NULL)"],
  drops=[('creature_spawn_data_template.RelayId', 'D4 (dbscripts_on_relay)')])
T('creature_spawn_data', 'version', [
    C('guid', I, fk='creature(guid)', src='creature_spawn_data.Guid'),
    C('creature_spawn_template_id', I, fk='creature_spawn_template(id)', src='creature_spawn_data.Id'),
], pk=['guid'], src='creature_spawn_data')
T('creature_spawn_gossip', 'version', [
    C('guid', I, fk='creature(guid)', src='npc_gossip.npc_guid'),
    C('npc_text_id', I, fk='npc_text(id)', src='npc_gossip.textid'),
], pk=['guid'], src='npc_gossip')
T('creature_battleground', 'version', [
    C('guid', I, fk='creature(guid)', src='creature_battleground.guid'),
    C('event_1', I, src='creature_battleground.event1'), C('event_2', I, src='creature_battleground.event2'),
], pk=['guid'], src='creature_battleground')

T('gameobject', 'A', [
    C('guid', I, src='gameobject.guid'),
    C('gameobject_id', I, null=True, fk='gameobject_template(entry)', src='gameobject.id', note='NULL = entry from gameobject_spawn_entry (legacy 0)'),
    C('map_id', I, src='gameobject.map'),
    C('spawn_mask', I, src='gameobject.spawnMask'), C('phase_mask', I, src='gameobject.phaseMask'),
    C('pos_x', R, src='gameobject.position_x'), C('pos_y', R, src='gameobject.position_y'), C('pos_z', R, src='gameobject.position_z'),
    C('orientation', R, src='gameobject.orientation'),
    C('rotation_0', R, src='gameobject.rotation0'), C('rotation_1', R, src='gameobject.rotation1'),
    C('rotation_2', R, src='gameobject.rotation2'), C('rotation_3', R, src='gameobject.rotation3', note='quaternion, sign canonical (R-QUAT, D20)'),
    C('respawn_min_sec', I, src='gameobject.spawntimesecsmin'), C('respawn_max_sec', I, src='gameobject.spawntimesecsmax'),
], pk=['guid'], src='gameobject')
T('gameobject_spawn_entry', 'set', [
    C('guid', I, fk='gameobject(guid)', src='gameobject_spawn_entry.guid'),
    C('gameobject_id', I, fk='gameobject_template(entry)', src='gameobject_spawn_entry.entry'),
], pk=['guid', 'gameobject_id'], src='gameobject_spawn_entry')
T('gameobject_spawn_addon', 'version', [
    C('guid', I, fk='gameobject(guid)', src='gameobject_addon.guid'),
    C('anim_progress', I, src='gameobject_addon.animprogress'),
    C('go_state', I, src='gameobject_addon.state'),
    C('string_id', I, null=True, fk='string_id(id)', src='gameobject_addon.StringId'),
    C('path_rotation_0', R, src='gameobject_addon.path_rotation0'), C('path_rotation_1', R, src='gameobject_addon.path_rotation1'),
    C('path_rotation_2', R, src='gameobject_addon.path_rotation2'), C('path_rotation_3', R, src='gameobject_addon.path_rotation3'),
], pk=['guid'], src='gameobject_addon')
T('gameobject_battleground', 'version', [
    C('guid', I, fk='gameobject(guid)', src='gameobject_battleground.guid'),
    C('event_1', I, src='gameobject_battleground.event1'), C('event_2', I, src='gameobject_battleground.event2'),
], pk=['guid'], src='gameobject_battleground')

T('spawn_group', 'identity', [C('id', I, src='spawn_group.Id')], pk=['id'], src='spawn_group')
T('spawn_group_version', 'version', [
    C('spawn_group_id', I, fk='spawn_group(id)', src='spawn_group.Id'),
    C('name', X, src='spawn_group.Name'),
    C('group_type', I, src='spawn_group.Type'),
    C('max_count', I, src='spawn_group.MaxCount'),
    C('condition_id', I, null=True, fk='conditions(id)', src='spawn_group.WorldState',
      note='condition id despite the legacy name (IsConditionSatisfied(m_entry.WorldStateCondition)), re-allocated by R-COND'),
    C('worldstate_expression_id', I, null=True, fk='worldstate_expression(id)', src='spawn_group.WorldStateExpression'),
    C('flags', B, src='spawn_group.Flags', note='semantic flags'),
    C('string_id', I, null=True, fk='string_id(id)', src='spawn_group.StringId'),
    C('respawn_override_min_sec', I, null=True, src='spawn_group.RespawnOverrideMin'),
    C('respawn_override_max_sec', I, null=True, src='spawn_group.RespawnOverrideMax'),
], pk=['spawn_group_id'], src='spawn_group')
T('spawn_group_entry', 'version', [
    C('spawn_group_id', I, fk='spawn_group(id)', src='spawn_group_entry.Id'),
    C('entry', I, src='spawn_group_entry.Entry', note='creature or gameobject template, per group type (auditor)'),
    C('min_count', I, src='spawn_group_entry.MinCount'), C('max_count', I, src='spawn_group_entry.MaxCount'),
    C('chance', I, src='spawn_group_entry.Chance'),
], pk=['spawn_group_id', 'entry'], src='spawn_group_entry')
T('spawn_group_spawn', 'version', [
    C('spawn_group_id', I, fk='spawn_group(id)', src='spawn_group_spawn.Id'),
    C('guid', I, src='spawn_group_spawn.Guid', note='creature or gameobject guid, per group type (auditor)'),
    C('slot_id', I, src='spawn_group_spawn.SlotId'), C('chance', I, src='spawn_group_spawn.Chance'),
], pk=['spawn_group_id', 'guid'], src='spawn_group_spawn')
T('spawn_group_formation', 'version', [
    C('spawn_group_id', I, fk='spawn_group(id)', src='spawn_group_formation.Id'),
    C('formation_type', I, src='spawn_group_formation.FormationType'),
    C('formation_spread', R, src='spawn_group_formation.FormationSpread'),
    C('formation_options', I, src='spawn_group_formation.FormationOptions'),
    C('comment', X, null=True, src='spawn_group_formation.Comment'),
], pk=['spawn_group_id'], src='spawn_group_formation',
  drops=[('spawn_group_formation.PathId', 'D4 mouvement (waypoint_path)'), ('spawn_group_formation.MovementType', 'D4 mouvement')])
T('spawn_group_link', 'set', [
    C('spawn_group_id', I, fk='spawn_group(id)', src='spawn_group_linked_group.Id'),
    C('linked_spawn_group_id', I, fk='spawn_group(id)', src='spawn_group_linked_group.LinkedId'),
], pk=['spawn_group_id', 'linked_spawn_group_id'], src='spawn_group_linked_group')
T('spawn_group_squad', 'version', [
    C('spawn_group_id', I, fk='spawn_group(id)', src='spawn_group_squad.Id'),
    C('squad_id', I, src='spawn_group_squad.SquadId'),
    C('guid', I, src='spawn_group_squad.Guid'),
    C('entry', I, src='spawn_group_squad.Entry'),
], pk=['spawn_group_id', 'squad_id', 'guid'], src='spawn_group_squad (t)')
