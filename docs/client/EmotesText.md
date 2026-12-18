# EmotesText (game client file)

`EmotesText.dbc` is a file of the game client, not of the database. It lists the text emotes, the commands a player types in the chat like `/bow` or `/wave`: the texts shown to the players around, and the animation played with them. The database only stores the number of a text emote.

**Used by:** [`broadcast_text_version.emotes_id`](../tables/broadcast_text.md#not-used-by-the-servers), which the servers do not use.

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| Name | The command, without the slash. |
| EmoteID | Animation played with it: a row of [Emotes](Emotes.md). 0 = none. |
| EmoteText (16 fields) | The texts shown, rows of the client file `EmotesTextData`: one for each case (with a target, without, seen by the target, by the others…). 0 = no text for that case. |

## The rows

| | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|
| Rows | 169 | 183 | 252 |
| With an animation | 81 | 86 | 93 |

Some rows:

| ID | Name | Animation ([Emotes](Emotes.md)) | Expansions |
|---|---|---|---|
| 17 | BOW | 2 `ONESHOT_BOW` | all |
| 21 | CHEER | 4 `ONESHOT_CHEER(DNR)` | all |
| 101 | WAVE | 3 `ONESHOT_WAVE(DNR)` | all |
| 372 | DISAGREE | 274 `ONESHOT_NO(DNR)` | TBC, WotLK |
| 390 | FACEPALM | none | WotLK |

The texts of BOW (17), from `EmotesTextData`: "%s bows before %s.", "%s bows before you.", "You bow before %s.", "%s bows down graciously.", "You bow down graciously.".

Field names: [WoWDBDefs, EmotesText](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/EmotesText.dbd).
