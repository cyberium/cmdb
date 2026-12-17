#!/usr/bin/env python3
"""MySQL semantics of generator/load_sources.py, on small statements (no repository needed).

Compatible with pytest; without pytest:  python3 -I tests/test_load_sources.py
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "generator"))
import load_sources as L  # noqa: E402


def engine(tmp: Path) -> L.Engine:
    eng = L.Engine(tmp / "w.sqlite", tmp / "s.sqlite", "2026-12-14 00:00:00")
    eng.counts = {"statements": 0, "executed": 0, "fast_path": 0, "ignored": {}, "failed": [],
                  "rows_changed_by_table": {}}
    return eng


def run(eng: L.Engine, sql: str) -> dict:
    rep: dict = {}
    eng.run_file(sql.encode(), "test.sql", rep)
    return rep


def one(eng: L.Engine, sql: str):
    return eng.db.execute(sql).fetchall()


def with_engine(fn):
    def wrapper():
        with tempfile.TemporaryDirectory() as d:
            fn(engine(Path(d)))
    wrapper.__name__ = fn.__name__
    return wrapper


@with_engine
def test_split_and_escapes(eng):
    rep = run(eng, "CREATE TABLE t (id int NOT NULL, s varchar(50), PRIMARY KEY (id)); -- c;\n"
                   "INSERT INTO t VALUES (1, 'a;b\\'c'), (2, \"d\\\\e\"), (3, 'Gul`dan'); /* x; */")
    assert not rep["failed"]
    assert one(eng, "SELECT s FROM t ORDER BY id") == [("a;b'c",), ("d\\e",), ("Gul`dan",)]


@with_engine
def test_and_or_operators_and_vendor_slot(eng):
    run(eng, "CREATE TABLE v (entry int, item int, slot int, PRIMARY KEY (entry, item));"
             "INSERT INTO v VALUES (1, 10, 0), (1, 11, 0);"
             "UPDATE v SET slot = 6 WHERE entry = 1 && item = 11;")
    assert one(eng, "SELECT item, slot FROM v ORDER BY item") == [(10, 0), (11, 6)]


@with_engine
def test_decimal_division_into_float(eng):
    # MySQL keeps whole 9-digit words internally (decimal.cc do_div_mod); only the display uses scale + 4.
    # 12/7.0 is checked against the official wotlk release (creature_template.SpeedRun).
    f32 = lambda v: L.FLOAT32.unpack(L.FLOAT32.pack(v))[0]
    run(eng, "CREATE TABLE c (entry int, speed float, PRIMARY KEY (entry)); INSERT INTO c VALUES (1, 1), (2, 1);"
             "UPDATE c SET speed = (8/7) WHERE entry = 1; UPDATE c SET speed = 12/7.0 WHERE entry = 2;")
    assert one(eng, "SELECT speed FROM c ORDER BY entry") == [(f32(1.142857142),), (f32(1.714285714),)]
    assert [L.div_frac_digits(*s) for s in ((0, 0), (0, 1), (5, 0), (6, 0), (4, 4))] == [9, 9, 9, 18, 18]


@with_engine
def test_float_m_d_rounds_half_to_even(eng):
    # FLOAT(M,D) is rounded with rint (Field_real::truncate), unlike DECIMAL: checked against the official
    # wotlk release (spawn_group_formation.FormationSpread float(11,0): 2.5 -> 2).
    run(eng, "CREATE TABLE g (id int, a float(11,0), b float(5,2), d decimal(5,0), PRIMARY KEY (id));"
             "INSERT INTO g VALUES (1, 2.5, 0.125, 2.5), (2, 3.5, 1.005, 3.5);")
    # rint applies to the fraction only (floor(x) + rint(frac * 10^D) / 10^D): x.5 always goes down when D = 0
    assert one(eng, "SELECT a, d FROM g ORDER BY id") == [(2.0, 3), (3.0, 4)]
    assert one(eng, "SELECT b FROM g ORDER BY id") == [(L.FLOAT32.unpack(L.FLOAT32.pack(0.12))[0],), (1.0,)]


@with_engine
def test_update_left_to_right(eng):
    run(eng, "CREATE TABLE m (id int, mask int unsigned, PRIMARY KEY (id)); INSERT INTO m VALUES (1, 16384);"
             "UPDATE m SET mask = mask | 33, mask = mask & ~16384 WHERE id = 1;")
    assert one(eng, "SELECT mask FROM m") == [(33,)]


@with_engine
def test_bigint_unsigned_bit_for_bit(eng):
    run(eng, "CREATE TABLE s (id int, f bigint unsigned NOT NULL DEFAULT '0', PRIMARY KEY (id));"
             "INSERT INTO s VALUES (1, 0);"
             "UPDATE s SET f = 18446744073709551615 WHERE id = 1;")
    assert one(eng, "SELECT f FROM s") == [(-1,)]


@with_engine
def test_strict_and_myisam_rows(eng):
    rep = run(eng, "CREATE TABLE a (g int, st tinyint unsigned NOT NULL, PRIMARY KEY (g)) ENGINE=MyISAM;"
                   "INSERT INTO a VALUES (1, 0), (2, 50331648);"     # later row of a MyISAM table: clamped
                   "INSERT INTO a VALUES (3, 300);")                  # first row, strict mode: error
    assert one(eng, "SELECT g, st FROM a ORDER BY g") == [(1, 0), (2, 255)]
    assert len(rep["failed"]) == 1 and "Out of range" in rep["failed"][0]["error"]


@with_engine
def test_alter_after_and_conversion(eng):
    run(eng, "CREATE TABLE g (id int, x float, PRIMARY KEY (id)); INSERT INTO g VALUES (1, 1234.56);"
             "ALTER TABLE g ADD COLUMN c int NOT NULL DEFAULT '7' AFTER id, CHANGE x x DECIMAL(40,20) NOT NULL;")
    assert [r[1] for r in one(eng, "PRAGMA table_info(g)")] == ["id", "c", "x"]
    assert one(eng, "SELECT c, x FROM g") == [(7, 1234.56005859375)]


@with_engine
def test_multi_table_update_and_limit(eng):
    run(eng, "CREATE TABLE c (e int, txt text, PRIMARY KEY (e)); CREATE TABLE n (e int, name text, PRIMARY KEY (e));"
             "INSERT INTO c VALUES (1, 'a'), (2, 'b'); INSERT INTO n VALUES (1, 'X');"
             "UPDATE c t JOIN n ON n.e = t.e SET t.txt = CONCAT(t.txt, '-', n.name);"
             "DELETE FROM c ORDER BY e DESC LIMIT 1;")
    assert one(eng, "SELECT e, txt FROM c") == [(1, "a-X")]


@with_engine
def test_session_variables_and_auto_increment(eng):
    run(eng, "CREATE TABLE k (id int unsigned NOT NULL AUTO_INCREMENT, v int, PRIMARY KEY (id));"
             "SET @G := 100; INSERT INTO k VALUES (@G+1, 1), (NULL, 2), (0, 3);")
    assert one(eng, "SELECT id, v FROM k ORDER BY v") == [(101, 1), (102, 2), (103, 3)]
    rep = run(eng, "INSERT INTO k VALUES (@G, 4);")       # a new file is a new session: @G is NULL
    assert not rep["failed"] and one(eng, "SELECT id FROM k WHERE v = 4") == [(104,)]


@with_engine
def test_fast_path_literals(eng):
    rows = ",".join(f"({i},-936.20080600000000000000,18446744073709551615,'x{i}')" for i in range(400))
    rep = run(eng, "CREATE TABLE p (id int, x decimal(40,20) NOT NULL, f bigint unsigned NOT NULL, s varchar(9),"
                   f" PRIMARY KEY (id)); INSERT INTO p VALUES {rows};")
    assert rep["fast_path"] == 1 and not rep["failed"]
    assert one(eng, "SELECT x, f, s FROM p WHERE id = 7") == [(-936.200806, -1, "x7")]


def test_locales_table_rebuilt_from_metadata():
    """generator/load_locales.py: a locales_* table re-created from the metadata the install stored (_mysql_*) keeps
    its defaults: a sub-folder file inserting one column leaves '' (NOT NULL DEFAULT '') and NULL elsewhere."""
    import sqlite3
    sys.path.insert(0, str(ROOT))
    from generator.load_locales import mysql_ddl
    meta = sqlite3.connect(":memory:")
    meta.executescript("""
        CREATE TABLE _mysql_columns (table_name, ordinal, column_name, column_type, nullable, column_default, extra, charset);
        CREATE TABLE _mysql_keys (table_name, key_name, kind, columns);
        CREATE TABLE _mysql_tables (table_name, engine, charset);
        INSERT INTO _mysql_columns VALUES ('locales_x', 1, 'entry', 'mediumint unsigned', 0, '0', '', 'utf8mb3'),
            ('locales_x', 2, 'name_loc3', 'varchar(100)', 0, '', '', 'utf8mb3'),
            ('locales_x', 3, 'name_loc8', 'varchar(100)', 0, '', '', 'utf8mb3'),
            ('locales_x', 4, 'subname_loc8', 'varchar(100)', 1, 'NULL', '', 'utf8mb3');
        INSERT INTO _mysql_keys VALUES ('locales_x', 'PRIMARY', 'PRIMARY', 'entry');
        INSERT INTO _mysql_tables VALUES ('locales_x', 'MyISAM', 'utf8mb3');""")
    with tempfile.TemporaryDirectory() as d:
        eng = engine(Path(d))
        rep = run(eng, mysql_ddl(meta, "locales_x") + "INSERT INTO `locales_x` (`entry`, `name_loc8`) VALUES (29, 'Канретад');")
        assert not rep["failed"], rep["failed"]
        assert one(eng, "SELECT entry, name_loc3, name_loc8, subname_loc8 FROM locales_x") == [(29, "", "Канретад", None)]
        rep = run(eng, "INSERT INTO `locales_x` (`entry`, `name_loc8`) VALUES (29, 'x');")    # primary key kept
        assert rep["failed"]


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    failed = 0
    for t in tests:
        try:
            t()
            print(f"ok    {t.__name__}")
        except Exception as e:                     # report and continue
            failed += 1
            print(f"FAIL  {t.__name__}: {type(e).__name__}: {e}")
    print(f"{len(tests) - failed}/{len(tests)} passed")
    sys.exit(1 if failed else 0)
