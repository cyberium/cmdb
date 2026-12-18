# Lock (game client file)

`Lock.dbc` is a file of the game client, not of the database. It lists the locks: what opens a chest, a door or a lockbox, and what lets a player gather an herb or mine an ore vein. A lock gives up to eight ways to open it; one is enough. The database only stores the number of a lock.

**Used by:**

- [`gameobject_template.lock_id`](../tables/gameobject_template.md#use): the lock of a game object. Empty = no lock.
- [`item_template.lock_id`](../tables/item_template.md#use): the lock of an item (lockboxes). 0 = none.

**Rows:** Vanilla 1.12.1: 209, TBC 2.4.3: 309, WotLK 3.3.5a: 388.

## What a row holds

Each of the fields below has 8 fields: one per way to open the lock.

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| Type | Kind of way: 0 none, 1 a key, 2 a spell that opens this kind of lock, 3 the spell that opens this lock (only rows of WotLK use it). |
| Index | For type 1, the key: a row of [`item_template`](../tables/item_template.md). For type 2, the kind of lock (below). For type 3, the spell: a row of [`spell`](../tables/spell.md). |
| Skill | For type 2, the skill level needed, when the kind of lock goes with a skill: 1 lockpicking, 2 herbalism, 3 mining, 19 fishing, and 20 inscription in WotLK. 0 = any level. |

The other field, Action, is described in WoWDBDefs; the servers do not read it.

## The kinds of lock

The Index of a way of type 2 is a row of another client file, LockType:

| ID | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|
| 1 | Pick Lock | Lockpicking | Lockpicking |
| 2 | Herbalism | Herbalism | Herbalism |
| 3 | Mining | Mining | Mining |
| 4 | Disarm Trap | Disarm Trap | Disarm Trap |
| 5 | Open | Open | Open |
| 6 | Treasure (DND) | Treasure (DND) | Treasure (DND) |
| 7 | Calcified Elven Gems (DND) | Calcified Elven Gems (DND) | Calcified Elven Gems (DND) |
| 8 | Close | Close | Close |
| 9 | Arm Trap | Arm Trap | Arm Trap |
| 10 | Quick Open | Quick Open | Quick Open |
| 11 | Quick Close | Quick Close | Quick Close |
| 12 | Open Tinkering | Open Tinkering | Open Tinkering |
| 13 | Open Kneeling | Open Kneeling | Open Kneeling |
| 14 | Open Attacking | Open Attacking | Open Attacking |
| 15 | Gahz'ridian (DND) | Gahz'ridian (DND) | Gahz'ridian (DND) |
| 16 | Blasting | Blasting | Blasting |
| 17 | Slow Open | PvP Open | PvP Open |
| 18 | Slow Close | PvP Close | PvP Close |
| 19 | Fishing | Fishing (DND) | Fishing (DND) |
| 20 | — | REUSEME | Inscription |
| 21 | — | — | Open From Vehicle |

## Some locks

A way of type 2 is written with its skill level (*Mining 275*), or with the name of its kind of lock when no skill goes with it (*Open*). The objects named are examples of what uses the lock.

| ID | Used by | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|---|
| 29 | Peacebloom, Silverleaf | Herbalism 0 | Herbalism 0 | Herbalism 0 |
| 1124 | Black Lotus | Herbalism 300 | Herbalism 300 | Herbalism 300 |
| 1789 | Lichbloom | — | — | Herbalism 425 |
| 38 | Copper Vein | Mining 0 | Mining 0 | Mining 0 |
| 400 | Small Thorium Vein | Mining 245 | Mining 245 | Mining 230 |
| 939 | Rich Thorium Vein | Mining 275 | Mining 275 | Mining 255 |
| 1649 | Fel Iron Deposit | — | Mining 300 | Mining 275 |
| 5 | Battered Junkbox, Alliance Strongbox | Lockpicking 1; Open; Treasure (DND) | Lockpicking 1; Open; Treasure (DND) | Lockpicking 1; Open; Treasure (DND) |
| 599 | Heavy Junkbox, Large Mithril Bound Chest | Lockpicking 250; Open; Treasure (DND) | Lockpicking 250; Open; Treasure (DND) | Lockpicking 250; Open; Treasure (DND) |
| 1629 | Scarab Coffer | item 21761 (Scarab Coffer Key); Open; Treasure (DND) | item 21761 (Scarab Coffer Key); Open; Treasure (DND) | item 21761 (Scarab Coffer Key); Open; Treasure (DND) |
| 579 | Celestial Planetarium Access | item 10757 (Ward of the Defiler) | item 10757 (Ward of the Defiler) | item 45796 (Celestial Planetarium Key); item 45798 (Heroic Celestial Planetarium Key) |
| 1819 | Massive Seaforium Charge | — | — | spell 1843 (Disarm) |

A row present in several clients is usually the same in all of them; some skill levels change (the thorium and fel iron veins above), and some keys too (579).

Field names: [WoWDBDefs, Lock](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/Lock.dbd).
