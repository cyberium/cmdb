# Updates

An update is a small SQL file that changes the content of the database. It waits here until the next version.

- Name: `<name>.sql`, in lower-case `snake_case`, e.g. `innkeeper_farley_gossip.sql`.
- Content: plain SQL, `INSERT`, `UPDATE` and `DELETE` only (SQLite syntax), with no header or comment needed.
- Explanation: **the commit message**. One update = one commit: what is wrong, the evidence, a link to the discussion.
  The commits of a version are its change log.

```sql
UPDATE creature_template SET faction = 14 WHERE entry = 12345;
```

## Rules (checked on every push)

- Every statement changes at least one row: a wrong key that matches nothing is refused.
- The foreign keys stay valid, and the audit of the format passes (`docs/format/`).
- The schema is never changed by an update: that is a change of the model in `schema/`.
- The tables of the schema itself are off limits: `meta_expansion`, `meta_id_range`, `meta_override_column` and
  `meta_release`.
- **The queue has no order, so the pending updates must be independent.**
  - Two of them never change the same row.
  - The queue applied in reverse order gives the same result.
  - A change that builds on a pending update goes into that update's file.

## Life of an update

| Step | What happens |
|---|---|
| Added here | The daily **nightly** release includes it: `cmdb-nightly-<date>-v<version>`. |
| Sunday (workflow `weekly`) | Every pending update is applied **into `db/`**, then removed from here. `db/VERSION` goes up (v1.0 → v1.1), and the release `v1.1` is published. |

The maintainer can also consolidate by hand at any time, and decides whether it is a new minor or a new major version:

```sh
python3 -I tools/db.py consolidate            # v1.3 -> v1.4
python3 -I tools/db.py consolidate --major    # v1.3 -> v2.0 (a core of v1 cannot read it)
```

Test an update locally:

```sh
python3 -I tools/db.py build && python3 -I tools/updates.py check
```
