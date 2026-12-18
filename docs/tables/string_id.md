# string_id

Tags that scripts use to find creatures and game objects: a template, a creature or game object placed in the world, or a spawn group can carry a tag, and a script finds all the things that carry it by its name.

- **Key:** `id`.
- **Expansions:** `string_id` holds the identifier only; the name is in [`string_id_version`](#string_id_version), one row per version: see [Tables with versions](../concepts.md#tables-with-versions).

| Column | Type | Meaning |
|---|---|---|
| `id` | integer | Identifier of the tag: the number the other tables hold. |

## string_id_version

- **Key:** `string_id`, `expansion_mask`.

| Column | Type | Meaning |
|---|---|---|
| `string_id` | integer | The tag. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `name` | text | Name of the tag, by which the scripts look it up. |

## Related tables

| Table | What it holds |
|---|---|
| [`creature_template`](../tables/creature_template.md) | `string_id_1`, `string_id_2`: tags of a kind of creature. |
| [`gameobject_template`](../tables/gameobject_template.md) | `string_id`: tag of a kind of game object. |
| [`creature_spawn_template_version`](../tables/creature_spawn_template.md#creature_spawn_template_version), [`gameobject_spawn_addon`](../tables/gameobject.md#gameobject_spawn_addon) | `string_id`: tag of a creature or game object placed in the world. |
| [`spawn_group_version`](../tables/spawn_group.md#spawn_group_version) | `string_id`: tag of a spawn group. |
