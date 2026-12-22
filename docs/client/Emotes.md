# Emotes (game client file)

`Emotes.dbc` is a file of the game client, not of the database. It lists the animations a creature or a player can play: talk, bow, wave, sit, dance, work… Some play once; others last until another one replaces them, like a creature that keeps working at an anvil. The database only stores the number of an animation.

**Used by:**

- [`creature_template.emote_id`](../tables/creature_template.md#look), [`creature_spawn_addon.emote_id`](../tables/creature.md#creature_spawn_addon): animation played in a loop.
- [`broadcast_text_version.emote_id_1` to `emote_id_3`](../tables/broadcast_text.md#emotes-and-sound), and [`emotes_id`](../tables/broadcast_text.md#not-used-by-the-servers), which the servers do not use.
- [`creature_quest_greeting.emote_id`](../tables/creature_quest_greeting.md#creature_quest_greeting), [`gameobject_quest_greeting.emote_id`](../tables/creature_quest_greeting.md#gameobject_quest_greeting).
- [`quest_emote.emote_id`](../tables/quest_template.md#quest_emote).

0 = none.

## What a row holds

| Field | Meaning |
|---|---|
| ID | The number stored in the database. |
| EmoteSlashCommand | Name of the animation, for humans. Names starting with `ONESHOT_` are played once and names starting with `STATE_` last, with rare exceptions (see the kinds below). |
| AnimID | The animation of the model that is played: a row of the client file `AnimationData`. |
| EmoteSpecProc | 0 = played once. 1 or 2 = it lasts: the servers keep it as the unit's lasting emote until another one replaces it. |
| EmoteSpecProcParam | Set on a few lasting animations only (sit, sleep, kneel, dead…). The servers do not read it. |
| EventSoundID | Sound played with it: a row of [SoundEntries](SoundEntries.md). 0 = none. |

## The animations

The file has 78 rows in Vanilla 1.12.1, 117 in TBC 2.4.3, 175 in WotLK 3.3.5a. Kind: "once" or "lasting", from EmoteSpecProc.

| ID | Vanilla 1.12.1 | TBC 2.4.3 | WotLK 3.3.5a | Kind |
|---|---|---|---|---|
| 0 | `ONESHOT_NONE` | `ONESHOT_NONE` | `ONESHOT_NONE` | once |
| 1 | `ONESHOT_TALK(DNR)` | `ONESHOT_TALK(DNR)` | `ONESHOT_TALK(DNR)` | once |
| 2 | `ONESHOT_BOW` | `ONESHOT_BOW` | `ONESHOT_BOW` | once |
| 3 | `ONESHOT_WAVE(DNR)` | `ONESHOT_WAVE(DNR)` | `ONESHOT_WAVE(DNR)` | once |
| 4 | `ONESHOT_CHEER(DNR)` | `ONESHOT_CHEER(DNR)` | `ONESHOT_CHEER(DNR)` | once |
| 5 | `ONESHOT_EXCLAMATION(DNR)` | `ONESHOT_EXCLAMATION(DNR)` | `ONESHOT_EXCLAMATION(DNR)` | once |
| 6 | `ONESHOT_QUESTION` | `ONESHOT_QUESTION` | `ONESHOT_QUESTION` | once |
| 7 | `ONESHOT_EAT` | `ONESHOT_EAT` | `ONESHOT_EAT` | once |
| 10 | `STATE_DANCE` | `STATE_DANCE` | `STATE_DANCE` | lasting |
| 11 | `ONESHOT_LAUGH` | `ONESHOT_LAUGH` | `ONESHOT_LAUGH` | once |
| 12 | `STATE_SLEEP` | `STATE_SLEEP` | `STATE_SLEEP` | lasting |
| 13 | `STATE_SIT` | `STATE_SIT` | `STATE_SIT` | lasting |
| 14 | `ONESHOT_RUDE(DNR)` | `ONESHOT_RUDE(DNR)` | `ONESHOT_RUDE(DNR)` | once |
| 15 | `ONESHOT_ROAR(DNR)` | `ONESHOT_ROAR(DNR)` | `ONESHOT_ROAR(DNR)` | once |
| 16 | `ONESHOT_KNEEL` | `ONESHOT_KNEEL` | `ONESHOT_KNEEL` | once |
| 17 | `ONESHOT_KISS` | `ONESHOT_KISS` | `ONESHOT_KISS` | once |
| 18 | `ONESHOT_CRY` | `ONESHOT_CRY` | `ONESHOT_CRY` | once |
| 19 | `ONESHOT_CHICKEN` | `ONESHOT_CHICKEN` | `ONESHOT_CHICKEN` | once |
| 20 | `ONESHOT_BEG` | `ONESHOT_BEG` | `ONESHOT_BEG` | once |
| 21 | `ONESHOT_APPLAUD` | `ONESHOT_APPLAUD` | `ONESHOT_APPLAUD` | once |
| 22 | `ONESHOT_SHOUT(DNR)` | `ONESHOT_SHOUT(DNR)` | `ONESHOT_SHOUT(DNR)` | once |
| 23 | `ONESHOT_FLEX` | `ONESHOT_FLEX` | `ONESHOT_FLEX` | once |
| 24 | `ONESHOT_SHY(DNR)` | `ONESHOT_SHY(DNR)` | `ONESHOT_SHY(DNR)` | once |
| 25 | `ONESHOT_POINT(DNR)` | `ONESHOT_POINT(DNR)` | `ONESHOT_POINT(DNR)` | once |
| 26 | `STATE_STAND` | `STATE_STAND` | `STATE_STAND` | lasting |
| 27 | `STATE_READYUNARMED` | `STATE_READYUNARMED` | `STATE_READYUNARMED` | lasting |
| 28 | `STATE_WORK` | `STATE_WORK_SHEATHED` | `STATE_WORK_SHEATHED` | lasting |
| 29 | `STATE_POINT(DNR)` | `STATE_POINT(DNR)` | `STATE_POINT(DNR)` | lasting |
| 30 | `STATE_NONE` | `STATE_NONE` | `STATE_NONE` | lasting |
| 33 | `ONESHOT_WOUND` | `ONESHOT_WOUND` | `ONESHOT_WOUND` | once |
| 34 | `ONESHOT_WOUNDCRITICAL` | `ONESHOT_WOUNDCRITICAL` | `ONESHOT_WOUNDCRITICAL` | once |
| 35 | `ONESHOT_ATTACKUNARMED` | `ONESHOT_ATTACKUNARMED` | `ONESHOT_ATTACKUNARMED` | once |
| 36 | `ONESHOT_ATTACK1H` | `ONESHOT_ATTACK1H` | `ONESHOT_ATTACK1H` | once |
| 37 | `ONESHOT_ATTACK2HTIGHT` | `ONESHOT_ATTACK2HTIGHT` | `ONESHOT_ATTACK2HTIGHT` | once |
| 38 | `ONESHOT_ATTACK2HLOOSE` | `ONESHOT_ATTACK2HLOOSE` | `ONESHOT_ATTACK2HLOOSE` | once |
| 39 | `ONESHOT_PARRYUNARMED` | `ONESHOT_PARRYUNARMED` | `ONESHOT_PARRYUNARMED` | once |
| 43 | `ONESHOT_PARRYSHIELD` | `ONESHOT_PARRYSHIELD` | `ONESHOT_PARRYSHIELD` | once |
| 44 | `ONESHOT_READYUNARMED` | `ONESHOT_READYUNARMED` | `ONESHOT_READYUNARMED` | once |
| 45 | `ONESHOT_READY1H` | `ONESHOT_READY1H` | `ONESHOT_READY1H` | once |
| 48 | `ONESHOT_READYBOW` | `ONESHOT_READYBOW` | `ONESHOT_READYBOW` | once |
| 50 | `ONESHOT_SPELLPRECAST` | `ONESHOT_SPELLPRECAST` | `ONESHOT_SPELLPRECAST` | once |
| 51 | `ONESHOT_SPELLCAST` | `ONESHOT_SPELLCAST` | `ONESHOT_SPELLCAST` | once |
| 53 | `ONESHOT_BATTLEROAR` | `ONESHOT_BATTLEROAR` | `ONESHOT_BATTLEROAR` | once |
| 54 | `ONESHOT_SPECIALATTACK1H` | `ONESHOT_SPECIALATTACK1H` | `ONESHOT_SPECIALATTACK1H` | once |
| 60 | `ONESHOT_KICK` | `ONESHOT_KICK` | `ONESHOT_KICK` | once |
| 61 | `ONESHOT_ATTACKTHROWN` | `ONESHOT_ATTACKTHROWN` | `ONESHOT_ATTACKTHROWN` | once |
| 64 | `STATE_STUN` | `STATE_STUN` | `STATE_STUN` | lasting |
| 65 | `STATE_DEAD` | `STATE_DEAD` | `STATE_DEAD` | lasting |
| 66 | `ONESHOT_SALUTE` | `ONESHOT_SALUTE` | `ONESHOT_SALUTE` | once |
| 68 | `STATE_KNEEL` | `STATE_KNEEL` | `STATE_KNEEL` | lasting |
| 69 | `STATE_USESTANDING` | `STATE_USESTANDING` | `STATE_USESTANDING` | lasting |
| 70 | `ONESHOT_WAVE_NOSHEATHE` | `ONESHOT_WAVE_NOSHEATHE` | `ONESHOT_WAVE_NOSHEATHE` | once |
| 71 | `ONESHOT_CHEER_NOSHEATHE` | `ONESHOT_CHEER_NOSHEATHE` | `ONESHOT_CHEER_NOSHEATHE` | once |
| 92 | `ONESHOT_EAT_NOSHEATHE` | `ONESHOT_EAT_NOSHEATHE` | `ONESHOT_EAT_NOSHEATHE` | once |
| 93 | `STATE_STUN_NOSHEATHE` | `STATE_STUN_NOSHEATHE` | `STATE_STUN_NOSHEATHE` | lasting |
| 94 | `ONESHOT_DANCE` | `ONESHOT_DANCE` | `ONESHOT_DANCE` | once |
| 113 | `ONESHOT_SALUTE_NOSHEATH` | `ONESHOT_SALUTE_NOSHEATH` | `ONESHOT_SALUTE_NOSHEATH` | once |
| 133 | `STATE_USESTANDING_NOSHEATHE` | `STATE_USESTANDING_NOSHEATHE` | `STATE_USESTANDING_NOSHEATHE` | lasting |
| 153 | `ONESHOT_LAUGH_NOSHEATHE` | `ONESHOT_LAUGH_NOSHEATHE` | `ONESHOT_LAUGH_NOSHEATHE` | once |
| 173 | `STATE_WORK_NOSHEATHE` | `STATE_WORK` | `STATE_WORK` | lasting |
| 193 | `STATE_SPELLPRECAST` | `STATE_SPELLPRECAST` | `STATE_SPELLPRECAST` | lasting |
| 213 | `ONESHOT_READYRIFLE` | `ONESHOT_READYRIFLE` | `ONESHOT_READYRIFLE` | once |
| 214 | `STATE_READYRIFLE` | `STATE_READYRIFLE` | `STATE_READYRIFLE` | lasting |
| 233 | `STATE_WORK_NOSHEATHE_MINING` | `STATE_WORK_MINING` | `STATE_WORK_MINING` | lasting |
| 234 | `STATE_WORK_NOSHEATHE_CHOPWOOD` | `STATE_WORK_CHOPWOOD` | `STATE_WORK_CHOPWOOD` | lasting |
| 253 | `zzOLDONESHOT_LIFTOFF` | `STATE_APPLAUD` | `STATE_APPLAUD` | once (Vanilla), lasting (TBC), lasting (WotLK) |
| 254 | `ONESHOT_LIFTOFF` | `ONESHOT_LIFTOFF` | `ONESHOT_LIFTOFF` | once |
| 273 | `ONESHOT_YES(DNR)` | `ONESHOT_YES(DNR)` | `ONESHOT_YES(DNR)` | once |
| 274 | `ONESHOT_NO(DNR)` | `ONESHOT_NO(DNR)` | `ONESHOT_NO(DNR)` | once |
| 275 | `ONESHOT_TRAIN(DNR)` | `ONESHOT_TRAIN(DNR)` | `ONESHOT_TRAIN(DNR)` | once |
| 293 | `ONESHOT_LAND` | `ONESHOT_LAND` | `ONESHOT_LAND` | once |
| 313 | `STATE_AT_EASE` | `STATE_AT_EASE` | `STATE_AT_EASE` | lasting |
| 333 | `STATE_READY1H` | `STATE_READY1H` | `STATE_READY1H` | lasting |
| 353 | `STATE_SPELLKNEELSTART` | `STATE_SPELLKNEELSTART` | `STATE_SPELLKNEELSTART` | lasting |
| 373 | `STATE_SUBMERGED` | `STATE_SUBMERGED` | `STAND_STATE_SUBMERGED` | lasting |
| 374 | `ONESHOT_SUBMERGE` | `ONESHOT_SUBMERGE` | `ONESHOT_SUBMERGE` | once |
| 375 | `STATE_READY2H` | `STATE_READY2H` | `STATE_READY2H` | lasting |
| 376 | `STATE_READYBOW` | `STATE_READYBOW` | `STATE_READYBOW` | lasting |
| 377 | — | `ONESHOT_MOUNTSPECIAL` | `ONESHOT_MOUNTSPECIAL` | once |
| 378 | — | `STATE_TALK` | `STATE_TALK` | lasting |
| 379 | — | `STATE_FISHING` | `STATE_FISHING` | lasting |
| 380 | — | `ONESHOT_FISHING` | `ONESHOT_FISHING` | once |
| 381 | — | `ONESHOT_LOOT` | `ONESHOT_LOOT` | once |
| 382 | — | `STATE_WHIRLWIND` | `STATE_WHIRLWIND` | lasting |
| 383 | — | `STATE_DROWNED` | `STATE_DROWNED` | lasting |
| 384 | — | `STATE_HOLD_BOW` | `STATE_HOLD_BOW` | lasting |
| 385 | — | `STATE_HOLD_RIFLE` | `STATE_HOLD_RIFLE` | lasting |
| 386 | — | `STATE_HOLD_THROWN` | `STATE_HOLD_THROWN` | once (TBC), lasting (WotLK) |
| 387 | — | `ONESHOT_DROWN` | `ONESHOT_DROWN` | once |
| 388 | — | `ONESHOT_STOMP` | `ONESHOT_STOMP` | once |
| 389 | — | `ONESHOT_ATTACKOFF` | `ONESHOT_ATTACKOFF` | once |
| 390 | — | `ONESHOT_ATTACKOFFPIERCE` | `ONESHOT_ATTACKOFFPIERCE` | once |
| 391 | — | `STATE_ROAR` | `STATE_ROAR` | lasting |
| 392 | — | `STATE_LAUGH` | `STATE_LAUGH` | lasting |
| 393 | — | `ONESHOT_CREATURE_SPECIAL` | `ONESHOT_CREATURE_SPECIAL` | once |
| 394 | — | `ONESHOT_JUMPLANDRUN` | `ONESHOT_JUMPLANDRUN` | once |
| 395 | — | `ONESHOT_JUMPEND` | `ONESHOT_JUMPEND` | once |
| 396 | — | `ONESHOT_TALK_NOSHEATHE` | `ONESHOT_TALK_NOSHEATHE` | once |
| 397 | — | `ONESHOT_POINT_NOSHEATHE` | `ONESHOT_POINT_NOSHEATHE` | once |
| 398 | — | `STATE_CANNIBALIZE` | `STATE_CANNIBALIZE` | lasting |
| 399 | — | `ONESHOT_JUMPSTART` | `ONESHOT_JUMPSTART` | once |
| 400 | — | `STATE_DANCESPECIAL` | `STATE_DANCESPECIAL` | lasting |
| 401 | — | `ONESHOT_DANCESPECIAL` | `ONESHOT_DANCESPECIAL` | once |
| 402 | — | `ONESHOT_CUSTOMSPELL01` | `ONESHOT_CUSTOMSPELL01` | once |
| 403 | — | `ONESHOT_CUSTOMSPELL02` | `ONESHOT_CUSTOMSPELL02` | once |
| 404 | — | `ONESHOT_CUSTOMSPELL03` | `ONESHOT_CUSTOMSPELL03` | once |
| 405 | — | `ONESHOT_CUSTOMSPELL04` | `ONESHOT_CUSTOMSPELL04` | once |
| 406 | — | `ONESHOT_CUSTOMSPELL05` | `ONESHOT_CUSTOMSPELL05` | once |
| 407 | — | `ONESHOT_CUSTOMSPELL06` | `ONESHOT_CUSTOMSPELL06` | once |
| 408 | — | `ONESHOT_CUSTOMSPELL07` | `ONESHOT_CUSTOMSPELL07` | once |
| 409 | — | `ONESHOT_CUSTOMSPELL08` | `ONESHOT_CUSTOMSPELL08` | once |
| 410 | — | `ONESHOT_CUSTOMSPELL09` | `ONESHOT_CUSTOMSPELL09` | once |
| 411 | — | `ONESHOT_CUSTOMSPELL10` | `ONESHOT_CUSTOMSPELL10` | once |
| 412 | — | `STATE_EXCLAIM` | `STATE_EXCLAIM` | lasting |
| 413 | — | — | `STATE_DANCE_CUSTOM` | lasting |
| 415 | — | `STATE_SIT_CHAIR_MED` | `STATE_SIT_CHAIR_MED` | lasting |
| 416 | — | — | `STATE_CUSTOM_SPELL_01` | lasting |
| 417 | — | — | `STATE_CUSTOM_SPELL_02` | lasting |
| 418 | — | — | `STATE_EAT` | lasting |
| 419 | — | — | `STATE_CUSTOM_SPELL_04` | lasting |
| 420 | — | — | `STATE_CUSTOM_SPELL_03` | lasting |
| 421 | — | — | `STATE_CUSTOM_SPELL_05` | lasting |
| 422 | — | `STATE_SPELLEFFECT_HOLD` | `STATE_SPELLEFFECT_HOLD` | lasting |
| 423 | — | `STATE_EAT_NO_SHEATHE` | `STATE_EAT_NO_SHEATHE` | lasting |
| 424 | — | — | `STATE_MOUNT` | lasting |
| 425 | — | — | `STATE_READY2HL` | lasting |
| 426 | — | — | `STATE_SIT_CHAIR_HIGH` | lasting |
| 427 | — | — | `STATE_FALL` | lasting |
| 428 | — | — | `STATE_LOOT` | lasting |
| 429 | — | — | `STATE_SUBMERGED` | lasting |
| 430 | — | — | `ONESHOT_COWER(DNR)` | once |
| 431 | — | — | `STATE_COWER` | lasting |
| 432 | — | — | `ONESHOT_USESTANDING` | once |
| 433 | — | — | `STATE_STEALTH_STAND` | lasting |
| 434 | — | — | `ONESHOT_OMNICAST_GHOUL (W/SOUND` | once |
| 435 | — | — | `ONESHOT_ATTACKBOW` | once |
| 436 | — | — | `ONESHOT_ATTACKRIFLE` | once |
| 437 | — | — | `STATE_SWIM_IDLE` | lasting |
| 438 | — | — | `STATE_ATTACK_UNARMED` | lasting |
| 439 | — | — | `ONESHOT_SPELLCAST (W/SOUND)` | once |
| 440 | — | — | `ONESHOT_DODGE` | once |
| 441 | — | — | `ONESHOT_PARRY1H` | once |
| 442 | — | — | `ONESHOT_PARRY2H` | once |
| 443 | — | — | `ONESHOT_PARRY2HL` | once |
| 444 | — | — | `STATE_FLYFALL` | lasting |
| 445 | — | — | `ONESHOT_FLYDEATH` | once |
| 446 | — | — | `STATE_FLY_FALL` | lasting |
| 447 | — | — | `ONESHOT_FLY_SIT_GROUND_DOWN` | once |
| 448 | — | — | `ONESHOT_FLY_SIT_GROUND_UP` | once |
| 449 | — | — | `ONESHOT_EMERGE` | once |
| 450 | — | — | `ONESHOT_DRAGONSPIT` | once |
| 451 | — | — | `STATE_SPECIALUNARMED` | lasting |
| 452 | — | — | `ONESHOT_FLYGRAB` | once |
| 453 | — | — | `STATE_FLYGRABCLOSED` | lasting |
| 454 | — | — | `ONESHOT_FLYGRABTHROWN` | once |
| 455 | — | — | `STATE_FLY_SIT_GROUND` | lasting |
| 456 | — | — | `STATE_WALKBACKWARDS` | lasting |
| 457 | — | — | `ONESHOT_FLYTALK` | once |
| 458 | — | — | `ONESHOT_FLYATTACK1H` | once |
| 459 | — | — | `STATE_CUSTOMSPELL08` | lasting |
| 460 | — | — | `ONESHOT_FLY_DRAGONSPIT` | once |
| 461 | — | — | `STATE_SIT_CHAIR_LOW` | lasting |
| 462 | — | — | `ONE_SHOT_STUN` | once |
| 463 | — | — | `ONESHOT_SPELLCAST_OMNI` | once |
| 465 | — | — | `STATE_READYTHROWN` | lasting |
| 466 | — | — | `ONESHOT_WORK_CHOPWOOD` | once |
| 467 | — | — | `ONESHOT_WORK_MINING` | once |
| 468 | — | — | `STATE_SPELL_CHANNEL_OMNI` | lasting |
| 469 | — | — | `STATE_SPELL_CHANNEL_DIRECTED` | lasting |
| 470 | — | — | `STAND_STATE_NONE` | lasting |
| 471 | — | — | `STATE_READYJOUST` | lasting |
| 473 | — | — | `STATE_STRANGULATE` | lasting |
| 474 | — | — | `STATE_READYSPELLOMNI` | lasting |
| 475 | — | — | `STATE_HOLD_JOUST` | lasting |
| 476 | — | — | `ONESHOT_CRY (JAINA PROUDMOORE ONLY)` | once |

Field names: [WoWDBDefs, Emotes](https://github.com/wowdev/WoWDBDefs/blob/master/definitions/Emotes.dbd).
