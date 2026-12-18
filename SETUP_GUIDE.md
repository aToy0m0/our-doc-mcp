# セットアップガイド

## 1. 依存関係のインストール

### stdio方式（ローカル使用）

```bash
cd our-doc-mcp
uv sync
```

### Streamable HTTP方式（リモート使用）

```bash
cd our-doc-mcp
uv sync
```

## 2. Kiro設定

### stdio方式（ローカル）

#### グローバル設定（すべてのプロジェクトで使用）

`~/.kiro/settings/mcp.json`を編集:

```json
{
  "mcpServers": {
    "our-doc-mcp-server": {
      "command": "uv",
      "args": [
        "run",
        "--directory",
        "C:\\path\\to\\our-doc-mcp",
        "our-doc-mcp-server"
      ],
      "env": {
        "DOC_STORAGE_PATH": "C:\\path\\to\\your\\docs",
        "METADATA_FILE": "C:\\path\\to\\your\\docs\\metadata.json"
      },
      "disabled": false,
      "autoApprove": []
    }
  }
}
```

#### プロジェクト固有設定

`.kiro/settings/mcp.json`を編集:

```json
{
  "mcpServers": {
    "our-doc-mcp-server": {
      "command": "uv",
      "args": [
        "run",
        "--directory",
        "../our-doc-mcp",
        "our-doc-mcp-server"
      ],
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

### Streamable HTTP方式（リモート）

#### サーバー起動

```bash
# ローカルホストのみ（デフォルト）
cd our-doc-mcp
DOC_STORAGE_PATH=/path/to/docs METADATA_FILE=/path/to/docs/metadata.json uv run our-doc-mcp-server --http

# 外部公開（注意: 認証なし）
MCP_HOST=0.0.0.0 MCP_PORT=8080 DOC_STORAGE_PATH=/path/to/docs uv run our-doc-mcp-server --http
```

#### クライアント設定

`.kiro/settings/mcp.json`:

```json
{
  "mcpServers": {
    "our-doc-mcp-server-remote": {
      "url": "http://localhost:8000/mcp",
      "transport": "http",
      "disabled": false,
      "autoApprove": []
    }
  }
}
```

## 3. ドキュメントの準備

### ディレクトリ作成

```bash
mkdir docs
```

### metadata.jsonの作成

`docs/metadata.json`:

```json
[
  {
    "url": "getting-started.md",
    "title": "Getting Started",
    "tags": ["tutorial", "beginner"],
    "created_at": "2024-01-01",
    "updated_at": "2024-01-01"
  }
]
```

### ドキュメントファイルの配置

`docs/getting-started.md`:

```markdown
# Getting Started

## Introduction

...
```

## 4. 動作確認

### Kiroを再起動

MCPサーバーの設定を反映させるため、Kiroを再起動します。

### ツールの確認

Kiroのチャットで以下を試してください:

```
利用可能なドキュメントタグを教えて
```

```
"getting started"で検索して
```

```
getting-started.mdを読んで
```

## トラブルシューティング

### サーバーが起動しない

1. `uv`がインストールされているか確認
2. パスが正しいか確認（Windowsの場合は`\\`でエスケープ）
3. Python 3.10以上がインストールされているか確認

### ドキュメントが見つからない

1. `DOC_STORAGE_PATH`が正しいか確認
2. `metadata.json`のURLが相対パスで正しいか確認
3. ファイルが実際に存在するか確認

### Streamable HTTPサーバーが起動しない

1. HTTP用の依存関係がインストールされているか確認: `uv sync`
2. ポートが既に使用されていないか確認
3. ファイアウォール設定を確認

### ログの確認

環境変数`FASTMCP_LOG_LEVEL=DEBUG`を設定して詳細ログを確認:

```json
{
  "env": {
    "FASTMCP_LOG_LEVEL": "DEBUG",
    "DOC_STORAGE_PATH": "./docs",
    "METADATA_FILE": "./docs/metadata.json"
  }
}
```

## セキュリティに関する注意

### Streamable HTTP方式を使用する場合

1. **ローカル使用**: デフォルトの`127.0.0.1`を使用
2. **リモート使用**: 
   - 認証機能の追加を強く推奨
   - HTTPSリバースプロキシ（nginx, Caddy等）の使用を推奨
   - ファイアウォールで適切にアクセス制限
   - 機密情報を含むドキュメントは公開しない
