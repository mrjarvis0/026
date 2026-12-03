"""A small .xlsx writer on the standard library (this machine has no openpyxl and no Excel).

`write(path, {"Sheet": [[header...], [row...]]})`: bold frozen header row, filter, column widths.
Timestamps are written as text `YYYY-MM-DD HH:MM`; numbers as numbers; None as an empty cell.
`Formula("COUNTIF(...)", cached)` writes a live formula with the value it had when written.
"""
from __future__ import annotations

import math
import zipfile
from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape

NS = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
HEAD = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'


class Formula:
    def __init__(self, text: str, cached):
        self.text, self.cached = text.lstrip("="), cached

    def __str__(self) -> str:  # for column widths
        return str(self.cached)


def column(i: int) -> str:
    name = ""
    while True:
        i, r = divmod(i, 26)
        name = chr(65 + r) + name
        if i == 0:
            return name
        i -= 1


def _cell(ref: str, value, style: int) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return ""
    if isinstance(value, Formula):
        return f'<c r="{ref}" s="{style}"><f>{escape(value.text)}</f><v>{value.cached}</v></c>'
    if isinstance(value, datetime):
        value = value.strftime("%Y-%m-%d %H:%M")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return f'<c r="{ref}" s="{style}"><v>{value}</v></c>'
    text = "".join(ch for ch in str(value) if ch in "\t\n" or ord(ch) >= 32)
    return f'<c r="{ref}" s="{style}" t="inlineStr"><is><t xml:space="preserve">{escape(text)}</t></is></c>'


def _sheet(rows: list[list]) -> str:
    ncol = max(len(r) for r in rows)
    widths = [min(70, max(9, *(len(str(r[i])) + 2 for r in rows[:400] if i < len(r) and r[i] is not None), 9))
              for i in range(ncol)]
    cols = "".join(f'<col min="{i + 1}" max="{i + 1}" width="{w}" customWidth="1"/>' for i, w in enumerate(widths))
    data = "".join(
        f'<row r="{n + 1}">' + "".join(_cell(f"{column(i)}{n + 1}", v, 1 if n == 0 else 2) for i, v in enumerate(row))
        + "</row>" for n, row in enumerate(rows))
    return (f'{HEAD}<worksheet {NS}><sheetViews><sheetView workbookViewId="0">'
            '<pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>'
            f'<cols>{cols}</cols><sheetData>{data}</sheetData>'
            f'<autoFilter ref="A1:{column(ncol - 1)}{len(rows)}"/></worksheet>')


STYLES = (f'{HEAD}<styleSheet {NS}><fonts count="2"><font><sz val="10"/><name val="Arial"/></font>'
          '<font><b/><sz val="10"/><color rgb="FFFFFFFF"/><name val="Arial"/></font></fonts>'
          '<fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>'
          '<fill><patternFill patternType="solid"><fgColor rgb="FF1F4E78"/></patternFill></fill></fills>'
          '<borders count="1"><border/></borders><cellStyleXfs count="1"><xf/></cellStyleXfs>'
          '<cellXfs count="3"><xf/><xf fontId="1" fillId="2" applyFont="1" applyFill="1"/>'
          '<xf fontId="0" applyAlignment="1"><alignment vertical="top" wrapText="1"/></xf></cellXfs></styleSheet>')


def write(path: Path, sheets: dict[str, list[list]]) -> None:
    names = list(sheets)
    types = "".join(
        f'<Override PartName="/xl/worksheets/sheet{i + 1}.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        for i in range(len(names)))
    parts = {
        "[Content_Types].xml": f'{HEAD}<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
            f'{types}</Types>',
        "_rels/.rels": f'{HEAD}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            f'<Relationship Id="rId1" Type="{REL}/officeDocument" Target="xl/workbook.xml"/></Relationships>',
        "xl/workbook.xml": f'{HEAD}<workbook {NS} xmlns:r="{REL}"><sheets>' + "".join(
            f'<sheet name="{escape(n[:31])}" sheetId="{i + 1}" r:id="rId{i + 1}"/>' for i, n in enumerate(names))
            + "</sheets></workbook>",
        "xl/_rels/workbook.xml.rels": f'{HEAD}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            + "".join(f'<Relationship Id="rId{i + 1}" Type="{REL}/worksheet" Target="worksheets/sheet{i + 1}.xml"/>'
                      for i in range(len(names)))
            + f'<Relationship Id="rId{len(names) + 1}" Type="{REL}/styles" Target="styles.xml"/></Relationships>',
        "xl/styles.xml": STYLES,
    }
    parts.update({f"xl/worksheets/sheet{i + 1}.xml": _sheet(sheets[n]) for i, n in enumerate(names)})
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name, body in parts.items():
            z.writestr(name, body)
