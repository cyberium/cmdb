# ItemExtendedCost (game client file)

`ItemExtendedCost.dbc` is a file of the game client, not of the database. It lists the prices of vendor items that cost something else than money: honor points, arena points, tokens (marks of honor, badges, emblems), and an arena rating to reach. The database only stores the number of a price.

**Exists in:** TBC 2.4.3 and WotLK 3.3.5a.

**Used by:** [`vendor_list_item.extended_cost`](../tables/vendor_list.md#vendor_list_item). 0 = money only.

**Rows:** TBC 2.4.3: 387, WotLK 3.3.5a: 972.

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| HonorPoints | Honor points to pay. |
| ArenaPoints | Arena points to pay. |
| ItemID, ItemCount (5 fields each) | Items to give, rows of [`item_template`](../tables/item_template.md), and how many of each. |
| RequiredArenaRating | Arena rating needed: in at least one arena team, both the player's personal rating and the team's rating must reach it. 0 = none. |
| ArenaBracket | Which arena teams count for that rating: 0 the 2v2, 3v3 and 5v5 teams, 1 the 3v3 and 5v5 teams, 2 the 5v5 team only. In TBC, every team counts. *WotLK* |
| ItemPurchaseGroup | 0 in every row. *WotLK* |

With an extended cost, the WotLK server takes no money unless the item has the flag `dont_ignore_buy_price` (see [Flags](../FLAGS.md)); the TBC server takes the item's `buy_price` as well.

## Some prices

| ID | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|
| 55 | 10 × Mark of Thrallmar | 10 × Mark of Thrallmar |
| 427 | 2805 honor, 20 × Arathi Basin Mark of Honor | 3000 honor |
| 2425 | 9500 honor, 10 × Alterac Valley Mark of Honor | 10000 honor |
| 22 | 1630 arena points | 1630 arena points |
| 1431 | 1875 arena points, rating 1850 | 1875 arena points, rating 1850 (bracket 0) |
| 2636 | — | 500 arena points, rating 2350 (bracket 1) |
| 2589 | — | 1 × Emblem of Valor |
| 2707 | — | 1 × Emblem of Triumph |
| 2743 | — | 1 × Emblem of Frost |

Rows of TBC keep their number in WotLK, but some prices change: many prices in honor and marks of honor of TBC are honor only in WotLK (427, 2425 above).

Field names: [WoWDBDefs, ItemExtendedCost](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/ItemExtendedCost.dbd).
