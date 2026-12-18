# CharTitles (game client file)

`CharTitles.dbc` is a file of the game client, not of the database. It lists the titles a player can show with their name: PvP ranks, arena seasons, raid and achievement titles. The database only stores the number of a title.

**Used by:** [`quest_template.char_title_id`](../tables/quest_template.md#rewards), [`achievement_reward.title_alliance_id` and `title_horde_id`](../tables/achievement_reward.md), and type 21 of [`achievement_criteria_requirement`](../tables/achievement_reward.md#achievement_criteria_requirement).

**Expansions:** TBC and WotLK. The Vanilla client has no such file and no titles. The 40 rows of TBC are the same in WotLK.

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| Name | The title. `%s` stands for the name of the player. |
| Name1 | A second form of the title: the same text in English. |
| Mask_ID | The title's bit among the titles of a player. The servers keep and send the titles of a player by this number, not by ID. |

## The titles

| ID | Title | In TBC | Mask_ID |
|---|---|---|---|
| 1 | Private %s | yes | 1 |
| 2 | Corporal %s | yes | 2 |
| 3 | Sergeant %s | yes | 3 |
| 4 | Master Sergeant %s | yes | 4 |
| 5 | Sergeant Major %s | yes | 5 |
| 6 | Knight %s | yes | 6 |
| 7 | Knight-Lieutenant %s | yes | 7 |
| 8 | Knight-Captain %s | yes | 8 |
| 9 | Knight-Champion %s | yes | 9 |
| 10 | Lieutenant Commander %s | yes | 10 |
| 11 | Commander %s | yes | 11 |
| 12 | Marshal %s | yes | 12 |
| 13 | Field Marshal %s | yes | 13 |
| 14 | Grand Marshal %s | yes | 14 |
| 15 | Scout %s | yes | 15 |
| 16 | Grunt %s | yes | 16 |
| 17 | Sergeant %s | yes | 17 |
| 18 | Senior Sergeant %s | yes | 18 |
| 19 | First Sergeant %s | yes | 19 |
| 20 | Stone Guard %s | yes | 20 |
| 21 | Blood Guard %s | yes | 21 |
| 22 | Legionnaire %s | yes | 22 |
| 23 | Centurion %s | yes | 23 |
| 24 | Champion %s | yes | 24 |
| 25 | Lieutenant General %s | yes | 25 |
| 26 | General %s | yes | 26 |
| 27 | Warlord %s | yes | 27 |
| 28 | High Warlord %s | yes | 28 |
| 42 | Gladiator %s | yes | 29 |
| 43 | Duelist %s | yes | 30 |
| 44 | Rival %s | yes | 31 |
| 45 | Challenger %s | yes | 32 |
| 46 | Scarab Lord %s | yes | 33 |
| 47 | Conqueror %s | yes | 34 |
| 48 | Justicar %s | yes | 35 |
| 53 | %s, Champion of the Naaru | yes | 36 |
| 62 | Merciless Gladiator %s | yes | 37 |
| 63 | %s of the Shattered Sun | yes | 38 |
| 64 | %s, Hand of A'dal | yes | 39 |
| 71 | Vengeful Gladiator %s | yes | 40 |
| 72 | Battlemaster %s | — | 41 |
| 74 | Elder %s | — | 43 |
| 75 | Flame Warden %s | — | 44 |
| 76 | Flame Keeper %s | — | 45 |
| 77 | %s the Exalted | — | 46 |
| 78 | %s the Explorer | — | 47 |
| 79 | %s the Diplomat | — | 48 |
| 80 | Brutal Gladiator %s | — | 49 |
| 81 | %s the Seeker | — | 42 |
| 82 | Arena Master %s | — | 50 |
| 83 | Salty %s | — | 51 |
| 84 | Chef %s | — | 52 |
| 85 | %s the Supreme | — | 53 |
| 86 | %s of the Ten Storms | — | 54 |
| 87 | %s of the Emerald Dream | — | 55 |
| 89 | Prophet %s | — | 57 |
| 90 | %s the Malefic | — | 58 |
| 91 | Stalker %s | — | 59 |
| 92 | %s of the Ebon Blade | — | 60 |
| 93 | Archmage %s | — | 61 |
| 94 | Warbringer %s | — | 62 |
| 95 | Assassin %s | — | 63 |
| 96 | Grand Master Alchemist %s | — | 64 |
| 97 | Grand Master Blacksmith %s | — | 65 |
| 98 | Iron Chef %s | — | 66 |
| 99 | Grand Master Enchanter %s | — | 67 |
| 100 | Grand Master Engineer %s | — | 68 |
| 101 | Doctor %s | — | 69 |
| 102 | Grand Master Angler %s | — | 70 |
| 103 | Grand Master Herbalist %s | — | 71 |
| 104 | Grand Master Scribe %s | — | 72 |
| 105 | Grand Master Jewelcrafter %s | — | 73 |
| 106 | Grand Master Leatherworker %s | — | 74 |
| 107 | Grand Master Miner %s | — | 75 |
| 108 | Grand Master Skinner %s | — | 76 |
| 109 | Grand Master Tailor %s | — | 77 |
| 110 | %s of Quel'Thalas | — | 78 |
| 111 | %s of Argus | — | 79 |
| 112 | %s of Khaz Modan | — | 80 |
| 113 | %s of Gnomeregan | — | 81 |
| 114 | %s the Lion Hearted | — | 82 |
| 115 | %s, Champion of Elune | — | 83 |
| 116 | %s, Hero of Orgrimmar | — | 84 |
| 117 | Plainsrunner %s | — | 85 |
| 118 | %s of the Darkspear | — | 86 |
| 119 | %s the Forsaken | — | 87 |
| 120 | %s the Magic Seeker | — | 88 |
| 121 | Twilight Vanquisher %s | — | 89 |
| 122 | %s, Conqueror of Naxxramas | — | 90 |
| 123 | %s, Hero of Northrend | — | 91 |
| 124 | %s the Hallowed | — | 92 |
| 125 | Loremaster %s | — | 93 |
| 126 | %s of the Alliance | — | 94 |
| 127 | %s of the Horde | — | 95 |
| 128 | %s the Flawless Victor | — | 96 |
| 129 | %s, Champion of the Frozen Wastes | — | 97 |
| 130 | Ambassador %s | — | 98 |
| 131 | %s the Argent Champion | — | 99 |
| 132 | %s, Guardian of Cenarius | — | 100 |
| 133 | Brewmaster %s | — | 101 |
| 134 | Merrymaker %s | — | 102 |
| 135 | %s the Love Fool | — | 103 |
| 137 | Matron %s | — | 104 |
| 138 | Patron %s | — | 105 |
| 139 | Obsidian Slayer %s | — | 106 |
| 140 | %s of the Nightfall | — | 107 |
| 141 | %s the Immortal | — | 108 |
| 142 | %s the Undying | — | 109 |
| 143 | %s Jenkins | — | 110 |
| 144 | Bloodsail Admiral %s | — | 111 |
| 145 | %s the Insane | — | 112 |
| 146 | %s of the Exodar | — | 113 |
| 147 | %s of Darnassus | — | 114 |
| 148 | %s of Ironforge | — | 115 |
| 149 | %s of Stormwind | — | 116 |
| 150 | %s of Orgrimmar | — | 117 |
| 151 | %s of Sen'jin | — | 118 |
| 152 | %s of Silvermoon | — | 119 |
| 153 | %s of Thunder Bluff | — | 120 |
| 154 | %s of the Undercity | — | 121 |
| 155 | %s the Noble | — | 122 |
| 156 | Crusader %s | — | 123 |
| 157 | Deadly Gladiator %s | — | 56 |
| 158 | %s, Death's Demise | — | 124 |
| 159 | %s the Celestial Defender | — | 125 |
| 160 | %s, Conqueror of Ulduar | — | 126 |
| 161 | %s, Champion of Ulduar | — | 127 |
| 163 | Vanquisher %s | — | 128 |
| 164 | Starcaller %s | — | 129 |
| 165 | %s the Astral Walker | — | 130 |
| 166 | %s, Herald of the Titans | — | 131 |
| 167 | Furious Gladiator %s | — | 132 |
| 168 | %s the Pilgrim | — | 133 |
| 169 | Relentless Gladiator %s | — | 134 |
| 170 | Grand Crusader %s | — | 135 |
| 171 | %s the Argent Defender | — | 136 |
| 172 | %s the Patient | — | 137 |
| 173 | %s the Light of Dawn | — | 138 |
| 174 | %s, Bane of the Fallen King | — | 139 |
| 175 | %s the Kingslayer | — | 140 |
| 176 | %s of the Ashen Verdict | — | 141 |
| 177 | Wrathful Gladiator %s | — | 142 |

The numbers have gaps (29 to 41, 49 to 52…), and Mask_ID does not follow ID: title 42 (*Gladiator*) is bit 29.

Field names: [WoWDBDefs, CharTitles](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/CharTitles.dbd).
