using System;
using System.Collections.Generic;
using System.Diagnostics;
using StardewModdingAPI;
using StardewModdingAPI.Events;
using StardewModdingAPI.Utilities;
using StardewValley;

namespace MineBosses;

/// <summary>Message delivery for every screen (D12): one Broadcast helper, a static inbox, and per-screen dedupe.</summary>
internal sealed class Messenger
{
    private const long MaxAgeMs = 30_000;
    /// <summary>How long a purged id still blocks a late duplicate copy.</summary>
    private const long KnownIdMs = 30_000;

    // Static, not PerScreen: every split-screen screen must see every message, whichever screen raised
    // ModMessageReceived and whether or not SMAPI also delivers to other local screens. The inbox stores an id once.
    private static readonly MessageInbox Inbox = new();
    /// <summary>Monotonic clock shared by all screens (Game1 tick counters are per screen in split-screen).</summary>
    private static readonly Stopwatch Clock = Stopwatch.StartNew();

    /// <summary>Message ids this screen already handled.</summary>
    private readonly PerScreen<HashSet<string>> Handled = new(() => new HashSet<string>());
    private readonly IModHelper Helper;
    private readonly string ModId;

    public static long NowMs => Clock.ElapsedMilliseconds;

    public static string NewId() => Guid.NewGuid().ToString("N");

    public Messenger(IModHelper helper, string modId)
    {
        this.Helper = helper;
        this.ModId = modId;
    }

    /// <summary>The single send path for every message (host broadcasts and client requests alike): the static inbox
    /// reaches all local screens, including the sender's own, and SendMessage reaches remote peers.</summary>
    public void Broadcast(MineBossMessage msg)
    {
        if (string.IsNullOrEmpty(msg.EventId))
            msg.EventId = NewId();
        Inbox.TryAdd(msg, NowMs);
        // Requests to the host go only to the host; host events go to every peer.
        long[]? playerIds = MessageType.IsToHost(msg.Type) && Game1.MasterPlayer is { } host ? new[] { host.UniqueMultiplayerID } : null;
        this.Helper.Multiplayer.SendMessage(msg, msg.Type, new[] { this.ModId }, playerIds);
    }

    public void OnModMessageReceived(object? sender, ModMessageReceivedEventArgs e)
    {
        if (e.FromModID != this.ModId)
            return;
        MineBossMessage msg = e.ReadAs<MineBossMessage>();
        msg.Type = e.Type;
        // Only the host may send host events; a client may only speak for itself.
        if (MessageType.IsFromHost(e.Type) && e.FromPlayerID != Game1.MasterPlayer?.UniqueMultiplayerID)
            return;
        if (MessageType.IsToHost(e.Type) && msg.PlayerId != e.FromPlayerID)
            return;
        if (!MessageType.IsFromHost(e.Type) && !MessageType.IsToHost(e.Type))
            return;
        Inbox.TryAdd(msg, NowMs);
    }

    /// <summary>Hands this screen every message it hasn't handled yet, in arrival order. Call from UpdateTicked.</summary>
    public void Drain(Action<MineBossMessage> handle)
    {
        Inbox.Purge(NowMs, MaxAgeMs, KnownIdMs);
        HashSet<string> handled = this.Handled.Value;
        handled.RemoveWhere(id => !Inbox.Contains(id)); // purged ids can't come back (the inbox remembers them for KnownIdMs)
        foreach (MineBossMessage msg in Inbox.Snapshot())
        {
            if (handled.Add(msg.EventId))
                handle(msg);
        }
    }

    /// <summary>Day start: drop the remembered ids of purged messages.</summary>
    public void OnDayStarted() => Inbox.ForgetPurgedIds();

    public void Reset()
    {
        // The inbox is shared by every screen, so only the main screen clears it.
        if (Context.ScreenId == 0)
            Inbox.Clear();
        this.Handled.ResetAllScreens();
    }
}
