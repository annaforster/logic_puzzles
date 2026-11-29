"""Nonograms (picture-by-numbers): generator and uniqueness solver.

Rules: the numbers beside each row and above each column give the lengths of
the runs of filled squares in that line, in order, with at least one blank
square between runs.
"""
from __future__ import annotations

from functools import lru_cache

# Hand-drawn 10 x 10 pictures ('#' = filled). Only those that pass the
# uniqueness check are used; add more here to grow the picture library.
ICONS = {
    "lightning bolt": [
        "......##..",
        ".....##...",
        "....##....",
        "...##.....",
        "..######..",
        ".....##...",
        "....##....",
        "...##.....",
        "..##......",
        ".#........",
    ],
    "battery": [
        "...####...",
        ".########.",
        ".#......#.",
        ".#.####.#.",
        ".#.####.#.",
        ".#......#.",
        ".#.####.#.",
        ".#.####.#.",
        ".#......#.",
        ".########.",
    ],
    "light bulb": [
        "...####...",
        "..#....#..",
        ".#......#.",
        ".#......#.",
        ".#..##..#.",
        "..#.##.#..",
        "...####...",
        "...####...",
        "...####...",
        "....##....",
    ],
    "house": [
        "....##....",
        "...####...",
        "..######..",
        ".########.",
        "##########",
        ".#......#.",
        ".#.##.#.#.",
        ".#.##...#.",
        ".#.##...#.",
        ".########.",
    ],
    "rocket": [
        "....##....",
        "...####...",
        "...#..#...",
        "...#..#...",
        "...####...",
        "..######..",
        ".##.##.##.",
        ".#..##..#.",
        "...#..#...",
        "..#....#..",
    ],
    "wind turbine": [
        ".#........",
        ".##.......",
        "..##...##.",
        "...##.##..",
        "....###...",
        "....###...",
        "...##.....",
        "..##.#....",
        ".....#....",
        "....###...",
    ],
    "plug": [
        "..#....#..",
        "..#....#..",
        "..#....#..",
        ".########.",
        ".########.",
        ".########.",
        "..######..",
        "...####...",
        "....##....",
        "....##....",
    ],
    "magnet": [
        "###....###",
        "###....###",
        "..........",
        "###....###",
        "###....###",
        "###....###",
        "###....###",
        "####..####",
        ".########.",
        "..######..",
    ],
    "robot": [
        "...#..#...",
        "..######..",
        ".#......#.",
        ".#.#..#.#.",
        ".#......#.",
        ".#.####.#.",
        "..######..",
        "#.######.#",
        "#.######.#",
        "..##..##..",
    ],
    "flask": [
        "...####...",
        "....##....",
        "....##....",
        "....##....",
        "...####...",
        "..#....#..",
        "..#....#..",
        ".########.",
        ".########.",
        ".########.",
    ],
    "rocket ship": [
        "....##....",
        "...####...",
        "..######..",
        "..##..##..",
        "..##..##..",
        "..######..",
        "..######..",
        ".########.",
        "##.####.##",
        "#...##...#",
    ],
    "key": [
        "..####....",
        ".##..##...",
        ".#....#...",
        ".##..##...",
        "..####....",
        "....##....",
        "....##....",
        "....####..",
        "....##....",
        "....####..",
    ],
    "heart": [
        ".##....##.",
        "####..####",
        "##########",
        "##########",
        "##########",
        ".########.",
        "..######..",
        "...####...",
        "....##....",
        "..........",
    ],
    "arrow": [
        "....##....",
        "...####...",
        "..######..",
        ".########.",
        "##########",
        "...####...",
        "...####...",
        "...####...",
        "...####...",
        "...####...",
    ],
    "tree": [
        "....##....",
        "...####...",
        "..######..",
        "...####...",
        "..######..",
        ".########.",
        "..######..",
        ".########.",
        "....##....",
        "....##....",
    ],
    "mug": [
        "..........",
        ".#######..",
        ".#######.#",
        ".#######.#",
        ".#######.#",
        ".#######..",
        ".#######..",
        "..#####...",
        "..........",
        ".#########",
    ],
    "fish": [
        "..........",
        "...###...#",
        "..#####.##",
        ".#.#######",
        "##########",
        ".#########",
        "..#####.##",
        "...###...#",
        "..........",
        "..........",
    ],
    "anchor": [
        "....##....",
        "...#..#...",
        "....##....",
        "..######..",
        "....##....",
        "....##....",
        "#...##...#",
        "##..##..##",
        ".########.",
        "..######..",
    ],
    "microchip": [
        ".#.#..#.#.",
        "##########",
        ".#......#.",
        "##.####.##",
        ".#.####.#.",
        ".#.####.#.",
        "##.####.##",
        ".#......#.",
        "##########",
        ".#.#..#.#.",
    ],
    "umbrella": [
        "....##....",
        "..######..",
        ".########.",
        "##########",
        "#..#..#..#",
        "....##....",
        "....##....",
        "....##....",
        ".#..##....",
        ".####.....",
    ],
    "satellite dish": [
        "#.........",
        "##....##..",
        "###..##...",
        "####.#....",
        ".#####....",
        "..#####...",
        "...####...",
        "...#.###..",
        "..###.....",
        ".#####....",
    ],
    "lamp": [
        "...####...",
        "..######..",
        ".########.",
        ".########.",
        "....##....",
        "....##....",
        "....##....",
        "....##....",
        "...####...",
        ".########.",
    ],
    "wrench": [
        "..##......",
        ".##.......",
        ".##...#...",
        ".###.##...",
        "..#####...",
        "...####...",
        "....####..",
        ".....####.",
        "......###.",
        ".......#..",
    ],
}


@lru_cache(maxsize=None)
def line_patterns(clue, n):
    """Every way (as a bitmask) to place the runs in `clue` on a line of n."""
    out = []

    def rec(idx, pos, mask):
        if idx == len(clue):
            out.append(mask)
            return
        run = clue[idx]
        rest = sum(clue[idx + 1:]) + len(clue) - idx - 1
        for start in range(pos, n - run - rest + 1):
            rec(idx + 1, start + run + 1, mask | (((1 << run) - 1) << start))

    rec(0, 0, 0)
    return tuple(out)


def _reduce(clue, line):
    """Deduce what must be filled/empty on one line. None = contradiction."""
    n = len(line)
    filled = sum(1 << i for i, v in enumerate(line) if v == 1)
    empty = sum(1 << i for i, v in enumerate(line) if v == 0)
    pats = [p for p in line_patterns(clue, n)
            if p & empty == 0 and p & filled == filled]
    if not pats:
        return None
    both, either = pats[0], pats[0]
    for p in pats[1:]:
        both &= p
        either |= p
    return [1 if both >> i & 1 else 0 if not either >> i & 1 else -1
            for i in range(n)]


def solve(rows, cols, limit=2, stats=None):
    """Count solutions up to `limit`. Returns (count, first_grid, branches).

    Pass a dict as `stats` to also get "sweeps": how many passes over the
    grid the line-by-line logic needed (a rough difficulty measure).
    """
    h, w = len(rows), len(cols)
    sols = []
    stats = stats if stats is not None else {}
    stats.update(branches=0, sweeps=0)

    def propagate(g):
        changed = True
        while changed:
            changed = False
            stats["sweeps"] += 1
            for r in range(h):
                new = _reduce(rows[r], g[r])
                if new is None:
                    return False
                if new != g[r]:
                    g[r] = new
                    changed = True
            for c in range(w):
                col = [g[r][c] for r in range(h)]
                new = _reduce(cols[c], col)
                if new is None:
                    return False
                if new != col:
                    for r in range(h):
                        g[r][c] = new[r]
                    changed = True
        return True

    def dfs(g):
        if len(sols) >= limit or not propagate(g):
            return
        cell = next(((r, c) for r in range(h) for c in range(w)
                     if g[r][c] == -1), None)
        if cell is None:
            sols.append([row[:] for row in g])
            return
        stats["branches"] += 1
        for v in (1, 0):
            g2 = [row[:] for row in g]
            g2[cell[0]][cell[1]] = v
            dfs(g2)

    dfs([[-1] * w for _ in range(h)])
    return len(sols), (sols[0] if sols else None), stats["branches"]


def runs(line):
    out, run = [], 0
    for v in line:
        if v:
            run += 1
        elif run:
            out.append(run)
            run = 0
    if run:
        out.append(run)
    return tuple(out)


def clues_of(grid):
    rows = [runs(r) for r in grid]
    cols = [runs([r[c] for r in grid]) for c in range(len(grid[0]))]
    return rows, cols


def random_picture(w, h, rng, density=0.6):
    """Random left-right symmetric pattern with no blank row or column."""
    while True:
        half = (w + 1) // 2
        grid = []
        for _ in range(h):
            left = [1 if rng.random() < density else 0 for _ in range(half)]
            grid.append(left + left[: w - half][::-1])
        if all(any(r) for r in grid) and all(any(r[c] for r in grid)
                                              for c in range(w)):
            return grid


def from_icon(name):
    return [[1 if ch == "#" else 0 for ch in row] for row in ICONS[name]]


def make(w, h, rng, max_branches=None, icon=None, tries=3000):
    """Generate a puzzle with exactly one solution.

    icon: name from ICONS (10 x 10) to use instead of a random pattern.
    """
    for _ in range(tries):
        grid = from_icon(icon) if icon else random_picture(w, h, rng)
        rows, cols = clues_of(grid)
        count, sol, branches = solve(rows, cols)
        ok = count == 1 and sol == grid and (
            max_branches is None or branches <= max_branches)
        if ok:
            return {"type": "nonogram", "w": len(grid[0]), "h": len(grid),
                    "rows": rows, "cols": cols, "solution": grid,
                    "branches": branches, "name": icon}
        if icon:
            raise ValueError(f"icon '{icon}' is not a fair puzzle")
    raise RuntimeError("no unique nonogram found; relax the settings")


def ranked_icons():
    """Fair icons sorted easiest first: [(name, score), ...].

    score = logic passes needed, plus 10 for every guess.
    """
    ranked = []
    for name in ICONS:
        rows, cols = clues_of(from_icon(name))
        stats = {}
        count, _, branches = solve(rows, cols, stats=stats)
        if count == 1:
            ranked.append((name, stats["sweeps"] + 10 * branches))
    return sorted(ranked, key=lambda item: (item[1], item[0]))


def usable_icons(max_branches=None):
    """Names of icons that have exactly one solution."""
    good = []
    for name in ICONS:
        grid = from_icon(name)
        rows, cols = clues_of(grid)
        count, _, branches = solve(rows, cols)
        if count == 1 and (max_branches is None or branches <= max_branches):
            good.append(name)
    return good
