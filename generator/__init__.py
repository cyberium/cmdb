"""cmdb generator (docs/ARCHITECTURE.md § 5): sources -> out/cmdb.sqlite, overwritten each run.

Stage 1, sources    load_sources.py (official repositories -> out/sources/), reader.py (read-only
                    access; FLOAT values written the D30 way), keys.py (existence keys per expansion)
Stage 2, normalize  normalize.py (value rules, column mappings), flagmap.py (semantic flags: the
                    only link to the flag registry), remap.py (ids addressed by content)
Stage 3, merge      merge_entities.py (Pattern A: base + overrides), merge_sets.py (versioned rows,
                    expansion_mask), tables/ (one builder per domain)
Stage 4, write      writer.py (database from the DDL), rules.py (named rules, counted: rules.tsv)
Entry point         build.py (pipeline), context.py (what the builders share), floats.py (float32, D30)

To come: translations (locales/ -> *_locale, D12 / D21) as a pipeline step after the entities in
build.py; CLS (Step 3) in tables/creatures.py before the creature_template merge.
"""
