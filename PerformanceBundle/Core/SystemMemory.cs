using System;
using System.Globalization;
using System.IO;

namespace PerformanceBundle.Core;

/// <summary>System memory and swap in kilobytes, from /proc/meminfo (Linux only).</summary>
internal sealed record MemorySample(long TotalKb, long AvailableKb, long SwapTotalKb, long SwapFreeKb)
{
    public long SwapUsedKb => Math.Max(0, this.SwapTotalKb - this.SwapFreeKb);

    public double AvailablePercent => this.TotalKb > 0 ? 100.0 * this.AvailableKb / this.TotalKb : 100;

    public static string Mb(long kb) => $"{kb / 1024.0:0}";

    /// <summary>Parse /proc/meminfo text. Null if MemTotal or MemAvailable is missing.</summary>
    public static MemorySample? Parse(string text)
    {
        long total = -1, available = -1, swapTotal = 0, swapFree = 0;
        foreach (string line in text.Split('\n'))
        {
            int colon = line.IndexOf(':');
            if (colon <= 0)
                continue;
            string key = line.Substring(0, colon);
            if (key is not ("MemTotal" or "MemAvailable" or "SwapTotal" or "SwapFree"))
                continue;
            string[] parts = line.Substring(colon + 1).Split(' ', StringSplitOptions.RemoveEmptyEntries);
            if (parts.Length == 0 || !long.TryParse(parts[0], NumberStyles.None, CultureInfo.InvariantCulture, out long kb))
                continue;
            switch (key)
            {
                case "MemTotal": total = kb; break;
                case "MemAvailable": available = kb; break;
                case "SwapTotal": swapTotal = kb; break;
                case "SwapFree": swapFree = kb; break;
            }
        }
        return total < 0 || available < 0 ? null : new MemorySample(total, available, swapTotal, swapFree);
    }

    /// <summary>Read the live values, or null where /proc/meminfo doesn't exist (Windows, macOS) or can't be read.</summary>
    public static MemorySample? ReadSystem(string path = "/proc/meminfo")
    {
        try
        {
            return File.Exists(path) ? Parse(File.ReadAllText(path)) : null;
        }
        catch (Exception)
        {
            return null;
        }
    }
}
