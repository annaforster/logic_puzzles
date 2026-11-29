"""Wraparound paperback cover (back + spine + front) in the Blueprint look.

Sized to KDP's rules: 0.125 in bleed on every outside edge, spine width
from the page count, spine text only from 79 pages up, and nothing important
within 0.25 in of the trim edge. The lower part of the back cover is left
clear because KDP prints the barcode there.
"""
from __future__ import annotations

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfgen import canvas

import render
from render import BOLD, DISPLAY, FONT

BLEED = 0.125 * 72
SPINE_PER_PAGE = {"white": 0.002252 * 72, "cream": 0.0025 * 72}
MIN_SPINE_TEXT_PAGES = 79
SPINE_TEXT_MARGIN = 0.0625 * 72

NAVY = (0.043, 0.129, 0.275)
GRID_FINE = (0.078, 0.184, 0.349)
GRID_MAJOR = (0.118, 0.247, 0.435)
LINE = (0.93, 0.96, 1.0)
SOFT = (0.62, 0.74, 0.90)
ACCENT = (1.0, 0.79, 0.28)

BLUE = dict(ink=LINE, paper=NAVY, fill=LINE, faint=(0.30, 0.45, 0.66))


def _frame(c, x, y, w, h, inset=20, tick=12):
    """Thin drawing-sheet border with corner ticks."""
    c.setStrokeColorRGB(*SOFT)
    c.setLineWidth(0.7)
    c.rect(x + inset, y + inset, w - 2 * inset, h - 2 * inset, stroke=1,
           fill=0)
    c.setLineWidth(1.6)
    c.setStrokeColorRGB(*LINE)
    for cx, sx in ((x + inset, 1), (x + w - inset, -1)):
        for cy, sy in ((y + inset, 1), (y + h - inset, -1)):
            c.line(cx, cy, cx + sx * tick, cy)
            c.line(cx, cy, cx, cy + sy * tick)


def _dimension(c, x1, x2, y):
    """Blueprint-style dimension line with end ticks."""
    c.setStrokeColorRGB(*SOFT)
    c.setLineWidth(0.6)
    c.line(x1, y, x2, y)
    for x in (x1, x2):
        c.line(x, y - 4, x, y + 4)
        c.line(x - 3, y - 3, x + 3, y + 3)


def build(path, pages, art, title, subtitle, author, n_puzzles, trim,
          section_names, spine_text=True, paper="white"):
    render.register_fonts()
    W, H = trim
    spine = pages * SPINE_PER_PAGE[paper]
    full_w, full_h = 2 * BLEED + 2 * W + spine, H + 2 * BLEED
    c = canvas.Canvas(path, pagesize=(full_w, full_h), initialFontName=FONT)
    c.setTitle(f"{title} {subtitle} cover")
    back_x, spine_x, front_x = BLEED, BLEED + W, BLEED + W + spine
    y0 = BLEED  # bottom trim line

    # background and blueprint grid across the whole wrap
    c.setFillColorRGB(*NAVY)
    c.rect(0, 0, full_w, full_h, stroke=0, fill=1)
    step = W / 40
    for major in (False, True):
        c.setStrokeColorRGB(*(GRID_MAJOR if major else GRID_FINE))
        c.setLineWidth(0.5 if major else 0.35)
        i = 0
        while front_x - i * step > 0 or front_x + i * step < full_w:
            if (i % 5 == 0) == major:
                for x in {front_x - i * step, front_x + i * step}:
                    c.line(x, 0, x, full_h)
            i += 1
        i = 0
        while y0 + i * step < full_h + step:
            if (i % 5 == 0) == major:
                for y in {y0 + i * step, y0 - i * step}:
                    c.line(0, y, full_w, y)
            i += 1

    # ------------------------------------------------------------- front
    cx = front_x + W / 2
    _frame(c, front_x, y0, W, H)
    hero = 232
    hero_y = y0 + H - 46 - hero
    with render.theme(**BLUE):
        render.draw_hashi(c, art["hashi_big"], cx - hero / 2, hero_y, hero,
                          solution=True)
    title_size = 47
    while pdfmetrics.stringWidth(title, DISPLAY, title_size) > W - 76:
        title_size -= 1
    title_y = hero_y - 62
    c.setFillColorRGB(*LINE)
    c.setFont(DISPLAY, title_size)
    c.drawCentredString(cx, title_y, title)
    tw = pdfmetrics.stringWidth(title, DISPLAY, title_size)
    c.setFillColorRGB(*ACCENT)
    render.spaced(c, subtitle.upper(), cx, title_y - 30, BOLD, 15, 6.5,
                  "centre")
    _dimension(c, cx - tw / 2, cx + tw / 2, title_y - 46)
    circuit_top = title_y - 62
    circuit_bottom = y0 + 40 + (18 if author else 0)
    with render.theme(**BLUE):
        render.draw_gates(c, art["gates4"], front_x + 44,
                          circuit_bottom, W - 88,
                          circuit_top - circuit_bottom, row_h=40,
                          labels=False, lamp_rgb=ACCENT)
    if author:
        c.setFillColorRGB(*LINE)
        render.spaced(c, author.upper(), cx, y0 + 34, BOLD, 10, 3, "centre")

    # -------------------------------------------------------------- back
    bx = back_x + W / 2
    _frame(c, back_x, y0, W, H)
    c.setFillColorRGB(*LINE)
    c.setFont(DISPLAY, 21)
    c.drawCentredString(bx, y0 + H - 74, "Four kinds of logic puzzle")
    _dimension(c, bx - 60, bx + 60, y0 + H - 90)
    size = 104
    cells = [(0, 0, "hashi"), (1, 0, "gates"), (0, 1, "logicgrid"),
             (1, 1, "nonogram")]
    for (col, row, kind), name in zip(cells, section_names):
        ccx = back_x + W * (0.29 + 0.42 * col)
        top = y0 + H - 122 - row * (size + 44)
        with render.theme(**BLUE):
            if kind == "hashi":
                render.draw_hashi(c, art["hashi"], ccx - size / 2,
                                  top - size, size, solution=True,
                                  dots=False)
            elif kind == "gates":
                render.draw_gates(c, art["gates"], ccx - size / 2 - 12,
                                  top - size + 6, size + 24, size - 12,
                                  row_h=30, labels=False, lamp_rgb=ACCENT)
            elif kind == "logicgrid":
                render.draw_logicgrid_motif(c, ccx - size / 2 + 6,
                                            top - size + 6, size - 12)
            else:
                render.draw_nonogram(c, art["nonogram"], ccx - size / 2 + 6,
                                     top - size + 6, size - 12,
                                     solution=True, clues=False)
        c.setFillColorRGB(*ACCENT)
        render.spaced(c, name.upper(), ccx, top - size - 16, BOLD, 7.6, 1.6,
                      "centre")
    c.setFillColorRGB(*LINE)
    text_y = y0 + H - 122 - 2 * (size + 44) - 14
    for line in (f"{n_puzzles} puzzles, from Easy to Advanced.",
                 "Every puzzle has exactly one solution.",
                 "Full solutions at the back."):
        c.setFont(FONT, 10.5)
        c.drawCentredString(bx, text_y, line)
        text_y -= 16
    clear_zone = text_y + 16 - y0  # blank height left for the barcode

    # -------------------------------------------------------------- spine
    has_text = spine_text and pages >= MIN_SPINE_TEXT_PAGES
    if has_text:
        fs = min(8.0, (spine - 2 * SPINE_TEXT_MARGIN) / 0.74)
        c.saveState()
        c.translate(spine_x + spine / 2, y0 + H / 2)
        c.rotate(-90)
        c.setFillColorRGB(*LINE)
        render.spaced(c, f"{title} {subtitle}".upper(), 0, -fs * 0.36, BOLD,
                      fs, fs * 0.16, "centre")
        c.restoreState()
    c.showPage()
    c.save()
    return {"pages": pages, "spine_in": spine / 72,
            "width_in": full_w / 72, "height_in": full_h / 72,
            "spine_text": has_text, "barcode_clear_in": clear_zone / 72}
