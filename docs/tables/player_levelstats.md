# player_levelstats

The base attributes of the players, for each race, class and level: strength, agility, stamina, intellect and spirit before equipment and auras. The other tables of this page give the base health and mana for each class and level, the experience needed for each level, and the mails a player receives on reaching a level.

- **Key:** `race`, `unit_class`, `level`, `expansion_mask`.
- **Expansions:** one row per version, in every table of this page: see [Tables with versions](../concepts.md#tables-with-versions).

| Column | Type | Meaning |
|---|---|---|
| `race` | integer | Race: a row of [ChrRaces](../client/ChrRaces.md). |
| `unit_class` | integer | Class: a row of [ChrClasses](../client/ChrClasses.md). |
| `level` | integer | Level. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `strength` | integer | Base strength. |
| `agility` | integer | Base agility. |
| `stamina` | integer | Base stamina. |
| `intellect` | integer | Base intellect. |
| `spirit` | integer | Base spirit. |

## player_classlevelstats

The base health and mana of the players, for each class and level.

- **Key:** `unit_class`, `level`, `expansion_mask`.

| Column | Type | Meaning |
|---|---|---|
| `unit_class` | integer | Class: a row of [ChrClasses](../client/ChrClasses.md). |
| `level` | integer | Level. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `base_health` | integer | Base health. |
| `base_mana` | integer | Base mana. |

## player_level_xp

Experience, level by level.

- **Key:** `level`, `expansion_mask`.

| Column | Type | Meaning |
|---|---|---|
| `level` | integer | Level. 0 is used only by `exploration_base_xp`. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `xp_for_next_level` | integer, optional | Experience points a player of this level needs to reach the next one. Empty = none given for this level. |
| `exploration_base_xp` | integer, optional | Experience points for discovering an area of this level (the level of an area is given by the game client). The server gives less for an area far below the player's level, and no more than for an area five levels above. Empty = none given for this level. |

## mail_level_reward

Mails sent to a player who reaches a level.

- **Key:** `level`, `race_mask`, `expansion_mask`.
- **Expansions:** TBC and WotLK: the Vanilla server does not read this table.

| Column | Type | Meaning |
|---|---|---|
| `level` | integer | Level reached. |
| `race_mask` | flags | Races of the players who receive it: bit = race number − 1, a row of [ChrRaces](../client/ChrRaces.md). It must hold at least one race a player can play. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `mail_template_id` | integer | The mail: a row of [MailTemplate](../client/MailTemplate.md). |
| `sender_creature_id` | integer | Creature shown as the sender: a row of [`creature_template`](../tables/creature_template.md). |

## Related tables

| Table | What it holds |
|---|---|
| [`player_create_info`](player_create_info.md) | What a new character starts with. |
| [`pet_levelstats`](pet_levelstats.md) | The same values for pets. |
| [`creature_classlevelstats`](../tables/creature_classlevelstats.md#creature_classlevelstats) | The base values of the creatures. |
