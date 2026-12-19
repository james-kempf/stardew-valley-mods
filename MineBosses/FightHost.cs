using System.Collections.Generic;
using System.Linq;
using Microsoft.Xna.Framework;
using StardewModdingAPI;
using StardewModdingAPI.Events;
using StardewValley;
using StardewValley.Locations;
using StardewValley.Monsters;
using SObject = StardewValley.Object;

namespace MineBosses;

/// <summary>Host authority (protocol shared_context): gate rolls and placement, fight start/join, participants, boss
/// spawn, kill and reset. Every public entry point returns unless Context.IsMainPlayer, so only the host's main
/// screen ever mutates fight state or gates.</summary>
internal sealed class FightHost
{
    private readonly IModHelper Helper;
    private readonly IMonitor Monitor;
    private readonly Messenger Messenger;
    private readonly ContentData Content;
    private readonly System.Func<ModConfig> GetConfig;
    private readonly BossController Controller;

    private readonly FightBook Book = new();
    private readonly Dictionary<string, Monster> Bosses = new();
    private readonly KillWatch Kills = new();
    /// <summary>Entry floor per arena player, kept loaded until they leave the arena.</summary>
    private readonly ReturnFloorBook ReturnFloors = new();
    /// <summary>Snapshot revision; starts at the clock so it keeps rising across host restarts.</summary>
    private long Revision = System.DateTime.UtcNow.Ticks;

    public FightHost(IModHelper helper, IMonitor monitor, Messenger messenger, ContentData content, System.Func<ModConfig> getConfig, BossController controller)
    {
        this.Helper = helper;
        this.Monitor = monitor;
        this.Messenger = messenger;
        this.Content = content;
        this.GetConfig = getConfig;
        this.Controller = controller;
    }

    // ---------- Gate rolls (D1, D2) ----------

    public void OnObjectListChanged(object? sender, ObjectListChangedEventArgs e)
    {
        if (!Context.IsMainPlayer || e.Location is not MineShaft mine)
            return;
        Band? band = BandTable.ForFloor(mine.mineLevel);
        // A broken stone implies a player there; this also ignores any bulk removal while a level loads or unloads.
        if (band == null || !mine.farmers.Any())
            return;

        foreach (var (tile, obj) in e.Removed)
        {
            if (!obj.IsBreakableStone() || Gates.HasGate(mine))
                continue;
            if (!Gates.IsClear(mine, tile)) // a ladder or shaft took the tile (vanilla rolled it before the removal)
                continue;
            if (!GateRules.RollHits(this.GetConfig().GateSpawnChance, Game1.random.NextDouble()))
                continue;
            this.PlaceGate(mine, tile, band);
        }
    }

    /// <summary>Places a gate (bound to the band's running fight, if any). Host only.</summary>
    public bool PlaceGate(MineShaft mine, Vector2 tile, Band band)
    {
        if (!Context.IsMainPlayer || Gates.HasGate(mine))
            return false;
        string? fightId = GateRules.NewGate(band.Key, this.Book.All.ToDictionary(f => f.Band, f => f.FightId)).FightId;
        mine.objects[tile] = Gates.Create(tile, band, fightId);
        this.Monitor.Log($"Fog gate ({band.Key}{(fightId != null ? ", bound to running fight" : "")}) placed on floor {mine.mineLevel} at {tile}.", LogLevel.Trace);
        return true;
    }

    /// <summary>Removes every gate of a band from every loaded mine level (D4).</summary>
    private void RemoveGates(Band band)
    {
        foreach (MineShaft mine in MineShaft.activeMines.ToList())
        {
            var gates = mine.objects.Pairs.Where(p => Gates.IsGate(p.Value)).ToList();
            var keys = gates.Select(p => (Gates.BandOf(p.Value, mine)?.Key, Gates.FightIdOf(p.Value))).ToList();
            foreach (int i in GateRules.GatesToRemove(keys, band.Key))
                mine.objects.Remove(gates[i].Key);
        }
    }

    // ---------- Messages ----------

    public void Handle(MineBossMessage msg)
    {
        if (!Context.IsMainPlayer)
            return;
        switch (msg.Type)
        {
            case MessageType.JoinRequest:
                this.HandleJoin(msg, debug: false);
                break;
            case MessageType.ParticipantLeft:
                this.ReturnFloors.Forget(msg.PlayerId);
                this.RemoveParticipant(this.Book.ForFightId(msg.FightId), msg.PlayerId, "left the arena");
                break;
            case MessageType.BossKillReport:
                this.HandleKillReport(msg);
                break;
        }
    }

    /// <summary>Handles one JoinRequest (D7). Requests arrive one at a time in inbox order. With <paramref name="debug"/>
    /// (host console only) no gate is needed.</summary>
    public void HandleJoin(MineBossMessage req, bool debug)
    {
        if (!Context.IsMainPlayer)
            return;
        Band? band = BandTable.ForKey(req.Band);
        GameLocation? arena = band != null ? Game1.getLocationFromName(band.ArenaName) : null;
        if (band == null || arena == null)
        {
            this.Deny(req, FightRules.DenyInvalid);
            return;
        }

        SObject? gate = null;
        MineShaft? mine = null;
        if (!debug)
        {
            mine = MineShaft.activeMines.FirstOrDefault(m => m.mineLevel == req.GateLevel);
            gate = mine != null && mine.objects.TryGetValue(new Vector2(req.GateX, req.GateY), out SObject? obj) && Gates.IsGate(obj) ? obj : null;
            if (gate == null || Gates.BandOf(gate, mine!) != band)
            {
                this.Deny(req, FightRules.DenyGone);
                return;
            }
        }

        JoinOutcome outcome = this.Book.Join(band.Key, gate != null ? Gates.FightIdOf(gate) : null, req.PlayerId,
            req.GateLevel, gate != null ? req.GateX : -1, gate != null ? req.GateY : -1, Messenger.NowMs, Messenger.NewId);
        if (outcome.Result == JoinResult.Denied)
        {
            if (gate != null)
                mine!.objects.Remove(gate.TileLocation); // stale gate: the fog has lifted
            this.Deny(req, outcome.Reason ?? FightRules.DenyStale);
            return;
        }

        string fightId = outcome.FightId!;
        if (gate != null)
            Gates.Bind(gate, fightId);
        if (outcome.Result == JoinResult.Started)
            this.SpawnBoss(band, arena, fightId);

        FightState state = this.Book.ForBand(band.Key)!;
        this.ReturnFloors.Record(req.PlayerId, req.GateLevel, Messenger.NowMs);
        this.ProtectFloors();
        this.Monitor.Log($"Player {req.PlayerId} {(outcome.Result == JoinResult.Started ? "started" : "joined")} the {band.Key} fight {fightId}.", LogLevel.Debug);
        // Snapshot first: it lists the joiner, so the lock engages as soon as they arrive (FightRules.IsLockedIn).
        this.BroadcastSnapshot(band, state);
        this.Messenger.Broadcast(new MineBossMessage
        {
            Type = MessageType.JoinAck,
            PlayerId = req.PlayerId,
            RequestId = req.RequestId,
            Band = band.Key,
            FightId = fightId,
            GateLevel = req.GateLevel,
            GateX = gate != null ? req.GateX : -1,
            GateY = gate != null ? req.GateY : -1,
            OriginMineLevel = state.OriginMineLevel
        });
    }

    private void Deny(MineBossMessage req, string reason)
    {
        this.Messenger.Broadcast(new MineBossMessage
        {
            Type = MessageType.JoinDenied,
            PlayerId = req.PlayerId,
            RequestId = req.RequestId,
            Band = req.Band,
            Reason = reason
        });
    }

    // ---------- Participants (D8) ----------

    private void RemoveParticipant(FightState? state, long playerId, string why)
    {
        if (!Context.IsMainPlayer || state == null)
            return;
        var (removed, empty) = this.Book.Remove(state, playerId);
        if (!removed)
            return;
        this.Monitor.Log($"Player {playerId} {why}; removed from the {state.Band} fight.", LogLevel.Trace);
        Band band = BandTable.ForKey(state.Band)!;
        if (empty)
            this.ResetFight(band, "no participants left");
        else
            this.BroadcastSnapshot(band, state);
    }

    public void OnPeerConnected(object? sender, PeerConnectedEventArgs e)
    {
        if (!Context.IsMainPlayer)
            return;
        // A late joiner needs the running fights to show the right gate prompt and lock state.
        foreach (FightState state in this.Book.All.ToList())
            this.BroadcastSnapshot(BandTable.ForKey(state.Band)!, state);
    }

    public void OnPeerDisconnected(object? sender, PeerDisconnectedEventArgs e)
    {
        if (!Context.IsMainPlayer)
            return;
        this.ReturnFloors.Forget(e.Peer.PlayerID);
        foreach (FightState state in this.Book.All.ToList())
            this.RemoveParticipant(state, e.Peer.PlayerID, "disconnected");
    }

    /// <summary>About once per second: participants, boss presence and AI suppression, origin gate re-placement.</summary>
    public void OnUpdateTicked(object? sender, UpdateTickedEventArgs e)
    {
        if (!Context.IsMainPlayer || !Context.IsWorldReady || !e.IsMultipleOf(60))
            return;

        foreach (FightState state in this.Book.All.ToList())
        {
            Band band = BandTable.ForKey(state.Band)!;
            GameLocation? arena = Game1.getLocationFromName(band.ArenaName);
            if (arena == null)
            {
                this.ResetFight(band, "arena missing");
                continue;
            }

            PollOutcome poll = this.Book.Poll(band.Key, InArena(arena), Messenger.NowMs);
            if (poll.Empty)
            {
                this.ResetFight(band, "no participants left");
                continue;
            }
            if (poll.Changed)
                this.BroadcastSnapshot(band, state);

            if (this.Kills.IsPending(band.Key))
            {
                // Gone with health left and no kill report within the grace: a real despawn.
                if (this.Kills.Expired(band.Key, Messenger.NowMs))
                    this.ResetFight(band, "boss despawned");
                continue;
            }

            // Backstop for D10: the boss left the arena without a NpcListChanged we handled.
            if (this.Bosses.TryGetValue(band.Key, out Monster? boss) && !arena.characters.Contains(boss))
            {
                this.OnBossGone(band, boss);
                continue;
            }
            if (boss != null)
                this.Suppress(boss);

            this.ReplaceOriginGate(state, band);
        }

        var inAnyArena = new HashSet<long>();
        foreach (Band band in BandTable.All)
        {
            if (Game1.getLocationFromName(band.ArenaName) is { } arena)
                inAnyArena.UnionWith(InArena(arena));
        }
        this.ReturnFloors.Prune(inAnyArena, Messenger.NowMs);
        this.ProtectFloors();
    }

    /// <summary>Vanilla UpdateMines10Minutes counts lifespan up on occupied levels, and clearInactiveMines unloads an
    /// unoccupied level deeper than every occupied one unless its lifespan is 0. The arena isn't a MineShaft, so the
    /// return floors and fight origin floors would unload (and re-roll without their gate); keep their lifespan at 0.</summary>
    private void ProtectFloors()
    {
        if (!Context.IsMainPlayer)
            return;
        var levels = this.ReturnFloors.Levels.Concat(this.Book.All.Select(s => s.OriginMineLevel)).Where(l => l > 0).ToHashSet();
        if (levels.Count == 0)
            return;
        foreach (MineShaft mine in MineShaft.activeMines)
        {
            if (levels.Contains(mine.mineLevel))
                this.Helper.Reflection.GetField<int>(mine, "lifespan").SetValue(0);
        }
    }

    /// <summary>After each 10-minute update (vanilla clears mines at the start of it, before lifespan counts up).</summary>
    public void OnTimeChanged(object? sender, TimeChangedEventArgs e) => this.ProtectFloors();

    private static HashSet<long> InArena(GameLocation arena)
        => Game1.getOnlineFarmers().Where(f => f.currentLocation?.NameOrUniqueName == arena.NameOrUniqueName).Select(f => f.UniqueMultiplayerID).ToHashSet();

    /// <summary>Late join (D4): if the origin floor is loaded again without a gate, put a bound gate back.</summary>
    private void ReplaceOriginGate(FightState state, Band band)
    {
        if (state.OriginX < 0)
            return; // debug fight: no origin gate
        MineShaft? mine = MineShaft.activeMines.FirstOrDefault(m => m.mineLevel == state.OriginMineLevel);
        if (mine == null || Gates.HasGate(mine))
            return;
        Vector2? tile = Gates.NearestClear(mine, new Vector2(state.OriginX, state.OriginY));
        if (tile != null)
            this.PlaceGate(mine, tile.Value, band);
    }

    // ---------- Boss (AI in BossController) ----------

    private void SpawnBoss(Band band, GameLocation arena, string fightId)
    {
        ArenaLayout layout = this.Content.GetLayout(band);
        var (bx, by) = layout.BossSpawn;
        // NPC.draw anchors the 48x48 frame (192x192 px at 4x) at Position + (0..192, -128..64); the hitbox is
        // (X+8, Y+16, 144, 32) (T1 Q5), so X - 48 centres the hitbox on the spawn tile.
        var boss = new Monster(band.BossName, new Vector2(bx * Game1.tileSize - 48, by * Game1.tileSize));
        boss.Sprite.SpriteWidth = 48;
        boss.Sprite.SpriteHeight = 48;
        boss.Sprite.UpdateSourceRect();
        boss.modData[BandTable.ModId + "/FightId"] = fightId;
        this.Suppress(boss);
        arena.characters.Add(boss);
        this.Bosses[band.Key] = boss;
        this.Controller.Start(band, boss, arena, layout);
    }

    /// <summary>Keeps vanilla AI and movement off (T1 Q6): stunTime skips behaviorAtGameTick and MovePosition, freezeMotion skips updateMovement.</summary>
    private void Suppress(Monster boss)
    {
        boss.stunTime.Value = int.MaxValue / 2;
        this.Helper.Reflection.GetField<bool>(boss, "freezeMotion").SetValue(true);
    }

    /// <summary>D10: the host sees the boss leave the arena's characters, whether a farmhand or the host killed it.</summary>
    public void OnNpcListChanged(object? sender, NpcListChangedEventArgs e)
    {
        if (!Context.IsMainPlayer)
            return;
        Band? band = BandTable.ForArena(e.Location.Name);
        if (band == null || !this.Bosses.TryGetValue(band.Key, out Monster? tracked))
            return;
        foreach (NPC npc in e.Removed)
        {
            if (ReferenceEquals(npc, tracked))
                this.OnBossGone(band, tracked);
        }
    }

    private void OnBossGone(Band band, Monster boss)
    {
        if (boss.Health <= 0)
        {
            this.OnBossKilled(band, boss);
            return;
        }
        // A remote kill can arrive as a removal with stale health (see KillWatch): wait for the killer's report.
        string? fightId = this.Book.ForBand(band.Key)?.FightId;
        if (fightId == null)
            this.ResetFight(band, "boss despawned");
        else if (this.Kills.OnGone(band.Key, fightId, Messenger.NowMs))
            this.OnBossKilled(band, boss);
        else
            this.Monitor.Log($"The {band.Key} boss left its arena with {boss.Health} HP; waiting {KillWatch.GraceMs} ms for a kill report.", LogLevel.Trace);
    }

    /// <summary>A farmhand or split-screen screen saw the boss die. Counts only for the band's running fight, from one
    /// of its participants, once the boss is really out of the arena (else the removal handler finishes it).</summary>
    private void HandleKillReport(MineBossMessage msg)
    {
        Band? band = BandTable.ForKey(msg.Band);
        FightState? state = band != null ? this.Book.ForBand(band.Key) : null;
        if (band == null || state == null || state.FightId != msg.FightId || !state.Participants.ContainsKey(msg.PlayerId))
            return;
        this.Kills.Report(band.Key, state.FightId);
        this.Bosses.TryGetValue(band.Key, out Monster? boss);
        GameLocation? arena = Game1.getLocationFromName(band.ArenaName);
        if (boss != null && arena?.characters.Contains(boss) == true)
            return;
        this.OnBossKilled(band, boss);
    }

    private void OnBossKilled(Band band, Monster? boss)
    {
        this.Kills.Forget(band.Key);
        GameLocation? arena = Game1.getLocationFromName(band.ArenaName);
        KillOutcome? kill = arena != null ? this.Book.Kill(band.Key, InArena(arena)) : null;
        if (kill == null)
            return; // already handled
        this.Bosses.Remove(band.Key);
        this.Controller.Stop(band);

        // Death row (BossRules.DeathRow, 6 frames, made by tools/import_boss_sheets.py), broadcast so every player in the arena sees it. The TAS draws from
        // its top-left, so it uses the boss sprite's drawn top-left (Position + (0, -128), see SpawnBoss) and its facing.
        if (boss != null)
        {
            Vector2 position = boss.Position + new Vector2(0, -128);
            bool flipped = boss.modData.TryGetValue(BossController.AnimKey, out string? anim) && BossRules.TryDecodeAnim(anim, out _, out _, out bool flip) && flip;
            var death = new TemporaryAnimatedSprite("Characters\\Monsters\\" + band.BossName, new Rectangle(0, BossRules.DeathRow * BossRules.FrameSize, BossRules.FrameSize, BossRules.FrameSize),
                120f, 6, 0, position, false, flipped, (position.Y + 32f) / 10000f, 0f, Color.White, 4f, 0f, 0f, 0f);
            Game1.Multiplayer.broadcastSprites(arena!, death);
        }

        this.RemoveGates(band);
        this.Monitor.Log($"The {band.Key} boss was defeated (fight {kill.Value.FightId}); souls for {kill.Value.Recipients.Count} player(s).", LogLevel.Debug);
        this.Messenger.Broadcast(new MineBossMessage
        {
            Type = MessageType.BossDefeated,
            Band = band.Key,
            FightId = kill.Value.FightId,
            ParticipantIds = kill.Value.Recipients.ToList()
        });
        this.BroadcastSnapshot(band, null, kill.Value.FightId);
    }

    /// <summary>Ends a band's fight without a kill: despawn, remove gates, tell everyone (D4, D8).</summary>
    private void ResetFight(Band band, string why)
    {
        FightState? state = this.Book.End(band.Key);
        this.Kills.Forget(band.Key);
        this.Controller.Stop(band);
        if (this.Bosses.Remove(band.Key, out Monster? boss))
            Game1.getLocationFromName(band.ArenaName)?.characters.Remove(boss);
        this.RemoveGates(band);
        if (state == null)
            return;
        this.Monitor.Log($"The {band.Key} fight {state.FightId} was reset: {why}.", LogLevel.Debug);
        this.Messenger.Broadcast(new MineBossMessage { Type = MessageType.FightReset, Band = band.Key, FightId = state.FightId });
        this.BroadcastSnapshot(band, null, state.FightId);
    }

    private void BroadcastSnapshot(Band band, FightState? state, string? endedFightId = null)
    {
        this.Messenger.Broadcast(new MineBossMessage
        {
            Type = MessageType.FightStateSnapshot,
            Band = band.Key,
            FightId = state?.FightId ?? endedFightId ?? "",
            Active = state != null,
            Revision = ++this.Revision,
            ParticipantIds = state?.Participants.Keys.ToList() ?? new List<long>()
        });
    }

    // ---------- Day and session ----------

    /// <summary>Nothing custom is saved mid-fight (D8): end every fight and empty the arenas.</summary>
    public void OnDayEnding(object? sender, DayEndingEventArgs e)
    {
        if (!Context.IsMainPlayer)
            return;
        foreach (Band band in BandTable.All)
            this.ResetFight(band, "day ended");
        this.ReturnFloors.Clear();
        this.ClearArenas();
    }

    /// <summary>Removes leftover monsters and projectiles from the arenas (for example after a crash mid-fight).</summary>
    public void ClearArenas()
    {
        if (!Context.IsMainPlayer)
            return;
        foreach (Band band in BandTable.All)
        {
            GameLocation? arena = Game1.getLocationFromName(band.ArenaName);
            if (arena == null)
                continue;
            arena.characters.RemoveWhere(c => c is Monster);
            arena.projectiles.Clear();
        }
    }

    public void Clear()
    {
        this.Book.Clear();
        this.ReturnFloors.Clear();
        this.Bosses.Clear();
        this.Kills.Clear();
        this.Controller.Clear();
    }

    // ---------- Debug commands (host only) ----------

    public bool IsActive(Band band) => this.Book.ForBand(band.Key) != null;

    /// <summary>minebosses_kill: kills the running bosses (only the one whose arena you're in, if any).</summary>
    public int DebugKill(GameLocation? here)
    {
        if (!Context.IsMainPlayer)
            return 0;
        Band? inArena = BandTable.ForArena(here?.Name);
        int killed = 0;
        foreach (FightState state in this.Book.All.ToList())
        {
            Band band = BandTable.ForKey(state.Band)!;
            if (inArena != null && inArena != band)
                continue;
            this.Bosses.TryGetValue(band.Key, out Monster? boss);
            if (boss != null)
                boss.Health = 0;
            this.OnBossKilled(band, boss); // untracks the boss first, so the removal below isn't seen as a despawn
            if (boss != null)
                Game1.getLocationFromName(band.ArenaName)?.characters.Remove(boss);
            killed++;
        }
        return killed;
    }
}
