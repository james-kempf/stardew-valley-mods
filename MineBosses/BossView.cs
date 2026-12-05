using System;
using System.Collections.Generic;
using System.Linq;
using Microsoft.Xna.Framework;
using Microsoft.Xna.Framework.Graphics;
using StardewModdingAPI;
using StardewModdingAPI.Events;
using StardewModdingAPI.Utilities;
using StardewValley;
using StardewValley.Menus;
using StardewValley.Monsters;

namespace MineBosses;

/// <summary>Every screen (host, split-screen, farmhands): applies the host's boss animation state to the sprite, shows
/// AoE telegraphs and damages only this screen's Game1.player at impact (D12), and draws the boss HP bar.</summary>
internal sealed class BossView
{
    private sealed record Strike(string Band, Vector2 Center, float Radius, int Damage, long StartMs, long DueMs);
    private sealed class AnimState
    {
        public int Seq;
        public long StartMs;
    }

    private const int MsPerFrame = 110;

    private readonly IModHelper Helper;
    private readonly Func<Band, bool> IsParticipant;

    /// <summary>Strikes telegraphed on this screen, waiting for impact.</summary>
    private readonly PerScreen<List<Strike>> Strikes = new(() => new List<Strike>());
    /// <summary>Static, not PerScreen: split-screen screens share the boss's Sprite, so they share its timing too.</summary>
    private static readonly Dictionary<string, AnimState> Anim = new();

    public BossView(IModHelper helper, Func<Band, bool> isParticipant)
    {
        this.Helper = helper;
        this.IsParticipant = isParticipant;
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
        this.Strikes.Value.Add(new Strike(band.Key, new Vector2(msg.CenterX, msg.CenterY), msg.Radius, msg.Damage, now, now + msg.DelayTicks * 1000L / 60));
    }

    public void OnUpdateTicked(object? sender, UpdateTickedEventArgs e)
    {
        if (!Context.IsWorldReady)
            return;
        this.ResolveStrikes();
        Band? band = CurrentArena();
        Monster? boss = band != null ? FindBoss(Game1.player.currentLocation, band) : null;
        if (boss != null)
            ApplyAnim(boss);
        UpdateGlow(band?.ArenaAmbientLight != null ? boss : null);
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
            Game1.playSound("explosion");
            Vector2 p = Game1.player.GetBoundingBox().Center.ToVector2();
            if (Game1.player.health > 0 && BossRules.InAoe(p.X, p.Y, s.Center.X, s.Center.Y, s.Radius))
                Game1.player.takeDamage(s.Damage, false, null); // only this screen's own player
        }
    }

    /// <summary>Red pulsing disc on the ground that fills in as the impact nears.</summary>
    public void OnRenderedWorld(object? sender, RenderedWorldEventArgs e)
    {
        List<Strike> strikes = this.Strikes.Value;
        if (strikes.Count == 0 || CurrentArena() == null)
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

    // ---------- Animation (T1 Q5: currentFrame and flip don't sync) ----------

    private static void ApplyAnim(Monster boss)
    {
        if (!boss.modData.TryGetValue(BossController.AnimKey, out string? value) || !BossRules.TryDecodeAnim(value, out AnimRow row, out int seq, out bool flip))
            return;
        long now = Messenger.NowMs;
        if (!Anim.TryGetValue(boss.Name, out AnimState? state) || state.Seq != seq)
            Anim[boss.Name] = state = new AnimState { Seq = seq, StartMs = now };

        int frame = BossRules.FrameIndex(row, BossRules.ColumnAt(row, now - state.StartMs, MsPerFrame, BossRules.Loops(row)));
        AnimatedSprite sprite = boss.Sprite;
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
        if (!Context.IsWorldReady || Game1.eventUp || CurrentArena() is not { } band || !this.IsParticipant(band)
            || FindBoss(Game1.player.currentLocation, band) is not { } boss)
            return;

        SpriteBatch b = e.SpriteBatch;
        string name = this.Helper.Translation.Get($"boss.{band.Key}.name");
        int width = Math.Min(640, Game1.uiViewport.Width - 160);
        int x = (Game1.uiViewport.Width - width) / 2;
        int y = 24;
        IClickableMenu.drawTextureBox(b, x - 20, y - 16, width + 40, 96, Color.White);

        Vector2 size = Game1.smallFont.MeasureString(name);
        Utility.drawTextWithShadow(b, name, Game1.smallFont, new Vector2(x + (width - size.X) / 2, y), Game1.textColor);

        float ratio = boss.MaxHealth > 0 ? Math.Clamp(boss.Health / (float)boss.MaxHealth, 0, 1) : 0;
        bool phase2 = BossRules.IsPhase2(boss.Health, boss.MaxHealth);
        var bar = new Rectangle(x, y + 40, width, 24);
        b.Draw(Game1.staminaRect, bar, Color.Black * 0.7f);
        b.Draw(Game1.staminaRect, new Rectangle(bar.X + 2, bar.Y + 2, (int)((bar.Width - 4) * ratio), bar.Height - 4), phase2 ? Color.OrangeRed : Color.Crimson);
    }

    public void ResetAllScreens()
    {
        this.Strikes.ResetAllScreens();
        Anim.Clear();
    }
}
