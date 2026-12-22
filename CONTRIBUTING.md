# Contributing to cmdb

## Two kinds of changes

1. **Content**: a wrong or missing value (faction, stats, loot, quest text, a gossip...). Open a pull request that
   adds **one file**, `updates/pending/<name>.sql`, and nothing else ([updates/README.md](updates/README.md)):
   - free SQL, `INSERT` / `UPDATE` / `DELETE` only. To change one expansion only, write through the view
     `<table>_by_expansion` (one row per key and expansion, `expansion_code` = `'vanilla'`, `'tbc'` or `'wotlk'`).
     You never handle `expansion_mask` or `override_mask`: the robot recomputes the canonical storage of what you
     touched, and proves that each core reads exactly what you wrote;
   - the title and body of the pull request explain it: what is wrong, the evidence, a link. They become the commit
     message;
   - the robot (no model) checks it against `main` and posts the implications: refused with reasons, or mergeable
     (commit status `cmdb-robot` on the commit it reviewed);
   - if you are a member of the team (owner, member or collaborator of the repository), the robot applies a mergeable update by itself, unless its review leaves a point for the reviewer; otherwise the maintainer applies it by commenting `/apply <sha>`, naming that reviewed commit (if `main` moved and the update now changes other rows, the robot refuses: `/review` gives a new review). A job without write access
     runs the SQL, rewrites `db/data/` and moves the file to `updates/applied/<NNNN>_<name>.sql`. A job with write
     access, which never runs that SQL, checks the patch, runs the checks again and pushes one commit authored by
     you. Every Sunday, the changes since the latest anchor become a prerelease (its updates go to `updates/CMDB-SS.RR-AASS/`).
2. **Format or tools**: the schema, the checks, the release. Read [docs/concepts.md](docs/concepts.md), the
   [tables](docs/README.md) and [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) first, and open an issue to discuss a change of
   direction.

## Rules

- **No loss, no added error.** Never weaken a check to make it pass. A bug found late must leave behind the check
  that would have caught it, plus a counter-proof in `tests/`.
- **The model is the source of truth of the format.**
  - Edit `schema/`, then run `python3 -I schema/build.py`. It writes `db/schema.sql` and its MariaDB and PostgreSQL
    dialects. Never edit those files by hand.
  - Document every new table and column in its page of `docs/tables/` (the writing guide is the page
    [creature_template](docs/tables/creature_template.md)): `tools/check.py` refuses a column without a line there.
  - A change of `db/schema.sql`, or of a table that describes the format (`db/data/meta_*.sql`), raises the schema
    revision RR in the same commit (`tools/db.py schema-revision`): `tools/check.py` refuses a schema or a `meta_*` table
    that differs from the published states of the same `SS.RR`.
- **Portable SQL**: the types are `INTEGER`, `BIGINT`, `DOUBLE PRECISION`, `TEXT` and `VARCHAR(n)`. No reserved word
  (MySQL 8, MariaDB, PostgreSQL), `snake_case`, and an index for every foreign key.
- Python 3.13 and the standard library only. Code, comments and docs are in English. A check never imports the code
  it checks.

## Before you submit

```sh
python3 -I tools/db.py build && python3 -I tools/updates.py check updates/pending/<name>.sql   # an update
python3 -I tools/check.py                                             # the database: must be all green
python3 -I tools/check.py --conversion                                # code, model or tests changed: + the conversion
```

`--conversion` replays the conversion of version 1.0 (`generator/`, from the three official databases at frozen
commits, fetched the first time) and proves it value by value.
