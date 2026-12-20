using System;
using System.Collections.Generic;
using System.Linq;

namespace MineBosses;

/// <summary>Selftest of the pure rules (plan T4 acceptance criterion 2). Uses no StardewValley/SMAPI types, so it runs
/// both from the minebosses_selftest console command and from a plain console project that loads the built DLL.</summary>
public static class SelfTest
{
    /// <summary>Runs every case, logs PASS/FAIL per case, and returns the number of failures.</summary>
    public static int Run(Action<string> log)
    {
        int failures = 0;
        void Check(string name, bool ok)
        {
            log($"{(ok ? "PASS" : "FAIL")} {name}");
            if (!ok)
                failures++;
        }

        BandLookup(Check);
        ArenaLightCases(Check);
        ChanceClamp(Check);
        ExitLockMatrix(Check);
        GateCases(Check);
        JoinCases(Check);
        ParticipantCases(Check);
        SoulCases(Check);
        ExitFallback(Check);
        InboxCases(Check);
        BossCases(Check);
        KillWatchCases(Check);
        HudCases(Check);
        FloorLabelCases(Check);
        ReturnFloorCases(Check);

        log(failures == 0 ? "minebosses_selftest: all cases PASS" : $"minebosses_selftest: {failures} case(s) FAILED");
        return failures;
    }

    private static void BandLookup(Action<string, bool> check)
    {
        var expected = new (int Floor, string? Band)[]
        {
            (1, "brown"), (30, "brown"), (31, "shadow"), (39, "shadow"), (40, "frost"), (69, "frost"),
            (70, "castle"), (79, "castle"), (80, "lava"), (109, "lava"), (110, "crimson"), (119, "crimson"),
            (0, null), (120, null), (121, null), (77377, null)
        };
        foreach (var (floor, band) in expected)
            check($"band lookup: floor {floor} -> {band ?? "none"}", BandTable.ForFloor(floor)?.Key == band);
        check("band lookup: ForArena round-trips every band", BandTable.All.All(b => BandTable.ForArena(b.ArenaName) == b));
    }

    // Catches: a second arena turning dark, or the shadow arena losing the vanilla floors 31-39 lighting.
    private static void ArenaLightCases(Action<string, bool> check)
    {
        check("arena light: only the shadow arena is dark", BandTable.All.Where(b => b.ArenaAmbientLight != null).Select(b => b.Key).SequenceEqual(new[] { "shadow" }));
        check("arena light: shadow uses the vanilla dark-cave color '150 150 120'", BandTable.ForKey("shadow")!.ArenaAmbientLight == "150 150 120");
    }

    private static void ChanceClamp(Action<string, bool> check)
    {
        check("chance clamp: -0.5 -> 0", GateRules.ClampChance(-0.5) == 0);
        check("chance clamp: 1.5 -> 1", GateRules.ClampChance(1.5) == 1);
        check("chance clamp: NaN -> 0", GateRules.ClampChance(double.NaN) == 0);
        check("chance clamp: 0.003 unchanged", GateRules.ClampChance(0.003) == 0.003);
        var config = new ModConfig { GateSpawnChance = 7 };
        config.Normalize();
        check("chance clamp: ModConfig.Normalize clamps 7 -> 1", config.GateSpawnChance == 1);
        check("chance roll: 0 never hits", !GateRules.RollHits(0, 0.0));
        check("chance roll: 1 always hits", GateRules.RollHits(1, 0.999999));
        check("chance roll: 0.003 hits roll 0.002, misses 0.004", GateRules.RollHits(0.003, 0.002) && !GateRules.RollHits(0.003, 0.004));
        check("chance roll: negative chance never hits", !GateRules.RollHits(-1, 0.0));
        check("ladder tiles: 173 and 174 only", GateRules.IsLadderTile(173) && GateRules.IsLadderTile(174) && !GateRules.IsLadderTile(-1) && !GateRules.IsLadderTile(172));
    }

    private static void ExitLockMatrix(Action<string, bool> check)
    {
        var locked = new ExitContext(LockedIn: true, SameLocation: false, Health: 100, KillScreen: false, PassingOut: false,
            PassedOut: false, TimeOfDay: 1200, NewDay: false, FarmEvent: false, EventUp: false, ForcedRemoteEvent: false, ModWarpBypass: false);
        check("exit lock: confirmed participant of an active fight is blocked", FightRules.IsExitBlocked(locked));

        var allowed = new (string Name, ExitContext Ctx)[]
        {
            ("health <= 0", locked with { Health = 0 }),
            ("killScreen", locked with { KillScreen = true }),
            ("passing out (FarmerSprite.isPassingOut)", locked with { PassingOut = true }),
            ("passedOut", locked with { PassedOut = true }),
            ("2am (timeOfDay >= 2600)", locked with { TimeOfDay = 2600 }),
            ("new day", locked with { NewDay = true }),
            ("farm event", locked with { FarmEvent = true }),
            ("event up", locked with { EventUp = true }),
            ("forced remote event", locked with { ForcedRemoteEvent = true }),
            ("same-location warp", locked with { SameLocation = true }),
            ("ModWarpBypass", locked with { ModWarpBypass = true }),
            ("not locked in", locked with { LockedIn = false })
        };
        foreach (var (name, ctx) in allowed)
            check($"exit lock: allowed when {name}", !FightRules.IsExitBlocked(ctx));
        check("exit lock: 2:50am (2550) still blocked", FightRules.IsExitBlocked(locked with { TimeOfDay = 2550 }));

        check("locked in: in arena, active, same fight, listed", FightRules.IsLockedIn(true, true, "f1", "f1", true));
        check("locked in: fight inactive -> no", !FightRules.IsLockedIn(true, false, "f1", "f1", true));
        check("locked in: non-participant (not listed) -> no", !FightRules.IsLockedIn(true, true, "f1", "f1", false));
        check("locked in: never joined (no fight id) -> no", !FightRules.IsLockedIn(true, true, "f1", null, true));
        check("locked in: different fight -> no", !FightRules.IsLockedIn(true, true, "f2", "f1", true));
        check("locked in: outside the arena -> no", !FightRules.IsLockedIn(false, true, "f1", "f1", true));
    }

    private static void GateCases(Action<string, bool> check)
    {
        var active = new Dictionary<string, string> { ["brown"] = "f1" };
        check("gate: roll during an active fight binds to its fightId", GateRules.NewGate("brown", active) == ("brown", "f1"));
        check("gate: roll on an idle band is unbound, other bands' fights don't bind it", GateRules.NewGate("frost", active) == ("frost", null));
        check("gate: unbound + idle band -> start", GateRules.Classify(null, null) == GateUse.Start);
        check("gate: unbound + active band -> join", GateRules.Classify(null, "f1") == GateUse.Join);
        check("gate: bound to the active fight -> join", GateRules.Classify("f1", "f1") == GateUse.Join);
        check("gate: bound to an ended fight, idle band -> stale", GateRules.Classify("f0", null) == GateUse.Stale);
        check("gate: bound to an ended fight, new fight running -> stale", GateRules.Classify("f0", "f1") == GateUse.Stale);

        var gates = new List<(string? Band, string? FightId)> { ("brown", "f1"), ("frost", null), ("brown", null), ("frost", "f2"), (null, null) };
        List<int> removed = GateRules.GatesToRemove(gates, "brown");
        var kept = gates.Where((_, i) => !removed.Contains(i)).ToList();
        check("gate: kill or reset removes every gate of the band, bound or not", removed.SequenceEqual(new[] { 0, 2 }) && kept.All(g => g.Band != "brown"));
        check("gate: kill or reset keeps other bands' gates", kept.Count(g => g.Band == "frost") == 2 && kept.Count == 3);

        // One gate, at most one kill: after the kill the gate's fight id is stale and can't start or join.
        var book = new FightBook();
        string gateFight = book.Join("brown", null, 1, 5, 3, 3, 0, () => "g1").FightId!;
        KillOutcome? first = book.Kill("brown", new HashSet<long> { 1 });
        KillOutcome? second = book.Kill("brown", new HashSet<long> { 1 });
        check("gate: one gate yields at most one kill", first != null && second == null);
        JoinOutcome reuse = book.Join("brown", gateFight, 1, 5, 3, 3, 0, () => "g2");
        check("gate: bound to an ended fight can't start or join", reuse.Result == JoinResult.Denied && reuse.Reason == FightRules.DenyStale && book.ForBand("brown") == null);
        string reset = book.Join("brown", null, 2, 5, 3, 3, 0, () => "g3").FightId!;
        book.End("brown");
        check("gate: bound to a reset fight is stale", book.Join("brown", reset, 2, 5, 3, 3, 0, () => "g4").Result == JoinResult.Denied);
    }

    private static void JoinCases(Action<string, bool> check)
    {
        var book = new FightBook();
        int ids = 0;
        string NewId() => "fight" + ++ids;

        JoinOutcome a = book.Join("frost", null, 1, 45, 10, 10, 0, NewId);
        check("join: request on an idle band starts the fight", a.Result == JoinResult.Started && book.ForBand("frost")?.FightId == a.FightId);
        // Both requests were sent from an unbound gate; the host handles them one at a time.
        JoinOutcome b = book.Join("frost", null, 2, 45, 10, 10, 0, NewId);
        check("join: second simultaneous request joins the same fight", b.Result == JoinResult.Joined && b.FightId == a.FightId);
        JoinOutcome c = book.Join("frost", a.FightId, 3, 50, 1, 1, 0, NewId);
        check("join: gate bound to the running fight joins", c.Result == JoinResult.Joined && c.FightId == a.FightId);
        check("join: origin stays the starter's floor", book.ForBand("frost")!.OriginMineLevel == 45);
        check("join: each participant keeps its entry floor", book.ForBand("frost")!.Participants[3].EntryMineLevel == 50);

        book.Kill("frost", new HashSet<long>());
        JoinOutcome d = book.Join("frost", a.FightId, 4, 45, 10, 10, 0, NewId);
        check("join: request for an ended fight is denied", d.Result == JoinResult.Denied);
        check("join: bands are independent", book.Join("lava", null, 5, 85, 1, 1, 0, NewId).Result == JoinResult.Started && book.ForBand("frost") == null);
    }

    private static void ParticipantCases(Action<string, bool> check)
    {
        var book = new FightBook();
        book.Join("brown", null, 1, 5, 1, 1, 0, () => "p1");
        book.Join("brown", null, 2, 6, 1, 1, 0, () => "unused");
        PollOutcome seen = book.Poll("brown", new HashSet<long> { 1, 2 }, 500);
        check("participants: poll confirms players seen in the arena", seen.Changed && !seen.Empty && book.ForBand("brown")!.Participants.Values.All(p => p.Confirmed));
        PollOutcome left = book.Poll("brown", new HashSet<long> { 1 }, 1500);
        check("participants: confirmed player who left is removed", left.Changed && !left.Empty && !book.ForBand("brown")!.Participants.ContainsKey(2));
        PollOutcome empty = book.Poll("brown", new HashSet<long>(), 2500);
        check("participants: departure of the last one -> empty (reset)", empty.Empty);

        book.End("brown");
        book.Join("shadow", null, 7, 33, 1, 1, 0, () => "p2");
        PollOutcome waiting = book.Poll("shadow", new HashSet<long>(), FightRules.PendingTimeoutMs - 1);
        check("participants: pending player kept within the timeout", !waiting.Empty && !waiting.Changed);
        PollOutcome timedOut = book.Poll("shadow", new HashSet<long>(), FightRules.PendingTimeoutMs);
        check("participants: pending timeout -> dropped, empty (reset)", timedOut.Changed && timedOut.Empty);

        book.End("shadow");
        book.Join("castle", null, 8, 72, 1, 1, 0, () => "p3");
        book.Join("castle", null, 9, 72, 1, 1, 0, () => "unused");
        FightState castle = book.ForBand("castle")!;
        var (removed1, empty1) = book.Remove(castle, 8);
        check("participants: ParticipantLeft with others left -> no reset", removed1 && !empty1);
        var (removed2, empty2) = book.Remove(castle, 9);
        check("participants: last ParticipantLeft or disconnect -> empty (reset)", removed2 && empty2);
        check("participants: removing an unknown player changes nothing", !book.Remove(castle, 42).Removed);
    }

    private static void SoulCases(Action<string, bool> check)
    {
        var book = new FightBook();
        book.Join("lava", null, 1, 85, 1, 1, 0, () => "s1");
        book.Join("lava", null, 2, 85, 1, 1, 0, () => "unused");
        book.Join("lava", null, 3, 85, 1, 1, 0, () => "unused");
        book.Poll("lava", new HashSet<long> { 1, 2 }, 100); // 1 and 2 confirmed, 3 pending
        // At the kill: 1 in the arena, 2 left (not yet polled out), 3 pending but already arrived, 99 not a participant.
        KillOutcome kill = book.Kill("lava", new HashSet<long> { 1, 3, 99 })!.Value;
        check("souls: exactly the participants in the arena at the kill", kill.Recipients.OrderBy(i => i).SequenceEqual(new long[] { 1, 3 }));

        var granted = new HashSet<string>();
        check("souls: listed player gets one", FightRules.ShouldGrantSoul(kill.Recipients, 1, granted, kill.FightId));
        check("souls: once per fightId (duplicate message ignored)", !FightRules.ShouldGrantSoul(kill.Recipients, 1, granted, kill.FightId));
        check("souls: unlisted player gets none", !FightRules.ShouldGrantSoul(kill.Recipients, 2, new HashSet<string>(), kill.FightId));
        check("souls: a later fight grants again (souls stack)", FightRules.ShouldGrantSoul(new long[] { 1 }, 1, granted, "next-fight"));
    }

    private static void ExitFallback(Action<string, bool> check)
    {
        check("exit floor: entry floor first", FightRules.ExitLevel(35, 31, 31) == 35);
        check("exit floor: no entry -> origin floor", FightRules.ExitLevel(null, 33, 31) == 33);
        check("exit floor: no entry or origin -> band first floor", FightRules.ExitLevel(null, null, 31) == 31);
        check("exit floor: invalid entry (0) -> origin floor", FightRules.ExitLevel(0, 33, 31) == 33);
    }

    private static void InboxCases(Action<string, bool> check)
    {
        var inbox = new MessageInbox();
        var msg = new MineBossMessage { Type = MessageType.BossDefeated, EventId = "e1" };
        check("inbox: first copy accepted", inbox.TryAdd(msg, 0));
        check("inbox: duplicate eventId rejected", !inbox.TryAdd(new MineBossMessage { EventId = "e1" }, 1));
        inbox.Purge(20_000, 10_000, 30_000);
        check("inbox: purged id stays known within 30 s (no replay)", !inbox.Contains("e1") && !inbox.TryAdd(msg, 20_001) && inbox.Snapshot().Count == 0);
        inbox.Purge(30_000, 10_000, 30_000);
        check("inbox: known id forgotten after 30 s", inbox.TryAdd(msg, 30_001) && inbox.Contains("e1"));
        inbox.Purge(61_000, 30_000, 100_000);
        inbox.TryAdd(new MineBossMessage { EventId = "live" }, 61_000);
        inbox.ForgetPurgedIds();
        check("inbox: day start forgets purged ids, keeps live ones deduped", inbox.TryAdd(new MineBossMessage { EventId = "e1" }, 60_001) && !inbox.TryAdd(new MineBossMessage { EventId = "live" }, 60_002));
        inbox = new MessageInbox();
        inbox.TryAdd(new MineBossMessage { EventId = "a" }, 0);
        inbox.TryAdd(new MineBossMessage { EventId = "b" }, 0);
        check("inbox: arrival order kept", inbox.Snapshot().Select(m => m.EventId).SequenceEqual(new[] { "a", "b" }));
    }

    private static void BossCases(Action<string, bool> check)
    {
        var far = new MoveContext(SummonFull: false, DistanceTiles: 8, Phase2: false, SinceSignature: 0);
        var near = far with { DistanceTiles = 1 };
        foreach (Band band in BandTable.All)
        {
            MoveTable? t = BossRules.ForBand(band.Key);
            var unique = t?.Moves.Where(m => m != BossMove.Chase).Distinct().ToList() ?? new();
            check($"boss {band.Key}: at least 3 moves besides Chase", unique.Count >= 3);
            check($"boss {band.Key}: has a melee or AoE move and a ranged move",
                t != null && unique.Any(m => m is BossMove.Swipe or BossMove.Slam or BossMove.Nova or BossMove.Guard or BossMove.Burrow or BossMove.Charge)
                && unique.Any(m => m is BossMove.Volley or BossMove.Ring or BossMove.Rain or BossMove.Quake or BossMove.TargetSlam));
            check($"boss {band.Key}: phase-2 threshold 0.5", t?.Phase2Threshold == 0.5);
            check($"boss {band.Key}: Summon only with a summon monster", t != null && t.Moves.Contains(BossMove.Summon) == (t.SummonMonster != null && t.SummonPerCast > 0));
            check($"boss {band.Key}: projectile moves only with a projectile",
                t != null && (t.Moves.Contains(BossMove.Volley) || t.Moves.Contains(BossMove.Ring)) == (t.Projectile != null));
            check($"boss {band.Key}: Near moves are never picked from far, Far moves never up close",
                t != null && Enumerable.Range(0, 200).All(i =>
                    t.Specs.FirstOrDefault(s => s.Move == BossRules.NextMove(t, null, i / 200.0, far))?.Range != MoveRange.Near
                    && t.Specs.FirstOrDefault(s => s.Move == BossRules.NextMove(t, null, i / 200.0, near))?.Range != MoveRange.Far));
            check($"boss {band.Key}: phase-2-only moves wait for phase 2",
                t != null && Enumerable.Range(0, 200).All(i => t.Specs.First(s => s.Move == BossRules.NextMove(t, null, i / 200.0, far)) is { Phase2Only: false }));
        }
        check("boss: phase 2 at exactly 50% HP, not above", BossRules.IsPhase2(500, 1000) && !BossRules.IsPhase2(501, 1000) && !BossRules.IsPhase2(1, 0));

        MoveTable brown = BossRules.ForBand("brown")!;
        check("rockjaw: burrow is forced once 3 moves passed", Enumerable.Range(0, 50).All(i => BossRules.NextMove(brown, BossMove.Swipe, i / 50.0, near with { SinceSignature = 3 }) == BossMove.Burrow));
        check("rockjaw: opens with a burrow (counter starts due)", BossRules.NextMove(brown, null, 0.99, far with { SinceSignature = brown.SignatureEvery }) == BossMove.Burrow);
        check("rockjaw: never burrows twice in a row", Enumerable.Range(0, 50).All(i => BossRules.NextMove(brown, BossMove.Burrow, i / 50.0, near with { SinceSignature = 9 }) != BossMove.Burrow));

        check("summon: cap is 4", BossRules.SummonCap == 4);
        check("summon: none allowed at the cap", BossRules.SummonsAllowed(4, 2) == 0 && BossRules.SummonsAllowed(9, 2) == 0);
        check("summon: only up to the cap (3 alive + 2 -> 1)", BossRules.SummonsAllowed(3, 2) == 1);
        check("summon: a big cast is clamped to 4", BossRules.SummonsAllowed(0, 9) == 4);
        MoveTable shadow = BossRules.ForBand("shadow")!;
        bool neverSummonsWhenFull = Enumerable.Range(0, 100).All(i => BossRules.NextMove(shadow, null, i / 100.0, far with { SummonFull = true, Phase2 = true }) != BossMove.Summon);
        check("summon: not picked while the cap is full", neverSummonsWhenFull);
        bool neverRepeats = BandTable.All.All(b => BossRules.ForBand(b.Key)!.Moves.All(last =>
            new[] { far, near }.All(ctx => Enumerable.Range(0, 100).All(i => BossRules.NextMove(BossRules.ForBand(b.Key)!, last, i / 100.0, ctx with { Phase2 = true }) != last))));
        check("moves: never the same move twice in a row", neverRepeats);
        bool everyMoveReachable = BandTable.All.All(b =>
        {
            MoveTable t = BossRules.ForBand(b.Key)!;
            var seen = new HashSet<BossMove>();
            foreach (var ctx in new[] { far, near, far with { DistanceTiles = 3.5 } })
                for (int i = 0; i < 400; i++)
                    seen.Add(BossRules.NextMove(t, null, i / 400.0, ctx with { Phase2 = true }));
            return t.Moves.All(seen.Contains);
        });
        check("moves: every move of every boss can be picked", everyMoveReachable);

        check("aoe: centre is inside", BossRules.InAoe(100, 100, 100, 100, 160));
        check("aoe: point on the edge is inside", BossRules.InAoe(260, 100, 100, 100, 160));
        check("aoe: point just outside is out", !BossRules.InAoe(261, 100, 100, 100, 160));
        check("aoe: diagonal outside (dist ~170) is out", !BossRules.InAoe(220, 220, 100, 100, 160));
        check("aoe: diagonal inside (dist ~113) is in", BossRules.InAoe(180, 180, 100, 100, 160));

        foreach (Band band in BandTable.All)
        {
            string key = band.Key;
            MoveTable t = BossRules.ForBand(key)!;
            var states = Enum.GetValues(typeof(BossAnim)).Cast<BossAnim>().ToList();
            // A clip past its row's frames would show an empty or another row's cell; the death row is FightHost's.
            bool fits = states.All(s =>
            {
                AnimClip c = BossRules.Clip(key, s);
                int frames = c.Row == 0 ? BossRules.IdleRowFrames : BossRules.SheetColumns;
                return c.Row >= 0 && c.Row < BossRules.SheetRows && c.Row != BossRules.DeathRow && c.First >= 0 && c.Count >= 1 && c.First + c.Count <= frames;
            });
            check($"anim {key}: every clip fits its sheet row", fits);
            // A move without its own clip would fall back to idle and play no telegraph.
            check($"anim {key}: every move has its own clip",
                t.Moves.All(m => BossRules.HasClip(key, BossRules.AnimFor(m))) && BossRules.HasClip(key, BossAnim.Idle) && BossRules.HasClip(key, BossAnim.Move));
            check($"anim {key}: moves that hide also emerge",
                t.Moves.Where(m => m is BossMove.Burrow or BossMove.Dive or BossMove.Teleport).All(_ => BossRules.HasClip(key, BossAnim.Emerge)));
            check($"anim {key}: idle and move loop", BossRules.Clip(key, BossAnim.Idle).Loop && BossRules.Clip(key, BossAnim.Move).Loop);
            bool inClip = states.All(s =>
            {
                AnimClip c = BossRules.Clip(key, s);
                return Enumerable.Range(0, 140).All(i =>
                {
                    int f = BossRules.FrameIndex(c, i * 37L, 100);
                    return f >= c.Row * BossRules.SheetColumns + c.First && f < c.Row * BossRules.SheetColumns + c.First + c.Count;
                });
            });
            check($"anim {key}: frame indices stay inside their clip", inClip);
        }
        check("anim: a played-once clip holds its last frame", BossRules.FrameIndex(new AnimClip(5, 1, 3), 10_000, 100) == 5 * 6 + 3);
        check("anim: a looping clip wraps", BossRules.FrameIndex(new AnimClip(3, 1, 4, Loop: true), 450, 100) == 3 * 6 + 1);
        check("anim: a clip's own frame time overrides the default", BossRules.FrameIndex(new AnimClip(2, 0, 6, FrameMs: 50), 120, 100) == 2 * 6 + 2);
        // Moves that end (TargetSlam, 30 ticks) or hide the boss (Dive at tick 30, Teleport at tick 24) before a
        // 6-frame clip finishes at the default 110 ms would cut off its last frames.
        foreach ((string key, BossAnim anim, int ms) in new[] { ("frost", BossAnim.TargetSlam, 500), ("crimson", BossAnim.TargetSlam, 500), ("crimson", BossAnim.Sink, 500), ("lava", BossAnim.Sink, 400) })
        {
            AnimClip c = BossRules.Clip(key, anim);
            check($"anim {key} {anim}: shows its last frame within {ms} ms", BossRules.FrameIndex(c, ms - 1, 110) == c.Row * BossRules.SheetColumns + c.First + c.Count - 1);
        }
        check("anim: boss keeps facing inside the dead zone", BossRules.FaceLeft(true, 100, 110) && !BossRules.FaceLeft(false, 100, 90));
        check("anim: boss turns past the dead zone", !BossRules.FaceLeft(true, 100, 130) && BossRules.FaceLeft(false, 100, 70));
        check("anim: combo hits 2 and 3 fall back to the first hit's clip", BossRules.Clip("brown", BossAnim.Swipe3) == BossRules.Clip("brown", BossAnim.Swipe));
        check("anim: castle's 3-hit cleave plays three parts of the cleave row",
            BossRules.Clip("castle", BossAnim.Swipe).Row == BossRules.Clip("castle", BossAnim.Swipe3).Row
            && BossRules.Clip("castle", BossAnim.Swipe).First < BossRules.Clip("castle", BossAnim.Swipe2).First
            && BossRules.Clip("castle", BossAnim.Swipe2).First < BossRules.Clip("castle", BossAnim.Swipe3).First);
        check("anim: Rockjaw's burrow opens with its sink row", BossRules.AnimFor(BossMove.Burrow) == BossAnim.Sink && BossRules.AnimFor(BossMove.Charge) == BossAnim.ChargeWindup);
        check("anim: state round-trips", BossRules.TryDecodeAnim(BossRules.EncodeAnim(BossAnim.Emerge, 42, true), out BossAnim ar, out int seq, out bool flip) && ar == BossAnim.Emerge && seq == 42 && flip);
        check("anim: bad state rejected", !BossRules.TryDecodeAnim("99|1|0", out _, out _, out _) && !BossRules.TryDecodeAnim("-1|1|0", out _, out _, out _)
            && !BossRules.TryDecodeAnim(null, out _, out _, out _) && !BossRules.TryDecodeAnim("x", out _, out _, out _));
    }

    private static void HudCases(Action<string, bool> check)
    {
        // Toolbar.draw 1.6.15: top only when unpinned and the farmer is below viewport.Height / 2 + 64 (strictly).
        check("hud: unpinned, farmer high -> toolbar bottom", !HudLayout.ToolbarAtTop(false, 100f, 720));
        check("hud: unpinned, farmer exactly at the threshold -> toolbar bottom", !HudLayout.ToolbarAtTop(false, 424f, 720));
        check("hud: unpinned, farmer just below the threshold -> toolbar top", HudLayout.ToolbarAtTop(false, 424.5f, 720));
        check("hud: pinned keeps the toolbar at the bottom even when the farmer is low", !HudLayout.ToolbarAtTop(true, 700f, 720));
        check("hud: threshold uses integer division of the viewport height", HudLayout.ToolbarAtTop(false, 425f, 721) && !HudLayout.ToolbarAtTop(false, 424f, 721));

        HudLayout.Bar top = HudLayout.BossBar(toolbarAtTop: false, 1280, 720);
        HudLayout.Bar bottom = HudLayout.BossBar(toolbarAtTop: true, 1280, 720);
        check("hud: toolbar bottom -> bar box at the top edge", top.Y - 16 < 720 / 4);
        check("hud: toolbar top -> bar box ends inside the bottom edge", bottom.Y + 80 <= 720 && bottom.Y - 16 > 720 * 3 / 4);
        check("hud: wide screen keeps the 640px bar centred on both edges", top.Width == 640 && bottom.Width == 640 && top.X == 320 && bottom.X == 320);
        // Vanilla stamina/health bars occupy roughly the right-most 112px at the bottom; keep the box (bar + 20px border) clear.
        HudLayout.Bar narrowBottom = HudLayout.BossBar(toolbarAtTop: true, 640, 360);
        check("hud: narrow bottom bar box stays left of the vanilla energy/health bars", narrowBottom.X + narrowBottom.Width + 20 <= 640 - 112 && narrowBottom.Width > 0);
        check("hud: narrow top bar keeps the old width", HudLayout.BossBar(toolbarAtTop: false, 640, 360).Width == 480);
    }

    private static void FloorLabelCases(Action<string, bool> check)
    {
        // MineShaft.drawAboveAlwaysFrontLayer 1.6.15: area 0 or a dark non-121 area -> white, then 10 green, 40 cyan, 80 red,
        // else purple; isDarkArea = mineLevel % 40 > 30 && area != 40 (map-dependent loadedDarkArea ignored).
        check("floor colour: 1-10 white", HudLayout.FloorColor(1) == FloorTint.White && HudLayout.FloorColor(10) == FloorTint.White);
        check("floor colour: 11-29 green (vanilla area 10)", HudLayout.FloorColor(11) == FloorTint.Green && HudLayout.FloorColor(29) == FloorTint.Green);
        check("floor colour: 30-39 white", HudLayout.FloorColor(30) == FloorTint.White && HudLayout.FloorColor(31) == FloorTint.White && HudLayout.FloorColor(39) == FloorTint.White);
        check("floor colour: 40-79 cyan, dark 71-79 included (area 40 is never dark)", HudLayout.FloorColor(40) == FloorTint.Cyan && HudLayout.FloorColor(70) == FloorTint.Cyan
            && HudLayout.FloorColor(71) == FloorTint.Cyan && HudLayout.FloorColor(79) == FloorTint.Cyan);
        check("floor colour: 80-110 red, dark 111-119 white", HudLayout.FloorColor(80) == FloorTint.Red && HudLayout.FloorColor(110) == FloorTint.Red
            && HudLayout.FloorColor(111) == FloorTint.White && HudLayout.FloorColor(119) == FloorTint.White);
        check("floor colour: 120 red, skull cavern purple", HudLayout.FloorColor(120) == FloorTint.Red && HudLayout.FloorColor(125) == FloorTint.Purple);
        check("floor label: mine floors as-is, skull cavern minus 120", HudLayout.FloorNumber(75) == 75 && HudLayout.FloorNumber(130) == 10);

        // Top bar keeps 28px between the floor label's right edge and the bar (box border is 20px).
        foreach (int uiW in new[] { 800, 960, 1280 })
        {
            HudLayout.Bar none = HudLayout.BossBar(false, uiW, 720, reservedLeft: 0);
            HudLayout.Bar reserved = HudLayout.BossBar(false, uiW, 720, reservedLeft: 150);
            int centred = (uiW - Math.Min(640, uiW - 160)) / 2;
            check($"hud: reservedLeft 0 at {uiW} keeps the centred bar", none.X == centred && none.Width == Math.Min(640, uiW - 160));
            check($"hud: reservedLeft 150 at {uiW} clears the floor label and stays centred",
                reserved.X == Math.Max(centred, 178) && reserved.X - 20 >= 150 + 8 && reserved.X + reserved.Width == uiW - reserved.X);
        }
        check("hud: reservedLeft 150 at 1280 changes nothing", HudLayout.BossBar(false, 1280, 720, 150) == HudLayout.BossBar(false, 1280, 720, 0));
        check("hud: reservedLeft 150 at 800 narrows the bar", HudLayout.BossBar(false, 800, 720, 150) == new HudLayout.Bar(178, 24, 444));
        check("hud: reservedLeft leaves the bottom bar alone", HudLayout.BossBar(true, 800, 720, 150) == HudLayout.BossBar(true, 800, 720, 0));
        check("hud: huge reservedLeft never gives a negative width", HudLayout.BossBar(false, 400, 720, 500).Width == 0);
    }

    private static void ReturnFloorCases(Action<string, bool> check)
    {
        var floors = new ReturnFloorBook();
        floors.Record(1, 35, 0);
        floors.Record(2, 50, 0);
        check("return floors: recorded levels are protected", floors.Levels.OrderBy(l => l).SequenceEqual(new[] { 35, 50 }));
        // Warp into the arena takes a fade (longer for a farmhand loading it): an unseen joiner is kept during the grace.
        floors.Prune(new HashSet<long>(), ReturnFloorBook.ArrivalGraceMs - 1);
        check("return floors: joiner not yet in the arena is kept during the grace", floors.Levels.Count() == 2);
        floors.Prune(new HashSet<long> { 1 }, ReturnFloorBook.ArrivalGraceMs - 1);
        floors.Prune(new HashSet<long> { 2 }, ReturnFloorBook.ArrivalGraceMs);
        check("return floors: a player seen in the arena and then gone is dropped at once", !floors.Levels.Contains(35) && floors.Levels.Contains(50));
        floors.Record(3, 60, 1000);
        floors.Prune(new HashSet<long>(), 1000 + ReturnFloorBook.ArrivalGraceMs);
        check("return floors: a joiner who never arrives is dropped after the grace", !floors.Levels.Contains(60) && !floors.Levels.Contains(50));
        floors.Record(4, 70, 0);
        floors.Record(4, 72, 0);
        check("return floors: a rejoin replaces the player's floor", floors.Levels.SequenceEqual(new[] { 72 }));
        floors.Forget(4);
        check("return floors: Forget drops the player", !floors.Levels.Any());
        floors.Record(5, 80, 0);
        floors.Clear();
        check("return floors: Clear drops everyone", !floors.Levels.Any());
        floors.Record(6, 0, 0);
        check("return floors: no floor (0) is not recorded", !floors.Levels.Any());
    }

    private static void KillWatchCases(Action<string, bool> check)
    {
        check("protocol: BossKillReport goes to the host", MessageType.IsToHost(MessageType.BossKillReport) && !MessageType.IsFromHost(MessageType.BossKillReport));

        // Removal synced before the boss's final Health delta (farmhand kill): wait for a report, don't reset at once.
        var w = new KillWatch();
        check("kill watch: unreported removal is pending, not a kill", !w.OnGone("brown", "f1", 1000) && w.IsPending("brown"));
        check("kill watch: not expired inside the grace", !w.Expired("brown", 1000 + KillWatch.GraceMs - 1));
        check("kill watch: expires after the grace (then reset as despawn)", w.Expired("brown", 1000 + KillWatch.GraceMs));
        check("kill watch: a later removal doesn't extend the grace", !w.OnGone("brown", "f1", 3500) && w.Expired("brown", 1000 + KillWatch.GraceMs));

        // Report arrives before the host sees the removal.
        w = new KillWatch();
        w.Report("frost", "f2");
        check("kill watch: removal after a matching report is a kill", w.OnGone("frost", "f2", 0) && !w.IsPending("frost"));
        w = new KillWatch();
        w.Report("frost", "old");
        check("kill watch: a report for another fight doesn't count", !w.OnGone("frost", "f3", 0) && w.IsPending("frost"));

        w.Report("lava", "f4");
        w.Forget("frost");
        check("kill watch: Forget clears one band only", !w.IsPending("frost") && w.OnGone("lava", "f4", 0));
        w.OnGone("castle", "f5", 0);
        w.Clear();
        check("kill watch: Clear drops pending and reports", !w.IsPending("castle") && !w.OnGone("lava", "f4", 0));
    }
}
