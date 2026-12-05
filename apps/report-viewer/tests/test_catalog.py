"""Tests for report discovery and path resolution."""

import json
import os
from pathlib import Path

from report_viewer.catalog import list_reports, resolve_report


def _write_report(
    root: Path, security: str, run_id: str, body: str, mtime: int, manifest: object | None = None
) -> Path:
    run_dir = root / "JP" / security / run_id
    run_dir.mkdir(parents=True)
    report = run_dir / "report.md"
    report.write_text(body, encoding="utf-8")
    os.utime(report, (mtime, mtime))
    if manifest is not None:
        (run_dir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return report


def test_list_reports_extracts_metadata_and_sorts_newest_first(tmp_path: Path) -> None:
    """List only report.md files, newest first, with manifest and heading metadata."""
    _write_report(
        tmp_path,
        "7988",
        "run-new",
        "# 7988 \\(XTKS\\) 投資分析レポート\n\n> **総合判断：待機。**\n>\n> 一次レビュー：通過。\n\n## 1. 結論\n",
        2_000,
        {"status": "completed", "review_passed": True},
    )
    _write_report(tmp_path, "6521", "run-old", "# Old\n\n## Body\n\n> not summary\n", 1_000)
    (tmp_path / "JP" / "6521" / "notes.md").write_text("# Not a report", encoding="utf-8")

    entries = list_reports(tmp_path)

    assert [entry.run_id for entry in entries] == ["run-new", "run-old"]
    newest, oldest = entries
    assert newest.security == "7988"
    assert newest.relative_path == "JP/7988/run-new/report.md"
    assert newest.title == "7988 (XTKS) 投資分析レポート"
    assert newest.summary == "総合判断：待機。"
    assert newest.status == "completed"
    assert newest.review_passed is True
    assert oldest.summary == ""
    assert oldest.status is None
    assert oldest.review_passed is None


def test_list_reports_tolerates_broken_manifest(tmp_path: Path) -> None:
    """Keep listing a report whose manifest cannot be parsed."""
    report = _write_report(tmp_path, "1234", "run", "# Title\n", 1_000)
    (report.parent / "manifest.json").write_text("{broken", encoding="utf-8")

    [entry] = list_reports(tmp_path)

    assert entry.status is None


def test_resolve_report_rejects_paths_outside_root_and_non_reports(tmp_path: Path) -> None:
    """Resolve only existing report.md files inside the root."""
    root = tmp_path / "reports"
    report = _write_report(root, "1234", "run", "# Title\n", 1_000)
    (tmp_path / "report.md").write_text("secret", encoding="utf-8")
    (report.parent / "manifest.json").write_text("{}", encoding="utf-8")

    assert resolve_report(root, "JP/1234/run/report.md") == report.resolve()
    assert resolve_report(root, "../report.md") is None
    assert resolve_report(root, "JP/1234/run/manifest.json") is None
    assert resolve_report(root, "JP/1234/missing/report.md") is None
