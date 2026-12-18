# faction

The factions a player has a reputation with, as the TBC server reads them: a copy of the game client's file [Faction](../client/Faction.md) of TBC 2.4.3. The Vanilla and WotLK servers read that file from the game client instead. The other tables of this page change how reputation is gained, in every expansion.

Reputation is counted in reputation points from the start of Neutral (0), as the game does: Friendly starts at 3,000, Honored at 9,000, Revered at 21,000, Exalted at 42,000; Unfriendly and below are negative. The ranks are numbered 0 hated, 1 hostile, 2 unfriendly, 3 neutral, 4 friendly, 5 honored, 6 revered, 7 exalted.

- **Key:** `id`, `expansion_mask`.
- **Expansions:** TBC only.

| Column | Type | Meaning |
|---|---|---|
| `id` | integer | Identifier of the faction: the game's number. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `name` | text | Name of the faction, in English. Other languages: [`faction_locale`](../tables/translations.md). |
| `reputation_list_id` | integer | Place of the faction in the reputation list of a player. −1 = players have no reputation with it. |
| `team_id` | integer | Parent faction, which shares reputation with this one: another faction. 0 = none. |
| `spillover_rate_in` | real | Share this faction receives of the reputation passed on by its parent or by the other factions of the same parent. |
| `spillover_rate_out` | real | Share of the reputation gained with this faction that is passed on: to the parent, when the parent has a reputation of its own, else to the other factions of the same parent. 0 = nothing is passed on. |
| `spillover_max_rank_in` | integer | This faction no longer receives shares once the player's rank with it is above this rank. |
| `spillover_rank_unk` | integer | A field of the game client file whose meaning is not known. |

### Starting reputation

A faction has up to four lines of starting reputation. The first line that matches the race and the class of the player gives their starting reputation and flags.

| Column | Type | Meaning |
|---|---|---|
| `base_rep_race_mask_1` to `base_rep_race_mask_4` | integer | Races of the line: bit = race number − 1, a row of [ChrRaces](../client/ChrRaces.md). 0 = all races. |
| `base_rep_class_mask_1` to `base_rep_class_mask_4` | integer | Classes of the line: bit = class number − 1, a row of [ChrClasses](../client/ChrClasses.md). 0 = all classes. |
| `base_rep_value_1` to `base_rep_value_4` | integer | Starting reputation of the line, in reputation points. |
| `reputation_flags_1` to `reputation_flags_4` | integer | Starting state of the line, as the game client's bits: shown in the list, at war, hidden… |

## reputation_reward_rate

Multipliers of the reputation gained with a faction, by source. A faction without a row keeps the normal gains (1).

- **Key:** `faction_id`, `expansion_mask`: one row per version, see [Tables with versions](../concepts.md#tables-with-versions).

| Column | Type | Meaning |
|---|---|---|
| `faction_id` | integer | The faction: a row of [Faction](../client/Faction.md). |
| `expansion_mask` | integer | Expansions this row counts for. |
| `quest_rate` | real | Multiplier of the reputation from quests. 0 or below = no reputation from quests. |
| `creature_rate` | real | Multiplier of the reputation from killing creatures. 0 or below = none. |
| `spell_rate` | real | Multiplier of the reputation from spells. 0 or below = none. |

## reputation_spillover

Other factions that receive a share of the reputation gained or lost with a faction. When a faction has rows here, they replace the sharing given by the game client.

- **Key:** `faction_id`, `slot`, `expansion_mask`: one row per version.

| Column | Type | Meaning |
|---|---|---|
| `faction_id` | integer | The faction with which reputation is gained: a row of [Faction](../client/Faction.md). |
| `slot` | integer | Rank of the target, 1 to 4. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `target_faction_id` | integer | The faction that receives a share: a row of [Faction](../client/Faction.md). |
| `rate` | real | Its share: the gain × this value. |
| `max_rank` | integer | The share is given only while the player's rank with the target is at most this rank. |

## Related tables

| Table | What it holds |
|---|---|
| `faction_locale` | Names of the factions in other languages. |
| [`quest_reward_reputation`](quest_template.md#quest_reward_reputation) | Reputation given by quests. |
| [`creature_onkill_reputation`](../tables/creature_onkill_reputation.md) | Reputation given by killing creatures. |
