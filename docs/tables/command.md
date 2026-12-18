# command

The chat commands of the server (`.help`, `.tele`…): the account level each one asks for, and its help text. The commands themselves are in the code of the server; a row here changes the level and the help of an existing command. This page also holds the places of the `.tele` command and the messages of the server.

- **Key:** `name`, `expansion_mask`.
- **Expansions:** one row per version, in every table of this page: see [Tables with versions](../concepts.md#tables-with-versions).

| Column | Type | Meaning |
|---|---|---|
| `name` | text | Full name of the command, its words separated by spaces, without the leading dot, for example `npc add`. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `security` | integer | Lowest account level that can use it: 0 player, 1 moderator, 2 game master, 3 administrator, 4 console only. |
| `help` | text, optional | Help text shown by `.help`. Empty = no help. |

## game_tele

The places a game master can go to with `.tele <name>`.

- **Key:** `id`, `expansion_mask`.

| Column | Type | Meaning |
|---|---|---|
| `id` | integer | Identifier of the place. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `name` | text | Name typed after `.tele`. |
| `map_id` | integer | Map: a row of [Map](../client/Map.md). |
| `pos_x`, `pos_y`, `pos_z` | real | Position, in yards. |
| `orientation` | real | Direction faced on arrival, in radians. |

## server_string

The messages of the server: answers of the commands, system messages. The code of the server names each message by its number. `server_string` holds the identifier only; the text is in [`server_string_version`](#server_string_version).

- **Key:** `id`.

| Column | Type | Meaning |
|---|---|---|
| `id` | integer | Number of the message, as the code of the server uses it. |

## server_string_version

- **Key:** `server_string_id`, `expansion_mask`.

| Column | Type | Meaning |
|---|---|---|
| `server_string_id` | integer | The message. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `content` | text | Text of the message, in English, with the markers the server fills in (`%s` for a text, `%u` or `%i` for a number…) and the color codes of the game client (`|cff…|r`). Other languages: [`server_string_locale`](../tables/translations.md). |

## Related tables

| Table | What it holds |
|---|---|
| `server_string_locale` | The messages in other languages. |
