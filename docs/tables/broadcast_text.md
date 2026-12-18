# broadcast_text

Texts said by creatures or shown in their dialogue windows, each with a male and a female form, a language, emotes and a sound. Menu texts ([`npc_text`](npc_text.md)) and menu lines ([`gossip_menu_option`](gossip_menu.md#gossip_menu_option)) use them.

- **Key:** `id`. One row per text in `broadcast_text`; its content, per expansion, is in [`broadcast_text_version`](#broadcast_text_version).
- **Expansions:** each version counts for the expansions of its `expansion_mask`: see [Tables with versions](../concepts.md#tables-with-versions).
- **Translations:** [`broadcast_text_locale`](../tables/translations.md): see [Translations](translations.md).
- **Flags:** a *flags* column holds named bits, listed in [Flags](../FLAGS.md).

## broadcast_text

| Column | Type | Meaning |
|---|---|---|
| `id` | integer | Number of the text: the game's number, or from 1,000,000 for a text the game gives no number: see [Identifiers](../concepts.md#identifiers). |

## broadcast_text_version

### Text

| Column | Type | Meaning |
|---|---|---|
| `broadcast_text_id` | integer | The text. |
| `expansion_mask` | integer | Expansions of this version. |
| `text_male` | text, optional | Text said by a male speaker, in English. Also used when `text_female` is empty. |
| `text_female` | text, optional | Text said by a female speaker, in English. Empty = `text_male` is used. |
| `chat_type` | integer | How it is said: 0 say, 1 yell, 2 emote, 3 boss emote, 4 whisper, 5 boss whisper, 6 yell to the whole zone, 7 emote to the whole zone, 8 party. |
| `language_id` | integer | Language it is said in: a row of [Languages](../client/Languages.md). 0 = universal, understood by everyone. |

### Emotes and sound

| Column | Type | Meaning |
|---|---|---|
| `emote_id_1`, `emote_id_2`, `emote_id_3` | integer | Animations the speaker plays, in this order: rows of [Emotes](../client/Emotes.md). 0 = none. |
| `emote_delay_1`, `emote_delay_2`, `emote_delay_3` | integer | Delay before each animation, in milliseconds. |
| `sound_id_1` | integer | Sound played with the text: a row of [SoundEntries](../client/SoundEntries.md). 0 = none. |
| `sound_id_2` | integer | Second sound of the game's data: a row of [SoundEntries](../client/SoundEntries.md). 0 = none. The servers do not use it. |

### Not used by the servers

These columns come with the game's data of the text; no server of the three expansions reads them.

| Column | Type | Meaning |
|---|---|---|
| `player_condition_id` | integer | A player condition of later game clients. It is not a row of [`conditions`](../tables/conditions.md). |
| `emotes_id` | integer | Text emote: a row of [EmotesText](../client/EmotesText.md). |
| `flags` | flags | Flags of the text in the game's data. |

## Related tables

| Table | What it holds |
|---|---|
| [`npc_text`](npc_text.md) | Menu texts, whose options are broadcast texts. |
| [`gossip_menu`](gossip_menu.md) | Menus, whose lines can take their text from a broadcast text. |
| `broadcast_text_locale` | The texts in other languages: see [Translations](translations.md). |
