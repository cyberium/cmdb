# Documentation

Start with [Concepts](concepts.md): how the three expansions share one database, the override tables, flags, translations, identifiers and units. Every page below relies on it.

- [Keeping a server up to date](updating.md): versions, channels, diffs.
- [Flags](FLAGS.md): the bits of every flags column.
- [Updates](../updates/README.md): how to change the database with a pull request.

## Creatures

| Page | What it holds |
|---|---|
| [creature_template](tables/creature_template.md) | One row per kind of creature: name, level, faction, look, combat values, roles. |
| [creature_model](tables/creature_model.md) | The 3D models of each creature, and what the servers need to know about each model. |
| [creature_equipment](tables/creature_equipment.md) | The weapons a creature holds. |
| [creature_classlevelstats](tables/creature_classlevelstats.md) | Base statistics of creatures for each class and level. |
| [creature_difficulty](tables/creature_difficulty.md) | The creature used instead in a heroic dungeon or a larger raid. |
| [creature_resistance](tables/creature_resistance.md) | Magic resistances. |
| [creature_immunity](tables/creature_immunity.md) | Sets of immunities. |
| [creature_template_aura](tables/creature_template_aura.md) | Auras a creature has when it appears. |
| [creature_onkill_reputation](tables/creature_onkill_reputation.md) | Reputation earned by killing a creature. |
| [creature_quest_item](tables/creature_quest_item.md) | Quest items a creature can drop. |
| [creature_action_spell](tables/creature_action_spell.md) | The action bar of a controlled creature, and the spells a pet casts by itself. |
| [npc_spellclick_spell](tables/npc_spellclick_spell.md) | Spells cast when a player clicks a creature; vehicles. |

## Placed in the world

| Page | What it holds |
|---|---|
| [creature](tables/creature.md) | Each creature placed in the world. |
| [gameobject](tables/gameobject.md) | Each game object placed in the world. |
| [creature_spawn_template](tables/creature_spawn_template.md) | Values that replace those of the template for some placed creatures. |
| [spawn_group](tables/spawn_group.md) | Groups of creatures and game objects handled together. |

## Game objects

| Page | What it holds |
|---|---|
| [gameobject_template](tables/gameobject_template.md) | One row per kind of game object: doors, chests, herbs, traps, chairs… |

## Items, loot, vendors, trainers

| Page | What it holds |
|---|---|
| [item_template](tables/item_template.md) | One row per kind of item, with its statistics, damage, spells and sockets. |
| [loot_item](tables/loot_item.md) | What a player finds when looting, and the shared loot lists. |
| [vendor_list](tables/vendor_list.md) | What vendors sell. |
| [trainer_list](tables/trainer_list.md) | What trainers teach. |
| [skill_discovery](tables/skill_discovery.md) | Recipes discovered while crafting, extra items, fishing levels. |

## Spells

| Page | What it holds |
|---|---|
| [spell](tables/spell.md) | One row per spell, with its effects and reagents. |
| [spell_proc](tables/spell_proc.md) | What sets off an aura that triggers. |
| [spell_chain](tables/spell_chain.md) | The ranks of spells, and spells learnt together. |
| [spell_group](tables/spell_group.md) | Spells whose auras do not stack. |
| [spell_area](tables/spell_area.md) | Spells tied to a place. |
| [spell_implicit_target](tables/spell_implicit_target.md) | What a spell can target; fixed target positions; pet auras. |

## Quests

| Page | What it holds |
|---|---|
| [quest_template](tables/quest_template.md) | One row per quest: who can take it, what to do, the rewards, the texts; who gives and takes it. |
| [quest_poi](tables/quest_poi.md) | The areas of a quest on the world map. |
| [conditions](tables/conditions.md) | Tests used by many tables: has an item, quest done, event active… |

## Texts

| Page | What it holds |
|---|---|
| [broadcast_text](tables/broadcast_text.md) | Texts said by creatures. |
| [npc_text](tables/npc_text.md) | The text at the top of a dialogue window. |
| [gossip_menu](tables/gossip_menu.md) | Dialogue menus and their options. |
| [page_text](tables/page_text.md) | Books, letters, plaques. |
| [point_of_interest](tables/point_of_interest.md) | Markers a dialogue places on the map. |
| [creature_quest_greeting](tables/creature_quest_greeting.md) | Greetings of quest givers and trainers. |
| [translations](tables/translations.md) | Every text in the other languages. |

## World

| Page | What it holds |
|---|---|
| [instance_template](tables/instance_template.md) | Dungeons and raids: entry rules, encounters. |
| [areatrigger_teleport](tables/areatrigger_teleport.md) | Places that teleport, inns, quest areas. |
| [world_safe_loc](tables/world_safe_loc.md) | Graveyards and starting points. |
| [battleground_template](tables/battleground_template.md) | Battlegrounds and arenas. |
| [game_event](tables/game_event.md) | Holidays and other events. |
| [game_weather](tables/game_weather.md) | The weather of each zone. |
| [transport](tables/transport.md) | Ships, zeppelins, and flight shortcuts. |
| [worldstate_name](tables/worldstate_name.md) | World states and their expressions. |
| [lfg_dungeon_template](tables/lfg_dungeon_template.md) | The dungeon finder. |

## Players

| Page | What it holds |
|---|---|
| [player_create_info](tables/player_create_info.md) | What a new character starts with; reserved names. |
| [player_levelstats](tables/player_levelstats.md) | Base attributes and experience per level; mail at a level. |
| [pet_levelstats](tables/pet_levelstats.md) | Base values of pets; pet names and spells. |
| [faction](tables/faction.md) | Factions and reputation rules. |
| [achievement_reward](tables/achievement_reward.md) | Rewards and extra requirements of achievements. |

## Server

| Page | What it holds |
|---|---|
| [command](tables/command.md) | Chat commands, teleport places, server texts. |
| [string_id](tables/string_id.md) | Tags that scripts use to find creatures and game objects. |
| [warden_scan](tables/warden_scan.md) | Anti-cheat checks. |

## Game client files

Columns that hold the number of a row of a file of the game client link to [client/](client/), one page per file.
