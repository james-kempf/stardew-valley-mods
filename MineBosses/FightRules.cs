using System;
using System.Collections.Generic;
using System.Linq;

namespace MineBosses;

// Pure rules and host fight bookkeeping: no StardewValley/SMAPI types, so the selftest runs from a plain console
// project (plan reviewer note W1). The game-facing code (FightHost, FightClient, ExitLock) gathers the inputs.

/// <summary>Everything the exit lock needs about the local player at warp time (decision D13, T1 Q10).</summary>
internal readonly record struct ExitContext(
    bool LockedIn,
    bool SameLocation,
    int Health,
    bool KillScreen,
    bool PassingOut,
    bool PassedOut,
    int TimeOfDay,
    bool NewDay,
    bool FarmEvent,
    bool EventUp,
    bool ForcedRemoteEvent,
    bool ModWarpBypass);

/// <summary>One player in a fight. Pending until the host's poll sees them in the arena (D7).</summary>
internal sealed class Participant
{
    public long PlayerId { get; init; }
    public int EntryMineLevel { get; init; }
    public bool Confirmed { get; set; }
    public long JoinedMs { get; init; }
}

/// <summary>A band's running fight (host only).</summary>
internal sealed class FightState
{
    public string Band { get; init; } = "";
    public string FightId { get; init; } = "";
    public int OriginMineLevel { get; init; }
    /// <summary>Tile of the gate that started the fight; (-1,-1) when unknown (debug fight).</summary>
    public int OriginX { get; init; } = -1;
    public int OriginY { get; init; } = -1;
    public Dictionary<long, Participant> Participants { get; } = new();
}

internal enum JoinResult { Started, Joined, Denied }

internal readonly record struct JoinOutcome(JoinResult Result, string? FightId, string? Reason);

internal readonly record struct PollOutcome(bool Changed, bool Empty);

internal readonly record struct KillOutcome(string FightId, IReadOnlyList<long> Recipients);

internal static class FightRules
{
    /// <summary>A pending participant not seen in the arena within this time is dropped (D7).</summary>
    public const long PendingTimeoutMs = 30_000;

    /// <summary>2am: the pass-out warp may run before Farmer.passedOut is set (T1 Q10).</summary>
    public const int PassOutTime = 2600;

    public const string DenyStale = "stale";
    public const string DenyGone = "gone";
    public const string DenyInvalid = "invalid";

    /// <summary>Whether the local player counts as locked into a fight: standing in the band's arena, the host's latest
    /// snapshot says the fight is active, it is the fight the player joined, and the snapshot lists the player.</summary>
    /// <remarks>Pending window (reviewer W3): the host adds the joiner (pending) and broadcasts the snapshot before
    /// JoinAck, so by the time the player arrives the snapshot already lists them and the lock engages on arrival.
    /// Between the warp starting and the snapshot arriving the player isn't in the arena yet, so nothing is lost. If
    /// the host drops a pending player (30 s timeout, long enough for a slow farmhand arena load) the next snapshot omits them and the lock releases.</remarks>
    public static bool IsLockedIn(bool inArena, bool snapshotActive, string? snapshotFightId, string? myFightId, bool listed)
        => inArena && snapshotActive && listed && !string.IsNullOrEmpty(myFightId) && snapshotFightId == myFightId;

    /// <summary>Whether a warp of the local player must be cancelled (D13). Only a locked-in player is ever blocked,
    /// and death, passing out, the new day, events, same-location warps and the mod's own warps always pass.</summary>
    public static bool IsExitBlocked(in ExitContext c)
    {
        if (!c.LockedIn || c.ModWarpBypass || c.SameLocation)
            return false;
        bool allowed = c.Health <= 0 || c.KillScreen
            || c.PassingOut || c.PassedOut || c.TimeOfDay >= PassOutTime
            || c.NewDay || c.FarmEvent
            || c.EventUp || c.ForcedRemoteEvent;
        return !allowed;
    }

    /// <summary>Floor the exit returns a player to (D6): their entry floor, else the fight's origin floor, else the band's first floor.</summary>
    public static int ExitLevel(int? entryMineLevel, int? originMineLevel, int bandFirstFloor)
    {
        if (entryMineLevel is > 0)
            return entryMineLevel.Value;
        if (originMineLevel is > 0)
            return originMineLevel.Value;
        return bandFirstFloor;
    }

    /// <summary>Whether this screen's player gets a soul from a BossDefeated message: listed, and not yet granted for that fight (D11).</summary>
    public static bool ShouldGrantSoul(IEnumerable<long> participantIds, long myId, ISet<string> grantedFightIds, string fightId)
        => participantIds.Contains(myId) && grantedFightIds.Add(fightId);
}

/// <summary>Host-side fight state for all bands: joins, participants, kill and reset (D4, D7, D8, D11).</summary>
internal sealed class FightBook
{
    private readonly Dictionary<string, FightState> Active = new(StringComparer.OrdinalIgnoreCase);

    public IEnumerable<FightState> All => this.Active.Values;

    public FightState? ForBand(string band) => this.Active.TryGetValue(band, out FightState? s) ? s : null;

    public FightState? ForFightId(string? fightId) => this.Active.Values.FirstOrDefault(s => s.FightId == fightId);

    /// <summary>Handles one JoinRequest (requests are processed one at a time, so of two simultaneous starts the second joins).</summary>
    public JoinOutcome Join(string band, string? gateFightId, long playerId, int entryMineLevel, int originX, int originY, long nowMs, Func<string> newFightId)
    {
        FightState? active = this.ForBand(band);
        switch (GateRules.Classify(gateFightId, active?.FightId))
        {
            case GateUse.Stale:
                return new JoinOutcome(JoinResult.Denied, null, FightRules.DenyStale);

            case GateUse.Start:
                active = new FightState
                {
                    Band = band,
                    FightId = newFightId(),
                    OriginMineLevel = entryMineLevel,
                    OriginX = originX,
                    OriginY = originY
                };
                this.Active[band] = active;
                AddPending(active, playerId, entryMineLevel, nowMs);
                return new JoinOutcome(JoinResult.Started, active.FightId, null);

            default:
                AddPending(active!, playerId, entryMineLevel, nowMs);
                return new JoinOutcome(JoinResult.Joined, active!.FightId, null);
        }
    }

    /// <summary>The host's ~1 s poll: confirms pending players seen in the arena, drops confirmed players who left
    /// and pending players past the timeout. Empty means the caller resets the fight.</summary>
    public PollOutcome Poll(string band, ISet<long> inArena, long nowMs)
    {
        FightState? s = this.ForBand(band);
        if (s == null)
            return new PollOutcome(false, false);

        bool changed = false;
        foreach (Participant p in s.Participants.Values.ToList())
        {
            if (inArena.Contains(p.PlayerId))
            {
                changed |= !p.Confirmed;
                p.Confirmed = true;
            }
            else if (p.Confirmed || nowMs - p.JoinedMs >= FightRules.PendingTimeoutMs)
            {
                s.Participants.Remove(p.PlayerId);
                changed = true;
            }
        }
        return new PollOutcome(changed, s.Participants.Count == 0);
    }

    /// <summary>Removes a player (ParticipantLeft or disconnect). Empty means the caller resets the fight.</summary>
    public (bool Removed, bool Empty) Remove(FightState s, long playerId)
    {
        bool removed = s.Participants.Remove(playerId);
        return (removed, s.Participants.Count == 0);
    }

    /// <summary>Ends a band's fight by kill. Recipients are the participants in the arena right now (a pending player
    /// already in the arena counts as confirmed, as the next poll would make them). Null if the band has no fight,
    /// so a second kill report for the same fight does nothing.</summary>
    public KillOutcome? Kill(string band, ISet<long> inArena)
    {
        FightState? s = this.End(band);
        if (s == null)
            return null;
        List<long> recipients = s.Participants.Keys.Where(inArena.Contains).ToList();
        return new KillOutcome(s.FightId, recipients);
    }

    /// <summary>Ends a band's fight without a kill (reset). Returns the ended state, or null.</summary>
    public FightState? End(string band)
    {
        if (!this.Active.Remove(band, out FightState? s))
            return null;
        return s;
    }

    public void Clear() => this.Active.Clear();

    private static void AddPending(FightState s, long playerId, int entryMineLevel, long nowMs)
    {
        if (s.Participants.ContainsKey(playerId))
            return; // re-request while already in: keep the existing record
        s.Participants[playerId] = new Participant { PlayerId = playerId, EntryMineLevel = entryMineLevel, JoinedMs = nowMs };
    }
}

/// <summary>Host-side kill confirmation for remote kills. The characters NetCollection syncs a removal before the removed
/// boss's last field deltas, so the host can see a farmhand-killed boss leave with Health &gt; 0. Such a removal waits
/// <see cref="GraceMs"/> for a BossKillReport before it counts as a despawn; a report that came first counts at once.</summary>
internal sealed class KillWatch
{
    public const long GraceMs = 3000;

    /// <summary>Band -> (fight, time the grace ends) for bosses gone with health left.</summary>
    private readonly Dictionary<string, (string FightId, long DueMs)> PendingGone = new();
    /// <summary>Band -> fight a client reported killed.</summary>
    private readonly Dictionary<string, string> KillReported = new();

    /// <summary>The boss left the arena with health left. Returns true if the fight was already reported killed;
    /// otherwise starts the grace (once; a repeat doesn't extend it) and returns false.</summary>
    public bool OnGone(string band, string fightId, long nowMs)
    {
        if (this.KillReported.TryGetValue(band, out string? reported) && reported == fightId)
            return true;
        this.PendingGone.TryAdd(band, (fightId, nowMs + GraceMs));
        return false;
    }

    public void Report(string band, string fightId) => this.KillReported[band] = fightId;

    public bool IsPending(string band) => this.PendingGone.ContainsKey(band);

    public bool Expired(string band, long nowMs) => this.PendingGone.TryGetValue(band, out var p) && nowMs >= p.DueMs;

    public void Forget(string band)
    {
        this.PendingGone.Remove(band);
        this.KillReported.Remove(band);
    }

    public void Clear()
    {
        this.PendingGone.Clear();
        this.KillReported.Clear();
    }
}

/// <summary>Host only: the mine floor each arena player returns to, kept alive while they are away (T5 root cause:
/// vanilla clearInactiveMines drops unoccupied levels with lifespan > 0, and the arena isn't a MineShaft).</summary>
internal sealed class ReturnFloorBook
{
    /// <summary>How long a joiner may take to reach the arena (same as the pending participant timeout).</summary>
    public const long ArrivalGraceMs = 30_000;

    private sealed class Entry
    {
        public int Level;
        public long AddedMs;
        public bool SeenInArena;
    }

    private readonly Dictionary<long, Entry> Entries = new();

    public IEnumerable<int> Levels => this.Entries.Values.Select(e => e.Level).Distinct();

    public void Record(long playerId, int mineLevel, long nowMs)
    {
        if (mineLevel > 0)
            this.Entries[playerId] = new Entry { Level = mineLevel, AddedMs = nowMs };
    }

    /// <summary>Drops players who left every arena, or who never arrived within the grace.</summary>
    public void Prune(ISet<long> inAnyArena, long nowMs)
    {
        foreach (var (id, e) in this.Entries.ToList())
        {
            if (inAnyArena.Contains(id))
                e.SeenInArena = true;
            else if (e.SeenInArena || nowMs - e.AddedMs >= ArrivalGraceMs)
                this.Entries.Remove(id);
        }
    }

    public void Forget(long playerId) => this.Entries.Remove(playerId);

    public void Clear() => this.Entries.Clear();
}
