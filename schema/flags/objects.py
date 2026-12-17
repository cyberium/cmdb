"""Gameobject, item and quest flag domains."""
from .model import Field, domain

VTW = "vtw"


def _all(table: str, column: str, exps: str = VTW, **kw) -> dict[str, list[Field]]:
    return {e: [Field(table, column, **kw)] for e in exps}


# --- gameobject_template --------------------------------------------------------------------------
GO_FLAGS = domain("gameobject_template.go_flags", fields=_all("gameobject_template", "flags"),
                  enums={e: ("GameObjectFlags",) for e in VTW}, prefix="GO_FLAG_",
                  client="GAMEOBJECT_FLAGS update field: stored value sent at spawn; same positions in the three clients",
                  rows="""
# sem name              v   t   w   status       meaning
0   in_use              0   0   0   mapped       In use (cannot be used again); also set at runtime
1   locked              1   1   1   mapped       Locked (needs a key / lockpicking)
2   interact_cond       2   2   2   mapped       Interaction needs a condition (quest object)
3   transport           3   3   3   mapped       Transport (elevators, boats)
4   no_interact         4   4   4   mapped       Not interactible
5   nodespawn           5   5   5   mapped       Never despawns (doors, buttons)
6   triggered           6   6   6   client_only  Triggered / summoned object (client), read by no core
7   ai_obstacle         7   7   7   client_only  AI obstacle (3.x); v/t: no enumerator, sent as is {v:- t:-}
8   freeze_animation    8   8   8   client_only  Animation frozen (3.x); v/t: no enumerator, sent as is {v:- t:-}
9   damaged             9@client_only 9@client_only 9 mapped  Destructible building damaged (3.x): also set at runtime, a template value is sent and read as is; v/t: no enumerator, sent as is {v:- t:-}
10  destroyed           10@client_only 10@client_only 10 mapped  Destructible building destroyed (3.x); v/t: no enumerator, sent as is {v:- t:-}
""" + "\n".join(f"{b}  unnamed_{b}  {b}  {b}  {b}  client_only  Bit {1 << b:#x}: no enumerator in any core, sent as is {{-}}"
                for b in range(11, 32)))
GO_EXTRA_FLAGS = domain("gameobject_template.go_extra_flags", fields=_all("gameobject_template", "ExtraFlags"),
                        enums={e: ("GameobjectExtraFlags",) for e in VTW}, prefix="GAMEOBJECT_EXTRA_FLAG_",
                        client="server only (cmangos GameobjectExtraFlags)", rows="""
0   custom_anim_on_use  0   0   0   mapped           Plays a custom animation on use
1   dynguid             1   1   1   mapped           Spawns use dynamic GUIDs (transition flag)
12  active              12  12  12  mapped           Always active (keeps its grid loaded)
-   unnamed_18          -   18  18  deprecated_noop  0x40000 on 188021 'Camp Pavilion': no enumerator in any core, read by none {-}
""")

# --- item_template --------------------------------------------------------------------------------
ITEM_CLIENT = "SMSG_ITEM_QUERY_SINGLE_RESPONSE Flags: sent as is; retail positions, stable across the three clients"
ITEM_FLAGS = domain("item_template.item_flags", fields=_all("item_template", "Flags"),
                    enums={e: ("ItemPrototypeFlags",) for e in VTW}, prefix="ITEM_FLAG_", client=ITEM_CLIENT, rows="""
# sem name                               v   t           w   status       meaning
0   no_pickup                            0   0           0   client_only  Cannot be picked up
1   conjured                             1   1           1   mapped       Conjured (deleted at logout after 15 min)
2   has_loot                             2   2           2   mapped       Openable (has a loot table)
3   heroic_tooltip                       3   3           3   client_only  Heroic tooltip (3.x data only)
4   deprecated                           4   4           4   client_only  Deprecated item
5   no_user_destroy                      5   5           5   mapped       Cannot be destroyed by the player
6   playercast                           6   6           6   client_only  Player cast (client)
7   no_equipcooldown                     7   7           7   mapped       No cooldown when equipped
8   multilootquest                       8   8           8   client_only  Multi-loot quest item
9   is_wrapper                           9   9           9   mapped       Gift wrapper
10  uses_resources                       10  10          10  client_only  Uses resources
11  multi_drop                           11  11          11  mapped       Everyone in the group may loot it (party loot)
12  itempurchase_record                  12  12          12  mapped       Refundable purchase (3.x)
13  petition                             13  13          13  client_only  Petition / charter
14  has_text                             14  14          14  client_only  Has a page text
15  no_disenchant                        15  15          15  client_only  Cannot be disenchanted
16  real_duration                        16  16          16  client_only  Duration counts in real time (client display)
17  no_creator                           17  17          17  mapped       No 'made by'
18  is_prospectable                      18  18          18  mapped       Prospectable (2.x+)
19  unique_equippable                    19  19          19  mapped       Unique-equipped
20  ignore_for_auras                     20  20          20  client_only  Ignored for auras, never set
21  ignore_default_arena_restrictions    21  21          21  mapped       Usable in arena despite the default restrictions
22  no_durability_loss                   22  22          22  client_only  No durability loss (2.x+); v: no enumerator, sent as is {v:-}
23  use_when_shapeshifted                23  23          23  client_only  Usable shapeshifted (2.x+); v: no enumerator, sent as is {v:-}
24  has_quest_glow                       24  24          24  client_only  Quest glow; t: unnamed in the 2.4.3 core, same item as WotLK (13180); v: no enumerator, sent as is {v:- t:- w:HAS_QUEST_GLOW}
25  hide_unusable_recipe                 25  25          25  client_only  Hide unusable recipe (3.x); v/t: no enumerator, sent as is {v:- t:-}
26  not_usable_in_arena                  26  26          26  client_only  Not usable in arena; t: unnamed in the 2.4.3 core, same items as WotLK (rocket boots...); v: no enumerator, sent as is {v:- t:- w:NOT_USABLE_IN_ARENA}
27  is_bound_to_account                  27@client_only 27@client_only 27  mapped  Account bound (3.x heirlooms); v/t: no enumerator, sent as is {v:- t:-}
28  no_reagent_cost                      28@client_only 28@client_only 28  mapped  No reagent cost (3.x); v/t: no enumerator, sent as is {v:- t:-}
29  is_millable                          29@client_only 29@client_only 29  mapped  Millable (3.x); v/t: no enumerator, sent as is {v:- t:-}
30  report_to_guild_chat                 30  30          30  client_only  Report to guild chat, never set; v/t: no enumerator, sent as is {v:- t:-}
31  no_progressive_loot                  31  31          31  client_only  No progressive loot, never set; v/t: no enumerator, sent as is {v:- t:-}
""")
_F2 = ("faction_horde faction_alliance dont_ignore_buy_price classify_as_caster classify_as_physical "
       "everyone_can_roll_need no_trade_bind_on_acquire can_trade_bind_on_acquire can_only_roll_greed caster_weapon "
       "delete_on_login internal_item no_vendor_value show_before_discovered override_gold_cost "
       "ignore_default_rated_bg_restrictions not_usable_in_rated_bg bnet_account_trade_ok confirm_before_use "
       "reevaluate_bonding_on_transform no_transform_on_charge_depletion no_alter_item_visual "
       "no_source_for_item_visual ignore_quality_for_item_visual_source no_durability role_tank role_healer role_damage "
       "can_drop_in_challenge_mode never_stack_in_loot_ui disenchant_to_loot_table used_in_a_tradeskill").split()
_F2_MAPPED = {"faction_horde", "faction_alliance", "dont_ignore_buy_price", "can_only_roll_greed"}
ITEM_FLAGS_2 = domain("item_template.item_flags_2", fields={"w": [Field("item_template", "Flags2")]},
                      enums={"w": ("ItemPrototypeFlags2",)}, prefix="ITEM_FLAG2_",
                      client="SMSG_ITEM_QUERY_SINGLE_RESPONSE Flags2 (3.3.5a only; no column before)",
                      rows="\n".join(f"{b} {n} - - {b} {'mapped' if n in _F2_MAPPED else 'client_only'} Retail Flags2 {n.upper()}"
                                     for b, n in enumerate(_F2)))
ITEM_EXTRA_FLAGS = domain("item_template.item_extra_flags", fields=_all("item_template", "ExtraFlags"),
                          enums={e: ("ItemExtraFlags",) for e in VTW}, prefix="ITEM_EXTRA_",
                          client="server only (cmangos ItemExtraFlags)", rows="""
0  real_time_duration   0  0  0  mapped  Duration decreases in real time (also offline)
1  ignore_quest_status  1  1  1  mapped  Drops whatever the quest status
""")
# 1.12: BagFamily is one ItemBagFamily.dbc id; 2.x+: a mask, bit (id - 1). Same DBC ids.
BAG_FAMILY = domain("item_template.bag_family",
                    fields={"v": [Field("item_template", "BagFamily", kind="enum")],
                            "t": [Field("item_template", "BagFamily", signed=True)],
                            "w": [Field("item_template", "BagFamily", signed=True)]},
                    enums={"v": ("BagFamily",), "t": ("BagFamilyMask",), "w": ("BagFamilyMask",)},
                    prefix="BAG_FAMILY_MASK_",
                    client="SMSG_ITEM_QUERY_SINGLE_RESPONSE BagFamily: v sends one id, t/w a mask (bit id - 1; MEDIUMINT read as "
                           "uint32: a negative value sets bits 23..31)",
                    rows="""
# sem name                   v           t           w    status       meaning
0   arrows                   1           0           0    mapped       Arrows (quivers) {v:BAG_FAMILY_ARROWS}
1   bullets                  2           1           1    mapped       Bullets (ammo pouches) {v:BAG_FAMILY_BULLETS}
2   soul_shards              3           2           2    mapped       Soul shards {v:BAG_FAMILY_SOUL_SHARDS}
3   leatherworking_supp      4@client_only 3         3    mapped       Leatherworking supplies (2.x+); v: id 4 named BAG_FAMILY_UNKNOWN1, read by no 1.12 code, sent as is {v:BAG_FAMILY_UNKNOWN1}
4   inscription_supp         5@client_only 4@client_only 4  mapped     Inscription supplies (3.x); v: id 5 (BAG_FAMILY_UNKNOWN2), t: bit 4, read by no code before 3.x, sent as is {v:BAG_FAMILY_UNKNOWN2}
5   herbs                    6           5           5    mapped       Herbs {v:BAG_FAMILY_HERBS}
6   enchanting_supp          7           6           6    mapped       Enchanting supplies {v:BAG_FAMILY_ENCHANTING_SUPP}
7   engineering_supp         8           7           7    mapped       Engineering supplies {v:BAG_FAMILY_ENGINEERING_SUPP}
8   keys                     9           8           8    mapped       Keys (keyring) {v:BAG_FAMILY_KEYS}
9   gems                     -           9           9    mapped       Gems (2.x+)
10  mining_supp              -           10          10   mapped       Mining supplies (2.x+)
11  soulbound_equipment      -           11          11   client_only  Soulbound equipment
12  vanity_pets              -           12          12   client_only  Vanity pets
13  currency_tokens          -           13          13   mapped       Currency tokens (3.x currency tab)
14  quest_items              -           14          14   client_only  Quest items
""" + "\n".join(f"{b}  unnamed_{b}  -  {b}  {b}  client_only  2.4.3+ mask bit {1 << b:#x}: no enumerator in any core, sent as is {{-}}"
                for b in range(15, 32)))

# --- quest_template ---------------------------------------------------------------------------------
QUEST_FLAGS = domain("quest_template.quest_flags", fields=_all("quest_template", "QuestFlags"),
                     enums={e: ("QuestFlags",) for e in VTW}, prefix="QUEST_FLAGS_",
                     client="SMSG_QUEST_QUERY_RESPONSE / quest giver details: sent as is; retail positions, stable across the "
                            "three clients", rows="""
# sem name                v   t   w   status       meaning
0   stay_alive            0   0   0   mapped       Failed on death
1   party_accept          1   1   1   mapped       Escort: the party is asked to accept it
2   exploration           2   2   2   client_only  Exploration quest (client)
3   sharable              3   3   3   mapped       Can be shared
4   unnamed_4             4   4   4   client_only  Bit 0x10: no enumerator in any core, sent as is {-}
5   epic                  5   5   5   client_only  Epic (client)
6   raid                  6   6   6   mapped       Raid quest
7   tbc                   7   7   7   client_only  Available only with the TBC expansion (client); v: no enumerator, sent as is {v:-}
8   no_money_from_xp      8   8   8   mapped       No money instead of XP at max level
9   hidden_rewards        9   9   9   mapped       Rewards hidden until completion
10  auto_rewarded         10  10  10  mapped       Rewarded automatically (no turn-in)
11  tbc_races             11  11  11  client_only  TBC races only, never set; v: no enumerator, sent as is {v:-}
12  daily                 12@client_only 12 12 mapped  Daily quest (2.x+); v: no enumerator, sent as is {v:-}
13  flags_pvp             13@client_only 13 13 mapped  Sets the player PvP while active; v: no enumerator, sent as is {v:-}
14  unavailable           14  14  14  client_only  Unavailable (not yet implemented by Blizzard); v: no enumerator, sent as is {v:-}
15  weekly                15  15  15  mapped       Weekly quest (declared by the 1.12 core too, never set there)
16  autocomplete          -   -   16  mapped       Auto-complete (3.x)
17  display_in_tracker    -   -   17  client_only  Shown in the quest tracker (3.x)
18  obj_text              -   -   18  client_only  Uses the objective text (3.x)
19  auto_accept           -   -   19  mapped       Auto-accept (3.x)
""" + "\n".join(f"{b}  unnamed_{b}  -  -  {b}  client_only  3.3.5a bit {1 << b:#x}: no enumerator in any core, sent as is {{-}}"
                for b in range(20, 24)))
QUEST_SPECIAL_FLAGS = domain("quest_template.quest_special_flags", fields=_all("quest_template", "SpecialFlags"),
                             enums={e: ("QuestSpecialFlags",) for e in VTW}, prefix="QUEST_SPECIAL_FLAG_",
                             client="server only (cmangos QuestSpecialFlags; the runtime bits move between cores)",
                             rows="""
# sem name                  v   t   w   status    meaning
0   repeatable              0   0   0   mapped    Repeatable
1   exploration_or_event    1   1   1   mapped    Completed by an area trigger or a script event
2   monthly                 -   2   2   mapped    Monthly reset (2.x+ cores)
3   dungeon_finder_quest    -   -   3   mapped    Dungeon finder quest (WotLK core)
4   deliver                 3   3   4   mapped    Has items to deliver: OR-ed at load from the objectives; a base value is kept (only logged above QUEST_SPECIAL_FLAG_DB_ALLOWED) and read
5   speakto                 4   4   5   mapped    Has creatures/objects to talk to: OR-ed at load; a base value is kept and read
6   kill_or_cast            5   5   6   mapped    Has creatures/objects to kill or cast on: OR-ed at load; a base value is kept and read
7   timed                   6   6   7   mapped    Has a time limit: OR-ed at load from LimitTime; a base value is kept and read (no timer: never completable)
8   player_kill             -   -   8   derived   Has players to kill (computed at load) {w:QUEST_SPECIAL_FLAGS_PLAYER_KILL}
""")

DOMAINS = [GO_FLAGS, GO_EXTRA_FLAGS, ITEM_FLAGS, ITEM_FLAGS_2, ITEM_EXTRA_FLAGS, BAG_FAMILY, QUEST_FLAGS, QUEST_SPECIAL_FLAGS]
