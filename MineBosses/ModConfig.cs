using System;

namespace MineBosses;

/// <summary>Gameplay settings. Only the host's values matter for gate rolls and boss stats.</summary>
internal sealed class ModConfig
{
    /// <summary>Chance per broken stone (mine floors 1-119) to reveal a fog gate. Clamped to 0..1.</summary>
    public double GateSpawnChance { get; set; } = 0.003;

    /// <summary>Multiplier on every boss's base health.</summary>
    public double BossHealthMultiplier { get; set; } = 1.0;

    /// <summary>Multiplier on every boss's base damage.</summary>
    public double BossDamageMultiplier { get; set; } = 1.0;

    /// <summary>Registers the minebosses_* debug console commands.</summary>
    public bool EnableDebugCommands { get; set; }

    /// <summary>Clamps hand-edited values into usable ranges.</summary>
    public void Normalize()
    {
        this.GateSpawnChance = GateRules.ClampChance(this.GateSpawnChance);
        this.BossHealthMultiplier = double.IsNaN(this.BossHealthMultiplier) ? 1 : Math.Clamp(this.BossHealthMultiplier, 0.1, 10);
        this.BossDamageMultiplier = double.IsNaN(this.BossDamageMultiplier) ? 1 : Math.Clamp(this.BossDamageMultiplier, 0.1, 10);
    }
}
