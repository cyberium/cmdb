# ChrClasses (game client file)

`ChrClasses.dbc` is a file of the game client, not of the database. It lists the classes of player characters. The database only stores the number of a class, or a mask of classes.

**Used by:**
- one class: [`player_create_info.unit_class`](../tables/player_create_info.md), [`player_create_action.unit_class`](../tables/player_create_info.md#player_create_action), [`player_create_spell.unit_class`](../tables/player_create_info.md#player_create_spell), [`player_create_item.class`](../tables/player_create_info.md#player_create_item), [`player_levelstats.unit_class`](../tables/player_levelstats.md), [`player_classlevelstats.unit_class`](../tables/player_levelstats.md#player_classlevelstats);
- a mask of classes: [`quest_template.class_mask`](../tables/quest_template.md#who-can-take-it), [`player_create_skill.class_mask`](../tables/player_create_info.md#player_create_skill), [`faction.base_rep_class_mask_1` to `_4`](../tables/faction.md#starting-reputation).

**Masks:** in a mask, class N is the bit 1 << (N − 1). The value of a mask is the sum of the values of its classes (last column below): 1 + 1024 = 1025 is warrior and druid. All the classes: 1503 in Vanilla and TBC, 1535 in WotLK.

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| Name | Name of the class. From TBC on, the file also has a female and a male form, empty in English. |
| DisplayPower | Power of the class: 0 mana, 1 rage, 3 energy, 6 runic power. |
| Filename | Name of the class inside the client (`WARRIOR`, `DEATHKNIGHT`…). |
| SpellClassSet | The family of the class's spells, the number of [`spell.spell_family_name`](../tables/spell.md#kind-of-spell): 4 for the warrior, 15 for the death knight. |
| CinematicSequenceID | Film shown at the first login of a character of this class, instead of the film of its race. *WotLK* |
| Required_expansion | Expansion the account needs: 2 for the death knight. *WotLK* |

## The classes

| ID | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a | Power | Mask value |
|---|---|---|---|---|---|
| 1 | Warrior | Warrior | Warrior | rage | 1 |
| 2 | Paladin | Paladin | Paladin | mana | 2 |
| 3 | Hunter | Hunter | Hunter | mana | 4 |
| 4 | Rogue | Rogue | Rogue | energy | 8 |
| 5 | Priest | Priest | Priest | mana | 16 |
| 6 | — | — | Death Knight | runic power | 32 |
| 7 | Shaman | Shaman | Shaman | mana | 64 |
| 8 | Mage | Mage | Mage | mana | 128 |
| 9 | Warlock | Warlock | Warlock | mana | 256 |
| 11 | Druid | Druid | Druid | mana | 1024 |

There is no class 10.

Field names: [WoWDBDefs, ChrClasses](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/ChrClasses.dbd).
