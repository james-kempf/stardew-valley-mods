using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;

namespace PerformanceBundle.Core;

internal sealed record LogSource(string Name, long Lines, long Bytes);

/// <summary>Counts SMAPI log lines and bytes per source (the name in "[12:00:00 DEBUG Name] text"; a "screen_N " prefix
/// is dropped so split-screen output counts toward the mod). Continuation lines of a multi-line message count toward
/// the source above them. Thread-safe: the worker thread feeds it, the main thread reads snapshots.</summary>
internal sealed class LogVolumeCounter
{
    private readonly object Gate = new();
    private readonly Dictionary<string, (long Lines, long Bytes)> Sources = new(StringComparer.Ordinal);
    private static readonly byte[] ScreenPrefix = Encoding.ASCII.GetBytes("screen_");
    private string Current = "SMAPI";
    private long TotalLines;
    private long TotalBytes;

    public long Lines { get { lock (this.Gate) return this.TotalLines; } }
    public long Bytes { get { lock (this.Gate) return this.TotalBytes; } }

    /// <summary>Add one line (without its newline); <paramref name="byteCount"/> includes the newline.</summary>
    public void AddLine(ReadOnlySpan<byte> line, int byteCount)
    {
        string? source = ParseSource(line);
        lock (this.Gate)
        {
            if (source != null)
                this.Current = source;
            this.Sources.TryGetValue(this.Current, out var v);
            this.Sources[this.Current] = (v.Lines + (source != null ? 1 : 0), v.Bytes + byteCount);
            if (source != null)
                this.TotalLines++;
            this.TotalBytes += byteCount;
        }
    }

    public List<LogSource> Top(int max)
    {
        lock (this.Gate)
            return this.Sources.Select(p => new LogSource(p.Key, p.Value.Lines, p.Value.Bytes))
                .Where(s => s.Lines > 0)
                .OrderByDescending(s => s.Lines).ThenBy(s => s.Name, StringComparer.OrdinalIgnoreCase)
                .Take(max).ToList();
    }

    public void Clear()
    {
        lock (this.Gate)
        {
            this.Sources.Clear();
            this.Current = "SMAPI";
            this.TotalLines = this.TotalBytes = 0;
        }
    }

    /// <summary>The source name of a log line, or null if it isn't a "[time LEVEL name] text" line.</summary>
    internal static string? ParseSource(ReadOnlySpan<byte> line)
    {
        if (line.Length < 12 || line[0] != (byte)'[')
            return null;
        int close = line.IndexOf((byte)']');
        if (close < 0)
            return null;
        ReadOnlySpan<byte> head = line.Slice(1, close - 1);
        int sp1 = head.IndexOf((byte)' ');
        if (sp1 < 0)
            return null;
        ReadOnlySpan<byte> rest = head.Slice(sp1 + 1);
        int sp2 = rest.IndexOf((byte)' ');
        if (sp2 < 0)
            return null;
        ReadOnlySpan<byte> name = rest.Slice(sp2 + 1);
        // "screen_1 Mod Name"
        if (name.Length > 8 && name.StartsWith(ScreenPrefix))
        {
            int sp3 = name.IndexOf((byte)' ');
            if (sp3 > 0)
                name = name.Slice(sp3 + 1);
        }
        return name.Length == 0 ? null : Encoding.UTF8.GetString(name);
    }
}
