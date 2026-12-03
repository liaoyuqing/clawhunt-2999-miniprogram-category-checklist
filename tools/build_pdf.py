#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_pdf.py -- render checklist.md into checklist.pdf (reproducible build).

Uses reportlab with the bundled CID font STSong-Light so Chinese renders
without any external font file. Tables, headings, lists and blockquotes in
the Markdown are converted to flowables.
"""
import re
import sys
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, ListFlowable,
    ListItem, HRFlowable,
)

ROOT = Path(__file__).resolve().parent.parent
MD = ROOT / "checklist.md"
PDF = ROOT / "checklist.pdf"
FONT = "STSong-Light"
pdfmetrics.registerFont(UnicodeCIDFont(FONT))

styles = getSampleStyleSheet()
BASE = ParagraphStyle("cbase", parent=styles["Normal"], fontName=FONT,
                      fontSize=10, leading=15, spaceAfter=4)
H1 = ParagraphStyle("ch1", parent=BASE, fontSize=20, leading=26,
                    spaceBefore=6, spaceAfter=10, textColor=colors.HexColor("#1a2b4a"))
H2 = ParagraphStyle("ch2", parent=BASE, fontSize=15, leading=20,
                    spaceBefore=12, spaceAfter=6, textColor=colors.HexColor("#22406e"))
H3 = ParagraphStyle("ch3", parent=BASE, fontSize=12, leading=17,
                    spaceBefore=8, spaceAfter=4, textColor=colors.HexColor("#33578c"))
QUOTE = ParagraphStyle("cquote", parent=BASE, fontSize=9, leading=14,
                       textColor=colors.HexColor("#555555"), leftIndent=10)
CELL = ParagraphStyle("ccell", parent=BASE, fontSize=8.5, leading=12, spaceAfter=0)
CELLH = ParagraphStyle("ccellh", parent=BASE, fontSize=9, leading=12,
                       spaceAfter=0, textColor=colors.white)


def inline(text):
    text = (text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"`(.+?)`", r"<font color=\"#a03000\">\1</font>", text)
    return text


def parse_table(lines, i):
    rows = []
    while i < len(lines) and lines[i].strip().startswith("|"):
        rows.append(lines[i].strip())
        i += 1
    data = []
    header = None
    for r in rows:
        cells = [c.strip() for c in r.strip("|").split("|")]
        if header is None:
            header = cells
            data.append([Paragraph(inline(c), CELLH) for c in cells])
            continue
        if all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
            continue
        data.append([Paragraph(inline(c), CELL) for c in cells])
    ncol = max(len(x) for x in data)
    for x in data:
        while len(x) < ncol:
            x.append(Paragraph("", CELL))
    tbl = Table(data, repeatRows=1, hAlign="LEFT")
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#22406e")),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#9aa7bd")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#eef2f8")]),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    return tbl, i


def build():
    text = MD.read_text(encoding="utf-8")
    # strip HTML comment markers used by the checker
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    lines = text.splitlines()
    flow = []
    i = 0
    while i < len(lines):
        line = lines[i]
        s = line.rstrip()
        if not s.strip():
            i += 1
            continue
        if s.strip().startswith("|"):
            tbl, i = parse_table(lines, i)
            flow.append(Spacer(1, 4))
            flow.append(tbl)
            flow.append(Spacer(1, 8))
            continue
        if s.startswith("### "):
            flow.append(Paragraph(inline(s[4:]), H3))
        elif s.startswith("## "):
            flow.append(Paragraph(inline(s[3:]), H2))
        elif s.startswith("# "):
            flow.append(Paragraph(inline(s[2:]), H1))
        elif s.startswith("> "):
            flow.append(Paragraph(inline(s[2:]), QUOTE))
        elif re.match(r"^\d+[.、)]\s+", s.strip()):
            items = []
            while i < len(lines) and re.match(r"^\d+[.、)]\s+", lines[i].strip()):
                items.append(ListItem(Paragraph(inline(re.sub(r"^\d+[.、)]\s+", "", lines[i].strip())), BASE)))
                i += 1
            flow.append(ListFlowable(items, bulletType="1", leftIndent=16))
            continue
        elif re.match(r"^[-*+]\s+", s.strip()):
            items = []
            while i < len(lines) and re.match(r"^[-*+]\s+", lines[i].strip()):
                items.append(ListItem(Paragraph(inline(re.sub(r"^[-*+]\s+", "", lines[i].strip())), BASE)))
                i += 1
            flow.append(ListFlowable(items, bulletType="bullet", start="circle", leftIndent=16))
            continue
        elif s.strip() == "---":
            flow.append(HRFlowable(width="100%", color=colors.HexColor("#ccd4e2")))
        else:
            flow.append(Paragraph(inline(s.strip()), BASE))
        i += 1

    doc = SimpleDocTemplate(
        str(PDF), pagesize=A4,
        leftMargin=18 * mm, rightMargin=18 * mm,
        topMargin=18 * mm, bottomMargin=16 * mm,
        title="会员小程序服务类目与资质核对清单",
        author="S4-REV-003-2999",
    )

    def footer(canvas, doc_):
        canvas.saveState()
        canvas.setFont(FONT, 8)
        canvas.setFillColor(colors.HexColor("#777777"))
        canvas.drawString(18 * mm, 10 * mm, "S4-REV-003-2999  会员小程序服务类目与资质核对清单")
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, "第 %d 页" % doc_.page)
        canvas.restoreState()

    doc.build(flow, onFirstPage=footer, onLaterPages=footer)
    print("built:", PDF, PDF.stat().st_size, "bytes")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    build()
