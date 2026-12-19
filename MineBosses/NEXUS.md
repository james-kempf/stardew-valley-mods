# Mine Bosses: Nexus Mods page text

## Short description

218 characters (limit 255).

```text
Breaking rocks in the mines can reveal a fog gate. Step through to fight one of six bosses, alone or in co-op. Every player in the arena at the kill gets a soul to trade for a unique weapon at a new altar on floor 120.
```

## Full description

```bbcode
[size=5][b]Mine Bosses[/b][/size]

Breaking rocks on mine floors 1-119 can reveal a [b]fog gate[/b]. Step through it to fight the boss of that part of the mines, alone or with friends. Defeat it to earn its [b]soul[/b], then trade the soul at a new altar on [b]floor 120[/b] for one of that boss's two unique weapons.

[size=4][b]Features[/b][/size]
[list]
[*][b]Fog gates.[/b] Every stone you break on floors 1-119 (pickaxe or bomb) has a 0.3% chance to leave a fog gate. At most one gate per floor. Skull Cavern, the quarry mine and the volcano never roll gates.
[*][b]Six bosses[/b], one for each area of the mines, each with its own arena, soul, two weapons and a move set of melee, ranged, area and summon attacks. Every boss enters phase 2 at half health: it attacks faster and its telegraphs land sooner.
[*][b]No retreat.[/b] Once the fight starts, warp totems, the Return Scepter, obelisks, map edges and the arena exit don't work (totems aren't used up). You leave a running fight only by winning, dying, passing out, or the 2am pass-out.
[*][b]Boss health bar[/b] for everyone in the fight, and [b]telegraphed attacks[/b]: a red circle on the ground shows where each melee or area attack will land.
[*][b]Immune phases.[/b] A boss that is underground, vanished or behind its shield can't be hurt. It has to come back up to attack, and that's your opening.
[*][b]Souls for everyone.[/b] Each player in the arena when the boss dies gets one soul. Bosses can be fought again on later days, and souls stack.
[*][b]Soul altar on floor 120.[/b] It sells all 12 boss weapons. Each costs 1 soul of its boss and no gold, so one soul buys one of that boss's two weapons, your choice. The weapons don't appear in mine chests or monster drops, and you don't lose them when you die.
[*][b]Exit.[/b] No ladder spawns. After the kill, the exit tile in the bottom wall of the arena glows gold and takes you back to the floor whose gate you used.
[/list]

[size=4][b]Bosses[/b][/size]
[list]
[*][b]Floors 1-30: Rockjaw the Burrow King.[/b] Lives underground: burrows (immune), tunnels under you and erupts, then fights on the surface with claw snaps, rock spit and cave-ins until it burrows again. Calls rock crabs in phase 2. Weapons: Rockjaw Cleaver (sword), Burrower's Maul (club).
[*][b]Floors 31-39: The Gloam Golem.[/b] Ground pound up close, boulder toss and rolling fissures from afar, steps through the dark to erupt under you, summons bats. Its arena is as dark as the floors 31-39 caves: bring a Glow Ring or torches. The Golem's faint violet glow keeps it visible. Weapons: Gloamshard Dagger, Golemheart Hammer (club).
[*][b]Floors 40-69: Hoarfrost Matron.[/b] Chilling frost nova, belly flop, glacial spikes under every player, ice-shard ring, summons frost jellies. Weapons: Rimefang Rapier (stabbing sword), Glacier Mallet (club).
[*][b]Floors 70-79: Sir Valdric, the Rimebound.[/b] Three-hit cleave, lunge, bone throw, a shield wall that ends in a riposte; raises skeletons in phase 2. Weapons: Knight's Rimeblade (sword), Castellan's Dirk (dagger).
[*][b]Floors 80-109: Shadow Shaman Ascendant.[/b] Keeps its distance: fireball volleys, hellfire rain, flame nova when you close in, a shadow blink that ends in a fireball burst, summons a shadow brute. Weapons: Umbral Hexblade (sword), Shaman's Fang (dagger).
[*][b]Floors 110-119: Ignarok, the Slag Titan.[/b] Magma slam under every player, ember volley, molten fist, a slag roll that leaves burning ground, a slag dive that erupts under you; calls magma sprites and enrages in phase 2. Weapons: Crimson Greatsword (sword), Magmacore Hammer (club).
[/list]
Weapon damage ranges from 14-22 (Rockjaw Cleaver) up to 89-131 (Magmacore Hammer). The full stat tables are in the README.

[size=4][b]Multiplayer[/b][/size]
[list]
[*]The host must have the mod, and every player should have it. Farmhands without the mod can't use the gates.
[*]The host rolls gates and runs the fights, using the host's settings.
[*]Each area has one shared arena. Any gate of that area leads to its running fight, so other players can join late.
[*]A player who dies or passes out leaves the fight alone. If everyone leaves, the fight resets and the area's gates disappear.
[*]Works with split-screen co-op.
[/list]

[size=4][b]Settings[/b][/size]
Change these with [url=https://www.nexusmods.com/stardewvalley/mods/5098]Generic Mod Config Menu[/url] (optional) or in config.json:
[list]
[*][b]Gate chance[/b] (default 0.3% per broken stone)
[*][b]Boss health[/b] multiplier (default 1.0)
[*][b]Boss damage[/b] multiplier (default 1.0)
[*][b]Debug commands[/b] (default off)
[/list]

[size=4][b]Requirements[/b][/size]
[list]
[*][url=https://smapi.io]SMAPI[/url] 4.5.0 or later
[*]Stardew Valley 1.6
[*]Optional: [url=https://www.nexusmods.com/stardewvalley/mods/5098]Generic Mod Config Menu[/url]
[/list]

[size=4][b]Installation[/b][/size]
[list=1]
[*]Install [url=https://smapi.io]SMAPI[/url].
[*]Unzip the mod into your Mods folder.
[*]Launch the game through SMAPI.
[/list]

[size=4][b]Compatibility[/b][/size]
[list]
[*]Uses three Harmony patches to block warps during a fight: Game1.warpFarmer, Object.performUseAction (warp totems) and Wand.DoFunction (Return Scepter).
[*]Removing the mod: the arenas are expected to be skipped when the save loads (anything placed in them is lost), and souls and boss weapons are expected to become Error Items.
[/list]

[size=4][b]Known issues[/b][/size]
[list]
[*]Bosses can walk over decoration and hazard tiles. Hazard tiles are decorative and do no damage.
[*]Projectile visuals haven't been checked in game yet.
[/list]

[size=4][b]Art[/b][/size]
Weapon icons and arena tiles are hand-drawn pixel art in the style of the generated art. The boss animations are AI-generated images, cut out and reduced to 48x48 pixel-art frames by a local script.

[size=4][b]Credits[/b][/size]
Made by Jomeeze.
Cover text uses the 'Stardew Valley' font by RRDome (https://fontstruct.com/fontstructions/show/1254619).
```
