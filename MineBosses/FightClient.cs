using System.Collections.Generic;
using System.Linq;
using Microsoft.Xna.Framework;
using StardewModdingAPI;
using StardewModdingAPI.Events;
using StardewModdingAPI.Utilities;
using StardewValley;
using StardewValley.Locations;
using StardewValley.Monsters;
using SObject = StardewValley.Object;

namespace MineBosses;

/// <summary>Per-screen player side: gate prompt, join request and warp, exit lock state, exit tile, souls. Each screen
/// grants items only to its own Game1.player.</summary>
internal sealed class FightClient
{
    /// <summary>GateX/GateY: the gate used to enter, -1 for a debug fight.</summary>
    private sealed record LocalFight(Band Band, string FightId, int EntryLevel, int OriginLevel, int GateX, int GateY);
    private sealed record GateReturn(int Level, Vector2 Gate);
    private sealed record PendingJoin(string RequestId, long SentMs);

    private const long PendingJoinTimeoutMs = 10_000;

    private readonly IModHelper Helper;
    private readonly Messenger Messenger;
    private readonly FightHost Host;
    private readonly ContentData Content;
    private readonly BossView View;

    /// <summary>The host's latest FightStateSnapshot per band key.</summary>
    private readonly PerScreen<Dictionary<string, MineBossMessage>> Snapshots = new(() => new Dictionary<string, MineBossMessage>());
    /// <summary>The fight this screen's player joined (from JoinAck) and their exit floors.</summary>
    private readonly PerScreen<LocalFight?> Fight = new();
    private readonly PerScreen<PendingJoin?> Pending = new();
    /// <summary>Set when this screen's player takes the arena exit: put them next to the gate on arrival.</summary>
    private readonly PerScreen<GateReturn?> PendingGateReturn = new();
    /// <summary>Fight ids this screen already got a soul for (D11 dedupe).</summary>
    private readonly PerScreen<HashSet<string>> SoulsGranted = new(() => new HashSet<string>());

    public FightClient(IModHelper helper, Messenger messenger, FightHost host, ContentData content, BossView view)
    {
        this.Helper = helper;
        this.Messenger = messenger;
        this.Host = host;
        this.Content = content;
        this.View = view;
    }

    private string T(string key, object? tokens = null) => this.Helper.Translation.Get(key, tokens).ToString();

    private static void Hud(string text, int type = HUDMessage.error_type) => Game1.addHUDMessage(new HUDMessage(text, type));

    // ---------- Exit lock state (D13) ----------

    /// <summary>Whether this screen's player is locked into a fight (see FightRules.IsLockedIn for the pending window).</summary>
    public bool IsLockedIn()
    {
        LocalFight? fight = this.Fight.Value;
        if (fight == null)
            return false;
        this.Snapshots.Value.TryGetValue(fight.Band.Key, out MineBossMessage? snap);
        return FightRules.IsLockedIn(
            inArena: Game1.player.currentLocation?.Name == fight.Band.ArenaName,
            snapshotActive: snap?.Active == true,
            snapshotFightId: snap?.FightId,
            myFightId: fight.FightId,
            listed: snap?.ParticipantIds.Contains(Game1.player.UniqueMultiplayerID) == true);
    }

    /// <summary>Whether this screen's player is in the band's arena and listed in its running fight (HUD bar).</summary>
    public bool IsParticipant(Band band)
    {
        return Game1.player.currentLocation?.Name == band.ArenaName
            && this.Snapshots.Value.TryGetValue(band.Key, out MineBossMessage? snap)
            && snap.Active
            && snap.ParticipantIds.Contains(Game1.player.UniqueMultiplayerID);
    }

    // ---------- Gate interaction (D3) ----------

    public void OnButtonPressed(object? sender, ButtonPressedEventArgs e)
    {
        if (!Context.IsWorldReady || !Context.CanPlayerMove || !e.Button.IsActionButton() || Game1.currentLocation is not MineShaft mine)
            return;
        Vector2 grab = e.Cursor.GrabTile;
        SObject? gate = Gates.At(mine, grab);
        if (gate == null || !Utility.tileWithinRadiusOfPlayer((int)grab.X, (int)grab.Y, 1, Game1.player))
            return;
        this.Helper.Input.Suppress(e.Button);
        Band? band = Gates.BandOf(gate, mine);
        if (band == null)
            return;

        bool running = this.Snapshots.Value.TryGetValue(band.Key, out MineBossMessage? snap) && snap.Active;
        string question = this.T(running ? "gate.prompt.join" : "gate.prompt.enter", new { boss = this.T($"boss.{band.Key}.name") });
        int level = mine.mineLevel;
        Vector2 tile = gate.TileLocation;
        mine.createQuestionDialogue(question,
            new[] { new Response("Yes", this.T("gate.answer.yes")), new Response("No", this.T("gate.answer.no")) },
            (_, answer) =>
            {
                if (answer == "Yes")
                    this.RequestJoin(band, level, (int)tile.X, (int)tile.Y, debug: false);
            });
    }

    /// <summary>Sends JoinRequest (D7). The host's own player goes straight to the same handler.</summary>
    public void RequestJoin(Band band, int gateLevel, int gateX, int gateY, bool debug)
    {
        if (this.Pending.Value is { } p && Messenger.NowMs - p.SentMs < PendingJoinTimeoutMs)
            return; // one request in flight per screen
        var req = new MineBossMessage
        {
            Type = MessageType.JoinRequest,
            EventId = Messenger.NewId(),
            RequestId = Messenger.NewId(),
            PlayerId = Game1.player.UniqueMultiplayerID,
            Band = band.Key,
            GateLevel = gateLevel,
            GateX = gateX,
            GateY = gateY
        };
        this.Pending.Value = new PendingJoin(req.RequestId, Messenger.NowMs);
        if (Context.IsMainPlayer)
            this.Host.HandleJoin(req, debug);
        else
            this.Messenger.Broadcast(req);
    }

    // ---------- Messages ----------

    public void Handle(MineBossMessage msg)
    {
        long me = Game1.player.UniqueMultiplayerID;
        Band? band = BandTable.ForKey(msg.Band);
        switch (msg.Type)
        {
            case MessageType.FightStateSnapshot:
                Dictionary<string, MineBossMessage> snaps = this.Snapshots.Value;
                if (band != null && (!snaps.TryGetValue(band.Key, out MineBossMessage? old) || msg.Revision > old.Revision))
                    snaps[band.Key] = msg;
                break;

            case MessageType.JoinAck when msg.PlayerId == me && this.Pending.Value?.RequestId == msg.RequestId && band != null:
                this.Pending.Value = null;
                this.Fight.Value = new LocalFight(band, msg.FightId, msg.GateLevel, msg.OriginMineLevel, msg.GateX, msg.GateY);
                var (px, py) = this.Content.GetLayout(band).PlayerEntry;
                ExitLock.RunBypassed(() => Game1.warpFarmer(band.ArenaName, px, py, Game1.up));
                break;

            case MessageType.JoinDenied when msg.PlayerId == me && this.Pending.Value?.RequestId == msg.RequestId:
                this.Pending.Value = null;
                Hud(this.T(msg.Reason == FightRules.DenyStale ? "gate.stale" : "gate.denied"));
                break;

            case MessageType.AoeStrike when band != null:
                this.View.QueueStrike(msg);
                break;

            case MessageType.BossDefeated when band != null:
                if (FightRules.ShouldGrantSoul(msg.ParticipantIds, me, this.SoulsGranted.Value, msg.FightId))
                {
                    Item soul = ItemRegistry.Create(band.SoulQualifiedId);
                    Game1.player.addItemByMenuIfNecessary(soul);
                    Hud(this.T("soul.received", new { soul = soul.DisplayName }), HUDMessage.newQuest_type);
                }
                if (Game1.player.currentLocation?.Name == band.ArenaName)
                    Hud(this.T("fight.won"), HUDMessage.newQuest_type);
                break;

            case MessageType.FightReset when this.Fight.Value?.FightId == msg.FightId && band != null
                && Game1.player.currentLocation?.Name == band.ArenaName:
                Hud(this.T("fight.reset"));
                break;
        }
    }

    /// <summary>Non-host screens (farmhands, split-screen screen 2): the host may see a boss this screen killed leave
    /// with stale health (see KillWatch), so the screen that saw it die tells the host.</summary>
    public void OnNpcListChanged(object? sender, NpcListChangedEventArgs e)
    {
        if (Context.IsMainPlayer || BandTable.ForArena(e.Location.Name) is not { } band)
            return;
        foreach (NPC npc in e.Removed)
        {
            if (npc is not Monster { Health: <= 0 } boss || !boss.modData.TryGetValue(BandTable.ModId + "/FightId", out string? fightId))
                continue;
            this.Messenger.Broadcast(new MineBossMessage
            {
                Type = MessageType.BossKillReport,
                PlayerId = Game1.player.UniqueMultiplayerID,
                Band = band.Key,
                FightId = fightId
            });
        }
    }

    // ---------- Leaving (D6, D8) ----------

    /// <summary>The exit tile of the arena this screen's player stands in, once the exit is open for them (no running
    /// fight there, or not locked into it); null otherwise. BossView highlights it.</summary>
    public Point? OpenExitTile(Band band)
    {
        if (Game1.player.currentLocation?.Name != band.ArenaName || this.IsLockedIn())
            return null;
        if (this.Snapshots.Value.TryGetValue(band.Key, out MineBossMessage? snap) && snap.Active)
            return null;
        var (x, y) = this.Content.GetLayout(band).Exit;
        return new Point(x, y);
    }

    /// <summary>The arena's 'X' tile: open unless this player is locked into the running fight.</summary>
    public bool OnExitAction(GameLocation location, string[] args, Farmer who, Point tile)
    {
        Band? band = BandTable.ForArena(location.Name);
        if (band == null || !who.IsLocalPlayer)
            return false;
        if (this.IsLockedIn())
        {
            Hud(this.T("exit.locked"));
            return true;
        }
        LocalFight? fight = this.Fight.Value?.Band == band ? this.Fight.Value : null;
        int level = FightRules.ExitLevel(fight?.EntryLevel, fight?.OriginLevel, band.MinFloor);
        this.PendingGateReturn.Value = fight != null && fight.GateX >= 0 && level == fight.EntryLevel
            ? new GateReturn(level, new Vector2(fight.GateX, fight.GateY))
            : null;
        ExitLock.RunBypassed(() => Game1.enterMine(level));
        return true;
    }

    /// <summary>The floor number shown in an arena: the floor this screen's player returns to, until they leave.</summary>
    public int? ArenaFloor(Band band)
    {
        if (Game1.player.currentLocation?.Name != band.ArenaName || this.Fight.Value is not { } fight || fight.Band != band)
            return null;
        return FightRules.ExitLevel(fight.EntryLevel, fight.OriginLevel, band.MinFloor);
    }

    /// <summary>Player.Warped only fires for local players, so the leaver tells the host (D8a).</summary>
    public void OnWarped(object? sender, WarpedEventArgs e)
    {
        if (e.IsLocalPlayer && this.PendingGateReturn.Value is { } back && BandTable.ForArena(e.NewLocation?.Name) == null)
        {
            this.PendingGateReturn.Value = null;
            if (e.NewLocation is MineShaft mine && mine.mineLevel == back.Level)
                PlaceNearGate(e.Player, mine, back.Gate);
        }

        if (!e.IsLocalPlayer || this.Fight.Value is not { } fight || e.OldLocation?.Name != fight.Band.ArenaName || e.NewLocation?.Name == fight.Band.ArenaName)
            return;
        this.Fight.Value = null;
        this.Messenger.Broadcast(new MineBossMessage
        {
            Type = MessageType.ParticipantLeft,
            PlayerId = e.Player.UniqueMultiplayerID,
            Band = fight.Band.Key,
            FightId = fight.FightId
        });
    }

    /// <summary>Puts a player returning from the arena just below or beside the floor's gate (it may have been placed
    /// again elsewhere), else below the remembered gate tile if passable; otherwise the vanilla entrance stays.</summary>
    private static void PlaceNearGate(Farmer player, MineShaft mine, Vector2 gateTile)
    {
        Vector2? gate = mine.objects.Pairs.Where(p => Gates.IsGate(p.Value)).Select(p => (Vector2?)p.Key).FirstOrDefault();
        Vector2? tile = gate != null
            ? Gates.NearestClear(mine, gate.Value + new Vector2(0, 1))
            : IsOpen(mine, gateTile + new Vector2(0, 1)) ? gateTile + new Vector2(0, 1) : null;
        if (tile == null)
            return;
        player.setTileLocation(tile.Value);
        player.faceDirection(Game1.down);
    }

    private static bool IsOpen(MineShaft mine, Vector2 tile)
        => mine.isTileOnMap(tile) && mine.isTilePassable(tile) && !mine.objects.ContainsKey(tile);

    /// <summary>Clears this screen's state (day end); the host's snapshots refill it.</summary>
    public void ResetScreen()
    {
        this.Fight.Value = null;
        this.PendingGateReturn.Value = null;
        this.Pending.Value = null;
        this.Snapshots.Value.Clear();
    }

    public void ResetAllScreens()
    {
        this.Snapshots.ResetAllScreens();
        this.Fight.ResetAllScreens();
        this.Pending.ResetAllScreens();
        this.PendingGateReturn.ResetAllScreens();
        this.SoulsGranted.ResetAllScreens();
    }
}
