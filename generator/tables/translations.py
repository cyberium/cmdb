"""Translations (step 2 bis; D12, D21, D49, D54-D57): first level and sub-folders -> the *_locale tables.

Runs after the entities, the lineages of recycled ids and meta_absent_column: the English text a translation is
checked against is the one the built cmdb gives each expansion (generator/locales.py: sources, anchor, choice).
Per (entity, locale) and expansion, the chosen text of each field; expansions of one lineage with the same texts share
one row (a field absent from an expansion, D24, matches any text); equal rows of two lineages stay two rows
(R-LINEAGE-SPLIT). Rules (counted per expansion and cmdb table):
  R-LOC-EMPTY       source row without any text (the core shows the English text), per claimed expansion
  R-LOC-ORPHAN      text of an entity, child row or field that exists in no expansion, per claimed expansion
  R-LOC-ANCHOR      text claimed for an expansion whose English text is not the one it translates (detail: why)
  R-LOC-PRIORITY    text anchored to an expansion's English text, beaten there by a better one (detail: criterion)
  R-LOC-PROPAGATED  text written for an expansion that no source claims it for (identical English text, D21)
  R-LOC-GOAL-KEPT   quest objective translated for a slot without goal row in any expansion (no English objective) by
                    the first level of an expansion where the quest exists: kept there only, as its core loads it with
                    the quest and sends it (QuestQueryResponse); per kept expansion (D59)
  R-LOC-FL-SHOWN    first-level text of an expansion whose English text there is empty (or whose goal row is absent
                    there), anchored by D54 to the English text of other expansions: written for that expansion too,
                    as its core shows it (D58, D59); per expansion
Both carry out D58: a first-level text that the core of its expansion shows over an empty English text is never missing
from that expansion (generator/locales.SHOWN_ON_EMPTY: the fields proven shown).
A text written in no *_locale table (orphan, or beaten in every expansion of its English text) goes to the archive
legacy_locale_text, one row per source carrying it (D59): every text of every source is loaded or archived.
instance_encounter_locale, spell_locale and faction_locale have no translated value in any source (players.py
writes faction_locale from Faction.dbc slots, all empty).
"""
from __future__ import annotations

from collections import defaultdict

from .. import locales as L
from ..reader import BIT, EXPS

ABSENT = object()


GOAL = "quest_req_goal_locale"          # an objective without English text may carry a translation (R-LOC-GOAL-KEPT)
ARCHIVE = "legacy_locale_text"


def build(ctx) -> None:
    absent = set(ctx.out.query("SELECT table_name, column_name, expansion_bit FROM meta_absent_column"))
    archive: list = []
    for spec in L.SPECS:
        _build_one(ctx, spec, absent, archive)
    ctx.out.insert(ARCHIVE, archive)


def _parent_exps(ctx, spec: L.Spec) -> dict:
    """{entity id: expansions} of the entity a child translation table hangs on (quest of a goal, creature of a
    greeting); {} when the English table is the entity itself."""
    if not spec.lineage or spec.lineage == spec.english:
        return {}
    return {i: {e for e in EXPS if m & BIT[e]} for i, m in ctx.out.query(f'SELECT entry, expansion_mask FROM "{spec.lineage}"')}


def _orphan_detail(spec: L.Spec, key: tuple, fi: int, versions: dict, parent: dict) -> str:
    """What is missing for an orphan text (D57): the field wherever the row exists, the child row, or the entity."""
    if key in versions:
        return f"{spec.english}.{spec.english_cols[fi]} absent"
    if parent and key[0] in parent:
        return f"no {spec.english} row"
    return f"no {spec.lineage or spec.english} row"


def _archive_rows(spec: L.Spec, key: tuple, loc: str, fi: int, text: str, c: L.Cand, rows: list, reason: str,
                  detail: str) -> list[dict]:
    """One archive row per source row carrying the text (D59)."""
    out = []
    n = L.LEGACY.index(loc) + 1 if loc in L.LEGACY else None
    for ri in c.rows:
        claims, fl, sub, _ = rows[ri]
        if spec.vertical:
            col = spec.fields[fi][1]
        else:
            col = L.legacy_columns(spec, n, key[1] if spec.slots else None)[0 if spec.slots else fi]
        if fl is not None:
            source, (version, date) = L.FIRST_LEVEL, L.first_level_version(fl)
        else:
            source, version, date = sub[3], sub[2][:12], sub[4]
        out.append({"locale_table": spec.table, "field_name": spec.fields[fi][0], "entity_id": key[0],
                    "sub_id": key[1] if len(key) > 1 else 0, "locale": loc, "source": source,
                    "expansion_mask": sum(BIT[e] for e in claims), "source_column": f"{spec.legacy}.{col}",
                    "source_version": version, "source_date": date, "reason": reason, "detail": detail, "text": text})
    return out


def _criteria(crit: dict) -> str:
    """D55 criterion that beat a text in each expansion of its English text: one name, or 'v: ...; w: ...'."""
    if len(set(crit.values())) == 1:
        return next(iter(crit.values()))
    return "; ".join(f"{e}: {crit[e]}" for e in sorted(crit, key=L.ORDER.get))


def _build_one(ctx, spec: L.Spec, absent: set, archive: list) -> None:
    rule = ctx.rule
    tbl = spec.table
    nf = len(spec.fields)
    versions = L.english(ctx.out, spec, absent)
    lin = L.lineages(ctx.out, spec.lineage)
    parent = _parent_exps(ctx, spec)
    groups = L.source_rows(ctx, spec, rule)
    out = []
    for (key, loc), rows in sorted(groups.items(), key=lambda kv: (kv[0][0], kv[0][1])):
        fv = versions.get(key, {})
        cands = L.anchor_group(fv, rows, nf)
        where = [{e: v for v in fv.get(fi, ()) for e in v.exts} for fi in range(nf)]     # field -> exp -> version
        exists = _entity_exps(fv)
        # choice per expansion and field
        chosen: dict = {}
        by_field = defaultdict(list)
        for (fi, t), c in cands.items():
            if c.anchor is not None:
                by_field[fi].append((t, c))
        for fi in range(nf):
            for e in exists:
                v = where[fi].get(e)
                if v is None:
                    continue
                best = None
                for t, c in by_field[fi]:
                    if c.anchor is v:
                        k = L.rank(c, t, e, v.en, loc)
                        if best is None or k < best[0]:
                            best = (k, t)
                if best is not None:
                    chosen[(fi, e)] = best
        # D58: the first-level text of e over an English text empty in e is what the core of e shows; where D54 / D55
        # did not already make it the value of e, it becomes it
        shown: dict = {}                                    # (field, exp) -> text
        for (fi, t), c in cands.items():
            for e in c.fl:
                if chosen.get((fi, e), (None, None))[1] == t or not _empty_english(spec, where[fi].get(e), key, e, parent):
                    continue
                if L.shown_on_empty(e, tbl, spec.fields[fi][0], key, loc):
                    assert (fi, e) not in shown, (tbl, key, loc, fi, e)     # one first-level row per key and expansion
                    shown[(fi, e)] = t
        final = {k: x[1] for k, x in chosen.items()}
        final.update(shown)
        written = set(final.values())
        # rules, and the archive of the texts written nowhere (D59)
        for (fi, t), c in cands.items():
            if c.anchor is None:
                for e in c.claims:
                    rule("R-LOC-GOAL-KEPT" if shown.get((fi, e)) == t else "R-LOC-ORPHAN", e, 1, tbl)
                if t not in written:
                    archive += _archive_rows(spec, key, loc, fi, t, c, rows, "R-LOC-ORPHAN",
                                             _orphan_detail(spec, key, fi, versions, parent))
                continue
            for e in c.claims:
                if where[fi].get(e) is not None and e not in c.anchor.exts and shown.get((fi, e)) != t:
                    rule("R-LOC-ANCHOR", e, 1, f"{tbl}: {c.how}")
            crit = {}
            for e in sorted(c.anchor.exts | {x for x in c.fl if shown.get((fi, x)) == t}, key=L.ORDER.get):
                if shown.get((fi, e)) == t:
                    rule("R-LOC-FL-SHOWN", e, 1, tbl)
                    continue
                if final[(fi, e)] != t:
                    crit[e] = (L.SHOWN_CRITERION if (fi, e) in shown
                               else L.criterion(chosen[(fi, e)][0], L.rank(c, t, e, c.anchor.en, loc)))
                    rule("R-LOC-PRIORITY", e, 1, f"{tbl}: {crit[e]}")
                elif e not in c.claims:
                    rule("R-LOC-PROPAGATED", e, 1, tbl)
            if t not in written:
                archive += _archive_rows(spec, key, loc, fi, t, c, rows, "R-LOC-PRIORITY", _criteria(crit))
        # rows: one per lineage and set of equal texts
        tuples = {}
        for e in exists | {e for _, e in shown}:
            vals = tuple(shown[(fi, e)] if (fi, e) in shown else ABSENT if where[fi].get(e) is None else final.get((fi, e))
                         for fi in range(nf))
            if any(x is not None and x is not ABSENT for x in vals):
                tuples[e] = vals
        merged: list = []                                   # [lineage, mask, values]
        for e in sorted(tuples, key=lambda x: -L.ORDER[x]):
            vals, ln = tuples[e], lin.get((key[0], e), 0)
            for g in merged:
                if g[0] == ln and all(a is ABSENT or b is ABSENT or a == b for a, b in zip(g[2], vals)):
                    g[1] |= BIT[e]
                    g[2] = tuple(b if a is ABSENT else a for a, b in zip(g[2], vals))
                    break
            else:
                merged.append([ln, BIT[e], vals])
        seen = defaultdict(set)                             # equal texts in two lineages: one row each (D49)
        for ln, m, vals in merged:
            vals = tuple(None if x is ABSENT else x for x in vals)
            if len(seen[vals]) == 1 and ln not in seen[vals]:
                rule("R-LINEAGE-SPLIT", "w", 1, tbl)
            seen[vals].add(ln)
            out.append({**dict(zip(spec.keys, key)), "locale": loc, "expansion_mask": m,
                        **{f: x for (f, _), x in zip(spec.fields, vals)}})
    ctx.out.insert(tbl, out)


def _empty_english(spec: L.Spec, v, key: tuple, e: str, parent: dict) -> bool:
    """The English text of a field is empty for the core of e: its version there is '', or (quest objective) the goal
    row is absent from e while the quest exists there (the core reads ObjectiveText '')."""
    if v is not None:
        return v.en == ""
    return spec.table == GOAL and e in parent.get(key[0], ())


def _entity_exps(fv: dict) -> set:
    return {e for vs in fv.values() for v in vs for e in v.exts}
