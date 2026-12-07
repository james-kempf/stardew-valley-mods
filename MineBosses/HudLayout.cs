using System;

namespace MineBosses;

/// <summary>Pure placement of the boss HP bar: on the screen edge opposite the vanilla toolbar.</summary>
internal static class HudLayout
{
    /// <summary>Bar geometry in UI pixels. The framed box spans (X - 20, Y - 16) to (X + Width + 20, Y + 80).</summary>
    internal readonly record struct Bar(int X, int Y, int Width);

    /// <summary>Same rule as StardewValley.Menus.Toolbar.draw (1.6.15): with Options.pinToolbarToggle the toolbar stays
    /// at the bottom; otherwise it moves to the top when the farmer's standing pixel, in Game1.viewport-local
    /// coordinates, is below viewport.Height / 2 + 64. Vanilla keeps no hysteresis and no per-location rule.</summary>
    public static bool ToolbarAtTop(bool pinToolbar, float playerLocalY, int viewportHeight)
        => !pinToolbar && playerLocalY > viewportHeight / 2 + 64;

    /// <param name="reservedLeft">Right edge of the floor label at the top-left (0 if none). A top bar keeps 28px from
    /// it (the box border is 20px) and stays centred, narrowing on small screens.</param>
    public static Bar BossBar(bool toolbarAtTop, int uiWidth, int uiHeight, int reservedLeft = 0)
    {
        if (!toolbarAtTop)
        {
            int margin = Math.Max((uiWidth - Math.Max(0, Math.Min(640, uiWidth - 160))) / 2, reservedLeft > 0 ? reservedLeft + 28 : 0);
            return new Bar(margin, 24, Math.Max(0, uiWidth - 2 * margin));
        }

        // Bottom edge: keep the centred box clear of the vanilla energy/health bars in the right-most ~112px.
        int w = Math.Max(0, Math.Min(640, uiWidth - 264));
        return new Bar((uiWidth - w) / 2, uiHeight - 96, w);
    }

    /// <summary>Floor label colour, as MineShaft.drawAboveAlwaysFrontLayer (1.6.15) picks it from getMineArea and
    /// isDarkArea (mineLevel % 40 > 30 and area != 40). The map-dependent loadedDarkArea flag is not known here.</summary>
    public static FloorTint FloorColor(int mineLevel)
    {
        int area = mineLevel >= 80 && mineLevel <= 120 ? 80
            : mineLevel > 120 ? 121
            : mineLevel >= 40 ? 40
            : mineLevel > 10 && mineLevel < 30 ? 10
            : 0;
        bool dark = mineLevel % 40 > 30 && area != 40;
        if (area == 0 || (dark && area != 121))
            return FloorTint.White;
        return area switch
        {
            10 => FloorTint.Green,
            40 => FloorTint.Cyan,
            80 => FloorTint.Red,
            _ => FloorTint.Purple
        };
    }

    /// <summary>The number vanilla shows: Skull Cavern levels count from 1.</summary>
    public static int FloorNumber(int mineLevel) => mineLevel > 120 ? mineLevel - 120 : mineLevel;
}

/// <summary>SpriteText colours used by the vanilla mine floor label.</summary>
internal enum FloorTint { White, Green, Cyan, Red, Purple }
