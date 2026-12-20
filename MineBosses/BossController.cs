using System;
using System.Collections.Generic;
using System.Linq;
using Microsoft.Xna.Framework;
using StardewModdingAPI;
using StardewModdingAPI.Events;
using StardewValley;
using StardewValley.Monsters;
using StardewValley.Projectiles;

namespace MineBosses;

/// <summary>Host-only boss AI (D15): runs each boss's move set, writes position and animation state, fires projectiles,
/// sends telegraphed AoE strikes and summons. Vanilla AI stays suppressed (T1 Q6); every screen draws the animation
/// from modData (BossView).</summary>
/// <remarks>Immunity uses synced net fields only, so it holds on every client: a hidden boss sets
/// <c>NPC.IsInvisible</c> (weapons, bombs and projectiles skip invisible NPCs, and it isn't drawn); a burrowed or guarding
/// boss stays visible with <c>missChance</c> 1 (every hit shows "Miss"). Contact damage (Farmer.checkDamage) ignores both,
/// so <c>DamageToFarmer</c> drops to 0 while hidden or burrowed.</remarks>
internal sealed class BossController
{
    public const string AnimKey = BandTable.ModId + "/Anim";

    private const int Tile = Game1.tileSize;
    /// <summary>Hitbox offset and size for a 48x48 sprite (T1 Q5: Character.GetBoundingBox).</summary>
    private const int BoxX = 8, BoxY = 16, BoxW = 144, BoxH = 32;

    private enum Guard { None, Burrowed, Hidden, Shielded }

    private sealed class Run
    {
        public Band Band = null!;
        public MoveTable Table = null!;
        public Monster Boss = null!;
        public GameLocation Arena = null!;
        public ArenaLayout Layout = null!;
        public IReflectedField<bool> FreezeMotion = null!;
        public readonly List<Monster> Summons = new();
        public readonly List<(Vector2 Center, float Radius, int DueTick)> Impacts = new();

        public int BaseDamage;
        public double BaseMiss;
        public Guard Guard;

        public BossMove? Move;
        public BossMove? LastMove;
        public int SinceSignature;
        public int MoveTick;
        public int Cooldown = 60;
        /// <summary>Committed destination or direction of the running move.</summary>
        public Vector2 Dest;
        /// <summary>Move-local tick of a phase change (burrow arrival, dive impact), or -1.</summary>
        public int Mark = -1;
        public int Tick;
        public bool Phase2;
        public int AnimSeq;
        public BossAnim Row = BossAnim.Idle;
        public bool Flip;
    }

    private readonly IModHelper Helper;
    private readonly IMonitor Monitor;
    private readonly Messenger Messenger;
    private readonly Dictionary<string, Run> Runs = new();

    public BossController(IModHelper helper, IMonitor monitor, Messenger messenger)
    {
        this.Helper = helper;
        this.Monitor = monitor;
        this.Messenger = messenger;
    }

    public void Start(Band band, Monster boss, GameLocation arena, ArenaLayout layout)
    {
        if (!Context.IsMainPlayer || BossRules.ForBand(band.Key) is not { } table)
            return;
        this.Stop(band);
        var run = new Run
        {
            Band = band,
            Table = table,
            Boss = boss,
            Arena = arena,
            Layout = layout,
            FreezeMotion = this.Helper.Reflection.GetField<bool>(boss, "freezeMotion"),
            BaseDamage = boss.DamageToFarmer,
            BaseMiss = boss.missChance.Value,
            // A signature boss opens with it (Rockjaw starts by burrowing and erupting under a player).
            SinceSignature = table.SignatureEvery
        };
        this.Runs[band.Key] = run;
        this.WriteAnim(run, BossAnim.Idle, flip: false, restart: true);
    }

    /// <summary>Stops a band's AI, restores the boss's immunity fields and removes its living summons (kill or reset).</summary>
    public void Stop(Band band)
    {
        if (!this.Runs.Remove(band.Key, out Run? run))
            return;
        SetGuard(run, Guard.None);
        foreach (Monster m in run.Summons)
            run.Arena.characters.Remove(m);
    }

    public void Clear()
    {
        foreach (Run run in this.Runs.Values)
            SetGuard(run, Guard.None);
        this.Runs.Clear();
    }

    public void OnUpdateTicked(object? sender, UpdateTickedEventArgs e)
    {
        if (!Context.IsMainPlayer || !Context.IsWorldReady)
            return;
        foreach (Run run in this.Runs.Values.ToList())
        {
            // FightHost owns death and despawn detection; the AI just idles until it ends the run.
            if (run.Boss.Health <= 0 || !run.Arena.characters.Contains(run.Boss))
                continue;
            this.TickRun(run);
        }
    }

    // ---------- State machine ----------

    private void TickRun(Run run)
    {
        Monster boss = run.Boss;
        run.Tick++;
        boss.stunTime.Value = int.MaxValue / 2;
        run.FreezeMotion.SetValue(true);
        run.Summons.RemoveAll(m => m.Health <= 0 || !run.Arena.characters.Contains(m));
        this.FireDueImpacts(run);

        bool phase2 = BossRules.IsPhase2(boss.Health, boss.MaxHealth, run.Table.Phase2Threshold);
        if (phase2 && !run.Phase2)
            this.Monitor.Log($"The {run.Band.Key} boss entered phase 2.", LogLevel.Trace);
        run.Phase2 = phase2;

        Farmer? target = this.NearestTarget(run);
        if (target == null)
        {
            // Everyone left or died mid-move: come back up and wait.
            run.Move = null;
            run.Mark = -1;
            SetGuard(run, Guard.None);
            this.WriteAnim(run, BossAnim.Idle, run.Flip);
            return;
        }
        Vector2 targetCenter = target.GetBoundingBox().Center.ToVector2();

        if (run.Move == null)
        {
            this.WriteAnim(run, BossAnim.Idle, BossRules.FaceLeft(run.Flip, Center(boss).X, targetCenter.X));
            if (--run.Cooldown > 0)
                return;
            var ctx = new MoveContext(
                SummonFull: BossRules.SummonsAllowed(run.Summons.Count, run.Table.SummonPerCast) == 0,
                DistanceTiles: Vector2.Distance(Center(boss), targetCenter) / Tile,
                Phase2: run.Phase2,
                SinceSignature: run.SinceSignature);
            run.Move = BossRules.NextMove(run.Table, run.LastMove, Game1.random.NextDouble(), ctx);
            run.MoveTick = 0;
            run.Mark = -1;
            run.Dest = targetCenter;
            this.WriteAnim(run, BossRules.AnimFor(run.Move.Value), BossRules.FaceLeft(run.Flip, Center(boss).X, targetCenter.X), restart: true);
        }

        BossMove move = run.Move.Value;
        int t = run.MoveTick++;
        bool done = move switch
        {
            BossMove.Chase => this.Chase(run, targetCenter, t),
            BossMove.Charge => this.Charge(run, targetCenter, t),
            BossMove.Volley => this.Volley(run, targetCenter, t),
            BossMove.Ring => this.Ring(run, t),
            BossMove.Slam => this.Slam(run, t),
            BossMove.Summon => this.Summon(run, t),
            BossMove.Teleport => this.Teleport(run, t),
            BossMove.Swipe => this.Swipe(run, targetCenter, t),
            BossMove.Burrow => this.Burrow(run, targetCenter, t),
            BossMove.Quake => this.Quake(run, targetCenter, t),
            BossMove.Rain => this.Rain(run, t),
            BossMove.Nova => this.Nova(run, t),
            BossMove.Leap => this.Leap(run, targetCenter, t),
            BossMove.Guard => this.GuardMove(run, targetCenter, t),
            BossMove.Dive => this.Dive(run, target, t),
            BossMove.TargetSlam => this.TargetSlam(run, t),
            _ => true
        };
        if (done)
        {
            SetGuard(run, Guard.None);
            run.LastMove = move;
            run.SinceSignature = move == run.Table.Signature ? 0 : run.SinceSignature + 1;
            run.Move = null;
            run.Mark = -1;
            run.Cooldown = BossRules.CooldownMs(run.Phase2) * 60 / 1000;
        }
    }

    private int Speed(Run run) => run.Band.BossSpeed + (run.Phase2 ? run.Table.Phase2SpeedBonus : 0);
    private int Dmg(Run run, float mul) => Math.Max(1, (int)(run.BaseDamage * mul));
    /// <summary>Telegraph length in ticks: phase 2 lands sooner.</summary>
    private static int Warn(Run run, int phase1) => run.Phase2 ? phase1 * 3 / 4 : phase1;

    // ---------- Moves (each returns true when finished; t is the move-local tick) ----------

    /// <summary>Close in on the target; a kiting boss (the shaman) keeps 3-6 tiles away instead.</summary>
    private bool Chase(Run run, Vector2 target, int t)
    {
        Vector2 c = Center(run.Boss);
        float dist = Vector2.Distance(c, target);
        this.Face(run, target);
        if (run.Table.Kites)
        {
            if (dist < 3 * Tile)
                this.StepToward(run, c + (c - target), this.Speed(run));
            else if (dist > 6 * Tile)
                this.StepToward(run, target, this.Speed(run));
            return t >= 60;
        }
        this.StepToward(run, target, this.Speed(run));
        return t >= (run.Phase2 ? 90 : 120) || dist < 1.5f * Tile;
    }

    private const int ChargeWindup = 36;

    /// <summary>Wind-up, then a straight dash at where the target stood (contact damage). Ignarok's slag roll leaves
    /// small burning strikes along its path.</summary>
    private bool Charge(Run run, Vector2 target, int t)
    {
        if (t < ChargeWindup)
        {
            run.Dest = target; // keeps tracking during the wind-up, then commits
            this.Face(run, target);
            return false;
        }
        if (t == ChargeWindup)
        {
            run.Arena.playSound(run.Band.Key == "castle" ? "swordswipe" : "furnace");
            this.WriteAnim(run, BossAnim.Charge, run.Flip, restart: true);
        }
        int speed = 9 + (run.Phase2 ? 3 : 0);
        bool moved = this.StepToward(run, run.Dest, speed);
        if (run.Band.Key == "crimson" && (t - ChargeWindup) % 8 == 0)
            this.Strike(run, Center(run.Boss), 0.8f * Tile, Warn(run, 40), 0.5f, color: true);
        return !moved || t >= ChargeWindup + 45 || Vector2.Distance(Center(run.Boss), run.Dest) <= speed;
    }

    private bool Volley(Run run, Vector2 target, int t)
    {
        this.Face(run, target);
        if (t == 18 || (run.Phase2 && t == 40))
        {
            int count = run.Phase2 ? run.Table.VolleyCount.Phase2 : run.Table.VolleyCount.Phase1;
            Vector2 dir = target - Center(run.Boss);
            double baseAngle = Math.Atan2(dir.Y, dir.X);
            for (int i = 0; i < count; i++)
                this.Shoot(run, baseAngle + (i - (count - 1) / 2.0) * 0.26);
        }
        return t >= 55;
    }

    private bool Ring(Run run, int t)
    {
        if (t == 24)
            this.Burst(run, run.Phase2 ? 12 : 8);
        return t >= 50;
    }

    /// <summary>Ground pound: a wide strike on the boss, slow to land. Step out, then punish the recovery.</summary>
    private bool Slam(Run run, int t)
    {
        int warn = Warn(run, 60);
        if (t == 6)
            this.Strike(run, Center(run.Boss), (run.Phase2 ? 3.5f : 3f) * Tile, warn, 1.5f);
        return t >= warn + 24;
    }

    /// <summary>Fast, small strike around the boss that punishes hugging it; applies the boss's debuff.</summary>
    private bool Nova(Run run, int t)
    {
        if (t == 4)
        {
            run.Arena.playSound(run.Band.Key == "frost" ? "coldSpell" : "fireball");
            this.Strike(run, Center(run.Boss), 2.5f * Tile, Warn(run, 32), 1f, run.Table.Debuff);
        }
        return t >= 50;
    }

    /// <summary>A strike under every player (magma slam, glacial spikes).</summary>
    private bool TargetSlam(Run run, int t)
    {
        if (t == 6)
        {
            float radius = 2 * Tile + (run.Phase2 ? Tile / 2 : 0);
            foreach (Farmer f in this.Targets(run))
                this.Strike(run, f.GetBoundingBox().Center.ToVector2(), radius, Warn(run, 60), 1.5f, run.Table.Debuff, color: true);
        }
        return t >= 30;
    }

    /// <summary>Melee: a short-telegraph strike in front of the boss, re-aimed for each hit of a combo; the boss steps in between hits.</summary>
    private bool Swipe(Run run, Vector2 target, int t)
    {
        const int gap = 30;
        int hits = run.Table.SwipeHits;
        int hit = t / gap, local = t % gap;
        if (hit >= hits)
            return t >= hits * gap + 10;
        if (local == 0)
        {
            this.Face(run, target);
            this.WriteAnim(run, hit switch { 0 => BossAnim.Swipe, 1 => BossAnim.Swipe2, _ => BossAnim.Swipe3 }, run.Flip, restart: true);
            Vector2 c = Center(run.Boss);
            Vector2 dir = target - c;
            dir = dir.LengthSquared() < 1 ? new Vector2(run.Flip ? -1 : 1, 0) : Vector2.Normalize(dir);
            run.Dest = dir;
            this.Strike(run, c + dir * 1.5f * Tile, 1.5f * Tile, Warn(run, 20), hit == hits - 1 && hits > 1 ? 1.25f : 1f);
            run.Arena.playSound(run.Band.Key == "castle" ? "swordswipe" : "clubswipe");
        }
        else if (hits > 1 && local < 10)
            this.StepToward(run, Center(run.Boss) + run.Dest * Tile, 4); // the cleave walks forward
        return false;
    }

    /// <summary>Rockjaw's signature. Sink (special row) and become immune, tunnel as a mound under the target, then a
    /// telegraphed eruption; it comes up (emerge row) and is open to hits again. Phase 2 sprays rocks on eruption.</summary>
    private bool Burrow(Run run, Vector2 target, int t)
    {
        const int sink = 36;
        int warn = Warn(run, 48);
        if (t == 12)
        {
            SetGuard(run, Guard.Burrowed);
            run.Arena.playSound("hoeHit");
        }
        if (t < sink)
            return false;
        if (run.Mark < 0)
        {
            // Tunnelling: the mound (last special frame, held) follows the target.
            this.StepToward(run, target, 4 + (run.Phase2 ? 2 : 0));
            if (t % 10 == 0)
                this.Dust(run, Color.SandyBrown);
            if (t >= sink + 150 || Vector2.Distance(Center(run.Boss), target) < Tile / 2f)
            {
                run.Mark = t;
                this.Strike(run, Center(run.Boss), 2 * Tile, warn, 1.5f);
            }
            return false;
        }
        int since = t - run.Mark;
        if (since == warn - 18)
            this.WriteAnim(run, BossAnim.Emerge, run.Flip, restart: true);
        if (since == warn)
        {
            SetGuard(run, Guard.None);
            if (run.Phase2)
                this.Burst(run, 6);
        }
        return since >= warn + 30;
    }

    /// <summary>Fissure: strikes roll from the boss toward the target, one after another; phase 2 adds two side lines.</summary>
    private bool Quake(Run run, Vector2 target, int t)
    {
        if (t == 14)
        {
            run.Arena.playSound("boulderBreak");
            Vector2 c = Center(run.Boss);
            Vector2 aim = target - c;
            double angle = Math.Atan2(aim.Y, aim.X);
            var lines = run.Phase2 ? new[] { angle, angle - 0.45, angle + 0.45 } : new[] { angle };
            foreach (double a in lines)
            {
                var dir = new Vector2((float)Math.Cos(a), (float)Math.Sin(a));
                for (int i = 0; i < 8; i++)
                {
                    Vector2 at = c + dir * (1.5f + i) * Tile;
                    if (!this.IsFloor(run, at))
                        break;
                    this.Strike(run, at, 0.9f * Tile, Warn(run, 36) + i * 6, 1f);
                }
            }
        }
        return t >= 50;
    }

    /// <summary>Strikes fall around every player: one on them, the rest scattered nearby, landing in sequence.</summary>
    private bool Rain(Run run, int t)
    {
        if (t == 12)
        {
            run.Arena.playSound(run.Band.Key == "lava" ? "fireball" : "boulderBreak");
            int count = run.Phase2 ? 5 : 3;
            foreach (Farmer f in this.Targets(run))
            {
                Vector2 p = f.GetBoundingBox().Center.ToVector2();
                for (int k = 0; k < count; k++)
                {
                    Vector2 at = k == 0 ? p : p + new Vector2(Game1.random.Next(-150, 151) / 60f, Game1.random.Next(-150, 151) / 60f) * Tile;
                    if (this.IsFloor(run, at))
                        this.Strike(run, at, Tile, Warn(run, 54) + k * 8, 1f, color: run.Band.Key == "lava");
                }
            }
        }
        return t >= 45;
    }

    /// <summary>Belly flop: crouch, commit to the target's spot, slide there harmlessly while the landing zone shows,
    /// then land in it (strike row restarts on landing).</summary>
    private bool Leap(Run run, Vector2 target, int t)
    {
        const int crouch = 20;
        int warn = Warn(run, 40);
        if (t < crouch)
        {
            this.Face(run, target);
            return false;
        }
        if (t == crouch)
        {
            run.Dest = target;
            run.Boss.DamageToFarmer = 0; // in the air
            this.Strike(run, target, 2 * Tile, warn, 1.5f, run.Table.Debuff);
            run.Arena.playSound("slime");
        }
        int flight = t - crouch;
        if (flight < warn - 4)
        {
            float remaining = Vector2.Distance(Center(run.Boss), run.Dest);
            this.StepToward(run, run.Dest, Math.Max(2, remaining / Math.Max(1, warn - 4 - flight)));
            return false;
        }
        if (flight == warn - 4)
        {
            run.Boss.DamageToFarmer = run.BaseDamage;
            this.WriteAnim(run, BossAnim.Land, run.Flip, restart: true);
        }
        if (flight == warn && run.Phase2)
            this.Burst(run, 8);
        return flight >= warn + 24;
    }

    /// <summary>Shield wall: every hit misses while the shield is up; as it drops, a riposte strikes all around.</summary>
    private bool GuardMove(Run run, Vector2 target, int t)
    {
        int hold = run.Phase2 ? 90 : 120;
        int warn = Warn(run, 30);
        this.Face(run, target);
        if (t == 6)
        {
            SetGuard(run, Guard.Shielded);
            run.Arena.playSound("parry");
        }
        if (t == hold - warn)
            this.Strike(run, Center(run.Boss), 2.25f * Tile, warn, 1.25f);
        if (t == hold)
        {
            SetGuard(run, Guard.None);
            this.WriteAnim(run, BossAnim.Riposte, run.Flip, restart: true);
            run.Arena.playSound("swordswipe");
        }
        return t >= hold + 30;
    }

    /// <summary>Vanish into the dark or the slag (hide row, invisible and immune), surface under a player in a
    /// telegraphed strike (emerge row). Ignarok sprays embers as it surfaces.</summary>
    private bool Dive(Run run, Farmer target, int t)
    {
        const int fade = 36;
        int warn = Warn(run, 54);
        if (t == fade - 6)
            SetGuard(run, Guard.Hidden);
        if (t < fade)
            return false;
        if (t == fade)
        {
            Vector2 at = target.GetBoundingBox().Center.ToVector2();
            if (this.SpriteSpotNear(run, at) is { } spot)
                run.Boss.Position = spot;
            this.Strike(run, Center(run.Boss), 2 * Tile, warn, 1.5f, color: run.Band.Key == "crimson");
            run.Arena.playSound(run.Band.Key == "crimson" ? "furnace" : "shadowpeep");
        }
        int since = t - fade;
        if (since == warn - 12)
        {
            SetGuard(run, Guard.None);
            this.WriteAnim(run, BossAnim.Emerge, run.Flip, restart: true);
        }
        if (since == warn && run.Band.Key == "crimson")
            this.Burst(run, run.Phase2 ? 10 : 6);
        return since >= warn + 30;
    }

    private bool Summon(Run run, int t)
    {
        if (t == 24)
        {
            int count = BossRules.SummonsAllowed(run.Summons.Count, run.Table.SummonPerCast);
            for (int i = 0; i < count; i++)
            {
                Vector2? spot = this.RandomClearSpot(run, nearBoss: true);
                Monster? m = spot != null ? CreateSummon(run.Table.SummonMonster, spot.Value) : null;
                if (m == null)
                    continue;
                m.objectsToDrop.Clear(); // no loot farming from summons
                run.Arena.characters.Add(m);
                run.Summons.Add(m);
                Game1.Multiplayer.broadcastSprites(run.Arena, new TemporaryAnimatedSprite(5, m.Position, Color.MediumPurple));
            }
        }
        return t >= 50;
    }

    /// <summary>Shadow blink: fade out (special row) and turn invisible, reappear across the arena (emerge row) and
    /// burst fireballs in every direction.</summary>
    private bool Teleport(Run run, int t)
    {
        if (t == 24)
            SetGuard(run, Guard.Hidden);
        if (t == 40)
        {
            if (this.RandomClearSpot(run, nearBoss: false) is { } spot)
            {
                Game1.Multiplayer.broadcastSprites(run.Arena,
                    new TemporaryAnimatedSprite(5, Center(run.Boss) - new Vector2(32), Color.MediumPurple),
                    new TemporaryAnimatedSprite(5, spot + new Vector2(BoxX + BoxW / 2 - 32, BoxY + BoxH / 2 - 32), Color.MediumPurple));
                run.Boss.Position = spot;
            }
            run.Arena.playSound("wand");
            this.WriteAnim(run, BossAnim.Emerge, run.Flip, restart: true);
        }
        if (t == 50)
            SetGuard(run, Guard.None);
        if (t == 62)
            this.Burst(run, run.Phase2 ? 12 : 8);
        return t >= 80;
    }

    // ---------- Helpers ----------

    private static Vector2 Center(Monster boss) => boss.GetBoundingBox().Center.ToVector2();

    private IEnumerable<Farmer> Targets(Run run)
        => Game1.getOnlineFarmers().Where(f => f.currentLocation?.NameOrUniqueName == run.Arena.NameOrUniqueName && f.health > 0);

    private Farmer? NearestTarget(Run run)
    {
        Vector2 c = Center(run.Boss);
        return this.Targets(run).OrderBy(f => Vector2.DistanceSquared(f.GetBoundingBox().Center.ToVector2(), c)).FirstOrDefault();
    }

    private void Face(Run run, Vector2 target)
    {
        bool flip = BossRules.FaceLeft(run.Flip, Center(run.Boss).X, target.X);
        if (flip != run.Flip)
            this.WriteAnim(run, run.Row, flip);
    }

    /// <summary>Immunity through synced fields (see the class remarks).</summary>
    /// <remarks>Always rewrites all three fields (a net field only syncs on change), so Guard.None also undoes a
    /// move's own tweak such as the belly flop's harmless flight.</remarks>
    private static void SetGuard(Run run, Guard guard)
    {
        run.Guard = guard;
        Monster boss = run.Boss;
        bool invisible = guard == Guard.Hidden;
        double miss = guard is Guard.Burrowed or Guard.Shielded ? 1.0 : run.BaseMiss;
        int damage = guard is Guard.Burrowed or Guard.Hidden ? 0 : run.BaseDamage;
        if (boss.IsInvisible != invisible)
            boss.IsInvisible = invisible;
        if (boss.missChance.Value != miss)
            boss.missChance.Value = miss;
        if (boss.DamageToFarmer != damage)
            boss.DamageToFarmer = damage;
    }

    /// <summary>Telegraphed AoE (D12): an AoeStrike through the Broadcast helper; each screen damages its own player.
    /// <paramref name="color"/> picks the fiery burst colour on impact.</summary>
    private void Strike(Run run, Vector2 center, float radius, int delay, float damageMul, string? debuff = null, bool color = false)
    {
        this.Messenger.Broadcast(new MineBossMessage
        {
            Type = MessageType.AoeStrike,
            Band = run.Band.Key,
            FightId = run.Boss.modData.TryGetValue(BandTable.ModId + "/FightId", out string? id) ? id : "",
            CenterX = center.X,
            CenterY = center.Y,
            Radius = radius,
            Damage = this.Dmg(run, damageMul),
            DelayTicks = delay,
            Debuff = debuff ?? ""
        });
        run.Impacts.Add((center, radius, run.Tick + delay));
    }

    /// <summary>Projectiles in every direction from the boss.</summary>
    private void Burst(Run run, int count)
    {
        double offset = Game1.random.NextDouble() * Math.PI;
        for (int i = 0; i < count; i++)
            this.Shoot(run, offset + i * Math.PI * 2 / count);
    }

    private void Dust(Run run, Color color)
        => Game1.Multiplayer.broadcastSprites(run.Arena, new TemporaryAnimatedSprite(5, Center(run.Boss) - new Vector2(32, 16), color) { scale = 0.75f });

    /// <summary>Moves the hitbox centre toward <paramref name="dest"/>, sliding along walls. Returns whether it moved.</summary>
    private bool StepToward(Run run, Vector2 dest, float speed)
    {
        Vector2 delta = dest - Center(run.Boss);
        if (delta.LengthSquared() < 1)
            return false;
        if (delta.Length() > speed)
            delta = Vector2.Normalize(delta) * speed;
        Vector2 pos = run.Boss.Position;
        foreach (Vector2 step in new[] { delta, new Vector2(delta.X, 0), new Vector2(0, delta.Y) })
        {
            if (step.LengthSquared() >= 0.01f && this.Fits(run, pos + step))
            {
                run.Boss.Position = pos + step;
                return true;
            }
        }
        return false;
    }

    /// <summary>Whether the hitbox at this sprite position is inside the map and touches no wall tile.</summary>
    private bool Fits(Run run, Vector2 position)
    {
        int left = (int)position.X + BoxX, top = (int)position.Y + BoxY;
        int x0 = left / Tile, x1 = (left + BoxW - 1) / Tile, y0 = top / Tile, y1 = (top + BoxH - 1) / Tile;
        if (left < 0 || top < 0 || x1 >= ArenaLayout.Width || y1 >= ArenaLayout.Height)
            return false;
        for (int x = x0; x <= x1; x++)
        {
            for (int y = y0; y <= y1; y++)
            {
                if (run.Layout.Cells[x, y] == '#')
                    return false;
            }
        }
        return true;
    }

    /// <summary>Whether a world pixel lies on a floor tile of the arena.</summary>
    private bool IsFloor(Run run, Vector2 at)
    {
        int x = (int)(at.X / Tile), y = (int)(at.Y / Tile);
        return at.X >= 0 && at.Y >= 0 && x < ArenaLayout.Width && y < ArenaLayout.Height && run.Layout.Cells[x, y] != '#';
    }

    /// <summary>The sprite position whose hitbox centre is nearest to <paramref name="center"/> and fits (dive target).</summary>
    private Vector2? SpriteSpotNear(Run run, Vector2 center)
    {
        Vector2 offset = new(BoxX + BoxW / 2, BoxY + BoxH / 2);
        for (int ring = 0; ring <= 3; ring++)
        {
            for (int dx = -ring; dx <= ring; dx++)
            {
                for (int dy = -ring; dy <= ring; dy++)
                {
                    if (Math.Max(Math.Abs(dx), Math.Abs(dy)) != ring)
                        continue;
                    Vector2 sprite = center + new Vector2(dx, dy) * Tile / 2f - offset;
                    if (this.Fits(run, sprite))
                        return sprite;
                }
            }
        }
        return null;
    }

    /// <summary>A sprite position whose hitbox fits on floor tiles: near the boss for summons, at least 3 tiles from
    /// every player for a teleport.</summary>
    private Vector2? RandomClearSpot(Run run, bool nearBoss)
    {
        Vector2 bossCenter = Center(run.Boss);
        List<Vector2> players = this.Targets(run).Select(f => f.GetBoundingBox().Center.ToVector2()).ToList();
        for (int attempt = 0; attempt < 40; attempt++)
        {
            Vector2 center = nearBoss
                ? bossCenter + new Vector2(Game1.random.Next(-3, 4) * Tile, Game1.random.Next(-2, 3) * Tile)
                : new Vector2(Game1.random.Next(2, ArenaLayout.Width - 2) * Tile + Tile / 2, Game1.random.Next(2, ArenaLayout.Height - 2) * Tile + Tile / 2);
            Vector2 sprite = center - new Vector2(BoxX + BoxW / 2, BoxY + BoxH / 2);
            if (!this.Fits(run, sprite))
                continue;
            if (nearBoss)
                return center - new Vector2(Tile / 2); // summons are 1-tile monsters: their own top-left
            if (players.All(p => Vector2.Distance(p, center) >= 3 * Tile) && Vector2.Distance(center, bossCenter) >= 3 * Tile)
                return sprite;
        }
        return null;
    }

    /// <summary>Host-side BasicProjectile from the boss (T1 Q8: synced, each client damages only its own player).
    /// Boulders are slower and hit harder.</summary>
    private void Shoot(Run run, double angle)
    {
        bool boulder = run.Table.Projectile == "Boulder";
        float speed = boulder ? 5f : 7f;
        var velocity = new Vector2((float)Math.Cos(angle), (float)Math.Sin(angle)) * speed;
        var (spriteIndex, itemId, tail) = ProjectileLook(run.Table.Projectile);
        Vector2 start = Center(run.Boss) - new Vector2(32);
        var p = new BasicProjectile(this.Dmg(run, boulder ? 1.25f : 0.75f), spriteIndex, 0, tail, boulder ? 0.1f : 0.2f, velocity.X, velocity.Y, start,
            collisionSound: "hitEnemy", bounceSound: null, firingSound: null, explode: false, damagesMonsters: false,
            location: run.Arena, firer: run.Boss, collisionBehavior: null, shotItemId: itemId);
        run.Arena.projectiles.Add(p);
    }

    /// <summary>Projectile looks (projectile sheet indices, or an item sprite when itemId is set). Visual only.</summary>
    private static (int SpriteIndex, string? ItemId, int Tail) ProjectileLook(string? kind) => kind switch
    {
        "Bone" => (4, null, 0),
        "Fireball" => (10, null, 3),
        "Ember" => (10, null, 1),
        "IceShard" => (0, "(O)84", 0), // Frozen Tear
        "Boulder" => (0, "(O)390", 0), // Stone, slower and harder-hitting
        _ => (0, "(O)390", 0) // Rock: Stone
    };

    private static Monster? CreateSummon(string? kind, Vector2 position) => kind switch
    {
        "RockCrab" => new RockCrab(position),
        "Bat" => new Bat(position, 35), // floors 31-39: regular bat
        "FrostJelly" => new GreenSlime(position, 50), // floors 40-79 colour: frost jelly
        "Skeleton" => new Skeleton(position, false),
        "ShadowBrute" => new ShadowBrute(position),
        "MagmaSprite" => new Bat(position, -555), // the volcano's magma sprite
        _ => null
    };

    /// <summary>At each AoE impact the host broadcasts the burst sprites once (damage is per screen, BossView).</summary>
    private void FireDueImpacts(Run run)
    {
        for (int i = run.Impacts.Count - 1; i >= 0; i--)
        {
            var (center, radius, due) = run.Impacts[i];
            if (run.Tick < due)
                continue;
            run.Impacts.RemoveAt(i);
            Color color = run.Band.Key switch
            {
                "crimson" or "lava" => Color.OrangeRed,
                "frost" => Color.LightCyan,
                "brown" => Color.SandyBrown,
                _ => Color.SlateBlue
            };
            var sprites = new List<TemporaryAnimatedSprite> { new(5, center - new Vector2(32), color) };
            int ring = radius >= 1.5f * Tile ? 8 : 0; // small strikes (quake, rain, trail) get one puff
            for (int k = 0; k < ring; k++)
            {
                double a = k * Math.PI / 4;
                Vector2 at = center + new Vector2((float)Math.Cos(a), (float)Math.Sin(a)) * radius * 0.7f - new Vector2(32);
                sprites.Add(new TemporaryAnimatedSprite(5, at, color));
            }
            Game1.Multiplayer.broadcastSprites(run.Arena, sprites.ToArray());
        }
    }

    /// <summary>Writes "row|seq|flip" to modData only when it changes; a new seq restarts the row on every screen.</summary>
    private void WriteAnim(Run run, BossAnim row, bool flip, bool restart = false)
    {
        if (row != run.Row || restart)
            run.AnimSeq++;
        run.Row = row;
        run.Flip = flip;
        run.Boss.FacingDirection = flip ? Game1.left : Game1.right;
        string value = BossRules.EncodeAnim(row, run.AnimSeq, flip);
        if (!run.Boss.modData.TryGetValue(AnimKey, out string? old) || old != value)
            run.Boss.modData[AnimKey] = value;
    }
}
