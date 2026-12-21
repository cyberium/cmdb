-- WotLK: four rows named by the enchantment instead of the spell it casts when it triggers.
-- Mongoose (2673) casts 28093, Battlemaster (2675) casts 28005, Deathfrost (3273) casts 46579: same rates, right keys.
-- Spellsurge (2674) casts only an equip spell (27997), which the servers never look up in this table: removed.
DELETE FROM spell_proc_item_enchant_by_expansion WHERE expansion_code = 'wotlk' AND spell_id IN (2673, 2674, 2675, 3273);
INSERT INTO spell_proc_item_enchant_by_expansion (spell_id, expansion_code, ppm_rate) VALUES
    (28093, 'wotlk', 1.0),
    (28005, 'wotlk', 1.0),
    (46579, 'wotlk', 3.0);
