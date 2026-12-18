# SpellCastTimes (game client file)

`SpellCastTimes.dbc` is a file of the game client, not of the database. It lists the casting times of spells: how long a player or a creature casts before the spell goes off. The database only stores the number of a row.

**Used by:** [`spell.casting_time_index`](../tables/spell.md#casting-time-and-cooldowns). A spell whose number has no row casts at once.

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| Base | Casting time, in milliseconds. |
| PerLevel | Change of the time with the level of the caster, in milliseconds. Negative = the cast gets faster. |
| Minimum | The casting time never goes below this, in milliseconds. |

The servers count a time below 0 as 0: the spell goes off at once.

## The casting times

The file holds milliseconds; this page writes them in ms, s or min. A cell shows PerLevel and Minimum only when they change the result.

| ID | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|
| 1 | 0 ms | 0 ms | 0 ms |
| 2 | 250 ms | 250 ms | 250 ms |
| 3 | 500 ms | 500 ms | 500 ms |
| 4 | 1 s | 1 s | 1 s |
| 5 | 2 s | 2 s | 2 s |
| 6 | 5 s | 5 s | 5 s |
| 7 | 10 s | 10 s | 10 s |
| 8 | 20 s | 20 s | 20 s |
| 9 | 30 s | 30 s | 30 s |
| 10 | 1 s, −100 ms per level, at least 500 ms | 1 s, −100 ms per level, at least 500 ms | 1 s, −100 ms per level, at least 500 ms |
| 11 | 2 s, −100 ms per level, at least 1 s | 2 s, −100 ms per level, at least 1 s | 2 s, −100 ms per level, at least 1 s |
| 12 | 5 s, −100 ms per level, at least 2.5 s | 5 s, −100 ms per level, at least 2.5 s | 5 s, −100 ms per level, at least 2.5 s |
| 13 | 30 s, −1 s per level, at least 10 s | 30 s, −1 s per level, at least 10 s | 30 s, −1 s per level, at least 10 s |
| 14 | 3 s | 3 s | 3 s |
| 15 | 4 s | 4 s | 4 s |
| 16 | 1.5 s | 1.5 s | 1.5 s |
| 18 | −1000000 ms | −1000000 ms | −1000000 ms |
| 19 | 2.5 s | 2.5 s | 2.5 s |
| 20 | 2.5 s | 2.5 s | 2.5 s |
| 21 | 2.6 s | 2.6 s | 2.6 s |
| 22 | 3.5 s | 3.5 s | 3.5 s |
| 23 | 1.8 s | 1.8 s | 1.8 s |
| 24 | 2.2 s | 2.2 s | 2.2 s |
| 25 | 2.9 s | 2.9 s | 2.9 s |
| 26 | 3.7 s | 3.7 s | 3.7 s |
| 27 | 4.1 s | 4.1 s | 4.1 s |
| 28 | 3.2 s | 3.2 s | 3.2 s |
| 29 | 4.7 s | 4.7 s | 4.7 s |
| 30 | 4.5 s | 4.5 s | 4.5 s |
| 31 | 2.3 s | 2.3 s | 2.3 s |
| 32 | 7 s | 7 s | 7 s |
| 33 | 5125 ms, −125 ms per level, at least 3 s | 5125 ms, −125 ms per level, at least 3 s | 2 s |
| 34 | 8 s, −175 ms per level, at least 4 s | 8 s, −175 ms per level, at least 4 s | 3 s |
| 35 | 12.5 s, −250 ms per level, at least 5 s | 12.5 s, −250 ms per level, at least 5 s | 12.5 s, −250 ms per level, at least 5 s |
| 36 | 600 ms | 600 ms | 600 ms |
| 37 | 25 s, −400 ms per level, at least 10 s | 25 s, −400 ms per level, at least 8 s | 25 s, −400 ms per level, at least 8 s |
| 38 | 45 s, −500 ms per level, at least 15 s | 45 s, −500 ms per level, at least 15 s | 45 s, −500 ms per level, at least 15 s |
| 39 | 1 min, −500 ms per level, at least 30 s | 50 s, −500 ms per level, at least 25 s | 50 s, −500 ms per level, at least 25 s |
| 50 | 1.3 s | 1.3 s | 1.3 s |
| 70 | 5 min | 5 min | 5 min |
| 90 | 1.7 s | 1.7 s | 1.7 s |
| 91 | 2.8 s | 2.8 s | 2.8 s |
| 110 | 750 ms | 750 ms | 750 ms |
| 130 | 1.6 s | 1.6 s | 1.6 s |
| 150 | 3.8 s | 3.8 s | 3.8 s |
| 151 | 2.7 s | 2.7 s | 2.7 s |
| 152 | 3.1 s | 3.1 s | 3.1 s |
| 153 | 3.4 s | 3.4 s | 3.4 s |
| 170 | 8 s | 8 s | 8 s |
| 171 | 6 s | 6 s | 6 s |
| 190 | 100 ms | 100 ms | 100 ms |
| 191 | 0 ms | 0 ms | 0 ms |
| 192 | — | 15 s | 15 s |
| 193 | — | 12 s | 12 s |
| 194 | — | −1000000 ms, at least 1.5 s | −1000000 ms, at least 1.5 s |
| 195 | — | 1.1 s | 1.1 s |
| 196 | — | 750 ms | 750 ms |
| 197 | — | 850 ms | 850 ms |
| 198 | — | 900 ms | 900 ms |
| 199 | — | 333 ms | 333 ms |
| 200 | — | — | 0 ms |
| 201 | — | — | 19 s |
| 202 | — | — | 1.4 s |
| 203 | — | — | 14 s |
| 204 | — | — | 9 s |
| 205 | — | — | 0 ms |
| 206 | — | — | 1250 ms |
| 207 | — | — | 40 s |
| 208 | — | — | 1 min |
| 209 | — | — | 200 ms |

Rows 1 and 191 are instant, and 200 and 205 in WotLK. Rows 33, 34, 37 and 39 change from one client to the next.

Field names: [WoWDBDefs, SpellCastTimes](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/SpellCastTimes.dbd).
