# クイックスタートガイド

## 1. 環境変数ファイルの作成

```bash
# .env.exampleから.envを作成
cp .env.example .env
```

## 2. .envファイルの編集

エディタで`.env`を開いて、以下を設定:

```bash
# AWS認証情報（IAMユーザーのアクセスキー）
AWS_ACCESS_KEY_ID=AKIA_YOUR_ACCESS_KEY_HERE
AWS_SECRET_ACCESS_KEY=YOUR_SECRET_ACCESS_KEY_HERE
AWS_REGION=ap-northeast-1

# S3バケット名
S3_BUCKET=your-example-docs-bucket
```

### アクセスキーの取得方法

```bash
# AWS CLIでアクセスキーを作成
aws iam create-access-key --user-name S3AccessUser_for_our-doc-mcp

# 出力例:
# {
#   "AccessKey": {
#     "AccessKeyId": "AKIA...",
#     "SecretAccessKey": "...",
#     "Status": "Active"
#   }
# }
```

この`AccessKeyId`と`SecretAccessKey`を`.env`にコピー。

## 3. S3にドキュメントをアップロード

### metadata.json作成

`metadata.json`:

```json
[
  {
    "url": "getting-started.md",
    "title": "Getting Started Guide",
    "summary": "Quick start guide for new users",
    "tags": ["tutorial", "beginner"],
    "size": 2048,
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-01-01T00:00:00Z"
  },
  {
    "url": "api-reference.md",
    "title": "API Reference",
    "summary": "Complete API documentation",
    "tags": ["api", "reference", "engineering"],
    "size": 15420,
    "created_at": "2024-01-10T00:00:00Z",
    "updated_at": "2024-02-15T10:30:00Z"
  }
]
```

### ドキュメント作成

`getting-started.md`:

```markdown
# Getting Started

Welcome to our documentation!

## Installation

...
```

`api-reference.md`:

```markdown
# API Reference

## Authentication

...
```

### S3にアップロード

```bash
# metadata.jsonアップロード
aws s3 cp metadata.json s3://your-example-docs-bucket/

# ドキュメントアップロード
aws s3 cp getting-started.md s3://your-example-docs-bucket/
aws s3 cp api-reference.md s3://your-example-docs-bucket/

# 確認
aws s3 ls s3://your-example-docs-bucket/
```

## 4. サーバー起動

```bash
# Linux/Mac
./start-server.sh

# Windows
start-server.bat
```

起動ログ例:

```
Loading environment variables from .env...
Starting MCP Server...
  Data source: s3
  S3 Bucket: your-example-docs-bucket
  AWS Region: ap-northeast-1
  Host: 127.0.0.1
  Port: 8000

INFO:     Started server process
INFO:     Uvicorn running on http://127.0.0.1:8000
```

## 5. 動作確認

### MCPエンドポイントへの到達確認

```bash
curl -i http://localhost:8000/mcp
```


### タグ一覧取得

```bash
curl -X POST http://localhost:8000/mcp \
  -H "Content-Type: application/json" \
  -d '{
    "jsonrpc": "2.0",
    "id": 1,
    "method": "tools/call",
    "params": {
      "name": "get_available_tags",
      "arguments": {}
    }
  }'
```

### ドキュメント検索

```bash
curl -X POST http://localhost:8000/mcp \
  -H "Content-Type: application/json" \
  -d '{
    "jsonrpc": "2.0",
    "id": 2,
    "method": "tools/call",
    "params": {
      "name": "search_documentation",
      "arguments": {
        "search_phrase": "API"
      }
    }
  }'
```

### ドキュメント読み込み

```bash
curl -X POST http://localhost:8000/mcp \
  -H "Content-Type: application/json" \
  -d '{
    "jsonrpc": "2.0",
    "id": 3,
    "method": "tools/call",
    "params": {
      "name": "read_documentation",
      "arguments": {
        "url": "api-reference.md"
      }
    }
  }'
```

## 6. Kiroクライアント設定

`.kiro/settings/mcp.json`:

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

Kiroを再起動して、チャットで試す:

```
利用可能なタグを教えて
```

```
"API"で検索して
```

```
api-reference.mdを読んで
```

## トラブルシューティング

### .envファイルが読み込まれない

**症状**: 環境変数が設定されていないエラー

**解決策**:

```bash
# .envファイルの存在確認
ls -la .env

# 権限確認
chmod 600 .env

# 手動で環境変数設定
export $(cat .env | grep -v '^#' | xargs)
uv run our-doc-mcp-server --http
```

### S3接続エラー

**症状**: `Failed to load metadata from S3`

**解決策**:

```bash
# AWS認証情報確認
aws sts get-caller-identity

# S3アクセステスト
aws s3 ls s3://your-example-docs-bucket/

# metadata.json存在確認
aws s3 ls s3://your-example-docs-bucket/metadata.json
```

### ポートが使用中

**症状**: `Address already in use`

**解決策**:

```bash
# .envでポート変更
MCP_PORT=8001

# または既存プロセスを停止
lsof -ti:8000 | xargs kill
```

## 次のステップ

- [S3セットアップガイド](S3_SETUP_GUIDE.md): 詳細なS3設定
- [データソースガイド](DATASOURCE_GUIDE.md): SharePoint等の設定
- [Streamable HTTPガイド](STREAMABLE_HTTP_GUIDE.md): 本番デプロイ
- [企業向けセットアップ](ENTERPRISE_SETUP.md): 認証・セキュリティ設定
