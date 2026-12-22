# Updates

An update is a small SQL file that changes the content of the database. **One update = one pull request** that adds
exactly one file, `updates/pending/<name>.sql`, and nothing else.

- Name: `<name>.sql`, in lower-case `snake_case`, e.g. `innkeeper_farley_gossip.sql`.
- Content: free SQL (SQLite syntax), `INSERT`, `UPDATE` and `DELETE` only. No header is needed.
- Explanation: **the title and the body of the pull request**: what is wrong, the evidence, a link. They become the
  message of the commit that applies the update.

## Write it as each core reads it

You do not need to know how a value is stored (`expansion_mask`, the override tables, `override_mask`). Change the
rows as you like; then the robot recomputes the storage of everything you touched in its canonical form. It keeps
exactly what each core reads, and proves it.

To change **one expansion only**, write through the view `<table>_by_expansion`. It has one row per key and per
expansion, with the values as that core reads them. Its column `expansion_code` holds the code of the expansion in
`meta_expansion`: `'vanilla'`, `'tbc'` or `'wotlk'`. (`creature_template` already has a column named `expansion`,
hence the name.)

```sql
-- WotLK only: remove the flag `can_swim` (bit 15 of unit_flags)
UPDATE creature_template_by_expansion SET unit_flags = unit_flags & ~32768
WHERE expansion_code = 'wotlk' AND entry IN (448, 1060);

-- Vanilla only
UPDATE creature_template_by_expansion SET scale = 1.0 WHERE expansion_code = 'vanilla' AND entry = 3;

-- a translation in TBC only, a quest giver removed from WotLK
UPDATE creature_template_locale_by_expansion SET name = '...' WHERE creature_id = 3 AND locale = 'deDE' AND expansion_code = 'tbc';
DELETE FROM creature_quest_by_expansion WHERE creature_id = 196 AND quest_id = 33 AND role = 'end' AND expansion_code = 'wotlk';
```

- An `INSERT` adds a key to one expansion, a `DELETE` removes it from that expansion.
- The view exists for every table with `expansion_mask`: the 7 tables with an override table, the versioned tables and the sets.
  The two lists versioned as a whole (`npc_text_version` with `npc_text_option`, `quest_poi` with
  `quest_poi_point`) have no view: write their rows directly.
- A table is written either through its view or directly in one update, not both.
- A value written in a column that has no object in that expansion (`meta_absent_column`) is ignored, with a warning.

Writing the rows directly works too: for example, add an override for WotLK, or delete an override. The robot then
puts the result in canonical form.

## What the robot checks

On every pull request, against `main` at that time, with no model (`tools/updates.py check`):

1. Shape: the file name; only `INSERT`, `UPDATE` and `DELETE` statements, run under an SQLite authorizer with a time
   limit and size limits. It refuses:
   - the schema, `ATTACH`, `PRAGMA` and transactions;
   - every `meta_*` table: these are data of the format, which change with the model `schema/`;
   - any SQL function that is not deterministic or that reaches a file, an extension or a blob (`random`,
     `load_extension`, `fts3_tokenizer`...).
2. Every statement changes at least one row: a wrong key that matches nothing is refused.
3. The foreign keys, and the domain of every written value, as MariaDB and PostgreSQL accept it:
   - an `INTEGER` is a 32-bit integer (never `24.5` or text);
   - a `DOUBLE PRECISION` is a finite number;
   - a text holds no NUL and has at most *n* characters in a `VARCHAR(n)`;
   - never a BLOB, and `NULL` only where the column accepts it.
4. **Normalization** of every touched entity or row (`tools/canonical.py`):
   - tables with an override table: the row holds the most recent expansion, one override per group of expansions that differ;
   - versioned rows: no overlap, and identical rows grouped under one `expansion_mask`;
   - lists: versioned as a whole;
   - recycled ids: kept apart by lineage.

   A state with no single meaning is refused, with the reason: two versions or two overrides of one key for one
   expansion, an override outside its base, an unknown expansion bit.
5. **Independent proof** (`tools/update_proof.py`, which does not import the normalization): every core reads the
   same thing after your SQL and after the normalization.
6. `tools/audit.py --invariants`: every invariant of the format, canonical form and domains included.
7. **Values** (`tools/content_rules.py`), only on what the update writes, as each core reads it:
   - impossible: refused. A creature rank or an item quality that the core of that expansion does not know, a minimum above its maximum, a position outside a map...
   - unusual: shown to the reviewer, who decides. A loot id without loot, an unknown spell, an orientation of more than one turn...
8. The effect: what changes for each core, per table, expansion and column. A report of the implications is posted on
   the pull request.

Verdict: refused with the reasons, or mergeable (possibly with warnings). The robot sets the commit status
`cmdb-robot` on the commit it reviewed (success = mergeable), and gives the command that applies it.

The robot tells whether a value is possible, never whether it is true to the game: the evidence is in the pull request, and the judgment belongs to its author and to the person who merges it.

To run the same checks on your machine:

```sh
python3 -I tools/db.py build                                         # out/db.sqlite, once
python3 -I tools/updates.py check updates/pending/my_fix.sql         # or --json result.json, --out-base after.sqlite
```

### With the game client (optional, on your machine)

The files of the game client are not in this repository, so the robot cannot tell that a map, a faction, an emote or a model does not exist in the client of an expansion. If you have a client database (SQLite, one table per DBC file, see `tools/client_check.py`), put it, or a link to it, at `client/client-db.sqlite`. `tools/updates.py check` then also lists the numbers that the client does not know. Without it, this part is skipped.

```sh
python3 -I tools/client_check.py                                     # the whole database instead of one update
```

The cache files of a game client (`WDB/*.wdb`) are another source: they keep what the official servers answered about items, creatures, game objects, quests and pages. Put them, or a link to their folder, at `client/caches`, and `tools/client_cache.py` lists every value that differs from the database, with the builds of the game where it was seen. A difference is something to understand, not a correction to apply.

```sh
python3 -I tools/client_cache.py                                     # summary, and out/client-cache/<expansion>.tsv
```

## Life of an update

| Step | What happens |
|---|---|
| Pull request | Adds `updates/pending/<name>.sql`. The robot checks it and posts its report. |
| Team | An update by a member of the team (owner, member or collaborator) is applied by the robot itself as soon as it is mergeable, exactly as below. When the review leaves a point for the reviewer (an unusual value, a large change...), it waits for `/apply <sha>` like the others. After an application the branch of the pull request is deleted (a fork's branch is left to its owner). |
| `/apply <sha>` | The maintainer decides: a comment that names the commit the robot reviewed. It needs the head of the pull request to be that commit, with status `cmdb-robot` = success (its description carries the fingerprint of the effect: the rows the update changes; applied on the `main` of that time, the update must change exactly the same rows the same way, else a maintainer comments `/review` for a new review first), and an update never applied before. A job without write access runs the SQL (`tools/updates.py apply` on the current `main`, then `tools/check.py`): `db/data/` is rewritten and the file moved to `updates/applied/<NNNN>_<name>.sql` (NNNN: order of application, 4 digits, continued from one anchor to the next). A job with write access, which never runs that SQL, checks that the patch only adds that file and changes `db/data/`, runs the checks again, and pushes one commit authored by the author of the pull request. Its message is the title and body of the pull request (closing keywords neutralized) plus `Closes <repo>#N`. If anything is refused, the robot comments and nothing is pushed. |
| Nightly | `db/` is always current: the nightly `CMDB-SS.RR-AASS.NNNN`, the latest release or prerelease (the anchor) plus NNNN updates, NNNN being the number of files in `updates/applied/`. |
| Sunday | If `db/` changed since the anchor (NNNN > 0, or a change of the data or schema made by a commit without update file): `tools/db.py prerelease` opens the series of the week in `db/VERSION` (`CMDB-02.00-2652` → `CMDB-02.00-2653`) and moves `updates/applied/` to `updates/CMDB-02.00-2653/`, its change log. The prerelease is published. |
| Release | By hand: `tools/db.py release` raises SS (`CMDB-03.00`, or `CMDB-03.01` when the schema differs from the previous release's) and opens the series of its week; `updates/applied/` goes to `updates/CMDB-03.00/`. |

There is no queue: each update applies on the base of the moment, so its order and its independence from other
updates no longer matter. Names come from `schema/version.py`.
