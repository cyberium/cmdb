# gossip_menu

Dialogue menus of creatures and game objects: the text at the top of the window ([`gossip_menu_text`](#gossip_menu_text)) and the lines a player can click ([`gossip_menu_option`](#gossip_menu_option)). A creature or a game object opens its menu through `gossip_menu_id` (in [`creature_template`](creature_template.md#roles-and-interaction) and [`gameobject_template`](../tables/gameobject_template.md)); a line can open another menu.

- **Key:** `id`. Menu 0 holds the default lines: a creature whose menu has no line of its own gets them, kept or not by its roles (`required_npc_flags`).
- **Expansions:** each row of `gossip_menu_text` and `gossip_menu_option` counts for the expansions of its `expansion_mask`: see [Tables with versions](../concepts.md#tables-with-versions).
- **Translations:** [`gossip_menu_option_locale`](../tables/translations.md): see [Translations](translations.md).
- **Flags:** a *flags* column holds named bits, listed in [Flags](../FLAGS.md).

## gossip_menu

| Column | Type | Meaning |
|---|---|---|
| `id` | integer | Number of the menu. |

## gossip_menu_text

Texts a menu can show at the top of its window, as an ordered list: the menu tries its texts by `check_order`, from the smallest, and shows the first one that has no condition or whose condition is met. A text without a condition always matches, so it is the default text at the end of the list, and a text placed after it never shows. A menu with no text to show gets a default greeting of the game client.

| Column | Type | Meaning |
|---|---|---|
| `gossip_menu_id` | integer | The menu. |
| `npc_text_id` | integer | The text: a row of [`npc_text`](npc_text.md). |
| `expansion_mask` | integer | Expansions of this version. |
| `condition_id` | integer, optional | Condition to show this text: a row of [`conditions`](../tables/conditions.md). Empty = none: the text can always show. |
| `check_order` | integer | Place of the text in the list of its menu: tried from the smallest. Two texts of a menu never share a place in one expansion; the values need not follow each other. |

## gossip_menu_option

The lines of a menu, shown in the order of `option_index`.

### Line

| Column | Type | Meaning |
|---|---|---|
| `gossip_menu_id` | integer | The menu. |
| `option_index` | integer | Number of the line in its menu. |
| `expansion_mask` | integer | Expansions of this version. |
| `option_icon` | integer | Icon before the text: 0 chat bubble, 1 bag (vendor), 2 flight, 3 book (trainer), 4 and 5 wheel, 6 bag of money, 7 talk, 8 tabard, 9 two swords (battle), 10 dot; 11 to 20 look like 0. A value above 20 is shown as 0. |
| `option_text` | text, optional | Text of the line, in English. Used when `option_broadcast_text_id` is empty. |
| `option_broadcast_text_id` | integer, optional | Text of the line taken from a broadcast text, in the form for the gender of the creature: a row of [`broadcast_text`](broadcast_text.md). It comes before `option_text`. |
| `condition_id` | integer, optional | Condition to show the line: a row of `conditions`. Empty = always shown. |

### What the line does

| Column | Type | Meaning |
|---|---|---|
| `option_type` | integer | 1 dialogue (opens a menu, marks a point, closes the window: see below), 2 quests (not shown as a line: when its condition is not met, the list of quests is hidden), 3 vendor, 4 flight master, 5 trainer, 6 spirit healer, 7 spirit guide, 8 innkeeper, 9 banker, 10 guild charter, 11 tabard designer, 12 battlemaster, 13 auctioneer, 14 stable master, 15 armorer, 16 unlearn talents, 17 unlearn pet skills, 18 mailbox (WotLK), 99 bot (never shown), 100 to 104 handled by scripts. 0 = never shown. The server shows a line only if the creature can do it (a vendor with goods, a trainer for this player…). A game object shows only lines of type 1. |
| `required_npc_flags` | flags | Roles the creature must have, at least one of them, to show the line: `vendor` for a vendor line, `trainer` for a trainer line… 0 = never shown by a creature. Not used by game objects. |
| `action_menu_id` | integer, optional | Menu opened by a line of type 1: a row of `gossip_menu`. Empty = the window stays as it is, or closes (see `action_closes_gossip`). |
| `action_closes_gossip` | integer | 1 = a line of type 1 closes the window. |
| `action_poi_id` | integer, optional | Point marked on the player's map by a line of type 1: a row of [`point_of_interest`](point_of_interest.md). Empty = none. |

### Confirmation

| Column | Type | Meaning |
|---|---|---|
| `box_coded` | integer | 1 = the player must type a code before the line acts. |
| `box_money` | integer | Money the line costs, in copper. It does nothing if the player has less. 0 = free. |
| `box_text` | text, optional | Text of the confirmation window, in English. Used when `box_broadcast_text_id` is empty. Empty = no text. |
| `box_broadcast_text_id` | integer, optional | Text of the confirmation window taken from a broadcast text: a row of [`broadcast_text`](broadcast_text.md). It comes before `box_text`. |

## Related tables

| Table | What it holds |
|---|---|
| [`npc_text`](npc_text.md) | The texts at the top of the window. |
| [`broadcast_text`](broadcast_text.md) | Texts of lines and confirmation windows. |
| [`point_of_interest`](point_of_interest.md) | Points marked on the player's map. |
| [`creature_quest_greeting`](creature_quest_greeting.md) | Greetings above the list of quests. |
| `gossip_menu_option_locale` | Lines in other languages: see [Translations](translations.md). |
