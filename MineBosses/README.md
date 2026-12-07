# Mine Bosses

Breaking rocks on mine floors 1-119 can reveal a fog gate. Step through it to fight the boss of that part of the mines, alone or with other players. Each player in the arena at the kill gets that boss's soul. Trade a soul at the new altar on floor 120 for one of the boss's two unique weapons.

## Requirements

- [SMAPI](https://smapi.io) 4.5.0 or later
- Stardew Valley 1.6 (built and checked against 1.6.15)
- Optional: [Generic Mod Config Menu](https://www.nexusmods.com/stardewvalley/mods/5098), to change settings in game
- Multiplayer: the host must have the mod, and every player should have it. Farmhands without the mod can't use the gates.

## Features

- **Fog gates.** Each stone broken on mine floors 1-119 has a 0.3% chance (configurable) to leave a fog gate on its tile. Pickaxes and bombs both count, whoever breaks the stone. A floor holds at most one gate, and a gate never replaces a ladder or shaft. Skull Cavern, the quarry mine and the volcano never roll gates. A gate can't be picked up or destroyed, and it disappears when the floor unloads, like everything else on a mine floor.
- **Confirm before entering.** Use a gate to get a prompt: "Step through" or "Not yet". If the band's fight is already running, the prompt offers to join it.
- **Six bosses, one per band of floors.** Each band has its own arena, boss, soul and two weapons (see the table below). Every boss enters phase 2 at 50% health: it waits 0.9 s between moves instead of 1.6 s, and its attacks get stronger.
- **No retreat.** Once you're in a running fight, every warp out is blocked: warp totems, the Return Scepter, obelisks, map edges and the arena exit. A HUD message says "The fog holds you here until the fight is over." Blocked totems are not used up. You leave a running fight only by killing the boss, dying, passing out, or the 2am pass-out.
- **Boss HUD.** Everyone in the fight sees the boss's name and health bar at the top of the screen. The bar turns orange-red in phase 2.
- **Dark arena for the Gloam Golem.** Gloam Hollow uses the same lighting as the dark caves on floors 31-39, so a Glow Ring, torches and other light sources help. The Golem gives off a faint violet glow, so you can still see it. The other five arenas have normal lighting.
- **Telegraphed area attacks.** Slam attacks show a red pulsing circle on the ground before they hit. Only players inside the circle at impact take damage.
- **Souls.** When the boss dies, every participant who is in the arena at that moment gets one soul of that boss. You can fight the same boss again on later days, and souls stack.
- **Soul altar on floor 120.** An altar on mine floor 120 opens a shop with all 12 boss weapons. Each weapon costs 1 soul of its boss and no gold, so one soul buys one of that boss's two weapons, your choice. The weapons can't be found in mine chests or monster drops, and you don't lose them when you die.
- **Exit.** No ladder spawns. After the kill, a HUD message says the exit is open, and the exit tile (the 'X' in the bottom wall of the arena) glows gold. It takes you back to the floor whose gate you used, next to where the gate stood. In co-op and split-screen the floor is as you left it; in solo play it is regenerated, as when you take an elevator. Combat XP for the kill goes to the player who lands the last hit (vanilla behavior). The boss has no item drops of its own; the soul is the reward.

## Bands, bosses and weapons

Boss stats are base values before the health and damage multipliers. Projectiles deal 3/4 of the boss's damage and slams deal 3/2.

| Band | Floors | Arena | Boss | Health | Damage | Speed | Resilience | Combat XP | Moves |
|---|---|---|---|---|---|---|---|---|---|
| brown | 1-30 | Burrow King's Den | Rockjaw the Burrow King | 1500 | 12 | 2 | 2 | 50 | chase, burrow charge, rock-spit volley |
| shadow | 31-39 | Gloam Hollow | The Gloam Golem | 2500 | 18 | 2 | 3 | 90 | chase, ground slam (centered on the boss), summons 2 bats |
| frost | 40-69 | Hoarfrost Grotto | Hoarfrost Matron | 3500 | 22 | 2 | 3 | 130 | chase, ice-shard ring, summons 2 frost jellies |
| castle | 70-79 | Frozen Keep | Sir Valdric, the Rimebound | 5000 | 28 | 3 | 4 | 180 | chase, lunge, bone throw |
| lava | 80-109 | Ascendant's Sanctum | Shadow Shaman Ascendant | 7000 | 35 | 3 | 5 | 240 | chase, fireball volley, short teleport, summons 1 shadow brute |
| crimson | 110-119 | Crimson Forge | Ignarok, the Slag Titan | 9000 | 45 | 3 | 6 | 300 | chase, magma slam (one under each player), ember volley; enrages in phase 2 |

- Phase 2: volleys fire 5 projectiles instead of 3, twice per volley; the ice-shard ring fires 12 shards instead of 8; slams land sooner (0.75 s instead of 1 s) and the magma slam grows; charges are faster. Walk speed rises by 1 (Ignarok: by 2).
- At most 4 summoned monsters are alive at once. Summoned monsters have their item drops cleared.

| Band | Soul | Weapon | Type | Damage | Speed | Knockback | Defense | Crit chance |
|---|---|---|---|---|---|---|---|---|
| brown | Burrow King's Soul | Rockjaw Cleaver | sword | 14-22 | 0 | 1 | 0 | 2% |
| brown | Burrow King's Soul | Burrower's Maul | club | 19-35 | -8 | 1.5 | 1 | 2% |
| shadow | Gloam Soul | Gloamshard Dagger | dagger | 14-20 | 0 | 0.5 | 0 | 6% |
| shadow | Gloam Soul | Golemheart Hammer | club | 33-54 | -8 | 1.5 | 1 | 2% |
| frost | Hoarfrost Soul | Rimefang Rapier | stabbing sword | 30-41 | 4 | 0.5 | 0 | 4% |
| frost | Hoarfrost Soul | Glacier Mallet | club | 47-73 | -8 | 1.5 | 1 | 2% |
| castle | Valdric's Soul | Knight's Rimeblade | sword | 44-58 | 0 | 1 | 0 | 2% |
| castle | Valdric's Soul | Castellan's Dirk | dagger | 26-34 | 0 | 0.5 | 0 | 6% |
| lava | Ascendant Soul | Umbral Hexblade | sword | 54-70 | 0 | 1 | 0 | 2% |
| lava | Ascendant Soul | Shaman's Fang | dagger | 32-42 | 0 | 0.5 | 0 | 6% |
| crimson | Ignarok's Soul | Crimson Greatsword | sword | 64-82 | 0 | 1 | 0 | 2% |
| crimson | Ignarok's Soul | Magmacore Hammer | club | 89-131 | -8 | 1.5 | 1 | 2% |

All weapons have precision 0 and a crit multiplier of 3.

## Multiplayer

- **Host authority.** Only the host rolls gates, starts and ends fights, spawns bosses and decides who gets a soul, using the host's config. The host must have the mod.
- **One shared arena per band.** Each band has at most one running fight. A second player who uses any gate of that band joins the running fight, including a gate rolled on another floor of the band. If two players start the same band at once, the second one joins.
- **Floors stay loaded.** In co-op and split-screen, the host keeps the floor each arena player came from loaded until they leave the arena, as well as each running fight's starting floor. The arena shows that floor's number at the top-left, in the vanilla style.
- **Late join.** While a fight runs, a gate on its starting floor is placed again (bound to the fight) when that floor is loaded without one, so players arriving later can still join.
- **A soul for each participant** in the arena at the kill, including the host, split-screen players and farmhands. Each player gets one soul per fight.
- **Leaving.** A player who dies or passes out leaves the fight alone; the others keep fighting. A player who disconnects is removed. A joiner who doesn't reach the arena within 30 s is dropped. When the last participant leaves, the fight resets: the boss despawns and every gate of that band is removed. When a boss dies, every gate of that band is removed too.
- **Day end.** At the end of the day, the host ends every fight and clears the arenas of monsters and projectiles, so no fight is saved.

## Settings

Change these in game with [Generic Mod Config Menu](https://www.nexusmods.com/stardewvalley/mods/5098) (optional), or edit `config.json`, which is created the first time you run the game with the mod. In multiplayer, only the host's values for gate chance and boss stats matter.

| Setting | `config.json` name | Default | Description |
|---|---|---|---|
| Gate chance | `GateSpawnChance` | `0.003` | Chance per broken stone on floors 1-119 to reveal a fog gate. `config.json` accepts 0 to 1; the menu offers 0% to 5%. |
| Boss health | `BossHealthMultiplier` | `1.0` | Multiplier on every boss's health. `config.json` accepts 0.1 to 10; the menu offers 0.1 to 5. |
| Boss damage | `BossDamageMultiplier` | `1.0` | Multiplier on every boss's damage. Same ranges as boss health. |
| Debug commands | `EnableDebugCommands` | `false` | Adds the `minebosses_*` console commands. Takes effect after restarting the game. |

## Console commands

Available only when `EnableDebugCommands` is `true`. All except `minebosses_selftest` need a loaded save as the host.

| Command | Description |
|---|---|
| `minebosses_gate` | Places a fog gate next to you on mine floors 1-119 (not on a floor that already has one). |
| `minebosses_fight <brown\|shadow\|frost\|castle\|lava\|crimson>` | Starts or joins that band's fight without a gate and warps you in. Exit floor: your current floor if it's in the band, otherwise the band's first floor. |
| `minebosses_kill` | Kills the running boss of the arena you're in, or every running boss if you're not in an arena. |
| `minebosses_selftest` | Runs the selftests of the pure rules (bands, gates, joins, participants, souls, exit lock) and logs PASS or FAIL per case. |

## Harmony patches

SMAPI has no warp event that can be cancelled, so the exit lock uses exactly three Harmony prefixes. They only block the local player while that player is locked into a running fight, and allow the warp otherwise.

| Target | Why |
|---|---|
| `Game1.warpFarmer(LocationRequest, int, int, int)` | Every warp ends here: map edges, obelisks, minecarts and others. |
| `StardewValley.Object.performUseAction(GameLocation)` | Warp totems. Cancelling here keeps the totem from being used up. |
| `StardewValley.Tools.Wand.DoFunction(GameLocation, int, int, int, Farmer)` | Return Scepter. Cancelling here avoids a fade-out with no warp. |

Allowed even while locked in: death, passing out, the 2am pass-out, the new-day transition, events and festivals, warps within the same location, and the mod's own join and exit warps. If the check itself fails, the mod logs an error and allows the warp.

## Removing the mod

Expected behavior (based on how Stardew Valley 1.6 handles unknown data; not tested for these exact cases):

- The arenas are skipped when the save loads, so anything you placed in an arena is lost.
- Souls and boss weapons become Error Items.
- Gates are never saved (mine floors aren't saved), so none are left behind.

## Art

- The weapon icons, the arena tiles, and each boss's idle and special-move animations are hand-drawn pixel art in the style of the generated art.
- The death animations of Rockjaw the Burrow King, the Hoarfrost Matron and the Shadow Shaman Ascendant are hand-drawn. The other boss animations are generated pixel art.

## Known gaps

- Solo play: the game unloads every mine floor when the last player leaves the mines, which includes warping into an arena. The exit regenerates your floor, and while a fight runs its gate is placed again near its old spot, but other changes to the floor (mined rocks, ladders) are lost.

- Bosses walk over decoration and hazard tiles. Hazard tiles are decorative and do no damage.
- Hazard pools have hard edges (no transition tiles), and the small decoration tiles are plain.
- Projectile looks (rocks, bones, fireballs, embers, ice shards) haven't been checked in game yet.

## Install

1. Install [SMAPI](https://smapi.io).
2. Unzip the mod into your `Mods` folder.
3. Launch the game through SMAPI.

## Build from source

From this folder, run `dotnet build`. Pathoschild.Stardew.ModBuildConfig finds the game, deploys the mod to `Mods/MineBosses`, and writes a release zip to `bin/`. From the repo root, `./build-release.sh` builds every mod in Release and collects the zips in `dist/`. The expected warning is `CS9057`.

## Manual test checklist

Setup: use an isolated mods folder and a throwaway save, so your own mods and saves aren't touched.

1. Set `<GameModsPath>$(GamePath)/Mods (dev)</GameModsPath>` (in the csproj or `~/stardewvalley.targets`), then `dotnet build`.
2. Copy ContentPatcher and ConsoleCommands into `Mods (dev)`.
3. Launch with `SMAPI_MODS_PATH="Mods (dev)"`, start a throwaway save, and set `EnableDebugCommands` to `true`.

Content:

- [ ] The SMAPI log shows Mine Bosses loaded with no errors.
- [ ] `debug item Jomeeze.MineBosses_Soul_brown` and the weapon IDs (`Jomeeze.MineBosses_Weapon_<band>_A` / `_B`) give items with their icons.
- [ ] The floor-120 altar opens a shop with 12 weapons priced in souls.

Solo:

- [ ] `minebosses_gate` places a gate. Using it shows the confirm prompt, then the arena.
- [ ] A warp totem, the Return Scepter and map edges don't leave the arena during the fight (HUD message; the totem isn't used up).
- [ ] `minebosses_kill` gives 1 soul, removes the gate and opens the exit, which returns you to the floor you came from.
- [ ] Passing out at 2am leaves the arena.
- [ ] `minebosses_fight shadow`: the arena is dark like floors 31-39, a Glow Ring or a placed torch lights it up around you, the Golem's eyes and glow stay visible, and the slam's red circle and the HP bar look normal. `minebosses_fight brown` (or any other band): normal lighting.
- [ ] `harmony_summary` lists only the three patches above.
- [ ] `minebosses_selftest` reports no failures.

Multiplayer (split-screen or LAN):

- [ ] P2 joins the running fight through the same gate.
- [ ] Late join: P1 enters the fight, everyone else leaves the starting floor so it unloads, then P2 goes down to that floor again. The gate is back and leads to the running fight.
- [ ] P2 can also join through a gate rolled on another floor of the same band.
- [ ] Both players in the arena at the kill get a soul (host screen and split-screen screen included).
- [ ] One player dying or passing out removes only that player.
- [ ] The last participant leaving resets the fight and removes the gates.
- [ ] No SMAPI errors on the host or the farmhand.

Bosses:

- [ ] `minebosses_fight <band>` for each band shows the boss cycling through its animation rows.
- [ ] The HP bar shows on every participant's screen, farmhand included.
- [ ] An AoE telegraph appears before the damage, and it hits the host player and split-screen players too.
- [ ] The death animation plays after the kill.
- [ ] Projectile looks, sounds, and contact damage look right.

Removal:

- [ ] After removing the mod, the save loads, with the behavior described in "Removing the mod".
