"""Named data rules (D26): every voluntary change of the source data is one of them, and is counted.

The report (out/rules.tsv) has one line per (rule, expansion, detail) with its count.
"""
from __future__ import annotations

from collections import Counter
from pathlib import Path

RULES = {
    "R-NULL0": "0 (or -1 for item race/class masks, -1 = inherit for spawn template npc / unit flags) meaning 'none / no restriction / inherit' stored as NULL in a nullable reference, mask or override column",
    "R-EMPTY": "'' stored as NULL in a nullable text column whose source never holds NULL",
    "R-D30": "value of a source FLOAT or DECIMAL column (read as float32 by the cores) written as the shortest decimal giving back the same float32 (D30: -7710.2456, not -7710.24560546875)",
    "R-F32-EQ": "values equal in float32 but written differently in the sources (DOUBLE / DECIMAL) merged: the writing of the kept row wins",
    "R-BOOL": "value read as a boolean stored as 0 / 1, with the reading of its core: Field::GetBool() is x > 0 (a negative value reads false, IsTeamAward 127 -> 1), SQLStorage 'l' / GetUInt8() != 0 is x != 0",
    "R-SIGN": "signed legacy reference split into abs(id) + boolean (PrevQuestId, NextQuestId, event < 0, ReqCreatureOrGOId < 0, ChanceOrQuestChance < 0, mincountOrRef < 0, gossip action_menu_id -1 = close the gossip)",
    "R-FLAG": "legacy flag value converted to semantic bits (bijective per expansion, registry schema/flags; identity values not counted)",
    "R-FLAG-NOOP": "legacy flag bit without any effect in its expansion (deprecated_noop in schema/flags: no reader, or race / class absent from the expansion) dropped",
    "R-MASK-ALL": "race / class mask meaning 'no restriction' in its expansion stored as NULL (D20): every playable race / class, or (quests) none, which the core resets to 0 = all",
    "R-SCHOOL": "vanilla spell School index converted to SchoolMask (1 << School)",
    "R-AUTOCLOSE": "gameobject autoCloseTime of 1.12/2.4.3 (1/65536 s) converted to ms (D14) in the REAL column auto_close_ms: raw * 1000 / 65536 is a binary fraction, exact in a double, inverse ms * 65536 / 1000 exact on the whole 32-bit domain (D34)",
    "R-RECYCLED": "ID reused by Blizzard for another entity: versions whose names share no word (accents and apostrophes normalized) and whose identity differs (gameobject type + model, creature model + type + family, item class + subclass + model + slot, quest zone + level + first objective + source item, spell icon + visual + first effect) are separate lineages in meta_recycled_id",
    "R-ORPHAN-ROW": "row dropped: its parent key does not exist in the same expansion of the source",
    "R-ORPHAN-KEPT": "reference whose target is absent from the same expansion of the source, kept as is (D35, D46, D49): the core of that expansion skips it, or shows it empty, exactly as with the source (npc_text_broadcast_text option, spawn_group member)",
    "R-LINEAGE-SPLIT": "row of a recycled entity's own data (table keyed by the entity) whose mask met two lineages split into one row per lineage, same values (D49: an entity's data never serves two lineages)",
    "R-ORPHAN-RAW": "promoted gameobject reference (D14) whose target is absent from the same expansion: kept as its raw data slot (gameobject_template_data), the FK column NULL; reversible, the core reads the same value (D35)",
    "R-ORPHAN-REF": "optional reference to a key absent from the same expansion of the source set to NULL; admitted only where the core behaves exactly as with no reference (spawn template EquipmentId: Creature::LoadEquipment returns before any change, so an absent or negative id is stored as equipment_mode 'none'), proof in schema/capability.py (D34)",
    "R-UNREAD": "rows of a table the core of that expansion never reads (vanilla relics)",
    "R-DUP": "duplicate source rows collapsed (identical after the dropped columns)",
    "R-SUBCLASS-ANY": "spell EquippedItemSubClassMask -1 with EquippedItemClass -1 (any item) and EquippedItemInventoryTypeMask 0 stored as 0: never read in the 3 cores (every reader tests the class first; the cast-failed packet carrying it is unreachable since Item::IsFitToSpellRequirements and Player::HasItemFitToSpellReqirements accept any item). Not reversible, proven without effect (D34)",
    "R-COND-COMMENT": "conditions merged on one content tuple: every distinct comment of their source rows kept, one per line in source order (v, t, w, legacy id); counted per extra comment",
    "R-COND": "condition id re-allocated by content (meta_id_remap)",
    "R-EQUIP": "equipment id (creature_equip_template, and creature_equip_template_raw of 2.4.3) re-allocated by content (meta_id_remap)",
    "R-LIST": "personal vendor/trainer list id = 1000000 + creature entry (meta_id_remap)",
    "R-BTEXT": "npc_text option resolved to the broadcast_text of the source of its expansion with the same texts, language, emotes and delays (best translated, then smallest id: D46, D53)",
    "R-BTEXT-NEW": "npc_text option without an identical Blizzard broadcast_text usable in its expansion: synthetic broadcast_text >= 1000000, one per content, neutral attributes (D46)",
    "R-BTEXT-EXT": "npc_text option resolved to an identical Blizzard broadcast_text of another expansion (best translated, then smallest id (D53), absent from the source of this expansion and not an orphan target there): its version in this expansion is made from the option, the other attributes neutral, nothing copied (D46)",
    "R-LOOTREF": "reference loot row: the legacy item value equal to the reference id itself stored as NULL in placeholder_item_id (bijective; any other value kept: LootMgr reads it for grouped references)",
    "R-EMPTYSLOT": "empty array slot (all values at their legacy default) not stored",
    "R-ADDON0": "creature_template_addon merged into creature_template: no addon row = addon columns at zero and has_addon 0 (bijective: has_addon tells the absent row from a row at zero)",
    "R-PETAURA": "spell_pet_auras v/t: effect_index taken from the spell's APPLY_PET_AURA effect",
    "R-CLAMP": "source value outside the documented domain kept but reported",
    "R-ACTION-ATTACK": "creature action bar slot holding the hard-coded id 2 (melee attack in the 3 cores, Unit.cpp; no spell 2 in any Spell.dbc) stored as action_type 'attack', spell_id NULL (bijective)",
    "R-EQUIP-MODE": "creature_spawn_data_template.EquipmentId sentinel -1 (keep the template equipment) / 0 (no equipment) stored as equipment_mode 'inherit' / 'none', equipment_id NULL (bijective)",
    "R-POI-ICON": "points_of_interest.icon of 1.12 / 2.4.3 renumbered to the 3.3.5a enum Poi_Icon (ICON_POI_BLANK inserted at 0): k -> k + 1 for k < 15, 15 -> 0, 16+ unchanged (bijective)",
    "R-ANIMPROGRESS": "gameobject_addon.animprogress of 1.12 / 2.4.3 (percentage, GO_ANIMPROGRESS_DEFAULT 100) converted to the 3.3.5a byte (0xFF = full): p -> (255 p + 50) div 100 on 0..100, p -> p + 155 above (outside the percentage, also R-CLAMP): bijective",
    "R-REP-X100": "quest_template.RewRepValue1..5 of 1.12 / 2.4.3 (reputation points) stored in hundredths of a point, the 3.3.5a unit (RewRepValue / 100 in its core): x 100, exact",
    "R-CLS-FALLBACK-KEPT": "creature whose source selects the pre-CLS fallback of its core (t/w Expansion = -1, bad class or a level without CLS, a negative multiplier): the final stats that core computes from the old columns (tools/cls.py) stored in creature_cls_override for the groups it takes from them (D44); projected back, they give the same old columns and stats (bijective, proven by tools/capability_check.py)",
    "R-LOC-EMPTY": "translation row of a source without any non-empty text ('' and NULL: the core skips an empty string and shows the English text): not stored (per claimed expansion)",
    "R-LOC-ORPHAN": "translation of an entity, child row or field that exists in no expansion (the cores skip it: 'has data for not existed ... skipped'): dropped (per claimed expansion)",
    "R-LOC-ANCHOR": "translation claimed for an expansion (its first level, or a sub-folder file of its repository) whose English text is not the one it translates (D54: language-independent evidence, or claims spanning several English versions): not applied to that expansion (D21)",
    "R-LOC-PRIORITY": "translation anchored to the English text of an expansion, beaten there by a better one of another source (D55: digits and $-codes, not a copy of the English, script, then first level of the expansion, sub-folder versions newest first, first level of the other expansions most recent first)",
    "R-LOC-PROPAGATED": "translation written for an expansion that no source claims it for, its English text being identical to the one it translates, in the same lineage (D21)",
    "R-LOC-FL-SHOWN": "first-level text of an expansion whose English text there is empty (or, quest objective, whose goal row is absent there while the quest exists), anchored by D54 to the English text of other expansions: written for that expansion too, as its core shows it in place of the empty English text (D58, D59; per expansion)",
    "R-LOC-GOAL-KEPT": "quest objective translated for a slot without goal row in any expansion (no English objective) by the first level of an expansion where the quest exists: kept for that expansion only, as its core loads it with the quest and sends it in SMSG_QUEST_QUERY_RESPONSE (D59; identity, per kept expansion)",
    "R-GOSSIP-OR": "gossip_menu rows that differ only by the dropped script_id merged with an OR condition (synthetic condition)",
    "R-GOSSIP-ORDER": "order of the texts of a gossip menu, implicit in the legacy rows (the cores keep the greatest condition_id met, else the last unconditional row loaded, primary key order), written as the list gossip_menu_text.check_order (first met wins) since the condition ids are re-allocated (D70; per row)",
}


class RuleCounter:
    """Counts rule applications by (rule, expansion, detail)."""

    def __init__(self) -> None:
        self.counts: Counter = Counter()

    def __call__(self, name: str, exp: str, n: int = 1, detail: str = "") -> None:
        if name not in RULES:
            raise KeyError(f"undeclared rule {name}")
        if n:
            self.counts[(name, exp, detail)] += n

    def total(self, name: str) -> int:
        return sum(n for (r, _, _), n in self.counts.items() if r == name)

    def write_tsv(self, path: Path) -> None:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("rule\texp\tdetail\tcount\n")
            for (r, e, d), n in sorted(self.counts.items()):
                fh.write(f"{r}\t{e}\t{d}\t{n}\n")
