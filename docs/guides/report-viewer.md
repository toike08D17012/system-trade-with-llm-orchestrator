# レポートビューアの使い方

`reports/` に保存された調査レポート(`report.md`)を、ブラウザで一覧・検索・閲覧するための手順です。
ビューアは読み取り専用です。レポートの作成・編集・削除はできません。

実装は [`apps/report-viewer/`](../../apps/report-viewer/) にあります。
ルートの調査パッケージとは独立したプロジェクトで、依存とDocker定義もこのディレクトリで管理します。

## 構成

```mermaid
flowchart LR
    client["tailnet内の端末<br>(PC・スマホ)"] -->|HTTPS| serve["tailscale serve<br>(ホスト)"]
    serve -->|http://127.0.0.1:8765| container["report-viewer<br>コンテナ"]
    container -->|読み取り専用マウント| reports["reports/<市場>/<銘柄コード>/<run_id>/report.md"]
```

- コンテナのポートは、ホストのloopback(`127.0.0.1:8765`)にだけ公開します。
- 外部の端末からは、`tailscale serve` を経由してだけアクセスします。

## 前提

- Docker(Docker Compose v2)がホストに入っていること
- ホストがTailscaleに参加していること(別の端末から見る場合のみ)

## 起動

リポジトリのルートで、次を実行します。

```bash
cd apps/report-viewer
docker compose up -d --build
```

- ホストのブラウザで `http://127.0.0.1:8765/` を開きます。
- コンテナは `restart: unless-stopped` で動くので、Dockerを再起動すると自動で立ち上がります。
- 新しい調査runを保存すると、再起動しなくても一覧に反映されます。

ビューアのコードを更新したときも、同じコマンドで再ビルドしてください。

## Tailscaleからアクセスする

ホストで一度だけ、次を実行します。

```bash
tailscale serve --bg 8765
```

- tailnet内の端末から `https://<マシン名>.<tailnet名>.ts.net/` で開けます。URLは `tailscale serve status` で確認できます。
- 公開をやめるときは、`tailscale serve --https=443 off` を実行します。

> [!WARNING]
> ビューアに認証はありません。アクセス制御はtailnet(ACL)に任せています。
> レポートには機密情報やライセンス対象データが含まれうるため、`tailscale funnel`(インターネット公開)は使わないでください。

## 停止

```bash
cd apps/report-viewer
docker compose down
```

## 画面

### 一覧 (`/`)

- 1銘柄につき1枚のカードを、最新のレポートが新しい順に並べます。
- カードには次の情報を表示します。
  - 銘柄名、銘柄コード、33業種
  - 最新レポートの総合判断
  - `manifest.json` の状態(`status`、`review_passed`)と更新日時
- 過去のrunは、カード内の「過去のレポート」に折りたたんで表示します。

上部の検索欄では、銘柄名・コード・業種・総合判断・見出しで絞り込めます。

- 複数の語をスペースで区切るとAND検索になります。
- 全角と半角、大文字と小文字は区別しません。
- 検索結果のURL(`/?q=...`)はブックマークできます。

### レポート (`/report/<reports/からの相対パス>`)

- Markdownを、表や引用を含めて描画します。
- `##` 見出しから作った目次を表示します。PC幅ではサイドに、スマホ幅では上部に出ます。
- Markdown中の生のHTMLは描画せず、文字として表示します。

## 表示対象と銘柄名の取得元

- **対象**: `reports/<市場>/<銘柄コード>/<run_id>/report.md` の階層にあるファイルだけです。これ以外のMarkdownや、別の階層のファイルは表示しません。
- **銘柄名と業種**: 各runのフォルダに保存済みの東証上場銘柄一覧(`jpx.xlsx`)から読み取ります。ビューアから外部への通信はしません。
- **銘柄名が出ない場合**: 一覧ファイルがないrunは「銘柄名不明」と表示します。同じ銘柄の別のrunに一覧ファイルがあれば、そこから名前を補います。

## トラブルシューティング

| 症状 | 確認すること |
| --- | --- |
| `http://127.0.0.1:8765/` に接続できない | `docker compose ps` でコンテナが動いているか、`docker compose logs` にエラーがないか |
| 一覧にレポートが出ない | `report.md` が `reports/<市場>/<銘柄コード>/<run_id>/` の階層にあるか |
| 別の端末から開けない | `tailscale serve status` で8765への転送が設定されているか、端末が同じtailnetにいるか |
| 起動直後の表示が遅い | 初回の表示で、各runの銘柄一覧を読み込んでいます。2回目以降はキャッシュされます。 |

## 開発者向け

テスト・lint・型チェックの手順は、[`apps/report-viewer/README.md`](../../apps/report-viewer/README.md) を参照してください。
