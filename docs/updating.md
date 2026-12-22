# Keeping a server up to date

A server downloads the database once, then only the changes (small *diff* files). This page says how, for the people who install a server and for those who write the update code of a server core.

## Versions and channels

| Kind | Example | Made |
|---|---|---|
| Release | `CMDB-03.00` | By hand, when the maintainers decide. |
| Prerelease | `CMDB-03.00-2652` | Every Sunday, when the database changed since the previous release or prerelease. |
| Nightly | `CMDB-03.00-2652.0004` | After each applied update. |

A name reads `CMDB-SS.RR-AASS.NNNN`:

- **SS**: the release.
- **RR**: the schema revision. 00 at a release, then + 1 each time the tables or columns change, or the tables that describe the format (`meta_*`).
- **AASS**: the year and the week of the prerelease (2652 = week 52 of 2026; after 2653 comes 2701).
- **NNNN**: the updates applied since that prerelease.

Versions are ordered by these four numbers. The administrator chooses a **channel** when installing the server: `release` (the default), `prerelease` or `nightly`.

## The base knows its version

The table `meta_release` has one row:

| Column | Meaning |
|---|---|
| `version_major`, `version_minor` | SS and RR. |
| `prerelease_week` | AASS, empty in a release. |
| `pending_updates` | NNNN. |
| `channel` | `release`, `prerelease` or `nightly` (`dev` for a base built locally). |
| `title` | The name, for example `CMDB-03.00-2652.0004 (nightly)`. |
| `content_sha256` | The fingerprint of the content (below). Two bases with the same fingerprint hold the same data. |
| `build_date`, `commit_sha` | When and from which commit of this repository it was built. |

## Where the new versions are

Each channel has a `manifest.json` file:

| Channel | Manifest |
|---|---|
| `release` | `https://github.com/cyberium/cmdb/releases/latest/download/manifest.json` |
| `nightly` | `https://github.com/cyberium/cmdb/releases/download/nightly/manifest.json` |
| `prerelease` | The URL in the field `anchor.manifest` of the nightly manifest. |

A manifest names its version (`name`, `version_major`, `version_minor`, `prerelease_week`, `pending_updates`, `content_sha256`) and lists:

- `files`: the full base, in four formats (`sqlite`, `mariadb`, `mysql`, `postgresql`), with URL, size and SHA-256. A nightly has none, except after a schema change.
- `diffs`: the diff files. Each one goes `from` a version `to` another (both with their `content_sha256`), exists in the four formats, and has its URL, size and SHA-256.
- `schema_changes`: the versions where the tables or columns changed.
- `anchor` (nightly only): the release or prerelease it starts from, with the URL of its manifest.

## Update a SQLite base

1. Read `content_sha256` in the local `meta_release`.
2. Download the manifest of the channel. Same fingerprint: nothing to do.
3. **The schema changed** if `schema_changes` lists a version after the local one and up to the new one. No diff crosses such a change: the server needs the full base, and a core built for the new schema. A core that does not read it keeps its base and says that a newer core is needed.
4. **Otherwise, follow the diffs.** In `diffs` (format `sqlite`), find the chain that starts from the local fingerprint and ends at the manifest's. Copy the base, apply each diff to the copy in order, check the SHA-256 of each file first.
5. **No chain?** Download the full base. On the nightly channel: the full base of the `anchor`, then the diff of kind `cumulative`.
6. **Check** the new copy: its fingerprint must be the manifest's `content_sha256`. Then replace the old file with the new one. On any error, keep the old base.

## Update a MariaDB, MySQL or PostgreSQL base

The same steps, by hand or by a tool, with the files of your database:

```sh
gunzip -c cmdb-03.00-2652.0004-from-03.00-2652.0003-mariadb.sql.gz | mariadb cmdb
gunzip -c <file>-postgresql.sql.gz | psql -q -v ON_ERROR_STOP=1 -d cmdb
```

Apply the files in order and stop at the first error. Then `SELECT content_sha256 FROM meta_release;` must give the manifest's.

## What a diff file does

Each diff is one transaction:

1. It checks that the base is the version it starts from (its `content_sha256`), and stops before any change otherwise.
2. It deletes, updates and inserts rows, by primary key, in an order every foreign key accepts.
3. It writes the new `meta_release` row.

It cannot see a base that was changed by hand but kept its `meta_release`: that is why step 6 checks the fingerprint.

## The fingerprint

`content_sha256` is the SHA-256 of every table except `meta_release`, taken by name order. For each table, write `T<name>(<column>,<column>,...)` and a line break, then each row in primary-key order: its values joined by `,`, and a line break. A value is written:

| Value | Written |
|---|---|
| NULL | `N` |
| integer | `I` and the number, e.g. `I42` |
| real | `F` and the exact hexadecimal form, e.g. `F0x1.8000000000000p+0` for 1.5 |
| text | `S`, the number of characters, `:` and the text, e.g. `S5:Wolf.` |

The text is UTF-8; its length counts characters, not bytes.
