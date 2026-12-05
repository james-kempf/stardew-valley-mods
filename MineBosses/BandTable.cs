using System;
using System.Collections.Generic;

namespace MineBosses;

// Pure data and lookups: no StardewValley/SMAPI types here, so a plain console project can load the built DLL and
// run the selftests (plan reviewer note W1).

/// <summary>Vanilla MeleeWeapon type codes (Data/Weapons "Type").</summary>
internal enum WeaponKind
{
    Stabbing = 0,
    Dagger = 1,
    Club = 2,
    Slashing = 3
}

/// <summary>A boss weapon's stats, written into Data/Weapons.</summary>
internal sealed record WeaponStats(
    string Id,
    WeaponKind Kind,
    int SpriteIndex,
    int MinDamage,
    int MaxDamage,
    int Speed,
    float Knockback,
    int Precision,
    int Defense,
    float CritChance,
    float CritMultiplier);

/// <summary>One floor band: its floors, its boss and the boss's two weapons.</summary>
internal sealed record Band(
    string Key,
    int Index,
    int MinFloor,
    int MaxFloor,
    int BossHealth,
    int BossDamage,
    int BossSpeed,
    int BossResilience,
    int BossXp,
    WeaponStats WeaponA,
    WeaponStats WeaponB)
{
    public const string ModId = "Jomeeze.MineBosses";

    public string SoulId => $"{ModId}_Soul_{this.Key}";
    public string SoulQualifiedId => "(O)" + this.SoulId;
    public string BossName => $"{ModId}_Boss_{this.Key}";
    public string ArenaName => $"{ModId}_Arena_{this.Key}";
    public string ArenaMapAsset => $"Maps/{ModId}_Arena_{this.Key}";
    public string ArenaTilesAsset => $"Maps/{ModId}_ArenaTiles_{this.Key}";

    /// <summary>The arena map's "AmbientLight" property ("r g b", subtracted from the scene), or null for normal indoor
    /// lighting. The shadow arena copies MineShaft.chooseLevelType's floors 31-39 dark-cave color (150, 150, 120).</summary>
    public string? ArenaAmbientLight => this.Key == "shadow" ? "150 150 120" : null;

    public IEnumerable<WeaponStats> Weapons
    {
        get
        {
            yield return this.WeaponA;
            yield return this.WeaponB;
        }
    }
}

/// <summary>The six mine bands (decision D15), in floor order.</summary>
internal static class BandTable
{
    public const string ModId = Band.ModId;
    public const string FogGateId = ModId + "_FogGate";
    public const string ShopId = ModId + "_SoulExchange";

    public static readonly IReadOnlyList<Band> All = new[]
    {
        Make("brown", 0, 1, 30, health: 1500, damage: 12, speed: 2, resilience: 2, xp: 50, WeaponKind.Slashing, WeaponKind.Club),
        Make("shadow", 1, 31, 39, health: 2500, damage: 18, speed: 2, resilience: 3, xp: 90, WeaponKind.Dagger, WeaponKind.Club),
        Make("frost", 2, 40, 69, health: 3500, damage: 22, speed: 2, resilience: 3, xp: 130, WeaponKind.Stabbing, WeaponKind.Club),
        Make("castle", 3, 70, 79, health: 5000, damage: 28, speed: 3, resilience: 4, xp: 180, WeaponKind.Slashing, WeaponKind.Dagger),
        Make("lava", 4, 80, 109, health: 7000, damage: 35, speed: 3, resilience: 5, xp: 240, WeaponKind.Slashing, WeaponKind.Dagger),
        Make("crimson", 5, 110, 119, health: 9000, damage: 45, speed: 3, resilience: 6, xp: 300, WeaponKind.Slashing, WeaponKind.Club)
    };

    /// <summary>The band for a regular mine floor, or null outside floors 1-119 (Skull Cavern, quarry mine, volcano).</summary>
    public static Band? ForFloor(int mineLevel)
    {
        foreach (Band band in All)
        {
            if (mineLevel >= band.MinFloor && mineLevel <= band.MaxFloor)
                return band;
        }
        return null;
    }

    /// <summary>The band with this key (case-insensitive), or null.</summary>
    public static Band? ForKey(string? key)
    {
        foreach (Band band in All)
        {
            if (string.Equals(band.Key, key, StringComparison.OrdinalIgnoreCase))
                return band;
        }
        return null;
    }

    /// <summary>The band whose arena has this location name, or null.</summary>
    public static Band? ForArena(string? locationName)
    {
        foreach (Band band in All)
        {
            if (band.ArenaName == locationName)
                return band;
        }
        return null;
    }

    private static Band Make(string key, int index, int minFloor, int maxFloor, int health, int damage, int speed, int resilience, int xp, WeaponKind kindA, WeaponKind kindB)
    {
        return new Band(key, index, minFloor, maxFloor, health, damage, speed, resilience, xp,
            MakeWeapon(key, index, "A", kindA),
            MakeWeapon(key, index, "B", kindB));
    }

    /// <summary>Weapon stats scale with band tier. Weapons sheet order is brown_A, brown_B, ..., crimson_B.</summary>
    private static WeaponStats MakeWeapon(string key, int tier, string slot, WeaponKind kind)
    {
        // Sword baseline: tier 0 is roughly a steel-era sword, tier 5 is about Galaxy Sword level (60-80).
        int baseMin = 14 + 10 * tier;
        int baseMax = baseMin + 8 + 2 * tier;
        string id = $"{ModId}_Weapon_{key}_{slot}";
        int sprite = tier * 2 + (slot == "A" ? 0 : 1);

        return kind switch
        {
            WeaponKind.Stabbing => new WeaponStats(id, kind, sprite, baseMin * 9 / 10, baseMax * 9 / 10, 4, 0.5f, 0, 0, 0.04f, 3f),
            WeaponKind.Dagger => new WeaponStats(id, kind, sprite, baseMin * 6 / 10, baseMax * 6 / 10, 0, 0.5f, 0, 0, 0.06f, 3f),
            WeaponKind.Club => new WeaponStats(id, kind, sprite, baseMin * 14 / 10, baseMax * 16 / 10, -8, 1.5f, 0, 1, 0.02f, 3f),
            _ => new WeaponStats(id, kind, sprite, baseMin, baseMax, 0, 1f, 0, 0, 0.02f, 3f)
        };
    }
}
