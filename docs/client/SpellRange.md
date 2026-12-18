# SpellRange (game client file)

`SpellRange.dbc` is a file of the game client, not of the database. It lists the ranges of spells: how far from the caster the target may be. The database only stores the number of a row.

**Used by:** [`spell.range_index`](../tables/spell.md#range-and-targets).

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| RangeMin, RangeMax | Shortest and longest distance to the target, in yards. In WotLK, two of each: the first for a hostile target, the second for a friendly one. |
| Flags | 1 melee: the servers use the melee reach of the caster and the target instead of these distances. 2 ranged: the servers add the melee reach to the shortest distance. |
| DisplayName, DisplayNameShort | Name of the range, shown by the game client. |

## The ranges

Each cell gives the shortest and longest distance in yards, the kind (melee or ranged) when Flags is set, and the name.

| ID | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a |
|---|---|---|---|
| 1 | 0–0, *Self Only* | 0–0, *Self Only* | 0–0, *Self Only* |
| 2 | 0–5, melee, *Combat Range* | 0–5, melee, *Combat Range* | 0–5, melee, *Combat Range* |
| 3 | 0–20, *Short Range* | 0–20, *Twenty yards* | 0–20, *Twenty yards* |
| 4 | 0–30, *Medium Range* | 0–30, *Medium Range* | 0–30, *Medium Range* |
| 5 | 0–40, *Long Range* | 0–40, *Long Range* | 0–40, *Long Range* |
| 6 | 0–100, *Vision Range* | 0–100, *Vision Range* | 0–100, *Vision Range* |
| 7 | 0–10, *Very Short Range* | 0–10, *Ten yards* | 0–10, *Ten yards* |
| 8 | 10–20, *Short Range* | 10–20, *Min Range 10, 20* | 10–20, *Min Range 10, 20* |
| 9 | 10–30, *Medium Range* | 10–30, *Medium Range* | 10–30, *Medium Range* |
| 10 | 10–40, *Long Range* | 10–40, *Long Range* | 10–40, *Long Range* |
| 11 | 0–15, *Shorter Range* | 0–15, *Fifteen yards* | 0–15, *Fifteen yards* |
| 12 | 0–5, *Interact Range* | 0–5, *Interact Range* | 0–5, *Interact Range* |
| 13 | 0–50000, *Anywhere* | 0–50000, *Anywhere* | 0–50000, *Anywhere* |
| 14 | 0–60, *Extra Long Range* | 0–60, *Extra Long Range* | 0–60, *Extra Long Range* |
| 34 | 0–25, *Medium-Short Range* | 0–25, *Twenty-Five yards* | 0–25, *Twenty-Five yards* |
| 35 | 0–35, *Medium-Long Range* | 0–35, *Medium-Long Range* | 0–35, *Medium-Long Range* |
| 36 | 0–45, *Longer Range* | 0–45, *Longer Range* | 0–45, *Longer Range* |
| 37 | 0–50, *Extended Range* | 0–50, *Extended Range* | 0–50, *Extended Range* |
| 38 | 10–25, *Extra Medium Range* | 10–25, *Min-Range 10, 25* | 10–25, *Min-Range 10, 25* |
| 54 | 5–30, *Geoff Monster Shoot* | 5–30, *Monster Shoot* | 5–30, *Monster Shoot* |
| 74 | 8–30, *Ranged Weapon* | 0–30, ranged, *Ranged Weapon* | 0–30, ranged, *Ranged Weapon* |
| 94 | 8–40, *Sting* | 8–40, *Sting* | 8–40, *Sting* |
| 95 | 8–25, *Charge* | 8–25, *Charge* | 8–25, *Charge* |
| 96 | 0–2, *Trap* | 0–2, *Trap* | 0–2, *Trap* |
| 114 | 8–35, *Hunter Range* | 0–35, ranged, *Hunter Range* | 0–35, ranged, *Hunter Range* |
| 134 | 0–80, *Tower 80* | 0–80, *Tower 80* | 0–80, *Tower 80* |
| 135 | 0–100, *Tower 100* | 0–100, *Tower 100* | 0–100, *Tower 100* |
| 136 | 30–80, *Artillery Range* | 30–80, *Artillery Range* | 30–80, *Thirty-to-80* |
| 137 | — | 0–8, *Eight yards* | 0–8, *Eight yards* |
| 138 | — | 5–45, *Long Range Hunter Shoot* | — |
| 139 | — | — | 5–45, *Long Range Hunter Shoot* |
| 140 | — | 0–7, *Six yards* | 0–6, *Six yards* |
| 141 | — | 0–7, *Seven yards* | 0–7, *Seven yards* |
| 150 | — | — | 8–100, *Valgarde 8/100* |
| 151 | — | 5–45, *Long Range Hunter Shoot* | 5–45, *Long Range Hunter Shoot* |
| 152 | — | — | 0–150, *Super Long* |
| 153 | — | — | 0–60, *Charge, 60* |
| 154 | — | — | 10–80, *Tower 80, 10* |
| 155 | — | 4.01–35, *Hunter Range (TEST)* | 0–45, ranged, *Hunter Range (Long)* |
| 156 | — | — | 30–200, *Boulder Range* |
| 157 | — | 0–90, *Ninety* | 0–90, *Ninety* |
| 158 | — | — | 15–150, *Super Long, 15 Min* |
| 159 | — | — | 0–40 (friendly 0–100), *TEST - Long Range* |
| 160 | — | — | 0–30 (friendly 0–40), *Medium/Long Range* |
| 161 | — | — | 0–20 (friendly 0–40), *Short/Long Range* |
| 162 | — | — | 0–20 (friendly 0–30), *Medium/Short Range* |
| 163 | — | — | 8–30, *Death Grip* |
| 164 | — | — | 10–70, *Catapult Range* |
| 165 | — | — | 0–14, *Fourteen yards* |
| 166 | — | — | 0–13, *Thirteen yards* |
| 167 | — | — | 40–150 (friendly 0–150), *Super Long (Min Range)* |
| 168 | — | — | 0–38, *Medium-Long Range (38)* |
| 169 | — | — | 0–3, *Three Yards* |
| 170 | — | — | 0–55, *Fifty Five Yards* |
| 171 | — | — | 1–10, *Min Range 1, 10* |
| 172 | — | — | 0–11, *Eleven yards* |
| 173 | — | — | 5–50000, *Anywhere (Combat Min Range)* |
| 174 | — | — | 0–1000, *U L T R A* |
| 176 | — | — | 0–70, *Seventy yards* |
| 177 | — | — | 20–70, *Donut 20-70* |
| 179 | — | — | 5–15, *Min Range 5, 15* |
| 180 | — | — | 5–25, *Tournament - Ranged* |
| 181 | — | — | 0–200, *Two-Hundred Yard Range* |
| 184 | — | — | 5–25, *Min Range 5, 25* |
| 187 | — | — | 0–300, *Three Hundred Yards* |

Some rows changed from one client to the next: 74 and 114 lose their shortest distance of 8 yards and become *ranged* in TBC; 140 (*Six yards*) reaches 7 yards in TBC, 6 in WotLK; 155 is a test range in TBC and a 45-yard ranged range in WotLK; 138 exists only in TBC.

Field names: [WoWDBDefs, SpellRange](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/SpellRange.dbd).
