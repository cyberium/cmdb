# creature_model

The 3D models of each creature (up to 4), with a weight for the random choice, and what the servers need to know about each model: its size in combat, its speeds, its gender, its other forms.

- **Key:** `creature_id`, `slot`, `expansion_mask`.
- **Expansions:** each row counts for the expansions of its `expansion_mask`: see [Tables with versions](../concepts.md#tables-with-versions).
- **Flags:** a *flags* column holds named bits, listed in [Flags](../FLAGS.md).

## creature_model

When a creature appears, the server draws one of its models: the chance of a model is its weight divided by the sum of the weights. A model given by a spawn template ([`creature_spawn_template_version.display_id`](creature_spawn_template.md#creature_spawn_template_version)) or by a game event comes first. The model drawn may then be swapped for its model of the other gender ([`creature_model_info`](#creature_model_info)).

| Column | Type | Meaning |
|---|---|---|
| `creature_id` | integer | The creature: a row of [`creature_template`](creature_template.md). |
| `slot` | integer | Place of the model, 1 to 4. |
| `expansion_mask` | integer | Expansions where the creature has this model. |
| `display_id` | integer | The model: a row of [CreatureDisplayInfo](../client/CreatureDisplayInfo.md). |
| `probability` | real | Weight of the model in the draw, a whole number. 0 = never drawn. |

## creature_model_info

One row per model used by creatures. A creature whose model has no row here cannot appear.

- **Key:** `display_id`, `expansion_mask`.

| Column | Type | Meaning |
|---|---|---|
| `display_id` | integer | The model: a row of [CreatureDisplayInfo](../client/CreatureDisplayInfo.md). |
| `expansion_mask` | integer | Expansions of this version. |
| `bounding_radius` | real | Radius of the model, in yards. TBC and WotLK multiply it by the creature's scale. Vanilla takes it as the radius at the creature's own scale, and multiplies it only by changes of scale made by spells. |
| `combat_reach` | real | Reach of the model in melee, in yards, scaled like `bounding_radius`. |
| `speed_walk` | real | Walking speed of the model. 1.0 = normal speed. Used when the creature's own `speed_walk` is 0. |
| `speed_run` | real | Running speed of the model. 1.0 = normal speed. Used when the creature's own `speed_run` is 0. |
| `gender` | integer | 0 male, 1 female, 2 none. The creature takes the gender of its model. |
| `other_gender_display_id` | integer | The same model in the other gender: a row of [CreatureDisplayInfo](../client/CreatureDisplayInfo.md). When the creature appears, it gets one of the two at random. 0 = none. |
| `alternative_display_id` | integer | Another model: a row of [CreatureDisplayInfo](../client/CreatureDisplayInfo.md). Vanilla gives it to a totem summoned by an Alliance player; the TBC and WotLK servers do not use it. 0 = none. |

## creature_model_race

Model used instead of another one for a player of some races: the totems a player summons, and the shapeshift forms of a Horde player when the game gives no Horde model for the form. The Vanilla servers do not use this table.

- **Key:** `display_id`, `race_mask`, `expansion_mask`.

| Column | Type | Meaning |
|---|---|---|
| `display_id` | integer | The model to replace: a row of [CreatureDisplayInfo](../client/CreatureDisplayInfo.md). |
| `race_mask` | flags | Races of the player, one bit each. |
| `expansion_mask` | integer | Expansions of this version. |
| `creature_id` | integer, optional | Creature whose model is used instead (drawn among its models): a row of [`creature_template`](creature_template.md). Empty = `racial_display_id` is used. |
| `racial_display_id` | integer | Model used instead when `creature_id` is empty: a row of [CreatureDisplayInfo](../client/CreatureDisplayInfo.md). |

## Related tables

| Table | What it holds |
|---|---|
| [`creature_template`](creature_template.md) | The creatures, with their `scale`. |
| [`creature_spawn_template`](creature_spawn_template.md) | Spawn templates, which can give another model. |
