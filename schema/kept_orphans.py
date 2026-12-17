"""Orphans of the source databases kept by the conversion (R-ORPHAN-KEPT, D35, D49): references to a row
that the source of that expansion does not have either. Frozen from the full audit with the sources
(`python3 -I tools/audit.py --write-kept-orphans`); `tools/audit.py --invariants` accepts these and no other.
Each: (table, column, expansion, repr of the key).
"""
KEPT_ORPHANS = [
    ('npc_text_option', 'broadcast_text_id', 'v', '(9686, 0, 16176)'),
    ('npc_text_option', 'broadcast_text_id', 'v', '(9698, 0, 16187)'),
    ('spawn_group_spawn', 'guid', 't', '(9026, 1080322)'),
    ('spawn_group_spawn', 'guid', 't', '(9053, 1080558)'),
    ('spawn_group_spawn', 'guid', 't', '(9053, 1080561)'),
]
