"""Power Grid bridges (Hashi): generator and uniqueness solver.

Rules: every island (substation) shows how many lines leave it. Lines run
straight (horizontal/vertical) between neighbouring islands, at most two per
pair, never crossing, and the finished network must be one connected piece.
"""
from __future__ import annotations

DIRS = ((1, 0), (-1, 0), (0, 1), (0, -1))


def grow_network(w, h, n_islands, rng, double_p=0.4, loop_p=0.3):
    """Grow a random valid network. Returns (islands, bridges).

    islands: list of (x, y).  bridges: {(i, j): 1 or 2} with i < j.
    """
    start = (rng.randrange(w), rng.randrange(h))
    islands, index = [start], {start: 0}
    occ = {start: "I"}  # cell -> "I" (island) or "B" (bridge passes through)
    bridges = {}
    extra = 0  # attempts spent adding loops once all islands are placed
    for _ in range(6000):
        full = len(islands) >= n_islands
        if full:
            extra += 1
            if extra > 150:
                break
        i = rng.randrange(len(islands))
        x, y = islands[i]
        dx, dy = rng.choice(DIRS)
        dist = rng.randint(2, max(2, max(w, h) // 2))
        tx, ty = x + dx * dist, y + dy * dist
        if not (0 <= tx < w and 0 <= ty < h):
            continue
        path = [(x + dx * k, y + dy * k) for k in range(1, dist)]
        if any(p in occ for p in path):
            continue
        target = occ.get((tx, ty))
        if target == "B":
            continue
        if target == "I":  # close a loop between two existing islands
            j = index[(tx, ty)]
            key = (min(i, j), max(i, j))
            if key in bridges or rng.random() > loop_p:
                continue
        else:  # place a new island
            if full:
                continue
            if any(occ.get((tx + ax, ty + ay)) == "I" for ax, ay in DIRS):
                continue  # keep a gap so every line has room to be drawn
            j = len(islands)
            islands.append((tx, ty))
            index[(tx, ty)] = j
            occ[(tx, ty)] = "I"
            key = (i, j)
        bridges[key] = 2 if rng.random() < double_p else 1
        for p in path:
            occ[p] = "B"
    return islands, bridges


def neighbours(w, h, islands):
    """Pairs of islands that can see each other along a row or column."""
    index = {p: i for i, p in enumerate(islands)}
    edges = []
    for i, (x, y) in enumerate(islands):
        for dx, dy in ((1, 0), (0, 1)):
            cx, cy = x + dx, y + dy
            while 0 <= cx < w and 0 <= cy < h:
                j = index.get((cx, cy))
                if j is not None:
                    edges.append((min(i, j), max(i, j)))
                    break
                cx, cy = cx + dx, cy + dy
    return edges


def crosses(a, b, c, d):
    """True if segment a-b crosses segment c-d (axis-aligned, interior only)."""
    if a[1] == b[1] and c[0] == d[0]:  # a-b horizontal, c-d vertical
        x1, x2 = sorted((a[0], b[0]))
        y1, y2 = sorted((c[1], d[1]))
        return x1 < c[0] < x2 and y1 < a[1] < y2
    if a[0] == b[0] and c[1] == d[1]:
        return crosses(c, d, a, b)
    return False


def solve(w, h, islands, clues, limit=2):
    """Count solutions up to `limit`.

    Returns (count, first_solution, branches). `branches` is how many times
    the solver had to guess; 0 means pure step-by-step deduction is enough.
    """
    edges = neighbours(w, h, islands)
    n, m = len(islands), len(edges)
    inc = [[] for _ in range(n)]
    for k, (i, j) in enumerate(edges):
        inc[i].append(k)
        inc[j].append(k)
    cross = [[] for _ in range(m)]
    for k in range(m):
        for f in range(k + 1, m):
            a, b = edges[k]
            c, d = edges[f]
            if crosses(islands[a], islands[b], islands[c], islands[d]):
                cross[k].append(f)
                cross[f].append(k)
    sols, stats = [], {"branches": 0}

    def components(active):
        """Connected components using edges where active[k] > 0."""
        comp = [-1] * n
        count = 0
        for s in range(n):
            if comp[s] != -1:
                continue
            comp[s] = count
            stack = [s]
            while stack:
                u = stack.pop()
                for k in inc[u]:
                    if active[k] > 0:
                        v = edges[k][0] if edges[k][1] == u else edges[k][1]
                        if comp[v] == -1:
                            comp[v] = count
                            stack.append(v)
            count += 1
        return comp, count

    def propagate(lo, hi):
        changed = True
        while changed:
            changed = False
            for i in range(n):
                slo = sum(lo[k] for k in inc[i])
                shi = sum(hi[k] for k in inc[i])
                c = clues[i]
                if slo > c or shi < c:
                    return False
                for k in inc[i]:
                    nlo = max(lo[k], c - (shi - hi[k]))
                    nhi = min(hi[k], c - (slo - lo[k]))
                    if nlo > nhi:
                        return False
                    if (nlo, nhi) != (lo[k], hi[k]):
                        slo += nlo - lo[k]
                        shi += nhi - hi[k]
                        lo[k], hi[k] = nlo, nhi
                        changed = True
            for k in range(m):
                if lo[k] > 0:
                    for f in cross[k]:
                        if lo[f] > 0:
                            return False
                        if hi[f] > 0:
                            hi[f] = 0
                            changed = True
        # everything must still be able to join up
        if components(hi)[1] != 1:
            return False
        # a finished group that cannot take more lines must be the whole grid
        comp, count = components(lo)
        if count > 1:
            open_group = [False] * count
            for i in range(n):
                if sum(lo[k] for k in inc[i]) < clues[i]:
                    open_group[comp[i]] = True
            if not all(open_group):
                return False
        return True

    def dfs(lo, hi):
        if len(sols) >= limit or not propagate(lo, hi):
            return
        k = next((k for k in range(m) if lo[k] != hi[k]), None)
        if k is None:
            sols.append(tuple(lo))
            return
        stats["branches"] += 1
        for v in range(lo[k], hi[k] + 1):
            l2, h2 = lo[:], hi[:]
            l2[k] = h2[k] = v
            dfs(l2, h2)

    dfs([0] * m, [2] * m)
    first = None
    if sols:
        first = {edges[k]: v for k, v in enumerate(sols[0]) if v}
    return len(sols), first, stats["branches"]


def make(w, h, n_islands, rng, max_branches=None, min_branches=0, tries=5000):
    """Generate a puzzle with exactly one solution (w, h = maximum size)."""
    max_w, max_h = w, h
    for _ in range(tries):
        islands, bridges = grow_network(max_w, max_h, n_islands, rng)
        if len(islands) < n_islands:
            continue
        min_x = min(x for x, _ in islands)
        min_y = min(y for _, y in islands)
        islands = [(x - min_x, y - min_y) for x, y in islands]
        w = max(x for x, _ in islands) + 1
        h = max(y for _, y in islands) + 1
        clues = [0] * len(islands)
        for (i, j), v in bridges.items():
            clues[i] += v
            clues[j] += v
        count, sol, branches = solve(w, h, islands, clues)
        if count != 1 or sol != bridges:
            continue
        if max_branches is not None and branches > max_branches:
            continue
        if branches < min_branches:
            continue
        return {"type": "hashi", "w": w, "h": h, "islands": islands,
                "clues": clues, "solution": bridges, "branches": branches}
    raise RuntimeError("no unique Hashi puzzle found; relax the settings")
