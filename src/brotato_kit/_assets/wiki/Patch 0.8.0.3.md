# Patch 0.8.0.3

来源: https://brotato.wiki.spellsandguns.com/Patch_0.8.0.3

## Summary

* Added 4 new Characters (+8 challenges/achievements)
* Added 13 new Items
* Added 3 new Weapons
* Added Endless Mode
* Added support for Steam Workshop

## Challenges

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

## Characters

4 new characters:  [Cyborg]  Cyborg,  [Glutton]  Glutton,  [Jack]  Jack,  [Lich]  Lich*.*

|  |  |  |  |
| --- | --- | --- | --- |
| Cyborg  Character  * You start with 1 Minigun * Ranged Damage modifications are increased by 250% * 100% of your Ranged Damage are temporarily converted into Engineering halfway through a wave (1 Ranged Damage = 2 Engineering) * Engineering modifications are reduced by 75% * Melee modifications are reduced by 100% * Elemental modifications are reduced by 100% | Glutton  Character  * +50 Luck * +1 % Explosion Damage when picking up a consumable while at maximum health * Consumable have a 100% chance to explode for 10 (500%  [Melee Damage] ) damage when picked up * +25 % Items Price * -25 % XP Gain | Jack  Character  * +50% damage against bosses and elites * +200% materials dropped from enemies * -75% Enemies * +250 % Enemy health * +50 % Enemy damage * Note: On higher danger levels, only Elites spawn, never hordes | Lich  Character  * +10 HP Regeneration * +10 % Life Steal * 100% chance to deal 10 ( [Max HP] ) damage to a random enemy when you heal * Damage modifications are reduced by 50% |

### Changes to Characters

* [Arms Dealer]  Arms Dealer:
  + +25% Damage modifications => +33% (Buff)
* [Demon]  Demon:
  + Can now start with  [Chopper]  Chopper (Tweak)
* [Farmer]  Farmer:
  + 5% Harvesting growth => 3% (Nerf)
  + +30 Harvesting => +20 (Nerf)
  + +1 Harvesting when eating a consumable while at full health (Buff)
* [Mage]  Mage:
  + -100 Melee/Ranged Damage/Engineering => -0; *and:*
  + -100% Melee/Ranged Damage/Engineering modifications instead (Buff)
  + *Editor note: This means that Mage can now take non-elemental weapons without them suffering a major damage penalty (eg. SMG/Shotgun).*
* [Wildling]  Wildling:
  + -3 Melee/Ranged Damage => -0 (Buff)
  + +25% Life Steal with Primitive weapons => +30% (Buff)

## Weapons

3 new weapons: *Jousting Lance, Pruner, Revolver.*

|  |  |  |
| --- | --- | --- |
| Jousting Lance  Medieval  * Damage: 25 (50% [Melee Damage]  30% [Speed] ) * Critical: x2 (3% chance) * Cooldown: 1.58s * Range: 250 (Melee) * +2 % Speed * -10 % Damage while standing still | Pruner  Support  * Damage: 10 (50% [Melee Damage] ) * Critical: x1.25 (3% chance) * Cooldown: 1.14s * Knockback: 2 * Range: 150 (Melee) * Spawns a garden that creates a fruit every 15/14/12/10 seconds | Revolver  Gun  * Damage: 15 ( [Ranged Damage] ) * Critical: x2 (3% chance) * Cooldown: 0.43s * Knockback: 15 * Range: 450 (Ranged) * Cooldown is 3.47s every 6 shots |

### Changes to Weapons

* [Ghost Scepter]  Ghost Scepter: Base damage increased (Buff)
* [Ghost Scepter]  Ghost Scepter: Cooldown decreased (Buff)
* [Hammer]  Hammer: 100% Melee Damage scaling => 150%/175%/200% (tier II/III/IV) (Buff)
* [Laser Gun]  Laser Gun: Base damage increased (Buff)
* [Obliterator]  Obliterator: Slightly slower projectile (Buff)
* [Plank]  Plank: Damage scaling starts at 50% instead of 25% Melee/Elemental/Engineering (Buff)
* [Plank]  Plank: Cooldown reduced (Buff)
* [Plasma Sledge]  Plasma Sledge: 100% Melee/Elemental Damage scaling => 150%/200% (tier III/IV) (Buff)
* [Screwdriver]  Screwdriver: Tool, Precise => Tool (Tweak)
* [Screwdriver]  Screwdriver: +3 Knockback (Buff)
* [Slingshot]  Slingshot: Reduced scaling from getting upgraded (Nerf)
* [Thief Dagger]  Thief Dagger: Damage increased (Buff)
* [Thief Dagger]  Thief Dagger: Chance for material on crit increased (Buff)
* [Thunder Sword]  Thunder Sword: 100% Melee/Elemental Damage scaling => 125%/150% (tier III/IV) (Buff)

## Items

13 new items (0, 5, 4, 4):

*Adrenaline, Bait, Bloody Hand, Extra Stomach, Garden, Giant Belt, Improved Tools, Lucky Coin, Peacock, Riposte, Silver Bullet, Spicy Sauce, Tentacle.*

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

* +2 Melee Damage
* 50% chance to deal 1 (300% [Melee Damage] ) damage to an enemy when dodging their attack
* Cost: 40
* Tags:
  stat\_dodge
  stat\_melee\_damage

Spicy Sauce

Limited (4)

* +3 Max HP
* Consumables have a 25% chance to explode for 5 (50% [Max HP] ) damage when picked up
* Cost: 40
* Tags:
  stat\_max\_hp
  stat\_luck
  explosive

Tentacle

Limited (5)

* +3 % Crit Chance
* +20% chance to heal 1 HP when killing an enemy with a critical hit
* Cost: 32
* Tags:
  stat\_crit\_chance

Adrenaline

Unique

* +5 % Dodge
* 50% chance to heal 5 HP when dodging an attack
* Cost: 60
* Tags:
  stat\_dodge

Improved Tools

Unique

* +10 % Attack Speed
* Reduces the attack cooldown of your structures by 0% (50% [Attack Speed] )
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
* +2 % Damage for every 1 % Life Steal you have
* You take 1 damage per second (does not give invulnerability time)
* Cost: 100
* Tags:
  stat\_lifesteal

Extra Stomach

Unique

* +1 Max HP when picking up a consumable while at maximum health (max +10 per wave)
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

### Changes to Items

* [Anvil]  Anvil: Now unique (Nerf)
* [Baby Elephant]  Baby Elephant: Deals 10% of Luck damage => 25%
* [Baby Elephant]  Baby Elephant: 20% chance => 25% (Buff)
* [Baby Gecko]  Baby Gecko: +15% Chance to attract materials instantly => +20%, (Buff)
* [Baby Gecko]  Baby Gecko: Limited (7) => Limited (5) (Tweak)
* [Baby with a Beard]  Baby with a Beard: -40 Range => -50 (Nerf)
* [Baby with a Beard]  Baby with a Beard: Price slightly increased (95 > 100) (Nerf)
* [Bean Teacher]  Bean Teacher: +30% XP Gain => +40% (Buff)
* [Black Belt]  Black Belt: +15% XP Gain => +25% (Buff)
* [Black Belt]  Black Belt: Price decreased (55 > 50) (Buff)
* [Chameleon]  Chameleon: +3% Dodge (Buff)
* [Community Support]  Community Support: Price slightly increased (65 > 75) (Nerf)
* [Cyberball]  Cyberball: 15% chance => 25% (Buff)
* [Landmines]  Landmines: Explosion size increased (Buff)
* [Mushroom]  Mushroom: +2 HP Regeneration => +3, (Buff)
* [Mushroom]  Mushroom: -3 Luck => -2 (Buff)
* [Plant]  Plant: +2 HP Regeneration => +3 (Buff)
* [Scar]  Scar: +15% XP Gain => +20% (Buff)
* [Sifd's Relic]  Sifd's Relic: -12% Speed => -0% (Buff)
* [Statue]  Statue: Price reduced (85 > 65) (Buff)
* [Statue]  Statue: +25% Attack Speed => +30% (Buff)
* [Tardigrade]  Tardigrade: Price reduced (65 > 50) (Buff)

### Changes to Item Mechanics

* Tweaked how damage from luck stacks (  [Lucky]  Lucky,  [Baby Elephant]  Baby Elephant,  [Cyberball]  Cyberball etc.) (Nerf)
  + *Editor Note: explanation from Blobfish (via Discord):*
  + Implementation has been tweaked a bit which makes them weaker:
  + Instead of stacking all damage when having multiple, each item's damage is tied to it's proc'ing probability
  + so when you have 3 baby elephants dealing 1 damage each, it used to always deal 3 damage when procing, but now it can deal 1, 2 or 3 damage)
  + *Editor note: So they now behave more like Hunting Trophy.*

## Enemies

A new enemy is introduced, via the  **Bait** item:

### Enemy Changes

* Bosses now drop legendary crates (Buff)
* Flying enemies no longer spawn projectiles when hit by melee weapons (Buff)
  + *Editor note: This is a huge buff to the survivability of melee builds*
* Monk elite attacks tweaked
* Tentacle enemy: drops more materials (Buff)

## Misc Changes

* Fruits now get attracted at the end of a wave
* Added a button in the Gameplay options to reset them to their default values
* Increased the minimum distance from the edges of the map where structures can spawn
* A scrollbar is now displayed when a description is cut off
* Reworded "Chance for double materials" into "Double Material Chance"

## Fixes

Changes

* Fixed a bug where enemy projectiles were not affected by the difficulties' damage increase (boss projectiles' base damage is decreased to compensate)
* Fixed a bug where weapon set effects were not properly deserialized when resuming a run after exiting the game
* Fixed  [Alien Baby]  Alien Baby being improperly tagged
* Fixed a bug where  [Wisdom]  Wisdom would make the % Damage stat go up when hovering it in the level up screen
* Fixed a bug where the "Recycling" challenge's value wasn't being reset between runs
* Fixed a bug where enemy projectiles weren't being affected by the "Enemy Damage" accessibility option
* Fixed a bug where  [Anvil]  Anvil could upgrade  [Wildling]  Wildling's weapons past tier II
* Fixed a bug where some effects were not applied correctly when going back to the weapon selection screen from the difficulty selection screen
* Fixed a bug where projectile spread was not getting properly deserialized from save files
* Fixed a bug where the ticks for the last 5 seconds of a wave were slightly desynchronized
* Fixed a bug where loot aliens sometimes didn't drop materials
* Fixed a bug where  [Landmines]  Landmines,  [Spicy Sauce]  Spicy Sauce and  [Rip and Tear]  Rip and Tear were not tagged as Explosive
* Fixed a bug where having the font size at 125% would keep you from selecting a difficulty
* Fixed a bug where Turrets were being affected by Range
* Fixed a bug where damage dealt would increase when having less than -100% Damage and negative flat damage
* Fixed a bug where structures would sometimes not spawn
* Fixed a bug where turning off the HP bar option while in-game would crash the game
* Fixed  [Vigilante Ring]  Vigilante Ring's tracking value

## Notes

* **Released**: Feb 13th 2023
* **Links**: Steam Release Post

## Modding

See Patch\_0.8.0.3/Modding\_Changes for changes that affect modders.
