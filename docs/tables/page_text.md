# page_text

Pages of text a player reads: books, letters, plaques, signs. A game object ([`gameobject_template.page_text_id`](../tables/gameobject_template.md)) or an item ([`item_template.page_text_id`](../tables/item_template.md)) points to the first page; each page can point to the next one.

- **Key:** `id`. One row per page in `page_text`; its content, per expansion, is in [`page_text_version`](#page_text_version).
- **Expansions:** each version counts for the expansions of its `expansion_mask`: see [Tables with versions](../concepts.md#tables-with-versions).
- **Translations:** [`page_text_locale`](../tables/translations.md): see [Translations](translations.md).

## page_text

| Column | Type | Meaning |
|---|---|---|
| `id` | integer | Number of the page. |

## page_text_version

| Column | Type | Meaning |
|---|---|---|
| `page_text_id` | integer | The page. |
| `expansion_mask` | integer | Expansions of this version. |
| `text` | text | Text of the page, in English. |
| `next_page_id` | integer, optional | Next page: a row of `page_text`. Empty = last page. |

## Related tables

| Table | What it holds |
|---|---|
| `gameobject_template`, `item_template` | The objects and items that show pages. |
| `page_text_locale` | The pages in other languages: see [Translations](translations.md). |
