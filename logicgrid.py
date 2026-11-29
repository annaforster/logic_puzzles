"""Logic grid (Einstein-style) puzzles: generator and brute-force checker.

Each puzzle has three categories. Category 0 is the anchor (the names);
the others say what each one did. Clues are added until exactly one
arrangement fits, then any clue that is not needed is removed.
"""
from __future__ import annotations

from itertools import permutations, product

NUMBER_WORDS = {3: "Three", 4: "Four", 5: "Five"}

# For each non-anchor category:
#   ref  - noun phrase that points at "whoever has this item"
#   pos  - verb phrase "has this item";  neg - "does not have this item"
#   less / more - only for ordered categories (items listed low -> high)
SCENARIOS = [
    {
        "intro": "{N} engineers each commissioned a different project, "
                 "and each finished in a different month.",
        "cats": [
            {"name": "Engineer",
             "items": ["Ava", "Ben", "Chloe", "Dev", "Elena", "Finn"]},
            {"name": "Project",
             "items": ["wind farm", "solar farm", "hydro station",
                       "battery site", "gas turbine"],
             "ref": "the engineer who commissioned the {}",
             "pos": "commissioned the {}",
             "neg": "did not commission the {}"},
            {"name": "Month", "ordered": True,
             "items": ["March", "April", "May", "June", "July", "August"],
             "ref": "the engineer who finished in {}",
             "pos": "finished in {}", "neg": "did not finish in {}",
             "less": "finished earlier than", "more": "finished later than"},
        ],
    },
    {
        "intro": "{N} students each built a different project for the "
                 "science fair, and each finished in a different place.",
        "cats": [
            {"name": "Student",
             "items": ["Maya", "Noah", "Priya", "Sam", "Tess", "Leo"]},
            {"name": "Project",
             "items": ["robot arm", "solar oven", "water filter",
                       "weather station", "crystal garden"],
             "ref": "the student who built the {}",
             "pos": "built the {}", "neg": "did not build the {}"},
            {"name": "Place", "ordered": True,
             "items": ["1st", "2nd", "3rd", "4th", "5th"],
             "ref": "the student who came {}",
             "pos": "came {}", "neg": "did not come {}",
             "less": "placed higher than", "more": "placed lower than"},
        ],
    },
    {
        "intro": "{N} lab robots each have a different job and a different "
                 "battery level.",
        "cats": [
            {"name": "Robot",
             "items": ["Bolt", "Cog", "Dash", "Echo", "Flux", "Gizmo"]},
            {"name": "Job",
             "items": ["welding", "sorting", "painting", "packing",
                       "mapping"],
             "ref": "the robot that does the {}",
             "pos": "does the {}", "neg": "does not do the {}"},
            {"name": "Battery", "ordered": True,
             "items": ["20%", "40%", "60%", "80%", "100%"],
             "ref": "the robot on {} battery",
             "pos": "is on {} battery", "neg": "is not on {} battery",
             "less": "has less charge than", "more": "has more charge than"},
        ],
    },
    {
        "intro": "{N} substations each had a different fault, and a repair "
                 "crew visited each one at a different time.",
        "cats": [
            {"name": "Substation",
             "items": ["Alder", "Birch", "Cedar", "Dune", "Elm", "Fern"]},
            {"name": "Fault",
             "items": ["tripped breaker", "blown fuse", "loose connector",
                       "failed relay", "cracked insulator"],
             "ref": "the substation with the {}",
             "pos": "had the {}", "neg": "did not have the {}"},
            {"name": "Visit", "ordered": True,
             "items": ["6 am", "8 am", "10 am", "noon", "2 pm"],
             "ref": "the substation visited at {}",
             "pos": "was visited at {}", "neg": "was not visited at {}",
             "less": "was visited earlier than",
             "more": "was visited later than"},
        ],
    },
]


def _cap(text):
    return text[0].upper() + text[1:]


class Clue:
    __slots__ = ("text", "kind", "test")

    def __init__(self, text, kind, test):
        self.text, self.kind, self.test = text, kind, test


def all_arrangements(n, k=3):
    """Every arrangement: (identity, perm, perm). a[c][row] = item index."""
    ident = tuple(range(n))
    perms = list(permutations(range(n)))
    return [(ident,) + combo for combo in product(perms, repeat=k - 1)]


def _row(a, cat, item):
    return a[cat].index(item)


def _build_pool(cats, truth, rng):
    n, k = len(cats[0]["items"]), len(cats)

    def ref(cat, item):
        name = cats[cat]["items"][item]
        return name if cat == 0 else cats[cat]["ref"].format(name)

    def pred(cat, item, positive=True):
        key = "pos" if positive else "neg"
        return cats[cat][key].format(cats[cat]["items"][item])

    pool = []
    # "X did Y" / "X did not do Y"
    for ca in range(k):
        for cb in range(max(ca + 1, 1), k):
            for ia in range(n):
                for ib in range(n):
                    a, b, x, y = ca, cb, ia, ib
                    if ca != 0 and rng.random() < 0.5:
                        a, b, x, y = cb, ca, ib, ia
                    same = truth[b][_row(truth, a, x)] == y
                    text = f"{_cap(ref(a, x))} {pred(b, y, same)}."
                    if same:
                        test = lambda A, a=a, b=b, x=x, y=y: \
                            A[b][_row(A, a, x)] == y
                    else:
                        test = lambda A, a=a, b=b, x=x, y=y: \
                            A[b][_row(A, a, x)] != y
                    pool.append(Clue(text, "pos" if same else "neg", test))
    # "X finished earlier than Y"
    for o in range(1, k):
        if not cats[o].get("ordered"):
            continue
        others = [c for c in range(k) if c != o]
        for rx in range(n):
            for ry in range(n):
                if truth[o][rx] >= truth[o][ry]:
                    continue
                cx, cy = rng.choice(others), rng.choice(others)
                ix, iy = truth[cx][rx], truth[cy][ry]
                if rng.random() < 0.5:
                    text = f"{_cap(ref(cx, ix))} {cats[o]['less']} " \
                           f"{ref(cy, iy)}."
                else:
                    text = f"{_cap(ref(cy, iy))} {cats[o]['more']} " \
                           f"{ref(cx, ix)}."
                test = lambda A, o=o, cx=cx, cy=cy, ix=ix, iy=iy: \
                    A[o][_row(A, cx, ix)] < A[o][_row(A, cy, iy)]
                pool.append(Clue(text, "order", test))
    # "Of X and Y, one did P and the other did Q"
    for rx in range(n):
        for ry in range(rx + 1, n):
            for _ in range(2):
                cr = rng.randrange(k)
                preds = [c for c in range(1, k) if c != cr]
                s, t = rng.choice(preds), rng.choice(preds)
                ix, iy = truth[cr][rx], truth[cr][ry]
                ip, iq = truth[s][rx], truth[t][ry]
                first, second = (ix, iy) if rng.random() < 0.5 else (iy, ix)
                text = (f"Of {ref(cr, first)} and {ref(cr, second)}, one "
                        f"{pred(s, ip)} and the other {pred(t, iq)}.")
                test = lambda A, cr=cr, s=s, t=t, ix=ix, iy=iy, ip=ip, iq=iq: (
                    (A[s][_row(A, cr, ix)] == ip and
                     A[t][_row(A, cr, iy)] == iq) or
                    (A[s][_row(A, cr, iy)] == ip and
                     A[t][_row(A, cr, ix)] == iq))
                pool.append(Clue(text, "pair", test))
    return pool


def count_solutions(n, clues, k=3):
    return sum(1 for a in all_arrangements(n, k)
               if all(c.test(a) for c in clues))


def make(n, rng, max_direct=1, scenario=None, tries=200):
    """Generate a puzzle with n items per category and one solution.

    max_direct: how many plain "X did Y" clues are allowed (fewer = harder).
    """
    sc = scenario or rng.choice(SCENARIOS)
    for _ in range(tries):
        cats = []
        for cdef in sc["cats"]:
            keep = sorted(rng.sample(range(len(cdef["items"])), n))
            cats.append({**cdef, "items": [cdef["items"][i] for i in keep]})
        k = len(cats)
        truth = (tuple(range(n)),) + tuple(
            tuple(rng.sample(range(n), n)) for _ in range(k - 1))
        pool = _build_pool(cats, truth, rng)
        weight = {"pos": 1.3, "neg": 1.0, "order": 0.7, "pair": 0.6}
        pool.sort(key=lambda c: rng.random() * weight[c.kind])
        chosen, left, direct = [], all_arrangements(n, k), 0
        for clue in pool:
            if clue.kind == "pos" and direct >= max_direct:
                continue
            kept = [a for a in left if clue.test(a)]
            if len(kept) < len(left):
                chosen.append(clue)
                left = kept
                direct += clue.kind == "pos"
            if len(left) == 1:
                break
        if len(left) != 1:
            continue
        for clue in rng.sample(chosen, len(chosen)):  # drop unneeded clues
            rest = [c for c in chosen if c is not clue]
            if count_solutions(n, rest, k) == 1:
                chosen = rest
        rng.shuffle(chosen)
        rows = [tuple(cats[c]["items"][truth[c][r]] for c in range(k))
                for r in range(n)]
        return {"type": "logicgrid", "n": n,
                "intro": sc["intro"].format(N=NUMBER_WORDS[n]),
                "cats": [{"name": c["name"], "items": c["items"]}
                         for c in cats],
                "clues": [c.text for c in chosen], "solution": rows,
                "_clue_objects": chosen}
    raise RuntimeError("no unique logic grid found; relax the settings")
