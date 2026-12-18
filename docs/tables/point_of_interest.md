# point_of_interest

Markers that a line of a dialogue menu places on the player's map, for example to show where the bank is. A menu line points to one with [`gossip_menu_option.action_poi_id`](gossip_menu.md#gossip_menu_option).

- **Key:** `id`. One row per marker in `point_of_interest`; its content, per expansion, is in [`point_of_interest_version`](#point_of_interest_version).
- **Expansions:** each version counts for the expansions of its `expansion_mask`: see [Tables with versions](../concepts.md#tables-with-versions).
- **Translations:** [`point_of_interest_locale`](../tables/translations.md): see [Translations](translations.md).
- **Flags:** a *flags* column holds named bits, listed in [Flags](../FLAGS.md).

## point_of_interest

| Column | Type | Meaning |
|---|---|---|
| `id` | integer | Number of the marker. |

## point_of_interest_version

| Column | Type | Meaning |
|---|---|---|
| `point_of_interest_id` | integer | The marker. |
| `expansion_mask` | integer | Expansions of this version. |
| `pos_x`, `pos_y` | real | Position of the marker in the world, in yards. |
| `icon` | integer | Icon of the marker, numbered as in WotLK: 0 = no icon; 1 to 40 = mine carts, tombstones, towers, flags, logs, houses and horses of several colours. Vanilla and TBC number the first icons differently: they send value − 1 for 1 to 15, and 15 for 0. |
| `flags` | flags | Flags sent to the game client with the marker; their meaning is not known. |
| `importance` | integer | Importance of the marker, sent to the game client. |
| `icon_name` | text | Label of the marker, in English. |

## Related tables

| Table | What it holds |
|---|---|
| [`gossip_menu`](gossip_menu.md) | The menu lines that place markers. |
| `point_of_interest_locale` | The labels in other languages: see [Translations](translations.md). |
