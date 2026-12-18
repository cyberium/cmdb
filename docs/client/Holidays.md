# Holidays (game client file)

`Holidays.dbc` is a file of the game client, not of the database. It lists the holidays of the game (the Feast of Winter Veil, Hallow's End, the Darkmoon Faire, the weekends of battleground bonus honor…) as the in-game calendar shows them. The database only stores the number of a holiday.

**Exists in:** WotLK 3.3.5a only. The Vanilla and TBC clients have no such file: their servers use the same numbers, for the holidays they know (last column below).

**Used by:**

- [`game_event_version.holiday_id`](../tables/game_event.md#game_event_version): the holiday a game event is.
- [`item_template.holiday_id`](../tables/item_template.md#who-can-use-it): the holiday outside of which an item cannot be used. *WotLK*
- Condition type 26 ([`conditions`](../tables/conditions.md#types)) and requirement type 16 ([`achievement_criteria_requirement`](../tables/achievement_reward.md#achievement_criteria_requirement)): `value_1` is a holiday.

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| HolidayNameID, HolidayDescriptionID | Name and description of the holiday, in the client files HolidayNames and HolidayDescriptions. |
| Duration (10 fields) | Length of each stage of the holiday, in hours. |
| Date (26 fields) | Start dates shown in the calendar, packed: the year after 2000, the month and the day in bits. For the Darkmoon Faire, Children's Week, the Harvest Festival, Pilgrim's Bounty, the Lunar Festival, Noblegarden and Love is in the Air (423), the WotLK server replaces them with the dates of the game event that names the holiday. |
| Looping | 1 for the holidays that come back in a loop (the battleground weekends). The calendar only lists the others. |
| Priority, CalendarFilterType, TextureFileName | How the calendar shows the holiday. |

## The holidays

| ID | Name | Duration (hours) | Looping | Vanilla, TBC servers |
|---|---|---|---|---|
| 62 | Fireworks Spectacular | 18 | — | both |
| 141 | Feast of Winter Veil | 432 | — | both |
| 181 | Noblegarden | 168 | — | both |
| 201 | Children's Week | 168 | — | both |
| 283 | Call to Arms: Alterac Valley | 96 + 912 | yes | both |
| 284 | Call to Arms: Warsong Gulch | 96 + 912 | yes | both |
| 285 | Call to Arms: Arathi Basin | 96 + 912 | yes | both |
| 301 | Stranglethorn Fishing Extravaganza | 2 | — | both |
| 321 | Harvest Festival | 168 | — | both |
| 324 | Hallow's End | 335 | — | both |
| 327 | Lunar Festival | 504 | — | both |
| 335 | Love is in the Air | 120 | — | both |
| 341 | Midsummer Fire Festival | 336 | — | both |
| 353 | Call to Arms: Eye of the Storm | 96 + 912 | yes | TBC |
| 372 | Brewfest | 168 + 384 | — | both |
| 374 | Darkmoon Faire | 48 + 168 | — | both |
| 375 | Darkmoon Faire | 48 + 168 | — | both |
| 376 | Darkmoon Faire | 48 + 168 | — | both |
| 398 | Pirates' Day | 24 | — | TBC |
| 400 | Call to Arms: Strand of the Ancients | 96 + 912 | yes | — |
| 404 | Pilgrim's Bounty | 167 | — | — |
| 406 | Wrath of the Lich King Launch | 0 | — | — |
| 409 | Day of the Dead | 47 | — | — |
| 420 | Call to Arms: Isle of Conquest | 96 + 912 | yes | — |
| 423 | Love is in the Air | 336 | — | — |
| 424 | Kalu'ak Fishing Derby | 1 | — | — |

The last column lists the numbers named in the code of the Vanilla and TBC servers. They give *Love is in the Air* the number 335; the WotLK client has both 335 and 423 under that name, and the WotLK server uses 423.

Field names: [WoWDBDefs, Holidays](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/Holidays.dbd).
