# Streamable HTTP ガイド

## 概要

このMCPサーバーは、MCP Protocol 2025-03-26で導入されたStreamable HTTP transportに対応している。

## Streamable HTTP vs SSE

### SSE (旧方式、本サーバーでは未提供)

- 2つのエンドポイントが必要: `/sse` (受信) + `/messages` (送信)
- 複雑な接続管理

### Streamable HTTP (新方式)

- 単一エンドポイント: `/mcp`
- シンプルな実装
- 本実装はステートレスで、POSTへの応答にはJSONを使用します。
- 2025-03-26プロトコルで標準化

## サーバー起動

### 開発環境（認証なし）

```bash
uv run our-doc-mcp-server --http
```

### 本番環境（認証プロキシ経由）

サーバー単体では認証・IP制限を行いません。以下の Bearer Token はプロキシ側で検証する構成を想定しています。

```bash
# S3データソース
DATASOURCE_TYPE=s3 \
S3_BUCKET=company-docs \
AWS_REGION=ap-northeast-1 \
MCP_HOST=127.0.0.1 \
MCP_PORT=8000 \
uv run our-doc-mcp-server --http
```

## クライアント設定

### Kiro設定

`.kiro/settings/mcp.json`:

```json
{
  "mcpServers": {
    "company-docs": {
      "url": "https://mcp.company.local/mcp",
      "transport": "http",
      "headers": {
        "Authorization": "Bearer YOUR_TOKEN_HERE"
      },
      "disabled": false,
      "autoApprove": []
    }
  }
}
```

### Claude Desktop設定

`claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "company-docs": {
      "url": "https://mcp.company.local/mcp",
      "transport": "http",
      "headers": {
        "Authorization": "Bearer YOUR_TOKEN_HERE"
      }
    }
  }
}
```

## エンドポイント

### POST /mcp

MCPプロトコルのメインエンドポイント

**リクエスト**:
```http
POST /mcp HTTP/1.1
Host: mcp.company.local
Content-Type: application/json
Authorization: Bearer YOUR_TOKEN
Accept: application/json

{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "tools/call",
  "params": {
    "name": "search_documentation",
    "arguments": {
      "search_phrase": "API"
    }
  }
}
```

**レスポンス（通常）**:
```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "search_results": [...]
  }
}
```

## Nginx リバースプロキシ設定

### HTTPS + IP制限（認証は別途設定）

`/etc/nginx/sites-available/mcp-server`:

```nginx
upstream mcp_backend {
    server 127.0.0.1:8000;
    keepalive 32;
}

server {
    listen 443 ssl http2;
    server_name mcp.company.local;

    ssl_certificate /etc/ssl/certs/company.crt;
    ssl_certificate_key /etc/ssl/private/company.key;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers HIGH:!aNULL:!MD5;

    # セキュリティヘッダー
    add_header Strict-Transport-Security "max-age=31536000" always;
    add_header X-Frame-Options "DENY" always;
    add_header X-Content-Type-Options "nosniff" always;
    add_header X-XSS-Protection "1; mode=block" always;

    # IP制限（社内LANのみ）
    allow 192.168.1.0/24;
    allow 10.0.0.0/8;
    deny all;

    # ロギング
    access_log /var/log/nginx/mcp-access.log;
    error_log /var/log/nginx/mcp-error.log;

    location / {
        proxy_pass http://mcp_backend;
        proxy_http_version 1.1;
        
        # ヘッダー転送
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # Streamable HTTP対応
        proxy_set_header Connection "";
        proxy_buffering off;
        proxy_cache off;
        
        # タイムアウト設定
        proxy_connect_timeout 60s;
        proxy_send_timeout 60s;
        proxy_read_timeout 300s;
    }

}
```

## systemd サービス設定

### S3データソース

`/etc/systemd/system/mcp-server.service`:

```ini
[Unit]
Description=Company Documentation MCP Server (S3)
After=network.target

[Service]
Type=simple
User=mcp
Group=mcp
WorkingDirectory=/opt/mcp

# データソース設定
Environment="DATASOURCE_TYPE=s3"
Environment="S3_BUCKET=company-docs-bucket"
Environment="S3_PREFIX=documents/"
Environment="AWS_REGION=ap-northeast-1"

# サーバー設定
Environment="MCP_HOST=127.0.0.1"
Environment="MCP_PORT=8000"


# ログ設定
Environment="FASTMCP_LOG_LEVEL=INFO"

ExecStart=/usr/local/bin/uv run our-doc-mcp-server --http
Restart=always
RestartSec=10

# セキュリティ設定
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
ReadWritePaths=/var/log/mcp

[Install]
WantedBy=multi-user.target
```

### SharePointデータソース

```ini
[Unit]
Description=Company Documentation MCP Server (SharePoint)
After=network.target

[Service]
Type=simple
User=mcp
Group=mcp
WorkingDirectory=/opt/mcp

# データソース設定
Environment="DATASOURCE_TYPE=sharepoint"
Environment="SHAREPOINT_SITE_URL=https://company.sharepoint.com/sites/docs"
Environment="SHAREPOINT_CLIENT_ID=12345678-1234-1234-1234-123456789012"
EnvironmentFile=/etc/mcp/sharepoint.env  # client_secretはファイルから読み込み

# サーバー設定
Environment="MCP_HOST=127.0.0.1"
Environment="MCP_PORT=8000"

ExecStart=/usr/local/bin/uv run our-doc-mcp-server --http
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

`/etc/mcp/sharepoint.env`:
```bash
SHAREPOINT_CLIENT_SECRET=your-secret-here
```

## Docker デプロイ

### Dockerfile

```dockerfile
FROM python:3.11-slim

WORKDIR /app

# uvインストール
RUN pip install uv

# 依存関係コピー
COPY pyproject.toml ./
COPY our_doc_mcp_server ./our_doc_mcp_server

# パッケージインストール
RUN uv sync --extra s3 --extra sharepoint

# 非rootユーザー
RUN useradd -m -u 1000 mcp
USER mcp

EXPOSE 8000

CMD ["uv", "run", "our-doc-mcp-server", "--http"]
```

### docker-compose.yml

```yaml
version: '3.8'

services:
  mcp-server:
    build: .
    ports:
      - "127.0.0.1:8000:8000"
    environment:
      - DATASOURCE_TYPE=s3
      - S3_BUCKET=company-docs-bucket
      - AWS_REGION=ap-northeast-1
      - MCP_HOST=0.0.0.0
      - MCP_PORT=8000
    env_file:
      - .env.production
    restart: unless-stopped
```

## 監視とログ

### Prometheus メトリクス

将来的な拡張として、FastAPIのPrometheusミドルウェアを追加可能:

```python
from prometheus_fastapi_instrumentator import Instrumentator

app = create_http_app()
Instrumentator().instrument(app).expose(app)
```

### ログ集約

```bash
# journaldからログ転送
journalctl -u mcp-server -f | logger -t mcp-server
```

## トラブルシューティング

### 接続できない

```bash
# ポート確認
netstat -tlnp | grep 8000

# ログ確認
journalctl -u mcp-server -n 100

# ヘルスチェック
curl -i http://localhost:8000/mcp
```

### 認証エラー

```bash
# トークンテスト
curl -H "Authorization: Bearer YOUR_TOKEN" \
     https://mcp.company.local/mcp
```

### データソースエラー

```bash
# S3接続テスト
aws s3 ls s3://company-docs-bucket/

# SharePoint接続テスト（Pythonで）
python3 -c "from office365.sharepoint.client_context import ClientContext; ..."
```
