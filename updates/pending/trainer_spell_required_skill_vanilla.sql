-- Vanilla: two class spells have a number in the skill column of the trainers.
-- 17938 (teaches Curse of Shadow rank 2): 17862 is the spell id of rank 1. 17376 (Nature's Grasp rank 6): no skill 10 exists.
UPDATE trainer_list_spell_by_expansion SET required_skill = 0
WHERE expansion_code = 'vanilla' AND spell_id IN (17376, 17938) AND required_skill IN (10, 17862);
