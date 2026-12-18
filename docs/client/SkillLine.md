# SkillLine (game client file)

`SkillLine.dbc` is a file of the game client, not of the database. It lists the skills of a character: professions (mining, tailoring…), secondary skills (cooking, fishing, riding…), weapon skills, armor proficiencies, languages, and the class skills (talent trees, pet abilities, lockpicking…). The database only stores the number of a skill.

**Used by:**

- [`item_template.required_skill`](../tables/item_template.md#who-can-use-it): skill needed to use an item. 0 = none.
- [`quest_template.required_skill`](../tables/quest_template.md#who-can-take-it): skill needed to take a quest. 0 = none.
- [`trainer_list_spell.required_skill`](../tables/trainer_list.md#trainer_list_spell): skill needed to learn a spell from a trainer. 0 = none.
- [`player_create_skill.skill_id`](../tables/player_create_info.md#player_create_skill): skills of a new character.
- Condition type 7 ([`conditions`](../tables/conditions.md#types)): `value_1` is a skill.

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| CategoryID | Category of the skill, a row of the client file SkillLineCategory: 5 Attributes, 6 Weapon Skills, 7 Class Skills, 8 Armor Proficiencies, 9 Secondary Skills, 10 Languages, 11 Professions, 12 Not Displayed. |
| DisplayName | Name of the skill. |
| Description | Description of the skill. |
| SpellIconID | Icon of the skill: a row of [SpellIcon](SpellIcon.md). |
| AlternateVerb | Another verb for the skill, for some professions (*Emboss* for leatherworking, *Tinker* for engineering). *WotLK* |
| CanLink | 1 for the professions that have recipes. *WotLK* |

## The skills

Grouped by category, the category of the newest client that has the skill. A name followed by a category is in another category in that client.

### 11 Professions

| ID | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|
| 164 | Blacksmithing | Blacksmithing | Blacksmithing |
| 165 | Leatherworking | Leatherworking | Leatherworking |
| 171 | Alchemy | Alchemy | Alchemy |
| 182 | Herbalism | Herbalism | Herbalism |
| 186 | Mining | Mining | Mining |
| 197 | Tailoring | Tailoring | Tailoring |
| 202 | Engineering | Engineering | Engineering |
| 333 | Enchanting | Enchanting | Enchanting |
| 393 | Skinning | Skinning | Skinning |
| 755 | — | Jewelcrafting | Jewelcrafting |
| 773 | — | — | Inscription |

### 9 Secondary Skills

| ID | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|
| 101 | Dwarven Racial | Dwarven Racial | Dwarven Racial |
| 124 | Tauren Racial | Tauren Racial | Tauren Racial |
| 125 | Orc Racial | Orc Racial | Orc Racial |
| 126 | Night Elf Racial | Night Elf Racial | Night Elf Racial |
| 129 | First Aid | First Aid | First Aid |
| 142 | Survival | Survival | Survival |
| 148 | Horse Riding | Horse Riding | Horse Riding |
| 149 | Wolf Riding | Wolf Riding | Wolf Riding |
| 150 | Tiger Riding | Tiger Riding | Tiger Riding |
| 152 | Ram Riding | Ram Riding | Ram Riding |
| 155 | Swimming | Swimming | Swimming |
| 185 | Cooking | Cooking | Cooking |
| 220 | Racial - Undead | Racial - Undead | Racial - Undead |
| 356 | Fishing | Fishing | Fishing |
| 533 | Raptor Riding | Raptor Riding | Raptor Riding |
| 553 | Mechanostrider Piloting | Mechanostrider Piloting | Mechanostrider Piloting |
| 554 | Undead Horsemanship | Undead Horsemanship | Undead Horsemanship |
| 713 | Kodo Riding | Kodo Riding | Kodo Riding |
| 733 | Racial - Troll | Racial - Troll | Racial - Troll |
| 753 | Racial - Gnome | Racial - Gnome | Racial - Gnome |
| 754 | Racial - Human | Racial - Human | Racial - Human |
| 756 | — | Blood Elf Racial | Blood Elf Racial |
| 760 | — | Draenei Racial | Draenei Racial |
| 762 | Riding | Riding | Riding |

### 6 Weapon Skills

| ID | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|
| 43 | Swords | Swords | Swords |
| 44 | Axes | Axes | Axes |
| 45 | Bows | Bows | Bows |
| 46 | Guns | Guns | Guns |
| 54 | Maces | Maces | Maces |
| 55 | Two-Handed Swords | Two-Handed Swords | Two-Handed Swords |
| 95 | Defense | Defense | Defense |
| 118 | Dual Wield | Dual Wield | Dual Wield |
| 136 | Staves | Staves | Staves |
| 160 | Two-Handed Maces | Two-Handed Maces | Two-Handed Maces |
| 162 | Unarmed | Unarmed | Unarmed |
| 172 | Two-Handed Axes | Two-Handed Axes | Two-Handed Axes |
| 173 | Daggers | Daggers | Daggers |
| 176 | Thrown | Thrown | Thrown |
| 226 | Crossbows | Crossbows | Crossbows |
| 228 | Wands | Wands | Wands |
| 229 | Polearms | Polearms | Polearms |
| 473 | Fist Weapons | Fist Weapons | Fist Weapons |

### 8 Armor Proficiencies

| ID | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|
| 293 | Plate Mail | Plate Mail | Plate Mail |
| 413 | Mail | Mail | Mail |
| 414 | Leather | Leather | Leather |
| 415 | Cloth | Cloth | Cloth |
| 433 | Shield | Shield | Shield |

### 10 Languages

| ID | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|
| 98 | Language: Common | Language: Common | Language: Common |
| 109 | Language: Orcish | Language: Orcish | Language: Orcish |
| 111 | Language: Dwarven | Language: Dwarven | Language: Dwarven |
| 113 | Language: Darnassian | Language: Darnassian | Language: Darnassian |
| 115 | Language: Taurahe | Language: Taurahe | Language: Taurahe |
| 137 | Language: Thalassian | Language: Thalassian | Language: Thalassian |
| 138 | Language: Draconic | Language: Draconic | Language: Draconic |
| 139 | Language: Demon Tongue | Language: Demon Tongue | Language: Demon Tongue |
| 140 | Language: Titan | Language: Titan | Language: Titan |
| 141 | Language: Old Tongue | Language: Old Tongue | Language: Old Tongue |
| 313 | Language: Gnomish | Language: Gnomish | Language: Gnomish |
| 315 | Language: Troll | Language: Troll | Language: Troll |
| 673 | Language: Gutterspeak | Language: Gutterspeak | Language: Gutterspeak |
| 759 | — | Language: Draenei | Language: Draenei |

### 7 Class Skills

| ID | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|
| 6 | Frost | Frost | Frost |
| 8 | Fire | Fire | Fire |
| 26 | Arms | Arms | Arms |
| 38 | Combat | Combat | Combat |
| 39 | Subtlety | Subtlety | Subtlety |
| 40 | Poisons | Poisons | — |
| 50 | Beast Mastery | Beast Mastery | Beast Mastery |
| 51 | Survival | Survival | Survival |
| 56 | Holy | Holy | Holy |
| 78 | Shadow Magic | Shadow Magic | Shadow Magic |
| 134 | Feral Combat | Feral Combat | Feral Combat |
| 163 | Marksmanship | Marksmanship | Marksmanship |
| 184 | Retribution | Retribution | Retribution |
| 188 | Pet - Imp | Pet - Imp | Pet - Imp |
| 189 | Pet - Felhunter | Pet - Felhunter | Pet - Felhunter |
| 203 | Pet - Spider | Pet - Spider | Pet - Spider |
| 204 | Pet - Voidwalker | Pet - Voidwalker | Pet - Voidwalker |
| 205 | Pet - Succubus | Pet - Succubus | Pet - Succubus |
| 206 | Pet - Infernal | Pet - Infernal | Pet - Infernal |
| 207 | Pet - Doomguard | Pet - Doomguard | Pet - Doomguard |
| 208 | Pet - Wolf | Pet - Wolf | Pet - Wolf |
| 209 | Pet - Cat | Pet - Cat | Pet - Cat |
| 210 | Pet - Bear | Pet - Bear | Pet - Bear |
| 211 | Pet - Boar | Pet - Boar | Pet - Boar |
| 212 | Pet - Crocilisk | Pet - Crocilisk | Pet - Crocolisk |
| 213 | Pet - Carrion Bird | Pet - Carrion Bird | Pet - Carrion Bird |
| 214 | Pet - Crab | Pet - Crab | Pet - Crab |
| 215 | Pet - Gorilla | Pet - Gorilla | Pet - Gorilla |
| 217 | Pet - Raptor | Pet - Raptor | Pet - Raptor |
| 218 | Pet - Tallstrider | Pet - Tallstrider | Pet - Tallstrider |
| 236 | Pet - Scorpid | Pet - Scorpid | Pet - Scorpid |
| 237 | Arcane | Arcane | Arcane |
| 251 | Pet - Turtle | Pet - Turtle | Pet - Turtle |
| 253 | Assassination | Assassination | Assassination |
| 256 | Fury | Fury | Fury |
| 257 | Protection | Protection | Protection |
| 261 | Beast Training | Beast Training | — |
| 267 | Protection | Protection | Protection |
| 270 | Pet - Generic | Pet - Generic | Pet - Generic Hunter |
| 354 | Demonology | Demonology | Demonology |
| 355 | Affliction | Affliction | Affliction |
| 373 | Enhancement | Enhancement | Enhancement |
| 374 | Restoration | Restoration | Restoration |
| 375 | Elemental Combat | Elemental Combat | Elemental Combat |
| 573 | Restoration | Restoration | Restoration |
| 574 | Balance | Balance | Balance |
| 593 | Destruction | Destruction | Destruction |
| 594 | Holy | Holy | Holy |
| 613 | Discipline | Discipline | Discipline |
| 633 | Lockpicking | Lockpicking | Lockpicking |
| 653 | Pet - Bat | Pet - Bat | Pet - Bat |
| 654 | Pet - Hyena | Pet - Hyena | Pet - Hyena |
| 655 | Pet - Owl | Pet - Owl | Pet - Bird of Prey |
| 656 | Pet - Wind Serpent | Pet - Wind Serpent | Pet - Wind Serpent |
| 761 | — | Pet - Felguard | Pet - Felguard |
| 763 | — | Pet - Dragonhawk | Pet - Dragonhawk |
| 764 | — | Pet - Nether Ray | Pet - Nether Ray |
| 765 | — | Pet - Sporebat | Pet - Sporebat |
| 766 | — | Pet - Warp Stalker | Pet - Warp Stalker |
| 767 | — | Pet - Ravager (category -1) | Pet - Ravager |
| 768 | — | Pet - Serpent | Pet - Serpent |
| 769 | — | Internal | Internal |
| 770 | — | — | Blood |
| 771 | — | — | Frost |
| 772 | — | — | Unholy |
| 775 | — | — | Pet - Moth |
| 776 | — | — | Runeforging |
| 777 | — | — | Mounts |
| 778 | — | — | Companions |
| 780 | — | — | Pet - Exotic Chimaera |
| 781 | — | — | Pet - Exotic Devlisaur |
| 782 | — | — | Pet - Ghoul |
| 783 | — | — | Pet - Exotic Silithid |
| 784 | — | — | Pet - Exotic Worm |
| 785 | — | — | Pet- Wasp |
| 786 | — | — | Pet - Exotic Rhino |
| 787 | — | — | Pet - Exotic Core Hound |

### Other categories

| ID | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|
| 183 | GENERIC (DND) (category 12) | GENERIC (DND) (category 12) | GENERIC (DND) (category 12) |
| 758 | Pet - Event - Remote Control (category -1) | Pet - Event - Remote Control (category -1) | Pet - Event - Remote Control (category -1) |
| 788 | — | — | Pet - Exotic Spirit Beast (category 5) |

In WotLK, CanLink is 1 for First Aid, Blacksmithing, Leatherworking, Alchemy, Cooking, Tailoring, Engineering, Enchanting, Jewelcrafting, Inscription.

Field names: [WoWDBDefs, SkillLine](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/SkillLine.dbd).
