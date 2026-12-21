-- Vanilla: Monster - Shield, Legion has the TBC display 37829, unknown to the 1.12.1 client, which has the same model as 35719.
UPDATE item_template_by_expansion SET display_id = 35719 WHERE expansion_code = 'vanilla' AND entry = 25818 AND display_id = 37829;
