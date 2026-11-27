# Modding Changes for 1.0.0.3

来源: https://brotato.wiki.spellsandguns.com/Modding_Changes_for_1.0.0.3

This page outlines changes in Patch 1.0.0.3 that relate specifically to Modding.

## ModLoader Update (v6)

ModLoader has been updated to v6. Full details of this release, and the new features it introduces, are on the ModLoader GitHub, here:

* https://github.com/GodotModding/godot-mod-loader/releases/tag/v6.0.0

Note that existing mods may have breaking changes. See more details on the ModLoader wiki, here:

* https://github.com/GodotModding/godot-mod-loader/wiki/Breaking-Changes

## Mod Uploader

The mod uploader now allows modders to tag their items. The available tags are:

* Characters
* Weapons
* Items
* GUI
* New Mechanics
* Reworks
* Cheats
* Challenges
* Utilities
* Translations

## List of New IDs

The new IDs for characters, weapons and items are:

| Name | ID | Type |
| --- | --- | --- |
| [Apprentice]  Apprentice | `character_apprentice` | Character |
| [Fisherman]  Fisherman | `character_fisherman` | Character |
| [Cryptid]  Cryptid | `character_cryptid` | Character |
| [Golem]  Golem | `character_golem` | Character |
| [King]  King | `character_king` | Character |
| [Renegade]  Renegade | `chal_renegade` | Character |
| [Chain Gun]  Chain Gun | `weapon_chain_gun` | Weapon |
| [Claw]  Claw | `weapon_claw` | Weapon |
| [Drill]  Drill | `weapon_drill` | Weapon |
| [Excalibur]  Excalibur | `weapon_excalibur` | Weapon |
| [Quarterstaff]  Quarterstaff | `weapon_fighting_stick` | Weapon |
| [Gatling Laser]  Gatling Laser | `weapon_gatling_laser` | Weapon |
| [Scythe]  Scythe | `weapon_scythe` | Weapon |
| [Fairy]  Fairy | `item_fairy` | Item |
| [Lure]  Lure | `item_lure` | Item |
| [Pocket Factory]  Pocket Factory | `item_pocket_factory` | Item |
| [Shackles]  Shackles | `item_shackles` | Item |
| [Sharp Bullet]  Sharp Bullet | `item_sharp_bullet` | Item |
| [Stone Skin]  Stone Skin | `item_stone_skin` | Item |

## Effects & Stats

### New Stat

There is 1 new stat: `speed_cap`

### New Effects

There are many new effects:

*See also: Modding Effects, which lists every effect in vanilla, including these ones!*

| Key | Text Key | Description | Values | Notes | Used By |
| --- | --- | --- | --- | --- | --- |
| `accuracy` | `EFFECT_ACCURACY` | +/-x % accuracy | Number (%) |  | [Renegade]  Renegade |
| `cryptid` | `effect_cryptid` | Gain {0} material and XP for every living tree at the end of a wave | Number (int) |  | [Cryptid]  Cryptid |
| `extra_loot_aliens_next_wave` | `effect_extra_loot_aliens_next_wave` | +x additional loot aliens appear during the next wave | Number (int) | Applied with `custom_key` | [Lure]  Lure |
| `guaranteed_shop_items` | `effect_guaranteed_shop_item` | Shops always sell x | Key = Item ID | Applied with `custom_key` | [Fisherman]  Fisherman |
| `no_heal` | `effect_no_heal` | You can't heal in any way | Bool (0/1) |  | [Golem]  Golem |
| `projectiles` | `EFFECT_PROJECTILES` | +x projectiles | Number (int) |  | [Renegade]  Renegade |
| `specific_items_price` | `EFFECT_SPECIFIC_ITEM_PRICE` | +/- x price | Key = Item ID | Applied with `custom_key` | [Fisherman]  Fisherman |
| `stats_below_half_health` | `effect_stat_below_half_health` | {STAT/VALUE} when you have less than 50% health | Key = stat | Applied with `custom_key` | [Golem]  Golem |
| `stats_on_level_up` | `EFFECT_STAT_ON_LEVEL_UP` | {STAT/VALUE} when you level up | Key = stat | Applied with `custom_key` | [Apprentice]  Apprentice |
| `temp_stats_on_dodge` | `EFFECT_TEMP_STAT_ON_DODGE` | {STAT/VALUE} when you dodge | Key = stat | Applied with `custom_key` | [Cryptid]  Cryptid |
| `tier_i_weapon_effects` | `EFFECT_TIER_I_WEAPON_BONUS` | {STAT/VALUE} for every Tier 1 weapon | Key = stat | Applied with `custom_key` | [King]  King |
| `tier_iv_weapon_effects` | `EFFECT_TIER_IV_WEAPON_BONUS` | {STAT/VALUE} for every Tier 4 weapon | Key = stat | Applied with `custom_key` | [King]  King |
| `tree_turrets` | `EFFECT_TREE_TURRET` | Killing a tree spawns a turret | Bool (0/1) |  | [Pocket Factory]  Pocket Factory |
| `upgraded_baits` | `effect_upgraded_baits` | Baits make special enemies spawn in all future waves | Bool (0/1) |  | [Fisherman]  Fisherman |
| `special_enemies_last_wave` | UNUSED | UNUSED | UNUSED | UNUSED | UNUSED |

### Cryptid Effect

* Added new effect, `cryptid`:
  + key: `cryptid`
  + text\_key: `effect_cryptid`
  + Translation: Gain {0} material and XP for every living tree at the end of a wave
  + Note: In v1.0.0.2, Cryptid used the text\_key `EFFECT_GAIN_STAT_FOR_EVERY_TREE`

### Changed Effects

One effect from pre-v1.0.0.0 has been expanded: `gain_stat_for_every_stat_effect`.

* It now also supports: `common_item` *(Tier 1)*, `legendary_item` *(Tier 4)*, `living_tree`.
* It also supports the number of a certain item that is currently held, using the key `item_X`, where `item_X` is an item ID.
  + Note that the item ID must start with `item_` for this to work.
* Previously, it could use any core stat, plus: `materials`, `structure`, `living_enemy`

## Debug Service

There are several new debug options available:

| Key | Type | Default | Notes |
| --- | --- | --- | --- |
| invisible | Bool | false | Player is invisible |
| randomize\_equipment | Bool | false | Start with 6 of a random weapon. Start with 10 - 500 materials. Start at level 10 - 26. |
| randomize\_waves | Bool | false | Every wave is randomised. Possible waves are 9 - 20 |
| hide\_wave\_timer | Bool | false | Hides the wave timer GUI |
| nullify\_enemy\_speed | Bool | false | Enemies cannot move |
| no\_enemies | Bool | false | Enemies will not spawn |
| debug\_enemies | Array of Enemy Resources | [] | Forces the specified enemy/enemies to spawn |
| spawn\_specific\_elite | String | "" | Forces the specified elite to spawn |

### Elite Spawning

To spawn a specific Elite: Enter an elite string for `spawn_specific_elite`, as one of the following.

* `elite_butcher`
* `elite_colossus`
* `elite_croco`
* `elite_demon`
* `elite_insect`
* `elite_mom`
* `elite_monk`
* `elite_rhino`

These names come from the resource (*.tres*) files in res://entities/units/enemies/elites/

You need to start a new run after setting this variable, as elites/hordes etc. are determined at the start of a run.

Note that this does not force an Elite to spawn on any wave. It only changes the Elite that will spawn on an Elite wave.

## Misc Changes

* For modders: *pause.tscn* and *pause.gd* moved out of ModLoader directory
