# SpellDispelType (game client file)

`SpellDispelType.dbc` is a file of the game client, not of the database. It lists the dispel types of auras (magic, curse, disease, poison…): the kind of dispel that can remove an aura. The database only stores the number of a row.

**Used by:** [`spell.dispel`](../tables/spell.md#kind-of-spell).

The servers do not read this file: for a type, they use the bit 1 << type, and for 7 (*all*) the bits of magic, curse, disease and poison together (30).

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| Name | Name of the type. |
| Mask | In TBC and WotLK, row 7 holds 30: the bits 1 << type of magic, curse, disease and poison. In Vanilla, this field holds 1 on rows 1 to 4. |
| ImmunityPossible | 1 on rows 1 to 4, and on row 9 in WotLK. *TBC, WotLK* |
| InternalName | Name used inside the client. |

## The types

| ID | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|
| 0 | None | None | None |
| 1 | Magic | Magic | Magic |
| 2 | Curse | Curse | Curse |
| 3 | Disease | Disease | Disease |
| 4 | Poison | Poison | Poison |
| 5 | Stealth | Stealth | Stealth |
| 6 | Invisibility | Invisibility | Invisibility |
| 7 | All(M+C+D+P) | All(M+C+D+P) | All(M+C+D+P) |
| 8 | Special - npc only | Special - npc only | Special - npc only |
| 9 | Frenzy | Frenzy | Enrage |
| 10 | ZG Trinkets | ZG Trinkets | ZG Trinkets |
| 11 | — | — | ZZOLD UNUSED |

Field names: [WoWDBDefs, SpellDispelType](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/SpellDispelType.dbd).
