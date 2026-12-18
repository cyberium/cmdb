# SpellVisual (game client file)

`SpellVisual.dbc` is a file of the game client, not of the database. It lists the visual effects of spells: the glow while casting, the missile in flight, the burst on the target, the effect while an aura lasts. The database only stores the number of a row.

**Used by:** [`spell.spell_visual_1` and `spell.spell_visual_2`](../tables/spell.md#identity). 0 = no visual effect.

The servers do not use this file: only the game client shows the effects.

## What a row holds

The main fields; the file has many more, which grow with each client.

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| PrecastKit, CastKit, ImpactKit, StateKit, ChannelKit | Effects shown while preparing the cast, at the cast, on impact, while the aura lasts, while channeling: rows of the client file `SpellVisualKit`. 0 = none. |
| HasMissile | 1 = the spell flies to its target. |
| MissileModel | Model of the missile: a row of the client file `SpellVisualEffectName`. |
| MissileSound | Sound of the missile in flight. |

## The rows

| | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|
| Rows | 2165 | 4746 | 9406 |
| Highest ID | 7891 | 11460 | 16679 |

Each client keeps the rows of the one before, under the same numbers, and adds new ones; a few rows get other kits or another missile (77 from Vanilla to TBC, 154 from TBC to WotLK, counting the fields above).

Example: *Fireball* (spell 133) uses row 67 in the three clients: kits 30 before the cast, 38 at the cast and 286 on impact, and a missile, model 365 (`Spells\Fireball_Missile_Low.mdx`).

Field names: [WoWDBDefs, SpellVisual](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/SpellVisual.dbd).
