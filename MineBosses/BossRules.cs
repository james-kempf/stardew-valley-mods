using System;
using System.Collections.Generic;
using System.Linq;

namespace MineBosses;

// Pure boss rules: no StardewValley/SMAPI types, so the selftest harness can load the built DLL (plan reviewer note W1).

/// <summary>Boss moves (decision D15). Each boss uses a subset (see the move tables); BossController runs them.</summary>
internal enum BossMove
{
    /// <summary>Walk toward the nearest player (a kiting boss keeps its distance instead).</summary>
    Chase,
    /// <summary>Wind up, then dash at the target's position (Valdric's lunge, Ignarok's slag roll with a burning trail).</summary>
    Charge,
    /// <summary>Fan of projectiles at the target (rock spit, boulder toss, bone throw, fireballs, embers).</summary>
    Volley,
    /// <summary>Projectiles in every direction (ice-shard ring).</summary>
    Ring,
    /// <summary>Big telegraphed strike centred on the boss, slow to land (ground pound).</summary>
    Slam,
    /// <summary>Spawns vanilla band monsters, capped.</summary>
    Summon,
    /// <summary>Fade out (immune), reappear across the arena, burst of projectiles (shadow blink).</summary>
    Teleport,
    /// <summary>Melee: telegraphed strike in front of the boss; several hits for a combo (claw snap, rime cleave, molten fist).</summary>
    Swipe,
    /// <summary>Sink underground (immune), tunnel under the target, erupt in a telegraphed strike (Rockjaw's signature).</summary>
    Burrow,
    /// <summary>Line of strikes rolling from the boss toward the target (fissure).</summary>
    Quake,
    /// <summary>Strikes falling around each player (cave-in, hellfire).</summary>
    Rain,
    /// <summary>Fast, small strike around the boss that punishes standing close (frost nova, flame nova).</summary>
    Nova,
    /// <summary>Jump to the target's position and land in a telegraphed strike (belly flop).</summary>
    Leap,
    /// <summary>Raise a guard that makes every hit miss, then riposte around the boss (shield wall).</summary>
    Guard,
    /// <summary>Vanish (immune) and erupt under a player (gloam step, slag dive).</summary>
    Dive,
    /// <summary>Telegraphed strike under every player (magma slam, glacial spikes).</summary>
    TargetSlam
}

/// <summary>Animation states the host writes and every screen plays. Each boss's sheet maps them to a clip
/// (<see cref="BossRules.Clip"/>); moves switch state at their phase changes (wind-up to dash, sink to emerge).</summary>
internal enum BossAnim
{
    Idle,
    Move,
    /// <summary>Melee; Swipe2 and Swipe3 are the later hits of a combo (fall back to Swipe).</summary>
    Swipe,
    Swipe2,
    Swipe3,
    Volley,
    Ring,
    Slam,
    Quake,
    Rain,
    Nova,
    Summon,
    TargetSlam,
    /// <summary>Charge before the dash (falls back to Charge).</summary>
    ChargeWindup,
    Charge,
    /// <summary>Crouch and take-off; its last frame holds through the flight.</summary>
    Leap,
    /// <summary>Belly-flop landing (falls back to Leap).</summary>
    Land,
    /// <summary>Shield up; its last frame holds while hits miss.</summary>
    Guard,
    /// <summary>Counter-swing as the guard drops (falls back to Guard).</summary>
    Riposte,
    /// <summary>Burrow, dive or teleport out; its last frame holds while the boss is under or gone.</summary>
    Sink,
    /// <summary>Coming back up or reappearing.</summary>
    Emerge
}

/// <summary>Frames <paramref name="First"/>.. of one sheet row; loops, or plays once and holds its last frame.</summary>
/// <param name="FrameMs">Time per frame, or 0 for the default; set where a move ends (or hides the boss) before the
/// clip would finish at the default speed, so its last frames still show.</param>
internal readonly record struct AnimClip(int Row, int First, int Count, bool Loop = false, int FrameMs = 0);

/// <summary>Where the target must be for a move to be picked.</summary>
internal enum MoveRange
{
    Any,
    /// <summary>Within <see cref="BossRules.NearTiles"/> tiles (melee).</summary>
    Near,
    /// <summary>At least <see cref="BossRules.FarTiles"/> tiles away (closing distance, ranged).</summary>
    Far
}

/// <summary>One entry of a boss's move set.</summary>
/// <param name="Weight">Relative chance among the moves allowed right now.</param>
/// <param name="Phase2Only">Only from phase 2 on.</param>
internal sealed record MoveSpec(BossMove Move, int Weight = 2, MoveRange Range = MoveRange.Any, bool Phase2Only = false);

/// <summary>A boss's move set and tuning.</summary>
/// <param name="SummonMonster">Vanilla monster kind for Summon (RockCrab, Bat, FrostJelly, Skeleton, ShadowBrute, MagmaSprite), or null.</param>
/// <param name="Projectile">Projectile look for Volley, Ring and bursts (Rock, Boulder, Bone, Fireball, Ember, IceShard), or null.</param>
/// <param name="VolleyCount">Projectiles per volley in phase 1 and phase 2.</param>
/// <param name="Signature">A move forced once <paramref name="SignatureEvery"/> other moves have passed since the last one (Rockjaw's burrow).</param>
/// <param name="SwipeHits">Hits in one Swipe (Valdric's cleave is a 3-hit combo).</param>
/// <param name="Kites">Chase keeps the boss 3-6 tiles from the target instead of closing in (the shaman).</param>
/// <param name="Debuff">Debuff applied by the boss's Nova and TargetSlam ("chill"), or null.</param>
/// <param name="Phase2SpeedBonus">Extra walk speed in phase 2 (crimson enrages harder).</param>
internal sealed record MoveTable(
    string Band,
    IReadOnlyList<MoveSpec> Specs,
    string? SummonMonster,
    int SummonPerCast,
    string? Projectile,
    (int Phase1, int Phase2) VolleyCount,
    BossMove? Signature,
    int SignatureEvery,
    int SwipeHits,
    bool Kites,
    string? Debuff,
    int Phase2SpeedBonus)
{
    public double Phase2Threshold => BossRules.Phase2Threshold;
    public IEnumerable<BossMove> Moves => this.Specs.Select(s => s.Move);
}

/// <summary>What the boss knows when it picks its next move.</summary>
internal readonly record struct MoveContext(bool SummonFull, double DistanceTiles, bool Phase2, int SinceSignature);

internal static class BossRules
{
    public const double Phase2Threshold = 0.5;
    /// <summary>Most summoned monsters alive at once in an arena.</summary>
    public const int SummonCap = 4;
    public const int FrameSize = 48;
    public const int SheetColumns = 6;
    /// <summary>Sheet rows (tools/import_boss_sheets.py): up to 9 animation rows, then the death row.</summary>
    public const int SheetRows = 10;
    /// <summary>Row 0 holds 4 frames; every other row 6.</summary>
    public const int IdleRowFrames = 4;
    /// <summary>How far (px) the target must be past the boss's centre before the boss turns to face it. Without it a
    /// target straight above or below flips the boss every tick.</summary>
    public const float TurnDeadzonePx = 24;
    /// <summary>Six frames played once by FightHost when the boss dies.</summary>
    public const int DeathRow = 9;
    /// <summary>Melee range and the distance that counts as far, in tiles between hitbox centres.</summary>
    public const double NearTiles = 3, FarTiles = 4;

    private static MoveSpec Near(BossMove m, int w = 3) => new(m, w, MoveRange.Near);
    private static MoveSpec Far(BossMove m, int w = 2) => new(m, w, MoveRange.Far);
    private static MoveSpec Any(BossMove m, int w = 2) => new(m, w);
    private static MoveSpec P2(BossMove m, int w = 1) => new(m, w, MoveRange.Any, Phase2Only: true);

    private static readonly Dictionary<string, MoveTable> Tables = new(StringComparer.OrdinalIgnoreCase)
    {
        // Rockjaw: lives underground. It surfaces to fight and must burrow again after three moves; immune while under.
        ["brown"] = new("brown",
            new[] { Far(BossMove.Chase), Near(BossMove.Swipe), Any(BossMove.Volley), Any(BossMove.Rain), Any(BossMove.Burrow, 1), P2(BossMove.Summon) },
            "RockCrab", 2, "Rock", (3, 5), Signature: BossMove.Burrow, SignatureEvery: 3,
            SwipeHits: 1, Kites: false, Debuff: null, Phase2SpeedBonus: 1),
        // Gloam Golem: slow and heavy; pounds what is close, splits the floor toward what is far, steps through the dark.
        ["shadow"] = new("shadow",
            new[] { Far(BossMove.Chase), Near(BossMove.Slam), Any(BossMove.Quake), Far(BossMove.Volley), Any(BossMove.Dive), Any(BossMove.Summon, 1) },
            "Bat", 2, "Boulder", (1, 3), Signature: null, SignatureEvery: 0,
            SwipeHits: 1, Kites: false, Debuff: null, Phase2SpeedBonus: 1),
        // Hoarfrost Matron: a giant jelly; freezes whoever hugs her, flops onto the far ones, spikes the floor.
        ["frost"] = new("frost",
            new[] { Far(BossMove.Chase), Any(BossMove.Ring), Near(BossMove.Nova), Far(BossMove.Leap), Any(BossMove.TargetSlam), Any(BossMove.Summon, 1) },
            "FrostJelly", 2, "IceShard", (3, 5), Signature: null, SignatureEvery: 0,
            SwipeHits: 1, Kites: false, Debuff: "chill", Phase2SpeedBonus: 1),
        // Sir Valdric: a duellist; 3-hit cleave up close, lunges to close the gap, shield wall and riposte, raises skeletons.
        ["castle"] = new("castle",
            new[] { Far(BossMove.Chase), Near(BossMove.Swipe), Any(BossMove.Charge), Far(BossMove.Volley), Near(BossMove.Guard, 2), P2(BossMove.Summon) },
            "Skeleton", 2, "Bone", (3, 5), Signature: null, SignatureEvery: 0,
            SwipeHits: 3, Kites: false, Debuff: null, Phase2SpeedBonus: 1),
        // Shadow Shaman Ascendant: a caster that keeps its distance, rains hellfire, blinks away when cornered.
        ["lava"] = new("lava",
            new[] { Any(BossMove.Chase), Any(BossMove.Volley, 3), Any(BossMove.Rain), Any(BossMove.Teleport), Near(BossMove.Nova), Any(BossMove.Summon, 1) },
            "ShadowBrute", 1, "Fireball", (3, 5), Signature: null, SignatureEvery: 0,
            SwipeHits: 1, Kites: true, Debuff: null, Phase2SpeedBonus: 1),
        // Ignarok: molten titan; magma slams, burning slag rolls, punches, dives into the slag, calls magma sprites.
        ["crimson"] = new("crimson",
            new[] { Far(BossMove.Chase), Any(BossMove.TargetSlam), Any(BossMove.Volley), Any(BossMove.Charge), Near(BossMove.Swipe), Any(BossMove.Dive), P2(BossMove.Summon) },
            "MagmaSprite", 2, "Ember", (3, 5), Signature: null, SignatureEvery: 0,
            SwipeHits: 1, Kites: false, Debuff: null, Phase2SpeedBonus: 2)
    };

    public static MoveTable? ForBand(string? key) => key != null && Tables.TryGetValue(key, out MoveTable? t) ? t : null;

    public static bool IsPhase2(int health, int maxHealth, double threshold = Phase2Threshold)
        => maxHealth > 0 && health <= maxHealth * threshold;

    /// <summary>Pause between moves; phase 2 is faster (D15). Moves carry their own wind-ups, so the pause is short.</summary>
    public static int CooldownMs(bool phase2) => phase2 ? 700 : 1100;

    /// <summary>How many monsters one Summon may add, given how many summons are alive.</summary>
    public static int SummonsAllowed(int alive, int perCast) => Math.Max(0, Math.Min(perCast, SummonCap - Math.Max(0, alive)));

    /// <summary>Whether a point lies inside a circular strike (edge included).</summary>
    public static bool InAoe(float px, float py, float cx, float cy, float radius)
    {
        float dx = px - cx, dy = py - cy;
        return radius >= 0 && dx * dx + dy * dy <= radius * radius;
    }

    /// <summary>Whether a move may be picked now: its range and phase fit, it isn't the last move, and Summon has room.</summary>
    public static bool Allowed(MoveSpec spec, BossMove? last, MoveContext ctx)
    {
        if (spec.Move == last || (spec.Move == BossMove.Summon && ctx.SummonFull) || (spec.Phase2Only && !ctx.Phase2))
            return false;
        return spec.Range switch
        {
            MoveRange.Near => ctx.DistanceTiles <= NearTiles,
            MoveRange.Far => ctx.DistanceTiles >= FarTiles,
            _ => true
        };
    }

    /// <summary>Picks the next move from a roll in [0,1). The signature move is forced when it is due; otherwise a
    /// weighted pick among the allowed moves (never the same move twice in a row). Falls back to Chase.</summary>
    public static BossMove NextMove(MoveTable table, BossMove? last, double roll, MoveContext ctx)
    {
        if (table.Signature is { } sig && ctx.SinceSignature >= table.SignatureEvery && sig != last)
            return sig;
        var options = table.Specs.Where(s => Allowed(s, last, ctx)).ToList();
        int total = options.Sum(s => Math.Max(1, s.Weight));
        if (total == 0)
            return BossMove.Chase;
        double pick = Math.Clamp(roll, 0, 0.999999) * total;
        foreach (MoveSpec s in options)
        {
            pick -= Math.Max(1, s.Weight);
            if (pick < 0)
                return s.Move;
        }
        return options[^1].Move;
    }

    /// <summary>The state a move opens with; moves that change phase (dash, land, riposte, emerge) switch state themselves.</summary>
    public static BossAnim AnimFor(BossMove move) => move switch
    {
        BossMove.Chase => BossAnim.Move,
        BossMove.Charge => BossAnim.ChargeWindup,
        BossMove.Volley => BossAnim.Volley,
        BossMove.Ring => BossAnim.Ring,
        BossMove.Slam => BossAnim.Slam,
        BossMove.Summon => BossAnim.Summon,
        BossMove.Teleport or BossMove.Burrow or BossMove.Dive => BossAnim.Sink,
        BossMove.Swipe => BossAnim.Swipe,
        BossMove.Quake => BossAnim.Quake,
        BossMove.Rain => BossAnim.Rain,
        BossMove.Nova => BossAnim.Nova,
        BossMove.Leap => BossAnim.Leap,
        BossMove.Guard => BossAnim.Guard,
        BossMove.TargetSlam => BossAnim.TargetSlam,
        _ => BossAnim.Idle
    };

    private static AnimClip Row(int row, bool loop = false) => new(row, 0, row == 0 ? IdleRowFrames : SheetColumns, loop);
    private static AnimClip Cols(int row, int first, int count, bool loop = false) => new(row, first, count, loop);
    /// <summary>A played-once full row sped up to fit <paramref name="ms"/> (the move's length, or its time until the boss hides).</summary>
    private static AnimClip RowWithin(int row, int ms) => Row(row) with { FrameMs = ms / SheetColumns };

    /// <summary>Each boss's clips on its sheet (rows as in the source image; see tools/import_boss_sheets.py).</summary>
    private static readonly Dictionary<string, Dictionary<BossAnim, AnimClip>> Clips = new(StringComparer.OrdinalIgnoreCase)
    {
        // Rockjaw. Row 4 (sink into a rubble pile) is the death row; row 5 sinks into the mound row 6 bursts from.
        ["brown"] = new()
        {
            [BossAnim.Idle] = Row(0, true), [BossAnim.Move] = Row(1, true), [BossAnim.Swipe] = Row(2), [BossAnim.Volley] = Row(3),
            [BossAnim.Rain] = Row(3), [BossAnim.Sink] = Row(5), [BossAnim.Emerge] = Row(6), [BossAnim.Summon] = Row(7)
        },
        // Gloam Golem. Row 6 sinks into the vortex (0-2) and erupts (3-5). Unused: row 4 (second fissure), row 8 (aura).
        ["shadow"] = new()
        {
            [BossAnim.Idle] = Row(0, true), [BossAnim.Move] = Row(1, true), [BossAnim.Slam] = Row(2), [BossAnim.Quake] = Row(3),
            [BossAnim.Volley] = Row(5), [BossAnim.Sink] = Cols(6, 0, 3), [BossAnim.Emerge] = Cols(6, 3, 3), [BossAnim.Summon] = Row(7)
        },
        // Hoarfrost Matron. Row 5 is crouch/take-off (0-2) and splash-down (3-5); row 6 (ice spikes burst from the
        // floor) is the glacial-spike TargetSlam and row 4 (bursts, melts into a puddle, reforms) sheds the summoned
        // jellies. Unused: row 7 (frost aura); row 8 (fading in) is reversed into the death row.
        ["frost"] = new()
        {
            [BossAnim.Idle] = Row(0, true), [BossAnim.Move] = Row(1, true), [BossAnim.Ring] = Row(2), [BossAnim.Nova] = Row(3),
            [BossAnim.TargetSlam] = RowWithin(6, 500), [BossAnim.Leap] = Cols(5, 0, 3), [BossAnim.Land] = Cols(5, 3, 3), [BossAnim.Summon] = Row(4)
        },
        // Sir Valdric. Row 3's three slash arcs are the three cleave hits; row 6 is guard (0-3) then riposte (4-5).
        // Unused: row 2 (single overhead swing), row 7 (stance shift).
        ["castle"] = new()
        {
            [BossAnim.Idle] = Row(0, true), [BossAnim.Move] = Row(1, true),
            [BossAnim.Swipe] = Cols(3, 0, 2), [BossAnim.Swipe2] = Cols(3, 2, 1), [BossAnim.Swipe3] = Cols(3, 3, 3),
            [BossAnim.ChargeWindup] = Cols(4, 0, 1), [BossAnim.Charge] = Cols(4, 1, 4), [BossAnim.Volley] = Row(5),
            [BossAnim.Guard] = Cols(6, 0, 4), [BossAnim.Riposte] = Cols(6, 4, 2), [BossAnim.Summon] = Row(8)
        },
        // Shadow Shaman. Row 4 (fade out) is also the death row.
        ["lava"] = new()
        {
            [BossAnim.Idle] = Row(0, true), [BossAnim.Move] = Row(1, true), [BossAnim.Volley] = Row(2), [BossAnim.Rain] = Row(2),
            [BossAnim.Nova] = Row(3), [BossAnim.Sink] = RowWithin(4, 400), [BossAnim.Emerge] = Row(5), [BossAnim.Summon] = Row(6)
        },
        // Ignarok. Row 0 is the 4-frame stomping walk and row 1 the breathing idle; row 3 rolls into a ball (1-4 loop
        // while dashing). Row 7 (sink into slag) is also the death row.
        ["crimson"] = new()
        {
            [BossAnim.Idle] = Row(1, true), [BossAnim.Move] = Row(0, true), [BossAnim.Summon] = Row(2),
            [BossAnim.ChargeWindup] = Cols(3, 0, 2), [BossAnim.Charge] = Cols(3, 1, 4, true), [BossAnim.TargetSlam] = RowWithin(4, 500),
            [BossAnim.Swipe] = Row(5), [BossAnim.Volley] = Row(6), [BossAnim.Sink] = RowWithin(7, 500), [BossAnim.Emerge] = Row(8)
        }
    };

    public static bool HasClip(string band, BossAnim anim) => Clips.TryGetValue(band, out var clips) && clips.ContainsKey(anim);

    /// <summary>The boss's clip for a state; a later phase falls back to its move's first state, anything else to idle.</summary>
    public static AnimClip Clip(string band, BossAnim anim)
    {
        if (!Clips.TryGetValue(band, out var clips))
            return Row(0, true);
        if (clips.TryGetValue(anim, out AnimClip clip))
            return clip;
        BossAnim fallback = anim switch
        {
            BossAnim.Swipe2 or BossAnim.Swipe3 => BossAnim.Swipe,
            BossAnim.ChargeWindup => BossAnim.Charge,
            BossAnim.Land => BossAnim.Leap,
            BossAnim.Riposte => BossAnim.Guard,
            _ => BossAnim.Idle
        };
        return clips.TryGetValue(fallback, out clip) ? clip : clips.TryGetValue(BossAnim.Idle, out clip) ? clip : Row(0, true);
    }

    /// <summary>Sprite frame index (row * 6 + column) after <paramref name="elapsedMs"/> of the clip: loops, or holds the last frame.</summary>
    public static int FrameIndex(AnimClip clip, long elapsedMs, int msPerFrame)
    {
        int count = Math.Max(1, clip.Count);
        long step = Math.Max(0, elapsedMs) / Math.Max(1, clip.FrameMs > 0 ? clip.FrameMs : msPerFrame);
        int col = (int)(clip.Loop ? step % count : Math.Min(step, count - 1));
        return clip.Row * SheetColumns + clip.First + col;
    }

    /// <summary>Whether the boss should face left: it turns only once the target is <see cref="TurnDeadzonePx"/> past its centre.</summary>
    public static bool FaceLeft(bool facingLeft, float bossX, float targetX)
        => facingLeft ? targetX < bossX + TurnDeadzonePx : targetX < bossX - TurnDeadzonePx;

    /// <summary>Animation state the host writes to boss.modData: "state|seq|flip". A new seq restarts the clip on every
    /// screen (screens time frames locally, since clocks differ); a flip change keeps the seq.</summary>
    public static string EncodeAnim(BossAnim anim, int seq, bool flip) => $"{(int)anim}|{seq}|{(flip ? 1 : 0)}";

    public static bool TryDecodeAnim(string? value, out BossAnim anim, out int seq, out bool flip)
    {
        anim = BossAnim.Idle;
        seq = 0;
        flip = false;
        string[]? parts = value?.Split('|');
        if (parts is not { Length: 3 } || !int.TryParse(parts[0], out int a) || !Enum.IsDefined(typeof(BossAnim), a) || !int.TryParse(parts[1], out seq))
            return false;
        anim = (BossAnim)a;
        flip = parts[2] == "1";
        return true;
    }
}
