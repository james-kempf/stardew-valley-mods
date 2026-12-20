using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using HarmonyLib;
using Microsoft.Xna.Framework;
using PerformanceBundle.Core;
using StardewModdingAPI;

namespace PerformanceBundle.Modules;

/// <summary>Keeps decoded mod PNG files in memory, so a file that many patches read is decoded once instead of once
/// per patch.
///
/// SMAPI never caches mod content, and Content Patcher loads an EditImage patch's FromFile each time the patch is
/// applied. A retexture pack with dozens of EditImage patches reading regions of the same big PNG therefore decodes
/// that file dozens of times each time the target asset is rebuilt. When another pack makes that asset change on
/// every warp (Stardew Valley Expanded's winter snow overlay uses the IsOutdoors token), each indoor/outdoor warp in
/// winter froze the game for 3 to 4 seconds on a Steam Deck.
///
/// Patches SMAPI's ModContentManager.LoadRawImageData(FileInfo, bool), which SMAPI documents as kept separate "to
/// let framework mods intercept the data before it's loaded". Entries are keyed by full path, size and write time
/// and kept within a byte budget (least recently used first out). Every caller gets its own copy of the pixels.</summary>
internal sealed class ModImageCacheModule : PerfModule
{
    private const string TargetTypeName = "StardewModdingAPI.Framework.ContentManagers.ModContentManager";
    private const string TargetMethodName = "LoadRawImageData";

    /// <summary>The enabled module, read by the static Harmony patch methods. Null when off.</summary>
    private static volatile ModImageCacheModule? Active;

    private readonly ImageDecodeCache Cache;
    private Harmony? HarmonyInstance;
    private MethodInfo? Target;
    private long PatchErrors;

    public ModImageCacheModule(ModServices services) : base(services)
    {
        this.Cache = new ImageDecodeCache(BudgetBytes(services.GetConfig()));
    }

    public override string Name => "ModImageCache";

    public override bool IsConfiguredOn(ModConfig config) => config.ModImageCache;

    /// <summary>Apply a changed budget from the config menu.</summary>
    public void ApplyBudget(ModConfig config) => this.Cache.SetBudget(BudgetBytes(config));

    protected override void OnEnable()
    {
        this.Cache.SetBudget(BudgetBytes(this.S.GetConfig()));
        this.Target ??= FindTarget();
        if (this.Target == null)
        {
            this.Monitor.Log($"{this.Name} does nothing: SMAPI's {TargetTypeName}.{TargetMethodName}(FileInfo, bool) wasn't found "
                + $"(checked against SMAPI 4.5.2; this is SMAPI {Constants.ApiVersion}).", LogLevel.Warn);
            return;
        }

        this.HarmonyInstance ??= new Harmony(this.Helper.ModRegistry.ModID + ".ModImageCache");
        this.HarmonyInstance.Patch(this.Target,
            prefix: new HarmonyMethod(typeof(ModImageCacheModule), nameof(Prefix)),
            postfix: new HarmonyMethod(typeof(ModImageCacheModule), nameof(Postfix)));
        Active = this;
    }

    protected override void OnDisable()
    {
        Active = null;
        if (this.Target != null && this.HarmonyInstance != null)
            this.HarmonyInstance.Unpatch(this.Target, HarmonyPatchType.All, this.HarmonyInstance.Id);
        this.Cache.Clear();
    }

    protected override void WriteDetails(PerfReport report)
    {
        ImageDecodeCache c = this.Cache;
        report.Add("patched", Active == this ? $"{TargetMethodName} (SMAPI mod PNG loads)" : "no");
        report.Add("hits / misses", $"{c.Hits} / {c.Misses}");
        report.Add("cached files", $"{c.Count}, {c.BytesHeld / (1024.0 * 1024):0.0} of {c.Budget / (1024.0 * 1024):0} MB ({c.Evictions} evicted)");
        if (c.MissPixels > 0)
        {
            double msPerMegapixel = c.MissDecodeTicks * 1000.0 / Stopwatch.Frequency / (c.MissPixels / 1_000_000.0);
            report.Add("decode time", $"{msPerMegapixel:0.0} ms per megapixel; estimated saved by hits: {msPerMegapixel * c.HitPixels / 1_000_000.0 / 1000:0.0} s");
        }
        if (this.PatchErrors > 0)
            report.Add("errors (load passed through uncached)", this.PatchErrors);
    }

    protected override void OnResetCounters() => this.Cache.ResetCounters();

    private static long BudgetBytes(ModConfig config) => Math.Clamp(config.ModImageCacheMb, 0, 2048) * 1024L * 1024L;

    private static MethodInfo? FindTarget()
    {
        Type? type = typeof(IModHelper).Assembly.GetType(TargetTypeName);
        MethodInfo? method = type?.GetMethod(TargetMethodName, BindingFlags.Instance | BindingFlags.NonPublic | BindingFlags.Public,
            binder: null, types: new[] { typeof(FileInfo), typeof(bool) }, modifiers: null);
        return method != null && typeof(IRawTextureData).IsAssignableFrom(method.ReturnType) ? method : null;
    }

    /// <summary>Per call: the cache key and start time of a miss, or null when the call isn't cached.</summary>
    private sealed class MissState
    {
        public ImageFileKey Key;
        public long Start;
    }

    /// <summary>Any thread. Serve a cached copy and skip the decode, or note a miss for <see cref="Postfix"/>.</summary>
    private static bool Prefix(FileInfo file, ref IRawTextureData __result, out MissState? __state)
    {
        __state = null;
        ModImageCacheModule? self = Active;
        if (self == null)
            return true;
        try
        {
            file.Refresh();
            if (!file.Exists)
                return true;
            var key = new ImageFileKey(file.FullName, file.Length, file.LastWriteTimeUtc.Ticks);
            if (self.Cache.TryGet(key, out int width, out int height, out Color[] pixels))
            {
                __result = new CachedRawTextureData(width, height, pixels);
                return false;
            }
            __state = new MissState { Key = key, Start = Stopwatch.GetTimestamp() };
        }
        catch (Exception ex)
        {
            self.OnPatchError(ex);
        }
        return true;
    }

    /// <summary>Any thread. Store what SMAPI decoded on a miss.</summary>
    private static void Postfix(IRawTextureData __result, MissState? __state)
    {
        if (__state == null || Active is not ModImageCacheModule self || __result?.Data == null)
            return;
        try
        {
            self.Cache.Add(__state.Key, __result.Width, __result.Height, __result.Data, Stopwatch.GetTimestamp() - __state.Start);
        }
        catch (Exception ex)
        {
            self.OnPatchError(ex);
        }
    }

    private void OnPatchError(Exception ex)
    {
        if (System.Threading.Interlocked.Increment(ref this.PatchErrors) == 1)
            this.Monitor.Log($"{this.Name}: a PNG load went through uncached after an error (logged once):\n{ex}", LogLevel.Trace);
    }

    private sealed class CachedRawTextureData : IRawTextureData
    {
        public CachedRawTextureData(int width, int height, Color[] data)
        {
            this.Width = width;
            this.Height = height;
            this.Data = data;
        }

        public int Width { get; }
        public int Height { get; }
        public Color[] Data { get; }
    }
}
