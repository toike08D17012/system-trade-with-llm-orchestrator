"""Read-only HTTP server that lists and renders research reports."""

import argparse
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from functools import partial
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

from jinja2 import Environment, PackageLoader, select_autoescape
from markdown_it import MarkdownIt

from report_viewer.catalog import ReportEntry, list_reports, resolve_report
from report_viewer.issuers import find_issuer


REPORT_PREFIX = "/report/"

_templates = Environment(loader=PackageLoader("report_viewer"), autoescape=select_autoescape(default=True))
_markdown = MarkdownIt("commonmark", {"html": False}).enable(["table", "strikethrough"])


def render_markdown(text: str) -> tuple[str, list[tuple[str, str]]]:
    """Render Markdown to HTML and return it with (anchor, heading text) pairs for h2 headings."""
    tokens = _markdown.parse(text)
    toc: list[tuple[str, str]] = []
    for index, token in enumerate(tokens):
        if token.type == "heading_open" and token.tag == "h2":
            anchor = f"section-{len(toc) + 1}"
            token.attrSet("id", anchor)
            toc.append((anchor, tokens[index + 1].content))
    return _markdown.renderer.render(tokens, _markdown.options, {}), toc


@dataclass(frozen=True)
class SecurityGroup:
    """All reports for one security, newest first."""

    code: str
    name: str
    sector: str
    reports: list[ReportEntry]


def _normalize(text: str) -> str:
    return unicodedata.normalize("NFKC", text).casefold()


def group_reports(entries: list[ReportEntry]) -> list[SecurityGroup]:
    """Group newest-first entries by security, naming each group from any run that has issuer data."""
    by_code: dict[str, list[ReportEntry]] = {}
    for entry in entries:
        by_code.setdefault(entry.security, []).append(entry)
    groups = []
    for code, reports in by_code.items():
        issuer = next((report.issuer for report in reports if report.issuer is not None), None)
        groups.append(
            SecurityGroup(
                code=code,
                name=issuer.name if issuer else "",
                sector=issuer.sector if issuer else "",
                reports=reports,
            )
        )
    return groups


def filter_groups(groups: list[SecurityGroup], query: str) -> list[SecurityGroup]:
    """Keep groups whose name, code, sector, or any report heading/summary contains every query term."""
    terms = _normalize(query).split()
    if not terms:
        return groups

    def haystack(group: SecurityGroup) -> str:
        texts = [group.code, group.name, group.sector]
        texts += [text for report in group.reports for text in (report.title, report.summary, report.run_id)]
        return _normalize(" ".join(texts))

    return [group for group in groups if all(term in haystack(group) for term in terms)]


def render_index(root: Path, query: str = "") -> str:
    """Render the report listing as one card per security, optionally filtered by a search query."""
    entries = list_reports(root)
    groups = group_reports(entries)
    shown = filter_groups(groups, query)
    return _templates.get_template("index.html.j2").render(
        groups=shown, query=query, total_groups=len(groups), total_reports=len(entries)
    )


def render_report(root: Path, relative_path: str) -> str | None:
    """Render one report page, or return None when the path is not an allowed report."""
    report = resolve_report(root, relative_path)
    if report is None:
        return None
    body, toc = render_markdown(report.read_text(encoding="utf-8", errors="replace"))
    code = report.parent.parent.name
    issuer = find_issuer(report.parent, code)
    return _templates.get_template("report.html.j2").render(
        path=relative_path, body=body, toc=toc, code=code, issuer=issuer
    )


class ReportHandler(BaseHTTPRequestHandler):
    """Serve the listing at / and individual reports under /report/."""

    def __init__(self, *args: object, root: Path, **kwargs: object) -> None:
        """Bind the handler to a report root directory."""
        self.root = root
        super().__init__(*args, **kwargs)  # type: ignore[arg-type]

    def do_GET(self) -> None:  # noqa: N802 - name required by BaseHTTPRequestHandler
        """Handle GET requests."""
        url = urlsplit(self.path)
        path = unquote(url.path)
        page: str | None = None
        if path == "/":
            page = render_index(self.root, parse_qs(url.query).get("q", [""])[0])
        elif path.startswith(REPORT_PREFIX):
            page = render_report(self.root, path.removeprefix(REPORT_PREFIX))
        if page is None:
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        payload = page.encode("utf-8")
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(payload)


def create_server(host: str, port: int, root: Path) -> ThreadingHTTPServer:
    """Create a server bound to host:port serving reports under root."""
    return ThreadingHTTPServer((host, port), partial(ReportHandler, root=root))


def main(argv: Sequence[str] | None = None) -> None:
    """Run the report viewer server."""
    parser = argparse.ArgumentParser(prog="report-viewer")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--root", type=Path, default=Path("reports"))
    args = parser.parse_args(argv)
    if not args.root.is_dir():
        parser.error(f"report root is not a directory: {args.root}")
    server = create_server(args.host, args.port, args.root)
    print(f"Serving reports from {args.root.resolve()} on http://{args.host}:{args.port}/", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
