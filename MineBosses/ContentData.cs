using System;
using System.Collections.Generic;
using System.IO;
using Microsoft.Xna.Framework;
using Microsoft.Xna.Framework.Graphics;
using StardewModdingAPI;
using StardewModdingAPI.Events;
using StardewValley;
using StardewValley.GameData.BigCraftables;
using StardewValley.GameData.Locations;
using StardewValley.GameData.Objects;
using StardewValley.GameData.Shops;
using StardewValley.GameData.Weapons;
using xTile;
using xTile.Layers;
using xTile.Tiles;
using XSize = xTile.Dimensions.Size;

namespace MineBosses;

/// <summary>Adds the mod's items, boss monsters, arenas, soul shop and floor-120 altar through the content API.</summary>
internal sealed class ContentData
{
    public const string ExitTileAction = BandTable.ModId + "_Exit";

    private const string SoulsTexture = "Mods/" + BandTable.ModId + "/Souls";
    private const string WeaponsTexture = "Mods/" + BandTable.ModId + "/Weapons";
    private const string GateTexture = "Mods/" + BandTable.ModId + "/Gate";
    private const string AltarTilesheet = "Maps/" + BandTable.ModId + "_Altar";
    private const string FloorMapAsset = "Maps/Mines/120";

    /// <summary>Altar tiles on floor 120 (T1 Q11): bottom half on Buildings, top half on Front.</summary>
    private static readonly Point AltarBase = new(13, 8);

    private readonly IModHelper Helper;
    private readonly Func<ModConfig> GetConfig;
    private readonly Dictionary<string, ArenaLayout> Layouts = new();

    public ContentData(IModHelper helper, Func<ModConfig> getConfig)
    {
        this.Helper = helper;
        this.GetConfig = getConfig;
    }

    /// <summary>The parsed layout of a band's arena (cached; files are validated by tools/placeholders.py --check).</summary>
    public ArenaLayout GetLayout(Band band)
    {
        if (!this.Layouts.TryGetValue(band.Key, out ArenaLayout? layout))
        {
            string path = Path.Combine(this.Helper.DirectoryPath, "assets", "arenas", band.Key + ".txt");
            layout = ArenaLayout.Parse(File.ReadAllLines(path));
            this.Layouts[band.Key] = layout;
        }
        return layout;
    }

    /// <summary>Invalidates assets whose text or stats depend on locale or config.</summary>
    public void InvalidateData()
    {
        foreach (string name in new[] { "Data/Objects", "Data/Weapons", "Data/BigCraftables", "Data/Monsters", "Data/Locations" })
            this.Helper.GameContent.InvalidateCache(name);
    }

    public void OnAssetRequested(object? sender, AssetRequestedEventArgs e)
    {
        IAssetName name = e.NameWithoutLocale;

        if (name.IsEquivalentTo("Data/Objects"))
            e.Edit(asset => this.EditObjects(asset.AsDictionary<string, ObjectData>().Data));
        else if (name.IsEquivalentTo("Data/Weapons"))
            e.Edit(asset => this.EditWeapons(asset.AsDictionary<string, WeaponData>().Data));
        else if (name.IsEquivalentTo("Data/BigCraftables"))
            e.Edit(asset => this.EditBigCraftables(asset.AsDictionary<string, BigCraftableData>().Data));
        else if (name.IsEquivalentTo("Data/Monsters"))
            e.Edit(asset => this.EditMonsters(asset.AsDictionary<string, string>().Data));
        else if (name.IsEquivalentTo("Data/Locations"))
            e.Edit(asset => this.EditLocations(asset.AsDictionary<string, LocationData>().Data));
        else if (name.IsEquivalentTo("Data/Shops"))
            e.Edit(asset => EditShops(asset.AsDictionary<string, ShopData>().Data));
        else if (name.IsEquivalentTo(FloorMapAsset))
            e.Edit(asset => AddAltar(asset.AsMap().Data));
        else if (name.IsEquivalentTo(SoulsTexture))
            e.LoadFromModFile<Texture2D>("assets/items/souls.png", AssetLoadPriority.Exclusive);
        else if (name.IsEquivalentTo(WeaponsTexture))
            e.LoadFromModFile<Texture2D>("assets/items/weapons.png", AssetLoadPriority.Exclusive);
        else if (name.IsEquivalentTo(GateTexture))
            e.LoadFromModFile<Texture2D>("assets/gate.png", AssetLoadPriority.Exclusive);
        else if (name.IsEquivalentTo(AltarTilesheet))
            e.LoadFromModFile<Texture2D>("assets/altar.png", AssetLoadPriority.Exclusive);
        else
            this.TryLoadBandAsset(e);
    }

    private void TryLoadBandAsset(AssetRequestedEventArgs e)
    {
        foreach (Band band in BandTable.All)
        {
            if (e.NameWithoutLocale.IsEquivalentTo("Characters/Monsters/" + band.BossName))
                e.LoadFromModFile<Texture2D>($"assets/bosses/{band.Key}.png", AssetLoadPriority.Exclusive);
            else if (e.NameWithoutLocale.IsEquivalentTo(band.ArenaTilesAsset))
                e.LoadFromModFile<Texture2D>($"assets/arenas/{band.Key}_tiles.png", AssetLoadPriority.Exclusive);
            else if (e.NameWithoutLocale.IsEquivalentTo(band.ArenaMapAsset))
                e.LoadFrom(() => this.BuildArena(band), AssetLoadPriority.Exclusive);
            else
                continue;
            return;
        }
    }

    private string T(string key) => this.Helper.Translation.Get(key).ToString();

    private void EditObjects(IDictionary<string, ObjectData> data)
    {
        foreach (Band band in BandTable.All)
        {
            data[band.SoulId] = new ObjectData
            {
                Name = band.SoulId,
                DisplayName = this.T($"soul.{band.Key}.name"),
                Description = this.T($"soul.{band.Key}.description"),
                Type = "Basic",
                Category = -28, // monster loot
                Price = 250 * (band.Index + 1),
                Texture = SoulsTexture,
                SpriteIndex = band.Index,
                Edibility = -300,
                CanBeGivenAsGift = false,
                ExcludeFromRandomSale = true,
                ExcludeFromFishingCollection = true,
                ExcludeFromShippingCollection = true,
                ContextTags = new List<string> { "jomeeze_minebosses_soul" }
            };
        }
    }

    private void EditWeapons(IDictionary<string, WeaponData> data)
    {
        foreach (Band band in BandTable.All)
        {
            foreach (WeaponStats w in band.Weapons)
            {
                string key = w.Id.Substring(BandTable.ModId.Length + "_Weapon_".Length); // e.g. brown_A
                data[w.Id] = new WeaponData
                {
                    Name = w.Id,
                    DisplayName = this.T($"weapon.{key}.name"),
                    Description = this.T($"weapon.{key}.description"),
                    Type = (int)w.Kind,
                    MinDamage = w.MinDamage,
                    MaxDamage = w.MaxDamage,
                    Speed = w.Speed,
                    Knockback = w.Knockback,
                    Precision = w.Precision,
                    Defense = w.Defense,
                    CritChance = w.CritChance,
                    CritMultiplier = w.CritMultiplier,
                    AreaOfEffect = 0,
                    // -1 keeps the weapons out of mine treasure and monster drops; they come only from the soul shop.
                    MineBaseLevel = -1,
                    MineMinLevel = -1,
                    CanBeLostOnDeath = false,
                    Texture = WeaponsTexture,
                    SpriteIndex = w.SpriteIndex
                };
            }
        }
    }

    private void EditBigCraftables(IDictionary<string, BigCraftableData> data)
    {
        data[BandTable.FogGateId] = new BigCraftableData
        {
            Name = BandTable.FogGateId,
            DisplayName = this.T("gate.name"),
            Description = this.T("gate.description"),
            Price = 0,
            Fragility = 2, // can't be picked up or destroyed
            CanBePlacedIndoors = true,
            CanBePlacedOutdoors = false,
            Texture = GateTexture,
            SpriteIndex = 0
        };
    }

    private void EditMonsters(IDictionary<string, string> data)
    {
        ModConfig config = this.GetConfig();
        foreach (Band band in BandTable.All)
        {
            int health = Math.Max(1, (int)Math.Round(band.BossHealth * config.BossHealthMultiplier));
            int damage = Math.Max(1, (int)Math.Round(band.BossDamage * config.BossDamageMultiplier));
            string displayName = this.T($"boss.{band.Key}.name").Replace('/', ' ');
            // Fields (T1 Q12): health/damage/unused/unused/isGlider/randomMoveDuration/drops/resilience/jitteriness/
            // moveTowardPlayerThreshold/speed/missChance/isMineMonster/xp/displayName. Drops are empty: souls come only
            // from the BossDefeated message (D10).
            data[band.BossName] = $"{health}/{damage}/0/0/false/1000//{band.BossResilience}/0/-1/{band.BossSpeed}/0/false/{band.BossXp}/{displayName}";
        }
    }

    private void EditLocations(IDictionary<string, LocationData> data)
    {
        foreach (Band band in BandTable.All)
        {
            var (px, py) = this.GetLayout(band).PlayerEntry;
            data[band.ArenaName] = new LocationData
            {
                DisplayName = this.T($"arena.{band.Key}.name"),
                DefaultArrivalTile = new Point(px, py),
                ExcludeFromNpcPathfinding = true,
                CanPlantHere = false,
                CreateOnLoad = new CreateLocationData
                {
                    MapPath = band.ArenaMapAsset,
                    AlwaysActive = false
                }
            };
        }
    }

    private static void EditShops(IDictionary<string, ShopData> data)
    {
        var items = new List<ShopItemData>();
        foreach (Band band in BandTable.All)
        {
            foreach (WeaponStats w in band.Weapons)
            {
                items.Add(new ShopItemData
                {
                    Id = w.Id,
                    ItemId = "(W)" + w.Id,
                    Price = 0,
                    TradeItemId = band.SoulQualifiedId,
                    TradeItemAmount = 1
                });
            }
        }

        data[BandTable.ShopId] = new ShopData
        {
            // "None" owner: the altar opens the shop without an NPC present (T1 Q11).
            Owners = new List<ShopOwnerData> { new() { Id = "None", Name = "None" } },
            Items = items
        };
    }

    private static void AddAltar(Map map)
    {
        // Appended, so the vanilla 'mine' sheet stays at index 0 (doCreateLadderDown requires it).
        var sheet = new TileSheet("z_" + BandTable.ModId + "_Altar", map, AltarTilesheet, new XSize(1, 2), new XSize(16, 16));
        map.AddTileSheet(sheet);

        Layer buildings = map.GetLayer("Buildings");
        Layer front = map.GetLayer("Front");
        var bottom = new StaticTile(buildings, sheet, BlendMode.Alpha, 1);
        bottom.Properties["Action"] = "OpenShop " + BandTable.ShopId;
        buildings.Tiles[AltarBase.X, AltarBase.Y] = bottom;
        front.Tiles[AltarBase.X, AltarBase.Y - 1] = new StaticTile(front, sheet, BlendMode.Alpha, 0);
    }

    /// <summary>Builds a band's arena map from its text layout and 4x4 tilesheet (asset_contract rows: floor, wall, decoration, hazard).</summary>
    private Map BuildArena(Band band)
    {
        ArenaLayout layout = this.GetLayout(band);
        var sheetTileSize = new XSize(16, 16); // source pixels per tile in the tilesheet PNG
        // Layers use world pixels per tile, like vanilla TbinFormat.LoadLayer: with 16 the map's DisplayWidth/Height
        // shrink 4x and the viewport clamps to a tiny box, so the camera stops following the player.
        var layerTileSize = new XSize(Game1.tileSize, Game1.tileSize);
        var mapSize = new XSize(ArenaLayout.Width, ArenaLayout.Height);

        var map = new Map(band.ArenaName);
        // Read per screen by GameLocation.setUpLocationSpecificFlair on entry (indoor map, so it sets Game1.ambientLight).
        if (band.ArenaAmbientLight is { } ambient)
            map.Properties["AmbientLight"] = ambient;
        var sheet = new TileSheet("z_" + band.ArenaName, map, band.ArenaTilesAsset, new XSize(4, 4), sheetTileSize);
        map.AddTileSheet(sheet);

        var back = new Layer("Back", map, mapSize, layerTileSize);
        var buildings = new Layer("Buildings", map, mapSize, layerTileSize);
        var front = new Layer("Front", map, mapSize, layerTileSize);
        var alwaysFront = new Layer("AlwaysFront", map, mapSize, layerTileSize);
        foreach (Layer layer in new[] { back, buildings, front, alwaysFront })
            map.AddLayer(layer);
        if (map.DisplayWidth != ArenaLayout.Width * Game1.tileSize || map.DisplayHeight != ArenaLayout.Height * Game1.tileSize)
            throw new InvalidOperationException($"arena {band.ArenaName} display size {map.DisplayWidth}x{map.DisplayHeight} doesn't match its {ArenaLayout.Width}x{ArenaLayout.Height} tiles at {Game1.tileSize} px");

        for (int y = 0; y < ArenaLayout.Height; y++)
        {
            for (int x = 0; x < ArenaLayout.Width; x++)
            {
                int variant = (x * 7 + y * 13) % 4; // deterministic tile variety
                char cell = layout.Cells[x, y];

                back.Tiles[x, y] = new StaticTile(back, sheet, BlendMode.Alpha, cell switch
                {
                    'd' => 8 + variant,
                    'h' => 12 + variant % 3, // index 15 is reserved for the exit marker
                    _ => variant
                });

                if (cell == '#')
                    buildings.Tiles[x, y] = new StaticTile(buildings, sheet, BlendMode.Alpha, 4 + variant);
                else if (cell == 'X')
                {
                    var exit = new StaticTile(buildings, sheet, BlendMode.Alpha, 15);
                    exit.Properties["Action"] = ExitTileAction;
                    buildings.Tiles[x, y] = exit;
                }
            }
        }
        return map;
    }
}
