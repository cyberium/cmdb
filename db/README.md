# The database

This folder **is** cmdb.

| Path | Content |
|---|---|
| `VERSION` | `SS.RR-AASS`: the release, the schema revision and the week of the current series (`CMDB-SS.RR-AASS`, see `schema/version.py`). |
| `schema.sql` | The SQLite schema, generated from the model `schema/` (`python3 -I schema/build.py`). Its dialects `schema.mariadb.sql` and `schema.postgresql.sql` are generated too. |
| `data/<table>.sql` | The rows, one file per table. Translation tables (`*_locale`) have one file per language: `<table>.<locale>.sql`. |

Each data file starts with `-- cmdb data: <table> (<columns>)`, followed by one `INSERT INTO <table> VALUES (...);` per
row, sorted by primary key. A change to the content shows in git as the changed lines only.

These files change only through updates (`updates/`), applied one at a time (`tools/updates.py apply`). Every Sunday
the changes since the latest anchor become a prerelease (`tools/db.py prerelease`); a release is made by hand (`tools/db.py release`).
A change of `schema.sql`, or of a table that describes the format (`data/meta_*.sql`, which no update may change),
raises RR (`tools/db.py schema-revision`): `tools/check.py` refuses a schema or a `meta_*` table that differs from the
published states of the same revision. It also proves the files are canonical: building them then writing them
back gives the same bytes.

Build a SQLite base from this folder:

```sh
python3 -I tools/db.py build              # -> out/db.sqlite
```

Use `tools/db.py` rather than piping the files into `sqlite3`. SQLite's own text-to-number conversion is not always
exact to the last bit: `3.60524` is read as `3.6052400000000002`. The loader reads the values itself, exactly.

`CMDB-01.00` (first published as v1.0) is the conversion of classic-db, tbc-db and wotlk-db (`generator/`, from the
commits `b6560b03`, `07158300` and `f14ca299`), proven value by value against those sources.
