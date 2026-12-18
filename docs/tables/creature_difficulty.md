# creature_difficulty

The creature that appears instead of another one in a harder version of a dungeon or raid: heroic dungeons (TBC, WotLK), 25-player and heroic raids (WotLK). Vanilla has no difficulties.

- **Key:** `creature_id`, `difficulty`, `expansion_mask`.
- **Expansions:** each row counts for the expansions of its `expansion_mask`: see [Tables with versions](../concepts.md#tables-with-versions).

A column marked *TBC, WotLK* does not exist in Vanilla.

| Column | Type | Meaning |
|---|---|---|
| `creature_id` | integer | The creature of the normal difficulty: a row of [`creature_template`](creature_template.md). |
| `difficulty` | integer | Difficulty of the map: 1 heroic dungeon, or 25-player raid; 2 10-player heroic raid; 3 25-player heroic raid. TBC only has 1, the heroic dungeon. |
| `expansion_mask` | integer | Expansions of this version. |
| `difficulty_entry` | integer | The creature that appears instead: a row of [`creature_template`](creature_template.md). *TBC, WotLK* |

When a WotLK raid difficulty has no row, the server tries the normal difficulty of the same size (25-player heroic falls back to 25-player), then keeps the creature of `creature_id`.

## Related tables

| Table | What it holds |
|---|---|
| [`creature_template`](creature_template.md) | Both creatures. A heroic or raid version without posture, weapons or auras of its own may take those of the normal version (see `has_addon`). |
