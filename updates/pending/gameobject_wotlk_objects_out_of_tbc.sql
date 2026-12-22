-- TBC: three WotLK objects (Vrykul cookpot and braziers), whose models (displays 7586, 7590) the 2.4.3 client does not have.
DELETE FROM gameobject_template_locale_by_expansion WHERE expansion_code = 'tbc' AND gameobject_id IN (187081, 187107, 187108);
DELETE FROM gameobject_template_data_by_expansion WHERE expansion_code = 'tbc' AND gameobject_id IN (187081, 187107, 187108);
DELETE FROM gameobject_template_by_expansion WHERE expansion_code = 'tbc' AND entry IN (187081, 187107, 187108);
