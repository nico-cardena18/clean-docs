"""python -m cleandocs notes.md            makes notes.pdf and notes.docx"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

from . import parse, pdf, to_docx, to_pdf


def main(argv=None) -> int:
    a = argparse.ArgumentParser(prog="cleandocs", description="Turn a Markdown file into a clean PDF and a .docx that Google Docs can edit.")
    a.add_argument("source", help="a .md or .txt file")
    a.add_argument("-o", "--out", help="output file ending in .pdf or .docx (default: both, next to the source)")
    a.add_argument("--footer", default="", help="text at the bottom left of every page")
    a.add_argument("--page", choices=sorted(pdf.PAGES), default="letter")
    a.add_argument("--force", action="store_true", help="replace files that already exist")
    x = a.parse_args(argv)
    src = Path(x.source)
    if not src.is_file():
        print(f"Can't find {src}", file=sys.stderr)
        return 2
    outs = [Path(x.out)] if x.out else [src.with_suffix(".pdf"), src.with_suffix(".docx")]
    if any(o.suffix.lower() not in (".pdf", ".docx") for o in outs):
        print("The output has to end in .pdf or .docx", file=sys.stderr)
        return 2
    taken = [o for o in outs if o.exists()]
    if taken and not x.force:
        print(f"{taken[0]} already exists. Add --force to replace it.", file=sys.stderr)
        return 2
    blocks = parse(src.read_text(encoding="utf-8-sig"))
    title = next((b[2] for b in blocks if b[0] == "h"), src.stem).replace("*", "").replace("`", "")
    made = datetime.fromtimestamp(src.stat().st_mtime, tz=timezone.utc)
    for o in outs:
        o.write_bytes((to_pdf if o.suffix.lower() == ".pdf" else to_docx)(blocks, title=title, footer=x.footer, created=made, page=x.page))
        print(o)
        if o.suffix.lower() == ".pdf" and pdf.LOST:
            print(f"  The PDF font can't draw {' '.join(pdf.LOST)} so {sum(pdf.LOST.values())} became '?'. The .docx keeps them.", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
