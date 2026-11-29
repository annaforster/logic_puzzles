"""Build "Grid and Gate Logic Puzzles": interior PDF plus wraparound cover.

    python make_book.py                    # full book: 80 puzzles
    python make_book.py --per-level 2      # short sample: 32 puzzles
    python make_book.py --seed 12 --out-dir volume2

Writes interior.pdf (A5, black and white, no bleed) and cover.pdf (colour,
back + spine + front with bleed, sized for the interior's page count).

per-level = puzzles per difficulty step per puzzle type. There are 4 puzzle
types x 4 steps (Easy, Medium, Advanced, Advanced), so 5 gives 80 puzzles.
"""
from __future__ import annotations

import argparse
import io
import random
from pathlib import Path

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfgen import canvas

import cover
import gates
import hashi
import logicgrid
import nonogram
import render
import verify
from render import BOLD, DISPLAY, FONT

# ------------------------------------------------------------------ settings
TITLE = "Grid and Gate"
SUBTITLE = "Logic Puzzles"
AUTHOR = "Anna Forster"            # shown on the copyright page and cover when set
YEAR = 2026

W, H = 5.83 * 72, 8.27 * 72     # A5, entered on KDP as a custom trim size
MX = 0.55 * 72                  # left/right margin (KDP minimum is 0.375 in)
MT, MB = 0.6 * 72, 0.62 * 72    # top / bottom margin
CW = W - 2 * MX                 # content width
TOP, BOTTOM = H - MT, MB

ALL_GATES = ("AND", "OR", "XOR", "NAND", "NOR")
ORDER = ("hashi", "gates", "logicgrid", "nonogram")
LEVEL_LABELS = ("Easy", "Medium", "Advanced", "Advanced")
MAX_ICON_SCORE = 60             # leave out pictures that need heavy guessing

# One entry per difficulty step, easiest first.
LEVELS = {
    "hashi": [dict(w=7, h=7, n_islands=8, max_branches=0),
              dict(w=8, h=8, n_islands=11, max_branches=0),
              dict(w=10, h=10, n_islands=18),
              dict(w=13, h=13, n_islands=28, min_branches=1)],
    "gates": [dict(n_inputs=3, mode="evaluate", gate_set=("AND", "OR"),
                   not_p=0.25),
              dict(n_inputs=3, mode="find",
                   gate_set=("AND", "OR", "NAND", "NOR"), not_p=0.2),
              dict(n_inputs=4, mode="find", gate_set=ALL_GATES, not_p=0.2,
                   min_kinds=3),
              dict(n_inputs=5, mode="find", gate_set=ALL_GATES, not_p=0.25,
                   min_kinds=3)],
    "logicgrid": [dict(n=3, max_direct=1), dict(n=4, max_direct=1),
                  dict(n=4, max_direct=0), dict(n=5, max_direct=0)],
    # icons = which third of the picture library to draw from (0 = easiest);
    # the size settings are the fallback when the library runs out.
    "nonogram": [dict(icons=0, w=8, h=8, max_branches=0),
                 dict(icons=1, w=10, h=10, max_branches=0),
                 dict(icons=2, w=10, h=10, max_branches=2),
                 dict(w=15, h=15, max_branches=2)],
}

SECTIONS = {
    "hashi": ("Power Grid",
              "Connect every substation into one single network.", [
                  "Each circle is a substation. Its number tells you how "
                  "many power lines connect to it.",
                  "Lines run straight across or straight up and down "
                  "between neighbouring substations.",
                  "Two substations can be joined by one line or two lines, "
                  "never more.",
                  "Lines cannot cross each other or pass through a "
                  "substation.",
                  "When you finish, every substation must be linked into "
                  "one single network.",
              ]),
    "gates": ("Logic Gates",
              "Trace the 1s and 0s through the gates to light the lamp.", [
                  "Every wire carries a 1 (ON) or a 0 (OFF). A gate reads "
                  "the wires on its left and sends one result out to the "
                  "right.",
                  "Work from the switches on the left towards the lamp on "
                  "the right, writing 1 or 0 on each wire as you go.",
                  "If the switch values are blank, find the one setting of "
                  "the switches that lights the lamp. Exactly one setting "
                  "works.",
              ]),
    "logicgrid": ("Logic Grids",
                  "Untangle the clues to work out what goes with what.", [
                      "Use the clues to work out which items belong "
                      "together. Every item is used exactly once.",
                      "Keep track in the grid: put a cross where a pairing "
                      "is impossible and a tick where you are certain.",
                      "A tick in a row or column means every other square "
                      "in that row or column of the same block is a cross.",
                      "Every puzzle can be solved by logic alone. You never "
                      "need to guess.",
                  ]),
    "nonogram": ("Pixel Pictures",
                 "Shade the right squares to reveal a hidden picture.", [
                     "The numbers beside a row or above a column give the "
                     "lengths of the shaded runs in that line, in order.",
                     "There is at least one blank square between two runs.",
                     "A 0 means the whole line stays blank.",
                     "Tip: put a small dot in squares you know are blank.",
                 ]),
}

GATE_RULES = [
    ("AND", "ON only when both inputs are ON."),
    ("OR", "ON when at least one input is ON."),
    ("XOR", "ON when exactly one input is ON."),
    ("NOT", "Flips its input: ON becomes OFF, OFF becomes ON."),
    ("NAND", "Opposite of AND: OFF only when both inputs are ON."),
    ("NOR", "Opposite of OR: ON only when both inputs are OFF."),
]


# ---------------------------------------------------------------- generation
def _fingerprint(p):
    kind = p["type"]
    if kind == "hashi":
        return (kind, tuple(p["islands"]), tuple(p["clues"]))
    if kind == "gates":
        return (kind, p["root"], repr(p["values"]))
    if kind == "logicgrid":
        return (kind, tuple(p["clues"]))
    return (kind, tuple(p["rows"]), tuple(p["cols"]))


def generate(per_level, seed):
    """Create every puzzle, grouped by type, easiest first. Same seed ->
    same book."""
    rng = random.Random(seed)
    ranked = [name for name, score in nonogram.ranked_icons()
              if score <= MAX_ICON_SCORE]
    third = max(1, len(ranked) // 3)
    tiers = [ranked[:third], ranked[third:2 * third], ranked[2 * third:]]
    puzzles, seen = [], set()
    for kind in ORDER:
        for level, settings in enumerate(LEVELS[kind]):
            icons = []
            tier = settings.get("icons")
            if tier is not None:
                pool = tiers[tier]
                icons = sorted(rng.sample(pool, min(per_level, len(pool))),
                               key=ranked.index, reverse=True)
            made = 0
            while made < per_level:
                s = {k: v for k, v in settings.items() if k != "icons"}
                if kind == "hashi":
                    p = hashi.make(rng=rng, **s)
                elif kind == "gates":
                    p = gates.make(rng=rng, **s)
                elif kind == "logicgrid":
                    sc = logicgrid.SCENARIOS[
                        (made + level) % len(logicgrid.SCENARIOS)]
                    p = logicgrid.make(rng=rng, scenario=sc, **s)
                elif icons:
                    p = nonogram.make(10, 10, rng, icon=icons.pop())
                else:
                    p = nonogram.make(rng=rng, **s)
                key = _fingerprint(p)
                if key in seen:
                    continue
                seen.add(key)
                p["level"] = level
                p["label"] = LEVEL_LABELS[level]
                p["num"] = len(puzzles) + 1
                puzzles.append(p)
                made += 1
    return puzzles


def art_puzzles(seed):
    """Small fixed puzzles used purely as decoration and worked examples."""
    rng = random.Random(seed * 7919 + 11)
    return {
        "hashi": hashi.make(6, 6, 9, rng, max_branches=0),
        "hashi_small": hashi.make(5, 5, 5, rng, max_branches=0),
        "hashi_big": hashi.make(9, 9, 17, rng),
        "gates": gates.make(3, rng, "find", ("AND", "OR", "NAND", "NOR"),
                            not_p=0.3),
        "gates4": gates.make(4, rng, "find", ALL_GATES, 0.2, min_kinds=3),
        "nonogram": nonogram.make(10, 10, rng, icon="house"),
        "nonogram_small": nonogram.make(5, 5, rng, max_branches=0),
    }


# ------------------------------------------------------------- page furniture
def badge(c, label, x, y_mid, align="right"):
    """Difficulty pill. Returns its width."""
    text, fs, gap = label.upper(), 6.6, 0.9
    w = pdfmetrics.stringWidth(text, BOLD, fs) + gap * (len(text) - 1) + 14
    h = 13
    if align == "right":
        x -= w
    c.setLineWidth(0.8)
    c.setStrokeGray(0)
    c.setFillGray({"Easy": 1, "Medium": 0.8}.get(label, 0))
    c.roundRect(x, y_mid - h / 2, w, h, h / 2, stroke=1, fill=1)
    c.setFillGray(1 if label == "Advanced" else 0)
    render.spaced(c, text, x + w / 2, y_mid - fs * 0.36, BOLD, fs, gap,
                  "centre")
    c.setFillGray(0)
    return w


def number_box(c, text, x, y_top, size=13, h=22):
    """Black box with a white puzzle number. Returns its width."""
    w = max(h + 4, pdfmetrics.stringWidth(text, DISPLAY, size) + 14)
    c.setFillGray(0)
    c.roundRect(x, y_top - h, w, h, 4, stroke=0, fill=1)
    c.setFillGray(1)
    c.setFont(DISPLAY, size)
    c.drawCentredString(x + w / 2, y_top - h / 2 - size * 0.36, text)
    c.setFillGray(0)
    return w


class Book:
    def __init__(self, target, toc):
        render.register_fonts()
        self.c = canvas.Canvas(target, pagesize=(W, H),
                               initialFontName=FONT)
        self.c.setTitle(f"{TITLE} {SUBTITLE}")
        if AUTHOR:
            self.c.setAuthor(AUTHOR)
        self.page = 0
        self.toc = toc          # page numbers from the first layout pass
        self.marks = {}         # page numbers found in this pass

    def new_page(self, footer=None):
        c = self.c
        if self.page:
            c.showPage()
        self.page += 1
        c.setFillGray(0)
        c.setStrokeGray(0)
        if footer is not None:
            c.setFont(BOLD, 8.5)
            c.drawCentredString(W / 2, MB * 0.5, str(self.page))
            c.setFillGray(0.4)
            render.spaced(c, f"{TITLE} {SUBTITLE}".upper(), MX, MB * 0.5,
                          FONT, 5.6, 0.9)
            if footer:
                render.spaced(c, footer.upper(), W - MX, MB * 0.5, FONT, 5.6,
                              0.9, "right")
            c.setFillGray(0)

    def mark(self, key):
        self.marks[key] = self.page

    def page_of(self, key):
        return str(self.toc.get(key, "0"))

    def puzzle_header(self, number_text, section, label=None, note=None):
        """Top strip of a puzzle page. Returns the first usable baseline."""
        c = self.c
        w = number_box(c, number_text, MX, TOP)
        render.spaced(c, section.upper(), MX + w + 9, TOP - 14.5, BOLD, 8.2,
                      1.3)
        if note:
            c.setFont(FONT, 8)
            c.setFillGray(0.35)
            c.drawString(MX + w + 9 + pdfmetrics.stringWidth(
                section.upper(), BOLD, 8.2) + 1.3 * len(section) + 8,
                TOP - 14.5, note)
            c.setFillGray(0)
        if label:
            badge(c, label, W - MX, TOP - 11)
        c.setLineWidth(0.7)
        c.line(MX, TOP - 28, W - MX, TOP - 28)
        return TOP - 48

    def save(self):
        self.c.showPage()
        self.c.save()


def _ranges(puzzles, kind):
    """[(label, first, last)] for one puzzle type, merging equal labels."""
    out = []
    for p in puzzles:
        if p["type"] != kind:
            continue
        if out and out[-1][0] == p["label"]:
            out[-1][2] = p["num"]
        else:
            out.append([p["label"], p["num"], p["num"]])
    return out


def _span(first, last):
    return f"{first}" if first == last else f"{first}–{last}"


# ---------------------------------------------------------------- front pages
def _title_page(book, art):
    c = book.c
    book.new_page()
    fx, fy, fw, fh = MX, MB, CW, H - MT - MB
    step = fw / 30
    c.setStrokeGray(0.86)
    c.setLineWidth(0.3)
    for i in range(1, 30):
        c.line(fx + i * step, fy, fx + i * step, fy + fh)
    for i in range(1, int(fh / step) + 1):
        c.line(fx, fy + i * step, fx + fw, fy + i * step)
    c.setStrokeGray(0)
    c.setLineWidth(1)
    c.rect(fx, fy, fw, fh, stroke=1, fill=0)
    size = 200
    render.draw_hashi(c, art["hashi_big"], fx + (fw - size) / 2,
                      fy + fh - size - 22, size, solution=True, dots=False)
    band_h, band_y = 96, fy + 150
    c.setFillGray(0)
    c.rect(fx, band_y, fw, band_h, stroke=0, fill=1)
    c.setFillGray(1)
    c.setFont(DISPLAY, 37)
    c.drawCentredString(W / 2, band_y + 44, TITLE)
    render.spaced(c, SUBTITLE.upper(), W / 2, band_y + 20, BOLD, 11.5, 5,
                  "centre")
    c.setFillGray(0)
    render.draw_gates(c, art["gates"], fx + 34, fy + 16, fw - 68, 118,
                      row_h=38, labels=False)


def _copyright_page(book, n_puzzles):
    c = book.c
    book.new_page()
    y = MB + 96
    c.setFont(BOLD, 9)
    c.drawString(MX, y, f"{TITLE} {SUBTITLE}")
    lines = [f"Copyright © {YEAR}" + (f" {AUTHOR}" if AUTHOR else ""),
             "All rights reserved. No part of this book may be reproduced "
             "without written permission, except for personal use of the "
             "puzzle pages.",
             f"All {n_puzzles} puzzles in this book were generated and "
             "checked computationally. Each one has exactly one solution."]
    y -= 16
    for line in lines:
        y = render.paragraph(c, line, MX, y, CW * 0.8, size=8) - 5


def _contents_page(book, puzzles):
    c = book.c
    book.new_page(footer="")
    c.setFont(DISPLAY, 26)
    c.drawString(MX, TOP - 26, "Contents")
    c.setLineWidth(1.6)
    c.line(MX, TOP - 40, MX + 44, TOP - 40)
    y = TOP - 84
    rows = [(f"{i:02d}", SECTIONS[k][0], SECTIONS[k][1],
             _span(min(p["num"] for p in puzzles if p["type"] == k),
                   max(p["num"] for p in puzzles if p["type"] == k)), k)
            for i, k in enumerate(ORDER, 1)]
    for num, name, blurb, span, key in rows:
        c.setFont(DISPLAY, 20)
        c.setFillGray(0.62)
        c.drawString(MX, y - 5, num)
        c.setFillGray(0)
        c.setFont(BOLD, 12.5)
        c.drawString(MX + 40, y, name)
        c.setFont(FONT, 8.5)
        c.setFillGray(0.3)
        c.drawString(MX + 40, y - 13.5, f"Puzzles {span}.  {blurb}")
        c.setFillGray(0)
        c.setFont(BOLD, 12.5)
        c.drawRightString(W - MX, y, book.page_of(key))
        c.setLineWidth(0.4)
        c.setStrokeGray(0.7)
        c.line(MX, y - 25, W - MX, y - 25)
        c.setStrokeGray(0)
        y -= 52
    c.setFont(BOLD, 12.5)
    c.drawString(MX + 40, y, "Solutions")
    c.drawRightString(W - MX, y, book.page_of("solutions"))
    y -= 62
    c.setFont(BOLD, 9)
    c.drawString(MX, y, "Difficulty")
    y -= 22
    notes = [("Easy", "A gentle start. Every step follows directly from "
                      "the one before."),
             ("Medium", "Longer chains of reasoning, still no guessing."),
             ("Advanced", "Bigger puzzles that reward patience and a "
                          "methodical approach.")]
    for label, note in notes:
        badge(c, label, MX, y + 3, align="left")
        render.paragraph(c, note, MX + 74, y, CW - 74, size=8.5)
        y -= 30
    render.paragraph(c, "Each section starts Easy and works up to Advanced, "
                        "so you can begin any section at the level that "
                        "suits you.", MX, y - 8, CW, size=8.5)


# ------------------------------------------------------------- section pages
def _section_opener(book, kind, index, puzzles, art):
    c = book.c
    name, blurb, _ = SECTIONS[kind]
    book.new_page(footer=name)
    book.mark(kind)
    px, pw = MX, CW
    py = MB + 150
    ph = TOP - py
    c.setFillGray(0)
    c.roundRect(px, py, pw, ph, 9, stroke=0, fill=1)
    c.setFillGray(0.45)
    c.setFont(DISPLAY, 60)
    c.drawString(px + 20, py + ph - 68, f"{index:02d}")
    c.setFillGray(1)
    c.setFont(DISPLAY, 30)
    c.drawString(px + 20, py + ph - 108, name)
    ax, ay, aw, ah = px + 22, py + 22, pw - 44, ph - 108 - 44
    white = dict(ink=(1, 1, 1), paper=(0, 0, 0), fill=(1, 1, 1),
                 faint=(0.45, 0.45, 0.45))
    with render.theme(**white):
        size = min(aw, ah)
        sx = ax + aw - size
        if kind == "hashi":
            render.draw_hashi(c, art["hashi"], sx, ay, size, solution=True)
        elif kind == "gates":
            render.draw_gates(c, art["gates4"], ax, ay, aw, ah, row_h=44,
                              labels=False)
        elif kind == "logicgrid":
            render.draw_logicgrid_motif(c, sx, ay, size)
        else:
            render.draw_nonogram(c, art["nonogram"], sx, ay, size,
                                 solution=True, clues=False)
    c.setFillGray(0)
    c.setStrokeGray(0)
    y = py - 30
    c.setFont(BOLD, 12)
    c.drawString(MX, y, blurb)
    y -= 34
    for label, first, last in _ranges(puzzles, kind):
        w = badge(c, label, MX, y + 3, align="left")
        c.setFont(FONT, 9.5)
        c.drawString(MX + 76, y, f"Puzzles {_span(first, last)}")
        y -= 23


def _how_to_page(book, kind, art):
    c = book.c
    name, _, rules = SECTIONS[kind]
    book.new_page(footer=name)
    render.spaced(c, name.upper(), MX, TOP - 8, BOLD, 8.2, 1.3)
    c.setFont(DISPLAY, 22)
    c.drawString(MX, TOP - 36, "How to play")
    c.setLineWidth(1.6)
    c.line(MX, TOP - 48, MX + 44, TOP - 48)
    y = TOP - 78
    for i, rule in enumerate(rules, 1):
        c.setFont(DISPLAY, 11)
        c.drawString(MX, y, str(i))
        y = render.paragraph(c, rule, MX + 20, y, CW - 20, size=10) - 6
    y -= 14
    if kind in ("hashi", "nonogram"):
        ex = art["hashi_small"] if kind == "hashi" else art["nonogram_small"]
        draw = render.draw_hashi if kind == "hashi" else render.draw_nonogram
        c.setFont(BOLD, 10)
        c.drawString(MX, y, "Example")
        size = 128
        top = y - 16
        for i, (label, solved) in enumerate((("Puzzle", False),
                                             ("Solved", True))):
            x = MX + 14 + i * (size + 56)
            draw(c, ex, x, top - size, size, solution=solved)
            c.setFillGray(0)
            c.setFont(FONT, 8.5)
            c.drawCentredString(x + size / 2, top - size - 15, label)
    elif kind == "gates":
        c.setFont(BOLD, 10)
        c.drawString(MX, y, "The gates")
        y -= 38
        for i, (gate, rule) in enumerate(GATE_RULES):
            col, row = i % 2, i // 2
            gx = MX + 30 + col * (CW / 2)
            gy = y - row * 62
            c.setStrokeGray(0)
            c.setLineWidth(1)
            for dy in ((0,) if gate == "NOT" else (8, -8)):
                c.line(gx - 30, gy + dy, gx - 12, gy + dy)
            c.line(gx + 18, gy, gx + 30, gy)
            render.draw_gate(c, gate, gx, gy, 44, 35)
            c.setFillGray(0)
            render.paragraph(c, rule, gx + 36, gy + 9, CW / 2 - 70, size=8.3)
    else:
        c.setFont(BOLD, 10)
        c.drawString(MX, y, "Using the grid")
        size = 132
        render.draw_logicgrid_motif(c, MX + 10, y - 18 - size, size)
        c.setFillGray(0)
        render.paragraph(
            c, "Each block of the grid compares two groups. Work through "
               "the clues one at a time, marking what each one rules out "
               "or confirms. When a block has one tick in every row and "
               "column, that pairing is solved.",
            MX + size + 30, y - 30, CW - size - 30, size=9)


# --------------------------------------------------------------- puzzle pages
def _square_puzzle(book, p, name):
    c = book.c
    book.new_page(footer=name)
    y = book.puzzle_header(str(p["num"]), name, p["label"])
    area_top, area_bottom = y + 10, BOTTOM + 14
    avail = area_top - area_bottom
    if p["type"] == "hashi":
        size = min(CW, max(p["w"], p["h"]) * 48, avail)
        draw = render.draw_hashi
    else:
        size = min(CW, max(render.nonogram_cells(p)) * 28, avail)
        draw = render.draw_nonogram
    lift = min(24, (avail - size) / 2)  # sit slightly above centre
    draw(c, p, (W - size) / 2, area_bottom + (avail - size) / 2 + lift, size)


def _gates_pages(book, items, name):
    c = book.c
    for i in range(0, len(items), 2):
        pair = items[i:i + 2]
        book.new_page(footer=name)
        y = book.puzzle_header(_span(pair[0]["num"], pair[-1]["num"]), name)
        slot = (y + 12 - (BOTTOM + 10)) / 2
        y_top = y + 12
        for p in pair:
            w = number_box(c, str(p["num"]), MX, y_top - 2, size=10, h=17)
            badge(c, p["label"], MX + w + 8, y_top - 10.5, align="left")
            prompt = ("The switches are set as shown (1 = ON, 0 = OFF). "
                      "Is the lamp ON or OFF?" if p["mode"] == "evaluate"
                      else "Which switch settings light the lamp? "
                           "Exactly one combination works.")
            ty = render.paragraph(c, prompt, MX, y_top - 34, CW, size=9.2)
            box_top = ty + 4
            box_h = min(56 * p["n"], box_top - (y_top - slot) - 8)
            render.draw_gates(c, p, MX, box_top - box_h, CW, box_h,
                              row_h=56)
            y_top -= slot


def _logicgrid_page(book, p, name):
    c = book.c
    book.new_page(footer=name)
    y = book.puzzle_header(str(p["num"]), name, p["label"])
    y = render.logicgrid_text(c, p, MX, y, CW)
    floor = BOTTOM + 12
    cell = render.logicgrid_cell(p, CW, y - 4 - floor)
    if cell < 13.5:  # not enough room left: give the grid its own page
        book.new_page(footer=name)
        y = book.puzzle_header(str(p["num"]), name, p["label"],
                               note="solving grid")
        cell = render.logicgrid_cell(p, CW, y - floor, largest=27)
        y -= 6
    render.draw_logicgrid_grid(c, p, MX, y - 4, CW, cell)


# ------------------------------------------------------------------ solutions
def _solution_pages(book, puzzles):
    c = book.c
    first = True
    for kind in ("hashi", "nonogram"):
        name = SECTIONS[kind][0]
        items = [p for p in puzzles if p["type"] == kind]
        draw = render.draw_hashi if kind == "hashi" else render.draw_nonogram
        for i, p in enumerate(items):
            if i % 4 == 0:
                book.new_page(footer="Solutions")
                if first:
                    book.mark("solutions")
                    first = False
                y0 = book.puzzle_header("✓", "Solutions", note=name) + 14
                slot_w, slot_h = CW / 2, (y0 - BOTTOM - 8) / 2
            col, row = i % 2, (i % 4) // 2
            x = MX + col * slot_w
            top = y0 - row * slot_h
            w = number_box(c, str(p["num"]), x, top, size=8.5, h=14)
            if p.get("name"):
                c.setFont(FONT, 8)
                c.drawString(x + w + 6, top - 10, p["name"])
            size = min(slot_w - 16, slot_h - 30)
            draw(c, p, x + (slot_w - 8 - size) / 2, top - 20 - size, size,
                 solution=True)
            c.setFillGray(0)
    for kind in ("gates", "logicgrid"):
        name = SECTIONS[kind][0]
        y = None
        for p in puzzles:
            if p["type"] != kind:
                continue
            text = render.gates_answer(p) if kind == "gates" \
                else render.logicgrid_answer(p)
            need = render.paragraph_height(text, CW - 34, 8.6) + 8
            if y is None or y - need < BOTTOM + 6:
                book.new_page(footer="Solutions")
                y = book.puzzle_header("✓", "Solutions", note=name) + 6
            number_box(c, str(p["num"]), MX, y + 10, size=8.5, h=14)
            y = render.paragraph(c, text, MX + 34, y, CW - 34, size=8.6) - 8


# ---------------------------------------------------------------------- build
def _layout(target, puzzles, art, toc):
    book = Book(target, toc)
    _title_page(book, art)
    _copyright_page(book, len(puzzles))
    _contents_page(book, puzzles)
    for index, kind in enumerate(ORDER, 1):
        name = SECTIONS[kind][0]
        _section_opener(book, kind, index, puzzles, art)
        _how_to_page(book, kind, art)
        items = [p for p in puzzles if p["type"] == kind]
        if kind == "gates":
            _gates_pages(book, items, name)
        elif kind == "logicgrid":
            for p in items:
                _logicgrid_page(book, p, name)
        else:
            for p in items:
                _square_puzzle(book, p, name)
    _solution_pages(book, puzzles)
    book.save()
    return book


def build(out_dir, per_level=5, seed=1, spine_text=True):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    puzzles = generate(per_level, seed)
    verify.check_all(puzzles)  # refuse to print an unfair puzzle
    art = art_puzzles(seed)
    first = _layout(io.BytesIO(), puzzles, art, {})  # find page numbers
    book = _layout(str(out_dir / "interior.pdf"), puzzles, art, first.marks)
    assert book.marks == first.marks and book.page == first.page
    pages = book.page + book.page % 2  # KDP rounds up to an even count
    info = cover.build(str(out_dir / "cover.pdf"), pages, art,
                       title=TITLE, subtitle=SUBTITLE, author=AUTHOR,
                       n_puzzles=len(puzzles), trim=(W, H),
                       section_names=[SECTIONS[k][0] for k in ORDER],
                       spine_text=spine_text)
    return puzzles, book.page, info


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--per-level", type=int, default=5)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--out-dir", default="output")
    ap.add_argument("--no-spine-text", action="store_true")
    args = ap.parse_args()
    made, pages, info = build(args.out_dir, args.per_level, args.seed,
                              not args.no_spine_text)
    print(f"interior.pdf: {len(made)} puzzles, {pages} pages, "
          f"all verified unique")
    print(f"cover.pdf: {info['width_in']:.3f} x {info['height_in']:.3f} in, "
          f"spine {info['spine_in']:.3f} in for {info['pages']} pages, "
          f"spine text {'on' if info['spine_text'] else 'off'}")
