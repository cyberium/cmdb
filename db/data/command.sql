-- cmdb data: command (name, expansion_mask, security, help)
INSERT INTO command VALUES ('account', 7, 0, 'Syntax: .account

Display the access level of your account.');
INSERT INTO command VALUES ('account characters', 1, 3, 'Syntax: .account characters [#accountId|$accountName]

Displays a list of all characters for an account either by provided #accountId or $accountName, or the account of a selected player.');
INSERT INTO command VALUES ('account characters', 6, 3, 'Syntax: .account characters [#accountId|$accountName]

Show list all characters for account selected by provided #accountId or $accountName, or for selected player in game.');
INSERT INTO command VALUES ('account create', 1, 4, 'Syntax: .account create $username $password

Create an account with given $username and $password.');
INSERT INTO command VALUES ('account create', 6, 4, 'Syntax: .account create $account $password [$expansion]

Create account and set password to it. Optionally, you may also set another expansion for this account than the defined default value.');
INSERT INTO command VALUES ('account delete', 1, 4, 'Syntax: .account delete $username

Delete the account with given $username.');
INSERT INTO command VALUES ('account delete', 6, 4, 'Syntax: .account delete $account

Delete account with all characters.');
INSERT INTO command VALUES ('account lock', 1, 0, 'Syntax: .account lock [on|off]

Restrict logins to an account from the current IP address, or remove the restriction if active.');
INSERT INTO command VALUES ('account lock', 6, 0, 'Syntax: .account lock [on|off]

Allow login from account only from current used IP or remove this requirement.');
INSERT INTO command VALUES ('account onlinelist', 1, 4, 'Syntax: .account onlinelist

Displays a list of accounts currently active.');
INSERT INTO command VALUES ('account onlinelist', 6, 4, 'Syntax: .account onlinelist

Show list of online accounts.');
INSERT INTO command VALUES ('account password', 1, 0, 'Syntax: .account password $old_password $new_password $new_password

Change your accounts password from given $old_password to $new_password.');
INSERT INTO command VALUES ('account password', 6, 0, 'Syntax: .account password $old_password $new_password $new_password

Change your account password.');
INSERT INTO command VALUES ('account set addon', 1, 3, 'Syntax: .account set addon [#accountId|$accountName] #addon

Set the allowed expansion for a given account ID, username or selected characters account. Allowed values are 0 for vanilla, 1 for The Burning Crusade, and 2 for Wrath of the Lich King.');
INSERT INTO command VALUES ('account set addon', 6, 3, 'Syntax: .account set addon [#accountId|$accountName] #addon

Set user (possible targeted) expansion addon level allowed. Addon values: 0 - normal, 1 - tbc, 2 - wotlk.');
INSERT INTO command VALUES ('account set gmlevel', 1, 4, 'Syntax: .account set gmlevel [#accountId|$accountName] #level

Set the access level for a given account ID, username or the account of a targeted character.

#level may range from 0 to 3.');
INSERT INTO command VALUES ('account set gmlevel', 6, 4, 'Syntax: .account set gmlevel [#accountId|$accountName] #level

Set the security level for targeted player (can''t be used at self) or for #accountId or $accountName to a level of #level.

#level may range from 0 to 3.');
INSERT INTO command VALUES ('account set password', 1, 4, 'Syntax: .account set password (#accountId|$accountName) $password $password

Change the accounts password for an account ID or username to $password.');
INSERT INTO command VALUES ('account set password', 6, 4, 'Syntax: .account set password (#accountId|$accountName) $password $password

Set password for account.');
INSERT INTO command VALUES ('achievement', 4, 3, 'Syntax: .achievement $playername #achivementid

Show state achievment #achivmentid (can be shift link) and list of achievement criteria with progress data for selected player in game or by player name.');
INSERT INTO command VALUES ('achievement add', 4, 3, 'Syntax: .achievement add $playername #achivementid

Complete achievement and all it''s criteria for selected player in game or by player name. Command can''t be used for counter achievements.');
INSERT INTO command VALUES ('achievement criteria add', 4, 3, 'Syntax: .achievement criteria add $playername #criteriaid #change

Increase progress for non-completed criteria at #change for selected player in game or by player name. If #chnage not provided then non-counter criteria progress set to completed state. For counter criteria increased at 1.');
INSERT INTO command VALUES ('achievement criteria remove', 4, 3, 'Syntax: .achievement criteria remove $playername #criteriaid #change

ecrease progress for criteria at #change for selected player in game or by player name. If #chnage not provided then criteria progress reset to 0.');
INSERT INTO command VALUES ('achievement remove', 4, 3, 'Syntax: .achievement remove $playername #achivementid

Remove complete state for achievement #achivmentid and reset all achievement''s criteria for selected player in game or by player name. Also command can be used for reset counter achievements.');
INSERT INTO command VALUES ('additem', 1, 3, 'Syntax: .additem #itemid/[#itemname]/#shift-click-item-link #itemcountAdds the specified number of items of id #itemid (or exact (!) name $itemname in brackets, or link created by shift-click at item in inventory or recipe) to your or selected character inventory. If #itemcount is omitted, only one item will be added..');
INSERT INTO command VALUES ('additem', 6, 3, 'Syntax: .additem #itemid/[#itemname]/#shift-click-item-link #itemcount

Adds the specified number of items of id #itemid (or exact (!) name $itemname in brackets, or link created by shift-click at item in inventory or recipe) to your or selected character inventory. If #itemcount is omitted, only one item will be added.
.');
INSERT INTO command VALUES ('additemset', 1, 3, 'Syntax: .additemset #itemsetidAdd items from itemset of id #itemsetid to your or selected character inventory. Will add by one example each item from itemset.');
INSERT INTO command VALUES ('additemset', 6, 3, 'Syntax: .additemset #itemsetid

Add items from itemset of id #itemsetid to your or selected character inventory. Will add by one example each item from itemset.');
INSERT INTO command VALUES ('announce', 1, 1, 'Syntax: .announce $MessageToBroadcastSend a global message to all players online in chat log.');
INSERT INTO command VALUES ('announce', 6, 1, 'Syntax: .announce $MessageToBroadcast

Send a global message to all players online in chat log.');
INSERT INTO command VALUES ('auction', 7, 3, 'Syntax: .auction

Show your team auction store.');
INSERT INTO command VALUES ('auction alliance', 7, 3, 'Syntax: .auction alliance

Show alliance auction store independent from your team.');
INSERT INTO command VALUES ('auction goblin', 7, 3, 'Syntax: .auction goblin

Show goblin auction store common for all teams.');
INSERT INTO command VALUES ('auction horde', 7, 3, 'Syntax: .auction horde

Show horde auction store independent from your team.');
INSERT INTO command VALUES ('auction item', 7, 3, 'Syntax: .auction item (alliance|horde|goblin) #itemid[:#itemcount] [[[#minbid] #buyout] [short|long|verylong]

Add new item (in many stackes if amount grater stack size) to specific auction house at short|long|verylogn perios similar same settings in auction in game dialog. Created auction not have owner.');
INSERT INTO command VALUES ('aura', 1, 3, 'Syntax: .aura #spellidAdd the aura from spell #spellid to the selected Unit.');
INSERT INTO command VALUES ('aura', 6, 3, 'Syntax: .aura #spellid

Add the aura from spell #spellid to the selected Unit.');
INSERT INTO command VALUES ('ban account', 1, 3, 'Syntax: .ban account $Name $bantime $reasonBan account kick player.$bantime: negative value leads to permban, otherwise use a timestring like 4d20h3s""."');
INSERT INTO command VALUES ('ban account', 6, 3, 'Syntax: .ban account $Name $bantime $reason
Ban account kick player.
$bantime: negative value leads to permban, otherwise use a timestring like "4d20h3s".');
INSERT INTO command VALUES ('ban character', 1, 3, 'Syntax: .ban character $Name $bantime $reasonBan account and kick player.$bantime: negative value leads to permban, otherwise use a timestring like 4d20h3s""."');
INSERT INTO command VALUES ('ban character', 6, 3, 'Syntax: .ban character $Name $bantime $reason
Ban account and kick player.
$bantime: negative value leads to permban, otherwise use a timestring like "4d20h3s".');
INSERT INTO command VALUES ('ban ip', 1, 3, 'Syntax: .ban ip $Ip $bantime $reasonBan IP.$bantime: negative value leads to permban, otherwise use a timestring like 4d20h3s""."');
INSERT INTO command VALUES ('ban ip', 6, 3, 'Syntax: .ban ip $Ip $bantime $reason
Ban IP.
$bantime: negative value leads to permban, otherwise use a timestring like "4d20h3s".');
INSERT INTO command VALUES ('baninfo account', 1, 3, 'Syntax: .baninfo account $accountidWatch full information about a specific ban.');
INSERT INTO command VALUES ('baninfo account', 6, 3, 'Syntax: .baninfo account $accountid
Watch full information about a specific ban.');
INSERT INTO command VALUES ('baninfo character', 1, 3, 'Syntax: .baninfo character $charactername Watch full information about a specific ban.');
INSERT INTO command VALUES ('baninfo character', 6, 3, 'Syntax: .baninfo character $charactername 
Watch full information about a specific ban.');
INSERT INTO command VALUES ('baninfo ip', 1, 3, 'Syntax: .baninfo ip $ipWatch full information about a specific ban.');
INSERT INTO command VALUES ('baninfo ip', 6, 3, 'Syntax: .baninfo ip $ip
Watch full information about a specific ban.');
INSERT INTO command VALUES ('bank', 1, 3, 'Syntax: .bankShow your bank inventory.');
INSERT INTO command VALUES ('bank', 6, 3, 'Syntax: .bank

Show your bank inventory.');
INSERT INTO command VALUES ('banlist account', 1, 3, 'Syntax: .banlist account [$Name]Searches the banlist for a account name pattern or show full list account bans.');
INSERT INTO command VALUES ('banlist account', 6, 3, 'Syntax: .banlist account [$Name]
Searches the banlist for a account name pattern or show full list account bans.');
INSERT INTO command VALUES ('banlist character', 1, 3, 'Syntax: .banlist character $NameSearches the banlist for a character name pattern. Pattern required.');
INSERT INTO command VALUES ('banlist character', 6, 3, 'Syntax: .banlist character $Name
Searches the banlist for a character name pattern. Pattern required.');
INSERT INTO command VALUES ('banlist ip', 1, 3, 'Syntax: .banlist ip [$Ip]Searches the banlist for a IP pattern or show full list of IP bans.');
INSERT INTO command VALUES ('banlist ip', 6, 3, 'Syntax: .banlist ip [$Ip]
Searches the banlist for a IP pattern or show full list of IP bans.');
INSERT INTO command VALUES ('cast', 1, 3, 'Syntax: .cast #spellid [triggered]  Cast #spellid to selected target. If no target selected cast to self. If ''trigered'' or part provided then spell casted with triggered flag.');
INSERT INTO command VALUES ('cast', 6, 3, 'Syntax: .cast #spellid [triggered]
  Cast #spellid to selected target. If no target selected cast to self. If ''trigered'' or part provided then spell casted with triggered flag.');
INSERT INTO command VALUES ('cast back', 1, 3, 'Syntax: .cast back #spellid [triggered]  Selected target will cast #spellid to your character. If ''trigered'' or part provided then spell casted with triggered flag.');
INSERT INTO command VALUES ('cast back', 6, 3, 'Syntax: .cast back #spellid [triggered]
  Selected target will cast #spellid to your character. If ''trigered'' or part provided then spell casted with triggered flag.');
INSERT INTO command VALUES ('cast dist', 1, 3, 'Syntax: .cast dist #spellid [#dist [triggered]]  You will cast spell to pint at distance #dist. If ''trigered'' or part provided then spell casted with triggered flag. Not all spells can be casted as area spells.');
INSERT INTO command VALUES ('cast dist', 6, 3, 'Syntax: .cast dist #spellid [#dist [triggered]]
  You will cast spell to pint at distance #dist. If ''trigered'' or part provided then spell casted with triggered flag. Not all spells can be casted as area spells.');
INSERT INTO command VALUES ('cast self', 1, 3, 'Syntax: .cast self #spellid [triggered]Cast #spellid by target at target itself. If ''trigered'' or part provided then spell casted with triggered flag.');
INSERT INTO command VALUES ('cast self', 6, 3, 'Syntax: .cast self #spellid [triggered]
Cast #spellid by target at target itself. If ''trigered'' or part provided then spell casted with triggered flag.');
INSERT INTO command VALUES ('cast target', 1, 3, 'Syntax: .cast target #spellid [triggered]  Selected target will cast #spellid to his victim. If ''trigered'' or part provided then spell casted with triggered flag.');
INSERT INTO command VALUES ('cast target', 6, 3, 'Syntax: .cast target #spellid [triggered]
  Selected target will cast #spellid to his victim. If ''trigered'' or part provided then spell casted with triggered flag.');
INSERT INTO command VALUES ('channel list', 7, 1, 'Syntax: .channel list [#max] [static]

Show list of custom channels with amounts of players joined.');
INSERT INTO command VALUES ('channel static', 7, 1, 'Syntax: .channel static $channelname on|off

Enable or disable static mode for a custom channel with name $channelname. Static custom channel upon conversion acquires a set of properties identical to global channes.');
INSERT INTO command VALUES ('character achievements', 4, 2, 'Syntax: .character achievements [$player_name]

Show completed achievments for selected player or player find by $player_name.');
INSERT INTO command VALUES ('character customize', 4, 2, 'Syntax: .character customize [$name]

Mark selected in game or by $name in command character for customize at next login.');
INSERT INTO command VALUES ('character deleted delete', 7, 4, 'Syntax: .character deleted delete #guid|$name

Completely deletes the selected characters.
If $name is supplied, only characters with that string in their name will be deleted, if #guid is supplied, only the character with that GUID will be deleted.');
INSERT INTO command VALUES ('character deleted list', 7, 4, 'Syntax: .character deleted list [#guid|$name]

Shows a list with all deleted characters.
If $name is supplied, only characters with that string in their name will be selected, if #guid is supplied, only the character with that GUID will be selected.');
INSERT INTO command VALUES ('character deleted old', 7, 4, 'Syntax: .character deleted old [#keepDays]

Completely deletes all characters with deleted time longer #keepDays. If #keepDays not provided the  used value from mangosd.conf option ''CharDelete.KeepDays''. If referenced config option disabled (use 0 value) then command can''t be used without #keepDays.');
INSERT INTO command VALUES ('character deleted restore', 7, 3, 'Syntax: .character deleted restore #guid|$name [$newname] [#new account]

Restores deleted characters.
If $name is supplied, only characters with that string in their name will be restored, if $guid is supplied, only the character with that GUID will be restored.
If $newname is set, the character will be restored with that name instead of the original one. If #newaccount is set, the character will be restored to specific account character list. This works only with one character!');
INSERT INTO command VALUES ('character erase', 7, 4, 'Syntax: .character erase $name

Delete character $name. Character finally deleted in case any deleting options.');
INSERT INTO command VALUES ('character level', 1, 3, 'Syntax: .character level [$playername] [#level]Set the level of character with $playername (or the selected if not name provided) by #numberoflevels Or +1 if no #numberoflevels provided). If #numberoflevels is omitted, the level will be increase by 1. If #numberoflevels is 0, the same level will be restarted. If no character is selected and name not provided, increase your level. Command can be used for offline character. All stats and dependent values recalculated. At level decrease talents can be reset if need. Also at level decrease equipped items with greater level requirement can be lost.');
INSERT INTO command VALUES ('character level', 6, 3, 'Syntax: .character level [$playername] [#level]

Set the level of character with $playername (or the selected if not name provided) by #numberoflevels Or +1 if no #numberoflevels provided). If #numberoflevels is omitted, the level will be increase by 1. If #numberoflevels is 0, the same level will be restarted. If no character is selected and name not provided, increase your level. Command can be used for offline character. All stats and dependent values recalculated. At level decrease talents can be reset if need. Also at level decrease equipped items with greater level requirement can be lost.');
INSERT INTO command VALUES ('character rename', 1, 2, 'Syntax: .character rename [$name]Mark selected in game or by $name in command character for rename at next login.');
INSERT INTO command VALUES ('character rename', 6, 2, 'Syntax: .character rename [$name]

Mark selected in game or by $name in command character for rename at next login.');
INSERT INTO command VALUES ('character reputation', 1, 2, 'Syntax: .character reputation [$player_name]Show reputation information for selected player or player find by $player_name.');
INSERT INTO command VALUES ('character reputation', 6, 2, 'Syntax: .character reputation [$player_name]

Show reputation information for selected player or player find by $player_name.');
INSERT INTO command VALUES ('character titles', 6, 2, 'Syntax: .character titles [$player_name]

Show known titles list for selected player or player find by $player_name.');
INSERT INTO command VALUES ('combat stop', 7, 2, 'Syntax: .combatstop [$playername]
Stop combat for selected character. If selected non-player then command applied to self. If $playername provided then attempt applied to online player $playername.');
INSERT INTO command VALUES ('commands', 1, 0, 'Syntax: .commandsDisplay a list of available commands for your account level.');
INSERT INTO command VALUES ('commands', 6, 0, 'Syntax: .commands

Display a list of available commands for your account level.');
INSERT INTO command VALUES ('cooldown clear', 7, 3, 'Syntax: .cooldown clear [spell id] Remove cooldown from selected unit.');
INSERT INTO command VALUES ('cooldown clearclientside', 7, 3, 'Syntax: .cooldown clearclientside  Clear all cooldown client side only.');
INSERT INTO command VALUES ('cooldown list', 7, 3, 'Syntax: .cooldown list  Active cooldown from selected unit.');
INSERT INTO command VALUES ('damage', 1, 3, 'Syntax: .damage $damage_amount [$school [$spellid]]Apply $damage to target. If not $school and $spellid provided then this flat clean melee damage without any modifiers. If $school provided then damage modified by armor reduction (if school physical), and target absorbing modifiers and result applied as melee damage to target. If spell provided then damage modified and applied as spell damage. $spellid can be shift-link.');
INSERT INTO command VALUES ('damage', 6, 3, 'Syntax: .damage $damage_amount [$school [$spellid]]

Apply $damage to target. If not $school and $spellid provided then this flat clean melee damage without any modifiers. If $school provided then damage modified by armor reduction (if school physical), and target absorbing modifiers and result applied as melee damage to target. If spell provided then damage modified and applied as spell damage. $spellid can be shift-link.');
INSERT INTO command VALUES ('debug anim', 1, 2, 'Syntax: .debug anim #emoteidPlay emote #emoteid for your character.');
INSERT INTO command VALUES ('debug anim', 6, 2, 'Syntax: .debug anim #emoteid

Play emote #emoteid for your character.');
INSERT INTO command VALUES ('debug areatriggers', 7, 1, 'Syntax: .debug areatriggers

Toggle debug mode for areatriggers. In debug mode GM will be notified if reaching an areatrigger.');
INSERT INTO command VALUES ('debug arena', 6, 3, 'Syntax: .debug arena

Toggle debug mode for arenas. In debug mode GM can start arena with single player.');
INSERT INTO command VALUES ('debug bg', 1, 3, 'Syntax: .debug bgToggle debug mode for battlegrounds. In debug mode GM can start battleground with single player.');
INSERT INTO command VALUES ('debug bg', 6, 3, 'Syntax: .debug bg

Toggle debug mode for battlegrounds. In debug mode GM can start battleground with single player.');
INSERT INTO command VALUES ('debug dbscript', 7, 3, '.debug dbscript

Starts dbscript type param0 id param1 from player(source) to selected(target)');
INSERT INTO command VALUES ('debug dbscriptguided', 7, 3, '.debug dbscript

Starts dbscript type param0 id param1 from param2 dbguid(source creature) to param3 dbguid(target creature)');
INSERT INTO command VALUES ('debug dbscriptsourced', 7, 3, '.debug dbscript

Starts dbscript type param0 id param1 from param2 dbguid(source creature) to selected(target)');
INSERT INTO command VALUES ('debug dbscripttargeted', 7, 3, '.debug dbscript

Starts dbscript type param0 id param1 from selected(source) to param2 dbguid(target creature)');
INSERT INTO command VALUES ('debug getitemvalue', 7, 3, 'Syntax: .debug getitemvalue #itemguid #field [int|hex|bit|float]

Get the field #field of the item #itemguid in your inventroy.

Use type arg for set output format: int (decimal number), hex (hex value), bit (bitstring), float. By default use integer output.');
INSERT INTO command VALUES ('debug getvaluebyindex', 7, 3, 'Syntax: .debug getvaluebyindex #field [int|hex|bit|float]

Get the field index #field (integer) of the selected target. If no target is selected, get the content of your field.

Use type arg for set output format: int (decimal number), hex (hex value), bit (bitstring), float. By default use integer output.');
INSERT INTO command VALUES ('debug getvaluebyname', 7, 3, 'Syntax: .debug getvaluebyname #fieldname

Get the field name #fieldname (string) of the selected target. If no target is selected, get the content of your field.');
INSERT INTO command VALUES ('debug moditemvalue', 7, 3, 'Syntax: .debug moditemvalue #guid #field [int|float| &= | |= | &=~ ] #value

Modify the field #field of the item #itemguid in your inventroy by value #value. 

Use type arg for set mode of modification: int (normal add/subtract #value as decimal number), float (add/subtract #value as float number), &= (bit and, set to 0 all bits in value if it not set to 1 in #value as hex number), |= (bit or, set to 1 all bits in value if it set to 1 in #value as hex number), &=~ (bit and not, set to 0 all bits in value if it set to 1 in #value as hex number). By default expect integer add/subtract.');
INSERT INTO command VALUES ('debug modvalue', 7, 3, 'Syntax: .debug modvalue #field [int|float| &= | |= | &=~ ] #value

Modify the field #field of the selected target by value #value. If no target is selected, set the content of your field.

Use type arg for set mode of modification: int (normal add/subtract #value as decimal number), float (add/subtract #value as float number), &= (bit and, set to 0 all bits in value if it not set to 1 in #value as hex number), |= (bit or, set to 1 all bits in value if it set to 1 in #value as hex number), &=~ (bit and not, set to 0 all bits in value if it set to 1 in #value as hex number). By default expect integer add/subtract.');
INSERT INTO command VALUES ('debug play cinematic', 1, 1, 'Syntax: .debug play cinematic #cinematicidPlay cinematic #cinematicid for you. You stay at place while your mind fly.');
INSERT INTO command VALUES ('debug play cinematic', 6, 1, 'Syntax: .debug play cinematic #cinematicid

Play cinematic #cinematicid for you. You stay at place while your mind fly.
');
INSERT INTO command VALUES ('debug play movie', 4, 1, 'Syntax: .debug play movie #movieid

Play movie #movieid for you.');
INSERT INTO command VALUES ('debug play sound', 1, 1, 'Syntax: .debug play sound #soundidPlay sound with #soundid.Sound will be play only for you. Other players do not hear this.Warning: client may have more 5000 sounds...');
INSERT INTO command VALUES ('debug play sound', 6, 1, 'Syntax: .debug play sound #soundid

Play sound with #soundid.
Sound will be play only for you. Other players do not hear this.
Warning: client may have more 5000 sounds...');
INSERT INTO command VALUES ('debug setitemvalue', 7, 3, 'Syntax: .debug setitemvalue #guid #field [int|hex|bit|float] #value

Set the field #field of the item #itemguid in your inventroy to value #value.

Use type arg for set input format: int (decimal number), hex (hex value), bit (bitstring), float. By default expect integer input format.');
INSERT INTO command VALUES ('debug setvaluebyindex', 7, 3, 'Syntax: .debug setvaluebyindex #field [int|hex|bit|float] #value

Set the field index #field (integer) of the selected target to value #value. If no target is selected, set the content of your field.

Use type arg for set input format: int (decimal number), hex (hex value), bit (bitstring), float. By default expect integer input format.');
INSERT INTO command VALUES ('debug setvaluebyname', 7, 3, 'Syntax: .debug setvaluebyname #fieldname #values

Set the field name #fieldname (string) of the selected target to value #values. If no target is selected, set the content of your field.');
INSERT INTO command VALUES ('debug spellcoefs', 7, 3, 'Syntax: .debug spellcoefs #spellid

Show default calculated and DB stored coefficients for direct/dot heal/damage.');
INSERT INTO command VALUES ('debug spellmods', 7, 3, 'Syntax: .debug spellmods (flat|pct) #spellMaskBitIndex #spellModOp #value

Set at client side spellmod affect for spell that have bit set with index #spellMaskBitIndex in spell family mask for values dependent from spellmod #spellModOp to #value.');
INSERT INTO command VALUES ('debug taxi', 7, 3, 'Syntax: .debug taxi

Toggle debug mode for taxi flights. In debug mode GM receive additional on-screen information during taxi flights.');
INSERT INTO command VALUES ('demorph', 1, 2, 'Syntax: .demorphDemorph the selected player.');
INSERT INTO command VALUES ('demorph', 6, 2, 'Syntax: .demorph

Demorph the selected player.');
INSERT INTO command VALUES ('die', 1, 3, 'Syntax: .dieKill the selected player. If no player is selected, it will kill you.');
INSERT INTO command VALUES ('die', 6, 3, 'Syntax: .die

Kill the selected player. If no player is selected, it will kill you.');
INSERT INTO command VALUES ('dismount', 1, 0, 'Syntax: .dismountDismount you, if you are mounted.');
INSERT INTO command VALUES ('dismount', 6, 0, 'Syntax: .dismount

Dismount you, if you are mounted.');
INSERT INTO command VALUES ('distance', 1, 3, 'Syntax: .distance [$name/$link]Display the distance from your character to the selected creature/player, or player with name $name, or player/creature/gameobject pointed to shift-link with guid.');
INSERT INTO command VALUES ('distance', 6, 3, 'Syntax: .distance [$name/$link]

Display the distance from your character to the selected creature/player, or player with name $name, or player/creature/gameobject pointed to shift-link with guid.');
INSERT INTO command VALUES ('event', 1, 2, 'Syntax: .event #event_idShow details about event with #event_id.');
INSERT INTO command VALUES ('event', 6, 2, 'Syntax: .event #event_id
Show details about event with #event_id.');
INSERT INTO command VALUES ('event list', 1, 2, 'Syntax: .event listShow list of currently active events.Show list of all events');
INSERT INTO command VALUES ('event list', 6, 2, 'Syntax: .event list
Show list of currently active events.
Show list of all events');
INSERT INTO command VALUES ('event start', 1, 2, 'Syntax: .event start #event_idStart event #event_id. Set start time for event to current moment (change not saved in DB).');
INSERT INTO command VALUES ('event start', 6, 2, 'Syntax: .event start #event_id
Start event #event_id. Set start time for event to current moment (change not saved in DB).');
INSERT INTO command VALUES ('event stop', 1, 2, 'Syntax: .event stop #event_idStop event #event_id. Set start time for event to time in past that make current moment is event stop time (change not saved in DB).');
INSERT INTO command VALUES ('event stop', 6, 2, 'Syntax: .event stop #event_id
Stop event #event_id. Set start time for event to time in past that make current moment is event stop time (change not saved in DB).');
INSERT INTO command VALUES ('explorecheat', 1, 3, 'Syntax: .explorecheat #flagReveal  or hide all maps for the selected player. If no player is selected, hide or reveal maps to you.Use a #flag of value 1 to reveal, use a #flag value of 0 to hide all maps.');
INSERT INTO command VALUES ('explorecheat', 6, 3, 'Syntax: .explorecheat #flag

Reveal  or hide all maps for the selected player. If no player is selected, hide or reveal maps to you.

Use a #flag of value 1 to reveal, use a #flag value of 0 to hide all maps.');
INSERT INTO command VALUES ('flusharenapoints', 6, 3, 'Syntax: .flusharenapoints

Use it to distribute arena points based on arena team ratings, and start a new week.');
INSERT INTO command VALUES ('gearscore', 4, 3, 'Syntax: .gearscore [#withBags] [#withBank]

Show selected player''s gear score. Check items in bags if #withBags != 0 and check items in Bank if #withBank != 0. Default: 1 for bags and 0 for bank');
INSERT INTO command VALUES ('gm', 7, 3, 'Syntax: .gm [on/off]

Enable or Disable in game GM MODE or show current state of on/off not provided.');
INSERT INTO command VALUES ('gm chat', 7, 3, 'Syntax: .gm chat [on/off]

Enable or disable chat GM MODE (show gm badge in messages) or show current state of on/off not provided.');
INSERT INTO command VALUES ('gm fly', 1, 3, 'Syntax: .gm fly [on/off]Enable/disable gm fly mode.');
INSERT INTO command VALUES ('gm fly', 6, 3, 'Syntax: .gm fly [on/off]
Enable/disable gm fly mode.');
INSERT INTO command VALUES ('gm ingame', 7, 3, 'Syntax: .gm ingame

Display a list of available in game Game Masters.');
INSERT INTO command VALUES ('gm list', 1, 3, 'Syntax: .gm listDisplay a list of all Game Masters accounts and security levels.');
INSERT INTO command VALUES ('gm list', 6, 3, 'Syntax: .gm list

Display a list of all Game Masters accounts and security levels.');
INSERT INTO command VALUES ('gm mountup', 7, 3, 'Syntax: .gm mountup [fast|slow|#displayid|target]

If #displayid is provided, visually mounts your character on a provided creature likeness. If your target is a creature and corresponding arg is provided, visually mounts your character on the likeness of targeted creature. In other cases this command mounts your character on a random unusual land mount according to provided or omitted args.');
INSERT INTO command VALUES ('gm setview', 7, 3, 'Syntax: .gm setview

Set farsight view on selected unit. Select yourself to set view back.');
INSERT INTO command VALUES ('gm visible', 7, 3, 'Syntax: .gm visible on/off

Output current visibility state or make GM visible(on) and invisible(off) for other players.');
INSERT INTO command VALUES ('go', 7, 1, 'Syntax: .go  [$playername|pointlink|#x #y #z [#mapid]]
Teleport your character to point with coordinates of player $playername, or coordinates of one from shift-link types: player, tele, taxinode, creature/creature_entry, gameobject/gameobject_entry, or explicit #x #y #z #mapid coordinates.');
INSERT INTO command VALUES ('go creature', 7, 1, 'Syntax: .go creature (#creature_guid|$creature_name|id #creature_id)
Teleport your character to creature with guid #creature_guid, or teleport your character to creature with name including as part $creature_name substring, or teleport your character to a creature that was spawned from the template with this entry #creature_id.');
INSERT INTO command VALUES ('go graveyard', 1, 1, 'Syntax: .go graveyard #graveyardId Teleport to graveyard with the graveyardId specified.');
INSERT INTO command VALUES ('go graveyard', 6, 1, 'Syntax: .go graveyard #graveyardId
 Teleport to graveyard with the graveyardId specified.');
INSERT INTO command VALUES ('go grid', 1, 1, 'Syntax: .go grid #gridX #gridY [#mapId]Teleport the gm to center of grid with provided indexes at map #mapId (or current map if it not provided).');
INSERT INTO command VALUES ('go grid', 6, 1, 'Syntax: .go grid #gridX #gridY [#mapId]

Teleport the gm to center of grid with provided indexes at map #mapId (or current map if it not provided).');
INSERT INTO command VALUES ('go object', 7, 1, 'Syntax: .go object (#gameobject_guid|$gameobject_name|id #gameobject_id)
Teleport your character to gameobject with guid #gameobject_guid, or teleport your character to gameobject with name including as part $gameobject_name substring, or teleport your character to a gameobject that was spawned from the template with this entry #gameobject_id.');
INSERT INTO command VALUES ('go taxinode', 1, 1, 'Syntax: .go taxinode #taxinodeTeleport player to taxinode coordinates. You can look up zone using .lookup taxinode $namepart');
INSERT INTO command VALUES ('go taxinode', 6, 1, 'Syntax: .go taxinode #taxinode

Teleport player to taxinode coordinates. You can look up zone using .lookup taxinode $namepart');
INSERT INTO command VALUES ('go trigger', 7, 1, 'Syntax: .go trigger (#trigger_id|$trigger_shift-link|$trigger_target_shift-link) [target]

Teleport your character to areatrigger with id #trigger_id or trigger id associated with shift-link. If additional arg "target" provided then character will teleported to areatrigger target point.');
INSERT INTO command VALUES ('go warp', 7, 1, 'Syntax: .go warp #axis #value

Teleports the user by the specified value along the specified axis.
Use a positive value to move forward the axis, and a negative value to move backward the axis.
Valid axis are x (+forward/-backward), y (+right/-left), z (+above/-below), o (orientation, value is specified in degrees).');
INSERT INTO command VALUES ('go xy', 1, 1, 'Syntax: .go xy #x #y [#mapid]Teleport player to point with (#x,#y) coordinates at ground(water) level at map #mapid or same map if #mapid not provided.');
INSERT INTO command VALUES ('go xy', 6, 1, 'Syntax: .go xy #x #y [#mapid]

Teleport player to point with (#x,#y) coordinates at ground(water) level at map #mapid or same map if #mapid not provided.');
INSERT INTO command VALUES ('go xyz', 1, 1, 'Syntax: .go xyz #x #y #z [#mapid]Teleport player to point with (#x,#y,#z) coordinates at ground(water) level at map #mapid or same map if #mapid not provided.');
INSERT INTO command VALUES ('go xyz', 6, 1, 'Syntax: .go xyz #x #y #z [#mapid]

Teleport player to point with (#x,#y,#z) coordinates at ground(water) level at map #mapid or same map if #mapid not provided.');
INSERT INTO command VALUES ('go zonexy', 1, 1, 'Syntax: .go zonexy #x #y [#zone]Teleport player to point with (#x,#y) client coordinates at ground(water) level in zone #zoneid or current zone if #zoneid not provided. You can look up zone using .lookup area $namepart');
INSERT INTO command VALUES ('go zonexy', 6, 1, 'Syntax: .go zonexy #x #y [#zone]

Teleport player to point with (#x,#y) client coordinates at ground(water) level in zone #zoneid or current zone if #zoneid not provided. You can look up zone using .lookup area $namepart');
INSERT INTO command VALUES ('gobject add', 1, 2, 'Syntax: .gobject add #id <spawntimeSecs>Add a game object from game object templates to the world at your current location using the #id.spawntimesecs sets the spawntime, it is optional.Note: this is a copy of .gameobject.');
INSERT INTO command VALUES ('gobject add', 6, 2, 'Syntax: .gobject add #id <spawntimeSecs>

Add a game object from game object templates to the world at your current location using the #id.
spawntimesecs sets the spawntime, it is optional.

Note: this is a copy of .gameobject.');
INSERT INTO command VALUES ('gobject delete', 1, 2, 'Syntax: .gobject delete #go_guidDelete gameobject with guid #go_guid.');
INSERT INTO command VALUES ('gobject delete', 6, 2, 'Syntax: .gobject delete #go_guid
Delete gameobject with guid #go_guid.');
INSERT INTO command VALUES ('gobject move', 1, 2, 'Syntax: .gobject move #goguid [#x #y #z]Move gameobject #goguid to character coordinates (or to (#x,#y,#z) coordinates if its provide).');
INSERT INTO command VALUES ('gobject move', 6, 2, 'Syntax: .gobject move #goguid [#x #y #z]

Move gameobject #goguid to character coordinates (or to (#x,#y,#z) coordinates if its provide).');
INSERT INTO command VALUES ('gobject near', 1, 2, 'Syntax: .gobject near  [#distance]Output gameobjects at distance #distance from player. Output gameobject guids and coordinates sorted by distance from character. If #distance not provided use 10 as default value.');
INSERT INTO command VALUES ('gobject near', 6, 2, 'Syntax: .gobject near  [#distance]

Output gameobjects at distance #distance from player. Output gameobject guids and coordinates sorted by distance from character. If #distance not provided use 10 as default value.');
INSERT INTO command VALUES ('gobject setphase', 4, 2, 'Syntax: .gobject setphase #guid #phasemask

Gameobject with DB guid #guid phasemask changed to #phasemask with related world vision update for players. Gameobject state saved to DB and persistent.');
INSERT INTO command VALUES ('gobject target', 1, 2, 'Syntax: .gobject target [#go_id|#go_name_part]Locate and show position nearest gameobject. If #go_id or #go_name_part provide then locate and show position of nearest gameobject with gameobject template id #go_id or name included #go_name_part as part.');
INSERT INTO command VALUES ('gobject target', 6, 2, 'Syntax: .gobject target [#go_id|#go_name_part]

Locate and show position nearest gameobject. If #go_id or #go_name_part provide then locate and show position of nearest gameobject with gameobject template id #go_id or name included #go_name_part as part.');
INSERT INTO command VALUES ('gobject turn', 1, 2, 'Syntax: .gobject turn #goguid Set for gameobject #goguid orientation same as current character orientation.');
INSERT INTO command VALUES ('gobject turn', 2, 2, 'Syntax: .gobject turn #goguid 

Set for gameobject #goguid orientation same as current character orientation.');
INSERT INTO command VALUES ('gobject turn', 4, 2, 'Syntax: .gobject turn #goguid [#z_angle]

Changes gameobject #goguid orientation (rotates gameobject around z axis). Optional parameters are (#y_angle,#x_angle) values that represents rotation angles around y and x axes.');
INSERT INTO command VALUES ('goname', 1, 1, 'Syntax: .goname [$charactername]Teleport to the given character. Either specify the character name or click on the character''s portrait, e.g. when you are in a group. Character can be offline.');
INSERT INTO command VALUES ('goname', 6, 1, 'Syntax: .goname [$charactername]

Teleport to the given character. Either specify the character name or click on the character''s portrait, e.g. when you are in a group. Character can be offline.');
INSERT INTO command VALUES ('gps', 1, 1, 'Syntax: .gps [$name|$shift-link]Display the position information for a selected character or creature (also if player name $name provided then for named player, or if creature/gameobject shift-link provided then pointed creature/gameobject if it loaded). Position information includes X, Y, Z, and orientation, map Id and zone Id');
INSERT INTO command VALUES ('gps', 6, 1, 'Syntax: .gps [$name|$shift-link]

Display the position information for a selected character or creature (also if player name $name provided then for named player, or if creature/gameobject shift-link provided then pointed creature/gameobject if it loaded). Position information includes X, Y, Z, and orientation, map Id and zone Id');
INSERT INTO command VALUES ('groupgo', 1, 1, 'Syntax: .groupgo [$charactername]Teleport the given character and his group to you. Teleported only online characters but original selected group member can be offline.');
INSERT INTO command VALUES ('groupgo', 6, 1, 'Syntax: .groupgo [$charactername]

Teleport the given character and his group to you. Teleported only online characters but original selected group member can be offline.');
INSERT INTO command VALUES ('guid', 1, 2, 'Syntax: .guidDisplay the GUID for the selected character.');
INSERT INTO command VALUES ('guid', 6, 2, 'Syntax: .guid

Display the GUID for the selected character.');
INSERT INTO command VALUES ('guild create', 1, 2, 'Syntax: .guild create [$GuildLeaderName] $GuildName""Create a guild named $GuildName with the player $GuildLeaderName (or selected) as leader.  Guild name must in quotes."');
INSERT INTO command VALUES ('guild create', 6, 2, 'Syntax: .guild create [$GuildLeaderName] "$GuildName"

Create a guild named $GuildName with the player $GuildLeaderName (or selected) as leader.  Guild name must in quotes.');
INSERT INTO command VALUES ('guild delete', 1, 2, 'Syntax: .guild delete $GuildName""Delete guild $GuildName. Guild name must in quotes."');
INSERT INTO command VALUES ('guild delete', 6, 2, 'Syntax: .guild delete "$GuildName"

Delete guild $GuildName. Guild name must in quotes.');
INSERT INTO command VALUES ('guild invite', 1, 2, 'Syntax: .guild invite [$CharacterName] $GuildName""Add player $CharacterName (or selected) into a guild $GuildName. Guild name must in quotes."');
INSERT INTO command VALUES ('guild invite', 6, 2, 'Syntax: .guild invite [$CharacterName] "$GuildName"

Add player $CharacterName (or selected) into a guild $GuildName. Guild name must in quotes.');
INSERT INTO command VALUES ('guild rank', 1, 2, 'Syntax: .guild rank $CharacterName #RankSet for $CharacterName rank #Rank in a guild.');
INSERT INTO command VALUES ('guild rank', 6, 2, 'Syntax: .guild rank [$CharacterName] #Rank

Set for player $CharacterName (or selected) rank #Rank in a guild.');
INSERT INTO command VALUES ('guild uninvite', 1, 2, 'Syntax: .guild uninvite [$CharacterName]Remove player $CharacterName (or selected) from a guild.');
INSERT INTO command VALUES ('guild uninvite', 6, 2, 'Syntax: .guild uninvite [$CharacterName]

Remove player $CharacterName (or selected) from a guild.');
INSERT INTO command VALUES ('help', 1, 0, 'Syntax: .help [$command]Display usage instructions for the given $command. If no $command provided show list available commands.');
INSERT INTO command VALUES ('help', 6, 0, 'Syntax: .help [$command]

Display usage instructions for the given $command. If no $command provided show list available commands.');
INSERT INTO command VALUES ('hidearea', 1, 3, 'Syntax: .hidearea #areaidHide the area of #areaid to the selected character. If no character is selected, hide this area to you.');
INSERT INTO command VALUES ('hidearea', 6, 3, 'Syntax: .hidearea #areaid

Hide the area of #areaid to the selected character. If no character is selected, hide this area to you.');
INSERT INTO command VALUES ('honor add', 1, 2, 'Syntax: .honor add $amountAdd a certain amount of honor (gained in lifetime) to the selected player.');
INSERT INTO command VALUES ('honor add', 6, 2, 'Syntax: .honor add $amount

Add a certain amount of honor (gained today) to the selected player.');
INSERT INTO command VALUES ('honor addkill', 7, 2, 'Syntax: .honor addkill

Add the targeted unit as one of your pvp kills today (you only get honor if it''s a racial leader or a player)');
INSERT INTO command VALUES ('honor show', 1, 2, 'Syntax: .honor showDisplay the honor stats of the selected player');
INSERT INTO command VALUES ('honor update', 1, 2, 'Syntax: .honor updateForce honor to be update');
INSERT INTO command VALUES ('honor update', 6, 2, 'Syntax: .honor update

Force the yesterday''s honor fields to be updated with today''s data, which will get reset for the selected player.');
INSERT INTO command VALUES ('instance listbinds', 1, 3, 'Syntax: .instance listbinds  Lists the binds of the selected player.');
INSERT INTO command VALUES ('instance listbinds', 6, 3, 'Syntax: .instance listbinds
  Lists the binds of the selected player.');
INSERT INTO command VALUES ('instance savedata', 1, 3, 'Syntax: .instance savedata  Save the InstanceData for the current player''s map to the DB.');
INSERT INTO command VALUES ('instance savedata', 6, 3, 'Syntax: .instance savedata
  Save the InstanceData for the current player''s map to the DB.');
INSERT INTO command VALUES ('instance stats', 1, 3, 'Syntax: .instance stats  Shows statistics about instances.');
INSERT INTO command VALUES ('instance stats', 6, 3, 'Syntax: .instance stats
  Shows statistics about instances.');
INSERT INTO command VALUES ('instance unbind', 1, 3, 'Syntax: .instance unbind all  All of the selected player''s binds will be cleared..instance unbind #mapid Only the specified #mapid instance will be cleared.');
INSERT INTO command VALUES ('instance unbind', 2, 3, 'Syntax: .instance unbind all
  All of the selected
player''s binds will be cleared.
.instance unbind #mapid
 Only the
specified #mapid instance will be cleared.');
INSERT INTO command VALUES ('instance unbind', 4, 3, 'Syntax: .instance unbind all
  All of the selected
player''s binds will be cleared.
.instance unbind #mapid
 Only the
specified #mapid instance will be cleared.');
INSERT INTO command VALUES ('itemmove', 1, 2, 'Syntax: .itemmove #sourceslotid #destinationslotidMove an item from slots #sourceslotid to #destinationslotid in your inventoryNot yet implemented');
INSERT INTO command VALUES ('itemmove', 6, 2, 'Syntax: .itemmove #sourceslotid #destinationslotid

Move an item from slots #sourceslotid to #destinationslotid in your inventory

Not yet implemented');
INSERT INTO command VALUES ('kick', 1, 2, 'Syntax: .kick [$charactername]Kick the given character name from the world. If no character name is provided then the selected player (except for yourself) will be kicked.');
INSERT INTO command VALUES ('kick', 6, 2, 'Syntax: .kick [$charactername]

Kick the given character name from the world. If no character name is provided then the selected player (except for yourself) will be kicked.');
INSERT INTO command VALUES ('learn', 1, 3, 'Syntax: .learn #spell [all]Selected character learn a spell of id #spell. If ''all'' provided then all ranks learned.');
INSERT INTO command VALUES ('learn', 6, 3, 'Syntax: .learn #spell [all]

Selected character learn a spell of id #spell. If ''all'' provided then all ranks learned.');
INSERT INTO command VALUES ('learn all', 1, 3, 'Syntax: .learn allLearn all big set different spell maybe useful for Administaror.');
INSERT INTO command VALUES ('learn all', 6, 3, 'Syntax: .learn all

Learn all big set different spell maybe useful for Administaror.');
INSERT INTO command VALUES ('learn all_crafts', 1, 2, 'Syntax: .learn craftsLearn all professions and recipes.');
INSERT INTO command VALUES ('learn all_crafts', 6, 2, 'Syntax: .learn crafts

Learn all professions and recipes.');
INSERT INTO command VALUES ('learn all_default', 1, 1, 'Syntax: .learn all_default [$playername]Learn for selected/$playername player all default spells for his race/class and spells rewarded by completed quests.');
INSERT INTO command VALUES ('learn all_default', 6, 1, 'Syntax: .learn all_default [$playername]

Learn for selected/$playername player all default spells for his race/class and spells rewarded by completed quests.');
INSERT INTO command VALUES ('learn all_gm', 1, 2, 'Syntax: .learn all_gmLearn all default spells for Game Masters.');
INSERT INTO command VALUES ('learn all_gm', 6, 2, 'Syntax: .learn all_gm

Learn all default spells for Game Masters.');
INSERT INTO command VALUES ('learn all_lang', 1, 1, 'Syntax: .learn all_langLearn all languages');
INSERT INTO command VALUES ('learn all_lang', 6, 1, 'Syntax: .learn all_lang

Learn all languages');
INSERT INTO command VALUES ('learn all_myclass', 1, 3, 'Syntax: .learn all_myclassLearn all spells and talents available for his class.');
INSERT INTO command VALUES ('learn all_myclass', 6, 3, 'Syntax: .learn all_myclass

Learn all spells and talents available for his class.');
INSERT INTO command VALUES ('learn all_mypettalents', 4, 3, 'Syntax: .learn all_mypettalents

Learn all talents for your pet available for his creature type (only for hunter pets).');
INSERT INTO command VALUES ('learn all_myspells', 1, 3, 'Syntax: .learn all_myspellsLearn all spells (except talents and spells with first rank learned as talent) available for his class.');
INSERT INTO command VALUES ('learn all_myspells', 6, 3, 'Syntax: .learn all_myspells

Learn all spells (except talents and spells with first rank learned as talent) available for his class.');
INSERT INTO command VALUES ('learn all_mytalents', 1, 3, 'Syntax: .learn all_mytalentsLearn all talents (and spells with first rank learned as talent) available for his class.');
INSERT INTO command VALUES ('learn all_mytalents', 6, 3, 'Syntax: .learn all_mytalents

Learn all talents (and spells with first rank learned as talent) available for his class.');
INSERT INTO command VALUES ('learn all_recipes', 1, 2, 'Syntax: .learn all_recipes [$profession]Learns all recipes of specified profession and sets skill level to max.Example: .learn all_recipes enchanting');
INSERT INTO command VALUES ('learn all_recipes', 6, 2, 'Syntax: .learn all_recipes [$profession]Learns all recipes of specified profession and sets skill level to max.Example: .learn all_recipes enchanting');
INSERT INTO command VALUES ('levelup', 1, 3, 'Syntax: .levelup [$playername] [#numberoflevels]Increase/decrease the level of character with $playername (or the selected if not name provided) by #numberoflevels Or +1 if no #numberoflevels provided). If #numberoflevels is omitted, the level will be increase by 1. If #numberoflevels is 0, the same level will be restarted. If no character is selected and name not provided, increase your level. Command can be used for offline character. All stats and dependent VALUESrecalculated. At level decrease talents can be reset if need. Also at level decrease equipped items with greater level requirement can be lost.');
INSERT INTO command VALUES ('levelup', 6, 3, 'Syntax: .levelup [$playername] [#numberoflevels]

Increase/decrease the level of character with $playername (or the selected if not name provided) by #numberoflevels Or +1 if no #numberoflevels provided). If #numberoflevels is omitted, the level will be increase by 1. If #numberoflevels is 0, the same level will be restarted. If no character is selected and name not provided, increase your level. Command can be used for offline character. All stats and dependent values recalculated. At level decrease talents can be reset if need. Also at level decrease equipped items with greater level requirement can be lost.');
INSERT INTO command VALUES ('linkgrave', 1, 3, 'Syntax: .linkgrave #graveyard_id [alliance|horde]Link current zone to graveyard for any (or alliance/horde faction ghosts). This let character ghost from zone teleport to graveyard after die if graveyard is nearest from linked to zone and accept ghost of this faction. Add only single graveyard at another map and only if no graveyards linked (or planned linked at same map).');
INSERT INTO command VALUES ('linkgrave', 6, 3, 'Syntax: .linkgrave #graveyard_id [alliance|horde]

Link current zone to graveyard for any (or alliance/horde faction ghosts). This let character ghost from zone teleport to graveyard after die if graveyard is nearest from linked to zone and accept ghost of this faction. Add only single graveyard at another map and only if no graveyards linked (or planned linked at same map).');
INSERT INTO command VALUES ('list areatriggers', 7, 3, 'Syntax: .list areatriggers

Show areatriggers within the same map (if inside an instanceable map) or area (if inside a continent) as the user.');
INSERT INTO command VALUES ('list creature', 1, 3, 'Syntax: .list creature #creature_id [#max_count]Output creatures with creature id #creature_id found in world. Output creature guids and coordinates sorted by distance from character. Will be output maximum #max_count creatures. If #max_count not provided use 10 as default value.');
INSERT INTO command VALUES ('list creature', 6, 3, 'Syntax: .list creature #creature_id [#max_count]

Output creatures with creature id #creature_id found in world. Output creature guids and coordinates sorted by distance from character. Will be output maximum #max_count creatures. If #max_count not provided use 10 as default value.');
INSERT INTO command VALUES ('list item', 1, 3, 'Syntax: .list item #item_id [#max_count]Output items with item id #item_id found in all character inventories, mails, auctions, and guild banks. Output item guids, item owner guid, owner account and owner name (guild name and guid in case guild bank). Will be output maximum #max_count items. If #max_count not provided use 10 as default value.');
INSERT INTO command VALUES ('list item', 6, 3, 'Syntax: .list item #item_id [#max_count]

Output items with item id #item_id found in all character inventories, mails, auctions, and guild banks. Output item guids, item owner guid, owner account and owner name (guild name and guid in case guild bank). Will be output maximum #max_count items. If #max_count not provided use 10 as default value.');
INSERT INTO command VALUES ('list object', 7, 3, 'Syntax: .list object #gameobject_id [#max_count]
.list object #gameobject_id [world|zone|area|map] [#max_count]
Output gameobjects with gameobject id #gameobject_id found in world. Output gameobject guids and coordinates sorted by distance from character. Will be output maximum #max_count gameobject. If #max_count not provided use 200 as default value.');
INSERT INTO command VALUES ('list talents', 7, 3, 'Syntax: .list talents

Show list all really known (as learned spells) talent rank spells for selected player or self.');
INSERT INTO command VALUES ('loadscripts', 1, 3, 'Syntax: .loadscripts $scriptlibrarynameUnload current and load the script library $scriptlibraryname or reload current if $scriptlibraryname omitted, in case you changed it while the server was running.');
INSERT INTO command VALUES ('loadscripts', 6, 3, 'Syntax: .loadscripts $scriptlibraryname

Unload current and load the script library $scriptlibraryname or reload current if $scriptlibraryname omitted, in case you changed it while the server was running.');
INSERT INTO command VALUES ('lookup account email', 7, 2, 'Syntax: .lookup account email $emailpart [#limit] 

 Searchs accounts, which email including $emailpart with optional parametr #limit of results. If #limit not provided expected 100.');
INSERT INTO command VALUES ('lookup account ip', 7, 2, 'Syntax: lookup account ip $ippart [#limit] 

 Searchs accounts, which last used ip inluding $ippart (textual) with optional parametr #$limit of results. If #limit not provided expected 100.');
INSERT INTO command VALUES ('lookup account name', 7, 2, 'Syntax: .lookup account name $accountpart [#limit] 

 Searchs accounts, which username including $accountpart with optional parametr #limit of results. If #limit not provided expected 100.');
INSERT INTO command VALUES ('lookup achievement', 4, 2, 'Syntax: .lookup $name
Looks up a achievement by $namepart, and returns all matches with their quest ID''s. Achievement shift-links generated with information about achievment state for selected player. Also for completed achievments in list show complete date.');
INSERT INTO command VALUES ('lookup area', 1, 1, 'Syntax: .lookup area $namepartLooks up an area by $namepart, and returns all matches with their area ID''s.');
INSERT INTO command VALUES ('lookup area', 6, 1, 'Syntax: .lookup area $namepart

Looks up an area by $namepart, and returns all matches with their area ID''s.');
INSERT INTO command VALUES ('lookup creature', 1, 3, 'Syntax: .lookup creature $namepartLooks up a creature by $namepart, and returns all matches with their creature ID''s.');
INSERT INTO command VALUES ('lookup creature', 6, 3, 'Syntax: .lookup creature $namepart

Looks up a creature by $namepart, and returns all matches with their creature ID''s.');
INSERT INTO command VALUES ('lookup event', 1, 2, 'Syntax: .lookup event $nameAttempts to find the ID of the event with the provided $name.');
INSERT INTO command VALUES ('lookup event', 6, 2, 'Syntax: .lookup event $name
Attempts to find the ID of the event with the provided $name.');
INSERT INTO command VALUES ('lookup faction', 1, 3, 'Syntax: .lookup faction $nameAttempts to find the ID of the faction with the provided $name.');
INSERT INTO command VALUES ('lookup faction', 6, 3, 'Syntax: .lookup faction $name
Attempts to find the ID of the faction with the provided $name.');
INSERT INTO command VALUES ('lookup item', 1, 3, 'Syntax: .lookup item $itemnameLooks up an item by $itemname, and returns all matches with their Item ID''s.');
INSERT INTO command VALUES ('lookup item', 6, 3, 'Syntax: .lookup item $itemname

Looks up an item by $itemname, and returns all matches with their Item ID''s.');
INSERT INTO command VALUES ('lookup itemset', 1, 3, 'Syntax: .lookup itemset $itemnameLooks up an item set by $itemname, and returns all matches with their Item set ID''s.');
INSERT INTO command VALUES ('lookup itemset', 6, 3, 'Syntax: .lookup itemset $itemname

Looks up an item set by $itemname, and returns all matches with their Item set ID''s.');
INSERT INTO command VALUES ('lookup object', 1, 3, 'Syntax: .lookup object $objnameLooks up an gameobject by $objname, and returns all matches with their Gameobject ID''s.');
INSERT INTO command VALUES ('lookup object', 6, 3, 'Syntax: .lookup object $objname

Looks up an gameobject by $objname, and returns all matches with their Gameobject ID''s.');
INSERT INTO command VALUES ('lookup player account', 7, 2, 'Syntax: .lookup player account $accountpart [#limit] 

 Searchs players, which account username including $accountpart with optional parametr #limit of results. If #limit not provided expected 100.');
INSERT INTO command VALUES ('lookup player email', 7, 2, 'Syntax: .lookup player email $emailpart [#limit] 

 Searchs players, which account email including $emailpart with optional parametr #limit of results. If #limit not provided expected 100.');
INSERT INTO command VALUES ('lookup player ip', 7, 2, 'Syntax: .lookup player ip $ippart [#limit] 

 Searchs players, which account last used ip inluding $ippart (textual) with optional parametr #limit of results. If #limit not provided expected 100.');
INSERT INTO command VALUES ('lookup pool', 7, 2, 'Syntax: .lookup pool $pooldescpart

List of pools (anywhere) with substring in description.');
INSERT INTO command VALUES ('lookup quest', 1, 3, 'Syntax: .lookup quest $namepartLooks up a quest by $namepart, and returns all matches with their quest ID''s.');
INSERT INTO command VALUES ('lookup quest', 6, 3, 'Syntax: .lookup quest $namepart

Looks up a quest by $namepart, and returns all matches with their quest ID''s.');
INSERT INTO command VALUES ('lookup skill', 1, 3, 'Syntax: .lookup skill $$namepartLooks up a skill by $namepart, and returns all matches with their skill ID''s.');
INSERT INTO command VALUES ('lookup skill', 6, 3, 'Syntax: .lookup skill $$namepart

Looks up a skill by $namepart, and returns all matches with their skill ID''s.');
INSERT INTO command VALUES ('lookup spell', 1, 3, 'Syntax: .lookup spell $namepartLooks up a spell by $namepart, and returns all matches with their spell ID''s.');
INSERT INTO command VALUES ('lookup spell', 6, 3, 'Syntax: .lookup spell $namepart

Looks up a spell by $namepart, and returns all matches with their spell ID''s.');
INSERT INTO command VALUES ('lookup taxinode', 1, 3, 'Syntax: .lookup taxinode $substringSearch and output all taxinodes with provide $substring in name.');
INSERT INTO command VALUES ('lookup taxinode', 6, 3, 'Syntax: .lookup taxinode $substring

Search and output all taxinodes with provide $substring in name.');
INSERT INTO command VALUES ('lookup tele', 1, 1, 'Syntax: .lookup tele $substringSearch and output all .tele command locations with provide $substring in name.');
INSERT INTO command VALUES ('lookup tele', 6, 1, 'Syntax: .lookup tele $substring

Search and output all .tele command locations with provide $substring in name.');
INSERT INTO command VALUES ('lookup title', 6, 2, 'Syntax: .lookup title $$namepart

Looks up a title by $namepart, and returns all matches with their title ID''s and index''s.');
INSERT INTO command VALUES ('mailbox', 4, 3, 'Syntax: .mailbox

Show your mailbox content.');
INSERT INTO command VALUES ('maxskill', 1, 3, 'Syntax: .maxskillSets all skills of the targeted player to their maximum VALUESfor its current level.');
INSERT INTO command VALUES ('maxskill', 6, 3, 'Syntax: .maxskill
Sets all skills of the targeted player to their maximum values for its current level.');
INSERT INTO command VALUES ('modify arena', 6, 1, 'Syntax: .modify arena #value
Add $amount arena points to the selected player.');
INSERT INTO command VALUES ('modify aspeed', 1, 1, 'Syntax: .modify aspeed #rateModify all speeds -run,swim,run back,swim back- of the selected player to 
ormalbase speed for this move type""*rate. If no player is selected, modify your speed. #rate may range from 0.1 to 10."');
INSERT INTO command VALUES ('modify aspeed', 6, 1, 'Syntax: .modify aspeed #rate

Modify all speeds -run,swim,run back,swim back- of the selected player to "normalbase speed for this move type"*rate. If no player is selected, modify your speed.

 #rate may range from 0.1 to 10.');
INSERT INTO command VALUES ('modify bwalk', 1, 1, 'Syntax: .modify bwalk #rateModify the speed of the selected player while running backwards to 
ormal walk back speed""*rate. If no player is selected, modify your speed. #rate may range from 0.1 to 10."');
INSERT INTO command VALUES ('modify bwalk', 6, 1, 'Syntax: .modify bwalk #rate

Modify the speed of the selected player while running backwards to "normal walk back speed"*rate. If no player is selected, modify your speed.

 #rate may range from 0.1 to 10.');
INSERT INTO command VALUES ('modify drunk', 1, 1, 'Syntax: .modify drunk #value Set drunk level to #value (0..100). Value 0 remove drunk state, 100 is max drunked state.');
INSERT INTO command VALUES ('modify drunk', 6, 1, 'Syntax: .modify drunk #value
 Set drunk level to #value (0..100). Value 0 remove drunk state, 100 is max drunked state.');
INSERT INTO command VALUES ('modify energy', 1, 1, 'Syntax: .modify energy #energyModify the energy of the selected player. If no player is selected, modify your energy.');
INSERT INTO command VALUES ('modify energy', 6, 1, 'Syntax: .modify energy #energy

Modify the energy of the selected player. If no player is selected, modify your energy.');
INSERT INTO command VALUES ('modify faction', 1, 1, 'Syntax: .modify faction #factionid #flagid #npcflagid #dynamicflagidModify the faction and flags of the selected creature. Without arguments, display the faction and flags of the selected creature.');
INSERT INTO command VALUES ('modify faction', 6, 1, 'Syntax: .modify faction #factionid #flagid #npcflagid #dynamicflagid

Modify the faction and flags of the selected creature. Without arguments, display the faction and flags of the selected creature.');
INSERT INTO command VALUES ('modify fly', 6, 1, 'Syntax: .modify fly #rate
.fly #rate

Modify the flying speed of the selected player to "normal base fly speed"*rate. If no player is selected, modify your fly.

 #rate may range from 0.1 to 10.');
INSERT INTO command VALUES ('modify gender', 1, 2, 'Syntax: .modify gender male/femaleChange gender of selected player.');
INSERT INTO command VALUES ('modify gender', 6, 2, 'Syntax: .modify gender male/female

Change gender of selected player.');
INSERT INTO command VALUES ('modify honor', 1, 1, 'Syntax: .modify honor $field $value

Add $value to an honor $field (it''s just for debug , values won''t be saved at player logout)
Field list: points / rank / todaykills / yesterdaykills / yesterdayhonor /
thisweekkills / thisweekhonor / lastweekkills / lastweekhonor /
lastweekstanding / lifetimedishonorablekills / lifetimehonorablekills ');
INSERT INTO command VALUES ('modify honor', 6, 1, 'Syntax: .modify honor $amount

Add $amount honor points to the selected player.');
INSERT INTO command VALUES ('modify hp', 1, 1, 'Syntax: .modify hp #newhpModify the hp of the selected player. If no player is selected, modify your hp.');
INSERT INTO command VALUES ('modify hp', 6, 1, 'Syntax: .modify hp #newhp

Modify the hp of the selected player. If no player is selected, modify your hp.');
INSERT INTO command VALUES ('modify mana', 1, 1, 'Syntax: .modify mana #newmanaModify the mana of the selected player. If no player is selected, modify your mana.');
INSERT INTO command VALUES ('modify mana', 6, 1, 'Syntax: .modify mana #newmana

Modify the mana of the selected player. If no player is selected, modify your mana.');
INSERT INTO command VALUES ('modify money', 1, 1, 'Syntax: .modify money #money.money #moneyAdd or remove money to the selected player. If no player is selected, modify your money. #gold can be negative to remove money.');
INSERT INTO command VALUES ('modify money', 6, 1, 'Syntax: .modify money #money
.money #money

Add or remove money to the selected player. If no player is selected, modify your money.

 #gold can be negative to remove money.');
INSERT INTO command VALUES ('modify morph', 1, 2, 'Syntax: .modify morph #displayidChange your current model id to #displayid.');
INSERT INTO command VALUES ('modify morph', 6, 2, 'Syntax: .modify morph #displayid

Change your current model id to #displayid.');
INSERT INTO command VALUES ('modify mount', 7, 1, 'Syntax: .modify mount [fast|slow]

Provide selected player a random unusual land mount.');
INSERT INTO command VALUES ('modify phase', 4, 3, 'Syntax: .modify phase #phasemask

Selected character phasemask changed to #phasemask with related world vision update. Change active until in game phase changed, or GM-mode enable/disable, or re-login. Character pts pasemask update to same value.');
INSERT INTO command VALUES ('modify rage', 1, 1, 'Syntax: .modify rage #newrageModify the rage of the selected player. If no player is selected, modify your rage.');
INSERT INTO command VALUES ('modify rage', 6, 1, 'Syntax: .modify rage #newrage

Modify the rage of the selected player. If no player is selected, modify your rage.');
INSERT INTO command VALUES ('modify rep', 1, 2, 'Syntax: .modify rep #repId (#repvalue | $rankname [#delta])Sets the selected players reputation with faction #repId to #repvalue or to $reprank.If the reputation rank name is provided, the resulting reputation will be the lowest reputation for that rank plus the delta amount, if specified.You can use ''.pinfo rep'' to list all known reputation ids, or use ''.lookup faction $name'' to locate a specific faction id.');
INSERT INTO command VALUES ('modify rep', 6, 2, 'Syntax: .modify rep #repId (#repvalue | $rankname [#delta])
Sets the selected players reputation with faction #repId to #repvalue or to $reprank.
If the reputation rank name is provided, the resulting reputation will be the lowest reputation for that rank plus the delta amount, if specified.
You can use ''.pinfo rep'' to list all known reputation ids, or use ''.lookup faction $name'' to locate a specific faction id.');
INSERT INTO command VALUES ('modify runicpower', 4, 1, 'Syntax: .modify runicpower #newrunicpower

Modify the runic power of the selected player. If no player is selected, modify your runic power.');
INSERT INTO command VALUES ('modify scale', 7, 1, 'Syntax: .modify scale #scale

Change model scale for targeted player (util relogin) or creature (until respawn).');
INSERT INTO command VALUES ('modify speed', 1, 1, 'Syntax: .modify speed #rate.speed #rateModify the running speed of the selected player to 
ormal base run speed""*rate. If no player is selected, modify your speed. #rate may range from 0.1 to 10."');
INSERT INTO command VALUES ('modify speed', 6, 1, 'Syntax: .modify speed #rate
.speed #rate

Modify the running speed of the selected player to "normal base run speed"*rate. If no player is selected, modify your speed.

 #rate may range from 0.1 to 10.');
INSERT INTO command VALUES ('modify standstate', 1, 2, 'Syntax: .modify standstate #emoteidChange the emote of your character while standing to #emoteid.');
INSERT INTO command VALUES ('modify standstate', 6, 2, 'Syntax: .modify standstate #emoteid

Change the emote of your character while standing to #emoteid.');
INSERT INTO command VALUES ('modify swim', 1, 1, 'Syntax: .modify swim #rateModify the swim speed of the selected player to 
ormal swim speed""*rate. If no player is selected, modify your speed. #rate may range from 0.1 to 10."');
INSERT INTO command VALUES ('modify swim', 6, 1, 'Syntax: .modify swim #rate

Modify the swim speed of the selected player to "normal swim speed"*rate. If no player is selected, modify your speed.

 #rate may range from 0.1 to 10.');
INSERT INTO command VALUES ('modify tp', 4, 1, 'Syntax: .modify tp #amount

Ste free talent pointes for selected character or character''s pet. It will be reset to default expected at next levelup/login/quest reward.');
INSERT INTO command VALUES ('movement cometome', 7, 3, 'Syntax: .movement cometome  Move selected creature to you.');
INSERT INTO command VALUES ('movement movegens', 7, 2, 'Syntax: .movement movegens  Show movement generators stack for selected creature or player.');
INSERT INTO command VALUES ('movement movespeed', 7, 2, 'Syntax: .movement movespeed  Show speed of selected creature.');
INSERT INTO command VALUES ('mute', 1, 1, 'Syntax: .mute [$playerName] $timeInMinutesDisible chat messaging for any character from account of character $playerName (or currently selected) at $timeInMinutes minutes. Player can be offline.');
INSERT INTO command VALUES ('mute', 6, 1, 'Syntax: .mute [$playerName] $timeInMinutes

Disible chat messaging for any character from account of character $playerName (or currently selected) at $timeInMinutes minutes. Player can be offline.');
INSERT INTO command VALUES ('namego', 1, 1, 'Syntax: .namego [$charactername]Teleport the given character to you. Character can be offline.');
INSERT INTO command VALUES ('namego', 6, 1, 'Syntax: .namego [$charactername]

Teleport the given character to you. Character can be offline.');
INSERT INTO command VALUES ('neargrave', 1, 3, 'Syntax: .neargrave [alliance|horde]Find nearest graveyard linked to zone (or only nearest from accepts alliance or horde faction ghosts).');
INSERT INTO command VALUES ('neargrave', 6, 3, 'Syntax: .neargrave [alliance|horde]

Find nearest graveyard linked to zone (or only nearest from accepts alliance or horde faction ghosts).');
INSERT INTO command VALUES ('notify', 1, 1, 'Syntax: .notify $MessageToBroadcastSend a global message to all players online in screen.');
INSERT INTO command VALUES ('notify', 6, 1, 'Syntax: .notify $MessageToBroadcast

Send a global message to all players online in screen.');
INSERT INTO command VALUES ('npc add', 1, 2, 'Syntax: .npc add #creatureidSpawn a creature by the given template id of #creatureid.');
INSERT INTO command VALUES ('npc add', 6, 2, 'Syntax: .npc add #creatureid

Spawn a creature by the given template id of #creatureid.');
INSERT INTO command VALUES ('npc additem', 1, 2, 'Syntax: .npc additem #itemId <#maxcount><#incrtime>r

Add item #itemid to item list of selected vendor. Also optionally set max count item in vendor item list and time to item count restoring.');
INSERT INTO command VALUES ('npc additem', 6, 2, 'Syntax: .npc additem #itemId <#maxcount><#incrtime><#extendedcost>r

Add item #itemid to item list of selected vendor. Also optionally set max count item in vendor item list and time to item count restoring and items ExtendedCost.');
INSERT INTO command VALUES ('npc addweapon', 7, 3, 'Not yet implemented.');
INSERT INTO command VALUES ('npc aiinfo', 7, 2, 'Syntax: .npc npc aiinfo

Show npc AI and script information.');
INSERT INTO command VALUES ('npc allowmove', 1, 3, 'Syntax: .npc allowmoveEnable or disable movement creatures in world. Not implemented.');
INSERT INTO command VALUES ('npc allowmove', 6, 3, 'Syntax: .npc allowmove

Enable or disable movement creatures in world. Not implemented.');
INSERT INTO command VALUES ('npc changelevel', 1, 2, 'Syntax: .npc changelevel #levelChange the level of the selected creature to #level.#level may range from 1 to 63.');
INSERT INTO command VALUES ('npc changelevel', 6, 2, 'Syntax: .npc changelevel #level

Change the level of the selected creature to #level.

#level may range from 1 to 63.');
INSERT INTO command VALUES ('npc delete', 1, 2, 'Syntax: .npc delete [#guid]Delete creature with guid #guid (or the selected if no guid is provided)');
INSERT INTO command VALUES ('npc delete', 6, 2, 'Syntax: .npc delete [#guid]

Delete creature with guid #guid (or the selected if no guid is provided)');
INSERT INTO command VALUES ('npc delitem', 1, 2, 'Syntax: .npc delitem #itemIdRemove item #itemid from item list of selected vendor.');
INSERT INTO command VALUES ('npc delitem', 6, 2, 'Syntax: .npc delitem #itemId

Remove item #itemid from item list of selected vendor.');
INSERT INTO command VALUES ('npc factionid', 1, 2, 'Syntax: .npc factionid #factionidSet the faction of the selected creature to #factionid.');
INSERT INTO command VALUES ('npc factionid', 6, 2, 'Syntax: .npc factionid #factionid

Set the faction of the selected creature to #factionid.');
INSERT INTO command VALUES ('npc flag', 1, 2, 'Syntax: .npc flag #npcflagSet the NPC flags of creature template of the selected creature and selected creature to #npcflag. NPC flags will applied to all creatures of selected creature template after server restart or grid unload/load.');
INSERT INTO command VALUES ('npc flag', 6, 2, 'Syntax: .npc flag #npcflag

Set the NPC flags of creature template of the selected creature and selected creature to #npcflag. NPC flags will applied to all creatures of selected creature template after server restart or grid unload/load.');
INSERT INTO command VALUES ('npc follow', 1, 2, 'Syntax: .npc followSelected creature start follow you until death/fight/etc.');
INSERT INTO command VALUES ('npc follow', 6, 2, 'Syntax: .npc follow

Selected creature start follow you until death/fight/etc.');
INSERT INTO command VALUES ('npc info', 1, 3, 'Syntax: .npc infoDisplay a list of details for the selected creature.The list includes:- GUID, Faction, NPC flags, Entry ID, Model ID,- Level,- Health (current/maximum),- Field flags, dynamic flags, faction template, - Position information,- and the creature type, e.g. if the creature is a vendor.');
INSERT INTO command VALUES ('npc info', 6, 3, 'Syntax: .npc info

Display a list of details for the selected creature.

The list includes:
- GUID, Faction, NPC flags, Entry ID, Model ID,
- Level,
- Health (current/maximum),

- Field flags, dynamic flags, faction template, 
- Position information,
- and the creature type, e.g. if the creature is a vendor.');
INSERT INTO command VALUES ('npc move', 1, 2, 'Syntax: .npc move [#creature_guid]Move the targeted creature spawn point to your coordinates.');
INSERT INTO command VALUES ('npc move', 6, 2, 'Syntax: .npc move [#creature_guid]

Move the targeted creature spawn point to your coordinates.');
INSERT INTO command VALUES ('npc name', 1, 2, 'Syntax: .npc name $nameChange the name of the selected creature or character to $name.Command disabled.');
INSERT INTO command VALUES ('npc name', 6, 2, 'Syntax: .npc name $name

Change the name of the selected creature or character to $name.

Command disabled.');
INSERT INTO command VALUES ('npc playemote', 1, 3, 'Syntax: .npc playemote #emoteidMake the selected creature emote with an emote of id #emoteid.');
INSERT INTO command VALUES ('npc playemote', 6, 3, 'Syntax: .npc playemote #emoteid

Make the selected creature emote with an emote of id #emoteid.');
INSERT INTO command VALUES ('npc say', 7, 1, 'Syntax: .npc say #text
Make the selected npc says #text.');
INSERT INTO command VALUES ('npc setmodel', 1, 2, 'Syntax: .npc setmodel #displayidChange the model id of the selected creature to #displayid.');
INSERT INTO command VALUES ('npc setmodel', 6, 2, 'Syntax: .npc setmodel #displayid

Change the model id of the selected creature to #displayid.');
INSERT INTO command VALUES ('npc setmovetype', 1, 2, 'Syntax: .npc setmovetype [#creature_guid] stay/random/way [NODEL]Set for creature pointed by #creature_guid (or selected if #creature_guid not provided) movement type and move it to respawn position (if creature alive). Any existing waypoints for creature will be removed from the database if you do not use NODEL. If the creature is dead then movement type will applied at creature respawn.Make sure you use NODEL, if you want to keep the waypoints.');
INSERT INTO command VALUES ('npc setmovetype', 6, 2, 'Syntax: .npc setmovetype [#creature_guid] stay/random/way [NODEL]

Set for creature pointed by #creature_guid (or selected if #creature_guid not provided) movement type and move it to respawn position (if creature alive). Any existing waypoints for creature will be removed from the database if you do not use NODEL. If the creature is dead then movement type will applied at creature respawn.
Make sure you use NODEL, if you want to keep the waypoints.');
INSERT INTO command VALUES ('npc setphase', 4, 2, 'Syntax: .npc setphase #phasemask

Selected unit or pet phasemask changed to #phasemask with related world vision update for players. In creature case state saved to DB and persistent. In pet case change active until in game phase changed for owner, owner re-login, or GM-mode enable/disable..');
INSERT INTO command VALUES ('npc spawndist', 1, 2, 'Syntax: .npc spawndist #distAdjust spawndistance of selected creature to dist.');
INSERT INTO command VALUES ('npc spawndist', 6, 2, 'Syntax: .npc spawndist #dist

Adjust spawndistance of selected creature to dist.');
INSERT INTO command VALUES ('npc spawntime', 1, 2, 'Syntax: .npc spawntime #time Adjust spawntime of selected creature to time.');
INSERT INTO command VALUES ('npc spawntime', 6, 2, 'Syntax: .npc spawntime #time 

Adjust spawntime of selected creature to time.');
INSERT INTO command VALUES ('npc subname', 1, 2, 'Syntax: .npc subname $NameChange the subname of the selected creature or player to $Name.Command disabled.');
INSERT INTO command VALUES ('npc subname', 6, 2, 'Syntax: .npc subname $Name

Change the subname of the selected creature or player to $Name.

Command disabled.');
INSERT INTO command VALUES ('npc tame', 1, 2, 'Syntax: .npc tameTame selected creature (tameable non pet creature). You don''t must have pet.');
INSERT INTO command VALUES ('npc tame', 6, 2, 'Syntax: .npc tame

Tame selected creature (tameable non pet creature). You don''t must have pet.');
INSERT INTO command VALUES ('npc textemote', 1, 1, 'Syntax: .npc textemote #emoteidMake the selected creature to do textemote with an emote of id #emoteid.');
INSERT INTO command VALUES ('npc textemote', 6, 1, 'Syntax: .npc textemote #emoteid

Make the selected creature to do textemote with an emote of id #emoteid.');
INSERT INTO command VALUES ('npc unfollow', 1, 2, 'Syntax: .npc unfollowSelected creature (non pet) stop follow you.');
INSERT INTO command VALUES ('npc unfollow', 6, 2, 'Syntax: .npc unfollow

Selected creature (non pet) stop follow you.');
INSERT INTO command VALUES ('npc whisper', 1, 1, 'Syntax: .npc whisper #playerguid #textMake the selected npc whisper #text to  #playerguid.');
INSERT INTO command VALUES ('npc whisper', 6, 1, 'Syntax: .npc whisper #playerguid #text
Make the selected npc whisper #text to  #playerguid.');
INSERT INTO command VALUES ('npc yell', 7, 1, 'Syntax: .npc yell #text
Make the selected npc yells #text.');
INSERT INTO command VALUES ('pdump load', 1, 3, 'Syntax: .pdump load $filename $account [$newname] [$newguid]Load character dump from dump file into character list of $account with saved or $newname, with saved (or first free) or $newguid guid.');
INSERT INTO command VALUES ('pdump load', 6, 3, 'Syntax: .pdump load $filename $account [$newname] [$newguid]
Load character dump from dump file into character list of $account with saved or $newname, with saved (or first free) or $newguid guid.');
INSERT INTO command VALUES ('pdump write', 1, 3, 'Syntax: .pdump write $filename $playerNameOrGUIDWrite character dump with name/guid $playerNameOrGUID to file $filename.');
INSERT INTO command VALUES ('pdump write', 6, 3, 'Syntax: .pdump write $filename $playerNameOrGUID
Write character dump with name/guid $playerNameOrGUID to file $filename.');
INSERT INTO command VALUES ('pinfo', 1, 2, 'Syntax: .pinfo [$player_name]Output account information for selected player or player find by $player_name.');
INSERT INTO command VALUES ('pinfo', 6, 2, 'Syntax: .pinfo [$player_name]

Output account information for selected player or player find by $player_name.');
INSERT INTO command VALUES ('pool', 7, 2, 'Syntax: .pool #pool_id

Pool information and full list creatures/gameobjects included in pool.');
INSERT INTO command VALUES ('pool list', 7, 2, 'Syntax: .pool list

List of pools with spawn in current map (only work in instances. Non-instanceable maps share pool system state os useless attempt get all pols at all continents.');
INSERT INTO command VALUES ('pool spawns', 7, 2, 'Syntax: .pool spawns #pool_id

List current creatures/objects listed in pools (or in specific #pool_id) and spawned (added to grid data, not meaning show in world.');
INSERT INTO command VALUES ('quest add', 1, 3, 'Syntax: .quest add #quest_idAdd to character quest log quest #quest_id. Quest started from item can''t be added by this command but correct .additem call provided in command output.');
INSERT INTO command VALUES ('quest add', 6, 3, 'Syntax: .quest add #quest_id

Add to character quest log quest #quest_id. Quest started from item can''t be added by this command but correct .additem call provided in command output.');
INSERT INTO command VALUES ('quest complete', 1, 3, 'Syntax: .quest complete #questidMark all quest objectives as completed for target character active quest. After this target character can go and get quest reward.');
INSERT INTO command VALUES ('quest complete', 6, 3, 'Syntax: .quest complete #questid
Mark all quest objectives as completed for target character active quest. After this target character can go and get quest reward.');
INSERT INTO command VALUES ('quest remove', 1, 3, 'Syntax: .quest remove #quest_idSet quest #quest_id state to not completed and not active (and remove from active quest list) for selected player.');
INSERT INTO command VALUES ('quest remove', 6, 3, 'Syntax: .quest remove #quest_id

Set quest #quest_id state to not completed and not active (and remove from active quest list) for selected player.');
INSERT INTO command VALUES ('quit', 7, 4, 'Syntax: quit

Close RA connection. Command must be typed fully (quit).');
INSERT INTO command VALUES ('recall', 1, 1, 'Syntax: .recall [$playername]Teleport $playername or selected player to the place where he has been before last use of a teleportation command. If no $playername is entered and no player is selected, it will teleport you.');
INSERT INTO command VALUES ('recall', 6, 1, 'Syntax: .recall [$playername]

Teleport $playername or selected player to the place where he has been before last use of a teleportation command. If no $playername is entered and no player is selected, it will teleport you.');
INSERT INTO command VALUES ('reload all', 1, 3, 'Syntax: .reload allReload all tables with reload support added and that can be _safe_ reloaded.');
INSERT INTO command VALUES ('reload all', 6, 3, 'Syntax: .reload all

Reload all tables with reload support added and that can be _safe_ reloaded.');
INSERT INTO command VALUES ('reload all_achievement', 4, 3, 'Syntax: .reload all_achievement

Reload all `achievement_*` tables if reload support added for this table and this table can be _safe_ reloaded.');
INSERT INTO command VALUES ('reload all_area', 1, 3, 'Syntax: .reload all_areaReload all `areatrigger_*` tables if reload support added for this table and this table can be _safe_ reloaded.');
INSERT INTO command VALUES ('reload all_area', 6, 3, 'Syntax: .reload all_area

Reload all `areatrigger_*` tables if reload support added for this table and this table can be _safe_ reloaded.');
INSERT INTO command VALUES ('reload all_eventai', 7, 3, 'Syntax: .reload all_eventai

Reload `creature_ai_*` tables if reload support added for these tables and these tables can be _safe_ reloaded.');
INSERT INTO command VALUES ('reload all_item', 7, 3, 'Syntax: .reload all_item

Reload `item_required_target`, `page_texts` and `item_enchantment_template` tables.');
INSERT INTO command VALUES ('reload all_locales', 1, 3, 'Syntax: .reload all_localesReload all `locales_*` tables with reload support added and that can be _safe_ reloaded.');
INSERT INTO command VALUES ('reload all_locales', 6, 3, 'Syntax: .reload all_locales

Reload all `locales_*` tables with reload support added and that can be _safe_ reloaded.');
INSERT INTO command VALUES ('reload all_loot', 1, 3, 'Syntax: .reload all_lootReload all `*_loot_template` tables. This can be slow operation with lags for server run.');
INSERT INTO command VALUES ('reload all_loot', 6, 3, 'Syntax: .reload all_loot

Reload all `*_loot_template` tables. This can be slow operation with lags for server run.');
INSERT INTO command VALUES ('reload all_npc', 7, 3, 'Syntax: .reload all_npc

Reload `points_of_interest` and `npc_*` tables if reload support added for these tables and these tables can be _safe_ reloaded.');
INSERT INTO command VALUES ('reload all_quest', 1, 3, 'Syntax: .reload all_questReload all quest related tables if reload support added for this table and this table can be _safe_ reloaded.');
INSERT INTO command VALUES ('reload all_quest', 6, 3, 'Syntax: .reload all_quest

Reload all quest related tables if reload support added for this table and this table can be _safe_ reloaded.');
INSERT INTO command VALUES ('reload all_scripts', 7, 3, 'Syntax: .reload all_scripts

Reload `dbscripts_on_*` tables.');
INSERT INTO command VALUES ('reload all_spell', 1, 3, 'Syntax: .reload all_spellReload all `spell_*` tables with reload support added and that can be _safe_ reloaded.');
INSERT INTO command VALUES ('reload all_spell', 6, 3, 'Syntax: .reload all

Reload all `spell_*` tables with reload support added and that can be _safe_ reloaded.');
INSERT INTO command VALUES ('reload config', 1, 3, 'Syntax: .reload configReload config settings (by default stored in mangosd.conf). Not all settings can be change at reload: some new setting values will be ignored until restart, some values will applied with delay or only to new objects/maps, some values will explicitly rejected to change at reload.');
INSERT INTO command VALUES ('reload config', 6, 3, 'Syntax: .reload config

Reload config settings (by default stored in mangosd.conf). Not all settings can be change at reload: some new setting values will be ignored until restart, some values will applied with delay or only to new objects/maps, some values will explicitly rejected to change at reload.');
INSERT INTO command VALUES ('repairitems', 1, 2, 'Syntax: .repairitemsRepair all selected player''s items.');
INSERT INTO command VALUES ('repairitems', 6, 2, 'Syntax: .repairitems

Repair all selected player''s items.');
INSERT INTO command VALUES ('reset achievements', 4, 3, 'Syntax: .reset achievements [$playername]

Reset achievements data for selected or named (online or offline) character. Achievements for persistance progress data like completed quests/etc re-filled at reset. Achievements for events like kills/casts/etc will lost.');
INSERT INTO command VALUES ('reset all', 1, 3, 'Syntax: .reset all spellsSyntax: .reset all talentsRequest reset spells or talents at next login each existed character.');
INSERT INTO command VALUES ('reset all', 2, 3, 'Syntax: .reset all spells

Syntax: .reset all talents

Request reset spells or talents at next login each existed character.');
INSERT INTO command VALUES ('reset all', 4, 3, 'Syntax: .reset all spells

Syntax: .reset all talents

Request reset spells or talents (including talents for all character''s pets if any) at next login each existed character.');
INSERT INTO command VALUES ('reset honor', 1, 3, 'Syntax: .reset honor [Playername]  Reset all honor data for targeted character.');
INSERT INTO command VALUES ('reset honor', 6, 3, 'Syntax: .reset honor [Playername]
  Reset all honor data for targeted character.');
INSERT INTO command VALUES ('reset level', 1, 3, 'Syntax: .reset level [Playername]  Reset level to 1 including reset stats and talents.  Equipped items with greater level requirement can be lost.');
INSERT INTO command VALUES ('reset level', 6, 3, 'Syntax: .reset level [Playername]
  Reset level to 1 including reset stats and talents.  Equipped items with greater level requirement can be lost.');
INSERT INTO command VALUES ('reset specs', 4, 3, 'Syntax: .reset specs [Playername]
  Removes all talents (for all specs) of the targeted player or named player. Playername can be name of offline character. With player talents also will be reset talents for all character''s pets if any.');
INSERT INTO command VALUES ('reset spells', 1, 3, 'Syntax: .reset spells [Playername]  Removes all non-original spells from spellbook.. Playername can be name of offline character.');
INSERT INTO command VALUES ('reset spells', 6, 3, 'Syntax: .reset spells [Playername]
  Removes all non-original spells from spellbook.
. Playername can be name of offline character.');
INSERT INTO command VALUES ('reset stats', 1, 3, 'Syntax: .reset stats [Playername]  Resets(recalculate) all stats of the targeted player to their original VALUESat current level.');
INSERT INTO command VALUES ('reset stats', 6, 3, 'Syntax: .reset stats [Playername]
  Resets(recalculate) all stats of the targeted player to their original VALUESat current level.');
INSERT INTO command VALUES ('reset talents', 1, 3, 'Syntax: .reset talents [Playername]  Removes all talents of the targeted player. Playername can be name of offline character.');
INSERT INTO command VALUES ('reset talents', 2, 3, 'Syntax: .reset talents [Playername]
  Removes all talents of the targeted player. Playername can be name of offline character.');
INSERT INTO command VALUES ('reset talents', 4, 3, 'Syntax: .reset talents [Playername]
  Removes all talents (current spec) of the targeted player or pet or named player. With player talents also will be reset talents for all character''s pets if any.');
INSERT INTO command VALUES ('respawn', 1, 3, 'Syntax: .respawnRespawn selected creature or respawn all nearest creatures (if none selected) and GO without waiting respawn time expiration.');
INSERT INTO command VALUES ('respawn', 6, 3, 'Syntax: .respawn

Respawn selected creature or respawn all nearest creatures (if none selected) and GO without waiting respawn time expiration.');
INSERT INTO command VALUES ('revive', 1, 3, 'Syntax: .reviveRevive the selected player. If no player is selected, it will revive you.');
INSERT INTO command VALUES ('revive', 6, 3, 'Syntax: .revive

Revive the selected player. If no player is selected, it will revive you.');
INSERT INTO command VALUES ('save', 1, 0, 'Syntax: .saveSaves your character.');
INSERT INTO command VALUES ('save', 6, 0, 'Syntax: .save

Saves your character.');
INSERT INTO command VALUES ('saveall', 1, 1, 'Syntax: .saveallSave all characters in game.');
INSERT INTO command VALUES ('saveall', 6, 1, 'Syntax: .saveall

Save all characters in game.');
INSERT INTO command VALUES ('send items', 1, 3, 'Syntax: .send items #playername #subject"" ""#text"" itemid1[:count1] itemid2[:count2] ... itemidN[:countN]Send a mail to a player. Subject and mail text must be in """". If for itemid not provided related count values then expected 1, if count > max items in stack then items will be send in required amount stacks. All stacks amount in mail limited to 12."');
INSERT INTO command VALUES ('send items', 6, 3, 'Syntax: .send items #playername "#subject" "#text" itemid1[:count1] itemid2[:count2] ... itemidN[:countN]

Send a mail to a player. Subject and mail text must be in "". If for itemid not provided related count values then expected 1, if count > max items in stack then items will be send in required amount stacks. All stacks amount in mail limited to 12.');
INSERT INTO command VALUES ('send mail', 1, 1, 'Syntax: .send mail #playername #subject"" ""#text""Send a mail to a player. Subject and mail text must be in """"."');
INSERT INTO command VALUES ('send mail', 6, 1, 'Syntax: .send mail #playername "#subject" "#text"

Send a mail to a player. Subject and mail text must be in "".');
INSERT INTO command VALUES ('send mass items', 7, 3, 'Syntax: .send mass items #racemask|$racename|alliance|horde|all "#subject" "#text" itemid1[:count1] itemid2[:count2] ... itemidN[:countN]

Send a mail to players. Subject and mail text must be in "". If for itemid not provided related count values then expected 1, if count > max items in stack then items will be send in required amount stacks. All stacks amount in mail limited to 12.');
INSERT INTO command VALUES ('send mass mail', 7, 3, 'Syntax: .send mass mail #racemask|$racename|alliance|horde|all "#subject" "#text"

Send a mail to players. Subject and mail text must be in "".');
INSERT INTO command VALUES ('send mass money', 7, 3, 'Syntax: .send mass money #racemask|$racename|alliance|horde|all "#subject" "#text" #money

Send mail with money to players. Subject and mail text must be in "".');
INSERT INTO command VALUES ('send message', 1, 3, 'Syntax: .send message $playername $messageSend screen message to player from ADMINISTRATOR.');
INSERT INTO command VALUES ('send message', 6, 3, 'Syntax: .send message $playername $message

Send screen message to player from ADMINISTRATOR.');
INSERT INTO command VALUES ('send money', 1, 3, 'Syntax: .send money #playername #subject"" ""#text"" #moneySend mail with money to a player. Subject and mail text must be in """"."');
INSERT INTO command VALUES ('send money', 6, 3, 'Syntax: .send money #playername "#subject" "#text" #money

Send mail with money to a player. Subject and mail text must be in "".');
INSERT INTO command VALUES ('server corpses', 1, 2, 'Syntax: .server corpsesTriggering corpses expire check in world.');
INSERT INTO command VALUES ('server corpses', 6, 2, 'Syntax: .server corpses

Triggering corpses expire check in world.');
INSERT INTO command VALUES ('server exit', 1, 4, 'Syntax: .server exitTerminate mangosd NOW. Exit code 0.');
INSERT INTO command VALUES ('server exit', 6, 4, 'Syntax: .server exit

Terminate mangosd NOW. Exit code 0.');
INSERT INTO command VALUES ('server idlerestart', 1, 3, 'Syntax: .server idlerestart #delayRestart the server after #delay seconds if no active connections are present (no players). Use #exist_code or 2 as program exist code.');
INSERT INTO command VALUES ('server idlerestart', 6, 3, 'Syntax: .server idlerestart #delay

Restart the server after #delay seconds if no active connections are present (no players). Use #exist_code or 2 as program exist code.');
INSERT INTO command VALUES ('server idlerestart cancel', 1, 3, 'Syntax: .server idlerestart cancelCancel the restart/shutdown timer if any.');
INSERT INTO command VALUES ('server idlerestart cancel', 6, 3, 'Syntax: .server idlerestart cancel

Cancel the restart/shutdown timer if any.');
INSERT INTO command VALUES ('server idleshutdown', 1, 3, 'Syntax: .server idleshutdown #delay [#exist_code]Shut the server down after #delay seconds if no active connections are present (no players). Use #exist_code or 0 as program exist code.');
INSERT INTO command VALUES ('server idleshutdown', 6, 3, 'Syntax: .server idleshutdown #delay [#exist_code]

Shut the server down after #delay seconds if no active connections are present (no players). Use #exist_code or 0 as program exist code.');
INSERT INTO command VALUES ('server idleshutdown cancel', 1, 3, 'Syntax: .server idleshutdown cancelCancel the restart/shutdown timer if any.');
INSERT INTO command VALUES ('server idleshutdown cancel', 6, 3, 'Syntax: .server idleshutdown cancel

Cancel the restart/shutdown timer if any.');
INSERT INTO command VALUES ('server info', 1, 0, 'Syntax: .server infoDisplay server version and the number of connected players.');
INSERT INTO command VALUES ('server info', 6, 0, 'Syntax: .server info

Display server version and the number of connected players.');
INSERT INTO command VALUES ('server log filter', 7, 4, 'Syntax: .server log filter [($filtername|all) (on|off)]

Show or set server log filters. If used "all" then all filters will be set to on/off state.');
INSERT INTO command VALUES ('server log level', 7, 4, 'Syntax: .server log level [#level]

Show or set server log level (0 - errors only, 1 - basic, 2 - detail, 3 - debug).');
INSERT INTO command VALUES ('server motd', 1, 0, 'Syntax: .server motdShow server Message of the day.');
INSERT INTO command VALUES ('server motd', 6, 0, 'Syntax: .server motd

Show server Message of the day.');
INSERT INTO command VALUES ('server plimit', 1, 3, 'Syntax: .server plimit [#num|-1|-2|-3|reset|player|moderator|gamemaster|administrator]Without arg show current player amount and security level limitations for login to server, with arg set player linit ($num > 0) or securiti limitation ($num < 0 or security leme name. With `reset` sets player limit to the one in the config file');
INSERT INTO command VALUES ('server plimit', 6, 3, 'Syntax: .server plimit [#num|-1|-2|-3|reset|player|moderator|gamemaster|administrator]

Without arg show current player amount and security level limitations for login to server, with arg set player linit ($num > 0) or securiti limitation ($num < 0 or security leme name. With `reset` sets player limit to the one in the config file');
INSERT INTO command VALUES ('server restart', 1, 3, 'Syntax: .server restart #delayRestart the server after #delay seconds. Use #exist_code or 2 as program exist code.');
INSERT INTO command VALUES ('server restart', 6, 3, 'Syntax: .server restart #delay

Restart the server after #delay seconds. Use #exist_code or 2 as program exist code.');
INSERT INTO command VALUES ('server restart cancel', 1, 3, 'Syntax: .server restart cancelCancel the restart/shutdown timer if any.');
INSERT INTO command VALUES ('server restart cancel', 6, 3, 'Syntax: .server restart cancel

Cancel the restart/shutdown timer if any.');
INSERT INTO command VALUES ('server set motd', 1, 3, 'Syntax: .server set motd $MOTDSet server Message of the day.');
INSERT INTO command VALUES ('server set motd', 6, 3, 'Syntax: .server set motd $MOTD

Set server Message of the day.');
INSERT INTO command VALUES ('server shutdown', 7, 3, 'Syntax: .server shutdown #delay [#exit_code]

Shut the server down after #delay seconds. Use #exit_code or 0 as program exit code.');
INSERT INTO command VALUES ('server shutdown cancel', 1, 3, 'Syntax: .server shutdown cancelCancel the restart/shutdown timer if any.');
INSERT INTO command VALUES ('server shutdown cancel', 6, 3, 'Syntax: .server shutdown cancel

Cancel the restart/shutdown timer if any.');
INSERT INTO command VALUES ('setskill', 1, 3, 'Syntax: .setskill #skill #level [#max]Set a skill of id #skill with a current skill value of #level and a maximum value of #max (or equal current maximum if not provide) for the selected character. If no character is selected, you learn the skill.');
INSERT INTO command VALUES ('setskill', 6, 3, 'Syntax: .setskill #skill #level [#max]

Set a skill of id #skill with a current skill value of #level and a maximum value of #max (or equal current maximum if not provide) for the selected character. If no character is selected, you learn the skill.');
INSERT INTO command VALUES ('showarea', 1, 3, 'Syntax: .showarea #areaidReveal the area of #areaid to the selected character. If no character is selected, reveal this area to you.');
INSERT INTO command VALUES ('showarea', 6, 3, 'Syntax: .showarea #areaid

Reveal the area of #areaid to the selected character. If no character is selected, reveal this area to you.');
INSERT INTO command VALUES ('stable', 7, 3, 'Syntax: .stable

Show your pet stable.');
INSERT INTO command VALUES ('start', 1, 0, 'Syntax: .startTeleport you to the starting area of your character.');
INSERT INTO command VALUES ('start', 6, 0, 'Syntax: .start

Teleport you to the starting area of your character.');
INSERT INTO command VALUES ('taxicheat', 1, 1, 'Syntax: .taxicheat on/offTemporary grant access or remove to all taxi routes for the selected character. If no character is selected, hide or reveal all routes to you.Visited taxi nodes sill accessible after removing access.');
INSERT INTO command VALUES ('taxicheat', 6, 1, 'Syntax: .taxicheat on/off

Temporary grant access or remove to all taxi routes for the selected character. If no character is selected, hide or reveal all routes to you.

Visited taxi nodes sill accessible after removing access.');
INSERT INTO command VALUES ('tele', 1, 1, 'Syntax: .tele #locationTeleport player to a given location.');
INSERT INTO command VALUES ('tele', 6, 1, 'Syntax: .tele #location

Teleport player to a given location.');
INSERT INTO command VALUES ('tele add', 1, 3, 'Syntax: .tele add $nameAdd current your position to .tele command target locations list with name $name.');
INSERT INTO command VALUES ('tele add', 6, 3, 'Syntax: .tele add $name

Add current your position to .tele command target locations list with name $name.');
INSERT INTO command VALUES ('tele del', 1, 3, 'Syntax: .tele del $nameRemove location with name $name for .tele command locations list.');
INSERT INTO command VALUES ('tele del', 6, 3, 'Syntax: .tele del $name

Remove location with name $name for .tele command locations list.');
INSERT INTO command VALUES ('tele group', 1, 1, 'Syntax: .tele group#locationTeleport a selected player and his group members to a given location.');
INSERT INTO command VALUES ('tele group', 6, 1, 'Syntax: .tele group#location

Teleport a selected player and his group members to a given location.');
INSERT INTO command VALUES ('tele name', 1, 1, 'Syntax: .tele name [#playername] #locationTeleport the given character to a given location. Character can be offline.');
INSERT INTO command VALUES ('tele name', 6, 1, 'Syntax: .tele name [#playername] #location

Teleport the given character to a given location. Character can be offline.');
INSERT INTO command VALUES ('ticket', 7, 2, 'Syntax: .ticket #id

Acts as an alias of: ".ticket read"
');
INSERT INTO command VALUES ('ticket discard', 7, 2, 'Syntax: .ticket discard #id [$conclusion]

Close GM ticket with number #id as discarded. If $conclusion is provided, it will be visible to the author as well.');
INSERT INTO command VALUES ('ticket escalate', 7, 2, 'Syntax: .ticket escalate #id

Attempt to escalate GM ticket with number #id. Current assignee will be unassigned on success.');
INSERT INTO command VALUES ('ticket go', 7, 2, 'Syntax: .ticket go #id

Attempt to teleport to the location where GM ticket with number #id was originally created.');
INSERT INTO command VALUES ('ticket goname', 7, 2, 'Syntax: .ticket goname #id

Attempt to teleport to the author of the GM ticket with number #id.');
INSERT INTO command VALUES ('ticket note', 7, 2, 'Syntax: .ticket note #id $message

Add a note visible only to GMs to the GM ticket with number #id.');
INSERT INTO command VALUES ('ticket read', 7, 2, 'Syntax: .ticket read #id

Show contents of GM ticket with number #id.');
INSERT INTO command VALUES ('ticket resolve', 7, 2, 'Syntax: .ticket resolve #id [$conclusion]

Close GM ticket with number #id as resolved. If $conclusion is provided, it will be visible to player as well.');
INSERT INTO command VALUES ('ticket sort', 7, 2, 'Syntax: .ticket sort #id #categoryid

Attempt to assign the GM ticket with number #id with a category by id #categoryid.');
INSERT INTO command VALUES ('ticket whisper', 7, 2, 'Syntax: .ticket whisper #id $message

Attempt to answer in-game GM ticket with number #id by sending whisper with $message. Ticket will be assigned regardless of author''s online status.');
INSERT INTO command VALUES ('tickets', 7, 2, 'Syntax: .tickets [on|off|[#categoryid #max|#max] [online]]

If "on"/"off" provided, enable or disable in-game GM ticket queue notifications and GM ticket alerts. Acts as an alias of ".tickets list" otherwise.
');
INSERT INTO command VALUES ('tickets list', 7, 2, 'Syntax: .tickets list [#categoryid #max|#max] [online]

Show current GM tickets queue. If #categoryid is provided, show only GM tickets from that category.');
INSERT INTO command VALUES ('tickets queue', 7, 3, 'Syntax: .tickets queue on|off

Enable or disable GM tickets queue until next restart or administrator''s command.');
INSERT INTO command VALUES ('titles add', 6, 2, 'Syntax: .titles add #title
Add title #title (id or shift-link) to known titles list for selected player.');
INSERT INTO command VALUES ('titles current', 6, 2, 'Syntax: .titles current #title
Set title #title (id or shift-link) as current selected titl for selected player. If title not in known title list for player then it will be added to list.');
INSERT INTO command VALUES ('titles remove', 6, 2, 'Syntax: .titles remove #title
Remove title #title (id or shift-link) from known titles list for selected player.');
INSERT INTO command VALUES ('titles setmask', 6, 2, 'Syntax: .titles setmask #mask

Allows user to use all titles from #mask.

 #mask=0 disables the title-choose-field');
INSERT INTO command VALUES ('trigger', 7, 2, 'Syntax: .trigger [#trigger_id|$trigger_shift-link|$trigger_target_shift-link]

Show detail infor about areatrigger with id #trigger_id or trigger id associated with shift-link. If areatrigger id or shift-link not provided then selected nearest areatrigger at current map.');
INSERT INTO command VALUES ('trigger active', 7, 2, 'Syntax: .trigger active

Show list of areatriggers with activation zone including current character position.');
INSERT INTO command VALUES ('trigger near', 7, 2, 'Syntax: .trigger near [#distance]

Output areatriggers at distance #distance from player. If #distance not provided use 10 as default value.');
INSERT INTO command VALUES ('unaura', 1, 3, 'Syntax: .unaura #spellidRemove aura due to spell #spellid from the selected Unit.');
INSERT INTO command VALUES ('unaura', 6, 3, 'Syntax: .unaura #spellid

Remove aura due to spell #spellid from the selected Unit.');
INSERT INTO command VALUES ('unban account', 1, 3, 'Syntax: .unban account $NameUnban accounts for account name pattern.');
INSERT INTO command VALUES ('unban account', 6, 3, 'Syntax: .unban account $Name
Unban accounts for account name pattern.');
INSERT INTO command VALUES ('unban character', 1, 3, 'Syntax: .unban character $NameUnban accounts for character name pattern.');
INSERT INTO command VALUES ('unban character', 6, 3, 'Syntax: .unban character $Name
Unban accounts for character name pattern.');
INSERT INTO command VALUES ('unban ip', 1, 3, 'Syntax : .unban ip $IpUnban accounts for IP pattern.');
INSERT INTO command VALUES ('unban ip', 6, 3, 'Syntax : .unban ip $Ip
Unban accounts for IP pattern.');
INSERT INTO command VALUES ('unlearn', 1, 3, 'Syntax: .unlearn #spell [all]Unlearn for selected player a spell #spell.  If ''all'' provided then all ranks unlearned.');
INSERT INTO command VALUES ('unlearn', 6, 3, 'Syntax: .unlearn #spell [all]

Unlearn for selected player a spell #spell.  If ''all'' provided then all ranks unlearned.');
INSERT INTO command VALUES ('unmute', 1, 1, 'Syntax: .unmute $playerNameRestore chat messaging for any character from account of character $playerName.');
INSERT INTO command VALUES ('unmute', 6, 1, 'Syntax: .unmute [$playerName]

Restore chat messaging for any character from account of character $playerName (or selected). Character can be ofline.');
INSERT INTO command VALUES ('waterwalk', 1, 2, 'Syntax: .waterwalk on/offSet on/off waterwalk state for selected player.');
INSERT INTO command VALUES ('waterwalk', 6, 2, 'Syntax: .waterwalk on/off

Set on/off waterwalk state for selected player.');
INSERT INTO command VALUES ('wchange', 1, 3, 'Syntax: .wchange #weathertype #statusSet current weather to #weathertype with an intensity of #status.#weathertype can be 1 for rain, 2 for snow, and 3 for sand. #status can be 0 for disabled, and 1 for enabled.');
INSERT INTO command VALUES ('wchange', 6, 3, 'Syntax: .wchange #weathertype #status

Set current weather to #weathertype with an intensity of #status.

#weathertype can be 1 for rain, 2 for snow, and 3 for sand. #status can be 0 for disabled, and 1 for enabled.');
INSERT INTO command VALUES ('whispers', 1, 1, 'Syntax: .whispers on|offEnable/disable accepting whispers by GM from players. By default use mangosd.conf setting.');
INSERT INTO command VALUES ('whispers', 6, 1, 'Syntax: .whispers on|off
Enable/disable accepting whispers by GM from players. By default use mangosd.conf setting.');
INSERT INTO command VALUES ('wp add', 7, 2, 'Syntax: .wp add [Selected Creature or dbGuid] [pathId [wpOrigin] ]');
INSERT INTO command VALUES ('wp export', 7, 3, 'Syntax: .wp export [#creature_guid or Select a Creature] $filename');
INSERT INTO command VALUES ('wp modify', 7, 2, 'Syntax: .wp modify command [dbGuid, id] [value]
where command must be one of: waittime  | scriptid | orientation | del | move
If no waypoint was selected, one can be chosen with dbGuid and id.
The commands have the following meaning:
 waittime (Set the time the npc will wait at a point (in ms))
 scriptid (Set the DB-Script that will be executed when the wp is reached)
 orientation (Set the orientation of this point) 
 del (Remove the waypoint from the path)
 move (Move the wayoint to the current position of the player)');
INSERT INTO command VALUES ('wp show', 7, 2, 'Syntax: .wp show command [dbGuid] [pathId [wpOrigin] ]
where command can have one of the following values
on (to show all related wp)
first (to see only first one)
last (to see only last one)
off (to hide all related wp)
info (to get more info about theses wp)

For using info you have to do first show on and than select a Visual-Waypoint and do the show info!
with pathId and wpOrigin you can specify which path to show (optional)');
