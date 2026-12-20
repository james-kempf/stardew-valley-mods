using System;
using HarmonyLib;
using Microsoft.Xna.Framework;
using Microsoft.Xna.Framework.Graphics;
using StardewModdingAPI;
using StardewValley;
using StardewValley.ItemTypeDefinitions;
using SObject = StardewValley.Object;

namespace MineBosses;

/// <summary>Draws placed fog gates at 1.5x the normal big-craftable size (96x192 px, 6 px per sprite pixel).</summary>
/// <remarks>Harmony is needed because a big craftable's world size is fixed at 64x128 by Object.draw, and the gate must
/// stay an object so its tile, saving and multiplayer sync keep working. Only gates are affected; menus and other objects
/// use the vanilla draw.</remarks>
internal static class GateDraw
{
    /// <summary>Gate size relative to a vanilla big craftable.</summary>
    public const float Scale = 1.5f;

    /// <summary>How many tiles tall the drawn gate is (clicks on any of them open the gate).</summary>
    public const int TilesTall = 3; // 2 * Scale

    private static IMonitor Monitor = null!;
    private static bool LoggedError;

    public static void Apply(string harmonyId, IMonitor monitor)
    {
        Monitor = monitor;
        new Harmony(harmonyId).Patch(
            AccessTools.Method(typeof(SObject), nameof(SObject.draw), new[] { typeof(SpriteBatch), typeof(int), typeof(int), typeof(float) }),
            prefix: new HarmonyMethod(typeof(GateDraw), nameof(Draw_Prefix)));
    }

    /// <summary>Draws a gate itself and skips the vanilla draw. Falls back to the vanilla draw on an unexpected error.</summary>
    private static bool Draw_Prefix(SObject __instance, SpriteBatch spriteBatch, int x, int y, float alpha)
    {
        if (!Gates.IsGate(__instance) || __instance.isTemporarilyInvisible)
            return true;
        try
        {
            ParsedItemData data = ItemRegistry.GetDataOrErrorItem(__instance.QualifiedItemId);
            int width = (int)(Game1.tileSize * Scale);
            int height = (int)(Game1.tileSize * 2 * Scale);
            // Bottom-centered on the gate's tile, like the vanilla sprite's base.
            Vector2 topLeft = Game1.GlobalToLocal(Game1.viewport,
                new Vector2(x * Game1.tileSize - (width - Game1.tileSize) / 2, (y + 1) * Game1.tileSize - height));
            // Same depth as vanilla Object.draw for big craftables, so farmers in front or behind still sort correctly.
            float layer = Math.Max(0f, ((y + 1) * Game1.tileSize - 24) / 10000f) + x * 1E-05f;
            spriteBatch.Draw(data.GetTexture(), new Rectangle((int)topLeft.X, (int)topLeft.Y, width, height), data.GetSourceRect(),
                Color.White * alpha, 0f, Vector2.Zero, SpriteEffects.None, layer);
            return false;
        }
        catch (Exception ex)
        {
            if (!LoggedError)
            {
                LoggedError = true;
                Monitor.Log($"Fog gate draw failed; using the normal size.\n{ex}", LogLevel.Error);
            }
            return true;
        }
    }
}
