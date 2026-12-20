using System.Linq;
using GenericModConfigMenu;
using Microsoft.Xna.Framework;
using StardewModdingAPI;
using StardewModdingAPI.Events;
using StardewValley;
using StardewValley.Locations;

namespace MineBosses;

internal sealed class ModEntry : Mod
{
    private const string GmcmId = "spacechase0.GenericModConfigMenu";

    private ModConfig Config = null!;
    private ContentData Content = null!;
    private Messenger Messenger = null!;
    private FightHost Host = null!;
    private FightClient Client = null!;
    private BossController Controller = null!;
    private BossView View = null!;

    public override void Entry(IModHelper helper)
    {
        this.Config = helper.ReadConfig<ModConfig>();
        this.Config.Normalize();

        this.Content = new ContentData(helper, () => this.Config);
        helper.Events.Content.AssetRequested += this.Content.OnAssetRequested;
        helper.Events.Content.LocaleChanged += (_, _) => this.Content.InvalidateData();
        helper.Events.GameLoop.GameLaunched += this.OnGameLaunched;

        this.Messenger = new Messenger(helper, this.ModManifest.UniqueID);
        this.Controller = new BossController(helper, this.Monitor, this.Messenger);
        this.Host = new FightHost(helper, this.Monitor, this.Messenger, this.Content, () => this.Config, this.Controller);
        this.View = new BossView(helper, this.Monitor, band => this.Client.IsParticipant(band), band => this.Client.OpenExitTile(band), band => this.Client.ArenaFloor(band));
        this.Client = new FightClient(helper, this.Messenger, this.Host, this.Content, this.View);
        ExitLock.Apply(this.ModManifest.UniqueID, this.Client.IsLockedIn, () => helper.Translation.Get("exit.locked"), this.Monitor);
        GateDraw.Apply(this.ModManifest.UniqueID, this.Monitor);
        GameLocation.RegisterTileAction(ContentData.ExitTileAction, this.Client.OnExitAction);

        helper.Events.Multiplayer.ModMessageReceived += this.Messenger.OnModMessageReceived;
        helper.Events.Multiplayer.PeerConnected += this.Host.OnPeerConnected;
        helper.Events.Multiplayer.PeerDisconnected += this.Host.OnPeerDisconnected;
        helper.Events.World.ObjectListChanged += this.Host.OnObjectListChanged;
        helper.Events.World.NpcListChanged += this.Host.OnNpcListChanged;
        helper.Events.World.NpcListChanged += this.Client.OnNpcListChanged;
        helper.Events.GameLoop.UpdateTicked += this.OnUpdateTicked;
        helper.Events.GameLoop.UpdateTicked += this.Host.OnUpdateTicked;
        helper.Events.GameLoop.TimeChanged += this.Host.OnTimeChanged;
        helper.Events.GameLoop.UpdateTicked += this.Controller.OnUpdateTicked;
        helper.Events.GameLoop.UpdateTicked += this.View.OnUpdateTicked;
        helper.Events.Display.RenderedWorld += this.View.OnRenderedWorld;
        helper.Events.Display.RenderedHud += this.View.OnRenderedHud;
        helper.Events.Input.ButtonPressed += this.Client.OnButtonPressed;
        helper.Events.Player.Warped += this.Client.OnWarped;
        helper.Events.GameLoop.DayEnding += this.Host.OnDayEnding;
        helper.Events.GameLoop.DayEnding += (_, _) => this.Client.ResetScreen();
        helper.Events.GameLoop.DayStarted += (_, _) => this.Host.ClearArenas();
        helper.Events.GameLoop.DayStarted += (_, _) => this.Messenger.OnDayStarted();
        helper.Events.GameLoop.ReturnedToTitle += (_, _) =>
        {
            this.Host.Clear();
            this.Client.ResetAllScreens();
            this.View.ResetAllScreens();
            this.Messenger.Reset();
        };

        if (this.Config.EnableDebugCommands)
            this.AddDebugCommands();
    }

    /// <summary>Every screen drains the shared inbox: the host's main screen acts on requests, every screen on host events.</summary>
    private void OnUpdateTicked(object? sender, UpdateTickedEventArgs e)
    {
        if (!Context.IsWorldReady)
            return;
        this.Messenger.Drain(msg =>
        {
            if (Context.IsMainPlayer)
                this.Host.Handle(msg);
            this.Client.Handle(msg);
        });
    }

    // ---------- Debug commands (EnableDebugCommands) ----------

    private void AddDebugCommands()
    {
        var cmd = this.Helper.ConsoleCommands;
        cmd.Add("minebosses_gate", "Host only. Places a fog gate next to you on mine floors 1-119.", (_, _) => this.DebugGate());
        cmd.Add("minebosses_fight", "Host only. Starts or joins a band's fight without a gate and warps you in.\nUsage: minebosses_fight <brown|shadow|frost|castle|lava|crimson>", (_, args) => this.DebugFight(args));
        cmd.Add("minebosses_kill", "Host only. Kills the running boss (the one in your arena, or all of them).", (_, _) => this.DebugKill());
        cmd.Add("minebosses_selftest", "Runs the pure rule selftests (bands, gates, joins, participants, souls, exit lock).", (_, _) =>
        {
            int failures = SelfTest.Run(line => this.Monitor.Log(line, line.StartsWith("FAIL") ? LogLevel.Error : LogLevel.Info));
            this.Monitor.Log(failures == 0 ? "Selftest passed." : $"Selftest failed: {failures} case(s).", failures == 0 ? LogLevel.Info : LogLevel.Error);
        });
    }

    private bool RequireHostInWorld()
    {
        if (Context.IsWorldReady && Context.IsMainPlayer)
            return true;
        this.Monitor.Log("Load a save as the host first.", LogLevel.Warn);
        return false;
    }

    private void DebugGate()
    {
        if (!this.RequireHostInWorld())
            return;
        if (Game1.currentLocation is not MineShaft mine || BandTable.ForFloor(mine.mineLevel) is not { } band)
        {
            this.Monitor.Log("Go to mine floors 1-119 first.", LogLevel.Warn);
            return;
        }
        Vector2? tile = Gates.NearestClear(mine, Game1.player.Tile + Utility.DirectionsTileVectors[Game1.player.FacingDirection]);
        if (tile == null || !this.Host.PlaceGate(mine, tile.Value, band))
            this.Monitor.Log("No gate placed: this floor already has one, or there's no clear tile nearby.", LogLevel.Warn);
        else
            this.Monitor.Log($"Placed a {band.Key} gate at {tile.Value}.", LogLevel.Info);
    }

    private void DebugFight(string[] args)
    {
        if (!this.RequireHostInWorld())
            return;
        Band? band = BandTable.ForKey(args.FirstOrDefault());
        if (band == null)
        {
            this.Monitor.Log($"Usage: minebosses_fight <{string.Join("|", BandTable.All.Select(b => b.Key))}>", LogLevel.Warn);
            return;
        }
        // Entry floor: the current floor if it's in the band, else the band's first floor.
        int level = Game1.currentLocation is MineShaft mine && BandTable.ForFloor(mine.mineLevel) == band ? mine.mineLevel : band.MinFloor;
        this.Client.RequestJoin(band, level, -1, -1, debug: true);
    }

    private void DebugKill()
    {
        if (!this.RequireHostInWorld())
            return;
        int killed = this.Host.DebugKill(Game1.currentLocation);
        this.Monitor.Log(killed > 0 ? $"Killed {killed} boss(es)." : "No fight is running.", killed > 0 ? LogLevel.Info : LogLevel.Warn);
    }

    private void OnGameLaunched(object? sender, GameLaunchedEventArgs e)
    {
        var gmcm = this.Helper.ModRegistry.GetApi<IGenericModConfigMenuApi>(GmcmId);
        if (gmcm == null)
            return;

        IManifest m = this.ModManifest;
        ITranslationHelper t = this.Helper.Translation;
        gmcm.Register(m,
            reset: () => this.Config = new ModConfig(),
            save: () =>
            {
                this.Config.Normalize();
                this.Helper.WriteConfig(this.Config);
                this.Content.InvalidateData(); // boss stats depend on the multipliers
            });
        gmcm.AddNumberOption(m, () => (float)this.Config.GateSpawnChance, v => this.Config.GateSpawnChance = v,
            () => t.Get("config.gate-chance.name"), () => t.Get("config.gate-chance.tooltip"),
            min: 0f, max: 0.05f, interval: 0.001f, formatValue: v => $"{v * 100:0.0}%");
        gmcm.AddNumberOption(m, () => (float)this.Config.BossHealthMultiplier, v => this.Config.BossHealthMultiplier = v,
            () => t.Get("config.health.name"), () => t.Get("config.health.tooltip"),
            min: 0.1f, max: 5f, interval: 0.1f, formatValue: v => $"x{v:0.0}");
        gmcm.AddNumberOption(m, () => (float)this.Config.BossDamageMultiplier, v => this.Config.BossDamageMultiplier = v,
            () => t.Get("config.damage.name"), () => t.Get("config.damage.tooltip"),
            min: 0.1f, max: 5f, interval: 0.1f, formatValue: v => $"x{v:0.0}");
        gmcm.AddBoolOption(m, () => this.Config.EnableDebugCommands, v => this.Config.EnableDebugCommands = v,
            () => t.Get("config.debug.name"), () => t.Get("config.debug.tooltip"));
    }
}
