# creature_spawn_template

Spawn templates: values that replace those of the creature template ([`creature_template`](../tables/creature_template.md)) for the placed creatures that use them, through [`creature_spawn_data`](creature.md#creature_spawn_data). A template can give another faction, other roles or flags, another model or weapons, a starting health or mana.

- **Key:** `id`. One row per template in `creature_spawn_template`; its content, per expansion, is in [`creature_spawn_template_version`](#creature_spawn_template_version).
- **Expansions:** each version counts for the expansions of its `expansion_mask`: see [Tables with versions](../concepts.md#tables-with-versions).
- **Flags:** a *flags* column holds named bits, listed in [Flags](../FLAGS.md).

## creature_spawn_template

| Column | Type | Meaning |
|---|---|---|
| `id` | integer | Identifier of the spawn template. |

## creature_spawn_template_version

In this table, an empty column keeps the value of the creature template.

| Column | Type | Meaning |
|---|---|---|
| `creature_spawn_template_id` | integer | The spawn template. |
| `expansion_mask` | integer | Expansions of this version. |
| `name` | text, optional | Name of the template, for people. Not shown in the game. |
| `npc_flags` | flags, optional | Roles of the creature, as `creature_template.npc_flags`: vendor, trainer, quest giver… |
| `unit_flags` | flags, optional | General state, as `creature_template.unit_flags`: cannot be attacked, pacified, immune to players or creatures… |
| [`faction`](../tables/faction.md) | integer, optional | Who it is friendly or hostile to: a row of [FactionTemplate](../client/FactionTemplate.md). |
| `display_id` | integer, optional | Model: a row of [CreatureDisplayInfo](../client/CreatureDisplayInfo.md). It replaces the draw among the template's models ([`creature_model`](creature_model.md)). |
| `equipment_mode` | text | What it holds: `inherit` the weapons of its creature template, `none` no weapons, `set` the weapons of `equipment_id`. |
| `equipment_id` | integer, optional | Weapons when `equipment_mode` is `set`: a row of [`creature_equipment`](creature_equipment.md). Empty otherwise. |
| `cur_health` | integer | Health when it appears. 0 = full health. |
| `cur_mana` | integer | Mana when it appears. 0 = full mana, except for a creature that does not regenerate its power (`creature_template.regen_flags`): it then starts with no mana. |
| `spawn_flags` | flags | How it moves when it appears: runs instead of walking, hovers, without gravity. |
| [`string_id`](../tables/string_id.md) | integer, optional | Tag that scripts use to find this creature: a row of `string_id`. |

## Related tables

| Table | What it holds |
|---|---|
| [`creature_spawn_data`](creature.md#creature_spawn_data) | The spawns that use each template. |
| [`creature_template`](creature_template.md) | The values a spawn template replaces. |
| [`creature_equipment`](creature_equipment.md) | Weapons. |
