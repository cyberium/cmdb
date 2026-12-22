-- TBC and WotLK: 580 placeholder gameobject templates, never used (entries 19000-19906 absent from Vanilla, and 193010).
-- Their names come from a list of buildings ("Townhall without Wall", "Deadmines Part 1"), their display ids are computed
-- from the entry and exist in no game client of their expansion; nothing spawns, creates or names them.
DELETE FROM gameobject_template_locale
WHERE gameobject_id IN (SELECT entry FROM gameobject_template
                        WHERE ((entry BETWEEN 19000 AND 19906) AND (expansion_mask & 1) = 0) OR entry = 193010);
DELETE FROM gameobject_template
WHERE ((entry BETWEEN 19000 AND 19906) AND (expansion_mask & 1) = 0) OR entry = 193010;
