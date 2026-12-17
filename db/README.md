# The database

This folder **is** cmdb.

| Path | Content |
|---|---|
| `VERSION` | The version of the base: `MAJOR.MINOR`. |
| `schema.sql` | The SQLite schema, generated from the model `schema/` (`python3 -I schema/build.py`). Its dialects `schema.mariadb.sql` and `schema.postgresql.sql` are generated too. |
| `data/<table>.sql` | The rows, one file per table. Translation tables (`*_locale`) have one file per language: `<table>.<locale>.sql`. |

Each data file starts with `-- cmdb data: <table> (<columns>)`, followed by one `INSERT INTO <table> VALUES (...);` per
row, sorted by primary key. A change to the content shows in git as the changed lines only.

These files change only through updates (`updates/`), consolidated every week or by the maintainer
(`tools/db.py consolidate`). `tools/check.py` proves they are canonical: building them then writing them back gives
the same bytes.

Build a SQLite base from this folder:

```sh
python3 -I tools/db.py build              # -> out/db.sqlite
```

Use `tools/db.py` rather than piping the files into `sqlite3`. SQLite's own text-to-number conversion is not always
exact to the last bit: `3.60524` is read as `3.6052400000000002`. The loader reads the values itself, exactly.

Version 1.0 is the conversion of classic-db, tbc-db and wotlk-db (`generator/`, from the commits `b6560b03`,
`07158300` and `f14ca299`), proven value by value against those sources.
