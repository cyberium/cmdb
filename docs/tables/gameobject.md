# gameobject

One row per game object placed in the world (door, chest, herb, sign, chair…): where it stands, how it is turned, which template it uses, how long it takes to come back. The other tables of this page add what belongs to one placed object only.

- **Key:** `guid`, the number of the placed object (the *spawn*).
- **Expansions:** `expansion_mask` says in which expansions the spawn exists. The values of `gameobject` are those of the most recent of these expansions; when an older expansion uses other values, they are in [`gameobject_override`](#gameobject_override): see [Values per expansion](../concepts.md#values-per-expansion). The other tables of this page keep one row per version: see [Tables with versions](../concepts.md#tables-with-versions).

A column marked *WotLK* does not exist in the older expansions.

## gameobject

| Column | Type | Meaning |
|---|---|---|
| `guid` | integer | Identifier of the spawn. |
| `expansion_mask` | integer | Expansions where the spawn exists (see above). |
| `gameobject_id` | integer, optional | Template of the object: a row of [`gameobject_template`](../tables/gameobject_template.md). Empty = the template is chosen each time it appears: by its spawn group ([`spawn_group`](spawn_group.md)) or at random among [`gameobject_spawn_entry`](#gameobject_spawn_entry). |
| `map_id` | integer | Map: a row of [Map](../client/Map.md). |
| `spawn_mask` | integer | Difficulties of the map where it appears, one bit each, as [`creature.spawn_mask`](creature.md#creature). 0 = it does not appear when the map loads. |
| `phase_mask` | integer | Phases where it can be seen, one bit each. 1 = the normal phase. *WotLK* |
| `pos_x`, `pos_y`, `pos_z` | real | Position on the map, in yards. |
| `orientation` | real | Direction it faces, in radians. |
| `rotation_0`, `rotation_1`, `rotation_2`, `rotation_3` | real | Rotation of the object, as a quaternion (x, y, z, w). When `rotation_2` and `rotation_3` are both 0, the servers turn it by `orientation` around the vertical axis instead. |
| `respawn_min_sec` | integer | Shortest time before it comes back after it is used up (a chest opened, a herb picked), in seconds. Negative = it does not appear by itself: a script or an event makes it appear, and the delay is the absolute value. |
| `respawn_max_sec` | integer | Longest time, in seconds: the delay is drawn between the two. A value below `respawn_min_sec` counts as `respawn_min_sec`. |

## gameobject_override

Values of `gameobject` for the older expansions, when they differ: see [Tables with an override table](../concepts.md#tables-with-an-override-table).

| Column | Type | Meaning |
|---|---|---|
| `guid` | integer | The spawn. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `override_mask` | integer | Columns this row replaces, one bit each: the bits are given by `meta_override_column`. |
| `gameobject_id`, `map_id`, `spawn_mask`, `phase_mask`, `pos_x`, `pos_y`, `pos_z`, `orientation`, `rotation_0`, `rotation_1`, `rotation_2`, `rotation_3`, `respawn_min_sec`, `respawn_max_sec` | as in `gameobject`, optional | Value of the column for these expansions, used only when its bit is set in `override_mask`. With its bit set, an empty value means empty (for `gameobject_id`: the template is chosen when it appears). |

## gameobject_spawn_entry

Templates among which a spawn whose `gameobject_id` is empty is drawn, each with the same chance, each time it appears.

| Column | Type | Meaning |
|---|---|---|
| `guid` | integer | The spawn. |
| `gameobject_id` | integer | A possible template: a row of `gameobject_template`. |
| `expansion_mask` | integer | Expansions where this choice exists. |

## gameobject_spawn_addon

Starting state of one spawn. A spawn without a row here has a complete animation (255) and the state its template gives it.

| Column | Type | Meaning |
|---|---|---|
| `guid` | integer | The spawn. |
| `expansion_mask` | integer | Expansions of this version. |
| `anim_progress` | integer | Progress of its animation, sent to the game client: 0 to 255, 255 = complete. Vanilla and TBC count it in percent: percent = value × 100 / 255, rounded; a value above 255 stands for percent = value − 155. |
| `go_state` | integer | State when it appears: 0 in use (a door open), 1 ready (a door closed), 2 in use in another way (a door broken open). −1 = the state its template gives it. |
| [`string_id`](../tables/string_id.md) | integer, optional | Tag that scripts use to find this object: a row of `string_id`. |
| `path_rotation_0`, `path_rotation_1`, `path_rotation_2`, `path_rotation_3` | real | Rotation of what carries the object (a transport, a moving path), as a quaternion (x, y, z, w), sent to the game client. (0, 0, 0, 1) = none; a value that is not a rotation counts as none. *WotLK* |

## gameobject_battleground

Ties a spawn to an event of its battleground (a flag, a base taken by a team, the doors…): the object is there only while the event is active.

| Column | Type | Meaning |
|---|---|---|
| `guid` | integer | The spawn. |
| `expansion_mask` | integer | Expansions of this version. |
| `event_1` | integer | The event, for example a base or the doors. With `event_2`, it names a row of [`battleground_event`](../tables/battleground_template.md#battleground_event) for the map of the spawn. |
| `event_2` | integer | The state of that event, for example assaulted or controlled by a team. |

## Related tables

| Table | What it holds |
|---|---|
| `gameobject_template` | The template of each game object. |
| [`spawn_group`](spawn_group.md) | Groups of spawns that appear together. |
| [`creature`](creature.md) | Creatures placed in the world. |
| [`game_event_gameobject`](../tables/game_event.md#game_event_gameobject) | Spawns shown during a game event. |
