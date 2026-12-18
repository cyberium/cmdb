"""meta_recycled_id (D24, A1): lineages of ids whose name changes to an unrelated one between expansions
(Blizzard reused the id for another entity). Read back from the merged Pattern A tables.

Lineage invariant (D49): a REFERENCE to a recycled id may cover several lineages (the id means what each expansion
means by it), but the entity's OWN data never serves two lineages: a row of a table whose primary key starts with the
entity's key (child rows, overrides, translations) whose expansion_mask meets two lineages is split into one row per
lineage (same values: no core reads anything different), and the rows of its children (composite FK with
expansion_mask: npc_text_option, quest_poi_point) with it. Counted as R-LINEAGE-SPLIT."""
from __future__ import annotations

import re
import unicodedata
from collections import defaultdict

from ..reader import BIT, EXPS

STOP = {"old", "zzold", "deprecated", "unused", "test", "the", "of", "and", "zz", "nyi", "dnd", "dep", "ph",
        "de", "la", "le", "les", "du", "des"}      # + French articles: classic-db has a few French names
NAMED = (("creature_template", "entry", "name"), ("gameobject_template", "entry", "name"), ("item_template", "entry", "name"),
         ("quest_template", "entry", "title"), ("spell", "id", "name"))
# Identity of an entity besides its name (source columns): equal in two expansions = the same entity, renamed at most
# (talents renamed in 3.x, mounts, French names of classic-db). A recycled id changes its name AND its identity.
IDENTITY = {"creature_template": ("creature_template", "Entry", ("DisplayId1", "CreatureType", "Family")),
            "gameobject_template": ("gameobject_template", "entry", ("type", "displayId")),
            "item_template": ("item_template", "entry", ("class", "subclass", "displayid", "InventoryType")),
            "quest_template": ("quest_template", "entry", ("ZoneOrSort", "QuestLevel", "ReqItemId1", "ReqCreatureOrGOId1", "SrcItemId")),
            "spell": ("spell.spell_template", "Id", ("SpellIconID", "SpellVisual", "Effect1", "EffectApplyAuraName1",
                                                     "EffectImplicitTargetA1"))}


def words(name) -> set[str]:
    """Significant words of a name: accents dropped, split on anything but letters and digits (l'Aldor -> aldor)."""
    n = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode().lower()
    return {w for w in re.split(r"[^a-z0-9]+", n) if len(w) > 2 and w not in STOP}


def _names(ctx, table, key, col) -> dict:
    """{id: {exp: name}} as each expansion sees it (base, then name override)."""
    names = defaultdict(dict)
    for k, m, nm in ctx.out.query(f"SELECT {key}, expansion_mask, {col} FROM {table}"):
        for e in EXPS:
            if m & BIT[e]:
                names[k][e] = nm
    w, b = ctx.out.override_bits[(table, col)]
    for k, m, nm, om in ctx.out.query(f"SELECT o.{key}, o.expansion_mask, o.{col}, o.override_mask FROM {table}_override o"):
        if w == 1 and om >> b & 1:
            for e in EXPS:
                if m & BIT[e]:
                    names[k][e] = nm
    return names


def build(ctx) -> None:
    rows = []
    for table, key, col in NAMED:
        src_table, src_key, cols = IDENTITY[table]
        ident = {e: {r[src_key]: tuple(r[c] for c in cols) for r in ctx.src.fetch(e, src_table, [src_key, *cols])} for e in EXPS}
        for k, per in _names(ctx, table, key, col).items():
            es = [e for e in EXPS if e in per]
            parent = {e: e for e in es}

            def root(x):
                while parent[x] != x:
                    x = parent[x]
                return x
            for a, ea in enumerate(es):          # same entity: a common word, a name without word, or the same identity
                for eb in es[a + 1:]:
                    wa, wb = words(per[ea]), words(per[eb])
                    if not wa or not wb or wa & wb or ident[ea].get(k) == ident[eb].get(k):
                        parent[root(eb)] = root(ea)
            lineages: dict[str, dict] = {}
            for e in es:
                lin = lineages.setdefault(root(e), {"m": 0, "n": per[e]})
                lin["m"] |= BIT[e]
            if len(lineages) > 1:
                for i, lin in enumerate(lineages.values(), 1):
                    rows.append({"table_name": table, "entity_id": k, "lineage": i, "expansion_mask": lin["m"], "label": lin["n"]})
                ctx.rule("R-RECYCLED", "w", 1, table)
    ctx.out.insert("meta_recycled_id", rows)
    split_lineages(ctx, rows)


ENTITY_KEY = {t: k for t, k, _ in NAMED}


def owned_tables(ctx) -> list[tuple[str, str, str]]:
    """(table, first primary-key column, entity table) of every table whose rows are own data of a Pattern A entity."""
    out = []
    for t, cols in sorted(ctx.out.cols.items()):
        if "expansion_mask" not in cols or t.startswith("meta_") or t in ENTITY_KEY:
            continue
        pk = [r[1] for r in sorted(ctx.out.query(f'PRAGMA table_info("{t}")'), key=lambda r: r[5]) if r[5]]
        if not pk:
            continue
        if t.endswith("_override") and t[:-9] in ENTITY_KEY:
            out.append((t, pk[0], t[:-9]))
            continue
        for fk in ctx.out.query(f'PRAGMA foreign_key_list("{t}")'):
            if fk[3] == pk[0] and fk[2] in ENTITY_KEY and fk[4] == ENTITY_KEY[fk[2]]:
                out.append((t, pk[0], fk[2]))
    return out


def split_lineages(ctx, rows) -> None:
    lineages = defaultdict(list)
    for r in rows:
        lineages[(r["table_name"], r["entity_id"])].append(r["expansion_mask"])
    children = defaultdict(list)       # header table -> [(child table, [(child col, header col)])]
    for t in ctx.out.cols:
        fks = defaultdict(list)
        for fk in ctx.out.query(f'PRAGMA foreign_key_list("{t}")'):
            fks[fk[0]].append((fk[2], fk[3], fk[4]))
        for v in fks.values():
            if any(c == "expansion_mask" for _, c, _ in v):
                children[v[0][0]].append((t, [(c, h) for _, c, h in v]))
    for table, col, entity in owned_tables(ctx):
        cols = ctx.out.cols[table]
        todo = []
        for row in ctx.out.query(f'SELECT rowid, * FROM "{table}"').fetchall():
            d = dict(zip(cols, row[1:]))
            parts = [m & d["expansion_mask"] for m in lineages.get((entity, d[col]), ()) if m & d["expansion_mask"]]
            if len(parts) > 1:
                todo.append((row[0], d, parts))
        for rowid, d, parts in todo:
            for child, pairs in children.get(table, ()):
                where = " AND ".join(f'"{c}" = ?' for c, _ in pairs)
                ccols = ctx.out.cols[child]
                kids = [dict(zip(ccols, r)) for r in ctx.out.query(f'SELECT * FROM "{child}" WHERE {where}', [d[h] for _, h in pairs])]
                ctx.out.query(f'DELETE FROM "{child}" WHERE {where}', [d[h] for _, h in pairs])
                ctx.out.insert(child, [{**k, "expansion_mask": m} for k in kids for m in parts])
            ctx.out.query(f'DELETE FROM "{table}" WHERE rowid = ?', (rowid,))
            ctx.out.insert(table, [{**d, "expansion_mask": m} for m in parts])
            ctx.rule("R-LINEAGE-SPLIT", "w", 1, table)
