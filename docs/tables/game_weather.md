# game_weather

The weather of a zone: for each season, the chances of rain, snow and storm. From time to time the server draws the weather of each zone where players are; when none of the three is drawn, the weather is fine. A zone without rows always has fine weather.

- **Key:** `zone_id`, `season`, `expansion_mask`.
- **Expansions:** one row per version: see [Tables with versions](../concepts.md#tables-with-versions). A zone that has weather in an expansion has a row for each of the four seasons there.

| Column | Type | Meaning |
|---|---|---|
| `zone_id` | integer | The zone: a row of [AreaTable](../client/AreaTable.md). |
| `season` | text | `spring`, `summer`, `fall` or `winter`. The server takes the season from its date: spring starts around March 20, and each season lasts 91 days. |
| `expansion_mask` | integer | Expansions this row counts for. |
| `rain_chance` | integer | Chance of rain, in percent. |
| `snow_chance` | integer | Chance of snow, in percent. |
| `storm_chance` | integer | Chance of a storm, in percent. |
