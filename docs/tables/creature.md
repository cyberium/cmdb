# creature

One row per creature placed in the world: where it stands, which template it uses, how long it takes to come back. The other tables of this page add what belongs to one placed creature only (its look, its auras, its menu text, its battleground event).

- **Key:** `guid`, the number of the placed creature (the *spawn*).
- **Expansions:** `expansion_mask` says in which expansions the spawn exists. The values of `creature` are those of the most recent of these expansions; when an older expansion uses other values, they are in [`creature_override`](#creature_override): see [Values per expansion](../concepts.md#values-per-expansion). The other tables of this page keep one row per version: see [Tables with versions](../concepts.md#tables-with-versions).
- **Flags:** a *flags* column holds named bits, listed in [Flags](../FLAGS.md).

A column marked *WotLK* does not exist in the older expansions.

## creature

| Column | Type | Meaning |
|---|---|---|
| `guid` | integer | Identifier of the spawn. |
| `expansion_mask` | integer | Expansions where the spawn exists (see above). |
| `creature_id` | integer, optional | Template of the creature: a row of [`creature_template`](creature_template.md). Empty = the template is chosen each time it appears: by its spawn group ([`spawn_group`](spawn_group.md)), by [`creature_conditional_spawn`](#creature_conditional_spawn), or at random among [`creature_spawn_entry`](#creature_spawn_entry). |
| `map_id` | integer | Map: a row of [Map](../client/Map.md). |
| `spawn_mask` | integer | Difficulties of the map where it appears, one bit each: 1 normal, 2 heroic in dungeons; in WotLK raids, 1 = 10 players, 2 = 25 players, 4 = 10 players heroic, 8 = 25 players heroic. Vanilla has no difficulty: any value but 0 appears. 0 = it does not appear when the map loads. |
| `phase_mask` | integer | Phases where it can be seen, one bit each. 1 = the normal phase. *WotLK* |
| `pos_x`, `pos_y`, `pos_z` | real | Position on the map, in yards. |
| `orientation` | real | Direction it faces, in radians (0 to 2π). |
| `respawn_min_sec` | integer | Shortest time before it comes back after it dies, in seconds. |
| `respawn_max_sec` | integer | Longest time, in seconds: the delay is drawn between the two. A value below `respawn_min_sec` counts as `respawn_min_sec`. |

## creature_override

Values of `creature` for the older expansions, when they differ: see [Tables with an override table](../concepts.md#tables-with-an-override-table).

| Column | Type | Meaning |
|---|---|---|
| `guid` | integer | The spawn. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `override_mask` | integer | Columns this row replaces, one bit each: the bits are given by `meta_override_column`. |
| `creature_id`, `map_id`, `spawn_mask`, `phase_mask`, `pos_x`, `pos_y`, `pos_z`, `orientation`, `respawn_min_sec`, `respawn_max_sec` | as in `creature`, optional | Value of the column for these expansions, used only when its bit is set in `override_mask`. With its bit set, an empty value means empty (for `creature_id`: the template is chosen when it appears). |

## creature_spawn_entry

Templates among which a spawn whose `creature_id` is empty is drawn, each with the same chance, each time it appears.

| Column | Type | Meaning |
|---|---|---|
| `guid` | integer | The spawn. |
| `creature_id` | integer | A possible template: a row of [`creature_template`](creature_template.md). |
| `expansion_mask` | integer | Expansions where this choice exists. |

## creature_conditional_spawn

Template of a spawn that depends on the team of the players in a dungeon or raid, Alliance or Horde. Used only in dungeons and raids, when `creature_id` is empty.

| Column | Type | Meaning |
|---|---|---|
| `guid` | integer | The spawn. |
| `expansion_mask` | integer | Expansions of this version. |
| `alliance_creature_id` | integer, optional | Template when the instance belongs to the Alliance: a row of [`creature_template`](creature_template.md). Empty = none. |
| `horde_creature_id` | integer, optional | Template when the instance belongs to the Horde. Empty = none. |
| `comment` | text, optional | Free note for contributors. |

## creature_spawn_addon

Look and posture of one spawn. A spawn with a row here does not use those of its template at all, even where this row holds 0: posture, weapons in hand, mount, emote, levitation and auras. The auras of the template ([`creature_template_aura`](creature_template_aura.md)) are then not cast; the spawn has only its own ([`creature_spawn_aura`](#creature_spawn_aura)).

| Column | Type | Meaning |
|---|---|---|
| `guid` | integer | The spawn. |
| `expansion_mask` | integer | Expansions of this version. |
| `mount_display_id` | integer | Mount shown under it: a model of [CreatureDisplayInfo](../client/CreatureDisplayInfo.md). 0 = none. |
| `stand_state` | integer | Posture at rest: standing, sitting, lying, kneeling… |
| `sheath_state` | integer | 0 weapons sheathed, 1 melee weapons in hand, 2 ranged weapon in hand. |
| `emote_id` | integer | Animation played in a loop: a row of [Emotes](../client/Emotes.md). 0 = none. |
| `move_flags` | flags | Only one bit is used: `levitate`, read by the WotLK servers only. |
| `pvp_flags` | flags | Player-versus-player state shown by the game client: PvP, free-for-all PvP, sanctuary… 0 = none. *WotLK* |

## creature_spawn_aura

Auras the spawn casts on itself when it appears. A spawn with auras always has a [`creature_spawn_addon`](#creature_spawn_addon) row for the same expansions.

| Column | Type | Meaning |
|---|---|---|
| `guid` | integer | The spawn. |
| `spell_id` | integer | The aura: a row of [`spell`](../tables/spell.md). |
| `expansion_mask` | integer | Expansions where the spawn has this aura. |

## creature_spawn_data

Spawn template applied to a spawn: flags, faction, model, weapons or starting health that replace those of its creature template.

| Column | Type | Meaning |
|---|---|---|
| `guid` | integer | The spawn. |
| `expansion_mask` | integer | Expansions of this version. |
| `creature_spawn_template_id` | integer | The template: a row of [`creature_spawn_template`](creature_spawn_template.md). |

## creature_spawn_gossip

Text of the dialogue window of one spawn whose template has no menu.

| Column | Type | Meaning |
|---|---|---|
| `guid` | integer | The spawn. |
| `expansion_mask` | integer | Expansions of this version. |
| `npc_text_id` | integer | Text shown when a player talks to it: a row of [`npc_text`](npc_text.md). Used only when its template has no menu ([`creature_template.gossip_menu_id`](../tables/creature_template.md) empty). |

## creature_battleground

Ties a spawn to an event of its battleground (a base or a graveyard taken by a team, the doors…): the spawn is there only while the event is active.

| Column | Type | Meaning |
|---|---|---|
| `guid` | integer | The spawn. |
| `expansion_mask` | integer | Expansions of this version. |
| `event_1` | integer | The event, for example a base or a graveyard. With `event_2`, it names a row of [`battleground_event`](../tables/battleground_template.md#battleground_event) for the map of the spawn. |
| `event_2` | integer | The state of that event, for example assaulted or controlled by a team. |

## Related tables

| Table | What it holds |
|---|---|
| [`creature_template`](creature_template.md) | The template of each creature. |
| [`creature_spawn_template`](creature_spawn_template.md) | Spawn templates, applied through `creature_spawn_data`. |
| [`spawn_group`](spawn_group.md) | Groups of spawns that appear together. |
| [`gameobject`](gameobject.md) | Game objects placed in the world. |
| [`game_event_creature`](../tables/game_event.md#game_event_creature), [`game_event_creature_data`](../tables/game_event.md#game_event_creature_data) | Spawns shown or changed during a game event. |
