# creature_template_aura

Auras a creature casts on itself when it appears, for example a visual effect.

- **Key:** `creature_id`, `spell_id`.
- **Expansions:** `expansion_mask` says in which expansions the creature has the aura: see [Tables with versions](../concepts.md#tables-with-versions).

| Column | Type | Meaning |
|---|---|---|
| `creature_id` | integer | The creature: a row of [`creature_template`](creature_template.md). |
| `spell_id` | integer | The aura: a row of [`spell`](../tables/spell.md). |
| `expansion_mask` | integer | Expansions where the creature has this aura. |

A placed creature with its own row in [`creature_spawn_addon`](creature.md#creature_spawn_addon) does not get these auras: it gets those of [`creature_spawn_aura`](creature.md#creature_spawn_aura) instead. A heroic or raid version ([`creature_difficulty`](creature_difficulty.md)) may take the auras of the normal version: see [`creature_template.has_addon`](../tables/creature_template.md).

## Related tables

| Table | What it holds |
|---|---|
| [`creature_template`](creature_template.md) | The creature. |
| [`creature_spawn_aura`](creature.md#creature_spawn_aura) | Auras of one placed creature. |
