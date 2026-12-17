# Contributing to cmdb

## Two kinds of changes

1. **Content**: a wrong or missing value (faction, stats, loot, quest text, a gossip...). Add an update in
   `updates/<name>.sql`, plain SQL, one commit per update. The commit message explains it: what is wrong, the
   evidence, a link ([updates/README.md](updates/README.md)). The database itself (`db/`) changes only when the
   updates are consolidated, every week or by the maintainer.
2. **Format or tools**: the schema, the checks, the release. Read [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and
   the format specification ([docs/format/](docs/format/README.md)) first, and open an issue to discuss a change of
   direction.

## Rules

- **No loss, no added error.** Never weaken a check to make it pass. A bug found late must leave behind the check
  that would have caught it, plus a counter-proof in `tests/`.
- **The model is the source of truth of the format.**
  - Edit `schema/`, then run `python3 -I schema/build.py`. It writes `db/schema.sql` and its MariaDB and PostgreSQL
    dialects. Never edit those files by hand.
  - Describe every new column in `schema/descriptions.py`: meaning, unit, values, NULL, proof. Then run
    `python3 -I tools/spec.py`, which regenerates `docs/format/`.
  - A change that a core of the current major can no longer read needs a new major version
    (`tools/db.py consolidate --major`).
- **Portable SQL**: the types are `INTEGER`, `BIGINT`, `DOUBLE PRECISION`, `TEXT` and `VARCHAR(n)`. No reserved word
  (MySQL 8, MariaDB, PostgreSQL), `snake_case`, and an index for every foreign key.
- Python 3.13 and the standard library only. Code, comments and docs are in English. A check never imports the code
  it checks.

## Before you submit

```sh
python3 -I tools/db.py build && python3 -I tools/updates.py check   # an update: enough on its own
python3 -I tools/check.py                                             # the database: must be all green
python3 -I tools/check.py --conversion                                # code, model or tests changed: + the conversion
```

`--conversion` replays the conversion of version 1.0 (`generator/`, from the three official databases at frozen
commits, fetched the first time) and proves it value by value.
