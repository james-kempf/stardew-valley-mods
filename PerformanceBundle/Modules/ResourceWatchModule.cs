using System;
using System.IO;
using System.Linq;
using System.Threading;
using PerformanceBundle.Core;
using StardewModdingAPI;

namespace PerformanceBundle.Modules;

/// <summary>Two cheap background checks, run on a timer thread every 30 seconds (nothing on the game thread):
/// <list type="bullet">
/// <item>Which mod writes the most SMAPI log lines. The new part of SMAPI-latest.txt is read from where the last pass
/// stopped and counted per source. Noisy debug logging costs file I/O and string allocation (a 660 MB log came from one mod).</item>
/// <item>System memory and swap (/proc/meminfo, Linux only): current and worst values, since heavy swapping makes
/// garbage collections and loads stall for seconds.</item>
/// </list></summary>
internal sealed class ResourceWatchModule : PerfModule
{
    private const int PeriodMs = 30_000;
    private const int ReadChunk = 1 << 20;
    private const int MaxBytesPerPass = 64 << 20;
    private const long NoisyLines = 10_000;
    private const double NoisyShare = 25;

    private readonly LogVolumeCounter Counter = new();
    private readonly object Gate = new();
    private Timer? Timer;
    private int Running;
    private string? LogPath;
    private long Offset;
    private byte[] Carry = Array.Empty<byte>();
    private int CarryLength;
    private string? LogError;
    private MemorySample? Latest;
    private long PeakSwapUsedKb;
    private long MinAvailableKb = long.MaxValue;
    private bool MemoryUnavailable;

    public ResourceWatchModule(ModServices services) : base(services) { }

    public override string Name => "ResourceWatch";

    public override bool IsConfiguredOn(ModConfig config) => config.ResourceWatch;

    public long TotalLogLines => this.Counter.Lines;

    public System.Collections.Generic.IReadOnlyList<LogSource> TopLogSources(int max) => this.Counter.Top(max);

    protected override void OnEnable()
    {
        this.LogPath = Path.Combine(Constants.DataPath, "ErrorLogs", "SMAPI-latest.txt");
        this.Timer = new Timer(_ => this.Pass(), null, 5_000, PeriodMs);
        this.OnDisableDo(this.StopTimer);
    }

    protected override void OnDisable() => this.StopTimer();

    protected override void OnResetCounters()
    {
        // Keep the read position (the file isn't re-read); only the totals restart.
        this.Counter.Clear();
        lock (this.Gate)
        {
            this.PeakSwapUsedKb = 0;
            this.MinAvailableKb = long.MaxValue;
        }
    }

    protected override void WriteDetails(PerfReport report)
    {
        MemorySample? now;
        long peakSwap, minAvailable;
        lock (this.Gate)
        {
            now = this.Latest;
            peakSwap = this.PeakSwapUsedKb;
            minAvailable = this.MinAvailableKb;
        }

        if (now == null)
            report.Add("memory", this.MemoryUnavailable ? "not available on this platform (needs /proc/meminfo)" : "no sample yet");
        else
        {
            report.Add("memory now", $"{MemorySample.Mb(now.TotalKb - now.AvailableKb)} MB used of {MemorySample.Mb(now.TotalKb)} MB, {MemorySample.Mb(now.AvailableKb)} MB available ({now.AvailablePercent:0}%)");
            report.Add("swap now / worst", $"{MemorySample.Mb(now.SwapUsedKb)} MB / {MemorySample.Mb(peakSwap)} MB used of {MemorySample.Mb(now.SwapTotalKb)} MB");
            report.Add("least memory available", $"{MemorySample.Mb(minAvailable)} MB");
            if (peakSwap > MemoryAdvice.SwapWarnKb)
                report.Note("Swap was in use: memory pages the game needs get moved to disk, which shows up as 1 to several second stalls and long GC pauses. Fewer mods, or closing other programs, lowers it.");
        }

        long lines = this.Counter.Lines;
        if (this.LogError != null)
            report.Add("log", $"couldn't read {this.LogPath}: {this.LogError}");
        else if (lines == 0)
            report.Add("log", "no lines counted yet");
        else
        {
            report.Add("log lines", $"{lines} ({this.Counter.Bytes / (1024.0 * 1024.0):0.0} MB)");
            var top = this.Counter.Top(8);
            foreach (LogSource s in top)
                report.Add($"  {s.Name}", $"{s.Lines} lines ({100.0 * s.Lines / lines:0}%), {s.Bytes / (1024.0 * 1024.0):0.0} MB");
            foreach (LogSource s in top.Where(s => s.Lines >= NoisyLines && 100.0 * s.Lines / lines >= NoisyShare))
                report.Note($"[!] {s.Name} wrote {s.Lines} lines ({100.0 * s.Lines / lines:0}% of the log). Heavy logging costs file writes and memory churn; look in that mod's config for a debug or verbose option and turn it off.");
        }
    }

    private void StopTimer()
    {
        Timer? t = Interlocked.Exchange(ref this.Timer, null);
        t?.Dispose();
    }

    /// <summary>Timer thread. Never throws; skips a pass if the last one is still running.</summary>
    private void Pass()
    {
        if (Interlocked.Exchange(ref this.Running, 1) == 1)
            return;
        try
        {
            this.SampleMemory();
            this.ReadLog();
        }
        catch (Exception ex)
        {
            this.LogError = ex.Message;
        }
        finally
        {
            Interlocked.Exchange(ref this.Running, 0);
        }
    }

    private void SampleMemory()
    {
        MemorySample? sample = MemorySample.ReadSystem();
        if (sample == null)
        {
            this.MemoryUnavailable = true;
            return;
        }
        lock (this.Gate)
        {
            this.Latest = sample;
            this.PeakSwapUsedKb = Math.Max(this.PeakSwapUsedKb, sample.SwapUsedKb);
            this.MinAvailableKb = Math.Min(this.MinAvailableKb, sample.AvailableKb);
        }
    }

    private void ReadLog()
    {
        string? path = this.LogPath;
        if (path == null || !File.Exists(path))
            return;

        using var stream = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete);
        if (stream.Length < this.Offset)
        {
            this.Offset = 0; // the log was replaced
            this.CarryLength = 0;
        }
        stream.Seek(this.Offset, SeekOrigin.Begin);
        this.LogError = null;

        var buffer = new byte[ReadChunk];
        long budget = MaxBytesPerPass;
        while (budget > 0)
        {
            int read = stream.Read(buffer, 0, buffer.Length);
            if (read <= 0)
                break;
            budget -= read;
            this.Offset += read;
            this.Consume(buffer, read);
        }
    }

    /// <summary>Split the chunk into lines, joining a partial line left from the previous chunk.</summary>
    private void Consume(byte[] buffer, int length)
    {
        int start = 0;
        for (int i = 0; i < length; i++)
        {
            if (buffer[i] != (byte)'\n')
                continue;
            if (this.CarryLength > 0)
            {
                int total = this.CarryLength + (i - start);
                var joined = new byte[total];
                Buffer.BlockCopy(this.Carry, 0, joined, 0, this.CarryLength);
                Buffer.BlockCopy(buffer, start, joined, this.CarryLength, i - start);
                this.CarryLength = 0;
                this.Counter.AddLine(joined, total + 1);
            }
            else
                this.Counter.AddLine(new ReadOnlySpan<byte>(buffer, start, i - start), i - start + 1);
            start = i + 1;
        }

        int left = length - start;
        if (left <= 0)
            return;
        if (this.Carry.Length < this.CarryLength + left)
            Array.Resize(ref this.Carry, Math.Max(this.CarryLength + left, this.Carry.Length * 2));
        Buffer.BlockCopy(buffer, start, this.Carry, this.CarryLength, left);
        this.CarryLength += left;
    }
}
