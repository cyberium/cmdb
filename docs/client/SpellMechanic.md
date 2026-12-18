# SpellMechanic (game client file)

`SpellMechanic.dbc` is a file of the game client, not of the database. It lists the mechanics of spells: the kind of control or harm (stun, fear, root, silence…), which immunities and resistances look at. The database only stores the number of a mechanic.

**Used by:** [`spell.mechanic`](../tables/spell.md#kind-of-spell) and [`spell_effect.mechanic`](../tables/spell.md#kind-and-targets). 0 = none.

The servers do not read this file: they know the mechanics by their numbers.

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| StateName | Name of the mechanic, as the game client shows it. |

## The mechanics

| ID | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|
| 1 | charmed | charmed | charmed |
| 2 | disoriented | disoriented | disoriented |
| 3 | disarmed | disarmed | disarmed |
| 4 | distracted | distracted | distracted |
| 5 | fleeing | fleeing | fleeing |
| 6 | clumsy | clumsy | gripped |
| 7 | rooted | rooted | rooted |
| 8 | pacified | pacified | slowed |
| 9 | silenced | silenced | silenced |
| 10 | asleep | asleep | asleep |
| 11 | ensnared | ensnared | snared |
| 12 | stunned | stunned | stunned |
| 13 | frozen | frozen | frozen |
| 14 | incapacitated | incapacitated | incapacitated |
| 15 | bleeding | bleeding | bleeding |
| 16 | healing | healing | healing |
| 17 | polymorphed | polymorphed | polymorphed |
| 18 | banished | banished | banished |
| 19 | shielded | shielded | shielded |
| 20 | shackled | shackled | shackled |
| 21 | mounted | mounted | mounted |
| 22 | seduced | seduced | infected |
| 23 | turned | turned | turned |
| 24 | horrified | horrified | horrified |
| 25 | invulnerable | invulnerable | invulnerable |
| 26 | interrupted | interrupted | interrupted |
| 27 | dazed | dazed | dazed |
| 28 | — | discovery | discovery |
| 29 | — | invulnerable | invulnerable |
| 30 | — | sapped | sapped |
| 31 | — | — | enraged |

WotLK renames four mechanics: 6 *clumsy* becomes *gripped*, 8 *pacified* becomes *slowed*, 11 *ensnared* becomes *snared*, 22 *seduced* becomes *infected*.

Field names: [WoWDBDefs, SpellMechanic](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/SpellMechanic.dbd).
