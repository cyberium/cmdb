# conditions

A condition is a test: does the player have this item, is this quest done, is this event active… Many tables point to a condition through a `condition_id` column: the loot, the dialogue option, the teleport or the spawn group applies only when the condition is true.

- **Key:** `id`.
- **Expansions:** shared by the three expansions: the table has no `expansion_mask`, the rows that use a condition carry it. See [Shared tables](../concepts.md#shared-tables). A few types work only in some expansions: they are marked below.
- **Flags:** `flags` holds named bits, listed in [Flags](../FLAGS.md).

| Column | Type | Meaning |
|---|---|---|
| `id` | integer | Identifier of the condition. Some numbers are made by cmdb: see [Identifiers](../concepts.md#identifiers). |
| `condition_type` | integer | What is tested: see [Types](#types). |
| `value_1`, `value_2`, `value_3`, `value_4` | integer | Parameters of the test. Their meaning depends on the type; an unused value is 0. |
| `flags` | flags | Changes to the test: invert its result, swap the source and the target. |
| `comment` | text, optional | Description for humans. It may hold several lines. |

## How a condition is read

**Target and source.** Each table that uses a condition gives it a *target*, usually the player concerned (who loots, talks, takes the quest, clicks, enters the portal), and sometimes a *source*, the creature or game object involved (what is looted, who is talked to, what is clicked). The types below say which one they test. When a type needs a player and none is given, the condition is false. Some uses give no player at all, for example spawn groups and achievements: only the types that need no target work there, such as world states (42), game events (12) and holidays (26).

**Flags.** With the flag that swaps the targets, the source and the target change places before the test. With the flag that inverts the result, the condition is true when the test fails.

**Combining.** Types −1, −2 and −3 combine other conditions, given by their `id` in `value_1` to `value_4`. A combination may only use conditions whose `id` is smaller than its own: the servers refuse it otherwise. Their flags apply to the combined result.

**No condition.** An empty `condition_id` in the other tables means: always true.

Example (an illustration): to require that the player has quest 100 in the quest log and is at least level 10, three rows are needed:

| `id` | `condition_type` | `value_1` | `value_2` | Meaning |
|---|---|---|---|---|
| 1 | 9 | 100 | 0 | Quest 100 is in the quest log. |
| 2 | 15 | 10 | 1 | Level 10 or more. |
| 3 | −1 | 1 | 2 | Both. |

The table that uses it points to condition 3.

## Types

In this list, *target* and *source* are those described above. Reputation ranks are numbered as in [faction](faction.md).

| Type | True when |
|---|---|
| −3 | Condition `value_1` is false (NOT). |
| −2 | At least one of the conditions `value_1`, `value_2`, `value_3`, `value_4` is true (OR). `value_3` and `value_4` are optional: 0 = unused. |
| −1 | All the conditions `value_1`, `value_2`, `value_3`, `value_4` are true (AND). `value_3` and `value_4` are optional: 0 = unused. |
| 0 | Always. |
| 1 | The target has the aura of spell `value_1`, effect `value_2` (0 to 2). |
| 2 | The target player has at least `value_2` copies of item `value_1` in the bags. |
| 3 | The target player wears item `value_1`. In TBC and WotLK, a gem in a worn item counts too. |
| 4 | The source (or the target, when there is no source) is in zone or area `value_1`, a row of [AreaTable](../client/AreaTable.md). `value_2` = 1 inverts the test: not in it. |
| 5 | The target player's rank with faction `value_1` ([Faction](../client/Faction.md)) is at least `value_2`. |
| 6 | The target player (or its corpse) is in team `value_1`: 469 Alliance, 67 Horde. |
| 7 | The target player has skill `value_1` ([SkillLine](../client/SkillLine.md)) at `value_2` or more. |
| 8 | The target player has turned in quest `value_1`. |
| 9 | The target player has quest `value_1` in the quest log. `value_2`: 0 in any state, 1 not complete yet, 2 complete. |
| 10 | The target player has one of the Argent Dawn commission auras. |
| 11 | The target player's honor rank is between `value_1` and `value_2`. Vanilla only: the other servers refuse this type. |
| 12 | Game event `value_1` ([`game_event`](game_event.md)) is active. |
| 13 | The area of the source (or of the target) has at least one of the area flags `value_1` and none of the area flags `value_2` (flags of [AreaTable](../client/AreaTable.md); 0 = no test). |
| 14 | The target's race is in the mask `value_1` and its class in the mask `value_2` (bit = race or class number − 1; 0 = any). |
| 15 | The target's level compared with `value_1`. `value_2`: 0 equal, 1 equal or higher, 2 equal or lower. |
| 17 | The target player knows spell `value_1` (`value_2` = 0), or does not know it (`value_2` = 1). |
| 18 | The script of the instance answers yes to question `value_1`, a number that this script defines. |
| 19 | The target player could take quest `value_1` now. |
| 20 | The target player has achievement `value_1` ([Achievement](../client/Achievement.md)) (`value_2` = 0), or does not have it (`value_2` = 1). WotLK only. |
| 21 | Achievement `value_1` has been completed by someone on the realm (`value_2` = 0), or by no one (`value_2` = 1). WotLK only. |
| 22 | The target player has neither taken nor turned in quest `value_1`. |
| 23 | As type 2, counting the bank too. |
| 26 | Holiday `value_1` ([Holidays](../client/Holidays.md)) is active. |
| 28 | The target player can learn spell `value_1` now: the player has the skill at the level the spell needs and does not know the spell yet. If `value_2` is an item, the player must not have it in the bags or the bank either. |
| 29 | The target player has skill `value_1` below `value_2`. With `value_2` = 1: the player does not have the skill. |
| 30 | The target player's rank with faction `value_1` is at most `value_2`. |
| 31 | In the current instance, encounter `value_1` or encounter `value_2` (0 = none) is done: numbers of [`instance_encounter`](instance_template.md#instance_encounter). |
| 33 | The last waypoint reached by the source creature compared with `value_1`. `value_2`: 0 it is `value_1`, 1 it is `value_1` or later, 2 it is before `value_1`. |
| 34 | The target player has turned off experience gain (`value_1` = 0), or not (`value_1` = 1). WotLK only. |
| 35 | The target's gender is `value_1`: 0 male, 1 female, 2 none. |
| 36 | `value_1` 0: the target player is dead; 1: all the members of the target player's group are dead; 2: all the players in the instance are dead; 3: the source creature is dead. A player farther than `value_2` yards from the source counts as dead (0 = any distance). |
| 37 | A living creature `value_1` ([`creature_template`](../tables/creature_template.md)) is within `value_2` yards of the target. |
| 38 | The PvP script of zone `value_1` (outdoor PvP or battleground) answers yes to its condition `value_2`. |
| 39 | At least `value_2` creatures `value_1` are spawned on the map. |
| 40 | The world script of the server answers yes to its condition `value_1`, `value_2`. |
| 42 | World state `value_1` compared with `value_3`. `value_2`: 1 equal, 2 not equal, 3 lower, 4 lower or equal, 5 higher, 6 higher or equal (0 = no test, always true). The world state must have a name in [`worldstate_name`](../tables/worldstate_name.md). |
| 43 | The target is in combat (`value_1` = 0), or not (`value_1` = 1). |
| 16, 24, 25, 27, 32, 41 | Not used: the servers refuse these types. |

## Related tables

| Table | What it holds |
|---|---|
| [`quest_template`](quest_template.md) | `required_condition_id`: a requirement to take a quest. |
| [`areatrigger_teleport_version`](areatrigger_teleport.md#areatrigger_teleport_version) | `condition_id`: a requirement to use a teleport. |
| [`npc_spellclick_spell`](npc_spellclick_spell.md) | `condition_id`: a requirement to click a creature. |
| [`loot_item`](../tables/loot_item.md), [`loot_reference_link`](../tables/loot_item.md#loot_reference_link) | `condition_id`: a requirement to see an item in a loot. |
| [`gossip_menu_text`](../tables/gossip_menu.md#gossip_menu_text), [`gossip_menu_option`](../tables/gossip_menu.md#gossip_menu_option) | `condition_id`: which text and which options a dialogue shows. |
| [`vendor_list_item`](../tables/vendor_list.md#vendor_list_item), [`trainer_list_spell`](../tables/trainer_list.md#trainer_list_spell) | `condition_id`: what a vendor sells, what a trainer teaches. |
| [`spell_area`](../tables/spell_area.md) | `condition_id`: when an area aura applies. |
| [`spawn_group_version`](../tables/spawn_group.md#spawn_group_version) | `condition_id`: when a spawn group appears (no player). |
| [`achievement_criteria_requirement`](achievement_reward.md#achievement_criteria_requirement) | Type 25: a condition tested for an achievement (no player). |
| [`worldstate_name`](worldstate_name.md) | The world states that type 42 may test. |
