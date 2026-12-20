using System.Collections.Generic;
using System.Reflection;
using HarmonyLib;
using StardewModdingAPI;

namespace PerformanceBundle.Modules;

/// <summary>Base for modules that fix another mod or the game with Harmony patches. Patches are applied in
/// <see cref="OnEnable"/> and removed again on Disable, so the config switch works mid-session. When
/// <see cref="RequiredModId"/> is set and that mod isn't installed, the module does nothing.</summary>
internal abstract class HarmonyFixModule : PerfModule
{
    private readonly List<MethodBase> Patched = new();
    private Harmony? HarmonyInstance;

    protected HarmonyFixModule(ModServices services) : base(services) { }

    /// <summary>The mod this fix is for, or null for a game fix.</summary>
    protected abstract string? RequiredModId { get; }

    /// <summary>Why the module is inactive, for the report (null when its patches are in place).</summary>
    protected string? InactiveReason { get; private set; }

    protected sealed override void OnEnable()
    {
        if (this.RequiredModId != null && !this.Helper.ModRegistry.IsLoaded(this.RequiredModId))
        {
            this.InactiveReason = $"{this.RequiredModId} isn't installed";
            return;
        }
        this.HarmonyInstance ??= new Harmony($"{this.Helper.ModRegistry.ModID}.{this.Name}");
        string? missing = this.ApplyPatches();
        if (missing != null)
        {
            this.RemovePatches();
            this.InactiveReason = $"{missing} wasn't found (the mod or game may have been updated)";
            this.Monitor.Log($"{this.Name} does nothing: {this.InactiveReason}.", LogLevel.Warn);
            return;
        }
        this.InactiveReason = null;
        this.OnPatched();
    }

    protected sealed override void OnDisable()
    {
        this.RemovePatches();
        this.OnUnpatched();
    }

    protected override void WriteDetails(PerfReport report)
    {
        report.Add("patched", this.InactiveReason == null && this.Patched.Count > 0 ? $"{this.Patched.Count} method(s)" : $"no ({this.InactiveReason ?? "off"})");
        this.WriteFixDetails(report);
    }

    /// <summary>Apply every patch with <see cref="Patch"/>. Returns the name of a missing target, or null.</summary>
    protected abstract string? ApplyPatches();

    /// <summary>After all patches are in place.</summary>
    protected virtual void OnPatched() { }

    /// <summary>After the patches are removed; clear static state the patch methods read.</summary>
    protected virtual void OnUnpatched() { }

    protected virtual void WriteFixDetails(PerfReport report) { }

    protected void Patch(MethodBase target, string? prefix = null, string? postfix = null)
    {
        this.HarmonyInstance!.Patch(target,
            prefix: prefix != null ? new HarmonyMethod(this.GetType(), prefix) : null,
            postfix: postfix != null ? new HarmonyMethod(this.GetType(), postfix) : null);
        this.Patched.Add(target);
    }

    private void RemovePatches()
    {
        if (this.HarmonyInstance == null)
            return;
        foreach (MethodBase method in this.Patched)
            this.HarmonyInstance.Unpatch(method, HarmonyPatchType.All, this.HarmonyInstance.Id);
        this.Patched.Clear();
    }
}
