# player_create_info

What a new character starts with. `player_create_info` gives where each race and class starts; the other tables give its action bar, skills, spells and extra items, and the names a player may not take.

- **Key:** `race`, `unit_class`, `expansion_mask`. A race and class pair without a row cannot be created.
- **Expansions:** one row per version, in every table of this page: see [Tables with versions](../concepts.md#tables-with-versions).

| Column | Type | Meaning |
|---|---|---|
| `race` | integer | Race: a row of [ChrRaces](../client/ChrRaces.md). |
| `unit_class` | integer | Class: a row of [ChrClasses](../client/ChrClasses.md). |
| `expansion_mask` | integer | Expansions this row counts for. |
| `map_id` | integer | Starting map: a row of [Map](../client/Map.md). |
| `zone_id` | integer | Starting zone: a row of [AreaTable](../client/AreaTable.md). |
| `pos_x`, `pos_y`, `pos_z` | real | Starting position, in yards. |
| `orientation` | real | Direction faced at the start, in radians. |

## player_create_action

The buttons of the action bar of a new character.

- **Key:** `race`, `unit_class`, `button`, `expansion_mask`.

| Column | Type | Meaning |
|---|---|---|
| `race` | integer | Race: a row of [ChrRaces](../client/ChrRaces.md). |
| `unit_class` | integer | Class: a row of [ChrClasses](../client/ChrClasses.md). |
| `button` | integer | Slot of the action bars, from 0: up to 119 in Vanilla, 131 in TBC, 143 in WotLK. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `action` | integer | What the button holds: a spell, a macro or an item, as `action_type` says. |
| `action_type` | integer | 0 spell (a row of [`spell`](../tables/spell.md)), 64 macro, 128 item (a row of [`item_template`](../tables/item_template.md)). |

## player_create_skill

The skills of a new character.

- **Key:** `race_mask`, `class_mask`, `skill_id`, `expansion_mask`.

| Column | Type | Meaning |
|---|---|---|
| `race_mask` | flags | Races that get the skill: bit = race number − 1, a row of [ChrRaces](../client/ChrRaces.md). 0 = all races. |
| `class_mask` | flags | Classes that get the skill: bit = class number − 1, a row of [ChrClasses](../client/ChrClasses.md). 0 = all classes. |
| `skill_id` | integer | The skill: a row of [SkillLine](../client/SkillLine.md). |
| `expansion_mask` | integer | Expansions this row counts for. |
| `step` | integer | For a skill with ranks, the rank given, which sets the maximum value of the skill. 0 = the first rank. |
| `note` | text, optional | Comment, for humans. |

## player_create_spell

The spells of a new character.

- **Key:** `race`, `unit_class`, `spell_id`, `expansion_mask`.

| Column | Type | Meaning |
|---|---|---|
| `race` | integer | Race: a row of [ChrRaces](../client/ChrRaces.md). |
| `unit_class` | integer | Class: a row of [ChrClasses](../client/ChrClasses.md). |
| `spell_id` | integer | The spell: a row of `spell`. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `note` | text, optional | Comment, for humans. |

## player_create_item

Items given to a new character, in addition to the starting outfit of the game client.

- **Key:** `race`, `class`, `item_id`, `expansion_mask`.

| Column | Type | Meaning |
|---|---|---|
| `race` | integer | Race: a row of [ChrRaces](../client/ChrRaces.md). |
| `class` | integer | Class: a row of [ChrClasses](../client/ChrClasses.md). |
| `item_id` | integer | The item: a row of `item_template`. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `amount` | integer | How many. 0 = the row is ignored. |

## reserved_name

Names that no character, pet, guild or arena team can take. Only the accounts of game masters can still give them to their characters. Letter case does not matter.

- **Key:** `name`.

| Column | Type | Meaning |
|---|---|---|
| `name` | text | The forbidden name. |
| `expansion_mask` | integer | Expansions this row counts for. |

## Related tables

| Table | What it holds |
|---|---|
| [`player_levelstats`](player_levelstats.md) | Attributes, health, mana and experience for each level. |
