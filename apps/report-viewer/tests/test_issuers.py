"""Tests for issuer lookup from stored JPX snapshots."""

from pathlib import Path

from jpx_snapshot import write_jpx_snapshot

from report_viewer.issuers import find_issuer


def test_find_issuer_reads_name_and_sector_from_bundle_snapshot(tmp_path: Path) -> None:
    """Resolve a code to its name and 33-industry sector."""
    write_jpx_snapshot(
        tmp_path / "run" / "baseline" / "acquisitions" / "0" / "jpx.xlsx",
        [["20261201", "7988", "ニフコ", "プライム（内国株式）", "5250", "その他製品"]],
    )

    issuer = find_issuer(tmp_path / "run", "7988")

    assert issuer is not None
    assert issuer.name == "ニフコ"
    assert issuer.sector == "その他製品"


def test_find_issuer_skips_unrelated_or_broken_files(tmp_path: Path) -> None:
    """Ignore jpx.xlsx files that are not listed-issue snapshots and return None when nothing matches."""
    run = tmp_path / "run"
    write_jpx_snapshot(run / "a" / "jpx.xlsx", [["x", "7988", "Wrong"]], header=["A", "B", "C"])
    (run / "b").mkdir()
    (run / "b" / "jpx.xlsx").write_bytes(b"not a zip")

    assert find_issuer(run, "7988") is None
