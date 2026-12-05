"""Discover research reports under a root directory and extract listing metadata."""

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from report_viewer.issuers import Issuer, find_issuer


REPORT_FILENAME = "report.md"
# Bundles are stored as <market>/<security code>/<run id>/report.md under the root.
REPORT_GLOB = f"*/*/*/{REPORT_FILENAME}"


@dataclass(frozen=True)
class ReportEntry:
    """Listing metadata for one report.md file."""

    relative_path: str
    security: str
    run_id: str
    modified: datetime
    title: str
    summary: str
    status: str | None
    review_passed: bool | None
    issuer: Issuer | None


def _read_manifest(run_dir: Path) -> dict[str, object]:
    try:
        data = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    except OSError, ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _read_heading_and_summary(report: Path) -> tuple[str, str]:
    title = ""
    summary = ""
    with report.open(encoding="utf-8", errors="replace") as handle:
        for raw in handle:
            line = raw.strip()
            if not title and line.startswith("# "):
                title = line[2:].replace("\\", "").strip()
            elif title and line.startswith(">"):
                text = line.lstrip(">").strip().replace("**", "")
                if text:
                    summary = text
                    break
            elif title and line.startswith("#"):
                break
    return title, summary


def _entry(root: Path, report: Path) -> ReportEntry:
    run_dir = report.parent
    relative = report.relative_to(root)
    parts = relative.parts
    security = parts[-3] if len(parts) >= 3 else ""
    manifest = _read_manifest(run_dir)
    status = manifest.get("status")
    review_passed = manifest.get("review_passed")
    title, summary = _read_heading_and_summary(report)
    return ReportEntry(
        relative_path=relative.as_posix(),
        security=security,
        run_id=run_dir.name,
        modified=datetime.fromtimestamp(report.stat().st_mtime, tz=UTC),
        title=title or relative.as_posix(),
        summary=summary,
        status=status if isinstance(status, str) else None,
        review_passed=review_passed if isinstance(review_passed, bool) else None,
        issuer=find_issuer(run_dir, security) if security else None,
    )


def list_reports(root: Path) -> list[ReportEntry]:
    """Return all report.md entries under root, newest first."""
    resolved_root = root.resolve()
    entries = [_entry(resolved_root, path) for path in resolved_root.glob(REPORT_GLOB) if path.is_file()]
    return sorted(entries, key=lambda entry: entry.modified, reverse=True)


def resolve_report(root: Path, relative_path: str) -> Path | None:
    """Resolve a requested report path, rejecting anything outside root or not a listed bundle report."""
    resolved_root = root.resolve()
    candidate = (resolved_root / relative_path).resolve()
    if not candidate.is_relative_to(resolved_root) or not candidate.relative_to(resolved_root).full_match(REPORT_GLOB):
        return None
    return candidate if candidate.is_file() else None
