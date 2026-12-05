using System;
using System.Collections.Generic;

namespace MineBosses;

// Pure rules: no StardewValley/SMAPI types, so the selftest runs from a plain console project (plan reviewer note W1).

/// <summary>What using a gate does, given its binding and its band's active fight (decision D4).</summary>
internal enum GateUse
{
    /// <summary>Unbound gate, idle band: start a new fight.</summary>
    Start,
    /// <summary>Unbound gate in an active band, or a gate bound to the running fight: join it.</summary>
    Join,
    /// <summary>Bound to a fight that ended: the fog has lifted, the gate is removed.</summary>
    Stale
}

internal static class GateRules
{
    /// <summary>Buildings tile indexes on the 'mine' tilesheet that vanilla uses for a ladder (173) and a shaft (174) (T1 Q1).</summary>
    public const int LadderTileIndex = 173;
    public const int ShaftTileIndex = 174;

    /// <summary>Clamps a configured chance into [0,1]; NaN counts as 0 (decision D2).</summary>
    public static double ClampChance(double chance) => double.IsNaN(chance) ? 0 : Math.Clamp(chance, 0, 1);

    /// <summary>Whether a uniform roll in [0,1) reveals a gate.</summary>
    public static bool RollHits(double chance, double roll01) => roll01 < ClampChance(chance);

    /// <summary>Whether a ladder or shaft already took the broken stone's tile.</summary>
    public static bool IsLadderTile(int buildingsTileIndex) => buildingsTileIndex is LadderTileIndex or ShaftTileIndex;

    /// <summary>The (band, fightId) of a gate rolled now: bound to its own band's running fight if there is one, so it
    /// leads to that fight (D4); unbound otherwise. Other bands' fights never bind it.</summary>
    /// <param name="activeFights">Active fight id per band key.</param>
    public static (string Band, string? FightId) NewGate(string band, IReadOnlyDictionary<string, string> activeFights)
    {
        foreach (var (key, fightId) in activeFights)
        {
            if (string.Equals(key, band, StringComparison.OrdinalIgnoreCase))
                return (band, fightId);
        }
        return (band, null);
    }

    /// <summary>Classifies a gate by its bound fight id against the band's active fight id (null = idle band).</summary>
    public static GateUse Classify(string? gateFightId, string? activeFightId)
    {
        if (string.IsNullOrEmpty(gateFightId))
            return string.IsNullOrEmpty(activeFightId) ? GateUse.Start : GateUse.Join;
        return gateFightId == activeFightId ? GateUse.Join : GateUse.Stale;
    }

    /// <summary>Indexes of the gates to remove when a band's fight ends by kill or reset: every gate of that band, bound
    /// or not (D4), so the band is left with zero gates. Other bands' gates stay. A null band (unknown gate) stays.</summary>
    public static List<int> GatesToRemove(IReadOnlyList<(string? Band, string? FightId)> gates, string endedBand)
    {
        var remove = new List<int>();
        for (int i = 0; i < gates.Count; i++)
        {
            if (string.Equals(gates[i].Band, endedBand, StringComparison.OrdinalIgnoreCase))
                remove.Add(i);
        }
        return remove;
    }
}
