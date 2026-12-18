# worldstate_name

A world state is a number kept by the server for a map or for the whole world, and often shown by the game client: the score of a battleground, the stage of an event, whether a door is open. This table gives a name to the world states. Only a named world state can be tested by a condition (type 42); game masters see the names in the list of world states. [`worldstate_expression`](#worldstate_expression) holds tests made on several world states at once.

- **Key:** `worldstate_id`, `expansion_mask`.
- **Expansions:** one row per version, in every table of this page: see [Tables with versions](../concepts.md#tables-with-versions).

| Column | Type | Meaning |
|---|---|---|
| `worldstate_id` | integer | The world state. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `name` | text | Its name, for humans. |

## worldstate_expression

A test on world states, used by spawn groups and achievements. `worldstate_expression` holds the identifier only; the test is in [`worldstate_expression_version`](#worldstate_expression_version).

- **Key:** `id`.

| Column | Type | Meaning |
|---|---|---|
| `id` | integer | Identifier of the expression. |

## worldstate_expression_version

- **Key:** `worldstate_expression_id`, `expansion_mask`.

| Column | Type | Meaning |
|---|---|---|
| `worldstate_expression_id` | integer | The expression. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `expression` | text | The test, in hexadecimal, in the form of the file WorldStateExpression of later game clients: comparisons of world states (or of the date, the time…) with numbers, joined by AND, OR or XOR. The server evaluates it on the map. |

## Related tables

| Table | What it holds |
|---|---|
| [`conditions`](conditions.md) | Type 42 compares a world state with a number. |
| [`spawn_group_version`](../tables/spawn_group.md#spawn_group_version) | `worldstate_expression_id`: when a spawn group appears. |
| [`achievement_criteria_requirement`](achievement_reward.md#achievement_criteria_requirement) | Type 26 tests an expression. |
| [`instance_encounter_version`](instance_template.md#instance_encounter_version) | `complete_worldstate_id`: the world state set when an encounter is done. |
