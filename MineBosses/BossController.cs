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
internal sealed class BossController
{
    public const string AnimKey = BandTable.ModId + "/Anim";

    private const int Tile = Game1.tileSize;
    /// <summary>Hitbox offset and size for a 48x48 sprite (T1 Q5: Character.GetBoundingBox).</summary>
    private const int BoxX = 8, BoxY = 16, BoxW = 144, BoxH = 32;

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

        public BossMove? Move;
        public BossMove? LastMove;
        public int MoveTick;
        public int Cooldown = 60;
        public Vector2 Dest;
        public int Tick;
        public bool Phase2;
        public int AnimSeq;
        public AnimRow Row = AnimRow.Idle;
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
            FreezeMotion = this.Helper.Reflection.GetField<bool>(boss, "freezeMotion")
        };
        this.Runs[band.Key] = run;
        this.WriteAnim(run, AnimRow.Idle, flip: false, restart: true);
    }

    /// <summary>Stops a band's AI and removes its living summons (kill or reset).</summary>
    public void Stop(Band band)
    {
        if (!this.Runs.Remove(band.Key, out Run? run))
            return;
        foreach (Monster m in run.Summons)
            run.Arena.characters.Remove(m);
    }

    public void Clear() => this.Runs.Clear();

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
            run.Move = null;
            this.WriteAnim(run, AnimRow.Idle, run.Flip);
            return;
        }
        Vector2 targetCenter = target.GetBoundingBox().Center.ToVector2();

        if (run.Move == null)
        {
            this.WriteAnim(run, AnimRow.Idle, Center(boss).X > targetCenter.X);
            if (--run.Cooldown > 0)
                return;
            bool summonFull = BossRules.SummonsAllowed(run.Summons.Count, run.Table.SummonPerCast) == 0;
            run.Move = BossRules.NextMove(run.Table, run.LastMove, Game1.random.NextDouble(), summonFull);
            run.MoveTick = 0;
            run.Dest = targetCenter;
        }

        BossMove move = run.Move.Value;
        int t = run.MoveTick++;
        bool flip = move == BossMove.Charge && t > ChargeWindup ? run.Dest.X < Center(boss).X : targetCenter.X < Center(boss).X;
        this.WriteAnim(run, BossRules.RowFor(move), flip, restart: t == 0);

        bool done = move switch
        {
            BossMove.Chase => this.Chase(run, targetCenter, t),
            BossMove.Charge => this.Charge(run, targetCenter, t),
            BossMove.Volley => this.Volley(run, targetCenter, t),
            BossMove.Ring => this.Ring(run, t),
            BossMove.Slam => this.Slam(run, t),
            BossMove.Summon => this.Summon(run, t),
            BossMove.Teleport => this.Teleport(run, t),
            _ => true
        };
        if (done)
        {
            run.LastMove = move;
            run.Move = null;
            run.Cooldown = BossRules.CooldownMs(run.Phase2) * 60 / 1000;
        }
    }

    private int Speed(Run run) => run.Band.BossSpeed + (run.Phase2 ? run.Table.Phase2SpeedBonus : 0);

    private bool Chase(Run run, Vector2 target, int t)
    {
        this.StepToward(run, target, this.Speed(run));
        return t >= (run.Phase2 ? 90 : 120) || Vector2.Distance(Center(run.Boss), target) < Tile;
    }

    private const int ChargeWindup = 36;

    /// <summary>Wind-up on the attack row, then a straight dash at where the target stood (burrow charge, lunge).</summary>
    private bool Charge(Run run, Vector2 target, int t)
    {
        if (t < ChargeWindup)
        {
            run.Dest = target; // keeps tracking during the wind-up, then commits
            return false;
        }
        if (t == ChargeWindup)
            run.Arena.playSound(run.Band.Key == "brown" ? "hammer" : "swordswipe");
        int speed = 9 + (run.Phase2 ? 3 : 0);
        bool moved = this.StepToward(run, run.Dest, speed);
        return !moved || t >= ChargeWindup + 45 || Vector2.Distance(Center(run.Boss), run.Dest) <= speed;
    }

    private bool Volley(Run run, Vector2 target, int t)
    {
        if (t == 18 || (run.Phase2 && t == 40))
        {
            int count = run.Phase2 ? 5 : 3;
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
        {
            int count = run.Phase2 ? 12 : 8;
            double offset = Game1.random.NextDouble() * Math.PI;
            for (int i = 0; i < count; i++)
                this.Shoot(run, offset + i * Math.PI * 2 / count);
        }
        return t >= 50;
    }

    /// <summary>Telegraphed AoE (D12): one AoeStrike per centre through the Broadcast helper. Ground slam centres on the
    /// boss; magma slam on every target in the arena.</summary>
    private bool Slam(Run run, int t)
    {
        if (t == 6)
        {
            int delay = run.Phase2 ? 45 : 60;
            float radius = run.Table.SlamAtBoss ? 3 * Tile : 2 * Tile + (run.Phase2 ? Tile / 2 : 0);
            IEnumerable<Vector2> centers = run.Table.SlamAtBoss
                ? new[] { Center(run.Boss) }
                : this.Targets(run).Select(f => f.GetBoundingBox().Center.ToVector2()).ToList();
            foreach (Vector2 c in centers)
            {
                this.Messenger.Broadcast(new MineBossMessage
                {
                    Type = MessageType.AoeStrike,
                    Band = run.Band.Key,
                    FightId = run.Boss.modData.TryGetValue(BandTable.ModId + "/FightId", out string? id) ? id : "",
                    CenterX = c.X,
                    CenterY = c.Y,
                    Radius = radius,
                    Damage = Math.Max(1, run.Boss.DamageToFarmer * 3 / 2),
                    DelayTicks = delay
                });
                run.Impacts.Add((c, radius, run.Tick + delay));
            }
        }
        return t >= 30;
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

    private bool Teleport(Run run, int t)
    {
        if (t == 20 && this.RandomClearSpot(run, nearBoss: false) is { } spot)
        {
            Game1.Multiplayer.broadcastSprites(run.Arena,
                new TemporaryAnimatedSprite(5, Center(run.Boss) - new Vector2(32), Color.MediumPurple),
                new TemporaryAnimatedSprite(5, spot + new Vector2(BoxX + BoxW / 2 - 32, BoxY + BoxH / 2 - 32), Color.MediumPurple));
            run.Boss.Position = spot;
            run.Arena.playSound("wand");
        }
        return t >= 40;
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

    /// <summary>Host-side BasicProjectile from the boss (T1 Q8: synced, each client damages only its own player).</summary>
    private void Shoot(Run run, double angle)
    {
        const float speed = 7f;
        var velocity = new Vector2((float)Math.Cos(angle), (float)Math.Sin(angle)) * speed;
        var (spriteIndex, itemId, tail) = ProjectileLook(run.Table.VolleyProjectile);
        Vector2 start = Center(run.Boss) - new Vector2(32);
        var p = new BasicProjectile(Math.Max(1, run.Boss.DamageToFarmer * 3 / 4), spriteIndex, 0, tail, 0.2f, velocity.X, velocity.Y, start,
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
        _ => (0, "(O)390", 0) // Rock: Stone
    };

    private static Monster? CreateSummon(string? kind, Vector2 position) => kind switch
    {
        "Bat" => new Bat(position, 35), // floors 31-39: regular bat
        "FrostJelly" => new GreenSlime(position, 50), // floors 40-79 colour: frost jelly
        "ShadowBrute" => new ShadowBrute(position),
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
            Color color = run.Band.Key == "crimson" ? Color.OrangeRed : Color.SlateBlue;
            var sprites = new List<TemporaryAnimatedSprite> { new(5, center - new Vector2(32), color) };
            for (int k = 0; k < 8; k++)
            {
                double a = k * Math.PI / 4;
                Vector2 at = center + new Vector2((float)Math.Cos(a), (float)Math.Sin(a)) * radius * 0.7f - new Vector2(32);
                sprites.Add(new TemporaryAnimatedSprite(5, at, color));
            }
            Game1.Multiplayer.broadcastSprites(run.Arena, sprites.ToArray());
        }
    }

    /// <summary>Writes "row|seq|flip" to modData only when it changes; a new seq restarts the row on every screen.</summary>
    private void WriteAnim(Run run, AnimRow row, bool flip, bool restart = false)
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
