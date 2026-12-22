-- TBC: health multipliers of raid creatures lowered by 30 % in patch 3.0.2, back to their 2.4 value.
-- WotLK keeps the lowered values.
UPDATE creature_template_by_expansion SET health_multiplier = 0.01 WHERE expansion_code = 'tbc' AND entry IN (17265, 17367, 17368, 17369);
UPDATE creature_template_by_expansion SET health_multiplier = 0.2 WHERE expansion_code = 'tbc' AND entry IN (17503);
UPDATE creature_template_by_expansion SET health_multiplier = 0.25 WHERE expansion_code = 'tbc' AND entry IN (17283);
UPDATE creature_template_by_expansion SET health_multiplier = 0.26 WHERE expansion_code = 'tbc' AND entry IN (25958);
UPDATE creature_template_by_expansion SET health_multiplier = 1.0 WHERE expansion_code = 'tbc' AND entry IN (16153, 16159, 16388, 16426, 16806, 16812, 16813, 16815, 16816, 17161, 17168, 17169, 17170, 17171, 17172, 17173, 17174, 17175, 17176, 17260, 17518, 17603, 17650, 18654, 21002, 21369, 22996, 23069, 23080, 23084, 23085, 23095, 23109, 23123, 23124, 23210, 23254, 23259, 23336, 23379, 23448, 23559, 23560, 23565, 23705, 23718, 23724, 23745, 23747, 23748, 23757, 23761, 23762, 23764, 23766, 23790, 23813, 23814, 23822, 23858, 23897, 23999, 24136, 24358, 24363, 24365, 24375, 24396, 25173, 25213, 25638, 25639, 25644, 25795, 25796, 25953, 25956, 25957, 25959);
UPDATE creature_template_by_expansion SET health_multiplier = 1.15 WHERE expansion_code = 'tbc' AND entry IN (24001, 24397, 24406, 24407);
UPDATE creature_template_by_expansion SET health_multiplier = 1.35 WHERE expansion_code = 'tbc' AND entry IN (18342, 18928, 22984, 23304, 23351, 23412, 23417, 23429, 23502, 23920, 24187, 24223, 24325, 24551, 25608, 26057);
UPDATE creature_template_by_expansion SET health_multiplier = 1.5 WHERE expansion_code = 'tbc' AND entry IN (25661);
UPDATE creature_template_by_expansion SET health_multiplier = 2.0 WHERE expansion_code = 'tbc' AND entry IN (17248, 22886, 23469);
UPDATE creature_template_by_expansion SET health_multiplier = 3.0 WHERE expansion_code = 'tbc' AND entry IN (24064);
UPDATE creature_template_by_expansion SET health_multiplier = 6.0 WHERE expansion_code = 'tbc' AND entry IN (25145);
UPDATE creature_template_by_expansion SET health_multiplier = 7.0 WHERE expansion_code = 'tbc' AND entry IN (23157, 23158, 23159);
UPDATE creature_template_by_expansion SET health_multiplier = 10.0 WHERE expansion_code = 'tbc' AND entry IN (23817, 24312);
UPDATE creature_template_by_expansion SET health_multiplier = 12.0 WHERE expansion_code = 'tbc' AND entry IN (24175);
UPDATE creature_template_by_expansion SET health_multiplier = 15.0 WHERE expansion_code = 'tbc' AND entry IN (23197, 25954);
UPDATE creature_template_by_expansion SET health_multiplier = 20.0 WHERE expansion_code = 'tbc' AND entry IN (25955);
UPDATE creature_template_by_expansion SET health_multiplier = 35.0 WHERE expansion_code = 'tbc' AND entry IN (23451);
UPDATE creature_template_by_expansion SET health_multiplier = 40.0 WHERE expansion_code = 'tbc' AND entry IN (23369);
UPDATE creature_template_by_expansion SET health_multiplier = 100.0 WHERE expansion_code = 'tbc' AND entry IN (24895);
UPDATE creature_template_by_expansion SET health_multiplier = 1000.0 WHERE expansion_code = 'tbc' AND entry IN (22856, 23499);
