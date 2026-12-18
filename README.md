# cmdb

[![check](https://github.com/cyberium/cmdb/actions/workflows/check.yml/badge.svg)](https://github.com/cyberium/cmdb/actions/workflows/check.yml)
[![release](https://github.com/cyberium/cmdb/actions/workflows/release.yml/badge.svg)](https://github.com/cyberium/cmdb/actions/workflows/release.yml)

**Unified world database for CMaNGOS Vanilla (1.12.1), TBC (2.4.3) and WotLK (3.3.5a).**

One database for the three expansions: each creature, item, quest… is stored once, and only what differs between expansions is stored again. The server of each expansion reads exactly its own data.

> **Status:** no server core reads this format yet.

## Choices made

- **One database, three expansions.** A light format: no copy of what is the same, never a separate database for one expansion.
- **The repository is the database.** [`db/`](db/README.md) holds the schema and every row as SQL text. Each change is one pull request, checked and applied by a robot, explained by its own text.
- **Same numbers as the game.** Creatures, items, quests, spells keep their ids, so what you see in the game client is what you find here.
- **Flags with one meaning.** A bit of a flags column means the same thing in every expansion.
- **Every language.** Texts in English, translations beside them.
- **Servers follow small diffs**, not the whole database, on the channel they choose.
- **Started from the official CMaNGOS databases** ([classic-db](https://github.com/cmangos/classic-db), [tbc-db](https://github.com/cmangos/tbc-db), [wotlk-db](https://github.com/cmangos/wotlk-db)). Their scripts, creature movements, pools and creature linking are left out on purpose: a new scripting engine will replace them. From there on, cmdb has its own fixes.

## Download and install

Releases: [github.com/cyberium/cmdb/releases](https://github.com/cyberium/cmdb/releases), as SQLite, MariaDB, MySQL 8 and PostgreSQL.

```sh
# SQLite
gunzip cmdb-01.00.sqlite.gz

# MariaDB
mariadb -e "CREATE DATABASE cmdb CHARACTER SET utf8mb4 COLLATE utf8mb4_nopad_bin"
gunzip -c cmdb-01.00-mariadb.sql.gz | mariadb cmdb

# MySQL 8
mysql -e "CREATE DATABASE cmdb CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin"
gunzip -c cmdb-01.00-mysql.sql.gz | mysql cmdb

# PostgreSQL
createdb -E UTF8 --lc-collate=C --lc-ctype=C -T template0 cmdb
gunzip -c cmdb-01.00-postgresql.sql.gz | psql -q -v ON_ERROR_STOP=1 -d cmdb
```

Use a database of its own, with the collation shown: texts are compared byte for byte.

To stay up to date (channels, diffs, versions): [Keeping a server up to date](docs/updating.md).

## Documentation

- [Concepts](docs/concepts.md): what every table has in common. Read it first.
- [Tables](docs/README.md): every table and column.
- [Flags](docs/FLAGS.md): the bits of the flags columns.
- [Keeping a server up to date](docs/updating.md).

## Contribute

- **Fix a value:** a pull request that adds one SQL file to `updates/pending/`. See [updates](updates/README.md).
- **Change the format or the tools:** see [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[GPL-3.0](LICENSE), like the CMaNGOS databases this data comes from. All credit for the content goes to their contributors.
