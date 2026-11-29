"""Logic gate circuit puzzles: generator and brute-force checker.

A circuit is a tree. Nodes are tuples:
    ("in", "A")            a switch
    ("NOT", child)         inverter
    (gate, left, right)    gate in AND / OR / XOR / NAND / NOR

Two puzzle modes:
    "evaluate"  switch values are given; is the lamp ON or OFF?
    "find"      which switch settings light the lamp? (exactly one works)
"""
from __future__ import annotations

from itertools import product

BINARY = {
    "AND": lambda a, b: a & b,
    "OR": lambda a, b: a | b,
    "XOR": lambda a, b: a ^ b,
    "NAND": lambda a, b: 1 - (a & b),
    "NOR": lambda a, b: 1 - (a | b),
}
NAMES = "ABCDEFGH"


def random_circuit(n_inputs, rng, gate_set, not_p=0.2):
    """Random tree joining neighbouring signals, so wires never cross."""
    signals = [("in", NAMES[i]) for i in range(n_inputs)]
    while len(signals) > 1:
        k = rng.randrange(len(signals) - 1)
        left, right = signals[k], signals[k + 1]
        if left[0] == "in" and rng.random() < not_p:
            left = ("NOT", left)
        if right[0] == "in" and rng.random() < not_p:
            right = ("NOT", right)
        node = (rng.choice(gate_set), left, right)
        signals[k:k + 2] = [node]
    return signals[0]


def evaluate(node, values):
    kind = node[0]
    if kind == "in":
        return values[node[1]]
    if kind == "NOT":
        return 1 - evaluate(node[1], values)
    return BINARY[kind](evaluate(node[1], values), evaluate(node[2], values))


def gate_kinds(node):
    if node[0] == "in":
        return set()
    kinds = {node[0]}
    for child in node[1:]:
        kinds |= gate_kinds(child)
    return kinds


def winning_settings(root, n_inputs):
    """Every switch setting that lights the lamp."""
    names = NAMES[:n_inputs]
    wins = []
    for bits in product((0, 1), repeat=n_inputs):
        values = dict(zip(names, bits))
        if evaluate(root, values):
            wins.append(values)
    return wins


def make(n_inputs, rng, mode="evaluate", gate_set=("AND", "OR"), not_p=0.2,
         min_kinds=2, tries=5000):
    for _ in range(tries):
        root = random_circuit(n_inputs, rng, list(gate_set), not_p)
        if len(gate_kinds(root)) < min(min_kinds, n_inputs - 1):
            continue
        wins = winning_settings(root, n_inputs)
        if mode == "find":
            if len(wins) != 1:
                continue
            if not 0 < sum(wins[0].values()) < n_inputs:
                continue  # all-ON or all-OFF answers are too easy to guess
            values, answer = None, wins[0]
        else:
            if not 0 < len(wins) < 2 ** n_inputs:
                continue  # skip circuits that are always ON or always OFF
            values = {NAMES[i]: rng.randint(0, 1) for i in range(n_inputs)}
            answer = evaluate(root, values)
        return {"type": "gates", "mode": mode, "n": n_inputs, "root": root,
                "values": values, "solution": answer}
    raise RuntimeError("no suitable circuit found; relax the settings")


def layout(root):
    """Place nodes: {node: (level, row)}. Switches sit at level 0."""
    pos, counter = {}, [0]

    def rec(node):
        if node[0] == "in":
            pos[node] = (0, float(counter[0]))
            counter[0] += 1
        elif node[0] == "NOT":
            level, row = rec(node[1])
            pos[node] = (level + 1, row)
        else:
            la, ra = rec(node[1])
            lb, rb = rec(node[2])
            pos[node] = (max(la, lb) + 1, (ra + rb) / 2)
        return pos[node]

    rec(root)
    return pos
