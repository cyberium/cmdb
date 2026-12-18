# ItemRandomSuffix (game client file)

`ItemRandomSuffix.dbc` is a file of the game client, not of the database. It lists the random suffixes of items (*of the Monkey*, *of the Eagle*…): a suffix adds its name to the item and gives it bonuses that grow with the item's level. The database only stores the number of a suffix, in the groups of random enchantments.

**Exists in:** TBC 2.4.3 and WotLK 3.3.5a. The Vanilla client has no such file: its items only have random properties, listed in [ItemRandomProperties](ItemRandomProperties.md).

**Used by:** [`item_random_enchantment.enchant_id`](../tables/item_template.md#item_random_enchantment), for a group named by `item_template.random_suffix`.

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| Name | The suffix added to the name of the item. |
| InternalName | Internal name of the suffix. |
| Enchantment (3 fields in TBC, 5 in WotLK) | The bonuses: rows of [SpellItemEnchantment](SpellItemEnchantment.md). 0 = none. |
| AllocationPct (as many fields) | Size of each bonus, in hundredths of a percent of the item's points. The servers take the item's points from its level, its quality and its slot (client file RandPropPoints): bonus = points × AllocationPct / 10000. |

## The suffixes

Each cell gives the suffix, then each bonus with its AllocationPct. *same*: the WotLK row is the same as the TBC row.

| ID | TBC 2.4.3 | WotLK 3.3.5a | InternalName (WotLK) |
|---|---|---|---|
| 5 | *of the Monkey*: Agility 6666, Stamina 10000 | same | Monkey |
| 6 | *of the Eagle*: Intellect 6666, Stamina 10000 | same | Eagle |
| 7 | *of the Bear*: Stamina 10000, Strength 6666 | same | Bear |
| 8 | *of the Whale*: Spirit 6666, Stamina 10000 | same | Whale |
| 9 | *of the Owl*: Intellect 6666, Spirit 6666 | same | Owl |
| 10 | *of the Gorilla*: Intellect 6666, Strength 6666 | same | Gorilla |
| 11 | *of the Falcon*: Agility 6666, Intellect 6666 | same | Falcon |
| 12 | *of the Boar*: Spirit 6666, Strength 6666 | same | Boar |
| 13 | *of the Wolf*: Agility 6666, Spirit 6666 | same | Wolf |
| 14 | *of the Tiger*: Agility 6666, Strength 6666 | same | Tiger |
| 15 | *of Spirit*: Spirit 10000 | same | Spirit |
| 16 | *of Stamina*: Stamina 15000 | same | Stamina |
| 17 | *of Strength*: Strength 10000 | same | Strength |
| 18 | *of Agility*: Agility 10000 | same | Agility |
| 19 | *of Intellect*: Intellect 10000 | same | Intellect |
| 20 | *of Power*: Attack Power 20000 | same | Power |
| 21 | *of Arcane Wrath*: Arcane Damage 14300 | *of Spell Power*: Spell Power 11700 | Spell Power : Used to Be Arcane Wrath |
| 22 | *of Fiery Wrath*: Fire Damage 14300 | *of Spell Power*: Spell Power 11700 | Spell Power: Used to Be Fiery Wrath |
| 23 | *of Frozen Wrath*: Frost Damage 14300 | *of Spell Power*: Spell Power 11700 | Spell Power: Used to Be Frozen Wrath |
| 24 | *of Nature's Wrath*: Nature Damage 14300 | *of Spell Power*: Spell Power 11700 | Spell Power (used to be Nature's Wrath) |
| 25 | *of Shadow Wrath*: Shadow Damage 14300 | *of Spell Power*: Spell Power 11700 | Spell Power: Used to Be Shadow Wrath |
| 26 | *of Healing*: Healing 22000 | *of Spell Power*: Spell Power 11700 | Spell Power |
| 27 | *of Defense*: Defense Rating 10000 | same | Defense |
| 28 | *of Regeneration*: Health per 5 sec. 4000 | same | Regeneration |
| 29 | *of Eluding*: Dodge Rating 6666, Agility 6666 | same | Eluding |
| 30 | *of Concentration*: Mana Per 5 sec. 4000 | same | Concentration |
| 31 | *of Arcane Protection*: Stamina 10000, Arcane Resistance 6666 | same | Arcane Protection |
| 32 | *of Fire Protection*: Stamina 10000, Fire Resistance 6666 | same | Fire Protection |
| 33 | *of Frost Protection*: Stamina 10000, Frost Resistance 6666 | same | Frost Protection |
| 34 | *of Nature Protection*: Stamina 10000, Nature Resistance 6666 | same | Nature Protection |
| 35 | *of Shadow Protection*: Stamina 10000, Shadow Resistance 6666 | same | Shadow Protection |
| 36 | *of the Sorcerer*: Stamina 7889, Intellect 5259, Spell Damage and Healing 6153 | *of the Sorcerer*: Stamina 7889, Intellect 5259, Spell Power 6153 | Sorcerer |
| 37 | *of the Physician*: Stamina 7889, Intellect 5259, Healing 11570 | *of the Physician*: Stamina 7889, Intellect 5259, Spell Power 6153 | Physician |
| 38 | *of the Prophet*: Intellect 5259, Spirit 5259, Healing 11570 | *of the Prophet*: Intellect 5259, Spirit 5259, Spell Power 6153 | Prophet |
| 39 | *of the Invoker*: Intellect 5259, Spell Damage and Healing 6153, Spell Critical Strike Rating 5259 | *of the Invoker*: Intellect 5259, Spell Power 6153, Critical Strike Rating 5259 | Invoker |
| 40 | *of the Bandit*: Agility 5259, Stamina 7889, Attack Power 10518 | same | Bandit |
| 41 | *of the Beast*: Strength 5259, Agility 5259, Stamina 7889 | same | Beast |
| 42 | *of the Hierophant*: Stamina 7889, Spirit 5259, Healing 11570 | *of the Hierophant*: Stamina 7889, Spirit 5259, Spell Power 6153 | Hierophant |
| 43 | *of the Soldier*: Strength 5259, Stamina 7889, Critical Strike Rating 5259 | same | Soldier |
| 44 | *of the Elder*: Stamina 7889, Intellect 5259, Mana Per 5 sec. 2104 | same | Elder |
| 45 | *of the Champion*: Strength 5259, Stamina 7889, Defense Rating 5259 | same | Champion |
| 46 | *of the Test*: Intellect 25, Stamina 50, Armor 75 | *of the Test*: Intellect 20, Stamina 20, Armor 20, Agility 5, Spirit 5 | Test |
| 47 | *of Blocking*: Block Rating 6666, Strength 6666 | same | Blocking |
| 48 | *of Paladin Testing*: Strength 3506, Stamina and Intellect 5234, Spell Damage and Healing 4102 | *of Paladin Testing*: Strength 3506, Stamina and Intellect 5234, Spell Power 4102 | Paladin Testing |
| 49 | *of the Grove*: Strength 7266, Agility 4106, Stamina 4790 | same | Grove |
| 50 | *of the Hunt*: Attack Power 14532, Agility 4106, Intellect 3193 | same | Hunt |
| 51 | *of the Mind*: Spell Damage and Healing 8501, Spell Critical Strike Rating 4106, Intellect 3193 | *of the Mind*: Spell Power 8501, Critical Strike Rating 4106, Intellect 3193 | Mind |
| 52 | *of the Crusade*: Spell Damage and Healing 8501, Intellect 4106, Defense Rating 3193 | *of the Crusade*: Spell Power 8501, Intellect 4106, Defense Rating 3193 | Crusade |
| 53 | *of the Vision*: Spell Damage and Healing 8501, Intellect 4106, Stamina 3193 | *of the Vision*: Spell Power 8501, Intellect 4106, Stamina 3193 | Vision |
| 54 | *of the Ancestor*: Strength 7266, Critical Strike Rating 4106, Stamina 4790 | same | Ancestor |
| 55 | *of the Nightmare*: Shadow Damage 8501, Stamina 6159, Intellect 3193 | same | Nightmare |
| 56 | *of the Battle*: Strength 7266, Stamina 6159, Critical Strike Rating 3193 | same | Battle |
| 57 | *of the Shadow*: Attack Power 14532, Agility 4106, Stamina 4790 | same | Shadow |
| 58 | *of the Sun*: Spell Damage and Healing 6153, Stamina 5259, Intellect 5259 | *of the Sun*: Spell Power 6153, Stamina 5259, Intellect 5259 | Sun |
| 59 | *of the Moon*: Intellect 5259, Stamina 5259, Spirit 5259 | same | Moon |
| 60 | *of the Wild*: Attack Power 10518, Stamina 5259, Agility 5259 | same | Wild |
| 61 | *of Healing*: Healing 5000 | *of Spell Power*: Spell Power 2659 | Spell Power (Resistance) |
| 62 | *of Strength*: Strength 5000 | same | Strength (resistance) |
| 63 | *of Agility*: Agility 5000 | same | Agility (resistance) |
| 64 | *of Power*: Attack Power 10000 | same | Power (resistance) |
| 65 | *of Magic*: Spell Damage and Healing 5850 | *of Magic*: Spell Power 5850 | Magic (resistance) |
| 66 | *of the Knight*: Stamina 7889, Defense Rating 5259, Spell Damage and Healing 6153 | *of the Knight*: Stamina 7889, Defense Rating 5259, Spell Power 6153 | Knight |
| 67 | — | *of the Seer*: Stamina 7889, Critical Strike Rating 5259, Spell Power 6153 | Seer |
| 68 | — | *of the Bear*: Strength 6666, Stamina 6666 | Bear (<60) |
| 69 | — | *of the Eagle*: Stamina 6666, Intellect 6666 | Eagle (<60) |
| 70 | — | *of the Ancestor*: Strength 7266, Critical Strike Rating 4106, Stamina 3193 | Ancestor (<60) |
| 71 | — | *of the Bandit*: Agility 5259, Stamina 5259, Attack Power 10518 | Bandit (<60) |
| 72 | — | *of the Battle*: Strength 7266, Stamina 4106, Critical Strike Rating 3193 | Battle (<60) |
| 73 | — | *of the Elder*: Stamina 5259, Intellect 5259, Mana Per 5 sec. 2104 | Elder (<60) |
| 74 | — | *of the Beast*: Strength 5259, Agility 5259, Stamina 5259 | Beast (<60) |
| 75 | — | *of the Champion*: Strength 5259, Stamina 5259, Defense Rating 5259 | Champion (<60) |
| 76 | — | *of the Grove*: Strength 7266, Agility 4106, Stamina 3193 | Grove (<60) |
| 77 | — | *of the Knight*: Stamina 5259, Defense Rating 5259, Spell Power 6153 | Knight (<60) |
| 78 | — | *of the Monkey*: Agility 6666, Stamina 6666 | Monkey (<60) |
| 79 | — | *of the Moon*: Intellect 5259, Stamina 3506, Spirit 5259 | Moon (<60) |
| 80 | — | *of the Wild*: Attack Power 10518, Stamina 3506, Agility 5259 | Wild (<60) |
| 81 | — | *of the Whale*: Stamina 6666, Spirit 6666 | Whale (<60) |
| 82 | — | *of the Vision*: Spell Power 8501, Intellect 4106, Stamina 2129 | Vision (<60) |
| 83 | — | *of the Sun*: Spell Power 6153, Stamina 3506, Intellect 5259 | Sun (<60) |
| 84 | — | *of Stamina*: Stamina 10000 | Stamina (<60) |
| 85 | — | *of the Sorcerer*: Stamina 5259, Intellect 5259, Spell Power 6153 | Sorcerer (<60) |
| 86 | — | *of the Soldier*: Strength 5259, Stamina 5259, Critical Strike Rating 5259 | Soldier (<60) |
| 87 | — | *of the Shadow*: Attack Power 14532, Agility 4106, Stamina 3193 | Shadow (<60) |
| 88 | — | *of the Foreseer*: Intellect 5259, Haste Rating 5259, Spell Power 6153 | Foreseer |
| 89 | — | *of the Thief*: Stamina 7889, Attack Power 10518, Haste Rating 5259 | Thief |
| 90 | — | *of the Necromancer*: Stamina 7889, Hit Rating 5259, Spell Power 6153 | Necromancer |
| 91 | — | *of the Marksman*: Stamina 7889, Agility 5259, Hit Rating 5259 | Marksman |
| 92 | — | *of the Squire*: Stamina 7889, Hit Rating 5259, Strength 5259 | Squire |
| 93 | — | *of Restoration*: Stamina 7889, Spell Power 6153, Mana Per 5 sec. 2103 | Restoration |
| 94 | — | (no name): Agility 9000 | Agility (Darkmoon Card) |
| 95 | — | (no name): Strength 9000 | Strength (Darkmoon Card) |
| 96 | — | (no name): Stamina 13500 | Stamina (Darkmoon Card) |
| 97 | — | (no name): Intellect 9000 | Intellect (Darkmoon Card) |
| 98 | — | (no name): Spirit 9000 | Spirit (Darkmoon Card) |
| 99 | — | *of Speed*: Haste Rating 10000 | Haste |

Differences: in WotLK, spell damage and healing become spell power (rows 21 to 26, 36 to 39, 42, 48, 51 to 53, 58, 61, 65, 66; the bonus of a few of them changes too), and the test row 46 changes. WotLK adds 67 to 99: new suffixes, and older suffixes with other shares (internal names ending with *(<60)*).

Field names: [WoWDBDefs, ItemRandomSuffix](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/ItemRandomSuffix.dbd).
