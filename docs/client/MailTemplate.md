# MailTemplate (game client file)

`MailTemplate.dbc` is a file of the game client, not of the database. It lists ready-made letters that the game sends to players: thanks from a quest giver, holiday greetings, the letters of riding trainers… The database only stores the number of a letter.

**Used by:**

- [`quest_template.reward_mail_template_id`](../tables/quest_template.md#rewards): letter sent after a quest is turned in. 0 = none.
- [`mail_level_reward.mail_template_id`](../tables/player_levelstats.md#mail_level_reward): letter sent when a player reaches a level.
- [`game_event_mail.mail_template_id`](../tables/game_event.md#game_event_mail): letter sent by a game event.
- [`loot_item`](../tables/loot_item.md#kinds-of-loot), loot type `mail`: the items attached to the letter, under its number.

**Rows:** Vanilla 1.12.1: 96, TBC 2.4.3: 148, WotLK 3.3.5a: 207.

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| Subject | Subject of the letter. *TBC, WotLK* |
| Body | Text of the letter. `$N` (or `$n`) is the player's name, `$B` a new line, `$gSir:Lady;` a choice by the player's gender. |

The servers send the number of the letter; the game client shows its subject and text. The Vanilla file has the text only.

## Some letters

The text is cut after its first words.

| ID | Subject | Text | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|---|---|
| 102 | — | Ho Ho Hello, $N! I hope you have a fantastic Feast of… | yes | yes | yes |
| 171 | The Argent Dawn needs your help! | $N With all haste, please open and heed the attached letter. The… | yes | yes | yes |
| 178 | A Gift For You | Thanks for playing World of Warcraft! | yes | yes | yes |
| 224 | Learn to Ride in Elwynn Forest | Good $gSir:Lady; $n, I hope this letter finds you well. I am… | — | yes | yes |
| 235 | A Swift Zhevra | TO: $n FROM: Nesingwary Exotic Mount Supply Co. LLC CONTENTS OF CRATE:… | — | yes | yes |
| 262 | Congratulations! | On behalf of the Steamwheedle Fighting Circuit, we congratulate you for your… | — | — | yes |

Rows keep their number and mostly their text from one client to the next; each client adds rows. Some rows are not real letters (83 *this is a test*).

Field names: [WoWDBDefs, MailTemplate](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/MailTemplate.dbd).
