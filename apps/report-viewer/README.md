# report-viewer

`reports/` 配下の調査レポート(`report.md`)を一覧表示し、ブラウザで閲覧するための読み取り専用ローカルWEBサーバーです。
ルートの調査パッケージとは独立したプロジェクトで、依存とDocker定義はこのディレクトリで管理します。

起動方法、Tailscaleからのアクセス、画面の説明は、[レポートビューアの使い方](../../docs/guides/report-viewer.md)を参照してください。

## 構成

| パス | 役割 |
| --- | --- |
| `src/report_viewer/catalog.py` | `report.md` の探索、一覧用メタ情報の取り出し、要求パスの安全な解決 |
| `src/report_viewer/issuers.py` | run内の `jpx.xlsx` から銘柄名と33業種を読み取る |
| `src/report_viewer/server.py` | HTTPサーバー、銘柄ごとのまとめ、検索、Markdown描画、`report-viewer` コマンド |
| `src/report_viewer/templates/` | Jinja2テンプレート(CSSはインライン、外部アセットなし) |
| `Dockerfile`, `compose.yaml` | 配信用コンテナ。`reports/` を読み取り専用でマウントする |

## 開発

```bash
cd apps/report-viewer
uv sync
uv run pytest
uv run ruff check && uv run ruff format --check
uv run mypy
```

`UV_PROJECT` などの環境変数で別のプロジェクトを指定している場合は、このディレクトリを指すように上書きしてください。

```bash
env -u UV_PROJECT_ENVIRONMENT UV_PROJECT="$PWD" uv run pytest
```

Dockerを使わずにローカルで起動するときは、次を実行します。

```bash
uv run report-viewer --root ../../reports
```
