using System;
using System.Diagnostics;
using PerformanceBundle.Core;
using StardewModdingAPI;
using StardewModdingAPI.Events;
using StardewValley;

namespace PerformanceBundle.Modules;

/// <summary>One full blocking GC per day transition and once after a save loads, while the screen is black, so less
/// garbage is left to trigger gen2 pauses during play. Only screen 0 collects (GC is process-wide), and a day-counter
/// guard stops the SaveLoaded + DayStarted pair on load from collecting twice. Not compacting: a compacting pass touches
/// every live page, which on a memory-starved device (Steam Deck, swapping) took 1 s growing to 6 s per day in field logs.
/// If one collection takes longer than <see cref="MaxPauseMs"/>, the module stops collecting for the session.</summary>
internal sealed class GcTransitionCollectModule : PerfModule
{
    /// <summary>A collection slower than this switches the module off for the session; the black screen stops hiding it.</summary>
    private const double MaxPauseMs = 1500;

    private readonly DayTransitionGuard Guard = new();
    private bool Tripped;
    private int Collections;
    private double LastMs;
    private double MaxMs;
    private double TotalMs;
    private long LastFreedBytes;

    public GcTransitionCollectModule(ModServices services) : base(services) { }

    public override string Name => "GcTransitionCollect";

    public override bool IsConfiguredOn(ModConfig config) => config.GcTransitionCollect;

    protected override void OnEnable()
    {
        var ev = this.Helper.Events.GameLoop;
        this.On<SaveLoadedEventArgs>(h => ev.SaveLoaded += h, h => ev.SaveLoaded -= h, _ => this.TryCollect("save loaded"));
        // DayStarted comes after the save is written (SCore raises Saved then DayStarted), so the save's own garbage is included.
        this.On<DayStartedEventArgs>(h => ev.DayStarted += h, h => ev.DayStarted -= h, _ => this.TryCollect("day transition"));
        this.On<ReturnedToTitleEventArgs>(h => ev.ReturnedToTitle += h, h => ev.ReturnedToTitle -= h, _ =>
        {
            if (Context.ScreenId == 0)
                this.Guard.Reset();
        });
    }

    protected override void WriteDetails(PerfReport report)
    {
        report.Add("collections", this.Collections);
        if (this.Collections > 0)
        {
            report.Add("last / avg / max pause", $"{this.LastMs:0.0} / {this.TotalMs / this.Collections:0.0} / {this.MaxMs:0.0} ms");
            report.Add("last freed", $"{this.LastFreedBytes / (1024.0 * 1024.0):0.0} MB");
        }
        if (this.Tripped)
            report.Note($"stopped for this session: a collection took over {MaxPauseMs:0} ms (memory pressure or swapping makes full GCs too slow)");
    }

    protected override void OnResetCounters()
    {
        this.Collections = 0;
        this.LastMs = this.MaxMs = this.TotalMs = 0;
        this.LastFreedBytes = 0;
    }

    private void TryCollect(string reason)
    {
        if (this.Tripped || Context.ScreenId != 0 || !this.Guard.TryClaim(Game1.Date.TotalDays))
            return;

        long before = GC.GetTotalMemory(false);
        var sw = Stopwatch.StartNew();
        GC.Collect(2, GCCollectionMode.Forced, blocking: true, compacting: false);
        sw.Stop();

        double ms = sw.Elapsed.TotalMilliseconds;
        this.Collections++;
        this.LastMs = ms;
        this.TotalMs += ms;
        this.MaxMs = Math.Max(this.MaxMs, ms);
        this.LastFreedBytes = before - GC.GetTotalMemory(false);
        if (ms > MaxPauseMs)
        {
            this.Tripped = true;
            this.Monitor.Log($"Full GC on {reason} took {ms:0} ms (over {MaxPauseMs:0} ms), so it is off for the rest of this session. Check memory/swap use.", LogLevel.Info);
            return;
        }
        this.Monitor.Log($"Full GC on {reason}: {ms:0.0} ms, freed {this.LastFreedBytes / (1024.0 * 1024.0):0.0} MB.", LogLevel.Trace);
    }
}
