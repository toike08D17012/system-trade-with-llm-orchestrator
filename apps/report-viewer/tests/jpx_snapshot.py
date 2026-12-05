"""Shared test helpers for building JPX listed-issue snapshots."""

import zipfile
from pathlib import Path
from xml.sax.saxutils import escape


HEADER = ["日付", "コード", "銘柄名", "市場・商品区分", "33業種コード", "33業種区分"]


def write_jpx_snapshot(path: Path, rows: list[list[str]], header: list[str] = HEADER) -> Path:
    """Write a minimal XLSX with shared strings shaped like the JPX listed-issue file."""
    strings: list[str] = []
    sheet_rows = []
    for row_number, row in enumerate([header, *rows], start=1):
        cells = []
        for column, value in zip("ABCDEF", row, strict=False):
            strings.append(value)
            cells.append(f'<c r="{column}{row_number}" t="s"><v>{len(strings) - 1}</v></c>')
        sheet_rows.append(f'<row r="{row_number}">{"".join(cells)}</row>')
    namespace = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    shared = "".join(f"<si><t>{escape(value)}</t></si>" for value in strings)
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("xl/sharedStrings.xml", f'<sst xmlns="{namespace}">{shared}</sst>')
        archive.writestr(
            "xl/worksheets/sheet1.xml",
            f'<worksheet xmlns="{namespace}"><sheetData>{"".join(sheet_rows)}</sheetData></worksheet>',
        )
    return path
