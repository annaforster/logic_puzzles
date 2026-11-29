"""Drawing code: turns puzzle dicts into vector graphics on a PDF canvas."""
from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path

from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

import gates as gates_mod

FONT, BOLD, DISPLAY = "Inter-Regular", "Inter-Bold", "InterDisplay-Black"
FONT_DIR = Path(__file__).parent / "fonts"

# Colours every drawing function uses (RGB, 0-1). The cover and the section
# pages swap these to draw light-on-dark line art with the same code.
THEME = {
    "ink": (0, 0, 0),             # lines and text
    "paper": (1, 1, 1),           # fill behind circles, gates, switches
    "faint": (0.72, 0.72, 0.72),  # guide dots
    "fill": (0.2, 0.2, 0.2),      # shaded nonogram squares
}


@contextmanager
def theme(**colours):
    """Temporarily override THEME colours."""
    saved = dict(THEME)
    THEME.update(colours)
    try:
        yield
    finally:
        THEME.clear()
        THEME.update(saved)


def _ink(c):
    c.setStrokeColorRGB(*THEME["ink"])
    c.setFillColorRGB(*THEME["ink"])


def _paper(c):
    c.setFillColorRGB(*THEME["paper"])


def register_fonts():
    """Bundled TrueType fonts, so they are embedded (KDP requires this)."""
    for name in (FONT, BOLD, DISPLAY):
        pdfmetrics.registerFont(TTFont(name, str(FONT_DIR / f"{name}.ttf")))


def paragraph(c, text, x, y, width, size=10, font=None, leading=None):
    """Draw wrapped text starting at baseline y. Returns the next baseline."""
    font = font or FONT
    leading = leading or size * 1.42
    c.setFont(font, size)
    for line in simpleSplit(text, font, size, width):
        c.drawString(x, y, line)
        y -= leading
    return y


def paragraph_height(text, width, size=10, font=None, leading=None):
    leading = leading or size * 1.42
    return len(simpleSplit(text, font or FONT, size, width)) * leading


def spaced(c, text, x, y, font, size, spacing, align="left"):
    """Draw letter-spaced text. align: left / centre / right."""
    width = pdfmetrics.stringWidth(text, font, size) + spacing * (len(text) - 1)
    if align == "centre":
        x -= width / 2
    elif align == "right":
        x -= width
    obj = c.beginText(x, y)
    obj.setFont(font, size)
    obj.setCharSpace(spacing)
    obj.textOut(text)
    obj.setCharSpace(0)  # the setting would otherwise carry on down the page
    c.drawText(obj)
    return width


# ---------------------------------------------------------------- Power Grid
def draw_hashi(c, p, x, y, size, solution=False, dots=True):
    """Draw inside the square with bottom-left corner (x, y)."""
    w, h = p["w"], p["h"]
    cell = size / max(w, h)
    ox = x + (size - cell * w) / 2
    oy = y + (size - cell * h) / 2

    def centre(pt):
        return ox + (pt[0] + 0.5) * cell, oy + (h - pt[1] - 0.5) * cell

    if dots:
        c.setFillColorRGB(*THEME["faint"])
        for gx in range(w):
            for gy in range(h):
                dx, dy = centre((gx, gy))
                c.circle(dx, dy, max(0.5, cell * 0.03), stroke=0, fill=1)
    _ink(c)
    if solution:
        c.setLineWidth(max(0.8, cell * 0.05))
        gap = cell * 0.09
        for (i, j), v in p["solution"].items():
            (x1, y1), (x2, y2) = centre(p["islands"][i]), centre(p["islands"][j])
            for off in ((0,) if v == 1 else (-gap, gap)):
                if y1 == y2:
                    c.line(x1, y1 + off, x2, y2 + off)
                else:
                    c.line(x1 + off, y1, x2 + off, y2)
    r = cell * 0.36
    fs = cell * 0.44
    c.setLineWidth(max(0.8, cell * 0.04))
    for pt, clue in zip(p["islands"], p["clues"]):
        cx, cy = centre(pt)
        _paper(c)
        c.circle(cx, cy, r, stroke=1, fill=1)
        _ink(c)
        c.setFont(BOLD, fs)
        c.drawCentredString(cx, cy - fs * 0.36, str(clue))


# ------------------------------------------------------------ Pixel Pictures
def nonogram_cells(p):
    """Width and height of the drawing measured in grid cells."""
    k = 0.62
    n_left = max(len(r or (0,)) for r in p["rows"])
    n_top = max(len(cl or (0,)) for cl in p["cols"])
    return p["w"] + n_left * k, p["h"] + n_top * k


def draw_nonogram(c, p, x, y, size, solution=False, clues=True):
    """Draw inside the square with bottom-left corner (x, y)."""
    w, h = p["w"], p["h"]
    rows = [r or (0,) for r in p["rows"]]
    cols = [cl or (0,) for cl in p["cols"]]
    k = 0.62  # clue slot size relative to a cell
    n_left = max(len(r) for r in rows) if clues else 0
    n_top = max(len(cl) for cl in cols) if clues else 0
    cell = min(size / (w + n_left * k), size / (h + n_top * k))
    gx = x + (size - cell * (w + n_left * k)) / 2 + n_left * k * cell
    gy = y + size - (size - cell * (h + n_top * k)) / 2 - n_top * k * cell
    if solution:
        c.setFillColorRGB(*THEME["fill"])
        for r in range(h):
            for col in range(w):
                if p["solution"][r][col]:
                    c.rect(gx + col * cell, gy - (r + 1) * cell, cell, cell,
                           stroke=0, fill=1)
    _ink(c)
    thin, thick = max(0.3, cell * 0.02), max(0.9, cell * 0.07)
    for i in range(w + 1):
        c.setLineWidth(thick if i % 5 == 0 or i == w else thin)
        c.line(gx + i * cell, gy, gx + i * cell, gy - h * cell)
    for i in range(h + 1):
        c.setLineWidth(thick if i % 5 == 0 or i == h else thin)
        c.line(gx, gy - i * cell, gx + w * cell, gy - i * cell)
    if not clues:
        return
    fs = cell * 0.5
    c.setFont(FONT, fs)
    for r, clue in enumerate(rows):
        for j, v in enumerate(reversed(clue)):
            c.drawRightString(gx - (j * k + 0.2) * cell,
                              gy - (r + 0.5) * cell - fs * 0.36, str(v))
    for col, clue in enumerate(cols):
        for j, v in enumerate(reversed(clue)):
            c.drawCentredString(gx + (col + 0.5) * cell,
                                gy + (j + 0.25) * k * cell, str(v))


# --------------------------------------------------------------- Logic Gates
def draw_gate(c, kind, gx, gy, gw, gh, label=True):
    """Draw one gate symbol centred on (gx, gy)."""
    x0, x1 = gx - gw / 2, gx + gw / 2
    top, bot = gy + gh / 2, gy - gh / 2
    bubble = kind in ("NOT", "NAND", "NOR")
    rb = gh * 0.11
    bx1 = x1 - 2 * rb if bubble else x1  # right end of the body
    base = {"NAND": "AND", "NOR": "OR"}.get(kind, kind)
    _ink(c)
    _paper(c)
    c.setLineWidth(max(0.9, gh * 0.035))
    path = c.beginPath()
    label_x = (x0 + bx1) / 2
    if base == "AND":
        path.moveTo(x0, bot)
        path.lineTo(bx1 - gh / 2, bot)
        path.arcTo(bx1 - gh, bot, bx1, top, -90, 180)
        path.lineTo(x0, top)
        path.close()
    elif base in ("OR", "XOR"):
        xs = x0 + (gw * 0.12 if base == "XOR" else 0)
        bw = bx1 - xs
        path.moveTo(xs, bot)
        path.curveTo(xs + bw * 0.45, bot, xs + bw * 0.8, gy - gh * 0.3, bx1, gy)
        path.curveTo(xs + bw * 0.8, gy + gh * 0.3, xs + bw * 0.45, top, xs, top)
        path.curveTo(xs + bw * 0.22, gy + gh * 0.2,
                     xs + bw * 0.22, gy - gh * 0.2, xs, bot)
        path.close()
        label_x = xs + bw * 0.52
    else:  # NOT
        path.moveTo(x0, gy - gh * 0.36)
        path.lineTo(bx1, gy)
        path.lineTo(x0, gy + gh * 0.36)
        path.close()
        label_x = x0 + (bx1 - x0) * 0.36
    c.drawPath(path, stroke=1, fill=1)
    if base == "XOR":
        back = c.beginPath()
        back.moveTo(x0, bot)
        back.curveTo(x0 + gw * 0.19, gy - gh * 0.2,
                     x0 + gw * 0.19, gy + gh * 0.2, x0, top)
        c.drawPath(back, stroke=1, fill=0)
    if bubble:
        c.circle(bx1 + rb, gy, rb, stroke=1, fill=1)
    fs = gh * (0.17 if kind == "NOT" else 0.25)
    if label and fs >= 4.6:  # too small to read: the shape alone says it
        _ink(c)
        c.setFont(BOLD, fs)
        c.drawCentredString(label_x, gy - fs * 0.36, kind)


def draw_gates(c, p, x, y, w, h, row_h=62, labels=True, lamp_rgb=None):
    """Draw the circuit inside the box with bottom-left corner (x, y)."""
    root, n = p["root"], p["n"]
    pos = gates_mod.layout(root)
    max_level = pos[root][0]
    yu = min(h / n, row_h)
    sw, sh = min(58, w * 0.17), min(yu * 0.52, 22)
    lamp_col = max(30, w * 0.1)
    xu = (w - sw - lamp_col) / max_level  # width of one column of gates
    gw = min(xu * 0.62, yu * 0.95, 50)
    gh = gw * 0.8
    top = y + h - (h - n * yu) / 2

    def centre(node):
        level, row = pos[node]
        cy = top - (row + 0.5) * yu
        if level == 0:
            return x + sw / 2, cy
        return x + sw + (level - 0.5) * xu, cy

    def out_point(node):
        cx, cy = centre(node)
        return (cx + sw / 2, cy) if node[0] == "in" else (cx + gw / 2, cy)

    _ink(c)
    c.setLineWidth(1)
    # wires first, gates on top
    for node in pos:
        if node[0] == "in":
            continue
        gx, gy = centre(node)
        if node[0] == "NOT":
            pins = [(node[1], gy)]
        else:
            pins = [(node[1], gy + gh * 0.22), (node[2], gy - gh * 0.22)]
        px = gx - gw / 2
        mid = px - (xu - gw) * 0.3
        for child, py in pins:
            sx, sy = out_point(child)
            path = c.beginPath()
            path.moveTo(sx, sy)
            path.lineTo(mid, sy)
            path.lineTo(mid, py)
            path.lineTo(px + gw * 0.2, py)
            c.drawPath(path, stroke=1, fill=0)
    # lamp
    rx, ry = out_point(root)
    lx, lr = x + w - lamp_col / 2, min(gh * 0.42, lamp_col * 0.38)
    c.line(rx, ry, lx - lr, ry)
    if lamp_rgb:
        c.setFillColorRGB(*lamp_rgb)
    else:
        _paper(c)
    c.circle(lx, ry, lr, stroke=1, fill=1)
    d = lr * 0.707
    c.line(lx - d, ry - d, lx + d, ry + d)
    c.line(lx - d, ry + d, lx + d, ry - d)
    _ink(c)
    if labels:
        c.setFont(FONT, 7)
        c.drawCentredString(lx, ry - lr - 9, "LAMP")
    # gates and switches
    for node in pos:
        cx, cy = centre(node)
        if node[0] != "in":
            draw_gate(c, node[0], cx, cy, gw, gh, label=labels)
            continue
        _ink(c)
        _paper(c)
        c.setLineWidth(1)
        c.roundRect(cx - sw / 2, cy - sh / 2, sw, sh, 4, stroke=1, fill=1)
        _ink(c)
        fs = sh * 0.52
        c.setFont(BOLD, fs)
        if not labels:
            text = node[1]
        elif p["values"] is None:
            text = f"{node[1]} = __"
        else:
            text = f"{node[1]} = {p['values'][node[1]]}"
        c.drawCentredString(cx, cy - fs * 0.36, text)


def gates_answer(p):
    if p["mode"] == "evaluate":
        return "The lamp is ON." if p["solution"] else "The lamp is OFF."
    return ",  ".join(f"{k} = {v}" for k, v in p["solution"].items())


# --------------------------------------------------------------- Logic Grids
GRID_FS = 8          # label font size in the solving grid
GRID_NAME_BAND = 13  # space for the category names


def logicgrid_text(c, p, x, y_top, width, size=9.5):
    """Draw the intro and numbered clues. Returns the next baseline."""
    _ink(c)
    y = paragraph(c, p["intro"], x, y_top, width, size=size + 0.5, font=BOLD)
    y -= 4
    for i, clue in enumerate(p["clues"], 1):
        c.setFont(BOLD, size)
        c.drawString(x, y, f"{i}.")
        y = paragraph(c, clue, x + 16, y, width - 16, size=size)
        y -= 2.5
    return y


def logicgrid_text_height(p, width, size=9.5):
    total = paragraph_height(p["intro"], width, size + 0.5, BOLD) + 4
    for clue in p["clues"]:
        total += paragraph_height(clue, width - 16, size) + 2.5
    return total


def logicgrid_labels(p):
    """(width of the row labels, height of the rotated column labels)."""
    cats = p["cats"]
    wide = lambda cs: max(pdfmetrics.stringWidth(it, FONT, GRID_FS)
                          for cat in cs for it in cat["items"]) + 9
    return wide([cats[0], cats[2]]), wide([cats[1], cats[2]])


def logicgrid_cell(p, width, height, largest=24):
    """Biggest cell size that fits the grid into width x height."""
    label_w, label_h = logicgrid_labels(p)
    n = p["n"]
    return min(largest,
               (width - GRID_NAME_BAND - label_w) / (2 * n),
               (height - GRID_NAME_BAND - label_h) / (2 * n))


def draw_logicgrid_grid(c, p, x, y_top, width, cell):
    """Draw the solving grid, centred, hanging down from y_top."""
    n, cats, fs = p["n"], p["cats"], GRID_FS
    col_blocks, row_blocks = [cats[1], cats[2]], [cats[0], cats[2]]
    label_w, label_h = logicgrid_labels(p)
    gx = x + (width - (GRID_NAME_BAND + label_w + 2 * n * cell)) / 2 \
        + GRID_NAME_BAND + label_w
    gy = y_top - GRID_NAME_BAND - label_h  # top edge of the cells
    _ink(c)
    for b, cat in enumerate(col_blocks):
        c.setFont(BOLD, fs - 0.5)
        c.drawCentredString(gx + (b + 0.5) * n * cell, gy + label_h + 3,
                            cat["name"].upper())
        c.setFont(FONT, fs)
        for i, item in enumerate(cat["items"]):
            c.saveState()
            c.translate(gx + (b * n + i + 0.5) * cell + fs * 0.36, gy + 4)
            c.rotate(90)
            c.drawString(0, 0, item)
            c.restoreState()
    for b, cat in enumerate(row_blocks):
        c.saveState()
        c.translate(gx - label_w - 3, gy - (b + 0.5) * n * cell)
        c.rotate(90)
        c.setFont(BOLD, fs - 0.5)
        c.drawCentredString(0, 0, cat["name"].upper())
        c.restoreState()
        c.setFont(FONT, fs)
        for i, item in enumerate(cat["items"]):
            c.drawRightString(gx - 4,
                              gy - (b * n + i + 0.5) * cell - fs * 0.36, item)
    for b in range(2):
        n_cols = (2 - b) * n
        for i in range(n + 1):
            c.setLineWidth(1.3 if i in (0, n) else 0.4)
            yy = gy - (b * n + i) * cell
            c.line(gx, yy, gx + n_cols * cell, yy)
        for j in range(n_cols + 1):
            c.setLineWidth(1.3 if j % n == 0 else 0.4)
            xx = gx + j * cell
            c.line(xx, gy - b * n * cell, xx, gy - (b + 1) * n * cell)
    return gy - 2 * n * cell


def draw_logicgrid_motif(c, x, y, size):
    """Decorative mini solving grid with ticks and crosses (no text)."""
    n = 3
    cell = size / (2 * n)
    top = y + size
    _ink(c)
    for b in range(2):
        n_cols = (2 - b) * n
        for i in range(n + 1):
            c.setLineWidth(1.6 if i in (0, n) else 0.6)
            yy = top - (b * n + i) * cell
            c.line(x, yy, x + n_cols * cell, yy)
        for j in range(n_cols + 1):
            c.setLineWidth(1.6 if j % n == 0 else 0.6)
            xx = x + j * cell
            c.line(xx, top - b * n * cell, xx, top - (b + 1) * n * cell)
    ticks = {(0, 1), (1, 3), (2, 5), (3, 2), (1, 2)}
    crosses = {(0, 0), (0, 2), (1, 0), (2, 1), (0, 4), (2, 3), (4, 0), (5, 1)}
    c.setLineWidth(max(1.2, cell * 0.09))
    for r, col in crosses:
        cx, cy, d = x + (col + 0.5) * cell, top - (r + 0.5) * cell, cell * 0.2
        c.line(cx - d, cy - d, cx + d, cy + d)
        c.line(cx - d, cy + d, cx + d, cy - d)
    for r, col in ticks:
        cx, cy, d = x + (col + 0.5) * cell, top - (r + 0.5) * cell, cell * 0.24
        path = c.beginPath()
        path.moveTo(cx - d, cy)
        path.lineTo(cx - d * 0.25, cy - d * 0.8)
        path.lineTo(cx + d, cy + d * 0.8)
        c.drawPath(path, stroke=1, fill=0)


def logicgrid_answer(p):
    return ";  ".join(" – ".join(row) for row in p["solution"])
