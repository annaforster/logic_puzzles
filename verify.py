"""Independent checks: every puzzle must be fair before it goes in a book.

For each puzzle this confirms (a) the printed answer really obeys the rules,
using code that does not share logic with the generator, and (b) the solver
finds exactly one solution and it matches the printed answer.
"""
from __future__ import annotations

from itertools import product

import hashi
import logicgrid
import nonogram


def check_hashi(p):
    islands, sol = p["islands"], p["solution"]
    totals = [0] * len(islands)
    for (i, j), v in sol.items():
        assert v in (1, 2), "line count must be 1 or 2"
        a, b = islands[i], islands[j]
        assert (a[0] == b[0]) != (a[1] == b[1]), "line must be straight"
        for q in islands:
            if q in (a, b):
                continue
            blocked = (a[0] == b[0] == q[0] and
                       min(a[1], b[1]) < q[1] < max(a[1], b[1])) or \
                      (a[1] == b[1] == q[1] and
                       min(a[0], b[0]) < q[0] < max(a[0], b[0]))
            assert not blocked, "line passes through a substation"
        totals[i] += v
        totals[j] += v
    assert totals == p["clues"], "numbers do not match the lines"
    keys = list(sol)
    for s in range(len(keys)):
        for t in range(s + 1, len(keys)):
            a, b = (islands[k] for k in keys[s])
            c, d = (islands[k] for k in keys[t])
            horiz_vert = None
            if a[1] == b[1] and c[0] == d[0]:
                horiz_vert = (a, b, c, d)
            elif a[0] == b[0] and c[1] == d[1]:
                horiz_vert = (c, d, a, b)
            if horiz_vert:
                ha, hb, va, vb = horiz_vert
                crossing = (min(ha[0], hb[0]) < va[0] < max(ha[0], hb[0]) and
                            min(va[1], vb[1]) < ha[1] < max(va[1], vb[1]))
                assert not crossing, "lines cross"
    parent = list(range(len(islands)))

    def find(u):
        while parent[u] != u:
            parent[u] = parent[parent[u]]
            u = parent[u]
        return u

    for i, j in sol:
        parent[find(i)] = find(j)
    assert len({find(u) for u in range(len(islands))}) == 1, "not connected"
    count, first, _ = hashi.solve(p["w"], p["h"], islands, p["clues"])
    assert count == 1 and first == sol, "solution is not unique"


def check_nonogram(p):
    grid = p["solution"]

    def run_lengths(line):
        text = "".join("#" if v else "." for v in line)
        return tuple(len(part) for part in text.split(".") if part)

    assert [run_lengths(r) for r in grid] == list(p["rows"])
    assert [run_lengths([r[c] for r in grid])
            for c in range(p["w"])] == list(p["cols"])
    count, first, _ = nonogram.solve(p["rows"], p["cols"])
    assert count == 1 and first == grid, "solution is not unique"


def _eval(node, values):
    """Truth-table evaluator written separately from gates.evaluate."""
    kind = node[0]
    if kind == "in":
        return bool(values[node[1]])
    if kind == "NOT":
        return not _eval(node[1], values)
    a, b = _eval(node[1], values), _eval(node[2], values)
    return {"AND": a and b, "OR": a or b, "XOR": a != b,
            "NAND": not (a and b), "NOR": not (a or b)}[kind]


def check_gates(p):
    names = "ABCDEFGH"[:p["n"]]
    if p["mode"] == "evaluate":
        assert _eval(p["root"], p["values"]) == bool(p["solution"])
        return
    wins = [dict(zip(names, bits)) for bits in product((0, 1), repeat=p["n"])
            if _eval(p["root"], dict(zip(names, bits)))]
    assert wins == [p["solution"]], "switch setting is not unique"


def check_logicgrid(p):
    n, cats = p["n"], p["cats"]
    fits = [a for a in logicgrid.all_arrangements(n)
            if all(c.test(a) for c in p["_clue_objects"])]
    assert len(fits) == 1, "solution is not unique"
    rows = [tuple(cats[c]["items"][fits[0][c][r]] for c in range(len(cats)))
            for r in range(n)]
    assert rows == p["solution"], "printed answer does not fit the clues"
    assert [c.text for c in p["_clue_objects"]] == p["clues"]


CHECKS = {"hashi": check_hashi, "nonogram": check_nonogram,
          "gates": check_gates, "logicgrid": check_logicgrid}


def check_all(puzzles):
    for p in puzzles:
        try:
            CHECKS[p["type"]](p)
        except AssertionError as err:
            raise AssertionError(f"puzzle {p.get('num')} ({p['type']}): {err}")
    return len(puzzles)
