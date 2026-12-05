using System;
using System.Collections.Generic;

namespace MineBosses;

/// <summary>A parsed arena layout file (assets/arenas/&lt;band&gt;.txt). Pure code: no game types.</summary>
/// <remarks>'.' floor, '#' wall, 'd' decoration, 'h' hazard accent, 'P' player entry, 'B' boss spawn, 'X' exit.</remarks>
internal sealed class ArenaLayout
{
    public const int Width = 24;
    public const int Height = 18;
    private const string Allowed = ".#dhPBX";

    public char[,] Cells { get; }
    public (int X, int Y) PlayerEntry { get; }
    public (int X, int Y) BossSpawn { get; }
    public (int X, int Y) Exit { get; }

    private ArenaLayout(char[,] cells, (int, int) player, (int, int) boss, (int, int) exit)
    {
        this.Cells = cells;
        this.PlayerEntry = player;
        this.BossSpawn = boss;
        this.Exit = exit;
    }

    /// <summary>Parses and validates a layout. Throws <see cref="FormatException"/> on a bad size, character or marker count.</summary>
    public static ArenaLayout Parse(IReadOnlyList<string> rawLines)
    {
        var lines = new List<string>();
        foreach (string line in rawLines)
        {
            string trimmed = line.TrimEnd('\r');
            if (trimmed.Length > 0)
                lines.Add(trimmed);
        }
        if (lines.Count != Height)
            throw new FormatException($"expected {Height} rows, found {lines.Count}");

        var cells = new char[Width, Height];
        var markers = new Dictionary<char, List<(int, int)>> { ['P'] = new(), ['B'] = new(), ['X'] = new() };
        for (int y = 0; y < Height; y++)
        {
            if (lines[y].Length != Width)
                throw new FormatException($"row {y} has {lines[y].Length} columns, expected {Width}");
            for (int x = 0; x < Width; x++)
            {
                char c = lines[y][x];
                if (Allowed.IndexOf(c) < 0)
                    throw new FormatException($"invalid character '{c}' at ({x},{y})");
                cells[x, y] = c;
                if (markers.TryGetValue(c, out var list))
                    list.Add((x, y));
            }
        }
        foreach (var (marker, list) in markers)
        {
            if (list.Count != 1)
                throw new FormatException($"expected exactly one '{marker}', found {list.Count}");
        }
        return new ArenaLayout(cells, markers['P'][0], markers['B'][0], markers['X'][0]);
    }
}
