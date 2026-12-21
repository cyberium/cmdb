import sys; from pathlib import Path; sys.path.insert(0, str(Path(__file__).resolve().parent))
import dsl
import model_a, model_b, model_c  # noqa
from dsl import TABLES, DROPPED_TABLES, emit_table, override_table, DOMAINS
import dialects

out = []
out.append("""-- =====================================================================================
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
""")
out.append("-- ---------------------------------------------------------------- source tables not kept")
for t, why in DROPPED_TABLES:
    out.append(f"-- x table {t}: {why}")
override_bits = []
all_tables = []      # model tables and generated overrides, in DDL order (the server dialects use the same list)
cur = None
for t in TABLES:
    if t.domain != cur:
        cur = t.domain
        out.append("\n-- " + "=" * 85 + f"\n-- {cur}\n-- " + "=" * 85)
    out.append('')
    emit_table(t, out)
    all_tables.append(t)
    if t.kind == 'A':
        o, bits = override_table(t)
        out.append('')
        emit_table(o, out)
        all_tables.append(o)
        override_bits += bits
out.append("""
-- =====================================================================================
-- Reserved anchor (D4, D25): movement paths are NOT created in V1.1. When D4 is lifted, a path is an
-- ordered list versioned as a whole, like npc_text_option and quest_poi_point:
--   movement_path(id)                                        -- identity, FK target of scripts / spawns
--   movement_path_version(movement_path_id, expansion_mask, ...)   PK (movement_path_id, expansion_mask)
--   movement_path_point(movement_path_id, expansion_mask, point_index, pos_x, pos_y, pos_z, orientation, wait_ms)
--       PK (movement_path_id, expansion_mask, point_index),
--       FK (movement_path_id, expansion_mask) -> movement_path_version
-- =====================================================================================""")
out.append("\n-- " + "=" * 85 + "\n-- Contract rows (part of the schema, not generated content)\n-- " + "=" * 85)
contract = []
contract.append("INSERT INTO meta_expansion (expansion_bit, code, client_build) VALUES (1, 'vanilla', 5875), (2, 'tbc', 8606), (4, 'wotlk', 12340);")
contract.append("INSERT INTO meta_id_range (table_name, range_start, range_end, meaning) VALUES\n"
                "    ('broadcast_text', 1000000, 1999999, 'npc_text option without exact broadcast_text match (D9d), not Blizzard'),\n"
                "    ('vendor_list', 1000000, 1999999, 'personal vendor list of creature (id - 1000000), D9a'),\n"
                "    ('trainer_list', 1000000, 1999999, 'personal trainer list of creature (id - 1000000), D9a'),\n"
                "    ('conditions', 9000000, 9499999, 'condition whose legacy id is taken by another tuple, or whose children got a higher id'),\n"
                "    ('conditions', 9500000, 9999999, 'synthetic OR condition (gossip_menu rows merged, R-GOSSIP-OR)'),\n"
                "    ('creature_equipment', 9000000, 9999999, 'equipment triplet whose legacy id is taken by another triplet');")
vals = ',\n'.join(f"    ('{a}', '{b}', {c}, {d}, {1 << d})" for a, b, c, d in override_bits)
contract.append(f"INSERT INTO meta_override_column (table_name, column_name, mask_word, bit_index, bit_value) VALUES\n{vals};")
out += contract
sql = '\n'.join(out) + '\n'
out_path = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / 'db/schema.sql')
out_path.write_text(sql)
# server dialects (D2, D60), next to the SQLite file: <stem>.mariadb.sql, <stem>.postgresql.sql
for d in dialects.DIALECTS:
    out_path.with_name(out_path.name.removesuffix('.sql') + f'.{d}.sql').write_text(dialects.render(d, all_tables, contract))
print(len(TABLES), 'model tables;', len(DROPPED_TABLES), 'dropped tables;', len(override_bits), 'override bits;', len(sql.splitlines()), 'lines;',
      'dialects:', ', '.join(dialects.DIALECTS))
