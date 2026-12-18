# warden_scan

The checks that Warden, the anti-cheat system of the game, makes on the game client of a player: read some memory, look for a module, a piece of code, a driver or a Lua variable, check the hash of a file. The addresses and the code depend on the exact build of the game client, so the checks of each expansion are its own. [`spam_record`](#spam_record), on this page too, holds the spam patterns the server sends to the game client.

- **Key:** `id`, `expansion_mask`.
- **Expansions:** one row per version: see [Tables with versions](../concepts.md#tables-with-versions).
- **Flags:** `flags` holds named bits, listed in [Flags](../FLAGS.md).

| Column | Type | Meaning |
|---|---|---|
| `id` | integer | Identifier of the check. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `scan_type` | integer | Kind of check, which sets the meaning of the next columns: 0 read memory, 1 look for a module, 2 look for code in a memory image, 3 look for code, 4 hash of a file of the game client, 5 read a Lua variable, 6 check a system function, 7 look for a driver. |
| `target_text` | text, optional | Name the check looks at: the module (0, optional; 1; 6), the file (4), the Lua variable (5) or the driver (7). Empty for the other kinds. |
| `data_hex` | text, optional | Data of the check: the code looked for, in hexadecimal (2, 3), the expected value of the Lua variable (5), the name of the function (6), the path of the driver (7). Empty for the other kinds. |
| `address` | integer | Address in the memory of the game client, for the build of the expansion (0, 2, 3, 6). |
| `length` | integer, optional | Number of bytes read or checked (0, 6). Empty for the other kinds. |
| `expected_result` | text, optional | What a clean game client answers: the bytes expected, in hexadecimal (0, 4, 6), or for a search 1 = must be found, 0 = must not be found (1, 2, 3, 5, 7). |
| `flags` | flags | Which game clients get the check (Windows or Mac, build), when it runs (at login, in the world), and whether low-level characters skip it. |
| `comment` | text, optional | Comment, for humans. |

## spam_record

Patterns of spam messages, for the game client: the server sends them, as they are, when a player enters the world. The server does not use them itself.

- **Key:** `id`, `expansion_mask`: one row per version.

| Column | Type | Meaning |
|---|---|---|
| `id` | integer | Identifier of the row. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `record` | text | The pattern, sent to the game client as it is. |
