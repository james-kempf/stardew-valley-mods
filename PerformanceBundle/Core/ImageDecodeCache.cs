using System;
using System.Collections.Generic;
using Microsoft.Xna.Framework;

namespace PerformanceBundle.Core;

/// <summary>Identifies one version of a PNG file: a changed size or write time is a different key, so an edited file
/// (for example during <c>patch reload</c>) is decoded again.</summary>
internal readonly record struct ImageFileKey(string FullPath, long Length, long LastWriteUtcTicks);

/// <summary>Thread-safe LRU cache of decoded image pixels with a byte budget. Callers always get their own copy of the
/// pixels, so a caller that changes its array can't change what the cache holds or what other callers get.</summary>
internal sealed class ImageDecodeCache
{
    private const int BytesPerPixel = 4;

    private sealed record Entry(ImageFileKey Key, int Width, int Height, Color[] Pixels)
    {
        public long Bytes => (long)this.Pixels.Length * BytesPerPixel;
    }

    private readonly object Sync = new();
    private readonly Dictionary<string, LinkedListNode<Entry>> ByPath = new(StringComparer.Ordinal);
    private readonly LinkedList<Entry> Lru = new();
    private long BudgetBytes;

    public ImageDecodeCache(long budgetBytes) => this.BudgetBytes = Math.Max(0, budgetBytes);

    public long Hits { get; private set; }
    public long Misses { get; private set; }
    public long Evictions { get; private set; }
    public long BytesHeld { get; private set; }

    /// <summary>Decode time of the misses, in stopwatch ticks, to estimate the time saved by hits.</summary>
    public long MissDecodeTicks { get; private set; }

    /// <summary>Pixels decoded by the misses, to estimate the time saved by hits.</summary>
    public long MissPixels { get; private set; }

    /// <summary>Pixels served from the cache.</summary>
    public long HitPixels { get; private set; }

    public int Count
    {
        get { lock (this.Sync) return this.ByPath.Count; }
    }

    public long Budget
    {
        get { lock (this.Sync) return this.BudgetBytes; }
    }

    public void SetBudget(long budgetBytes)
    {
        lock (this.Sync)
        {
            this.BudgetBytes = Math.Max(0, budgetBytes);
            this.TrimLocked();
        }
    }

    /// <summary>Get a copy of the cached pixels for this exact file version.</summary>
    public bool TryGet(ImageFileKey key, out int width, out int height, out Color[] pixels)
    {
        lock (this.Sync)
        {
            if (this.ByPath.TryGetValue(key.FullPath, out LinkedListNode<Entry>? node) && node.Value.Key == key)
            {
                this.Lru.Remove(node);
                this.Lru.AddFirst(node);
                this.Hits++;
                this.HitPixels += node.Value.Pixels.Length;
                width = node.Value.Width;
                height = node.Value.Height;
                pixels = (Color[])node.Value.Pixels.Clone();
                return true;
            }
        }
        width = height = 0;
        pixels = Array.Empty<Color>();
        return false;
    }

    /// <summary>Store a copy of freshly decoded pixels (a miss). Replaces an older version of the same file. An image
    /// larger than the whole budget is counted but not stored.</summary>
    public void Add(ImageFileKey key, int width, int height, Color[] pixels, long decodeTicks)
    {
        lock (this.Sync)
        {
            this.Misses++;
            this.MissDecodeTicks += decodeTicks;
            this.MissPixels += pixels.Length;

            if (this.ByPath.TryGetValue(key.FullPath, out LinkedListNode<Entry>? old))
                this.RemoveLocked(old);

            long bytes = (long)pixels.Length * BytesPerPixel;
            if (bytes == 0 || bytes > this.BudgetBytes)
                return;

            var node = new LinkedListNode<Entry>(new Entry(key, width, height, (Color[])pixels.Clone()));
            this.Lru.AddFirst(node);
            this.ByPath[key.FullPath] = node;
            this.BytesHeld += bytes;
            this.TrimLocked();
        }
    }

    public void Clear()
    {
        lock (this.Sync)
        {
            this.ByPath.Clear();
            this.Lru.Clear();
            this.BytesHeld = 0;
        }
    }

    public void ResetCounters()
    {
        lock (this.Sync)
            this.Hits = this.Misses = this.Evictions = this.MissDecodeTicks = this.MissPixels = this.HitPixels = 0;
    }

    private void TrimLocked()
    {
        while (this.BytesHeld > this.BudgetBytes && this.Lru.Last is LinkedListNode<Entry> last)
        {
            this.RemoveLocked(last);
            this.Evictions++;
        }
    }

    private void RemoveLocked(LinkedListNode<Entry> node)
    {
        this.Lru.Remove(node);
        this.ByPath.Remove(node.Value.Key.FullPath);
        this.BytesHeld -= node.Value.Bytes;
    }
}
