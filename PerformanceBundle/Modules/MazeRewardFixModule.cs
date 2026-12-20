using System.Linq;
using System.Reflection;
using System.Threading;
using HarmonyLib;
using StardewValley;
using StardewValley.Objects;

namespace PerformanceBundle.Modules;

/// <summary>Lets every player take the prize at the end of the Spirit's Eve haunted maze (golden pumpkin in odd
/// years, prize ticket in even years).
///
/// The game puts one chest with one prize at the end of the maze. The first player to open it empties it and the
/// chest is removed, so other players get nothing. This handles that chest instead: each player who opens it gets
/// their own prize once per festival year (recorded in the player's modData, so it's saved and synced), and the
/// chest stays for the others. A player who already took it this year gets a short message.</summary>
internal sealed class MazeRewardFixModule : HarmonyFixModule
{
    private const string ClaimedKey = "Jomeeze.PerformanceBundle/MazePrizeYear";
    private const string MazeSequenceId = "halloween";

    private static volatile MazeRewardFixModule? Active;
    private long PrizesGiven;
    private long RepeatOpens;

    public MazeRewardFixModule(ModServices services) : base(services) { }

    public override string Name => "MazeRewardForAll";

    protected override string? RequiredModId => null;

    public override bool IsConfiguredOn(ModConfig config) => config.MazeRewardForAll;

    protected override string? ApplyPatches()
    {
        MethodInfo? target = AccessTools.Method(typeof(Chest), nameof(Chest.checkForAction), new[] { typeof(Farmer), typeof(bool) });
        if (target == null)
            return "Chest.checkForAction(Farmer, bool)";
        this.Patch(target, prefix: nameof(Prefix));
        return null;
    }

    protected override void OnPatched() => Active = this;

    protected override void OnUnpatched() => Active = null;

    protected override void WriteFixDetails(PerfReport report)
    {
        report.Add("prizes given", Interlocked.Read(ref this.PrizesGiven));
        report.Add("opened again after taking the prize", Interlocked.Read(ref this.RepeatOpens));
    }

    /// <summary>The prize chest: a non-player chest in the festival map while the haunted maze is running.</summary>
    private static bool IsMazePrizeChest(Chest chest)
    {
        Event? festival = Game1.CurrentEvent;
        return festival is { isFestival: true }
            && festival.playerControlSequenceID == MazeSequenceId
            && !chest.playerChest.Value
            && !chest.giftbox.Value
            && Game1.currentLocation is { Name: "Temp" } festivalMap
            && ReferenceEquals(chest.Location ?? festivalMap, festivalMap);
    }

    private static bool Prefix(Chest __instance, Farmer who, bool justCheckingForActivity, ref bool __result)
    {
        MazeRewardFixModule? self = Active;
        if (self == null || justCheckingForActivity || who == null || !IsMazePrizeChest(__instance))
            return true;

        string year = Game1.year.ToString();
        __result = true;
        if (who.modData.TryGetValue(ClaimedKey, out string? claimed) && claimed == year)
        {
            Interlocked.Increment(ref self.RepeatOpens);
            Game1.drawObjectDialogue(self.Helper.Translation.Get("fix.MazeRewardForAll.alreadyClaimed"));
            return false;
        }

        // Same prize the game put in the chest; if someone emptied it with the fix off, use the game's rule.
        string itemId = __instance.Items.FirstOrDefault(item => item != null)?.QualifiedItemId
            ?? (Game1.year % 2 == 0 ? "(O)PrizeTicket" : "(O)373");
        who.modData[ClaimedKey] = year;
        Game1.playSound("openChest");
        who.addItemByMenuIfNecessaryElseHoldUp(ItemRegistry.Create(itemId));
        Interlocked.Increment(ref self.PrizesGiven);
        return false;
    }
}
