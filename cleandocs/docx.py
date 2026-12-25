"""Markdown to .docx with real headings, lists and tables, so Google Docs and Word can edit it.
Standard library only."""
from __future__ import annotations

import io
import zipfile
from datetime import datetime
from xml.sax.saxutils import escape

from .markdown import BOLD, ITAL, MONO, REG, inline

W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
PAGES = {"letter": (12240, 15840), "a4": (11906, 16838)}      # in twentieths of a point


def _clean(t: str) -> str:
    return escape("".join(ch for ch in t if ch in "\t\n" or ord(ch) >= 32))


def _runs(text: str, base: str = REG) -> str:
    out = []
    for font, t in inline(text, base):
        props = {BOLD: "<w:b/>", ITAL: "<w:i/>", MONO: '<w:rFonts w:ascii="Courier New" w:hAnsi="Courier New" w:cs="Courier New"/>'}.get(font, "")
        style = f"<w:rPr>{props}</w:rPr>" if props else ""
        out.append(f'<w:r>{style}<w:t xml:space="preserve">{_clean(t)}</w:t></w:r>')
    return "".join(out)


def _p(inner: str, style: str = "", extra: str = "") -> str:
    props = (f'<w:pStyle w:val="{style}"/>' if style else "") + extra
    head = f"<w:pPr>{props}</w:pPr>" if props else ""
    return f"<w:p>{head}{inner}</w:p>"


def _table(rows, width: int) -> str:
    cols = max(len(r) for r in rows)
    rows = [r + [""] * (cols - len(r)) for r in rows]
    size = [max(6, min(60, max(len(r[j]) for r in rows))) for j in range(cols)]
    wide = [int(width * n / sum(size)) for n in size]
    edge = "".join(f'<w:{e} w:val="single" w:sz="4" w:space="0" w:color="BFBFBF"/>' for e in ("top", "left", "bottom", "right", "insideH", "insideV"))
    out = [f'<w:tbl><w:tblPr><w:tblW w:w="{width}" w:type="dxa"/><w:tblBorders>{edge}</w:tblBorders><w:tblLayout w:type="fixed"/>'
           '<w:tblCellMar><w:top w:w="60" w:type="dxa"/><w:left w:w="100" w:type="dxa"/><w:bottom w:w="60" w:type="dxa"/><w:right w:w="100" w:type="dxa"/></w:tblCellMar></w:tblPr><w:tblGrid>'
           + "".join(f'<w:gridCol w:w="{w}"/>' for w in wide) + "</w:tblGrid>"]
    for i, row in enumerate(rows):
        head = i == 0
        out.append("<w:tr><w:trPr><w:cantSplit/>" + ("<w:tblHeader/>" if head else "") + "</w:trPr>")
        for w, cell in zip(wide, row):
            shade = '<w:shd w:val="clear" w:color="auto" w:fill="EDEDED"/>' if head else ""
            out.append(f'<w:tc><w:tcPr><w:tcW w:w="{w}" w:type="dxa"/>{shade}</w:tcPr>' + _p(_runs(cell, BOLD if head else REG), extra='<w:spacing w:after="0"/>') + "</w:tc>")
        out.append("</w:tr>")
    return "".join(out) + "</w:tbl>" + _p("", extra='<w:spacing w:after="60"/>')


def _style(sid, name, ppr="", rpr="", based="Normal", kind="paragraph", default=False):
    first = ' w:default="1"' if default else ""
    return (f'<w:style w:type="{kind}"{first} w:styleId="{sid}"><w:name w:val="{name}"/>'
            + (f'<w:basedOn w:val="{based}"/>' if based else "") + '<w:qFormat/>' + (f"<w:pPr>{ppr}</w:pPr>" if ppr else "") + (f"<w:rPr>{rpr}</w:rPr>" if rpr else "") + "</w:style>")


def _styles(font: str) -> str:
    f = f'<w:rFonts w:ascii="{font}" w:hAnsi="{font}" w:cs="{font}" w:eastAsia="{font}"/>'
    keep = "<w:keepNext/><w:keepLines/>"
    return (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:styles {W}><w:docDefaults><w:rPrDefault><w:rPr>{f}<w:sz w:val="22"/></w:rPr></w:rPrDefault></w:docDefaults>'
            + _style("Normal", "Normal", '<w:spacing w:after="120" w:line="276" w:lineRule="auto"/>', based="", default=True)
            + _style("Heading1", "heading 1", keep + '<w:spacing w:before="0" w:after="160"/><w:outlineLvl w:val="0"/>', '<w:b/><w:sz w:val="38"/>')
            + _style("Heading2", "heading 2", keep + '<w:spacing w:before="320" w:after="100"/><w:outlineLvl w:val="1"/>', '<w:b/><w:sz w:val="28"/>')
            + _style("Heading3", "heading 3", keep + '<w:spacing w:before="240" w:after="80"/><w:outlineLvl w:val="2"/>', '<w:b/><w:sz w:val="24"/>')
            + _style("ListParagraph", "List Paragraph", '<w:spacing w:after="60"/>')
            + _style("Quote", "Quote", '<w:pBdr><w:left w:val="single" w:sz="12" w:space="10" w:color="999999"/></w:pBdr><w:ind w:left="280"/>', '<w:i/><w:color w:val="404040"/>')
            + _style("Code", "Code", '<w:shd w:val="clear" w:color="auto" w:fill="F2F2F2"/><w:spacing w:after="0" w:line="240" w:lineRule="auto"/>', '<w:rFonts w:ascii="Courier New" w:hAnsi="Courier New" w:cs="Courier New"/><w:sz w:val="18"/>')
            + "</w:styles>")


def _numbering(lists: int) -> str:
    def level(i, bullet):
        pos = f'<w:pPr><w:ind w:left="{360 + 360 * i}" w:hanging="360"/></w:pPr>'
        fmt, mark = ("bullet", "•") if bullet else ("decimal", f"%{i + 1}.")
        return (f'<w:lvl w:ilvl="{i}"><w:start w:val="1"/><w:numFmt w:val="{fmt}"/>'
                f'<w:lvlText w:val="{mark}"/><w:lvlJc w:val="left"/>{pos}</w:lvl>')
    body = "".join(f'<w:abstractNum w:abstractNumId="{a}"><w:multiLevelType w:val="hybridMultilevel"/>' + "".join(level(i, a == 0) for i in range(9)) + "</w:abstractNum>" for a in (0, 1))
    nums = '<w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num>' + "".join(
        f'<w:num w:numId="{n}"><w:abstractNumId w:val="1"/>' + "".join(f'<w:lvlOverride w:ilvl="{i}"><w:startOverride w:val="1"/></w:lvlOverride>' for i in range(9)) + "</w:num>" for n in range(2, 2 + lists))
    return f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:numbering {W}>{body}{nums}</w:numbering>'


def to_docx(blocks, title: str = "", footer: str = "", created: datetime | None = None, page: str = "letter", font: str = "Arial") -> bytes:
    """Blocks to .docx bytes. The same input and date always give the same bytes."""
    pw, ph = PAGES[page]
    margin, body, lists, open_list = 1080, [], 0, False
    for b in blocks:
        kind = b[0]
        numbered = kind == "li" and b[2][0].isdigit()
        if numbered and not open_list:
            lists += 1                       # each new numbered list starts again at 1
        if kind != "li" or (numbered and not open_list):
            open_list = False
        if numbered:
            open_list = True
        if kind == "h":
            body.append(_p(_runs(b[2], REG), f"Heading{b[1]}"))
        elif kind == "p":
            body.append(_p(_runs(b[1])))
        elif kind == "quote":
            body.append(_p(_runs(b[1]), "Quote"))
        elif kind == "li":
            num = 1 + lists if numbered else 1
            body.append(_p(_runs(b[3]), "ListParagraph", f'<w:numPr><w:ilvl w:val="{min(b[1], 8)}"/><w:numId w:val="{num}"/></w:numPr>'))
        elif kind == "code":
            body += [_p(f'<w:r><w:t xml:space="preserve">{_clean(line.expandtabs(4))}</w:t></w:r>', "Code") for line in b[1] or [""]] + [_p("", extra='<w:spacing w:after="60"/>')]
        elif kind == "table" and b[1]:
            body.append(_table(b[1], pw - 2 * margin))
        elif kind == "rule":
            body.append(_p("", extra='<w:pBdr><w:bottom w:val="single" w:sz="6" w:space="1" w:color="BFBFBF"/></w:pBdr>'))
    field = lambda code: f'<w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText xml:space="preserve"> {code} </w:instrText></w:r><w:r><w:fldChar w:fldCharType="separate"/></w:r><w:r><w:t>1</w:t></w:r><w:r><w:fldChar w:fldCharType="end"/></w:r>'
    say = lambda t: f'<w:r><w:t xml:space="preserve">{_clean(t)}</w:t></w:r>'
    foot = f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:ftr {W}><w:p><w:pPr><w:tabs><w:tab w:val="right" w:pos="{pw - 2 * margin}"/></w:tabs></w:pPr>{say(footer)}<w:r><w:tab/></w:r>{say("Page ")}{field("PAGE")}{say(" of ")}{field("NUMPAGES")}</w:p></w:ftr>'
    rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    doc = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document {W} xmlns:r="{rel}"><w:body>' + "".join(body)
           + f'<w:sectPr><w:footerReference w:type="default" r:id="rId3"/><w:pgSz w:w="{pw}" w:h="{ph}"/><w:pgMar w:top="{margin}" w:right="{margin}" w:bottom="{margin}" w:left="{margin}" w:header="720" w:footer="560" w:gutter="0"/></w:sectPr></w:body></w:document>')
    when = (created or datetime(2000, 1, 1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    ct = "application/vnd.openxmlformats-officedocument.wordprocessingml"
    files = {
        "[Content_Types].xml": f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="{ct}.document.main+xml"/><Override PartName="/word/styles.xml" ContentType="{ct}.styles+xml"/><Override PartName="/word/numbering.xml" ContentType="{ct}.numbering+xml"/><Override PartName="/word/footer1.xml" ContentType="{ct}.footer+xml"/><Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/></Types>',
        "_rels/.rels": f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="{rel}/officeDocument" Target="word/document.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/></Relationships>',
        "docProps/core.xml": f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"><dc:title>{_clean(title)}</dc:title><dcterms:created xsi:type="dcterms:W3CDTF">{when}</dcterms:created></cp:coreProperties>',
        "word/document.xml": doc, "word/styles.xml": _styles(font), "word/numbering.xml": _numbering(lists), "word/footer1.xml": foot,
        "word/_rels/document.xml.rels": f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="{rel}/styles" Target="styles.xml"/><Relationship Id="rId2" Type="{rel}/numbering" Target="numbering.xml"/><Relationship Id="rId3" Type="{rel}/footer" Target="footer1.xml"/></Relationships>',
    }
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in files.items():
            z.writestr(zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0)), data.encode("utf-8"), zipfile.ZIP_DEFLATED)
    return buf.getvalue()
