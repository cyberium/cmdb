# SpellDuration (game client file)

`SpellDuration.dbc` is a file of the game client, not of the database. It lists how long the auras of a spell last. The database only stores the number of a row.

**Used by:** [`spell.duration_index`](../tables/spell.md#casting-time-and-cooldowns). 0 = none.

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| Duration | Duration, in milliseconds. −1 = the aura does not end by itself. The servers read any other negative value as positive. |
| DurationPerLevel | Milliseconds added for each level. The servers do not read it. |
| MaxDuration | Longest duration, in milliseconds. For a player, each combo point adds a fifth of the gap between Duration and MaxDuration. |

## The durations

The file holds milliseconds; this page writes them in ms, s, min, h or days. A cell shows DurationPerLevel and MaxDuration only when they differ from Duration.

| ID | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|
| 1 | 10 s | 10 s | 10 s |
| 2 | 30 s | 300000010 ms, max 30 s | 300000010 ms, max 30 s |
| 3 | 1 min | 1 min | 1 min |
| 4 | 2 min | 2 min | 2 min |
| 5 | 5 min | 5 min | 5 min |
| 6 | 10 min | 10 min | 10 min |
| 7 | 5 s | 5000000 ms, max 5 s | 5000000 ms, max 5 s |
| 8 | 15 s | 15 s | 15 s |
| 9 | 30 s | 30 s | 30 s |
| 10 | 1 min | 60000000 ms, max 1 min | 60000000 ms, max 1 min |
| 11 | 10 s, +200 ms per level, max 15 s | 100000000 ms, +200 ms per level, max 15 s | 100000000 ms, +200 ms per level, max 15 s |
| 12 | 30 s, +200 ms per level, max 40 s | 30000000 ms, +200 ms per level, max 40 s | 30000000 ms, +200 ms per level, max 40 s |
| 13 | 1 min, +200 ms per level, max 80 s | 100 min, +200 ms per level, max 80 s | 100 min, +200 ms per level, max 80 s |
| 14 | 2 min, +10 s per level, max 3 min | 12000000 ms, +10 s per level, max 3 min | 12000000 ms, +10 s per level, max 3 min |
| 15 | 5 min, +10 s per level, max 7 min | 30000000 ms, +10 s per level, max 7 min | 30000000 ms, +10 s per level, max 7 min |
| 16 | 230 s | 230 s | 230 s |
| 17 | 5 s, +100 ms per level, max 7 s | 5000000 ms, +100 ms per level, max 7 s | 5000000 ms, +100 ms per level, max 7 s |
| 18 | 20 s | 20 s | 20 s |
| 19 | 30 s, +500 ms per level, max 40 s | 50 min, +500 ms per level, max 40 s | 50 min, +500 ms per level, max 40 s |
| 20 | 1 min, +1 s per level, max 80 s | 60000000 ms, +1 s per level, max 80 s | 60000000 ms, +1 s per level, max 80 s |
| 21 | −1: no end | −1: no end | −1: no end |
| 22 | 45 s | 45 s | 45 s |
| 23 | 90 s | 90 s | 90 s |
| 24 | 160 s | 160 s | 160 s |
| 25 | 3 min | 3 min | 3 min |
| 26 | 4 min | 4 min | 4 min |
| 27 | 3 s | 3 s | 3 s |
| 28 | 5 s | 5 s | 5 s |
| 29 | 12 s | 12 s | 12 s |
| 30 | 30 min | 30 min | 30 min |
| 31 | 8 s | 8 s | 8 s |
| 32 | 6 s | 6 s | 6 s |
| 35 | 4 s | 4 s | 4 s |
| 36 | 1 s | 1 s | 1 s |
| 37 | 1 ms | 1 ms | 1 ms |
| 38 | 11 s | 11 s | 11 s |
| 39 | 2 s | 2 s | 2 s |
| 40 | 20 min | 20 min | 20 min |
| 41 | 6 min | 6 min | 6 min |
| 42 | 1 h | 1 h | 1 h |
| 62 | 75 s | 75 s | 75 s |
| 63 | 25 s | 25 s | 25 s |
| 64 | 40 s | 40 s | 40 s |
| 65 | 1.5 s | 1.5 s | 1.5 s |
| 66 | 2.5 s | 2.5 s | 2.5 s |
| 85 | 18 s | 18 s | 18 s |
| 86 | 21 s | 21 s | 21 s |
| 105 | 9 s | 9 s | 9 s |
| 106 | 24 s | 24 s | 24 s |
| 125 | 35 s | 35 s | 35 s |
| 145 | 45 min | 45 min | 45 min |
| 165 | 7 s | 7 s | 7 s |
| 185 | 6 s, max 21 s | 6 s, max 21 s | 6 s, max 21 s |
| 186 | 2 s, max 22 s | 2 s, max 22 s | 2 s, max 22 s |
| 187 | 0 ms, max 5 s | 0 ms, max 5 s | 0 ms, max 5 s |
| 205 | 27 s | 27 s | 27 s |
| 225 | 7 days | 7 days | 7 days |
| 245 | 50 s | 50 s | 50 s |
| 265 | 55 s | 55 s | 55 s |
| 285 | 1 s, max 6 s | 1 s, max 6 s | 1 s, max 6 s |
| 305 | 14 s | 14 s | 14 s |
| 325 | 36 s | 36 s | 36 s |
| 326 | 44 s | 44 s | 44 s |
| 327 | 500 ms | 500 ms | 500 ms |
| 328 | 250 ms | 250 ms | 250 ms |
| 347 | 15 min | 15 min | 15 min |
| 367 | 2 h | 2 h | 2 h |
| 387 | 16 s | 16 s | 16 s |
| 407 | 100 ms | 100 ms | 100 ms |
| 427 | −10 min, +1 min per level, max 10 min | −10 min, +1 min per level, max 10 min | −10 min, +1 min per level, max 10 min |
| 447 | 2 s, max 6 s | 2 s, max 6 s | 2 s, max 6 s |
| 467 | 22 s | 22 s | 22 s |
| 468 | 26 s | 26 s | 26 s |
| 487 | 1.7 s | 1.7 s | 1.7 s |
| 507 | 1.1 s | 1.1 s | 1.1 s |
| 508 | 1.1 s | 1.1 s | 1.1 s |
| 527 | 4 h | 4 h | 4 h |
| 547 | 90 min | 90 min | 90 min |
| 548 | 3 h | 3 h | 3 h |
| 549 | 3.8 s | 3.8 s | 3.8 s |
| 550 | — | 2147483647 ms | 2147483647 ms |
| 551 | — | 3.5 s | 3.5 s |
| 552 | 210 s | 210 s | 210 s |
| 553 | 6 s, max 16 s | 6 s, max 16 s | 6 s, max 16 s |
| 554 | — | 155 s | 155 s |
| 555 | — | 4.5 s | 4.5 s |
| 556 | — | 28 s | 28 s |
| 557 | — | 165 s | 165 s |
| 558 | — | 114 s | 114 s |
| 559 | — | 53 s | 53 s |
| 560 | — | 299 s | 299 s |
| 561 | — | 55 min | 55 min |
| 562 | — | 150 s | 150 s |
| 563 | — | 20.5 s | 20.5 s |
| 564 | — | 13 s | 13 s |
| 565 | — | 70 s | 70 s |
| 566 | — | 0 ms | 0 ms |
| 567 | — | 135 s | 135 s |
| 568 | — | 1250 ms | 1250 ms |
| 569 | — | 280 s | 280 s |
| 570 | — | 32 s | 32 s |
| 571 | — | 5.5 s | 5.5 s |
| 572 | — | 100 s | 100 s |
| 573 | — | 9999 ms | 11999900 ms |
| 574 | — | 200 ms | 200 ms |
| 575 | — | 17 s | 17 s |
| 576 | — | 12 h | 12 h |
| 577 | — | — | 160 s |
| 578 | — | — | 14250 ms |
| 579 | — | — | 170 s |
| 580 | — | 18 h | 18 h |
| 581 | — | — | 9 s, max 34 s |
| 582 | — | — | 3.2 s |
| 583 | — | — | 600 ms |
| 584 | — | — | 800 ms |
| 585 | — | — | 0 ms |
| 586 | — | — | 0 ms, max 25 s |
| 587 | — | — | 31 s |
| 588 | — | — | 0 ms, max 30 s |
| 589 | — | — | 6.5 s |
| 590 | — | — | 330 s |
| 591 | — | — | 80 s |
| 592 | — | — | 400 ms |
| 593 | — | — | 300 ms |
| 594 | — | — | 11 min |
| 596 | — | — | 900 ms |
| 597 | — | — | 4.7 s |
| 598 | — | — | 3.6 s |
| 600 | — | — | 42 s |
| 602 | — | — | 8 min |

In TBC and WotLK, rows 2, 7, 10 to 15, 17, 19 and 20 hold a Duration far above their MaxDuration: these are the values of the client files, which the servers read as they are.

Field names: [WoWDBDefs, SpellDuration](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/SpellDuration.dbd).
