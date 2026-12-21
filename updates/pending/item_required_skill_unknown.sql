-- Lucius's Lockbox: skill 242 exists in no game client.
UPDATE item_template_by_expansion SET required_skill = 0, required_skill_rank = 0 WHERE entry = 7869 AND required_skill = 242;
-- WotLK: skill 40 (Poisons) is gone from the 3.3.5a client and from the WotLK server.
UPDATE item_template_by_expansion SET required_skill = 0, required_skill_rank = 0
WHERE expansion_code = 'wotlk' AND entry IN (2895, 2896, 2927, 5654, 5657) AND required_skill = 40;
