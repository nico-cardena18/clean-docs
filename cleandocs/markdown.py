"""A small Markdown reader. It covers what documents use and passes the rest through as text,
because a document that quietly loses a sentence is worse than a plain one."""
from __future__ import annotations

import re

REG, BOLD, ITAL, MONO = "F1", "F2", "F3", "F4"
_INLINE = re.compile(r"(`[^`]+?`|\*\*.+?\*\*|(?<![\w*])\*[^*\s](?:[^*]*?[^*\s])?\*(?![\w*])|(?<!\w)_[^_\s](?:[^_]*?[^_\s])?_(?!\w))", re.S)
_LINK = re.compile(r"!?\[([^\]]*)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")


def links(text: str) -> str:
    """[text](url) becomes "text (url)", or just the url when the two say the same thing."""
    def one(m):
        label, url = m.group(1).strip(), m.group(2)
        bare = re.sub(r"^(https?://|mailto:)", "", url).rstrip("/")
        return bare if not label or label.rstrip("/") in (url, bare) else f"{label} ({bare})"
    return _LINK.sub(one, text)


def inline(text: str, base: str = REG):
    """Split a line into (font, text) runs. Code is read first, so `**` inside it stays as written."""
    runs = []
    for part in _INLINE.split(text):
        if not part:
            continue
        if part.startswith("`") and part.endswith("`") and len(part) > 2:
            runs.append((MONO, part[1:-1]))
        elif part.startswith("**") and part.endswith("**") and len(part) > 4:
            runs.append((BOLD, links(part[2:-2])))
        elif part[0] in "*_" and part[-1] == part[0] and len(part) > 2:
            runs.append((ITAL if base == REG else base, links(part[1:-1])))
        else:
            runs.append((base, links(part)))
    return runs or [(base, "")]


def parse(md: str):
    """Markdown to a flat list of blocks. Each block is a tuple that starts with its kind."""
    blocks, lines, i = [], md.splitlines(), 0
    while i < len(lines):
        line = lines[i].rstrip()
        if not line.strip():
            i += 1
            continue
        fence = re.match(r"^\s*(```+|~~~+)", line)
        if fence:
            body = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith(fence.group(1)):
                body.append(lines[i].rstrip())
                i += 1
            blocks.append(("code", body))
            i += 1
            continue
        if re.match(r"#{1,6}\s", line):
            level = len(line) - len(line.lstrip("#"))
            blocks.append(("h", min(level, 3), line.strip("#").strip()))
            i += 1
            continue
        if re.fullmatch(r"-{3,}|\*{3,}|_{3,}", line.strip()):
            blocks.append(("rule",))
            i += 1
            continue
        if line.lstrip().startswith("|") and i + 1 < len(lines) and \
                re.fullmatch(r"\|[\s:|-]+\|", lines[i + 1].strip()):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                cells = [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", lines[i].strip().strip("|"))]
                if not re.fullmatch(r"[\s:-]*", "".join(cells)):
                    rows.append(cells)
                i += 1
            blocks.append(("table", rows))
            continue
        m = re.match(r"^(\s*)([-*+]|\d+\.)\s+(.*)$", line)
        if m:
            indent, marker, rest = m.group(1), m.group(2), m.group(3)
            # A list item continues across wrapped source lines.
            while i + 1 < len(lines) and lines[i + 1].strip() and \
                    not re.match(r"^\s*([-*+]|\d+\.)\s+|^\s*[#|>]", lines[i + 1]) and \
                    lines[i + 1].startswith(" "):
                i += 1
                rest += " " + lines[i].strip()
            bullet = marker if marker[0].isdigit() else "•"
            blocks.append(("li", len(indent) // 2, bullet, rest))
            i += 1
            continue
        if line.lstrip().startswith(">"):
            quote = line.lstrip().lstrip(">").strip()
            while i + 1 < len(lines) and lines[i + 1].lstrip().startswith(">"):
                i += 1
                quote += " " + lines[i].lstrip().lstrip(">").strip()
            blocks.append(("quote", quote))
            i += 1
            continue
        para = line.strip()
        while i + 1 < len(lines) and lines[i + 1].strip() and \
                not re.match(r"^\s*(#{1,6}|[-*+>|]|\d+\.)\s|^\s*-{3,}|^\s*(```|~~~|\|)", lines[i + 1]):
            i += 1
            para += " " + lines[i].strip()
        blocks.append(("p", para))
        i += 1
    return blocks
