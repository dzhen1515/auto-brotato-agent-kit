# Beta Patches 1.0.0.x

来源: https://brotato.wiki.spellsandguns.com/Beta_Patches_1.0.0.x

This page covers all updates on version 1.0.0.x, which were made on the Beta branch leading up to the full release, when Brotato launched out of Early Access.

See also: Updates, Beta.

Where appropriate, coloured text shows the following: (Buff) (Nerf) (Tweak) (Bug Fix).

## Patch 1.0.0.3

* [Baby Elephant]  Baby Elephant: Tier II => tier I, price reduced (35 => 25)
* [Cyberball]  Cyberball: Tier I => tier II, price increased (25 => 35)
* For modders: *pause.tscn* and *pause.gd* moved out of ModLoader directory

## Patch 1.0.0.2-Hotfix

* Unannounced hotfix that fixes a code error, which was causing the game to crash if burning occurred.

## Patch 1.0.0.2

### Character Changes

* The following characters can now start with  [Wand]  Wand (Tweak)
  + [Well Rounded]  Well Rounded,  [Old]  Old,  [Saver]  Saver,  [Farmer]  Farmer,  [Mutant]  Mutant,  [Lucky]  Lucky,  [Entrepreneur]  Entrepreneur,  [Explorer]  Explorer,  [Soldier]  Soldier,  [Masochist]  Masochist
* **Cryptid**: ~~+10 Harvesting per living tree => +12 per tree~~
* **Cryptid**: Can now start with Ethereal weapons,  [Hand]  Hand,  [Pistol]  Pistol and  [SMG]  SMG (Tweak)
* **Cryptid**: +5 Trees => +6 (Buff)
* **Cryptid**: Clarified description (Tweak):
  + *Old*: "+10 Harvesting for every current living tree"
  + *New*: "Gain 12 material and XP for every living tree at the end of a wave"
  + *Note*: "This actually replaces the previous effect of +Harvesting per tree"
* **Fisherman**: +5 Max HP (Buff)
* **Fisherman**: -95% Bait price => -100% (Buff)
* [Generalist]  Generalist: Can no longer start with  [Crossbow]  Crossbow (Tweak)
* [Generalist]  Generalist: Can now start with  [Knife]  Knife,  [Shuriken]  Shuriken,  [Laser Gun]  Laser Gun (Tweak)
* **King**: Can now start with  [Spiky Shield]  Spiky Shield (Tweak)
* [Mage]  Mage: +5 Elemental Damage => +0 (Nerf)
* **Renegade**: Added an icon on common items in the shop that are not already owned by Renegade (Tweak)
* [Streamer]  Streamer: Can now start with Spiky Shield (Tweak)

### Item Changes

* [Alloy]  Alloy: +3 Elemental Damage (Buff)
* [Baby Elephant]  Baby Elephant: Tier I => Tier II (Nerf)
* [Baby Elephant]  Baby Elephant: Price slightly increased (30 => 35) (Nerf)
* [Blood Leech]  Blood Leech: Base price reduced 50 => 45 (Buff)
* [Blood Leech]  Blood Leech: -6 Harvesting => -4 (Buff)
* [Cyberball]  Cyberball: Price slightly decreased (30 => 25) (Buff)
* [Dangerous Bunny]  Dangerous Bunny: Limited (3) (Nerf)
* **Fairy**: -2 HP Regeneration for every Tier IV item you have (Nerf)
* [Hunting Trophy]  Hunting Trophy: Limited (3) (Tweak)
* **Lure**: Price increased (Nerf)
* [Medikit]  Medikit: +12 HP Regeneration => +10 (Nerf)
* [Medikit]  Medikit: +2 HP Regeneration every 5 seconds until the end of the wave (Buff)
* [Padding]  Padding: Limited (3) (Nerf)
* [Riposte]  Riposte: 50% chance to activate => 100% (Buff)
* **Stone Skin**: -2 Armor, now only interacts with permanent Armor (Nerf)

### Weapon Changes

* **Chain Gun**: 5 Damage => 3 (Nerf)
* **Claw**: -5% Attack Speed scaling (Nerf)
* **Claw**: Melee Damage doesn't scale with upgrades anymore (Nerf)
* **Claw**: Crit Chance 10/20/30/50% => 10/15/20/25% (Nerf)
* **Claw**: Crit Damage x2/2.25/2.5/3 => x2/2.15/2.3/2.5 (Nerf)
* **Drill**: Now shows the amount of materials gained (Tweak)
* [Hatchet]  Hatchet: 75% Melee Damage scaling => 100% (Buff)
* [Hatchet]  Hatchet: Cooldown 9/9/9/5 => 9/7/5/3 (Buff)
* [Revolver]  Revolver: Ranged Damage scaling 1/1.25/1.5/1.75 => 1/1.3/1.65/2 (Buff)
* [Double Barrel Shotgun]  Double Barrel Shotgun: Tier IV: -15% Piercing Damage => -30% (Nerf)
* [Double Barrel Shotgun]  Double Barrel Shotgun: Tier IV: 12 Damage => 9 (Nerf)
* [Double Barrel Shotgun]  Double Barrel Shotgun: Tier IV: Cooldown 55 => 60 (Nerf)
* [Taser]  Taser: Damage 5/5/5/10 => 6/6/6/12 (Buff)
* [Wand]  Wand: Elemental Damage scaling 50% => 50/65/80/100% (Buff)

### Enemy Changes

* Reduced the number of enemies spawned by the alien mom elite in its second phase (Buff)
* Reduced the number of projectiles shot by the demon elite in its third phase (Buff)

### Endless Changes

* The health of enemies in endless mode now increases slightly faster (Nerf)
* The rate of consumables' drops in endless mode now decreases a lot slower (Buff)
* The speed of enemies in endless mode now increases slower (Buff)
* Endless Harvesting decrease: 10% => 20% (Nerf)
* Endless materials drops now decrease slower and cap higher (Buff)
* Endless shop and rerolling prices now increase a lot slower (Buff)

### Misc Changes

* Runs with modified accessibility options that end up at 100% are now displayed as 100% runs instead of being the same as default runs (Tweak)
* Tweaked the number of trees spawning to be more consistent when having bonuses to trees (Tweak)

### Bug Fixes

* Fixed a bug where  [Esty's Couch]  Esty's Couch was interacting with  **Golem**'s temporary % Speed changes
* Fixed a bug where  **Golem** didn't get stat bonuses when the "HP bar on character" option was off
* Fixed a bug where  [Recycling Machine]  Recycling Machine wasn't displaying the materials gained from recycling items found in crates
* Fixed a bug where  [Chunky]  Chunky was tagged for HP Regeneration instead of Luck
* Fixed a bug where  [Improved Tools]  Improved Tools were tagged for Elemental Damage instead of Engineering
* Fixed some items not having tags:
  + **Fairy**: Added HP Regeneration
  + **Lure**: Added HP Regeneration
* Fixed a bug where enemies spawned by other normal enemies were also affected by modifiers to the number of enemies
* Fixed a bug where the experience gained by Harvesting could make the XP bar overflow

### Modding Changes

* Updated ModLoader to v6 - details of this release are on GitHub.
* Added new effect, `cryptid`:
  + key: `cryptid`
  + text\_key: `effect_cryptid`
  + Translation: Gain {0} material and XP for every living tree at the end of a wave
  + Note: In v1.0.0.2, Cryptid used the text\_key `EFFECT_GAIN_STAT_FOR_EVERY_TREE`

### Unlisted Changes

* Changed the Japanese translation for "Elemental" from "基本" to "属性" (as requested by Lily on Discord)

## Patch 1.0.0.1

### Modding Changes

* Upgraded ModLoader to v6 *(development preview version)*.
* Most mods will probably need to be updated because of that, though you might want to wait until the update hits the main branch.
* (see: https://github.com/GodotModding/godot-mod-loader/wiki/Breaking-Changes)

### Character Changes

* **Apprentice**: Updated possible starting weapons (Tweak)
* **Cryptid**: 80% Dodge cap => 70% (Nerf)
* **Cryptid**: +5% Attack Speed on dodge => +3% (Nerf)
* **Fisherman**: Special enemies spawn throughout wave 20 => Baits now also spawn special enemies throughout all future waves (Tweak)
* **King**: +50 Luck (Buff)
* **Renegade**: Renegade's % damage modification now also applies to Explosion Damage (Bug Fix)

### Item Changes

* [Baby Gecko]  Baby Gecko: -1% Life Steal => +10 Range (Buff)
* [Missile]  Missile: -6% Attack Speed => -4% (Buff)
* [Panda]  Panda: -12% Damage => -5% (Buff)
* **Pocket Factory**: Price increased (Nerf)
* **Sharp Bullet**: -30% Piercing Damage => -20% (Buff)
* **Sharp Bullet**: Unique (Tweak)
* [Spider]  Spider: -6% Dodge => -3% (Buff)
* [Spider]  Spider: -8 Harvesting => -5 (Buff)

### Enemy Changes

* Special fish enemies' collision box size increased (Tweak)
* Tweaked attack patterns of the bat/demon elite (Tweak)

### Misc Changes

* Added next wave's number in the "go" button in the shop

* Added icon popups when  **Golem** gets stat bonuses for being under half health

### Fixes

* Fixed a bug where characters were considered as items for some effects

## Patch 1.0.0.0

### Overview

* Added 5 new Elites
* Added 6 new Characters
* Added 7 new Weapons
* Added 6 new Items
* Added 12 new Challenges

### Changes

#### Unlisted Changes

* [Entrepreneur]  Entrepreneur: Can now start with  [Wrench]  Wrench and  [Pruner]  Pruner (Tweak)
* *This wasn't mentioned in the patch notes.*

#### Character Changes

* [Mage]  Mage: Can now start with  [Plank]  Plank (Tweak)
* [Jack]  Jack: +50% damage against bosses => +75% (Buff)

#### Item Changes

* [Big Arms]  Big Arms: +10 Melee Damage => +12 (Buff)
* [Big Arms]  Big Arms: +5 Ranged Damage => +6 (Buff)
* [Big Arms]  Big Arms: -2 Armor => -1 (Buff)
* [Community Support]  Community Support: Now unique (Tweak)
* [Diploma]  Diploma: +10% XP Gain => +20% (Buff)
* [Explosive Shells]  Explosive Shells: +15% Explosion Size (Buff)
* [Explosive Shells]  Explosive Shells: Price increased (100 => 120) (Tweak)
* [Gnome]  Gnome: +5 Elemental Damage => +10 (Buff)
* [Heavy Bullets]  Heavy Bullets: -10% Attack Speed => -5% (Buff)
* [Jet Pack]  Jet Pack: -6 Max HP => -5 (Buff)
* [Jet Pack]  Jet Pack: -2 Armor => -1 (Buff)
* [Mammoth]  Mammoth: +15 Melee Damage => +20 (Buff)
* [Mammoth]  Mammoth: +2 HP Regeneration => +5 (Buff)
* [Mammoth]  Mammoth: Price increased (115 => 130) (Tweak)
* [Medikit]  Medikit: +10 HP Regeneration => +12 (Buff)
* [Medikit]  Medikit: Price increased (90 => 95) (Tweak)
* [Night Goggles]  Night Goggles: -2 Armor => -1 (Buff)
* [Octopus]  Octopus: +5% Life Steal => +3% (Buff)
* [Octopus]  Octopus: +5 HP Regeneration (Buff)
* [Potato]  Potato: +3% Damage => +5% (Buff)
* [Potato]  Potato: +1 HP Regeneration => +2 (Buff)
* [Potato]  Potato: +5% Attack Speed (Buff)
* [Potato]  Potato: Price increased (85 => 95) (Tweak)
* [Ricochet]  Ricochet: -35% Damage => -25% (Buff)
* [Ricochet]  Ricochet: Price increased (100 => 110) (Tweak)
* [Robot Arm]  Robot Arm: -3 HP Regeneration => -2 (Buff)
* [Robot Arm]  Robot Arm: -3% Life Steal => -2% (Buff)
* [Spicy Sauce]  Spicy Sauce: 50% Max HP scaling => 100% (Buff)
* [Statue]  Statue: +30% Attack Speed while standing still => +40% (Buff)
* [Statue]  Statue: Price decreased (65 => 60) (Tweak)
* [Wolf Helmet]  Wolf Helmet: +8 Elemental Damage => +10 (Buff)
* [Wolf Helmet]  Wolf Helmet: +15 Luck => +20 (Buff)
* [Wolf Helmet]  Wolf Helmet: Prince increased (80 => 90) (Tweak)

#### Weapon Changes

* [Hatchet]  Hatchet: 100% Melee Damage scaling => 75% (Nerf)
* [Hatchet]  Hatchet: +15% Attack Speed scaling (Buff)
* [Obliterator]  Obliterator: Now part of the Gun weapon set (Tweak)
* [Slingshot]  Slingshot: Fixed/tweaked the cooldown from 55/55/50/55 to 55/52/50/48 (Buff)

#### Enemy Changes

* Acid junky enemies: 20 base health => 15
* A flying enemy now appears on wave 3 on danger 2+
* Bosses health: 28,000 + 100 per wave => 15,000 + 750 per wave
* Enemies spawned by elites and bosses are now affected by modifiers to the number of enemies

#### Misc Changes

* A button now appears in wave 19's shop to switch a normal run into an endless run
* The wave number displayed on the shop now corresponds to the **current wave** and not the next one
* Changed  **Lumberjack** challenge icon
  + The old icon was from the  [Tree]  Tree item, which is now used for the *Forest* challenge instead.
  + The new icon is from the  [Lumberjack Shirt]  Lumberjack Shirt item.
* Changed the max number of structures on the map at once, from 50 to 100

#### Fixes

* Fixed a bug where the  [Clover]  Clover item was not spawning.
* Fixed a bug where "Damage" modifications were not affecting the "% Damage against bosses" secondary stat
  + This affects the following characters:
  + [Arms Dealer]  Arms Dealer,  [Engineer]  Engineer,  [Entrepreneur]  Entrepreneur,  [Lich]  Lich,  [One Armed]  One Armed
* Fixed a bug where one less elite was spawning after wave 101 than the intended number

### New Content

#### Spoiler Warning

**WARNING: Everything below here is a spoiler for unlockable content.**

#### New Challenges

| Icon | Name | Requirements | Unlock | Unlock Type |
| --- | --- | --- | --- | --- |
|  | **Baited** | Get 2 Bait during a run | **Fisherman** | Character |
|  | **Forest** | Finish a wave with 10 or more living trees | **Cryptid** | Character |
|  | **Bourgeoisie** | Get 3 tier IV weapons at once | **King** | Character |
|  | **Student** | Reach level 20 | **Apprentice** | Character |
|  | **Reckless** | Finish a wave with 1 HP | **Golem** | Character |
|  | **Scavenger** | Get 10 different tier I items during a run | **Renegade** | Character |
|  | **Apprentice** | Finish a run with Apprentice | **Fighting Stick** | Weapon |
|  | **Cryptid** | Finish a run with Cryptid | **Claw** | Weapon |
|  | **Fisherman** | Finish a run with Fisherman | **Lure** | Item |
|  | **Golem** | Finish a run with Golem | **Stone Skin** | Item |
|  | **King** | Finish a run with King | **Excalibur** | Item |
|  | **Renegade** | Finish a run with Renegade | **Fairy** | Item |

#### New Characters

6 new characters:  **Apprentice**,  **Fisherman**,  **Cryptid**,  **Golem**,  **King**,  **Renegade**.

|  |  |  |
| --- | --- | --- |
| Apprentice  Character  * +2 Melee Damage when you level up * +1 Ranged Damage when you level up * +1 Elemental Damage when you level up * +1 Engineering Damage when you level up * -2 Max HP when you level up | Cryptid  Character  * More trees spawn * +10 Harvesting for every current living tree * +3 HP Regeneration for every current living tree * Dodge is capped at 70% * +3 Attack Speed until the end of the wave when you dodge an attack * -100 % Life Steal * -100 Range * -50% materials dropped from enemies | Fisherman  Character  * +20 Harvesting * Shops always sell a Bait * -95% Bait price * +2 Harvesting for every 1 Bait you have * Baits make some special enemies spawn throughout all future waves * -50% materials dropped from enemies |
| Golem  Character  * +20 Max HP * Max HP modifications are increased by 33% * Armor modifications are increased by 33% * +40 % Attack Speed when you have less than 50% health * +20 % Speed when you have less than 50% health * You can't heal in any way | King  Character  * +50 Luck * +25 % Damage for every Tier IV weapon you have * +25% Attack Speed for every Tier IV weapon you have * +5 Max HP for every different Tier IV item you have * -15% Damage for every Tier 1 weapon you have * -15% Attack Speed for every Tier 1 weapon you have * -2% Max HP for every Tier 1 weapon you have * UNLISTED BONUS: Starting weapon is Tier II | Renegade  Character  * +2 projectiles * Projectiles pierce through 1 additional target * +10 % Damage for every different Tier I item you have * You can't equip melee weapons * -400 % Damage * -50 % accuracy * % Damage modifications are reduced by 80% |

#### New Weapons

7 new weapons:  **Claw**,  **Fighting Stick**,  **Chain Gun**,  **Drill**,  **Excalibur**,  **Gatling Laser**,  **Scythe**

Note: If the tier buttons aren't working, please use Ctrl+F5 to refresh your browser's scripts

Tier 1
Tier 2
Tier 3
Tier 4

|  |  |  |  |  |
| --- | --- | --- | --- | --- |
| Claw  Unarmed, Precise  * Damage: 5 (20% [Attack Speed]  50% [Melee Damage] ) * Critical: x2 (10% chance) * Cooldown: 0.78s * Knockback: 2 * Range: 150 (Melee)  Claw II  Unarmed, Precise  * Damage: 10 (25% [Attack Speed]  65% [Melee Damage] ) * Critical: x2.25 (20% chance) * Cooldown: 0.74s * Knockback: 2 * Range: 150 (Melee)  Claw III  Unarmed, Precise  * Damage: 15 (30% [Attack Speed]  80% [Melee Damage] ) * Critical: x2.5 (30% chance) * Cooldown: 0.69s * Knockback: 2 * Range: 150 (Melee)  Claw IV  Unarmed, Precise  * Damage: 25 (35% [Attack Speed]  100% [Melee Damage] ) * Critical: x3 (50% chance) * Cooldown: 0.61s * Knockback: 2 * Range: 150 (Melee)  Claw  Unarmed, Precise  * Unlock: * Finish a run with Cryptid  I  II  III  IV | Fighting Stick  Primitive, Medieval  * Damage: 10 (75%  50%  [Melee Damage] ) * Critical: x1.5 (3% chance) * Cooldown: 1.42s * Knockback: 0 * Range: 175 (Melee) * Alternates between thrusting and sweeping attacks  Fighting Stick II  Primitive, Medieval  * Damage: 15 (85%  65%  [Melee Damage] ) * Critical: x1.5 (3% chance) * Cooldown: 1.25s * Knockback: 0 * Range: 175 (Melee) * Alternates between thrusting and sweeping attacks  Fighting Stick III  Primitive, Medieval  * Damage: 20 (100%  80%  [Melee Damage] ) * Critical: x1.5 (3% chance) * Cooldown: 1.09s * Knockback: 0 * Range: 175 (Melee) * Alternates between thrusting and sweeping attacks  Fighting Stick IV  Primitive, Medieval  * Damage: 30 (125%  100%  [Melee Damage] ) * Critical: x1.5 (3% chance) * Cooldown: 0.92s * Knockback: 0 * Range: 175 (Melee) * Alternates between thrusting and sweeping attacks  Fighting Stick  Primitive, Medieval  * Unlock: * Finish a run with Apprentice  I  II  III  IV |  |  |  |
| Chain Gun  Legendary, Gun  * Cooldown is 4.4s every 100 shots  Chain Gun II  Legendary, Gun  * Cooldown is 4.4s every 100 shots  Chain Gun III  Legendary, Gun  * Cooldown is 4.4s every 100 shots  Chain Gun IV  Legendary, Gun  * Damage: x3 ( [Ranged Damage]   [Engineering] ) * Critical: x2 (3% chance) * Cooldown: 0.07s * Knockback: 5 * Range: 500 (Ranged) * Piercing: 1 (-50% damage) * Cooldown is 4.4s every 100 shots  I  II  III  IV | Drill  Legendary, Precise  * Damage: XX * 100% chance to gain 1 material when killing an enemy with a critical hit * +10 % Attack Speed every 5 seconds until the end of the wave  Drill II  Legendary, Precise  * Damage: XX * 100% chance to gain 1 material when killing an enemy with a critical hit * +10 % Attack Speed every 5 seconds until the end of the wave  Drill III  Legendary, Precise  * Damage: XX * 100% chance to gain 1 material when killing an enemy with a critical hit * +10 % Attack Speed every 5 seconds until the end of the wave  Drill IV  Legendary, Precise  * Damage: 10 ( [Melee Damage] ,  [Engineering] ) * Critical: x2.5 (50% chance) * Cooldown: 0.45s * Knockback: 1 * Range: 100 (Melee) * 100% chance to gain 1 material when killing an enemy with a critical hit * +10 % Attack Speed every 5 seconds until the end of the wave  I  II  III  IV | Excalibur  Legendary, Blade  * Damage: na * Alternates between thrusting and sweeping attacks * -3 Armor for every weapon you have  Excalibur II  Legendary, Blade  * Damage: na * Alternates between thrusting and sweeping attacks * -3 Armor for every weapon you have  Excalibur III  Legendary, Blade  * Damage: na * Alternates between thrusting and sweeping attacks * -3 Armor for every weapon you have  Excalibur IV  Legendary, Blade  * Damage: 200 (200%  [Melee Damage]  200%  [Max HP] ) * Critical: x2.5 (10% chance) * Cooldown: 0.66s * Knockback: 5 * Range: 200 (Melee) * Alternates between thrusting and sweeping attacks * -3 Armor for every weapon you have  Excalibur  Legendary, Blade  * Unlock: * Finish a run with King  I  II  III  IV | Gatling Laser  Legendary, Heavy  * Knockback: XX * Range: XX  Gatling Laser II  Legendary, Heavy  * Knockback: XX * Range: XX  Gatling Laser III  Legendary, Heavy  * Knockback: XX * Range: XX  Gatling Laser IV  Legendary, Heavy  * Damage: 10 ( [Ranged Damage] ) * Critical: x3 (10% chance) * Cooldown: 0.07s * Knockback: 5 * Range: 500 (Ranged) * Piercing: 3 (-50% damage)  I  II  III  IV | Scythe  Legendary, Ethereal  Scythe II  Legendary, Ethereal  Scythe III  Legendary, Ethereal  Scythe IV  Legendary, Ethereal  * Damage: 150 (100% [Melee Damage] ) * Critical: x2 (3% chance) * Cooldown: 0.72s * Knockback: 2 * Range: 250 (Melee) * Lifesteal: 100% * You take 3 damage per second (does not give invulnerability time) * +3 % Damage when you take damage until the end of the wave  I  II  III  IV |

#### New Starting Weapons

The new Tier I weapons can be used by the follwing characters:

* **Claw** =  **Cryptid**,  [Brawler]  Brawler,  [Crazy]  Crazy,  [Gladiator]  Gladiator,  [Hunter]  Hunter,  [Loud]  Loud,  [Multitasker]  Multitasker,  [One Armed]  One Armed,  [Speedy]  Speedy,  [Streamer]  Streamer
* **Fighting Stick** =  **Apprentice**,  [Gladiator]  Gladiator,  [Loud]  Loud,  [Multitasker]  Multitasker,  [Speedy]  Speedy,  [Streamer]  Streamer,  [Mutant]  Mutant,  [Wildling]  Wildling

#### New Weapon Classes

One new weapon class has been added: **Legendary**. Each level after 1 reduces your Max HP.

1. ---
2. -20 Max HP
3. -40 Max HP
4. -80 Max HP
5. -100 Max HP

This new weapon class is applied to all the new Tier IV weapons:  **Chain Gun**,  **Drill**,  **Excalibur**,  **Gatling Laser**,  **Scythe**.

#### New Items

6 new items:  **Fairy**,  **Lure**,  **Pocket Factory**,  **Shackles**,  **Sharp Bullet**,  **Stone Skin**.

This update also adds  [Clover]  Clover, which already existed in the game but was not usable due to a bug.

|  |  |  |  |
| --- | --- | --- | --- |
| ❌ ✔️ |  | I II III IV | 📦 👁️  🏷️ |

Sharp Bullet

Unique

* Projectiles pierce through 1 additional target
* -20% Piercing Damage
* -5 % Damage
* Cost: 25
* Tags:
  piercing

Lure

Item

* +3 HP Regeneration
* 2 additional loot aliens appear during the next wave
* Cost: 34
* Tags:
  *none*

Pocket Factory

Unique

* +2 Engineering
* Killing a tree spawns a turret
* Cost: 75
* Tags:
  stat\_engineering
  exploration

Clover

Item

* +20 Luck
* +6% Dodge
* -2% Life Steal
* Cost: 65
* Tags:
  luck, dodge

Fairy

Unique

* +1 HP Regeneration for every different Tier I item you have
* Cost: 85
* Tags:
  *none*

Shackles

Unique

* +8 HP Regeneration
* +8 Engineering
* +80 Range
* Your Speed is capped at its current value [0]
* Cost: 80
* Tags:
  stat\_range
  stat\_hp\_regeneration
  stat\_engineering

Stone Skin

Unique

* +1 Max HP for every 1 Armor you have
* Cost: 80
* Tags:
  stat\_armor
  stat\_max\_hp

### Modding Notes

#### Mod Uploader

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

#### List of IDs

The new IDs for characters, weapons and items are:

| Name | ID | Type |
| --- | --- | --- |
| **Apprentice** | `character_apprentice` | Character |
| **Fisherman** | `character_fisherman` | Character |
| **Cryptid** | `character_cryptid` | Character |
| **Golem** | `character_golem` | Character |
| **King** | `character_king` | Character |
| **Renegade** | `chal_renegade` | Character |
| **Chain Gun** | `weapon_chain_gun` | Weapon |
| **Claw** | `weapon_claw` | Weapon |
| **Drill** | `weapon_drill` | Weapon |
| **Excalibur** | `weapon_excalibur` | Weapon |
| **Fighting Stick** | `weapon_fighting_stick` | Weapon |
| **Gatling Laser** | `weapon_gatling_laser` | Weapon |
| **Scythe** | `weapon_scythe` | Weapon |
| **Fairy** | `item_fairy` | Item |
| **Lure** | `item_lure` | Item |
| **Pocket Factory** | `item_pocket_factory` | Item |
| **Shackles** | `item_shackles` | Item |
| **Sharp Bullet** | `item_sharp_bullet` | Item |
| **Stone Skin** | `item_stone_skin` | Item |

#### New Stats & Effects

New Stat: `speed_cap`

New Effects:

| Key | Text Key | Description | Values | Notes | Used By |
| --- | --- | --- | --- | --- | --- |
| `accuracy` | EFFECT\_ACCURACY | +/-x % accuracy | Number (%) |  | **Renegade** |
| `extra_loot_aliens_next_wave` | effect\_extra\_loot\_aliens\_next\_wave | +x additional loot aliens appear during the next wave | Number (int) |  | **Lure** |
| `guaranteed_shop_items` | effect\_guaranteed\_shop\_item | Shops always sell x | Key = Item ID | Apply effect with custom\_key | **Fisherman** |
| `no_heal` | effect\_no\_heal | You can't heal in any way | Bool (0/1) |  | **Golem** |
| `projectiles` | EFFECT\_PROJECTILES | +x projectiles | Number (int) |  | **Renegade** |
| `specific_items_price` | EFFECT\_SPECIFIC\_ITEM\_PRICE | +/- x price | Key = Item ID | Apply effect with custom\_key | **Fisherman** |
| `stats_below_half_health` | effect\_stat\_below\_half\_health | {STAT/VALUE} when you have less than 50% health | Key = stat | Apply effect with custom\_key | **Golem** |
| `stats_on_level_up` | EFFECT\_STAT\_ON\_LEVEL\_UP | {STAT/VALUE} when you level up | Key = stat | Apply effect with custom\_key | **Apprentice** |
| `temp_stats_on_dodge` | EFFECT\_TEMP\_STAT\_ON\_DODGE | {STAT/VALUE} when you dodge | Key = stat | Apply effect with custom\_key | **Cryptid** |
| `tier_i_weapon_effects` | EFFECT\_TIER\_I\_WEAPON\_BONUS | {STAT/VALUE} for every Tier 1 weapon | Key = stat | Apply effect with custom\_key | **King** |
| `tier_iv_weapon_effects` | EFFECT\_TIER\_IV\_WEAPON\_BONUS | {STAT/VALUE} for every Tier 4 weapon | Key = stat | Apply effect with custom\_key | **King** |
| `tree_turrets` | EFFECT\_TREE\_TURRET | Killing a tree spawns a turret | Bool (0/1) |  | **Pocket Factory** |
| `upgraded_baits` | effect\_upgraded\_baits | Baits make special enemies spawn in all future waves | Bool (0/1) |  | **Fisherman** |
| `special_enemies_last_wave` | UNUSED | UNUSED | UNUSED | UNUSED | UNUSED |

#### Changed Effects

One effect from pre-v1.0.0.0 has been expanded: `gain_stat_for_every_stat_effect`.

* It now also supports: `common_item` *(Tier 1)*, `legendary_item` *(Tier 4)*, `living_tree`.
* It also supports the number of a certain item that is currently held, using the key `item_X`, where `item_X` is an item ID.
  + Note that the item ID must start with `item_` for this to work.
* Previously, it could use any core stat, plus: `materials`, `structure`, `living_enemy`

#### Debug Service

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
