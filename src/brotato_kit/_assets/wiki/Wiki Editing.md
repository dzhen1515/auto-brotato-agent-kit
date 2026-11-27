# Wiki Editing

来源: https://brotato.wiki.spellsandguns.com/Wiki_Editing

This page serves as a reminder/introduction for contributors, with sections listing general editing tips, plus a full list of every custom template.

## General

### Character Pages

If you're adding strategy information to a Character page,  [One Armed]  One Armed is a good point of reference. It has a table for synergies and makes liberal use of the MiniIconbox template. Another good character page to reference is  [Mage]  Mage, who has a section for their starting items, and  [Ranger]  Ranger, who has a Notes section for their starting weapons.

### Mod Pages

If you want to show things like character and weapon stats, Mod:Extatonion and Mod:Isaac\_Characters\_Mod are excellent points of reference, as they make great use of the special templates available.

### Uploads

You can upload many images at once with the Batch Uploader. View uploaded files via Special:ListFiles.

## Templates

Quick reference list of useful templates. See also: Special:UncategorizedTemplates. For cleanup, see Special:UnusedTemplates.

### Data

Contains all data of the specified type. Used by tables, infoboxes, Template:Iconbox, and more.

| Template | Description |
| --- | --- |
| Character\_Data | All data for Characters |
| Item\_Data | All data for Items |
| Weapon\_Data | All data for Weapons |
| Elite\_Data | All data for Elite Enemies |
| Boss\_Data | All data for Bosses |
| WeaponClass | Contains and shows stats for every Weapon Class |

To Do: Explain how to regenerate the corresponding page after adding the data

### General

Frequently used miscellaneous templates.

| Template | Description | Example | Preview |
| --- | --- | --- | --- |
| Iconbox | Shows items/weapons in a box, with lots of options. **Widely used.** | `{{Iconbox}}` |  |
| MiniIconbox | Mini version of Iconbox, meant for use within content. | `{{MiniIconbox|Acid}}` | [Acid]  Acid |
| Color | Colours text, eg. green. | `{{Color|red|-10%}}` | -10% |
| StatIcon | Stat icons, eg.  [Damage]  (Damage) | `{{StatIcon|Max HP}}` | [Max HP] |

### Mods

Specifically made for mod pages, to showcase characters/items/weapons.

| Template | Description | Preview |
| --- | --- | --- |
| MiniModIconbox | Mini icon box with a custom image and no link, intended for mod pages. |  |
| Version | Wraps around the mod's game version. Shows green if the version is current, red if it's behind. | 1.1.6.0 / 0.6.1.6 |
| LinkButton | A link styled to look like a button - for internal wiki links |  |
| ExternalLinkButton | A link styled to look like a button - for external links |  |

### Mods - StatsCard

| Template | Description | Preview |
| --- | --- | --- |
| StatsCard | Full item/weapon stats box, to showcase modded content. Matches the in-game design. |  |
| StatsCardWeapon | Wrapper for StatsCard, with pre-filled weapon stats to save you some time. |  |
| StatsCardWeaponTabs | Tabbed version of StatsCardWeapon, to show stats for every tier. |  |
| StatsCard\_GridToggles | Toggle buttons for filtering items. Use them to show/hide items with different stat tags. |  |
| StatsCard\_WeaponToggles | Toggle buttons to change all weapon tab tiers at once |  |

### Infobox

Adds a large section with lots of data. Shown on the right of the page. Some have helpers (see next section).

| Template | Description |
| --- | --- |
| Infobox\_Character | Infobox for a single Character. *Has a helper, listed below* |
| nfobox\_Character\_Helper | Adds Template:Infobox\_Character with pre-filled data, using the current page name. |
| Infobox\_Item | Infobox for a single Item |
| Infobox\_Weapon | Infobox for a single Weapon |
| Infobox\_Elite | Infobox for a single Elite Enemy |
| Infobox\_Boss | Infobox for a single boss |

### Text

Inserts pre-defined text that commonly appears on various page types.

| Template | Usage | Page Type | Description |
| --- | --- | --- | --- |
| Character | `{{Character}}` | Character | Character page text. Intro for all characters |
| CharacterUnlockedBy | `{{CharacterUnlockedBy}}` | Character | Character page text. Shows how to unlock the character |
| CharacterUnlocks | `{{CharacterUnlocks}}` | Character | Character page text. Shows what item the character unlocks |
| Item | `{{Item}}` | Item | Intro text |
| Unique | `{{Unique}}` | Item | States that the item is unique |
| Weapon | `{{Weapon}}` | Weapon | Intro text. Set the type with `{{Weapon|type=melee}}` or `{{Weapon|type=ranged}}` |
| WeaponPageClassText | `{{WeaponPageClassText}}` | Weapon | Weapon class text |
| WeaponClassIntroText | `{{WeaponClassIntroText}}` | Weapon Class | Intro for single weapon class page |
| ItemTagText | `{{ItemTagText|Exploration}}` | Many | Full sentence stating the characters attributed to the specified item tag |
| DefaultModInstall | `{{DefaultModInstall}}` | Mod | Mod install instructions link |
| ModDisclaimerText | `{{ModDisclaimerText}}` | Mod | Mod disclaimer mentioning link safety |

### Text Lists

Lists data.

| Template | Description |
| --- | --- |
| WeaponClassWeapons | Lists the Weapons that belong to a specific Weapon Class. |
| ItemTagCharacters | Lists the Characters that belong to a specific Item Tag. |

### Tables

Makes it easier to add tables and rows for specific data sets. The page for Template:TableHeaders shows examples for every template.

| Template | Description |
| --- | --- |
| TableHeaders | Table row headers for all rows listed below. The template's page has examples for all the templates below. |
| TableRowCharacter | Lists Characters |
| TableRowItem | Lists Items |
| TableRowWeapon | Lists Weapons |
| TableRowWeaponClass | Lists Weapon Classes |

### Tables - Generated

These tables are automatically generated, using Lua modules.

| Template | Description |
| --- | --- |
| GenerateCharacterStartingWeaponsTable | Generates a character's starting weapons table. Uses this module. Pulls data from Character\_Data. |

### Linked Icons

Add an pre-sized icon with a link to the specified item/weapon/character (eg. see Shop > Modifiers).

*Most of these were widely used in common templates, prior to Iconbox being updated with options that made them redundant for such use, and MiniIconbox being created.*

| Template | Example | Preview | Notes |
| --- | --- | --- | --- |
| CharacterIcon | `{{CharacterIcon|Well Rounded}}` | [Well Rounded]  Well Rounded |
| ItemIcon | `{{ItemIcon|Acid}}` | [Acid]  Acid |
| WeaponIcon | `{{WeaponIcon|Cacti Club}}` | [Cacti Club]  Cacti Club |
| MiscIcon | `{{MiscIcon|Tree}}` | [Tree]  Tree |

### Toggles

Can be used to show/hide sections by clicking a button.

| Template | Description | Code |
| --- | --- | --- |
| ToggleStart | Starts a toggleable section. The template page has docs for all the other toggle templates. | `{{ToggleStart}}` |
| ToggleEnd | Ends a toggleable section. Required, otherwise the page will break! | `{{ToggleEnd}}` |
| ToggleSection | Lets you make multiple toggleable sections that open/collapse from a single button. | `{{ToggleSection}}` |
| ToggleButton | Use with ToggleSection to make a toggle button separate from its target section(s). | `{{ToggleButton}}` |

### Navbox

Tables with links for quick navigation.

| Template | Description | Code |
| --- | --- | --- |
| NavBoxCharacters | Navigation box for Character pages. | `{{NavBoxCharacters}}` |
| NavBoxStats | Navigation box for Stat pages. | `{{NavBoxStats}}` |
| NavBoxModding | Navigation box for Modding pages. | `{{NavBoxModding}}` |

### Functions

Helper functions, used to get data with minimal template logic.

| Template | Description |
| --- | --- |
| GetType | Gets the type for the provided thing (item, weapon, character) |
| GetRarity | Gets the rarity for the provided item/weapon |
| GetVersion | Gets the current game version. Used by Template:Version |

### Deprecated

Templates that have been replaced with new/renamed versions.

| Deprecated Template | New Template | Reason |
| --- | --- | --- |
| WeaponSet | WeaponClass | Renamed "weapon set" to "weapon class" after data mining showed "class" to be the official name |
| WeaponSetWeapons | WeaponClassWeapons |
| TableRowSet | TableRowWeaponClass |
| Melee | Weapon | The Weapon template was expanded with options to show the melee/ranged text. |
| Ranged |

### DLC

Templates related to the Abyssal Terrors DLC(DLC)

| Template | Description |
| --- | --- |
| DLCLink | Add a DLC badge after a link |
| DLCBadge | Add a standalone DLC badge: (DLC) |
| GetDLCStatus | Check if an item/weapon is from the DLC |
| DLCNotice | Notice saying that the current page is part of the Abyssal Terrors DLC(DLC) |
| PrimalDreadDLCNotice | Notice saying that the current page is part of the Primal Dread DLC(DLC) |

### Notices

Adds a notice, usually at the top of a page.

|  |  |
| --- | --- |
| Template | Description |
| DLCNotice | Says that the current page is part of the Abyssal Terrors DLC(DLC) |
| PrimalDreadDLCNotice | Says that the current page is part of the Primal Dread DLC(DLC) |
| CommunityMainNotice | Warns that content is provided by the community |
| CommunityNotice | Warns that the current page was written by a member of the community (eg. for a guide) |

## Special

Special wiki pages.

* Special:SpecialPages - List of all special pages
* Special:BatchUpload Bulk image uploader
* Special:UncategorizedTemplates - Shows all the custom templates on this wiki

## Admin

These are special admin pages, and aren't available for public editing.

* MediaWiki:Common.css - Custom styles
* MediaWiki:Common.js - Custom JavaScript
