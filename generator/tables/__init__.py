"""Table builders, one module per domain. Each `build(ctx)` reads its source tables, normalizes
them (stage 2), merges the expansions (stage 3: Pattern A or versioned rows) and inserts the result.

Order matters only where a builder uses what an earlier one produced: creatures.py hands the
template list links to vendors.py; texts.py extends broadcast_text keys; spawns.py drops the keys
of orphan spawns; recycled.py reads the merged Pattern A tables back (run last, from build.py).
"""
from __future__ import annotations

from . import creatures, gameobjects, items, loot, players, quests, server, spawns, spells, texts, vendors, world

STEPS = [
    ("server", server.build),
    ("texts", texts.build),
    ("creature_templates", creatures.build_templates),
    ("creature_misc", creatures.build_misc),
    ("gameobject_templates", gameobjects.build),
    ("items", items.build),
    ("quests", quests.build),
    ("spawns", spawns.build),
    ("loot", loot.build),
    ("vendors", vendors.build),
    ("world", world.build),
    ("players", players.build),
    ("spells", spells.build),
]
