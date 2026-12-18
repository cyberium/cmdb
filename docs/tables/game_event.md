# game_event

The game events: holidays, the Darkmoon Faire, rotations of daily quests, and the events that scripts start themselves. While an event is active, the server shows or hides creatures and game objects, changes some creatures, opens quests and sends mails, as the other tables of this page say.

- **Key:** `id`.
- **Expansions:** `game_event` holds the identifier only; the schedule is in [`game_event_version`](#game_event_version), one row per version. The other tables of this page keep one row per version too: see [Tables with versions](../concepts.md#tables-with-versions).

| Column | Type | Meaning |
|---|---|---|
| `id` | integer | Identifier of the event. |

## game_event_version

When the event happens.

- **Key:** `game_event_id`, `expansion_mask`.

A column marked *TBC, WotLK* does not exist in Vanilla.

| Column | Type | Meaning |
|---|---|---|
| `game_event_id` | integer | The event. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `schedule_type` | integer | How the dates are found. 0: never by itself; only a script or a command starts and stops it. 1: from `start_time`, every `occurrence_min`, for `length_min`, until `end_time`. 2 to 4: the three weeks of the Darkmoon Faire, computed by the server (4 is not used in Vanilla). 5 to 10: the days the Faire is being built, computed (7 and 10 are not used in Vanilla). 11: every year, between the day and time of `start_time` and those of `end_time` (their year is not used). 12: from the date of the Lunar New Year, 13: from the date of Easter, computed each year. |
| `occurrence_min` | integer | Time between two starts, in minutes. 0: the event never starts by itself. |
| `length_min` | integer | How long the event lasts, in minutes. 0 (except with type 0), or more than `occurrence_min`: the event never starts. |
| `start_time` | text, optional | Date and time of the first start, `YYYY-MM-DD hh:mm:ss`. Used by types 1 and 11 only. |
| `end_time` | text, optional | Date and time after which the event is no longer active, same form. Used by types 1 and 11 only. |
| `holiday_id` | integer | Holiday of the game client this event is: a row of [Holidays](../client/Holidays.md) (only the WotLK client has this file; the Vanilla and TBC servers use the same numbers). Conditions of type 26 test it. 0 = none. |
| `linked_to` | integer | Event that must be active for this one to start: another `game_event`. 0 = none. |
| `event_group` | integer | Rotation: of the events of the same group, the server picks one at random at each reset, daily for the events lasting 1,440 minutes, weekly for those lasting 10,080. 0 = none. *TBC, WotLK* |
| `description` | text, optional | Description, for humans. The server shows it when the event starts, if it is set to announce events. |

## game_event_creature

Creatures placed in the world that appear, or disappear, during an event.

- **Key:** `guid`, `game_event_id`, `despawn`.

| Column | Type | Meaning |
|---|---|---|
| `guid` | integer | The creature placed in the world: a row of [`creature`](../tables/creature.md#creature). |
| `game_event_id` | integer | The event. |
| `despawn` | integer | 0 = the creature is there only while the event is active. 1 = it is there only while the event is not active. |
| `expansion_mask` | integer | Expansions this row counts for. |

## game_event_gameobject

The same for game objects.

- **Key:** `guid`, `game_event_id`, `despawn`.

| Column | Type | Meaning |
|---|---|---|
| `guid` | integer | The game object placed in the world: a row of [`gameobject`](../tables/gameobject.md#gameobject). |
| `game_event_id` | integer | The event. |
| `despawn` | integer | 0 = the game object is there only while the event is active. 1 = it is there only while the event is not active. |
| `expansion_mask` | integer | Expansions this row counts for. |

## game_event_creature_data

Changes made to a creature placed in the world while an event is active. They are undone when the event ends.

- **Key:** `guid`, `game_event_id`, `expansion_mask`.

A column marked *TBC* exists in TBC only.

| Column | Type | Meaning |
|---|---|---|
| `guid` | integer | The creature placed in the world: a row of `creature`. |
| `game_event_id` | integer | The event. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `creature_id` | integer, optional | Template used instead: a row of [`creature_template`](../tables/creature_template.md). Empty = unchanged. |
| `display_id` | integer | Model shown instead: a row of [CreatureDisplayInfo](../client/CreatureDisplayInfo.md). 0 = unchanged. |
| `equipment_id` | integer, optional | Weapons held instead: a row of [`creature_equipment`](../tables/creature_equipment.md). Empty = unchanged. |
| `spell_start_id` | integer, optional | Spell the creature casts on itself when the event starts (its aura is removed when the event ends): a row of [`spell`](../tables/spell.md). Empty = none. |
| `spell_end_id` | integer, optional | Spell the creature casts on itself when the event ends (its aura is removed when the event starts). Empty = none. |
| `vendor_list_id` | integer, optional | What the creature sells instead: a row of [`vendor_list`](../tables/vendor_list.md). Empty = unchanged. *TBC* |

## game_event_quest

Quests that can be taken only while an event is active.

- **Key:** `quest_id`, `game_event_id`.

| Column | Type | Meaning |
|---|---|---|
| `quest_id` | integer | The quest: a row of [`quest_template`](quest_template.md). |
| `game_event_id` | integer | The event. |
| `expansion_mask` | integer | Expansions this row counts for. |

## game_event_mail

Mails sent when an event starts, to every character of the races given, online or not.

- **Key:** `game_event_id`, `race_mask`, `quest_id`, `expansion_mask`.

| Column | Type | Meaning |
|---|---|---|
| `game_event_id` | integer | The event. |
| `race_mask` | flags | Races of the characters who receive it: bit = race number − 1, a row of [ChrRaces](../client/ChrRaces.md). It must hold at least one race a player can play. |
| `quest_id` | integer | Only the characters who have turned in this quest receive it: a row of [`quest_template`](quest_template.md). 0 = no quest needed. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `mail_template_id` | integer | The mail: a row of [MailTemplate](../client/MailTemplate.md). |
| `sender_creature_id` | integer | Creature shown as the sender: a row of `creature_template`. |

## Related tables

| Table | What it holds |
|---|---|
| [`conditions`](conditions.md) | Types 12 and 26 test whether an event or a holiday is active. |
| `creature`, `gameobject` | The creatures and game objects placed in the world. |
