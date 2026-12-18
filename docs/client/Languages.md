# Languages (game client file)

`Languages.dbc` is a file of the game client, not of the database. It lists the languages a text can be said or written in: a player who does not know the language sees it scrambled. The servers do not read this file: they hold the same numbers in their code. The database only stores the number of a language.

**Used by:** [`broadcast_text_version.language_id`](../tables/broadcast_text.md#text), [`item_template.language_id`](../tables/item_template.md#use). 0 = universal, understood by everyone: it is in no file.

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| Name | Name of the language. |

## The languages

| ID | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|
| 1 | Orcish | Orcish | Orcish |
| 2 | Darnassian | Darnassian | Darnassian |
| 3 | Taurahe | Taurahe | Taurahe |
| 6 | Dwarvish | Dwarvish | Dwarvish |
| 7 | Common | Common | Common |
| 8 | Demonic | Demonic | Demonic |
| 9 | Titan | Titan | Titan |
| 10 | Thalassian | Thalassian | Thalassian |
| 11 | Draconic | Draconic | Draconic |
| 12 | Kalimag | Kalimag | Kalimag |
| 13 | Gnomish | Gnomish | Gnomish |
| 14 | Troll | Troll | Troll |
| 33 | Gutterspeak | Gutterspeak | Gutterspeak |
| 35 | — | Draenei | Draenei |
| 36 | — | Zombie | Zombie |
| 37 | — | Gnomish Binary | Gnomish Binary |
| 38 | — | Goblin Binary | Goblin Binary |

Field names: [WoWDBDefs, Languages](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/Languages.dbd).
