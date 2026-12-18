# creature_quest_greeting

Greetings: the text at the top of the list of quests of a quest giver, creature or game object, and at the top of the list of spells of a trainer.

- **Key:** the quest giver or the trainer, and `expansion_mask`.
- **Expansions:** each row counts for the expansions of its `expansion_mask`: see [Tables with versions](../concepts.md#tables-with-versions).
- **Translations:** [`creature_quest_greeting_locale`](../tables/translations.md), [`gameobject_quest_greeting_locale`](../tables/translations.md), [`trainer_greeting_locale`](../tables/translations.md): see [Translations](translations.md).

## creature_quest_greeting

Greeting of a creature that gives quests. It is shown when the creature offers more than one quest, or always if the server is set so.

| Column | Type | Meaning |
|---|---|---|
| `creature_id` | integer | The quest giver: a row of [`creature_template`](creature_template.md). |
| `expansion_mask` | integer | Expansions of this version. |
| `text` | text | Greeting, in English. |
| `emote_id` | integer | Animation the quest giver plays: a row of [Emotes](../client/Emotes.md). 0 = none. |
| `emote_delay_ms` | integer | Delay before the animation, in milliseconds. |

## gameobject_quest_greeting

Greeting of a game object that gives quests, shown the same way.

| Column | Type | Meaning |
|---|---|---|
| `gameobject_id` | integer | The quest giver: a row of [`gameobject_template`](../tables/gameobject_template.md). |
| `expansion_mask` | integer | Expansions of this version. |
| `text` | text | Greeting, in English. |
| `emote_id` | integer | Animation: a row of [Emotes](../client/Emotes.md). 0 = none. |
| `emote_delay_ms` | integer | Delay before the animation, in milliseconds. |

## trainer_greeting

Text at the top of the list of spells of a trainer. A trainer without a row shows a default greeting of the server.

| Column | Type | Meaning |
|---|---|---|
| `creature_id` | integer | The trainer: a row of [`creature_template`](creature_template.md). |
| `expansion_mask` | integer | Expansions of this version. |
| `text` | text | Greeting, in English. |

## Related tables

| Table | What it holds |
|---|---|
| [`creature_quest`](../tables/quest_template.md#creature_quest), [`gameobject_quest`](../tables/quest_template.md#gameobject_quest) | The quests each one gives and takes back. |
| [`creature_trainer_list`](../tables/trainer_list.md#creature_trainer_list) | What a trainer teaches. |
| [`gossip_menu`](gossip_menu.md) | Dialogue menus. |
