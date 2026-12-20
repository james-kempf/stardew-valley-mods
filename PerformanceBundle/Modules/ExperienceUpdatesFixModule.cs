using System.Reflection;
using System.Threading;
using HarmonyLib;
using StardewModdingAPI.Utilities;

namespace PerformanceBundle.Modules;

/// <summary>Fixes Experience Updates (Quipex.ExperienceUpdates) in split-screen.
///
/// That mod keeps one ExperienceCalculator (with the last-seen XP of each skill) for all screens. Each screen's
/// RenderedHud compares its own player's XP with the other player's last values, so every frame it "finds" a gain:
/// it shows false "+N / -N" popups and writes 10 Debug log lines per frame (1.6 million lines in an hour on a Steam
/// Deck). Its private ModEntry.Calculator() returns the <c>calculator</c> field, creating it when null. Around each
/// call this puts the current screen's calculator in that field (null the first time, so the mod creates one with
/// its own monitor) and stores what the call returned for that screen. Main thread only, like the mod's handlers.</summary>
internal sealed class ExperienceUpdatesFixModule : HarmonyFixModule
{
    private static volatile ExperienceUpdatesFixModule? Active;
    private static FieldInfo? CalculatorField;

    private readonly PerScreen<object?> Calculators = new();
    private long Created;

    public ExperienceUpdatesFixModule(ModServices services) : base(services) { }

    public override string Name => "FixExperienceUpdates";

    protected override string? RequiredModId => "Quipex.ExperienceUpdates";

    public override bool IsConfiguredOn(ModConfig config) => config.FixExperienceUpdates;

    protected override string? ApplyPatches()
    {
        MethodInfo? target = AccessTools.Method("ExperienceUpdates.ModEntry:Calculator");
        FieldInfo? field = AccessTools.Field(AccessTools.TypeByName("ExperienceUpdates.ModEntry"), "calculator");
        if (target == null || field == null || field.FieldType != target.ReturnType || field.FieldType.IsValueType)
            return "ExperienceUpdates.ModEntry.Calculator() or its calculator field";
        CalculatorField = field;
        this.Patch(target, prefix: nameof(Prefix), postfix: nameof(Postfix));
        return null;
    }

    protected override void OnPatched() => Active = this;

    protected override void OnUnpatched()
    {
        Active = null;
        this.Calculators.ResetAllScreens();
    }

    protected override void WriteFixDetails(PerfReport report) => report.Add("per-screen calculators created", Interlocked.Read(ref this.Created));

    /// <summary>Put this screen's calculator (or null, so the mod creates one) in the shared field.</summary>
    private static void Prefix(object __instance)
    {
        if (Active is ExperienceUpdatesFixModule self && CalculatorField != null)
            CalculatorField.SetValue(__instance, self.Calculators.Value);
    }

    /// <summary>Remember the calculator the mod created for this screen.</summary>
    private static void Postfix(object __instance)
    {
        if (Active is not ExperienceUpdatesFixModule self || CalculatorField == null || self.Calculators.Value != null)
            return;
        object? created = CalculatorField.GetValue(__instance);
        if (created != null)
        {
            self.Calculators.Value = created;
            Interlocked.Increment(ref self.Created);
        }
    }
}
