using System.Collections.Generic;
using System.Linq;

namespace MineBosses;

// Pure protocol types: no StardewValley/SMAPI types (plan reviewer note W1).

/// <summary>ModMessage type strings (plan shared_context protocol).</summary>
internal static class MessageType
{
    // client -> host
    public const string JoinRequest = "JoinRequest";
    public const string ParticipantLeft = "ParticipantLeft";
    /// <summary>A farmhand or split-screen screen saw the boss die locally (the host may see the removal with stale health).</summary>
    public const string BossKillReport = "BossKillReport";

    // host -> requester (broadcast; each screen filters on PlayerId and RequestId)
    public const string JoinAck = "JoinAck";
    public const string JoinDenied = "JoinDenied";

    // host -> all
    public const string AoeStrike = "AoeStrike";
    public const string BossDefeated = "BossDefeated";
    public const string FightReset = "FightReset";
    public const string FightStateSnapshot = "FightStateSnapshot";

    public static bool IsFromHost(string type) => type is JoinAck or JoinDenied or AoeStrike or BossDefeated or FightReset or FightStateSnapshot;
    public static bool IsToHost(string type) => type is JoinRequest or ParticipantLeft or BossKillReport;
}

/// <summary>One payload class for every message type, so a single Broadcast helper carries them all. Unused fields stay default.</summary>
internal sealed class MineBossMessage
{
    public string Type { get; set; } = "";
    /// <summary>Unique per message: the inbox and every screen dedupe on it (D12).</summary>
    public string EventId { get; set; } = "";
    /// <summary>Requester (JoinRequest/JoinAck/JoinDenied), leaver (ParticipantLeft) or reporter (BossKillReport).</summary>
    public long PlayerId { get; set; }
    public string RequestId { get; set; } = "";
    public string Band { get; set; } = "";
    public string FightId { get; set; } = "";
    public int GateLevel { get; set; }
    /// <summary>JoinRequest: the gate used. JoinAck: the gate to return next to (-1 for a debug fight).</summary>
    public int GateX { get; set; }
    public int GateY { get; set; }
    /// <summary>JoinAck: the fight's origin floor, the client's exit fallback (D6).</summary>
    public int OriginMineLevel { get; set; }
    public string Reason { get; set; } = "";
    /// <summary>FightStateSnapshot: whether the band's fight is running.</summary>
    public bool Active { get; set; }
    /// <summary>FightStateSnapshot: host revision; a screen ignores a snapshot older than the one it holds.</summary>
    public long Revision { get; set; }
    /// <summary>FightStateSnapshot: pending and confirmed participants. BossDefeated: soul recipients.</summary>
    public List<long> ParticipantIds { get; set; } = new();
    /// <summary>AoeStrike: strike centre in world pixels.</summary>
    public float CenterX { get; set; }
    public float CenterY { get; set; }
    /// <summary>AoeStrike: radius in world pixels.</summary>
    public float Radius { get; set; }
    /// <summary>AoeStrike: damage to a player inside the radius at impact.</summary>
    public int Damage { get; set; }
    /// <summary>AoeStrike: telegraph length before impact, in ticks (1/60 s), timed on each screen from receipt.</summary>
    public int DelayTicks { get; set; }
    /// <summary>AoeStrike: debuff for a player hit ("chill"), or empty.</summary>
    public string Debuff { get; set; } = "";
}

/// <summary>Static store of messages for every local screen, in arrival order, deduped by EventId (D12).</summary>
/// <remarks>SendMessage doesn't deliver to the sender, and split-screen screens may or may not get a copy, so every
/// message is put here too. An id is accepted once, even after it is purged. Game-independent: the caller passes the clock.</remarks>
internal sealed class MessageInbox
{
    private readonly List<(MineBossMessage Msg, long AddedMs)> Entries = new();
    /// <summary>Ids of the messages in <see cref="Entries"/>.</summary>
    private readonly HashSet<string> LiveIds = new();
    /// <summary>Every accepted id; kept past purge so a late duplicate isn't replayed.</summary>
    private readonly HashSet<string> KnownIds = new();
    /// <summary>Known ids in add order with their add time (the clock is monotonic), so trimming pops from the front.</summary>
    private readonly Queue<(string Id, long AddedMs)> KnownOrder = new();

    public bool TryAdd(MineBossMessage msg, long nowMs)
    {
        if (string.IsNullOrEmpty(msg.EventId) || !this.KnownIds.Add(msg.EventId))
            return false;
        this.KnownOrder.Enqueue((msg.EventId, nowMs));
        this.Entries.Add((msg, nowMs));
        this.LiveIds.Add(msg.EventId);
        return true;
    }

    /// <summary>Copy of the live messages in arrival order, so handlers can add messages while the caller iterates.</summary>
    public List<MineBossMessage> Snapshot() => this.Entries.Select(e => e.Msg).ToList();

    public bool Contains(string eventId) => this.LiveIds.Contains(eventId);

    /// <summary>Drops live messages older than <paramref name="maxAgeMs"/> and known ids older than <paramref name="knownIdMs"/>.</summary>
    public void Purge(long nowMs, long maxAgeMs, long knownIdMs)
    {
        this.Entries.RemoveAll(e =>
        {
            bool old = nowMs - e.AddedMs >= maxAgeMs;
            if (old)
                this.LiveIds.Remove(e.Msg.EventId);
            return old;
        });
        while (this.KnownOrder.TryPeek(out var known) && nowMs - known.AddedMs >= knownIdMs && !this.LiveIds.Contains(known.Id))
        {
            this.KnownOrder.Dequeue();
            this.KnownIds.Remove(known.Id);
        }
    }

    /// <summary>Forgets the ids of purged messages (called at day start); live messages stay deduped.</summary>
    public void ForgetPurgedIds()
    {
        this.KnownIds.IntersectWith(this.LiveIds);
        int n = this.KnownOrder.Count;
        for (int i = 0; i < n; i++)
        {
            var known = this.KnownOrder.Dequeue();
            if (this.LiveIds.Contains(known.Id))
                this.KnownOrder.Enqueue(known);
        }
    }

    public void Clear()
    {
        this.Entries.Clear();
        this.LiveIds.Clear();
        this.KnownIds.Clear();
        this.KnownOrder.Clear();
    }
}
