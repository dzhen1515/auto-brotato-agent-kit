# Modding Effects

来源: https://brotato.wiki.spellsandguns.com/Modding_Effects

< Back to Modding

This page documents the various effects in the vanilla game. Modders can apply these effects to their custom content.

Please view the items/characters/weapons for more details on the exact usage.

*Note: Despite the folder names, most of these effects can used by characters, weapons or items. They're only split into Global/Items/Weapons here to make it easier to find the associated files.*

## Global Effects (Guide)

#### effect.gd

Location: res://items/global/effect.gd

The file that is used the most for applying effects. If you want to apply an effect, there's a very strong chance you'll do it with this file.

Here's an overview of what the various properties of effect.gd do. We'll use acid\_effect\_1.tres as a reference, which grants "+8 Max HP" *(at time of writing)*.

| Property | Value for Acid | Description |
| --- | --- | --- |
| Key | stat\_max\_hp | Has two uses:  * Most commonly, it specifies the target of the effect's behaviour: For example, if you're modifying a stat, the key is the stat (eg "stat\_max\_hp"). * The second use is to specify a custom effet key, with the effect ID being the key: For example, Crown uses the key "harvesting\_growth". |
| Text Key | *n/a* | If an effect key is specified, it's retrieved from the translation file.  * For simple stat changes, you don't need to provide a Text Key. But for anything more complex than basic stat changes, you'll probably need one. * For example, Crown's Text Key is "effect\_harvesting\_growth". * The translation string can include placeholders for args (arguments), which replace strings like "{0}", "{1}", etc. * If you're making your own custom effect, you can specify what value these args should use with the method get\_args in your effect file. * To see how they're processed, view the "text" method in singletons/text.gd.   + This method basically reads the Text Key from the translations file, and works out where the arg replacements should be (ie. "{0}", "{1}", etc)   + Then replaces it them with the args provided. |
| Value | 8 | Sets the strength of the effect. For stats, this determines how much of a stat should be increased. The number can also be negative, which means a stat should be decreased. Sometimes the Value is used as a boolean, where 0 means FALSE/OFF/DISABLED, and 1 means TRUE/ON/ENABLED. Examples:   * [Alien Eyes]  Alien Eyes = The value of 6 determines that 6 Alien Eyes should be shot. * [Baby Elephant]  Baby Elephant = The value of 25 is used to determine that the chance of Baby Elephant's effect is 25%. |
| Custom Key | *n/a* | Custom Key can be used instead of Key, to determine a special effect. This allows you to use the Key to specify, in most cases, the stat that the effect should act upon, while also using a custom effect. Example:   * [Anvil]  Anvil's effect is set with its Custom Key, "upgrade\_random\_weapon". * The effect upgrades a random weapon, and if it can't, then it increases a stat. * Anvil's effect sets the key to "stat\_armor", which means that the increased stat is Armor * (And its value of "2" means that the Armor stat should be increased by 2.) |
| Storage Method | Sum | Determines how the value should be saved/applied:  * **Sum** = The value will be added (or deducted) from whatever the current run's effect value is.   + Acid uses this to add +8 to the current Max HP value.   + Your final Max HP value is the *sum* of whatever your current Max HP is, plus Acid's value of +8. * **Key Value** = ???   + Used by: apprentice / farmer\_effect\_2b / glutton\_effect\_1 / peacock\_effect\_2 / peacock\_effect\_3 * **Replace** = This effect's value should replace (ie. override) the current run's stat.   + Eg. Arms Dealer uses "minimum\_weapons\_in\_shop", with a value of 1, which replaces any other values in the run. |
| Effect Sign | From Value | Determines how to get the sign ("+" or "-") of the value.  * **Positive** = Force a plus sign (+) * **Negative** = Force a minus sign (-) * **From Value** = Get the sign from the value. If it's positive, show +, and vice versa. This is usually the best setting to use. * **Neutral** = Ensures no sign will be added. * **From Arg** = This means that the sign or format is specified with Custom Args. |
| Custom Args | *n/a* | Allows you to determine the formatting of any and all args that this effect uses. See below for more details. |

#### custom\_arg.gd

Location: res://items/global/custom\_arg.gd

Not an effect file, but it used by many effects. Applied to the `custom\_args` property, this allows you to format additional args.

You can find items that use this by searching the code for: `custom_args = [ SubResource(`

For example, open estys\_couch\_effect\_1.tres in Godot's Inspector, which has lots of args ("+2 HP Regeneration for every -1% Speed you have.").

## Item Effects

Location: res://effects/items/\*.gd

Despite the heading, these effects can actually be used by characters and weapons too.

| File (\*.gd) | key | custom\_key | text\_key | Description | Used By |
| --- | --- | --- | --- | --- | --- |
| effect.gd | Stat ID, eg: `stat_max_hp` / `bounce` |  | *not specified* | Increases a stat (key) by the value | *Many items* |
| projectile\_effect.gd | `alien_eyes` |  | `effect_alien_eyes` | Shoots {0} alien eyes around you every {4} seconds dealing {1} ({3}) damage each | [Alien Eyes]  Alien Eyes |
| effect.gd | Stat ID, eg: `stat_max_hp` / `bounce` | `upgrade_random_weapon` | `effect_upgrade_random_weapon` | A random weapon is upgraded when entering a shop. If you have no weapon to upgrade, you gain {VALUE} {STAT} instead. | [Anvil]  Anvil |
| burn\_chance\_effect | `burn_chance` |  | `effect_burn_chance` | Attacks have a {0} chance to deal {1}x{2} ({3}) burning damage. Needs a corresponding burning\_data stats file | [Scared Sausage]  Scared Sausage |
| class\_bonus\_effect | `effect_weapon_class_bonus` |  | *not specified* | {0} {1} with {2} weapons Grants a bonus to a specific stat (stat\_name) when using a specific weapon class (weapon\_class). Eg "+100 Range with Precise weapons" | [Brawler]  Brawler, [Crazy]  Crazy,  [Doctor]  Doctor,  [Ghost]  Ghost,  [Wildling]  Wildling |
| convert\_stat\_effect | `materials` |  | `effect_convert_stat_end_of_wave` | {0} of your {1} are converted into {2} at the end of a wave ({3} {1} = {4} {2}) | [Demon]  Demon |
| dmg\_when\_death\_effect | `dmg_when_death_from_luck` |  | `effect_deal_dmg_when_death` | {0} chance to deal {1} ({2}) damage to a random enemy when an enemy dies | [Cyberball]  Cyberball |
| dmg\_when\_pickup\_gold\_effect | `dmg_when_pickup_gold_from_luck` |  | `effect_deal_dmg_when_pickup_gold` | {0} chance to deal {1} ({2}) damage to a random enemy when you pick up a material | [Baby Elephant]  Baby Elephant, [Lucky]  Lucky |
| gain\_stat\_for\_every\_stat\_effect | Stat ID, eg: `stat_max_hp` / `bounce` |  | `effect_gain_stat_for_every_enemy` `effect_gain_stat_for_every_perm_stat`  `effect_gain_stat_for_every_stat` | Links 2 stats together:  * {value} {stat} for every current living enemy * {value} {stat} for every permanent {2} {3} you have * {value} {key} for every {2} {3} you have * *Specify the 1st stat with key* * *Specify the 2nd stat with stat\_scaled* | [Artificer]  Artificer, [Chunky]  Chunky,  [Generalist]  Generalist,  [Hunter]  Hunter,  [Knight]  Knight,  [Saver]  Saver,  [Speedy]  Speedy, |
| gain\_stat\_for\_every\_stat\_effect | `stat_attack_speed` |  | `effect_gain_stat_for_every_enemy` |  | [Community Support]  Community Support |
| gain\_stat\_for\_every\_stat\_effect | `stat_max_hp` |  | `effect_gain_stat_for_every_stat` |  | [Padding]  Padding |
| gain\_stat\_for\_every\_stat\_effect | `stat_attack_speed` |  | `effect_gain_stat_for_every_stat` |  | [Retromation's Hoodie]  Retromation's Hoodie |
| gain\_stat\_for\_every\_stat\_effect | `stat_engineering` |  | `effect_gain_stat_for_every_stat` |  | [Strange Book]  Strange Book |
| gain\_stat\_for\_every\_stat\_effect | `stat_hp_regeneration` |  | `effect_gain_stat_for_every_perm_stat` |  | [Esty's Couch]  Esty's Couch |
| gain\_stat\_for\_every\_stat\_effect | `stat_percent_damage` |  | `effect_gain_stat_for_every_perm_stat` |  | [Power Generator]  Power Generator |
| healing\_effect | `effect_heal` |  | *not specified* | Only used by consumables. Functionally useless in the shop. | **Fruit** **Legendary Crate** |
| hp\_cap\_effect | `hp_cap` |  | `effect_hp_cap_at_current_value` | Your Max HP is capped at its current value | [Handcuffs]  Handcuffs |
| item\_exploding\_effect | `explode_on_hit` |  | `effect_explode_on_hit` | You explode for {damage} ({scaling}) damage when you take damage. *Requires an explosion stats file, which sets the damage and scaling.* | [Bull]  Bull |
| item\_exploding\_effect | `explode_on_death` |  | `effect_explode_on_death` | Enemies have a {0} chance to explode for {1} ({2}) damage when they die | [Landmines]  Landmines |
|  | [Rip and Tear]  Rip and Tear |
| pacifist\_effect | `pacifist` |  | `effect_pacifist` | Gain {value} material and XP for every living enemy at the end of a wave | [Pacifist]  Pacifist |
| projectile\_effect | `projectiles_on_death` |  | `effect_projectiles_on_death` | Spawns projectiles when an enemy dies. Requires an associated projectile stats data (.tres) file.  The .tres can be custom, or you can use the default *base\_ranged\_weapon\_stats.tres* | [Baby with a Beard]  Baby with a Beard |
| remove\_speed\_effect | `remove_speed` |  | `effect_remove_speed` | Hitting an enemy reduces their speed by *x*%. The max removed amount can be changed (eg Ugly Tooth is max of -30%) | [Ugly Tooth]  Ugly Tooth |
| replace\_effect | `double_hp_regen_below_half_health` |  | `effect_double_hp_regen_below_half_health` |  | [Regeneration Potion]  Regeneration Potion |
| replace\_effect | `minimum_weapons_in_shop` |  | `effect_minimum_weapon_in_shop` |  | [Arms Dealer]  Arms Dealer |
| replace\_effect | `weapon_slot` |  | `effect_no_weapons` |  | [Bull]  Bull |
| replace\_effect | `hp_shop` |  | `effect_hp_shop` |  | [Demon]  Demon |
| replace\_effect | `trees_start_wave` |  | *not specified* | Sets the first wave that Trees can spawn on. | [Explorer]  Explorer |
| replace\_effect | `max_melee_weapons` |  | `effect_generalist` |  | [Generalist]  Generalist |
| replace\_effect | `max_ranged_weapons` |  | `[EMPTY]` |  | [Generalist]  Generalist |
| replace\_effect | `dodge_cap` |  | `effect_dodge_cap` |  | [Ghost]  Ghost |
| replace\_effect | `weapon_slot` |  | `effect_max_weapons` |  | [Multitasker]  Multitasker |
| replace\_effect | `can_attack_while_moving` |  | `effect_cant_attack_while_moving` |  | [Soldier]  Soldier |
| replace\_effect | `double_boss` |  | `effect_double_boss` |  | **Danger 5** |
| starting\_item\_effect | `starting_item` |  | `effect_starting_item` |  | [Brawler]  Brawler, [Crazy]  Crazy,  [Engineer]  Engineer,  [Mage]  Mage,  [Pacifist]  Pacifist,  [Ranger]  Ranger,  [Saver]  Saver,  [Wildling]  Wildling, |
| stat\_effect | `stat_armor` |  | `effect_stat_while_not_moving` |  | [Barricade]  Barricade |
| stat\_effect | `stat_dodge` |  | `effect_stat_while_not_moving` |  | [Chameleon]  Chameleon |
| stat\_effect | `gold_on_crit_kill` |  | `effect_gold_on_crit_kill` |  | [Hunting Trophy]  Hunting Trophy |
| stat\_effect | `stat_attack_speed` |  | `effect_stat_while_not_moving` |  | [Statue]  Statue |
| stat\_effect | `stat_percent_damage` |  | `effect_on_hit` |  | [Triangle of Power]  Triangle of Power |
| stat\_effect | `stat_percent_damage` |  | `effect_gain_stat_end_of_wave` |  | [Vigilante Ring]  Vigilante Ring |
| stat\_effect | `stat_percent_damage` |  | `effect_stack_stat` |  | [Wisdom]  Wisdom |
| stat\_effect | `stat_max_hp` |  | `effect_gain_stat_end_of_wave` |  | [Grind's Magical Leaf]  Grind's Magical Leaf |
| stat\_effect | `stat_hp_regeneration` |  | `effect_gain_stat_end_of_wave` |  |
| stat\_effect | `stat_lifesteal` |  | `effect_gain_stat_end_of_wave` |  |
| stat\_gains\_modification\_effect | `effect_increase_stat_gains` |  | *not specified* |  | *Many characters* |
| stat\_gains\_modification\_effect | `effect_reduce_stat_gains` |  | *not specified* |  | *Many characters* |
| structure\_effect | *not specified* |  | `effect_landmines` |  | [Landmines]  Landmines [Screwdriver]  Screwdriver |
| tier\_effect | `min_weapon_tier` |  | `effect_min_weapon_tier` |  | [Knight]  Knight |
| tier\_effect | `max_weapon_tier` |  | `effect_max_weapon_tier` |  | [Wildling]  Wildling |
| turret\_effect | *not specified* |  | `effect_turret` |  | [Turret]  Turret [Wrench]  Wrench |
| turret\_effect | *not specified* |  | `effect_turret_healing` |  | [Medical Turret]  Medical Turret |
| turret\_effect | *not specified* |  | `effect_turret_laser` |  | [Laser Turret]  Laser Turret |
| turret\_effect | *not specified* |  | `effect_turret_rocket` |  | [Explosive Turret]  Explosive Turret |
| turret\_effect | *not specified* |  | `effect_tyler` |  | [Tyler]  Tyler |
| turret\_effect | `wandering_bot` |  | `effect_wandering_bot` |  | [Wandering Bot]  Wandering Bot |
| turret\_flame\_effect | *not specified* |  | `effect_turret_flame` |  | [Incendiary Turret]  Incendiary Turret [Wrench]  Wrench (Tier 2) |
| unique\_weapon\_effect | `stat_attack_speed` |  | `effect_unique_weapon_bonus` |  | [Focus]  Focus |
| unique\_weapon\_effect | `stat_attack_speed` |  | `effect_unique_weapon_bonus` |  | [Spider]  Spider |
| weapon\_bonus\_effect | *???* |  | *???* |  | *unused* |
| weapon\_gain\_effect | *???* |  | *???* |  | *unused* |

Other effects (TODO):

* chance\_stat\_damage\_effect
* stat\_cap\_effect
* stat\_with\_max\_effect

## Weapon Effects

Stored in res://effects/weapons/\*.gd

Like Item Effects above, some of these can be used by items/characters.

| Effect File (\*.gd) | key | Used By |
| --- | --- | --- |
| burning\_effect | `effect_burning` | Flame Turret, Flaming Knuckles, Torch, Flamethrower, Wand |
| exploding\_effect | `effect_explode_melee` | Plank, Plasma Sledgehammer, Power Fist, Nuclear Launcher, Shredder |
| gain\_stat\_every\_killed\_enemies\_effect | `effect_gain_stat_every_killed_enemies` | Ghost Axe, Ghost Flint, Ghost Scepter |
| projectiles\_on\_hit\_effect | `effect_projectiles_on_hit` | Cactus Mace, Sniper Gun |
| projectiles\_on\_hit\_effect | `effect_lightning_on_hit` | Lightning Shiv |
| projectiles\_on\_hit\_effect | `effect_slow_projectiles_on_hit` | Thunder Sword |
| slow\_in\_zone\_effect | `effect_slow_in_zone` | Taser |
| weapon\_stack\_effect | `effect_weapon_stack` | Stick |

## Danger Effects

| Effect File (\*.gd) | Key | Danger | Notes |
| --- | --- | --- | --- |
| effects/weapons/null\_effect.gd | `effect_no_modifiers` | Danger 0 | - |
| effects/weapons/null\_effect.gd | `effect_new_enemies` | Danger 1+ | There's no code directly related to this key |
| effects/weapons/null\_effect.gd | `effect_elites` | Danger 2+ | There's no code directly related to this key |
| items/global/effect.gd | `enemy_strength` | Danger 3 | Text key is `EFFECT_STRONGER_ENEMIES`, value is: `12` |
| items/global/effect.gd | `enemy_strength` | Danger 4 | Text key is `EFFECT_STRONGER_ENEMIES`, value is: `26` |
| effects/weapons/null\_effect.gd | `effect_more_elites` | Danger 4+ | There's no code directly related to this key |
| items/global/effect.gd | `enemy_strength` | Danger 5 | Text key is `EFFECT_STRONGER_ENEMIES`, value is: `40` |
| effects/items/replace\_effect.gd | `double_boss` | Danger 5 | Text key is `effect_double_boss` |

## List of Effect Keys

This section lists most of the effect keys, taken from the effect init arrays in run\_data.gd (`init_tracked_effects` & `init_effects`).

Many of these can be applied with effect.gd (res://items/global/effect.gd).

See Stats > Secondary Stats for a list of the items these effects can apply to.

### Primary Stats

| Effect Key | Notes |
| --- | --- |
| `stat_max_hp` | [Max HP]  Max HP |
| `stat_hp_regeneration` | [HP Regeneration]  HP Regeneration |
| `stat_lifesteal` | [Life Steal]  Life Steal |
| `stat_percent_damage` | [Damage]  Damage |
| `stat_melee_damage` | [Melee Damage]  Melee Damage |
| `stat_ranged_damage` | [Ranged Damage]  Ranged Damage |
| `stat_elemental_damage` | [Elemental Damage]  Elemental Damage |
| `stat_attack_speed` | [Attack Speed]  Attack Speed |
| `stat_crit_chance` | [Crit Chance]  Crit Chance |
| `stat_engineering` | [Engineering]  Engineering |
| `stat_range` | [Range]  Range |
| `stat_armor` | [Armor]  Armor |
| `stat_dodge` | [Dodge]  Dodge |
| `stat_speed` | [Speed]  Speed |
| `stat_luck` | [Luck]  Luck |
| `stat_harvesting` | [Harvesting]  Harvesting |

### Misc

Some of these are repeated from above, others are only set with `effect_key`. Search the decompiled project for `effect_key` to find the latter.

List of effects via: res://singletons/run\_data.gd > `func init_effects`

Also try searching: `RunData.effects["effect_key"]` (replace `effect_key` with a key).

See also: List of %/flat stat text modifiers: res://singletons/text.gd

| key | text\_key | Description | Used In (effect file, \*.tres) |
| --- | --- | --- | --- |
| additional\_weapon\_effects | effect\_additional\_weapon\_bonus | Changes a stat (key) based on how many weapons you have | multitasker\_effect\_2 *[effect\_key]* |
| bounce | effect\_bouncing | Adds bouncing to all projectiles | ricochet\_effect\_1 |
| bounce\_damage | *none* | Increase bounce damage by *x*. Can't exceed the base damage. | arms\_dealer\_effect\_1b, engineer\_effect\_4, farmer\_effect\_4, one\_arm\_effect\_2 |
| burn\_chance | effect\_burn\_chance | Chance to inflict burn. Needs a corresponding *burning\_data* stats file | scared\_sausage\_effect\_1 |
| burning\_cooldown\_reduction | effect\_burning\_cooldown\_reduction | Makes burning tick faster | eye\_surgery\_effect\_1 |
| burning\_spread | effect\_burning\_spread | Makes burning spread to +*`x`* more enemies | snake\_effect\_1 |
| can\_attack\_while\_moving | effect\_cant\_attack\_while\_moving | Set to `0` to prevent attacks while moving | soldier\_effect\_5 |
| cant\_stop\_moving | --- | Set to `1` to stop the player from being able to stop moving. *Used in Invasion's "Pants Ant" item* | *Unused, but appears to have some code that supports it.* |
| chance\_double\_gold | effect\_chance\_double\_gold | % chance to double materials when they're collected | metal\_detector\_effect\_1 |
| class\_bonus\_effect | effect\_weapon\_class\_bonus | Grants a bonus to a specific stat (stat\_name) when using a specific weapon class (weapon\_class) | brawler\_effect\_1, crazy\_effect\_1, doctor\_effect\_1, ghost\_effect\_1, wildling\_effect\_1 |
| consumable\_heal | effect\_consumable\_heal | Increase HP gained from consumables | alien\_worm\_effect\_2, lemonade\_effect\_1, weird\_food\_effect\_1, chunky\_effect\_3, chopper\_effect, chopper\_4\_effect |
| convert\_stats\_end\_of\_wave | effect\_convert\_stat\_end\_of\_wave | Converts a stat (key) to another stat (to\_stat) when a wave ends | demon\_effect\_1 |
| destroy\_weapons |  | Removes all held weapons when you enter a shop | arms\_dealer\_effect\_3 |
| diff\_gold\_drops | --- | Appears to increase/decrease the chance for enemies to drop materials by % | *Unused, but appears to have some code that supports it.* |
| dmg\_when\_death\_from\_luck | effect\_deal\_dmg\_when\_death | % chance to deal a % of luck as damage, when an enemy dies. Accepts a stat option, but **only** scales with Luck, ignoring the stat you specify | cyberball\_effect\_1 |
| dmg\_when\_pickup\_gold\_from\_luck | effect\_deal\_dmg\_when\_pickup\_gold | % chance to deal a % of luck as damage, when you collect a material. As above, accepts a stat but only scales with Luck | baby\_elephant\_effect\_1, lucky\_effect\_3 |
| dodge\_cap | effect\_dodge\_cap | Increases/decreases the dodge cap by a %. Warning: This increases the cap, it doesn't overwrite it. So you'll probably need to add a condition to check for Ghost (or just check the current cap). Default is 60% (or 90% with Ghost). | ghost\_effect\_3 |
| double\_boss | effect\_double\_boss | Makes 2 bosses spawn instead of 1 | difficulty\_5\_effect\_4 |
| double\_hp\_regen | effect\_double\_hp\_regen | Makes HP Regeneration trigger twice as often | doctor\_effect\_3 |
| double\_hp\_regen\_below\_half\_health | effect\_double\_hp\_regen\_below\_half\_health | Makes HP Regeneration trigger twice as often, when you're below 50% HP | potion\_effect\_1 |
| enemy\_gold\_drops | effect\_enemy\_gold\_drops | Change the amount of materials dropped by enemies. This is an **int** (eg -50), not a *float* (eg -0.5).  See also: g*old\_drops, neutral\_gold\_drops* | explorer\_effect\_8 |
| enemy\_speed | --- | Change enemy movement speed | +: alien\_baby\_effect\_2, explorer\_effect\_9 |
| -: snail\_effect\_1, old\_effect\_1 |
| enemy\_strength | effect\_stronger\_enemies | Affects both enemy HP, and the damage they deal | difficulty\_3\_effect\_2, difficulty\_4\_effect\_2, difficulty\_5\_effect\_2 |
| explode\_on\_death | effect\_explode\_on\_death | % chance for enemies to explode on death. Needs a corresponding weapon\_stats file | rip\_and\_tear\_effect\_1 |
| explode\_on\_hit | effect\_explode\_on\_hit | Explode when you take damage. Always procs. You can set the chance%, but this is ignored | bull\_effect\_4 |
| explosion\_damage | *none* | Increases explosion damage | dynamite\_effect\_1, explosive\_shells\_effect\_1, etc |
| explosion\_size | *none* | Increases explosion size | plastic\_explosive\_effect\_1, artificer\_effect\_1b |
| free\_rerolls | effect\_free\_shop\_reroll | Adds free rerolls. Can't be negative | dangerous\_bunny\_effect\_0 |
| gain\_\* |  | Change stat modifications by *x*%, eg. "*Increase range modifications by 50%*". Added via *stat\_gains\_modification\_effect*, and applied via *get\_stat\_gain.* | See `RunData.effects["gain_" + stat]` |
| gain\_pct\_gold\_start\_wave | effect\_gain\_pct\_gold\_start\_wave | Gain/lose +x% of your materials when a wave starts. | piggy\_bank\_effect\_1 |
| gold\_drops | effect\_enemy\_gold\_drops | Changes % of dropped materials. Int, not a float. See also: *enemy\_gold\_drops; neutral\_gold\_drops* | explorer\_effect\_8, farmer\_effect\_3, streamer\_effect\_2b |
| gold\_on\_crit\_kill | effect\_gold\_on\_crit\_kill | Gain materials when you score a crit | hunting\_trophy\_effect\_1, dagger\_effect |
| group\_structures | effect\_group\_structures | Makes structures (mines/turrets) spawn closely grouped together | engineer\_effect\_3 |
| harvesting\_growth | effect\_harvesting\_growth | Increase/decrease the % Harvesting growth. Without items it's 5% at the end of each wave. Farmer has +5, Crown has +8. | crown\_effect\_1, farmer\_effect\_2 |
| heal\_when\_pickup\_gold | effect\_heal\_when\_pickup\_gold | % chance to heal 1HP when you pick up materials. Can't change the healed amount, only the chance | cute\_monkey\_effect\_1 |
| hp\_cap | effect\_hp\_cap\_at\_current\_value | Changes the Max HP cap. Default is 999999. Use *set\_cap\_to\_current\_max\_hp=true* to cap at current. | handcuffs\_effect\_4 |
| hp\_shop | effect\_hp\_shop | Changes shop items to cost Max HP, instead of materials | demon\_effect\_2 |
| hp\_start\_next\_wave | effect\_hp\_start\_next\_wave | Start the next wave with % less HP. *Int, not float.* | weird\_ghost\_effect\_2 |
| hp\_start\_wave | effect\_start\_wave\_less\_hp | Start ALL waves with % less HP. *Int, not float.* | sad\_tomato\_effect\_2 |
| inflation | --- | Increases the cost of items (even more), based on the current wave. *Inflation was removed. It was part of the original demo.* |  |
| instant\_gold\_attracting | effect\_instant\_gold\_attracting | % chance to attract dropped materials | baby\_gecko\_effect\_1, sifds\_relic\_effect\_1 |
| item\_box\_gold | effect\_item\_box\_gold | +x materials when you pick up a Crate | bag\_effect\_1 |
| items\_price | *none* | Change shop item costs by *x*% | coupon\_effect\_1, entrepreneur\_effect\_0, mutant\_effect\_2, saver\_effect\_4 |
| knockback | effect\_knockback | Add/reduce knockback for all weapons by *x* | boxing\_glove\_effect\_1 |
| lose\_hp\_per\_second | effect\_lose\_hp\_per\_second | HP is reduced by -*x* every second | blood\_donation\_effect\_2, sick\_effect\_3 |
| map\_size | *none* | Increase/decrease the map size by *x*% | explorer\_effect\_6, old\_effect\_3 |
| max\_melee\_weapons | effect\_generalist | Set the max number of held melee weapons to *x* | generalist\_effect\_3 |
| max\_ranged\_weapons | [EMPTY] | Set the max number of held ranged weapons to *x* | generalist\_effect\_4 |
| max\_weapon\_tier | effect\_max\_weapon\_tier | Set the max tier for weapons to 1/2/3/4. Zero-based, so 0 = tier 1, 1 = tier 2, etc. | wildling\_effect\_3 |
| min\_weapon\_tier | effect\_min\_weapon\_tier | Set the min tier for weapons to 1/2/3/4. Zero based (see above) | knight\_effect\_4 |
| neutral\_gold\_drops | *none* | Increases materials from EntityType.NEUTRAL by +x% (ie. trees) See also: *gold\_drops; enemy\_gold\_drops* | Unused, but supported in the code |
| no\_melee\_weapons | effect\_no\_melee\_weapons | Stops melee weapons appearing in the shop. Doesn't remove weapons that are already held. | ranger\_effect\_5 |
| no\_min\_range | *none* | If 1, the min\_range of a weapon is used. Useless in vanilla because all weapons have a min\_range of 0. | Unused, but supported in the code |
| no\_ranged\_weapons | effect\_no\_ranged\_weapons | Stops ranged weapons appearing in the shop. Doesn't remove weapons that are already held. | gladiator\_effect\_3, knight\_effect\_3 |
| number\_of\_enemies | *none* | Increase/decrease the number of enemies that spawn, when a group of them spawns | candle\_effect\_3, gentle\_alien\_effect\_2, mouse\_effect\_2, white\_flag\_effect\_2, explorer\_effect\_7, loud\_effect\_2, old\_effect\_4 |
| one\_shot\_trees | effect\_one\_shot\_trees | Makes trees get destroyed in 1 hit | lumberjack\_shirt\_effect\_1 |
| pacifist | effect\_pacifist | Gain x% materials and XP per living enemy when a wave ends. No effect if 0 or below. | pacifist\_effect\_2 |
| pickup\_range | effect\_pickup\_range | Change pickup range by *x*% | alien\_tongue\_effect\_1, gnome\_effect\_4, little\_frog\_effect\_1, explorer\_effect\_4, soldier\_effect\_3 |
| piercing | effect\_piercing | Adds +1 piercing to all projectiles | bandana\_effect\_1 |
| piercing\_damage | effect\_piercing\_damage | Bounce damage. Can't exceed the base damage. | pumpkin\_effect\_1, arms\_dealer\_effect\_1b, engineer\_effect\_4, farmer\_effect\_4, one\_arm\_effect\_2 |
| projectiles\_on\_death | effect\_projectiles\_on\_death | Spawns projectiles when an enemy dies. Requires an associated projectile stats data (.tres) file.  The .tres can be custom, or you can use the default *base\_ranged\_weapon\_stats.tres* | baby\_with\_a\_beard\_effect\_1 |
| recycling\_gains | effect\_recycling\_gains | Increase gains from recycling. Recycling Machine = +35%, Entrepreneur = +25%  (total: +60%, so realistically you'd need to use set this to <40 to avoid an infinite money exploit with Entrepreneur and Recycling Machine) | recycling\_machine\_effect\_1, entrepreneur\_effect\_2 |
| remove\_speed | effect\_remove\_speed | Hitting an enemy reduces their speed by *x*%. The max removed amount can be changed (eg Ugly Tooth is max of -30%) | ugly\_tooth\_effect\_1 |
| starting\_item | effect\_starting\_item | Sets a starting item for a character | Many characters, too many to list |
| stat\_links | *n/a* | Seems to be used by *gain\_stat\_for\_every\_stat\_effect.gd*, to associate one stat with another (eg. gain *X* per *y*). Linked stats can be: General stats (stat\_max\_hp etc), "*materials*", "*structure*" (number of structures) and "*living\_enemy*". |  |
| stats\_end\_of\_wave | effect\_gain\_stat\_end\_of\_wave | Gain stats when the wave ends | grinds\_magical\_leaf\_effect\_\* (all 3), vigilante\_ring\_effect\_1 |
| structures | *n/a* | Array of structures. Should not be modified outside of *struture\_effect.gd*. | via: structure\_effect via: gain\_stat\_for\_every\_stat\_effect |
| temp\_stats\_on\_hit | effect\_on\_hit | Gain temporary stats when you take damage, until the end of the wave. Only works with the core stats ("stat\_\*"), plus *explosion\_size* and *explosion\_damage*. See *temp\_stats.gd* for the full list. | triangle\_of\_power\_effect\_3, masochist\_effect\_1 |
| temp\_stats\_stacking | effect\_stack\_stat | Gain temporary stats every 5 seconds, until the end of the wave. Can't change the timer, fixed to 5sec.  Ticks 4 times in a 20sec wave (1), 12 times in a 60sec wave (9), 18 times in a 90sec wave (10+). | wisdom\_effect\_1 |
| temp\_stats\_while\_not\_moving | effect\_stat\_while\_not\_moving | Gain temporary stats when you stand still, until you move again. Lasts until the wave ends. | barricade\_effect\_1, chameleon\_effect\_1, statue\_effect\_1, soldier\_effect\_1, soldier\_effect\_2, speedy\_effect\_3, streamer\_effect\_1 |
| torture | effect\_torture | Stops you healing in any way. Gain +*x* HP per second instead | torture\_effect\_2 |
| trees | effect\_trees | Increases the number of tress that can spawn at once. | tree\_effect\_1, explorer\_effect\_1 |
| trees\_start\_wave | [EMPTY] | Either makes trees spawn more often, or makes trees spawn in immediately after starting a wave (see *\_physics\_process* in *wave\_manager.gd*) | explorer\_effect\_11 |
| unique\_weapon\_effects | effect\_unique\_weapon\_bonus | Gain stats based on the number of unique weapons | focus\_effect\_2, spider\_effect\_2 |
| weapon\_bonus | effect\_additional\_weapon\_bonus | Gain stats based on the number of weapons you currently hold | focus\_effect\_2, spider\_effect\_2, gladiator\_effect\_1, multitasker\_effect\_2 |
| weapon\_class\_bonus | *n/a* | Gain bonus stats based on the number of held weapons in the specified class | brawler\_effect\_1, crazy\_effect\_1, doctor\_effect\_1, ghost\_effect\_1, wildling\_effect\_1 see: *effect\_weapon\_class\_bonus* |
| weapon\_slot | effect\_no\_weapons effect\_max\_weapons | Set the number of weapon slots to *x* | bull, multitasker, one arm |
| xp\_gain | *none* | Increase/decrease XP gain by *x*% | bean\_teacher\_effect\_1, black\_belt\_effect\_1, diploma\_effect\_2, scar\_effect\_1 mutant\_effect\_1 |

Note: These effects are listed in run\_data, but don't do anything: *gambler*, *leave\_burning*, *wandering\_bots*.

### Added in v0.6.1.6

* double\_hp\_regen\_below\_half\_health
* hit\_protection
* minimum\_weapons\_in\_shop
* percent\_materials (only works with *temp\_stats\_while\_not\_moving*)
* temp\_stats\_while\_moving
* upgrade\_random\_weapon
* weapons\_price

### Added in v0.8.0.3

View more details in: *Patch 0.8.0.3/Modding Changes*

| Key | Text | Description | Item(s) | Characters |
| --- | --- | --- | --- | --- |
| consumable\_stats\_while\_max | EFFECT\_CONSUMABLE\_STAT\_WHILE\_MAX EFFECT\_CONSUMABLE\_STAT\_WHILE\_MAX\_LIMITED | Gain stats if you collect consumables at max HP | [Extra Stomach]  Extra Stomach | [Farmer]  Farmer,  [Glutton]  Glutton |
| convert\_stats\_half\_wave | EFFECT\_CONVERT\_STAT\_TEMP\_HALF\_WAVE | Converts stats halfway through the wave | > | [Cyborg]  Cyborg |
| damage\_against\_bosses | effect\_damage\_against\_bosses | Deal % more/less damage against elites/bosses | [Silver Bullet]  Silver Bullet | [Jack]  Jack |
| dmg\_on\_dodge | EFFECT\_DEAL\_DMG\_WHEN\_DODGE | Deal damage when you dodge (Chance%) | [Riposte]  Riposte | - |
| dmg\_when\_death | EFFECT\_DEAL\_DMG\_WHEN\_DEATH | Damage a random enemy when another enemy dies (Chance%) | [Cyberball]  Cyberball | - |
| dmg\_when\_heal | EFFECT\_DEAL\_DMG\_WHEN\_HEAL | Damage a random enemy when you heal (Chance%) | > | [Lich]  Lich |
| dmg\_when\_pickup\_gold | EFFECT\_DEAL\_DMG\_WHEN\_PICKUP\_GOLD | Damage a random enemy when you collect a material | [Baby Elephant]  Baby Elephant | [Lucky]  Lucky |
| enemy\_damage | - | Deal % more/less damage against enemies (not elites/bosses) | [Peacock]  Peacock | [Jack]  Jack |
| enemy\_health | - | Enemies have % more/less HP | > | [Jack]  Jack |
| explode\_on\_consumable | effect\_explode\_on\_consumable | Explode when you collect a consumable (Chance%) | [Spicy Sauce]  Spicy Sauce | [Glutton]  Glutton |
| extra\_enemies\_next\_wave | effect\_extra\_enemies\_next\_wave | Lamprey enemies will span at the start of the next wave | [Bait]  Bait | - |
| giant\_crit\_damage | effect\_giant\_crit\_damage | Crits deal % of an enemy's HP as bnus damage | [Giant Belt]  Giant Belt | - |
| heal\_on\_crit\_kill | effect\_heal\_on\_crit\_kill | Heal 1 HP when killing an enemy with a critical hit (Chance%) | [Tentacle]  Tentacle | - |
| heal\_on\_dodge | EFFECT\_HEAL\_WHEN\_DODGE | Heal x HP when you dodge (%Chance) | [Adrenaline]  Adrenaline | - |
| starting\_weapon | effect\_starting\_item | Starting weapon for characters. Key is the weapon's `my_id` | > | [Brawler]  Brawler,  [Crazy]  Crazy, [Cyborg]  Cyborg,  [Engineer]  Engineer,  [Ranger]  Ranger,  [Wildling]  Wildling |
| stats\_next\_wave | effect\_stat\_next\_wave | Change stats, for the next wave only | [Peacock]  Peacock | - |
| structures\_cooldown\_reduction | effect\_structures\_cooldown\_reduction | Reduces the attack cooldown of your structures by *x* (scales with stat specified with *key*) | [Improved Tools]  Improved Tools | - |
| temp\_pct\_stats\_stacking | *None* | (Needs confirming:) Similar to `temp_stats_stacking`, but increases stat x *by y%* every 5 seconds, until the end of the wave | *None* | - |
| temp\_pct\_stats\_start\_wave | *None* | (Needs confirming:) Increase stat *x* by y% at the start of a wave. | *None* | - |
| upgrade\_random\_weapon | effect\_upgrade\_random\_weapon | See Anvil. The stat that gets increased if all weapons are maxed can be chanegd with `key`. | [Anvil]  Anvil |  |

### Added in v1.0.0.3

View more details in: Modding Changes for 1.0.0.3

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

| Modding [T] | |
| --- | --- |
| Wiki | Modding  •  Notes  •  Effects  •  Vanilla Items |
| Godot | Download  •  Docs  •  GDRETools  •  GodotSteam  •  Jonus' Tutorial |
| Misc | BrotatoMods  •  Cooldown Calculator |
