using System;
using System.Collections.Generic;
using System.Linq;
using Microsoft.Xna.Framework;
using Microsoft.Xna.Framework.Graphics;
using StardewModdingAPI;
using StardewModdingAPI.Events;
using StardewModdingAPI.Utilities;
using StardewValley;
using StardewValley.BellsAndWhistles;
using StardewValley.Menus;
using StardewValley.Monsters;

namespace MineBosses;

/// <summary>Every screen (host, split-screen, farmhands): applies the host's boss animation state to the sprite, shows
/// AoE telegraphs and damages only this screen's Game1.player at impact (D12), and draws the boss HP bar.</summary>
internal sealed class BossView
{
    private sealed record Strike(string Band, Vector2 Center, float Radius, int Damage, long StartMs, long DueMs, string Debuff);
    private sealed class AnimState
    {
        public int Seq;
        public long StartMs;
    }

    private const int MsPerFrame = 110;

    private readonly IModHelper Helper;
    private readonly Func<Band, bool> IsParticipant;
    private readonly Func<Band, Point?> OpenExitTile;
    private readonly Func<Band, int?> ArenaFloor;

    /// <summary>Strikes telegraphed on this screen, waiting for impact.</summary>
    private readonly PerScreen<List<Strike>> Strikes = new(() => new List<Strike>());
    /// <summary>Static, not PerScreen: split-screen screens share the boss's Sprite, so they share its timing too.</summary>
    private static readonly Dictionary<string, AnimState> Anim = new();
    private static IMonitor Monitor = null!;
    /// <summary>Whether the sprite-size reset was already logged this session (logged once, fixed every time).</summary>
    private static bool LoggedSizeReset;

    public BossView(IModHelper helper, IMonitor monitor, Func<Band, bool> isParticipant, Func<Band, Point?> openExitTile, Func<Band, int?> arenaFloor)
    {
        Monitor = monitor;
        this.ArenaFloor = arenaFloor;
        this.Helper = helper;
        this.IsParticipant = isParticipant;
        this.OpenExitTile = openExitTile;
    }

    private static Band? CurrentArena() => BandTable.ForArena(Game1.player.currentLocation?.Name);

    private static Monster? FindBoss(GameLocation location, Band band)
        => location.characters.OfType<Monster>().FirstOrDefault(m => m.Name == band.BossName && m.Health > 0);

    // ---------- AoeStrike (D12) ----------

    /// <summary>Called from FightClient.Handle for each AoeStrike this screen drains: queue the telegraph if this
    /// screen's player is in that arena.</summary>
    public void QueueStrike(MineBossMessage msg)
    {
        if (CurrentArena() is not { } band || band.Key != msg.Band)
            return;
        long now = Messenger.NowMs;
        this.Strikes.Value.Add(new Strike(band.Key, new Vector2(msg.CenterX, msg.CenterY), msg.Radius, msg.Damage, now, now + msg.DelayTicks * 1000L / 60, msg.Debuff ?? ""));
    }

    public void OnUpdateTicked(object? sender, UpdateTickedEventArgs e)
    {
        if (!Context.IsWorldReady)
            return;
        this.ResolveStrikes();
        Band? band = CurrentArena();
        Monster? boss = band != null ? FindBoss(Game1.player.currentLocation, band) : null;
        if (boss != null && band != null)
            ApplyAnim(boss, band.Key);
        UpdateGlow(band?.ArenaAmbientLight != null && boss is { IsInvisible: false } ? boss : null); // a hidden boss goes dark
    }

    // ---------- Boss glow in dark arenas ----------

    private const string GlowLightId = BandTable.ModId + "_BossGlow";

    /// <summary>Pass the boss only in a dark arena, else null (removes the light). Keeps a light on the boss so its glowing eyes and mouth stay readable. Like vanilla
    /// Ghost.updateAnimation it uses Game1.currentLightSources, which is per screen and cleared on warp.</summary>
    private static void UpdateGlow(Monster? boss)
    {
        if (boss == null)
        {
            Game1.currentLightSources.Remove(GlowLightId);
            return;
        }
        Vector2 center = boss.GetBoundingBox().Center.ToVector2();
        if (Game1.currentLightSources.TryGetValue(GlowLightId, out LightSource? light))
            light.position.Value = center;
        else
        {
            // Light colors are subtracted: (65, 165, 45) leaves the boss's violet glow (~190, 90, 210).
            Game1.currentLightSources.Add(GlowLightId, new LightSource(GlowLightId, LightSource.lantern, center, 2.5f, new Color(65, 165, 45),
                LightSource.LightContext.None, 0, Game1.player.currentLocation.NameOrUniqueName));
        }
    }

    private void ResolveStrikes()
    {
        List<Strike> strikes = this.Strikes.Value;
        if (strikes.Count == 0)
            return;
        long now = Messenger.NowMs;
        Band? here = CurrentArena();
        for (int i = strikes.Count - 1; i >= 0; i--)
        {
            Strike s = strikes[i];
            if (here?.Key != s.Band)
            {
                strikes.RemoveAt(i); // left the arena: the strike can't reach this player
                continue;
            }
            if (now < s.DueMs)
                continue;
            strikes.RemoveAt(i);
            if (strikes.All(o => o.DueMs != s.DueMs)) // one sound per batch landing together (rain, quake)
                Game1.playSound(s.Radius >= 1.5f * Game1.tileSize ? "explosion" : "boulderBreak");
            Vector2 p = Game1.player.GetBoundingBox().Center.ToVector2();
            if (Game1.player.health > 0 && BossRules.InAoe(p.X, p.Y, s.Center.X, s.Center.Y, s.Radius))
            {
                Game1.player.takeDamage(s.Damage, false, null); // only this screen's own player
                this.ApplyDebuff(s.Debuff);
            }
        }
    }

    private const string ChillBuffId = BandTable.ModId + "_Chill";

    /// <summary>"chill": 2.5 s of -2 speed, with the Frozen Tear as its icon.</summary>
    private void ApplyDebuff(string debuff)
    {
        if (debuff != "chill")
            return;
        var effects = new StardewValley.Buffs.BuffEffects();
        effects.Speed.Value = -2;
        var icon = ItemRegistry.GetDataOrErrorItem("(O)84");
        Game1.player.applyBuff(new Buff(ChillBuffId, duration: 2500, iconTexture: icon.GetTexture(), iconSheetIndex: icon.SpriteIndex,
            effects: effects, isDebuff: true, displayName: this.Helper.Translation.Get("buff.chill")));
    }

    /// <summary>Red pulsing disc on the ground that fills in as the impact nears; a pulsing gold frame on the open exit.</summary>
    public void OnRenderedWorld(object? sender, RenderedWorldEventArgs e)
    {
        if (CurrentArena() is not { } band)
            return;
        if (this.OpenExitTile(band) is { } exit)
            DrawOpenExit(e.SpriteBatch, exit);
        List<Strike> strikes = this.Strikes.Value;
        if (strikes.Count == 0)
            return;
        const int cell = 16;
        long now = Messenger.NowMs;
        foreach (Strike s in strikes)
        {
            float progress = Math.Clamp((now - s.StartMs) / (float)Math.Max(1, s.DueMs - s.StartMs), 0, 1);
            float pulse = 0.5f + 0.5f * (float)Math.Sin(now / 60.0);
            Color fill = Color.Red * (0.15f + 0.35f * progress + 0.1f * pulse);
            int r = (int)s.Radius;
            for (int dx = -r; dx < r; dx += cell)
            {
                for (int dy = -r; dy < r; dy += cell)
                {
                    float cx = dx + cell / 2f, cy = dy + cell / 2f;
                    if (cx * cx + cy * cy > s.Radius * s.Radius)
                        continue;
                    Vector2 local = Game1.GlobalToLocal(Game1.viewport, s.Center + new Vector2(dx, dy));
                    e.SpriteBatch.Draw(Game1.staminaRect, new Rectangle((int)local.X, (int)local.Y, cell, cell), fill);
                }
            }
        }
    }

    /// <summary>Marks the exit tile as open: a translucent gold fill with a frame, pulsing gently.</summary>
    private static void DrawOpenExit(SpriteBatch b, Point tile)
    {
        float pulse = 0.5f + 0.5f * (float)Math.Sin(Messenger.NowMs / 250.0);
        Vector2 local = Game1.GlobalToLocal(Game1.viewport, new Vector2(tile.X * Game1.tileSize, tile.Y * Game1.tileSize));
        var r = new Rectangle((int)local.X, (int)local.Y, Game1.tileSize, Game1.tileSize);
        Color gold = Color.Gold;
        b.Draw(Game1.staminaRect, r, gold * (0.15f + 0.2f * pulse));
        const int t = 4;
        Color edge = gold * (0.6f + 0.4f * pulse);
        b.Draw(Game1.staminaRect, new Rectangle(r.X, r.Y, r.Width, t), edge);
        b.Draw(Game1.staminaRect, new Rectangle(r.X, r.Bottom - t, r.Width, t), edge);
        b.Draw(Game1.staminaRect, new Rectangle(r.X, r.Y, t, r.Height), edge);
        b.Draw(Game1.staminaRect, new Rectangle(r.Right - t, r.Y, t, r.Height), edge);
    }

    // ---------- Animation (T1 Q5: currentFrame and flip don't sync) ----------

    private static void ApplyAnim(Monster boss, string band)
    {
        if (!boss.modData.TryGetValue(BossController.AnimKey, out string? value) || !BossRules.TryDecodeAnim(value, out BossAnim anim, out int seq, out bool flip))
            return;
        long now = Messenger.NowMs;
        if (!Anim.TryGetValue(boss.Name, out AnimState? state) || state.Seq != seq)
            Anim[boss.Name] = state = new AnimState { Seq = seq, StartMs = now };

        int frame = BossRules.FrameIndex(BossRules.Clip(band, anim), now - state.StartMs, MsPerFrame);
        AnimatedSprite sprite = boss.Sprite;
        // FightHost sets a 48x48 frame once at spawn, but the game can rebuild the sprite at its 16-px default (and
        // farmhands may never get the size). The sheet is then cut into 16-px pieces: a sliver of one frame, then an
        // empty cell. Put the size back whenever it isn't 48x48.
        if (sprite.SpriteWidth != BossRules.FrameSize || sprite.SpriteHeight != BossRules.FrameSize)
        {
            if (!LoggedSizeReset)
            {
                LoggedSizeReset = true;
                Monitor.Log($"Boss {boss.Name} sprite was {sprite.SpriteWidth}x{sprite.SpriteHeight} (texture {sprite.Texture?.Width}x{sprite.Texture?.Height}); "
                    + $"restoring {BossRules.FrameSize}x{BossRules.FrameSize}. Further resets are fixed silently.", LogLevel.Warn);
            }
            sprite.SpriteWidth = BossRules.FrameSize;
            sprite.SpriteHeight = BossRules.FrameSize;
            sprite.UpdateSourceRect();
        }
        var current = sprite.CurrentAnimation;
        bool same = sprite.currentFrame == frame && current is { Count: 1 } && current[0].frame == frame && current[0].flip == flip;
        if (same)
            return;
        // A single long frame: the farmhand-side animateOnce never advances it before the next update replaces it.
        sprite.setCurrentAnimation(new List<FarmerSprite.AnimationFrame> { new(frame, 60_000, false, flip) });
        sprite.UpdateSourceRect();
    }

    // ---------- HUD ----------

    public void OnRenderedHud(object? sender, RenderedHudEventArgs e)
    {
        if (!Context.IsWorldReady || Game1.eventUp || CurrentArena() is not { } band)
            return;
        SpriteBatch b = e.SpriteBatch;
        int reservedLeft = this.DrawFloorLabel(b, band);
        if (!this.IsParticipant(band) || FindBoss(Game1.player.currentLocation, band) is not { } boss)
            return;

        string name = this.Helper.Translation.Get($"boss.{band.Key}.name");
        // Game1.viewport/uiViewport/player are this screen's in split-screen; RenderedHud runs per screen.
        Point standing = Game1.player.StandingPixel;
        float localY = Game1.GlobalToLocal(Game1.viewport, new Vector2(standing.X, standing.Y)).Y;
        bool toolbarAtTop = HudLayout.ToolbarAtTop(Game1.options.pinToolbarToggle, localY, Game1.viewport.Height);
        (int x, int y, int width) = HudLayout.BossBar(toolbarAtTop, Game1.uiViewport.Width, Game1.uiViewport.Height, reservedLeft);
        IClickableMenu.drawTextureBox(b, x - 20, y - 16, width + 40, 96, Color.White);

        Vector2 size = Game1.smallFont.MeasureString(name);
        Utility.drawTextWithShadow(b, name, Game1.smallFont, new Vector2(x + (width - size.X) / 2, y), Game1.textColor);

        float ratio = boss.MaxHealth > 0 ? Math.Clamp(boss.Health / (float)boss.MaxHealth, 0, 1) : 0;
        bool phase2 = BossRules.IsPhase2(boss.Health, boss.MaxHealth);
        var bar = new Rectangle(x, y + 40, width, 24);
        b.Draw(Game1.staminaRect, bar, Color.Black * 0.7f);
        b.Draw(Game1.staminaRect, new Rectangle(bar.X + 2, bar.Y + 2, (int)((bar.Width - 4) * ratio), bar.Height - 4), phase2 ? Color.OrangeRed : Color.Crimson);
    }

    /// <summary>The mine floor number at the top-left, styled like vanilla's (MineShaft.drawAboveAlwaysFrontLayer).
    /// Returns the label's right edge in UI pixels, or 0 when none is drawn.</summary>
    private int DrawFloorLabel(SpriteBatch b, Band band)
    {
        if (this.ArenaFloor(band) is not { } level)
            return 0;
        string text = this.Helper.Translation.Get("hud.floor", new { floor = HudLayout.FloorNumber(level) });
        Color color = HudLayout.FloorColor(level) switch
        {
            FloorTint.Green => SpriteText.color_Green,
            FloorTint.Cyan => SpriteText.color_Cyan,
            FloorTint.Red => SpriteText.color_Red,
            FloorTint.Purple => SpriteText.color_Purple,
            _ => SpriteText.color_White
        };
        // RenderedHud draws in this screen's UI space, whose origin is the screen's top-left.
        const int left = 16, top = 16;
        int height = SpriteText.getHeightOfString(text);
        SpriteText.drawString(b, text, left, top, 999999, -1, height, 1f, 1f, false, 2, "", color);
        // Vanilla puts the next HUD icon 16px past the text, clear of the scroll's right cap.
        return left + SpriteText.getWidthOfString(text) + 16;
    }

    public void ResetAllScreens()
    {
        this.Strikes.ResetAllScreens();
        Anim.Clear();
    }
}
