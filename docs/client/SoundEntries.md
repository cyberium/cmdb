# SoundEntries (game client file)

`SoundEntries.dbc` is a file of the game client, not of the database. It lists the sounds of the game: the voices of the creatures, the sounds of the spells, the music… Each row names one or more sound files of the game data. The database only stores the number of a sound.

**Used by:** [`broadcast_text_version.sound_id_1` and `sound_id_2`](../tables/broadcast_text.md#emotes-and-sound). 0 = none. [Emotes](Emotes.md) also point to it.

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| SoundType | Kind of sound. |
| Name | Name of the sound, for humans. |
| File (10 fields) | The sound files: up to ten, in the folder DirectoryBase. |
| DirectoryBase | Folder of the files in the game data. |
| VolumeFloat | Volume: 1.0 = full. |

## The rows

| | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|
| Rows | 4,623 | 8,019 | 12,941 |
| Highest ID | 9,432 | 13,020 | 18,019 |

Almost every sound keeps its number from one expansion to the next: a few rows are renamed or removed. Some rows:

| ID | Expansions | Name | File |
|---|---|---|---|
| 3 | all | Invisibility Impact | `Sound\Spells\Dispel_Low_Base.wav` |
| 8051 | all | A_RagnarosSlay01 | `Sound\Creature\Ragnaros\RagnarosSlay01.wav`: Ragnaros says "DIE, INSECT!" (broadcast text 7626 of the database). |
| 11466 | TBC, WotLK | A_BLCKTMPLE_Illidan_04 | `Sound\Creature\Illidan\BLACK_Illidan_04.wav` |
| 17230 | WotLK | IC_Lich King_Intro01 | `sound\creature\lichking\ic_lich king_intro01.wav`: "You now stand upon the hallowed ground of the Scourge…" (broadcast text 37030 of the database). |

Field names: [WoWDBDefs, SoundEntries](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/SoundEntries.dbd).
