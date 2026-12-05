"""Tests for the report viewer HTTP server."""

import threading
import urllib.error
import urllib.request
from collections.abc import Iterator
from pathlib import Path

import pytest
from jpx_snapshot import write_jpx_snapshot

from report_viewer.server import create_server


@pytest.fixture
def base_url(tmp_path: Path) -> Iterator[str]:
    """Serve a temporary report root and yield its base URL."""
    root = tmp_path / "reports"
    run_dir = root / "JP" / "7988" / "run-1"
    run_dir.mkdir(parents=True)
    (run_dir / "report.md").write_text(
        "# Report\n\n> verdict\n\n## 1. 結論\n\n| a | b |\n| --- | --- |\n| 1 | 2 |\n\n<script>alert(1)</script>\n",
        encoding="utf-8",
    )
    write_jpx_snapshot(run_dir / "baseline" / "jpx.xlsx", [["20261201", "7988", "ニフコ", "P", "5250", "その他製品"]])
    other_dir = root / "JP" / "6857" / "run-2"
    other_dir.mkdir(parents=True)
    (other_dir / "report.md").write_text("# Other\n\n> 買い増し\n", encoding="utf-8")
    (tmp_path / "report.md").write_text("outside", encoding="utf-8")
    server = create_server("127.0.0.1", 0, root)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()


def _get(url: str) -> tuple[int, str]:
    try:
        with urllib.request.urlopen(url) as response:
            return response.status, response.read().decode("utf-8")
    except urllib.error.HTTPError as error:
        return error.code, ""


def test_index_lists_reports(base_url: str) -> None:
    """Link each report from the index page."""
    status, body = _get(base_url + "/")

    assert status == 200
    assert 'href="/report/JP/7988/run-1/report.md"' in body
    assert "verdict" in body


def test_index_shows_issuer_names_instead_of_codes_only(base_url: str) -> None:
    """Show the company name and fall back to a placeholder when no snapshot exists."""
    _, body = _get(base_url + "/")

    assert "ニフコ" in body
    assert "その他製品" in body
    assert "銘柄名不明" in body


@pytest.mark.parametrize(
    ("query", "present", "absent"),
    [
        ("%E3%83%8B%E3%83%95%E3%82%B3", "run-1", "run-2"),  # ニフコ
        ("6857", "run-2", "run-1"),
        ("%EF%BC%97%EF%BC%99%EF%BC%98%EF%BC%98", "run-1", "run-2"),  # full-width 7988
        ("%E8%B2%B7%E3%81%84%E5%A2%97%E3%81%97", "run-2", "run-1"),  # summary text
    ],
)
def test_index_search_filters_by_name_code_and_summary(base_url: str, query: str, present: str, absent: str) -> None:
    """Filter cards by name, code (width-insensitive), or verdict text."""
    status, body = _get(f"{base_url}/?q={query}")

    assert status == 200
    assert present in body
    assert absent not in body


def test_report_page_shows_issuer_name(base_url: str) -> None:
    """Head the report page with the company name."""
    _, body = _get(base_url + "/report/JP/7988/run-1/report.md")

    assert "<title>ニフコ (7988)</title>" in body


def test_report_renders_tables_toc_and_escapes_html(base_url: str) -> None:
    """Render GFM tables and a TOC while escaping raw HTML."""
    status, body = _get(base_url + "/report/JP/7988/run-1/report.md")

    assert status == 200
    assert "<table>" in body
    assert 'id="section-1"' in body
    assert 'href="#section-1"' in body
    assert "<script>" not in body
    assert "&lt;script&gt;" in body


@pytest.mark.parametrize(
    "path",
    ["/report/../report.md", "/report/%2E%2E/report.md", "/report/..%2Freport.md", "/report/JP/7988/run-1", "/other"],
)
def test_rejects_unknown_and_traversal_paths(base_url: str, path: str) -> None:
    """Return 404 for unknown routes and paths escaping the root."""
    status, body = _get(base_url + path)

    assert status == 404
    assert "outside" not in body
