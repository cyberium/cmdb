# SpellIcon (game client file)

`SpellIcon.dbc` is a file of the game client, not of the database. It lists the icons of spells: the pictures on the action bar, in the spell book and on the auras. The database only stores the number of an icon.

**Used by:** [`spell.spell_icon_id`](../tables/spell.md#identity), [`instance_encounter_version.spell_icon_id`](../tables/instance_template.md#instance_encounter_version). In the WotLK client, the icons of achievements ([Achievement](Achievement.md)) are rows of this file too.

The servers do not read this file: only the game client shows the icons.

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| TextureFilename | The picture, a file of the game client: `Interface\Icons\Spell_Fire_FlameBolt`. |

## The rows

| | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|
| Rows | 1033 | 1712 | 3226 |
| Highest ID | 2035 | 2717 | 4375 |

Each client keeps the icons of the one before, under the same numbers, and adds new ones. The only change is row 1: `Interface\Icons\Temp` in Vanilla and TBC, `Interface\Icons\Trade_Engineering` in WotLK.

Examples, the same in the three clients:

| ID | Picture | Used by the spell |
|---|---|---|
| 185 | `Interface\Icons\Spell_Fire_FlameBolt` | *Fireball* (133) |
| 188 | `Interface\Icons\Spell_Frost_FrostBolt02` | *Frostbolt* (116) |
| 242 | `Interface\Icons\Spell_Holy_FlashHeal` | *Flash Heal* (2061) |

Field names: [WoWDBDefs, SpellIcon](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/SpellIcon.dbd).
