using System.Reflection;
using System.Threading;
using HarmonyLib;
using StardewValley;
using GameLocationData = StardewValley.GameData.Locations.LocationData;

namespace PerformanceBundle.Modules;

/// <summary>Fixes Visible Fish (shekurika.WaterFish) in split-screen.
///
/// Each screen's fish manager has a VanillaMethods helper that remembers the location data of the last warp in its
/// own Player.Warped handler. SMAPI raises Warped for the screen that warped, but every subscribed handler runs, so
/// each helper ends up with the data of whichever player warped last. A player fishing in the river then sees the
/// other player's location fish (ocean fish when the other player is on the beach). This sets that field from the
/// location the fish is being picked for, right before each pick.</summary>
internal sealed class VisibleFishFixModule : HarmonyFixModule
{
    private static volatile VisibleFishFixModule? Active;
    private static FieldInfo? LocationDataField;

    private long Picks;

    public VisibleFishFixModule(ModServices services) : base(services) { }

    public override string Name => "FixVisibleFish";

    protected override string? RequiredModId => "shekurika.WaterFish";

    public override bool IsConfiguredOn(ModConfig config) => config.FixVisibleFish;

    protected override string? ApplyPatches()
    {
        MethodInfo? target = AccessTools.Method("showFishInWater.VanillaMethods:GetFishFromLocationData");
        FieldInfo? field = AccessTools.Field(AccessTools.TypeByName("showFishInWater.VanillaMethods"), "locationData");
        if (target == null || field == null || field.FieldType != typeof(GameLocationData))
            return "showFishInWater.VanillaMethods.GetFishFromLocationData or its locationData field";
        LocationDataField = field;
        this.Patch(target, prefix: nameof(Prefix));
        return null;
    }

    protected override void OnPatched() => Active = this;

    protected override void OnUnpatched() => Active = null;

    protected override void WriteFixDetails(PerfReport report) => report.Add("fish picks corrected to the player's own location", Interlocked.Read(ref this.Picks));

    /// <summary>Use the data of the location the fish is picked for (the caller passes this screen's current location).</summary>
    private static void Prefix(object __instance, string locationName, GameLocation? location)
    {
        VisibleFishFixModule? self = Active;
        if (self == null || LocationDataField == null)
            return;
        GameLocation? target = location ?? Game1.getLocationFromName(locationName);
        if (target == null)
            return;
        LocationDataField.SetValue(__instance, target.GetData());
        Interlocked.Increment(ref self.Picks);
    }
}
