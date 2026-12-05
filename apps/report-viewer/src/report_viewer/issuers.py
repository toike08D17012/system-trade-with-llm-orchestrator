"""Look up issuer names from JPX listed-issue snapshots already stored in run bundles."""

import zipfile
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from xml.etree import ElementTree


_NS = {"x": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
_SNAPSHOT_FILENAME = "jpx.xlsx"
_CODE_COLUMN = "B"
_NAME_COLUMN = "C"
_SECTOR_COLUMN = "F"
_HEADER = {_CODE_COLUMN: "コード", _NAME_COLUMN: "銘柄名", _SECTOR_COLUMN: "33業種区分"}


@dataclass(frozen=True)
class Issuer:
    """Display identity for one listed issue."""

    name: str
    sector: str


def _column(reference: str) -> str:
    return reference.rstrip("0123456789")


def _parse_snapshot(path: Path) -> dict[str, Issuer]:
    """Parse a JPX listed-issue XLSX into code -> issuer; return {} for any other or malformed file."""
    try:
        with zipfile.ZipFile(path) as archive:
            shared_body = archive.read("xl/sharedStrings.xml")
            sheet_body = archive.read("xl/worksheets/sheet1.xml")
        if b"<!DOCTYPE" in shared_body or b"<!DOCTYPE" in sheet_body:
            return {}
        shared = ["".join(node.itertext()) for node in ElementTree.fromstring(shared_body).findall("x:si", _NS)]
        rows: list[dict[str, str]] = []
        for row in ElementTree.fromstring(sheet_body).findall(".//x:sheetData/x:row", _NS):
            values: dict[str, str] = {}
            for cell in row.findall("x:c", _NS):
                value = cell.findtext("x:v", default="", namespaces=_NS)
                if cell.attrib.get("t") == "s":
                    value = shared[int(value)]
                values[_column(cell.attrib.get("r", ""))] = value
            rows.append(values)
    except KeyError, ValueError, IndexError, OSError, ElementTree.ParseError, zipfile.BadZipFile:
        return {}
    if not rows or any(rows[0].get(column) != label for column, label in _HEADER.items()):
        return {}
    return {
        row[_CODE_COLUMN]: Issuer(name=row.get(_NAME_COLUMN, ""), sector=row.get(_SECTOR_COLUMN, ""))
        for row in rows[1:]
        if row.get(_CODE_COLUMN) and row.get(_NAME_COLUMN)
    }


@lru_cache(maxsize=256)
def _cached_snapshot(path: Path, mtime_ns: int) -> dict[str, Issuer]:
    return _parse_snapshot(path)


_found: dict[tuple[Path, str], Issuer] = {}


def find_issuer(run_dir: Path, code: str) -> Issuer | None:
    """Return the issuer for code from the newest JPX snapshot inside run_dir, if any.

    Hits are memoized per run because a bundle's snapshots do not change once acquired; misses are retried
    so an in-progress run picks up its snapshot later.
    """
    if (run_dir, code) in _found:
        return _found[(run_dir, code)]
    snapshots = sorted(run_dir.rglob(_SNAPSHOT_FILENAME), key=lambda path: path.stat().st_mtime_ns, reverse=True)
    for snapshot in snapshots:
        issuer = _cached_snapshot(snapshot, snapshot.stat().st_mtime_ns).get(code)
        if issuer is not None:
            _found[(run_dir, code)] = issuer
            return issuer
    return None
