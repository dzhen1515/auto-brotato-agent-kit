# Patch 0.8.0.3/Modding Changes

来源: https://brotato.wiki.spellsandguns.com/Patch_0.8.0.3/Modding_Changes

< Back to Patch 0.8.0.3

This page covers changes that effects modders. It is only useful & relevant if you are a modder.

## Weapon Classes

Weapon classes are now added to weapons as resources, just like you would add a weapon's upgrade or stats resource files. This is huge news!

Previously, to add a new weapon class, you'd have to edit the hardcoded `WeaponTyp` enum -- which made adding new classes very tricky, as it required a hacky workaround if you wanted to use ModLoader.

## Effects

### Stat Effect

There are some breaking changes to existing mods:

* Removed *stat\_effect.gd*. Nearly all items now use effect.gd, which has been expanded.
* Replaced `effect_key` with `custom_key`.

### Removed Effect Files

These effect files have been removed. Their effects have been replaced with just using effect.gd instead, which simplifies effect management.

* additional\_weapon\_effect.gd
* alien\_eyes\_effect.gd
* anvil\_effect.gd
* dmg\_when\_death\_effect.gd
* dmg\_when\_pickup\_gold\_effect.gd
* hp\_cap\_effect.gd
* pacifist\_effect.gd
* remove\_speed\_effect.gd
* replace\_effect.gd
* sign.gd
* starting\_item\_effect.gd
* stat\_effect.gd
* tier\_effect.gd
* turret\_flame\_effect.gd
* unique\_weapon\_effect.gd
* weapon\_gain\_effect.gd

### Effects Changes

The following effects have been removed. Some of these didn't do anything, others have been renamed.

| Efect Key (Old) | Replacement | Notes |
| --- | --- | --- |
| dmg\_when\_death\_from\_luck | dmg\_when\_death |  |
| dmg\_when\_pickup\_gold\_from\_luck | dmg\_when\_pickup\_gold |  |
| enemy\_strength | enemy\_damage enemy\_health | Split into 2 effects |
| gambler | - | Did nothing before |
| leave\_burning | - | Did nothing before |

### New Effect Files

These effect files are new:

* chance\_stat\_damage\_effect.gd
* stat\_cap\_effect.gd

### New Effect Keys

These effect keys have been added:

* consumable\_stats\_while\_max
* convert\_stats\_half\_wave
* damage\_against\_bosses
* dmg\_on\_dodge
* dmg\_when\_death
* dmg\_when\_heal
* dmg\_when\_pickup\_gold
* enemy\_damage
* enemy\_health
* explode\_on\_consumable
* extra\_enemies\_next\_wave
* giant\_crit\_damage
* heal\_on\_crit\_kill
* heal\_on\_dodge
* starting\_weapon
* stats\_next\_wave
* structures\_cooldown\_reduction
* temp\_pct\_stats\_stacking
* temp\_pct\_stats\_start\_wave
* upgrade\_random\_weapon

## RunData

Effects have been split into 2 funcs. Previously they were all in `init_effects`, but now there's also `init_stats`.

This new `init_stats` comes with a huge benefit: TempStats can use any stat listed here! In the last version, TempStats was limited to just the primary stats that were defined in *temp\_stats.gd*. But now, this change means that custom effects that give you temporary stats can now be a lot more varied, able to affect things like `burning_cooldown_reduction`, `number_of_enemies`, `knockback`, and new effects like `damage_against_bosses`.

## DebugService

DebugService has some cool new tweaks:

* "Debug Weapons" now works like "Debug Items" does, by adding the specified weapons only once. Previously it would keep adding them at the end of every wave.
* There's a new option, "Disable Saving" (`disable_saving`), which stops the game from saving data. This makes it possible to use the debug option "Unlock All Challenges" (`unlock_all_challenges`), which previously saved your game (as part of its functionality in `complete_challenge`), which could disrupt up your save file.

## Misc

*Extra changes that might affect your mods.*

Items don't have a `unique` bool anymore. Now they're set as unique if the max number (`max_nb`) is `1`.

Custom arg color/formatting is handled differently now. Instead of using `arg_signs`, now you use "Custom Arg" (`custom_arg`). To add one:

* Increase the `custom_arg` array size,
* Right-click on an `[empty]` item,
* Choose "*New CustomArg*" (it's just below the "*New Curve*" options)

Like the old `arg_signs`, each arg that's displayed on your item's text has an index, starting from `0`. You can set the respective item's options to affect how that arg looks. While this is initially a little more complex, it does offer more options for arg formatting. For more info on what the options do, see `func get_arg_value` in *effect.gd*.
