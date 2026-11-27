# Beta Patches 0.8.0.x

来源: https://brotato.wiki.spellsandguns.com/Beta_Patches_0.8.0.x

See also: Updates, Beta.

## Patch 0.8.0.3

* Main update page for this version: Patch 0.8.0.3
* [Landmines]  Landmines: Fixed a bug where explosion area wasn't being increased
* **Giant Belt**: Actually fixed tracking
* **Improved Tools** now modify the displayed spawn cooldown of mines and gardens
* **Bloody Hand**: unique

## Patch 0.8.0.2

### Character Changes

* **Jack**: can now start with  [Stick]  Stick and  [Spear]  Spear
* **Lich**: can now start with  [Ghost Scepter]  Ghost Scepter
* [Farmer]  Farmer: +30 Harvesting => +20

### Item Changes

* **Giant Belt**: Efficiency slightly decreases with endless waves
* [Mushroom]  Mushroom: +2 HP Regeneration => +3, -3 Luck => -2
* [Plant]  Plant: +2 HP Regeneration => +3

### Misc Changes

* Endless starts scaling faster after wave 35
* Tentacle enemy: drops more materials

### Fixes

* Fixed Tentacle, Giant Belt and Vigilante Ring's tracking values
* Fixed a bug where turning off the HP bar option while in game would crash the game

## Patch 0.8.0.1

### Character Changes

* **Lich**:
  + Can now start with  [Stick]  Stick and  [Crossbow]  Crossbow
* **Cyborg**:
  + Stat conversions no longer take stat modifications into account (Tweak)
  + 1 Ranged Damage for 8 Engineering => 1 for 2 (Tweak)
  + +300% Ranged Damage modifications => +250% (Nerf)
  + Can now start with  [Crossbow]  Crossbow
* **Jack**:
  + Only elites appear (and not hordes) (Buff)
* [Arms Dealer]  Arms Dealer:
  + +25% Damage modifications => +33% (Buff)
* [Wildling]  Wildling:
  + +25% Life Steal with Primitive weapons => +30%
  + Max weapon tier => II *(reverts the tweak from v0.8.0.0)*
  + +25% Weapon Price => +0% *(reverts the tweak from v0.8.0.0)*
* [Pacifist]  Pacifist:
  + Can now start with Pruner (Tweak)

### Item Changes

* [Anvil]  Anvil => Unique (Tweak)
* [Landmines]  Landmines: Explosion size increased (Buff)
* **Adrenaline**: +5% Dodge (Buff)
* **Bloody Hand**: +3% Damage per 1% Life Steal => +2% Damage per 1% Life Steal (Nerf)
* **Improved Tools**: +10% Attack Speed; (Buff)
* **Improved Tools**: 100% Attack Speed scaling => 50%; (Nerf)
* **Improved Tools**: Now also affects landmines (Buff)
* **Extra Stomach**: Max 10 per wave (Nerf)
* **Riposte**: +2 Melee Damage (Buff)
* **Spicy Sauce**: +3 Max HP; (Buff)
* **Spicy Sauce**: Explosion size increased (Buff)
* **Tentacle**: +3% Crit Chance; (Buff)
* **Tentacle**: 10% chance => 20%; Limited (10) => Limited (5) (Buff)

### Weapon Changes

* [Obliterator]  Obliterator: Slightly slower projectile (Buff)
* **Pruner**: Tool, Precise => Support (Tweak)
* **Pruner**: Base damage increased (Buff)
* **Pruner**: Fruit cooldown: 15/14/13/12 => 15/14/12/10 (Nerf)
* [Screwdriver]  Screwdriver: Tool, Precise => Tool (Tweak)
* [Screwdriver]  Screwdriver: +3 Knockback (Buff)
* [Ghost Scepter]  Ghost Scepter: Base damage increased (Buff)
* [Ghost Scepter]  Ghost Scepter: Cooldown decreased (Buff)

### Fixes

* Endless:
  + Fixed a bug where additional elites would not appear in endless runs in Danger 0 to 4
  + Endless runs that go further than wave 20 are now counted as won runs
  + Increased the minimum chance of dropping materials for enemies in endless mode from 10% to 25%
  + Bosses, elites and loot aliens are no longer guaranteed to drop crates in endless mode
  + Enemies have less chance of dropping consumables in endless mode
  + Endless mode now stays toggled/untoggled instead of resetting to untoggled every time
* Fixed a bug where loot aliens sometimes didn't drop materials
* Tweaked the Monk elite's attacks
* Increased the minimum distance from the edges of the map where structures can spawn
* Fixed a bug where  [Landmines]  Landmines,  **Spicy Sauce** and  [Rip and Tear]  Rip and Tear were not tagged as Explosive
* Consumables attracted at the end of a wave now give stat bonuses even with  [Torture]  Torture
* The wave timer now turns blue when in the second half for Cyborg
* Added "*% Damage against bosses*" in the secondary stats container
* Fixed a bug where having the font size at 125% would keep you from selecting a difficulty
* A scrollbar is now displayed when a description is cut off
* Changed color of  **Peacock**'s last effect to red
* Fixed a bug where Turrets were being affected by Range
* Mod descriptions now support BBCode and are affected by the "font size" option
* Fixed a bug where damage dealt would increase when having less than -100% Damage and negative flat damage
* Fixed a bug where structures would sometimes not spawn
* Fixed a bug where the "Advanced Technology" challenge could be completed without having 3 structures
* Fixed a bug where  [Entrepreneur]  Entrepreneur's passive was not working after wave 20

## Patch 0.8.0.0

*Released 9th February, 2023 - Discord notes here*

### Overview

* Added 4 new characters (+4 challenges/achievements)
* Added 13 new items
* Added 3 new weapons
* Added endless mode
* Added support for Steam Workshop (documentation & details are WIP, see "Modding Notes" below)

### Changes

#### Character Changes

* [Wildling]  Wildling:
  + -3 Melee/Ranged Damage => -0 (Buff)
  + Weapon tier capped at II => none (Buff)
  + +25% Weapons Price (Nerf)
* [Farmer]  Farmer:
  + 5% Harvesting growth => 3% (Nerf)
  + 1 Harvesting when eating a consumable while at full health (Buff)
* [Mage]  Mage:
  + -100 Melee/Ranged Damage/Engineering => -0; and
  + -100% Melee/Ranged Damage/Engineering modifications instead (Buff)
  + *Editor note: This means that Mage can now take non-elemental weapons without them suffering a major damage penalty (eg. SMG/Shotgun).*
* [Demon]  Demon Can now start with Chopper (Tweak)

#### Weapon Changes

* [Laser Gun]  Laser Gun: Base damage increased (Buff)
* [Thief Dagger]  Thief Dagger: Damage increased (Buff)
* [Thief Dagger]  Thief Dagger: Chance for material on crit increased (Buff)
* [Slingshot]  Slingshot: Reduced scaling from getting upgraded (Nerf)
* [Plank]  Plank: Damage scaling starts at 50% instead of 25% Melee/Elemental/Engineering (Buff)
* [Plank]  Plank: Cooldown reduced (Buff)
* [Hammer]  Hammer: 100% Melee Damage scaling => 150%/175%/200% (tier II/III/IV) (Buff)
* [Plasma Sledge]  Plasma Sledge: 100% Melee/Elemental Damage scaling => 150%/200% (tier III/IV) (Buff)
* [Thunder Sword]  Thunder Sword: 100% Melee/Elemental Damage scaling => 125%/150% (tier III/IV) (Buff)

#### Item Changes

* [Black Belt]  Black Belt: +15% XP Gain => +25% (Buff)
* [Black Belt]  Black Belt: Price decreased (Buff)
* [Baby Elephant]  Baby Elephant: deals 10% of Luck damage => 25% (Buff)
* [Baby Elephant]  Baby Elephant: 20% chance => 25% (Buff)
* [Cyberball]  Cyberball: 15% chance => 25% (Buff)
* [Baby Gecko]  Baby Gecko: +15% Chance to attract materials instantly => +20% (Buff)
* [Baby Gecko]  Baby Gecko: Limited (7) => Limited (5) (Tweak)
* [Statue]  Statue: Price reduced (Buff)
* [Statue]  Statue: +25% Attack Speed => +30% (Buff)
* [Tardigrade]  Tardigrade: Price reduced (Buff)
* [Sifd's Relic]  Sifd's Relic: -12% Speed => -0% (Buff)
* [Baby with a Beard]  Baby with a Beard: -40 Range => -50 (Nerf)
* [Baby with a Beard]  Baby with a Beard: Price slightly increased (Nerf)
* [Bean Teacher]  Bean Teacher: +30% XP Gain => +40% (Buff)
* [Chameleon]  Chameleon: +3% Dodge (Buff)
* [Community Support]  Community Support: Price slightly increased (Nerf)
* [Scar]  Scar: +15% XP Gain => +20% (Buff)

#### Misc Changes

* Fruits now get attracted at the end of a wave
* Added a button in the Gameplay options to reset them to their default values
* Bosses now drop legendary crates (Buff)
* Flying enemies no longer spawn projectiles when hit by melee weapons (Buff)
  + *Editor note: This is a huge buff to the survivability of melee builds*
* Monk elite attacks tweaked
* Tweaked how damage from luck stacks ( [Lucky]  Lucky,  [Baby Elephant]  Baby Elephant,  [Cyberball]  Cyberball etc.)
  + *Editor Note: explanation from Blobfish (via Discord):*
  + Implementation has been tweaked a bit which makes them weaker:
  + Instead of stacking all damage when having multiple, each item's damage is tied to it's proc'ing probability
  + so when you have 3 baby elephants dealing 1 damage each, it used to always deal 3 damage when procing, but now it can deal 1, 2 or 3 damage)
  + *Editor note: So they now behave more like Hunting Trophy.*
* Reworded "Chance for double materials" into "Double Material Chance"

### Fixes

* Fixed a bug where enemy projectiles were not affected by the difficulties' damage increase (boss projectiles' base damage is decreased to compensate).
* Fixed a bug where weapon set effects were not properly deserialized when resuming a run after exiting the game.
* Fixed  [Alien Baby]  Alien Baby being improperly tagged.
* Fixed a bug where  [Wisdom]  Wisdom would make the % Damage stat go up when hovering it in the level up screen.
* Fixed a bug where the "Recycling" challenge's value wasn't being reset between runs.
* Fixed a bug where enemy projectiles weren't being affected by the "Enemy Damage" accessibility option.
* Fixed a bug where  [Anvil]  Anvil could upgrade Wildling's weapons past tier II.
  + *Editor note: This has no effect on vanilla as Wildling can now use weapons above Tier II. But this bugfix may still be beneficial to mods*
* Fixed a bug where some effects were not applied correctly when going back to the weapon selection screen from the difficulty selection screen.
* Fixed a bug where projectile spread was not getting properly deserialized from save files.
* Fixed a bug where the ticks for the last 5 seconds of a wave were slightly desynchronized.

### Modding Notes

* An intro guide to modding & documentation will get linked on the Steam Workshop once it's done. Checkout the #modding-dev channel on the Discord server to stay updated about advancements.
  + *Editor note: This guide is now available on Steam here*
* If you create a mod now you should still expect to have to update it when the base game gets updated, since a lot of changes/refactoring will likely be made to facilitate modding.
* Modding Brotato currently requires coding skills, but we're looking into making it more accessible.
* Thanks to all modders who have worked on creating tools or mods for the game! Special thanks to Darkly, Ste, Kana and otDan who have worked on ModLoader, the code used to support multiple mods in Brotato.

### Spoiler Warning

**WARNING: Everything below here is a spoiler for unlockable content.**

### Challenges

| Icon | Name | Requirements | Unlock | Unlock Type |
| --- | --- | --- | --- | --- |
|  | **Hungry** | Pick up 20 consumables during a run | **Glutton** | Character |
|  | **Advanced Technology** | Reach 10 Ranged Damage and get 3 structures at the same time | **Cyborg** | Character |
|  | **Giant Slayer** | Kill a boss or an elite in less than 15 seconds | **Jack** | Character |
|  | **Robust** | Reach +100 Max HP | **Lich** | Character |
|  | **Cyborg** | Win a run with Cyborg | **Improved Tools** | Item |
|  | **Glutton** | Win a run with Glutton | **Spicy Sauce** | Item |
|  | **Jack** | Win a run with Jack | **Giant Belt** | Item |
|  | **Lich** | Win a run with Lich | **Tentacle** | Item |

### Characters

4 new characters: *Cyborg, Glutton, Jack, Lich*.

|  |  |  |  |
| --- | --- | --- | --- |
| Cyborg  Character  * You start with 1 Minigun * Ranged Damage modifications are increased by 300% * 100% of your Ranged Damage are temporarily converted into Engineering halfway through a wave (1 Ranged Damage = 8 Engineering) * Engineering modifications are reduced by 75% * Melee modifications are reduced by 100% * Elemental modifications are reduced by 100% | Glutton  Character  * +50 Luck * +1 % Explosion Damage when picking up a consumable while at maximum health * Consumable have a 100% chance to explode for 10 (500%  [Melee Damage] ) damage when picked up * +25 % Items Price * -25 % XP Gain | Jack  Character  * +50% damage against bosses and elites * +200% materials dropped from enemies * -75% Enemies * +250 % Enemy health * +50 % Enemy damage | Lich  Character  * +10 HP Regeneration * +10 % Life Steal * 100% chance to deal 10 ( [Max HP] ) damage to a random enemy when you heal * Damage modifications are reduced by 50% |

### Enemies

A new enemy is introduced, via the  **Bait** item:

### Items

13 new items (0, 5, 4, 4): *Bait, Garden, Riposte, Spicy Sauce, Tentacle, Adrenaline, Improved Tools, Peacock, Silver Bullet, Bloody Hand, Extra Stomach, Giant Belt.*

|  |  |  |
| --- | --- | --- |
| ❌ ✔️ |  | 📦 👁️  🏷️ |

Bait

Item

* +8 % Damage
* Special enemies appear at the beginning of the next wave
* Cost: 25
* Tags:
  stat\_percent\_damage
  number\_of\_enemies

Garden

Item

* Spawns a garden that creates a fruit every 15 seconds
* Cost: 50
* Tags:
  *none*

Riposte

Item

* +50% chance to deal 1 (300% [Melee Damage] ) damage to an enemy when dodging their attack
* Cost: 40
* Tags:
  stat\_dodge
  stat\_melee\_damage

Spicy Sauce

Limited (4)

* Consumables have a 25% chance to explode for 5 (50% [Max HP] ) damage when picked up
* Cost: 40
* Tags:
  stat\_max\_hp
  stat\_luck

Tentacle

Limited (10)

* +10% chance to heal 1 HP when killing an enemy with a critical hit
* Cost: 32
* Tags:
  stat\_crit\_chance

Adrenaline

Unique

* +50% chance to heal 5 HP when dodging an attack
* Cost: 60
* Tags:
  stat\_dodge

Improved Tools

Unique

* Reduces the attack cooldown of your structures by 0% ( [Attack Speed] )
* Cost: 70
* Tags:
  stat\_elemental\_damage

Peacock

Item

* +25 % XP Gain
* +100 % XP Gain during the next wave
* +50 % Enemy damage during the next wave
* Cost: 50
* Tags:
  xp\_gain

Silver Bullet

Item

* +25% damage against bosses and elites
* Cost: 70
* Tags:
  *none*

Bloody Hand

Item

* +12 % Life Steal
* +3 % Damage for every 1 % Life Steal you have
* You take 1 damage per second (does not give invulnerability time)
* Cost: 100
* Tags:
  stat\_lifesteal

Extra Stomach

Unique

* +1 Max HP when picking up a consumable while at maximum health
* Cost: 100
* Tags:
  stat\_max\_hp
  stat\_luck

Giant Belt

Unique

* Critical hits deal 10% of an enemy’s current health as bonus damage (1% for bosses and elites)
* Cost: 100
* Tags:
  stat\_crit\_chance

Lucky Coin

Unique

* +2 Luck for every 1 % Crit Chance you have
* -2 Armor
* Cost: 100
* Tags:
  stat\_crit\_chance
  stat\_luck

### Weapons

3 new weapons: *Jousting Lance, Pruner, Revolver.*

|  |  |  |
| --- | --- | --- |
| Jousting Lance  Medieval  * Damage: 25 (50% [Melee Damage]  30% [Speed] ) * Critical: x2 (3% chance) * Cooldown: 1.58s * Range: 250 (Melee) * +2 % Speed * -10 % Damage while standing still | Pruner  Tool, Precise  * Damage: 8 (50% [Melee Damage] ) * Critical: x1.25 (3% chance) * Cooldown: 1.14s * Knockback: 2 * Range: 150 (Melee) * Spawns a garden that creates a fruit every 15 seconds | Revolver  Gun  * Damage: 15 ( [Ranged Damage] ) * Critical: x2 (3% chance) * Cooldown: 0.43s * Knockback: 15 * Range: 450 (Ranged) * Cooldown is 3.47s every 6 shots |
