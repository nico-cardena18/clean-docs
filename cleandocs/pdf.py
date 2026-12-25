"""Markdown to PDF, written by hand against the PDF format. Standard library only."""
from __future__ import annotations

import re
from datetime import datetime

from .markdown import BOLD, ITAL, MONO, REG, inline as _inline

# ---------------------------------------------------------------- geometry
PAGES = {"letter": (612.0, 792.0), "a4": (595.3, 841.9)}   # in points
PAGE_W, PAGE_H = PAGES["letter"]
MARGIN = 54.0                          # 0.75"
CONTENT_W = PAGE_W - 2 * MARGIN
TOP = PAGE_H - MARGIN
BOTTOM = MARGIN + 24.0                 # leave room for the footer

BODY, LEAD = 10.5, 15.0                # body size and line height
H_SIZE = {1: 19.0, 2: 13.5, 3: 11.5}
H_SPACE_ABOVE = {1: 0.0, 2: 17.0, 3: 13.0}
H_SPACE_BELOW = {1: 11.0, 2: 7.0, 3: 5.0}

# --------------------------------------------------------------- metrics
#: Helvetica advance widths, units per 1000, for ASCII 32..126. Base-14 fonts
#: are not embedded in the file, so the viewer supplies the glyphs and we must
#: agree with it about their widths or the wrapping is wrong.
_HELV = (
    278, 278, 355, 556, 556, 889, 667, 191, 333, 333, 389, 584, 278, 333, 278, 278,
    556, 556, 556, 556, 556, 556, 556, 556, 556, 556, 278, 278, 584, 584, 584, 556,
    1015, 667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833, 722, 778,
    667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 278, 278, 278, 469, 556,
    333, 556, 556, 500, 556, 556, 278, 556, 556, 222, 222, 500, 222, 833, 556, 556,
    556, 556, 333, 500, 278, 556, 500, 722, 500, 500, 500, 334, 260, 334, 584,
)
_HELV_B = (
    278, 333, 474, 556, 556, 889, 722, 238, 333, 333, 389, 584, 278, 333, 278, 278,
    556, 556, 556, 556, 556, 556, 556, 556, 556, 556, 333, 333, 584, 584, 584, 611,
    975, 722, 722, 722, 722, 667, 611, 778, 722, 278, 556, 722, 611, 833, 722, 778,
    667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 333, 278, 333, 584, 556,
    333, 556, 611, 556, 611, 556, 333, 611, 611, 278, 278, 556, 278, 889, 611, 611,
    611, 611, 389, 556, 333, 611, 556, 778, 556, 556, 500, 389, 280, 389, 584,
)
#: The few WinAnsi characters above 127 documents actually use.
_HIGH = {0x91: (222, 278), 0x92: (222, 278), 0x93: (333, 500), 0x94: (333, 500),
         0x96: (556, 556), 0x97: (1000, 1000), 0xA0: (278, 278), 0xB0: (400, 400),
         0xB1: (584, 584), 0xB7: (278, 278), 0xD7: (584, 584),
         0x95: (350, 350)}

#: Source characters with no WinAnsi code point. Dropping them would change
#: the meaning, so they become their plain spellings.
_TRANSLIT = {"≥": ">=", "≤": "<=", "≠": "!=", "→": "->",
             "≈": "~", "√": "sqrt", "…": "...", "✓": "+"}
#: Characters that map straight onto a WinAnsi byte.
_WINANSI = {"‘": 0x91, "’": 0x92, "“": 0x93, "”": 0x94,
            "–": 0x96, "—": 0x97, "°": 0xB0, "±": 0xB1,
            "·": 0xB7, "×": 0xD7, "•": 0x95}


#: Characters the built-in PDF fonts cannot draw, collected so the person is told.
LOST: dict[str, int] = {}


def _to_winansi(text: str) -> str:
    """Map the source text onto the encoding the PDF declares."""
    out = []
    for ch in text:
        if ch in _WINANSI:
            out.append(chr(_WINANSI[ch]))
        elif ord(ch) < 127:
            out.append(ch)
        elif ch in _TRANSLIT:
            out.append(_TRANSLIT[ch])
        elif ord(ch) < 256:
            out.append(ch)
        else:
            LOST[ch] = LOST.get(ch, 0) + 1
            out.append("?")
    return "".join(out)


def width(text: str, font: str, size: float) -> float:
    if font == MONO:
        return len(text) * 600 * size / 1000.0
    table = _HELV_B if font == BOLD else _HELV
    total = 0
    for ch in text:
        c = ord(ch)
        if 32 <= c <= 126:
            total += table[c - 32]
        elif c in _HIGH:
            total += _HIGH[c][1 if font == BOLD else 0]
        else:
            total += 556
    return total * size / 1000.0


def inline(text: str, base: str = REG):
    return [(font, _to_winansi(t)) for font, t in _inline(text, base)]


# ------------------------------------------------------------------ layout
def wrap(runs, avail: float, size: float):
    """Greedy word wrap across styled runs. Returns a list of lines of runs."""
    lines, cur, used = [], [], 0.0
    for font, text in runs:
        for word in re.split(r"(\s+)", text):
            if not word:
                continue
            w = width(word, font, size)
            while w > avail and not word.isspace():      # a long URL: break it, never run off the page
                if cur:
                    lines.append(cur)
                    cur, used = [], 0.0
                n = 1
                while n < len(word) and width(word[:n + 1], font, size) <= avail:
                    n += 1
                lines.append([(font, word[:n], width(word[:n], font, size))])
                word = word[n:]
                w = width(word, font, size)
            if not word:
                continue
            if word.isspace():
                if cur:
                    cur.append((font, word, w))
                    used += w
                continue
            if cur and used + w > avail:
                while cur and cur[-1][1].isspace():
                    used -= cur.pop()[2]
                lines.append(cur)
                cur, used = [], 0.0
            cur.append((font, word, w))
            used += w
    if cur:
        while cur and cur[-1][1].isspace():
            cur.pop()
        lines.append(cur)
    return lines or [[]]


class Canvas:
    """Accumulates drawing operators, breaking into pages as the cursor falls."""

    def __init__(self, footer: str = ""):
        self.pages, self.ops, self.y = [], [], TOP
        self.footer = _to_winansi(footer)

    def _flush(self):
        self.pages.append("\n".join(self.ops))
        self.ops = []

    def newpage(self):
        self._flush()
        self.y = TOP

    def space(self, amount: float):
        self.y -= amount

    def need(self, height: float):
        if self.y - height < BOTTOM:
            self.newpage()

    def text(self, x: float, y: float, runs, size: float, gray: float = 0.0):
        self.ops.append(f"BT {gray:.2f} g")
        cx = x
        for font, word, w in runs:
            self.ops.append(f"/{font} {size:.2f} Tf 1 0 0 1 {cx:.2f} {y:.2f} Tm ({esc(word)}) Tj")
            cx += w
        self.ops.append("ET 0 g")

    def line(self, x1, y1, x2, y2, w=0.5, gray=0.0):
        self.ops.append(f"{gray:.2f} G {w:.2f} w {x1:.2f} {y1:.2f} m {x2:.2f} {y2:.2f} l S 0 G")

    def rect(self, x, y, w, h, gray=0.93):
        self.ops.append(f"{gray:.2f} g {x:.2f} {y:.2f} {w:.2f} {h:.2f} re f 0 g")

    def finish(self):
        self._flush()
        return self.pages


def esc(text: str) -> str:
    out = []
    for ch in text:
        if ch in "()\\":
            out.append("\\" + ch)
        elif ord(ch) > 126:
            out.append("\\%03o" % ord(ch))
        else:
            out.append(ch)
    return "".join(out)


def paragraph(c: Canvas, runs, size=BODY, lead=LEAD, indent=0.0, gray=0.0, first=None):
    """Lay out wrapped, styled text. *first* prefixes the first line (list bullets)."""
    avail = CONTENT_W - indent
    for n, line in enumerate(wrap(runs, avail, size)):
        c.need(lead)
        x = MARGIN + indent
        if n == 0 and first:
            mark = _to_winansi(first)
            c.text(MARGIN + indent - width(mark + " ", REG, size), c.y - size,
                   [(REG, mark, 0.0)], size, gray)
        c.text(x, c.y - size, line, size, gray)
        c.y -= lead


def table(c: Canvas, rows):
    """Proportional columns, wrapped cells, a shaded header and hairline rules."""
    if not rows:
        return
    cols = max(len(r) for r in rows)
    rows = [r + [""] * (cols - len(r)) for r in rows]
    natural = [max(width(_to_winansi(re.sub(r"[*`]", "", r[j])), REG, BODY) for r in rows)
               for j in range(cols)]
    total = sum(natural) or 1.0
    pad = 6.0
    widths = [max(46.0, CONTENT_W * n / total) for n in natural]
    scale = (CONTENT_W - pad * 2 * cols) / (sum(widths) or 1.0)
    widths = [w * scale for w in widths]

    def draw(row, head):
        cells = [wrap(inline(cell, BOLD if head else REG), widths[j], BODY) for j, cell in enumerate(row)]
        height = max(len(lines) for lines in cells) * (LEAD - 1.5) + 6.0
        before = len(c.pages)
        c.need(height + 2)
        if not head and len(c.pages) > before:      # a new page repeats the header row
            draw(rows[0], True)
        if head:
            c.rect(MARGIN, c.y - height, CONTENT_W, height)
        x = MARGIN
        for j, lines in enumerate(cells):
            y = c.y - BODY - 3.0
            for line in lines:
                c.text(x + pad, y, line, BODY)
                y -= LEAD - 1.5
            x += widths[j] + pad * 2
        c.y -= height
        c.line(MARGIN, c.y, MARGIN + CONTENT_W, c.y, 0.4, 0.75)

    for r_i, row in enumerate(rows):
        draw(row, r_i == 0)
    c.y -= 4.0


def code(c: Canvas, lines):
    """Code keeps its spacing. Long lines wrap; nothing is cut off."""
    size, lead = 9.0, 12.5
    per = max(1, int((CONTENT_W - 16.0) // (600 * size / 1000.0)))
    for raw in lines or [""]:
        raw = _to_winansi(raw.expandtabs(4))
        for k in range(0, max(1, len(raw)), per):
            c.need(lead)
            c.rect(MARGIN, c.y - lead, CONTENT_W, lead, 0.95)
            c.text(MARGIN + 8.0, c.y - size, [(MONO, raw[k:k + per], 0.0)], size)
            c.y -= lead
    c.space(7.0)


def render(blocks, footer: str) -> Canvas:
    c = Canvas(footer)
    for b in blocks:
        kind = b[0]
        if kind == "h":
            _, level, text = b
            size = H_SIZE[level]
            c.space(H_SPACE_ABOVE[level])
            c.need(size + LEAD)
            paragraph(c, inline(text, BOLD), size, size + 4.0)
            if level <= 2:
                c.y -= 2.0
                c.line(MARGIN, c.y, MARGIN + CONTENT_W, c.y, 0.7 if level == 1 else 0.4,
                       0.2 if level == 1 else 0.7)
            c.space(H_SPACE_BELOW[level])
        elif kind == "p":
            paragraph(c, inline(b[1]))
            c.space(5.0)
        elif kind == "quote":
            c.space(5.0)
            top = c.y
            paragraph(c, inline(b[1], ITAL), BODY, LEAD, indent=14.0, gray=0.25)
            c.line(MARGIN + 3, c.y + 2, MARGIN + 3, top - 1, 1.6, 0.6)
            c.space(5.0)
        elif kind == "li":
            _, depth, bullet, text = b
            paragraph(c, inline(text), indent=16.0 + depth * 14.0, first=bullet)
            c.space(1.5)
        elif kind == "table":
            c.space(3.0)
            table(c, b[1])
        elif kind == "code":
            c.space(3.0)
            code(c, b[1])
        elif kind == "rule":
            c.space(6.0)
            c.need(8.0)
            c.line(MARGIN, c.y, MARGIN + CONTENT_W, c.y, 0.4, 0.8)
            c.space(10.0)
    return c


# ------------------------------------------------------------- PDF writing
def build_pdf(pages, footer: str, created: datetime, title: str) -> bytes:
    n = len(pages)
    objs, kids = {}, []
    font_ids = {REG: 5, BOLD: 6, ITAL: 7, MONO: 8}
    first_page = 9

    for i, content in enumerate(pages):
        pid, cid = first_page + i * 2, first_page + i * 2 + 1
        kids.append(pid)
        stamp = f"Page {i + 1} of {n}"
        foot = []
        if footer:
            foot.append(f"BT 0.45 g /{ITAL} 8.00 Tf 1 0 0 1 {MARGIN:.2f} {MARGIN - 6:.2f} Tm "
                        f"({esc(footer)}) Tj ET")
        foot.append(f"BT 0.45 g /{REG} 8.00 Tf 1 0 0 1 "
                    f"{PAGE_W - MARGIN - width(stamp, REG, 8.0):.2f} {MARGIN - 6:.2f} Tm "
                    f"({esc(stamp)}) Tj ET 0 g")
        stream = (content + "\n" + "\n".join(foot)).encode("latin-1", "replace")
        objs[cid] = b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream"
        objs[pid] = ("<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %.0f %.0f] "
                     "/Resources << /Font << %s >> >> /Contents %d 0 R >>" % (
                         PAGE_W, PAGE_H,
                         " ".join(f"/{k} {v} 0 R" for k, v in font_ids.items()), cid)
                     ).encode("latin-1")

    objs[1] = b"<< /Type /Catalog /Pages 2 0 R >>"
    objs[2] = ("<< /Type /Pages /Count %d /Kids [%s] >>" % (
        n, " ".join(f"{k} 0 R" for k in kids))).encode("latin-1")
    stamp = created.strftime("D:%Y%m%d%H%M%SZ")
    objs[3] = ("<< /Title (%s) /Producer (Clean Docs) /CreationDate (%s) "
               "/ModDate (%s) >>" % (esc(_to_winansi(title)), stamp, stamp)).encode("latin-1")
    objs[4] = b"<< >>"
    for name, oid in font_ids.items():
        base = {REG: "Helvetica", BOLD: "Helvetica-Bold",
                ITAL: "Helvetica-Oblique", MONO: "Courier"}[name]
        objs[oid] = ("<< /Type /Font /Subtype /Type1 /BaseFont /%s "
                     "/Encoding /WinAnsiEncoding >>" % base).encode("latin-1")

    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = {}
    for oid in sorted(objs):
        offsets[oid] = len(out)
        out += b"%d 0 obj\n" % oid + objs[oid] + b"\nendobj\n"
    top = max(objs) + 1
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % top
    for oid in range(1, top):
        out += b"%010d 00000 n \n" % offsets.get(oid, 0)
    out += (b"trailer\n<< /Size %d /Root 1 0 R /Info 3 0 R >>\nstartxref\n%d\n%%%%EOF\n"
            % (top, xref))
    return bytes(out)


def to_pdf(blocks, title: str = "", footer: str = "", created: datetime | None = None, page: str = "letter") -> bytes:
    """Blocks to PDF bytes. The same input and date always give the same bytes."""
    global PAGE_W, PAGE_H, CONTENT_W, TOP
    PAGE_W, PAGE_H = PAGES[page]
    CONTENT_W, TOP = PAGE_W - 2 * MARGIN, PAGE_H - MARGIN
    LOST.clear()
    return build_pdf(render(blocks, footer).finish(), _to_winansi(footer), created or datetime(2000, 1, 1), title)
