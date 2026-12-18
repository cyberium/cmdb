# spawn_group

Groups of spawns that the server handles together: creatures or game objects with a limit of members alive at once, templates drawn at random, a formation, squads, or a condition to appear. A creature or game object placed in the world ([`creature`](creature.md), [`gameobject`](gameobject.md)) belongs to a group through [`spawn_group_spawn`](#spawn_group_spawn).

- **Key:** `id`. One row per group in `spawn_group`; its definition, per expansion, is in [`spawn_group_version`](#spawn_group_version).
- **Expansions:** each row of the other tables counts for the expansions of its `expansion_mask`: see [Tables with versions](../concepts.md#tables-with-versions).
- **Flags:** a *flags* column holds named bits, listed in [Flags](../FLAGS.md).

## spawn_group

| Column | Type | Meaning |
|---|---|---|
| `id` | integer | Identifier of the group. |

## spawn_group_version

| Column | Type | Meaning |
|---|---|---|
| `spawn_group_id` | integer | The group. |
| `expansion_mask` | integer | Expansions of this version. |
| `name` | text | Name of the group, for people and for the commands of the server. |
| `group_type` | integer | Kind of members: 0 creatures, 1 game objects. |
| `max_count` | integer | Largest number of members alive at the same time. 0 = set by the server from the members and their templates. |
| `condition_id` | integer, optional | Condition for the group to appear, checked on the map: a row of [`conditions`](../tables/conditions.md). Empty = none. |
| `worldstate_expression_id` | integer, optional | World state expression for the group to appear: a row of [`worldstate_expression`](../tables/worldstate_name.md#worldstate_expression). Empty = none. Not used when `condition_id` is set. |
| `flags` | flags | How the members act together: enter combat together, come back together, return home together, disappear when the condition fails, mirror the formation. |
| [`string_id`](../tables/string_id.md) | integer, optional | Tag that scripts use to find this group: a row of `string_id`. |
| `respawn_override_min_sec` | integer, optional | Time before the whole group comes back, in seconds, instead of the delays of its members. Empty = the members' own delays. |
| `respawn_override_max_sec` | integer, optional | Longest such time: the delay is drawn between the two. Empty = `respawn_override_min_sec`. |

## spawn_group_entry

Templates drawn at random for the members of a group that have no template of their own: an empty `creature_id` or `gameobject_id`, and no list in [`creature_spawn_entry`](creature.md#creature_spawn_entry) or [`gameobject_spawn_entry`](gameobject.md#gameobject_spawn_entry).

| Column | Type | Meaning |
|---|---|---|
| `spawn_group_id` | integer | The group. |
| `entry` | integer | The template: a row of [`creature_template`](../tables/creature_template.md) or [`gameobject_template`](../tables/gameobject_template.md), depending on `group_type`. |
| `expansion_mask` | integer | Expansions of this version. |
| `min_count` | integer | Members given this template first, before the others are drawn. |
| `max_count` | integer | Largest number of members alive with this template. 0 = no limit. |
| `chance` | integer | Chance of drawing this template, in percent. 0 = drawn with the same chance as the other templates without a chance. |

## spawn_group_spawn

Members of a group.

| Column | Type | Meaning |
|---|---|---|
| `spawn_group_id` | integer | The group. |
| `guid` | integer | The member: a row of [`creature`](../tables/creature.md#creature) or [`gameobject`](../tables/gameobject.md#gameobject), depending on `group_type`. |
| `expansion_mask` | integer | Expansions of this version. |
| `slot_id` | integer | Place of the member in the formation: 0 = the leader, then 1, 2… without gaps. −1 = not in the formation. |
| `chance` | integer | Chance that this member appears, in percent. 0 = always. |

## spawn_group_formation

Formation in which a group of creatures moves behind its leader.

| Column | Type | Meaning |
|---|---|---|
| `spawn_group_id` | integer | The group. |
| `expansion_mask` | integer | Expansions of this version. |
| `formation_type` | integer | Shape: 0 random, 1 single file, 2 side by side, 3 V shape, 4 fanned out behind, 5 fanned out in front, 6 circle around the leader. |
| `formation_spread` | real | Distance between the members, in yards (−15 to 15). |
| `formation_options` | integer | Options, one bit each: 2 = keep the formation compact. Bit 1 (followers do not look for a path) is not used by the servers. |
| `comment` | text, optional | Free note for contributors. |

## spawn_group_link

Linked groups: when this group enters combat together (flag `aggro_together`), the linked group enters combat too, if it has the same flag.

| Column | Type | Meaning |
|---|---|---|
| `spawn_group_id` | integer | The group. |
| `linked_spawn_group_id` | integer | The linked group: a row of `spawn_group`. |
| `expansion_mask` | integer | Expansions where the link exists. |

## spawn_group_squad

Squads of a group: each time the group appears, the server picks one squad at random (in a dungeon, once for the life of the instance). Only the members of that squad appear, each with the template given here.

| Column | Type | Meaning |
|---|---|---|
| `spawn_group_id` | integer | The group. |
| `squad_id` | integer | Number of the squad in its group. |
| `guid` | integer | A member of the squad: a row of `creature` or `gameobject`. |
| `expansion_mask` | integer | Expansions of this version. |
| `entry` | integer | Template given to this member when its squad is picked. |

## Related tables

| Table | What it holds |
|---|---|
| [`creature`](creature.md), [`gameobject`](gameobject.md) | The members, placed in the world. |
| `conditions`, `worldstate_expression` | The conditions for a group to appear. |
