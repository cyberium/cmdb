# PageTextMaterial (game client file)

`PageTextMaterial.dbc` is a file of the game client, not of the database. It lists the backgrounds the client draws behind a text page (a letter, a book, a plaque). The database only stores the number of a background.

**Used by:**

- [`item_template.page_material`](../tables/item_template.md#use).
- The field *pageMaterial* of game objects of types 2 (quest giver), 9 (text) and 10 (goober): [`gameobject_template_data.value`](../tables/gameobject_template.md#gameobject_template_data).

0 is not a row of the file.

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| Name | Name of the background. |

## The backgrounds

| ID | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|
| 1 | Parchment | Parchment | Parchment |
| 2 | Stone | Stone | Stone |
| 3 | Marble | Marble | Marble |
| 4 | Silver | Silver | Silver |
| 5 | Bronze | Bronze | Bronze |
| 6 | Valentine | Valentine | Valentine |
| 7 | — | Illidan | Illidan |

Field names: [WoWDBDefs, PageTextMaterial](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/PageTextMaterial.dbd).
