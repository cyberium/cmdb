# cmdb

[![check](https://github.com/cyberium/cmdb/actions/workflows/check.yml/badge.svg)](https://github.com/cyberium/cmdb/actions/workflows/check.yml)
[![release](https://github.com/cyberium/cmdb/actions/workflows/release.yml/badge.svg)](https://github.com/cyberium/cmdb/actions/workflows/release.yml)

**Unified world database for CMaNGOS Vanilla (1.12.1), TBC (2.4.3) and WotLK (3.3.5a).**

- Version 1.0 is the conversion of the official [classic-db](https://github.com/cmangos/classic-db),
  [tbc-db](https://github.com/cmangos/tbc-db) and [wotlk-db](https://github.com/cmangos/wotlk-db), without losing a
  value.
- Each entity is stored once. Only what differs between versions is stored again, and the core of each version reads
  exactly its own data.
- Published as SQLite, MariaDB / MySQL and PostgreSQL.

> **Status:** no core reads this format yet. Legacy scripts, creature movement, pools and linking are not included: a
> new scripting engine will replace them.

## Download

From the [releases](https://github.com/cyberium/cmdb/releases):

- **Versions** `v1.0`, `v1.1`...: a new one every week when updates were merged. The 10 newest are kept.
- **Nightly**: the latest version plus the updates still waiting, rebuilt every day while there are some.

Each release holds `.sqlite.gz`, `-mariadb.sql.gz`, `-mysql.sql.gz`, `-postgresql.sql.gz` and a `manifest.json`.

## Import

```sh
# SQLite
gunzip cmdb-v1.0.sqlite.gz

# MariaDB
mariadb -e "CREATE DATABASE cmdb CHARACTER SET utf8mb4 COLLATE utf8mb4_nopad_bin"
gunzip -c cmdb-v1.0-mariadb.sql.gz | mariadb cmdb

# MySQL 8
mysql -e "CREATE DATABASE cmdb CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin"
gunzip -c cmdb-v1.0-mysql.sql.gz | mysql cmdb

# PostgreSQL
createdb -E UTF8 --lc-collate=C --lc-ctype=C -T template0 cmdb
gunzip -c cmdb-v1.0-postgresql.sql.gz | psql -q -v ON_ERROR_STOP=1 -d cmdb
```

Use a dedicated database with the collation shown: text is compared byte for byte, as in SQLite.

## The repository is the database

- [`db/`](db/README.md): the schema and every row, as SQL text, one file per table.
- [`updates/`](updates/README.md): changes waiting for the next version.

```sh
python3 -I tools/db.py build              # db/ -> out/db.sqlite (Python 3.13, nothing else)
python3 -I tools/updates.py check         # apply and check the pending updates
python3 -I tools/release.py               # release files in out/release/
```

## Contribute

- **Fix a value**: add a small SQL file to `updates/`. Its explanation is your commit message
  ([how](updates/README.md)).
- **Change the format or the tools**: see [CONTRIBUTING.md](CONTRIBUTING.md).

## Documentation

- [Format specification](docs/format/README.md): every table and column.
- [Implementation guide](docs/format/GUIDE.md): how a core reads one version.
- [Architecture](docs/ARCHITECTURE.md).

## License

[GPL-3.0](LICENSE), like the CMaNGOS databases this data comes from. All credit for the content goes to their
contributors.
