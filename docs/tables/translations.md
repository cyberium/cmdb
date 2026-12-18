# Translations

Every text of cmdb is stored in English in its own table. The other languages are in the tables whose name ends in `_locale`: see [Translations](../concepts.md#translations). This page gives the form these tables share, then lists them.

## Common form

| Column | Type | Meaning |
|---|---|---|
| key columns | integer | The translated thing, with the key of the table it translates: for example `creature_id` for a creature, `quest_id` and `slot` for a quest objective. |
| `locale` | text | Language: `koKR`, `frFR`, `deDE`, `zhCN`, `zhTW`, `esES`, `esMX`, `ruRU`, `ptBR`. The servers number them 1 koKR, 2 frFR, 3 deDE, 4 zhCN, 5 zhTW, 6 esES, 7 esMX, 8 ruRU (0 is English); they have no `ptBR`. |
| `expansion_mask` | integer | Expansions where this translation counts: those whose English text is the one it translates. For a thing and a language, an expansion has at most one row: see [Tables with versions](../concepts.md#tables-with-versions). |
| text columns | text | Translation of the column of the same name. |

- In a table with several text columns, an empty column is not translated: the game shows the English text of that column. A table with a single text column has a row only for a translation: its text is always set.
- A translation can exist where the English text is empty: players of that language see the translation.

To read the French texts of the creatures in WotLK (bit 4):

```sql
SELECT * FROM creature_template_locale WHERE locale = 'frFR' AND (expansion_mask & 4) != 0;
```

## The tables

A column marked *TBC*, *TBC, WotLK*, *Vanilla, TBC* or *WotLK* exists only in these expansions, like the English column it translates.

| Table | Key | Text columns | Translates |
|---|---|---|---|
| `achievement_reward_locale` | `achievement_id`, `gender` | `subject`, `text` *WotLK* | [`achievement_reward`](../tables/achievement_reward.md) |
| `areatrigger_teleport_locale` | `areatrigger_teleport_id` | `failed_text` *Vanilla, TBC* | [`areatrigger_teleport_version`](../tables/areatrigger_teleport.md#areatrigger_teleport_version) |
| `broadcast_text_locale` | `broadcast_text_id` | `text_male`, `text_female` | [`broadcast_text_version`](broadcast_text.md#broadcast_text_version) |
| `creature_quest_greeting_locale` | `creature_id` | `text` | [`creature_quest_greeting`](creature_quest_greeting.md#creature_quest_greeting) |
| `creature_template_locale` | `creature_id` | `name`, `subname` | [`creature_template`](creature_template.md) |
| `faction_locale` | `faction_id` | `name` *TBC* | [`faction`](../tables/faction.md) |
| `gameobject_quest_greeting_locale` | `gameobject_id` | `text` | [`gameobject_quest_greeting`](creature_quest_greeting.md#gameobject_quest_greeting) |
| `gameobject_template_locale` | `gameobject_id` | `name`; `opening_text`, `closing_text` *TBC, WotLK* | [`gameobject_template`](../tables/gameobject_template.md) |
| `gossip_menu_option_locale` | `gossip_menu_id`, `option_index` | `option_text`, `box_text` | [`gossip_menu_option`](gossip_menu.md#gossip_menu_option) |
| `instance_encounter_locale` | `instance_encounter_id` | `name` | [`instance_encounter_version`](../tables/instance_template.md#instance_encounter_version) |
| `item_template_locale` | `item_id` | `name`, `description` | [`item_template`](../tables/item_template.md) |
| `page_text_locale` | `page_text_id` | `text` | [`page_text_version`](page_text.md#page_text_version) |
| `point_of_interest_locale` | `point_of_interest_id` | `icon_name` | [`point_of_interest_version`](point_of_interest.md#point_of_interest_version) |
| `quest_req_goal_locale` | `quest_id`, `slot` | `objective_text` | [`quest_req_goal`](../tables/quest_template.md#quest_req_goal) |
| `quest_template_locale` | `quest_id` | `title`, `details`, `objectives`, `offer_reward_text`, `request_items_text`, `end_text`; `completed_text` *WotLK* | [`quest_template`](../tables/quest_template.md) |
| `server_string_locale` | `server_string_id` | `content` | [`server_string_version`](../tables/command.md#server_string_version) |
| `spell_locale` | `spell_id` | `name`, `rank_text` | [`spell`](../tables/spell.md) |
| `trainer_greeting_locale` | `creature_id` | `text` | [`trainer_greeting`](creature_quest_greeting.md#trainer_greeting) |

- `broadcast_text_locale`: `text_female` is used only when the English text has a female form; otherwise a female speaker gets `text_male`.
- `gossip_menu_option_locale`: used only for the lines that take no text from a broadcast text (`option_broadcast_text_id` and `box_broadcast_text_id` both empty). The other lines are translated by `broadcast_text_locale`.
- `achievement_reward_locale`: `gender` is the gender of the reward, as in `achievement_reward`.
- `quest_req_goal_locale`: `slot` is the number of the objective, as in `quest_req_goal`.

`legacy_locale_text` is an archive of translated texts that no `_locale` table holds (texts of things that exist in no expansion, or set aside for another translation of the same English text); no server reads it.
