using System;
using HarmonyLib;
using StardewModdingAPI;
using StardewValley;
using StardewValley.Tools;
using SObject = StardewValley.Object;

namespace MineBosses;

/// <summary>Exit lock (D13): Harmony prefixes that cancel warps of a locked-in local player.</summary>
/// <remarks>Harmony is needed because SMAPI has no cancellable warp event, and Player.Warped fires after a totem or the
/// Return Scepter is used up. These three prefixes are the whole exit-lock patch set (T1 Q9); GateDraw adds the only other patch.</remarks>
internal static class ExitLock
{
    /// <summary>Warp totem item ids whose use is cancelled while locked in (T1 Q9).</summary>
    private static readonly string[] TotemIds = { "(O)261", "(O)688", "(O)689", "(O)690", "(O)886" };

    /// <summary>Set only around the mod's own join and exit warps. Static rather than PerScreen: it's set and cleared
    /// around one synchronous warp call on the current screen, so no other screen can observe it.</summary>
    private static bool ModWarpBypass;

    private static Func<bool> IsLockedIn = () => false;
    private static Func<string> BlockedText = () => "";
    private static IMonitor Monitor = null!;
    private static bool LoggedError;

    public static void Apply(string harmonyId, Func<bool> isLockedIn, Func<string> blockedText, IMonitor monitor)
    {
        IsLockedIn = isLockedIn;
        BlockedText = blockedText;
        Monitor = monitor;
        var harmony = new Harmony(harmonyId);

        // 1. Choke point: every Game1.warpFarmer overload ends here (map edges, events, minecart, scepter fallback, ...).
        harmony.Patch(
            AccessTools.Method(typeof(Game1), nameof(Game1.warpFarmer), new[] { typeof(LocationRequest), typeof(int), typeof(int), typeof(int) }),
            prefix: new HarmonyMethod(typeof(ExitLock), nameof(WarpFarmer_Prefix)));

        // 2. Warp totems: the item is used up when performUseAction returns true, before any warp, so patch 1 alone would waste it.
        harmony.Patch(
            AccessTools.Method(typeof(SObject), nameof(SObject.performUseAction), new[] { typeof(GameLocation) }),
            prefix: new HarmonyMethod(typeof(ExitLock), nameof(PerformUseAction_Prefix)));

        // 3. Return Scepter: DoFunction hides the farmer, freezes them and fades before warping, so patch 1 alone would leave a fade with no warp.
        harmony.Patch(
            AccessTools.Method(typeof(Wand), nameof(Wand.DoFunction), new[] { typeof(GameLocation), typeof(int), typeof(int), typeof(int), typeof(Farmer) }),
            prefix: new HarmonyMethod(typeof(ExitLock), nameof(Wand_DoFunction_Prefix)));
    }

    /// <summary>Runs one of the mod's own warps past the lock.</summary>
    public static void RunBypassed(Action warp)
    {
        ModWarpBypass = true;
        try
        {
            warp();
        }
        finally
        {
            ModWarpBypass = false;
        }
    }

    /// <summary>Whether the local player's warp must be cancelled. Fails open on an unexpected error.</summary>
    private static bool IsBlocked(string? destination)
    {
        try
        {
            Farmer p = Game1.player;
            var ctx = new ExitContext(
                LockedIn: IsLockedIn(),
                SameLocation: destination != null && destination == Game1.currentLocation?.NameOrUniqueName,
                Health: p.health,
                KillScreen: Game1.killScreen,
                PassingOut: p.FarmerSprite?.isPassingOut() == true,
                PassedOut: p.passedOut,
                TimeOfDay: Game1.timeOfDay,
                NewDay: Game1.newDay,
                FarmEvent: Game1.farmEvent != null,
                EventUp: Game1.eventUp,
                ForcedRemoteEvent: Game1.warpingForForcedRemoteEvent,
                ModWarpBypass: ModWarpBypass);
            if (!FightRules.IsExitBlocked(ctx))
                return false;
            Game1.addHUDMessage(new HUDMessage(BlockedText(), HUDMessage.error_type));
            return true;
        }
        catch (Exception ex)
        {
            if (!LoggedError)
            {
                LoggedError = true;
                Monitor.Log($"Exit lock check failed; allowing the warp.\n{ex}", LogLevel.Error);
            }
            return false;
        }
    }

    private static bool WarpFarmer_Prefix(LocationRequest locationRequest)
        => !IsBlocked(locationRequest?.Name);

    private static bool PerformUseAction_Prefix(SObject __instance, ref bool __result)
    {
        if (Array.IndexOf(TotemIds, __instance.QualifiedItemId) < 0 || !IsBlocked(null))
            return true;
        __result = false; // false = not used, so the totem isn't consumed
        return false;
    }

    private static bool Wand_DoFunction_Prefix(Farmer who)
        => !(who.IsLocalPlayer && IsBlocked(null));
}
