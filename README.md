# cmdb

[![check](https://github.com/cyberium/cmdb/actions/workflows/check.yml/badge.svg)](https://github.com/cyberium/cmdb/actions/workflows/check.yml)
[![release](https://github.com/cyberium/cmdb/actions/workflows/release.yml/badge.svg)](https://github.com/cyberium/cmdb/actions/workflows/release.yml)

**Unified world database for CMaNGOS Vanilla (1.12.1), TBC (2.4.3) and WotLK (3.3.5a).**

- Its first version, `CMDB-01.00`, is the conversion of the official
  [classic-db](https://github.com/cmangos/classic-db), [tbc-db](https://github.com/cmangos/tbc-db) and
  [wotlk-db](https://github.com/cmangos/wotlk-db), without losing a value.
- Each entity is stored once. Only what differs between versions is stored again, and the core of each version reads
  exactly its own data.
- Published as SQLite, MariaDB / MySQL and PostgreSQL.

> **Status:** no core reads this format yet. Legacy scripts, creature movement, pools and linking are not included: a
> new scripting engine will replace them.

## Download

From the [releases](https://github.com/cyberium/cmdb/releases). Names: `CMDB-SS.RR[-AASS[.NNNN]]`, SS the release,
RR the schema revision, AASS the week (2653 = week 53 of 2026), NNNN the updates since the latest release or
prerelease. A server chooses its channel when it is installed:

- **Release** (the default): `CMDB-02.00`, made by hand. The full base and the diff from the previous release. Full
  bases of the 10 newest releases are kept, every diff stays.
- **Prerelease**: `CMDB-02.00-2653`, every Sunday when updates were applied that week. The full base and the diff
  from the previous release or prerelease. Full bases of the 4 newest are kept.
- **Nightly**: `CMDB-02.00-2653.0003`, after each applied update, in one rolling pre-release. Diffs only: from the
  latest release or prerelease (install its full base, then this diff), and from each nightly state since it.

A new schema has no diff: a change of RR (or a new SS whose RR is not 00) means a new full base, and a core that reads
that schema. Every `manifest.json` lists the schema changes (`schema_changes`).

Full base: `.sqlite.gz`, `-mariadb.sql.gz`, `-mysql.sql.gz`, `-postgresql.sql.gz`. Diff:
`-from-<origin>-<format>.sql.gz` in the same four formats, much smaller than the base. A diff updates a base whose
content is its origin, in one transaction. Its first statement checks the fingerprint (`content_sha256`) stored in
the base's `meta_release` and stops on any other one; it cannot see a base changed by hand that kept its
`meta_release`: check the fingerprint after applying (the update client of a core does). `manifest.json` lists every
file and diff with its checksums: a server finds there the diff, or the chain of diffs, that starts from the base it
has.

## Import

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

Use a dedicated database with the collation shown: text is compared byte for byte, as in SQLite.

Update with a diff (a core with SQLite does it itself):

```sh
gunzip -c cmdb-02.00-from-01.00-sqlite.sql.gz | sqlite3 -bail cmdb.sqlite
gunzip -c cmdb-02.00-from-01.00-mariadb.sql.gz | mariadb cmdb
gunzip -c cmdb-02.00-from-01.00-postgresql.sql.gz | psql -q -v ON_ERROR_STOP=1 -d cmdb
```

## The repository is the database

- [`db/`](db/README.md): the schema and every row, as SQL text, one file per table.
- [`updates/`](updates/README.md): the updates, one per pull request: `pending/`, `applied/` since the latest
  release or prerelease, and the archive of each of them.

```sh
python3 -I tools/db.py build              # db/ -> out/db.sqlite (Python 3.13, nothing else)
python3 -I tools/updates.py check updates/pending/<name>.sql   # check an update (normalized, proven)
python3 -I tools/release.py --channel nightly   # release files in out/release/ (release, prerelease, nightly)
```

## Contribute

- **Fix a value**: a pull request that adds one small SQL file to `updates/pending/`. Its explanation is the pull
  request ([how](updates/README.md)).
- **Change the format or the tools**: see [CONTRIBUTING.md](CONTRIBUTING.md).

## Documentation

- [Format specification](docs/format/README.md): every table and column.
- [Implementation guide](docs/format/GUIDE.md): how a core reads one version.
- [Architecture](docs/ARCHITECTURE.md).

## License

[GPL-3.0](LICENSE), like the CMaNGOS databases this data comes from. All credit for the content goes to their
contributors.
