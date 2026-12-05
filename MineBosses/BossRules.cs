using System;
using System.Collections.Generic;

namespace MineBosses;

// Pure boss rules: no StardewValley/SMAPI types, so the selftest harness can load the built DLL (plan reviewer note W1).

/// <summary>Boss moves (decision D15).</summary>
internal enum BossMove
{
    /// <summary>Walk toward the nearest player.</summary>
    Chase,
    /// <summary>Wind up, then dash at the target's position (burrow charge, lunge).</summary>
    Charge,
    /// <summary>Fan of projectiles at the target (rock spit, bone throw, fireballs, embers).</summary>
    Volley,
    /// <summary>Projectiles in every direction (ice-shard ring).</summary>
    Ring,
    /// <summary>Telegraphed area strike, sent as AoeStrike (ground slam, magma slam).</summary>
    Slam,
    /// <summary>Spawns vanilla band monsters, capped.</summary>
    Summon,
    /// <summary>Short-range blink to another clear spot.</summary>
    Teleport
}

/// <summary>Rows of the boss sheet (asset_contract): 6 columns x 5 rows of 48x48 frames.</summary>
internal enum AnimRow
{
    Idle = 0,
    Move = 1,
    Attack = 2,
    Special = 3,
    Death = 4
}

/// <summary>A boss's move set and phase-2 tuning.</summary>
/// <param name="SummonMonster">Vanilla monster kind for Summon (Bat, FrostJelly, ShadowBrute), or null.</param>
/// <param name="VolleyProjectile">Projectile look for Volley and Ring (Rock, Bone, Fireball, Ember, IceShard), or null.</param>
/// <param name="SlamAtBoss">Slam centres on the boss (ground slam) instead of on each target (magma slam).</param>
/// <param name="Phase2SpeedBonus">Extra walk speed in phase 2 (crimson enrages harder).</param>
internal sealed record MoveTable(
    string Band,
    IReadOnlyList<BossMove> Moves,
    double Phase2Threshold,
    string? SummonMonster,
    int SummonPerCast,
    string? VolleyProjectile,
    bool SlamAtBoss,
    int Phase2SpeedBonus);

internal static class BossRules
{
    public const double Phase2Threshold = 0.5;
    /// <summary>Most summoned monsters alive at once in an arena.</summary>
    public const int SummonCap = 4;
    public const int FrameSize = 48;
    public const int SheetColumns = 6;
    public const int SheetRows = 5;

    /// <summary>Frames per row (asset_contract): idle 4, move 6, attack 6, special 6, death 6.</summary>
    private static readonly int[] FramesPerRow = { 4, 6, 6, 6, 6 };

    private static readonly Dictionary<string, MoveTable> Tables = new(StringComparer.OrdinalIgnoreCase)
    {
        ["brown"] = new("brown", new[] { BossMove.Chase, BossMove.Charge, BossMove.Volley }, Phase2Threshold, null, 0, "Rock", false, 1),
        ["shadow"] = new("shadow", new[] { BossMove.Chase, BossMove.Slam, BossMove.Summon }, Phase2Threshold, "Bat", 2, null, true, 1),
        ["frost"] = new("frost", new[] { BossMove.Chase, BossMove.Ring, BossMove.Summon }, Phase2Threshold, "FrostJelly", 2, "IceShard", false, 1),
        ["castle"] = new("castle", new[] { BossMove.Chase, BossMove.Charge, BossMove.Volley }, Phase2Threshold, null, 0, "Bone", false, 1),
        ["lava"] = new("lava", new[] { BossMove.Chase, BossMove.Volley, BossMove.Teleport, BossMove.Summon }, Phase2Threshold, "ShadowBrute", 1, "Fireball", false, 1),
        ["crimson"] = new("crimson", new[] { BossMove.Chase, BossMove.Slam, BossMove.Volley }, Phase2Threshold, null, 0, "Ember", false, 2)
    };

    public static MoveTable? ForBand(string? key) => key != null && Tables.TryGetValue(key, out MoveTable? t) ? t : null;

    public static bool IsPhase2(int health, int maxHealth, double threshold = Phase2Threshold)
        => maxHealth > 0 && health <= maxHealth * threshold;

    /// <summary>Pause between moves; phase 2 is faster (D15).</summary>
    public static int CooldownMs(bool phase2) => phase2 ? 900 : 1600;

    /// <summary>How many monsters one Summon may add, given how many summons are alive.</summary>
    public static int SummonsAllowed(int alive, int perCast) => Math.Max(0, Math.Min(perCast, SummonCap - Math.Max(0, alive)));

    /// <summary>Whether a point lies inside a circular strike (edge included).</summary>
    public static bool InAoe(float px, float py, float cx, float cy, float radius)
    {
        float dx = px - cx, dy = py - cy;
        return radius >= 0 && dx * dx + dy * dy <= radius * radius;
    }

    /// <summary>Picks the next move from a roll in [0,1): never the same move twice in a row if there's a choice.
    /// Summon is skipped while the cap is full.</summary>
    public static BossMove NextMove(MoveTable table, BossMove? last, double roll, bool summonFull)
    {
        var options = new List<BossMove>();
        foreach (BossMove move in table.Moves)
        {
            if (move != last && !(move == BossMove.Summon && summonFull))
                options.Add(move);
        }
        if (options.Count == 0)
            return BossMove.Chase;
        int i = (int)(Math.Clamp(roll, 0, 0.999999) * options.Count);
        return options[i];
    }

    /// <summary>The animation row a move plays.</summary>
    public static AnimRow RowFor(BossMove move) => move switch
    {
        BossMove.Chase => AnimRow.Move,
        BossMove.Volley => AnimRow.Attack,
        _ => AnimRow.Special
    };

    public static int FrameCount(AnimRow row) => FramesPerRow[(int)row];

    /// <summary>Sprite frame index (row * 6 + column) on the 288-px-wide sheet, column wrapped into the row's frames.</summary>
    public static int FrameIndex(AnimRow row, int column)
    {
        int frames = FrameCount(row);
        return (int)row * SheetColumns + ((column % frames) + frames) % frames;
    }

    /// <summary>The column to show after <paramref name="elapsedMs"/>: loops, or holds the last frame when not looping.</summary>
    public static int ColumnAt(AnimRow row, long elapsedMs, int msPerFrame, bool loop)
    {
        int frames = FrameCount(row);
        long step = Math.Max(0, elapsedMs) / Math.Max(1, msPerFrame);
        return (int)(loop ? step % frames : Math.Min(step, frames - 1));
    }

    /// <summary>Rows that loop (idle and move); the others play once and hold.</summary>
    public static bool Loops(AnimRow row) => row is AnimRow.Idle or AnimRow.Move;

    /// <summary>Animation state the host writes to boss.modData: "row|seq|flip". A new seq restarts the row on every
    /// screen (screens time frames locally, since clocks differ); a flip change keeps the seq.</summary>
    public static string EncodeAnim(AnimRow row, int seq, bool flip) => $"{(int)row}|{seq}|{(flip ? 1 : 0)}";

    public static bool TryDecodeAnim(string? value, out AnimRow row, out int seq, out bool flip)
    {
        row = AnimRow.Idle;
        seq = 0;
        flip = false;
        string[]? parts = value?.Split('|');
        if (parts is not { Length: 3 } || !int.TryParse(parts[0], out int r) || r < 0 || r >= SheetRows || !int.TryParse(parts[1], out seq))
            return false;
        row = (AnimRow)r;
        flip = parts[2] == "1";
        return true;
    }
}
