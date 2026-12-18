# Custom Documentation MCP Server

企業向けドキュメント管理MCPサーバー

## 機能

- **search_documentation**: ドキュメントを検索（メタデータと概要）
- **read_documentation**: ドキュメントの詳細を読み込み
- **recommend**: 関連ドキュメントを推薦
- **get_available_tags**: 利用可能なタグ一覧を取得

## データソース

- **S3**: AWS S3バケット
- **SharePoint**: Microsoft SharePoint
- **Local**: ローカルファイルシステム

## クイックスタート

### 1. インストール

```bash
cd our-doc-mcp

# S3データソース用
uv sync --extra s3

# SharePoint用
uv sync --extra sharepoint

# 全部入り
uv sync --extra all
```

### 2. 環境変数設定

```bash
# .envファイルを作成
cp .env.example .env

# .envを編集（エディタで開く）
# AWS認証情報とS3バケット名を設定
```

`.env`ファイルの編集例:

```bash
AWS_ACCESS_KEY_ID=AKIA...
AWS_SECRET_ACCESS_KEY=...
AWS_REGION=ap-northeast-1
DATASOURCE_TYPE=s3
S3_BUCKET=your-example-docs-bucket
```

注意:
- `.env` は `LF` 改行で保存すること（`CRLF` だと `AWS_REGION` が不正扱いになる場合がある）
- `start-server.sh` は S3利用時に `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` の設定を必須チェックする

### 3. サーバー起動

```bash
# Linux/Mac
./start-server.sh

# Windows
start-server.bat

# または直接起動
uv run our-doc-mcp-server --http
```

### 4. 動作確認

```bash
# MCPエンドポイント確認（GETは405が返れば到達できている）
curl -i http://localhost:8000/mcp
```

`kiro-cli` で接続確認する場合は `.kiro/settings/mcp.json` を次のように設定:

```json
{
  "mcpServers": {
    "our-doc-mcp": {
      "url": "http://localhost:8000/mcp",
      "transport": "http",
      "disabled": false,
      "autoApprove": []
    }
  }
}
```

## 前提条件

1. `uv`をインストール: [Astral](https://docs.astral.sh/uv/getting-started/installation/)
2. Python 3.10以上
3. AWS アカウント（S3使用時）

## 詳細ガイド

- [クイックスタート](QUICK_START.md): 最速で動かす
- [S3セットアップ](S3_SETUP_GUIDE.md): S3バケット設定
- [データソース](DATASOURCE_GUIDE.md): SharePoint等の設定
- [Streamable HTTP](STREAMABLE_HTTP_GUIDE.md): 本番デプロイ
- [企業向け](ENTERPRISE_SETUP.md): 認証・セキュリティ

## 設定

### stdio方式（ローカル）

`.kiro/settings/mcp.json`:

```json
{
  "mcpServers": {
    "our-doc-mcp-server": {
      "command": "uv",
      "args": ["run", "--directory", "/path/to/our-doc-mcp", "our-doc-mcp-server"],
      "env": {
        "DOC_STORAGE_PATH": "./docs",
        "METADATA_FILE": "./docs/metadata.json"
      },
      "disabled": false,
      "autoApprove": []
    }
  }
}
```

### HTTP方式（リモート / Streamable HTTP）

#### サーバー起動

```bash
# デフォルト: localhost:8000
uv run our-doc-mcp-server --http

# カスタムホスト・ポート
MCP_HOST=0.0.0.0 MCP_PORT=8080 uv run our-doc-mcp-server --http
```

#### クライアント設定

`.kiro/settings/mcp.json`:

```json
{
  "mcpServers": {
    "our-doc-mcp-server": {
      "url": "http://localhost:8000/mcp",
      "transport": "http",
      "disabled": false,
      "autoApprove": []
    }
  }
}
```

## ドキュメント管理

### ディレクトリ構造

```
docs/
├── metadata.json          # ドキュメントメタデータ
├── guide1.md             # ドキュメントファイル
├── guide2.md
└── api/
    └── reference.md
```

### metadata.json形式

```json
[
  {
    "url": "guide1.md",
    "title": "Getting Started Guide",
    "tags": ["tutorial", "beginner"],
    "created_at": "2024-01-01",
    "updated_at": "2024-01-15"
  },
  {
    "url": "api/reference.md",
    "title": "API Reference",
    "tags": ["api", "reference"],
    "created_at": "2024-01-10",
    "updated_at": "2024-01-20"
  }
]
```

## 使用例

### ドキュメント読み込み

```
read_documentation(url="guide1.md")
```

### 検索

```
search_documentation(search_phrase="API", tags=["reference"])
```

### 推薦

```
recommend(url="guide1.md", limit=5)
```

### タグ一覧取得

```
get_available_tags()
```

## 環境変数

| 変数 | 説明 | デフォルト |
|------|------|-----------|
| `DATASOURCE_TYPE` | データソース種別（`local`/`s3`/`sharepoint`） | `local` |
| `S3_BUCKET` | S3バケット名（S3利用時） | - |
| `S3_PREFIX` | S3プレフィックス（S3利用時） | `""` |
| `S3_METADATA_KEY` | S3メタデータキー（S3利用時） | `metadata.json` |
| `AWS_REGION` | AWSリージョン（S3利用時） | AWS SDK既定 |
| `DOC_STORAGE_PATH` | ドキュメント保存ディレクトリ（local利用時） | `./docs` |
| `METADATA_FILE` | メタデータファイル名（local利用時） | `metadata.json` |
| `MCP_HOST` | HTTPサーバーホスト | `127.0.0.1` |
| `MCP_PORT` | HTTPサーバーポート | `8000` |

## セキュリティ

### ローカル使用時

- デフォルトで`127.0.0.1`にバインド
- 外部からのアクセス不可

### リモート使用時（企業向け）

- OAuth/.well-known認証ディスカバリは未実装
- サーバー単体では認証・IP制限を行いません。外部接続には認証とIP制限を設定したリバースプロキシを使用してください。
- HTTPSリバースプロキシ推奨

詳細は[ENTERPRISE_SETUP.md](ENTERPRISE_SETUP.md)を参照

## ライセンス

MIT License
