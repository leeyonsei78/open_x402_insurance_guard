"""Build Word (.docx) copies of the JISA manuscript and highlights.

The Markdown files stay the source of truth; the .docx files are generated
from them and must not be edited by hand.

Usage (from the repository root):

    python paper/jisa/build_docx.py

Inputs:  paper/jisa/manuscript_en.md, paper/jisa/highlights.md,
         paper/jisa/fig1_architecture.svg
Outputs: paper/jisa/manuscript_en.docx, paper/jisa/highlights.docx,
         paper/jisa/fig1_architecture.png (300 dpi raster of Figure 1)

Requirements: pandoc (tested with 3.1.3), python-docx, and, only when Figure
1 must be re-rendered, LibreOffice (`soffice`, for the SVG-to-PDF step) and
poppler `pdftoppm` (PDF to 300 dpi PNG). If `soffice`/`pdftoppm` are absent
and the committed `fig1_architecture.png` already exists, the raster step is
skipped with a warning and the existing PNG is used.

What the script does, and nothing more:
1. Renders Figure 1 from the committed SVG to a 300 dpi PNG, because older
   Word versions do not display embedded SVG.
2. Runs pandoc on the Markdown text, pointing the figure to the PNG. The
   Markdown file itself is not modified. Implicit figure captions are
   disabled, because the manuscript already has its own "Figure 1." caption
   paragraph below the image.
3. Formats the Word file for review: Times New Roman 12 pt body, black
   headings, A4 page with 2.5 cm margins, continuous line numbers, and
   tables with thin borders and 9 pt text so that wide tables fit the page.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

HERE = Path(__file__).resolve().parent
MANUSCRIPT_MD = HERE / "manuscript_en.md"
HIGHLIGHTS_MD = HERE / "highlights.md"
FIG_SVG = HERE / "fig1_architecture.svg"
FIG_PNG = HERE / "fig1_architecture.png"
MANUSCRIPT_DOCX = HERE / "manuscript_en.docx"
HIGHLIGHTS_DOCX = HERE / "highlights.docx"

FONT = "Times New Roman"
BODY_PT = 12
TABLE_PT = 9
HEADING_PT = {"Title": 16, "Heading 1": 14, "Heading 2": 12, "Heading 3": 12}
PANDOC_FROM = "markdown-implicit_figures"
# Fixed timestamp so that pandoc writes the same document metadata each run.
SOURCE_DATE_EPOCH = "1797465600"  # 2026-12-17T00:00:00Z


def run(cmd: list[str], **kwargs) -> None:
    subprocess.run(cmd, check=True, **kwargs)


def render_figure() -> None:
    """SVG -> PDF (LibreOffice) -> 300 dpi PNG (pdftoppm)."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp_svg = Path(tmp) / FIG_SVG.name
        shutil.copy(FIG_SVG, tmp_svg)
        run(
            ["soffice", "--headless", "--convert-to", "pdf", "--outdir", tmp, str(tmp_svg)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        pdf = tmp_svg.with_suffix(".pdf")
        if not pdf.exists():
            sys.exit("LibreOffice did not produce a PDF for Figure 1")
        run(["pdftoppm", "-r", "300", "-png", "-singlefile", str(pdf), str(Path(tmp) / "fig")])
        shutil.copy(Path(tmp) / "fig.png", FIG_PNG)


def pandoc(markdown_text: str, out: Path) -> None:
    env = dict(os.environ, SOURCE_DATE_EPOCH=SOURCE_DATE_EPOCH)
    run(
        ["pandoc", "-f", PANDOC_FROM, "-t", "docx", "--resource-path", str(HERE), "-o", str(out)],
        input=markdown_text.encode("utf-8"),
        env=env,
    )


def set_style_font(style, size_pt: int | None = None, bold: bool | None = None) -> None:
    font = style.font
    font.name = FONT
    font.color.rgb = RGBColor(0, 0, 0)
    if size_pt is not None:
        font.size = Pt(size_pt)
    if bold is not None:
        font.bold = bold
    rpr = style.element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rfonts.set(qn(attr), FONT)
    for attr in ("w:asciiTheme", "w:hAnsiTheme", "w:cstheme", "w:eastAsiaTheme"):
        rfonts.attrib.pop(qn(attr), None)


def add_line_numbers(section) -> None:
    sect_pr = section._sectPr
    for old in sect_pr.findall(qn("w:lnNumType")):
        sect_pr.remove(old)
    ln = OxmlElement("w:lnNumType")
    ln.set(qn("w:countBy"), "1")
    ln.set(qn("w:restart"), "continuous")
    ln.set(qn("w:distance"), "283")  # about 0.5 cm from the text
    # lnNumType must come before pgNumType/cols/docGrid etc.; insert after pgMar.
    pg_mar = sect_pr.find(qn("w:pgMar"))
    if pg_mar is not None:
        pg_mar.addnext(ln)
    else:
        sect_pr.append(ln)


def set_table_borders(table) -> None:
    """Horizontal rules only: JISA asks authors to avoid vertical rules."""
    tbl_pr = table._tbl.tblPr
    for old in tbl_pr.findall(qn("w:tblBorders")):
        tbl_pr.remove(old)
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "bottom", "insideH"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), "4")
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), "000000")
        borders.append(el)
    tbl_pr.append(borders)


def format_document(path: Path, line_numbers: bool) -> None:
    doc = Document(str(path))
    for style in doc.styles:
        if style.type != 1:  # paragraph and character styles only
            continue
        name = style.name
        if name in HEADING_PT:
            set_style_font(style, HEADING_PT[name], bold=True)
        elif name in ("Verbatim Char", "Source Code"):
            continue  # keep the monospace font for code
        else:
            set_style_font(style, BODY_PT)
    for name in ("Normal", "Body Text", "First Paragraph", "Compact"):
        if name in [s.name for s in doc.styles]:
            set_style_font(doc.styles[name], BODY_PT)
    if "Title" in [s.name for s in doc.styles]:
        doc.styles["Title"].paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER

    for section in doc.sections:
        section.page_width = Cm(21.0)
        section.page_height = Cm(29.7)
        for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
            setattr(section, side, Cm(2.5))
        if line_numbers:
            add_line_numbers(section)

    for table in doc.tables:
        set_table_borders(table)
        for row in table.rows:
            for cell in row.cells:
                for par in cell.paragraphs:
                    for r in par.runs:
                        r.font.size = Pt(TABLE_PT)

    # Fit the figure to the text width (16 cm on A4 with 2.5 cm margins).
    for shape in doc.inline_shapes:
        ratio = shape.height / shape.width
        shape.width = Cm(16.0)
        shape.height = int(Cm(16.0) * ratio)

    doc.save(str(path))


def main() -> None:
    for tool in ("pandoc",):
        if shutil.which(tool) is None:
            sys.exit(f"missing required tool: {tool}")

    if shutil.which("soffice") and shutil.which("pdftoppm"):
        render_figure()
    elif FIG_PNG.exists():
        print(
            "warning: soffice/pdftoppm not found; keeping the existing "
            f"{FIG_PNG.name} instead of re-rendering Figure 1",
            file=sys.stderr,
        )
    else:
        sys.exit("missing tool to render Figure 1 and no existing PNG: "
                 "install soffice and pdftoppm")

    text = MANUSCRIPT_MD.read_text(encoding="utf-8")
    svg_ref = f"({FIG_SVG.name})"
    if text.count(svg_ref) != 1:
        sys.exit(f"expected exactly one reference to {FIG_SVG.name} in the manuscript")
    text = text.replace(svg_ref, f"({FIG_PNG.name})")
    pandoc(text, MANUSCRIPT_DOCX)
    format_document(MANUSCRIPT_DOCX, line_numbers=True)

    pandoc(HIGHLIGHTS_MD.read_text(encoding="utf-8"), HIGHLIGHTS_DOCX)
    format_document(HIGHLIGHTS_DOCX, line_numbers=False)

    for out in (FIG_PNG, MANUSCRIPT_DOCX, HIGHLIGHTS_DOCX):
        print(f"wrote {out.relative_to(HERE.parents[1])}")


if __name__ == "__main__":
    main()
