using System.Linq;
using Microsoft.Xna.Framework;
using StardewValley;
using StardewValley.Locations;
using SObject = StardewValley.Object;

namespace MineBosses;

/// <summary>Fog gate object helpers (D3). Reading is safe anywhere; placing and removing is host-only (callers guard).</summary>
internal static class Gates
{
    public const string QualifiedId = "(BC)" + BandTable.FogGateId;
    private const string BandKey = BandTable.ModId + "/Band";
    private const string FightIdKey = BandTable.ModId + "/FightId";

    public static bool IsGate(SObject? obj) => obj?.QualifiedItemId == QualifiedId;

    public static Band? BandOf(SObject gate, MineShaft mine)
        => BandTable.ForKey(gate.modData.TryGetValue(BandKey, out string? key) ? key : null) ?? BandTable.ForFloor(mine.mineLevel);

    public static string? FightIdOf(SObject gate)
        => gate.modData.TryGetValue(FightIdKey, out string? id) && id.Length > 0 ? id : null;

    public static void Bind(SObject gate, string fightId) => gate.modData[FightIdKey] = fightId;

    public static bool HasGate(GameLocation location) => location.objects.Values.Any(IsGate);

    /// <summary>The gate at a tile, or at a tile below it (the gate is drawn <see cref="GateDraw.TilesTall"/> tiles tall,
    /// so its upper part can be clicked).</summary>
    public static SObject? At(GameLocation location, Vector2 tile)
    {
        for (int dy = 0; dy < GateDraw.TilesTall; dy++)
        {
            if (location.objects.TryGetValue(tile + new Vector2(0, dy), out SObject? obj) && IsGate(obj))
                return obj;
        }
        return null;
    }

    public static SObject Create(Vector2 tile, Band band, string? fightId)
    {
        var gate = new SObject(tile, BandTable.FogGateId, false);
        gate.modData[BandKey] = band.Key;
        if (fightId != null)
            gate.modData[FightIdKey] = fightId;
        return gate;
    }

    /// <summary>Whether a gate may go on this tile: on the map, empty, not a ladder or shaft, and placeable.</summary>
    public static bool IsClear(MineShaft mine, Vector2 tile)
    {
        return mine.isTileOnMap(tile)
            && !mine.objects.ContainsKey(tile)
            && !GateRules.IsLadderTile(mine.getTileIndexAt((int)tile.X, (int)tile.Y, "Buildings", "mine"))
            && mine.CanItemBePlacedHere(tile);
    }

    /// <summary>The clear tile nearest to <paramref name="origin"/> within 6 tiles, or null.</summary>
    public static Vector2? NearestClear(MineShaft mine, Vector2 origin)
    {
        for (int r = 0; r <= 6; r++)
        {
            for (int dy = -r; dy <= r; dy++)
            {
                for (int dx = -r; dx <= r; dx++)
                {
                    if (System.Math.Max(System.Math.Abs(dx), System.Math.Abs(dy)) != r)
                        continue;
                    Vector2 tile = origin + new Vector2(dx, dy);
                    if (IsClear(mine, tile))
                        return tile;
                }
            }
        }
        return null;
    }
}
