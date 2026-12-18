# npc_text

The text an NPC shows at the top of its dialogue window. A menu text has up to 8 options; the game client shows one of them, drawn at random by their weights. Each option is a broadcast text ([`broadcast_text`](broadcast_text.md)), which gives its words, language and emotes.

- **Key:** `id`. One row per menu text in `npc_text`; its versions are in [`npc_text_version`](#npc_text_version), its options in [`npc_text_option`](#npc_text_option).
- **Expansions:** each version counts for the expansions of its `expansion_mask`: see [Tables with versions](../concepts.md#tables-with-versions).

## npc_text

| Column | Type | Meaning |
|---|---|---|
| `id` | integer | Number of the menu text. |

## npc_text_version

A version of a menu text is its whole list of options: the rows of `npc_text_option` with the same `npc_text_id` and the same `expansion_mask`.

| Column | Type | Meaning |
|---|---|---|
| `npc_text_id` | integer | The menu text. |
| `expansion_mask` | integer | Expansions of this version. |

## npc_text_option

| Column | Type | Meaning |
|---|---|---|
| `npc_text_id` | integer | The menu text. |
| `expansion_mask` | integer | The version the option belongs to, with `npc_text_id`. |
| `slot` | integer | Place of the option, 0 to 7. A place without a row is empty. |
| `broadcast_text_id` | integer | Words, language and emotes of the option: a row of [`broadcast_text`](broadcast_text.md). If that text has no version in the expansion, the option is shown empty. |
| `probability` | real | Weight of the option in the random draw of the game client. |

## Related tables

| Table | What it holds |
|---|---|
| [`gossip_menu`](gossip_menu.md) | Menus, with the menu text each one shows ([`gossip_menu_text`](../tables/gossip_menu.md#gossip_menu_text)). |
| [`creature_spawn_gossip`](creature.md#creature_spawn_gossip) | Menu text of one placed creature without a menu. |
| [`broadcast_text`](broadcast_text.md) | The texts of the options. |
