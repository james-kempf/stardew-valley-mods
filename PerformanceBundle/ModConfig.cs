namespace PerformanceBundle;

/// <summary>When HandlerProfiler times handlers.</summary>
internal enum ProfileMode
{
    /// <summary>All the time while a save is loaded, for the session report (and perf_profile runs).</summary>
    Continuous,

    /// <summary>Only during perf_profile runs.</summary>
    Manual
}

/// <summary>One switch per module (defaults follow the research.md classification matrix) plus thresholds.</summary>
internal sealed class ModConfig
{
    // ---------- Real optimizations ----------

    /// <summary>Background (non-blocking) gen2 GC while a save is loaded. Process-wide, owned by the first screen.</summary>
    public bool GcLatency { get; set; } = true;

    /// <summary>One full GC per day transition and after loading a save, while the screen is black. Off by default: on a Steam Deck
    /// it paused 1-6 s per day and did not lower the gen2 count. Turns itself off for the session if a collection takes over 1.5 s.</summary>
    public bool GcTransitionCollect { get; set; }

    /// <summary>Compile location, NPC and rendering code on a low-priority background thread after launch.</summary>
    public bool PreJit { get; set; } = true;

    /// <summary>After a warp, pre-load tilesheet textures of neighboring locations into the shared content cache (off by default).</summary>
    public bool AdjacentPrewarm { get; set; }

    /// <summary>Keep decoded mod PNG files in memory so a file read by many Content Patcher patches is decoded once.</summary>
    public bool ModImageCache { get; set; } = true;

    // ---------- Fixes for other mods and the game ----------

    /// <summary>Split-screen fix for Experience Updates: one XP tracker per screen (stops false popups and log spam).</summary>
    public bool FixExperienceUpdates { get; set; } = true;

    /// <summary>Split-screen fix for Visible Fish: each player sees the fish of their own location.</summary>
    public bool FixVisibleFish { get; set; } = true;

    /// <summary>Every player can take the Spirit's Eve maze prize once per festival year.</summary>
    public bool MazeRewardForAll { get; set; } = true;

    // ---------- Diagnostics ----------

    /// <summary>Passive frame-spike, GC and warp timing log, shown by perf_report.</summary>
    public bool SpikeDiagnostics { get; set; } = true;

    /// <summary>Counts invalidated assets per minute and per warp to find Content Patcher invalidation storms.</summary>
    public bool InvalidationReport { get; set; } = true;

    /// <summary>Per-mod event handler timing: continuously while a save is loaded (ProfileMode Continuous) and through the
    /// perf_profile command.</summary>
    public bool HandlerProfiler { get; set; } = true;

    /// <summary>Continuous: time handlers whenever a save is loaded. Manual: only during perf_profile runs.</summary>
    public ProfileMode ProfileMode { get; set; } = ProfileMode.Continuous;

    /// <summary>Write the full report to Mods/PerformanceBundle/reports at each day end, every 5 minutes, on returning
    /// to title and when the game closes normally.</summary>
    public bool AutoReport { get; set; } = true;

    /// <summary>Every 30 seconds on a background thread: counts SMAPI log lines per mod (finds noisy debug logging) and samples
    /// system memory and swap (Linux). Shown in perf_report.</summary>
    public bool ResourceWatch { get; set; } = true;

    // ---------- Recommendations ----------

    /// <summary>Log the perf_env environment report once at launch (the perf_env command always works).</summary>
    public bool EnvironmentReport { get; set; } = true;

    // ---------- Thresholds ----------

    /// <summary>A frame (update to update) longer than this many milliseconds is logged as a spike.</summary>
    public int SpikeThresholdMs { get; set; } = 50;

    /// <summary>Invalidated asset names in one minute that count as an invalidation storm (logged once per minute).</summary>
    public int InvalidationStormPerMinute { get; set; } = 100;

    /// <summary>Continuous profiling turns itself off for the session if its markers cost more than this many
    /// microseconds per tick for 60 seconds in a row.</summary>
    public int ProfilerMaxOverheadUsPerTick { get; set; } = 600;

    /// <summary>Most main-thread time AdjacentPrewarm spends loading per update tick, in milliseconds.</summary>
    public int AdjacentPrewarmBudgetMs { get; set; } = 2;

    /// <summary>Most memory ModImageCache may hold, in megabytes (least recently used files are dropped first).</summary>
    public int ModImageCacheMb { get; set; } = 96;
}
