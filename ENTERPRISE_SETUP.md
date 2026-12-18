# 企業向けセットアップガイド

## 構成概要

```
社員のPC（Kiro）
    ↓ HTTPS + Bearer Token
認証・IP制限を行うリバースプロキシ
    ↓ Streamable HTTP (/mcp)
社内LANのMCPサーバー
    ↓
Gitリポジトリ（社内ドキュメント）
```

## 推奨構成

### パターンA: シンプル構成（小規模〜中規模）

- **認証**: Bearer Token + IP制限
- **ドキュメント**: Gitリポジトリ
- **サーバー**: 単一サーバー

### パターンB: エンタープライズ構成（大規模）

- **認証**: OAuth 2.0 (Azure AD/Okta)
- **ドキュメント**: Git + Confluence連携
- **サーバー**: 冗長化構成 + ロードバランサー

## 実装例: パターンA（Bearer Token）

### 1. アクセス制御

本体は `--http` で Streamable HTTP の `/mcp` を提供します。認証とIP制限は本体に組み込まれていません。
以下の Nginx 例は HTTPS とIP制限のみです。公開前にプロキシ側で Bearer Token の検証を別途設定し、未認証の要求が拒否されることを確認してください。

### 2. ドキュメント管理（Git連携）

#### 自動同期スクリプト

`scripts/sync_docs.sh`:

```bash
#!/bin/bash

# Gitリポジトリから最新ドキュメントを取得
DOCS_REPO="git@gitlab.company.com:docs/company-docs.git"
DOCS_DIR="/var/mcp/docs"

cd $DOCS_DIR || exit 1

# 最新を取得
git pull origin main

# メタデータ自動生成（オプション）
python3 /opt/mcp/scripts/generate_metadata.py

# MCPサーバー再起動（必要に応じて）
# systemctl reload mcp-server
```

#### メタデータ自動生成

`scripts/generate_metadata.py`:

```python
"""Generate metadata.json from Git repository."""

import json
import os
from pathlib import Path
from datetime import datetime
import subprocess


def get_git_dates(file_path: Path) -> tuple:
    """Get creation and modification dates from Git."""
    try:
        # 最初のコミット日
        created = subprocess.check_output(
            ['git', 'log', '--follow', '--format=%aI', '--reverse', str(file_path)],
            text=True
        ).strip().split('\n')[0]
        
        # 最後のコミット日
        updated = subprocess.check_output(
            ['git', 'log', '-1', '--format=%aI', str(file_path)],
            text=True
        ).strip()
        
        return created, updated
    except:
        now = datetime.now().isoformat()
        return now, now


def extract_tags_from_content(file_path: Path) -> list:
    """Extract tags from markdown frontmatter or content."""
    tags = []
    
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
            
            # Frontmatter解析（簡易版）
            if content.startswith('---'):
                frontmatter = content.split('---')[1]
                if 'tags:' in frontmatter:
                    tags_line = [l for l in frontmatter.split('\n') if 'tags:' in l][0]
                    tags = [t.strip() for t in tags_line.split(':')[1].strip('[]').split(',')]
            
            # ディレクトリ名をタグとして追加
            tags.append(file_path.parent.name)
    except:
        pass
    
    return tags or ['general']


def generate_metadata(docs_dir: str = './docs'):
    """Generate metadata.json from markdown files."""
    docs_path = Path(docs_dir)
    metadata = []
    
    for md_file in docs_path.rglob('*.md'):
        if md_file.name.startswith('.'):
            continue
        
        relative_path = md_file.relative_to(docs_path)
        created, updated = get_git_dates(md_file)
        tags = extract_tags_from_content(md_file)
        
        # タイトル抽出
        title = md_file.stem.replace('-', ' ').replace('_', ' ').title()
        try:
            with open(md_file, 'r', encoding='utf-8') as f:
                first_line = f.readline().strip()
                if first_line.startswith('# '):
                    title = first_line[2:].strip()
        except:
            pass
        
        metadata.append({
            'url': str(relative_path),
            'title': title,
            'tags': tags,
            'created_at': created,
            'updated_at': updated,
        })
    
    # 保存
    metadata_file = docs_path / 'metadata.json'
    with open(metadata_file, 'w', encoding='utf-8') as f:
        json.dump(metadata, f, ensure_ascii=False, indent=2)
    
    print(f'Generated metadata for {len(metadata)} documents')


if __name__ == '__main__':
    generate_metadata()
```

### 3. サーバーデプロイ

#### systemdサービス

`/etc/systemd/system/mcp-server.service`:

```ini
[Unit]
Description=Company Documentation MCP Server
After=network.target

[Service]
Type=simple
User=mcp
Group=mcp
WorkingDirectory=/opt/mcp
Environment="DOC_STORAGE_PATH=/var/mcp/docs"
Environment="METADATA_FILE=/var/mcp/docs/metadata.json"
Environment="MCP_HOST=127.0.0.1"
Environment="MCP_PORT=8443"
ExecStart=/usr/local/bin/uv run our-doc-mcp-server --http
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

#### Nginx リバースプロキシ（HTTPS化）

`/etc/nginx/sites-available/mcp-server`:

```nginx
server {
    listen 443 ssl http2;
    server_name mcp.company.local;

    ssl_certificate /etc/ssl/certs/company.crt;
    ssl_certificate_key /etc/ssl/private/company.key;

    # セキュリティヘッダー
    add_header Strict-Transport-Security "max-age=31536000" always;
    add_header X-Frame-Options "DENY" always;
    add_header X-Content-Type-Options "nosniff" always;

    # IP制限（追加の保護層）
    allow 192.168.1.0/24;
    deny all;

    location / {
        proxy_pass http://127.0.0.1:8443;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # HTTP用タイムアウト設定
        proxy_read_timeout 86400;
        proxy_buffering off;
    }
}
```

### 4. クライアント設定（社員のPC）

#### トークン配布

各社員に固有のトークンを配布:

```bash
# トークン生成スクリプト
openssl rand -hex 32
```

#### Kiro設定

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

### 5. 運用

#### トークン管理

`scripts/manage_tokens.py`:

```python
"""Token management script."""

import secrets
import json
from pathlib import Path


TOKEN_FILE = '/etc/mcp/tokens.json'


def generate_token(user_email: str) -> str:
    """Generate new token for user."""
    token = secrets.token_hex(32)
    
    # トークンファイル読み込み
    tokens = {}
    if Path(TOKEN_FILE).exists():
        with open(TOKEN_FILE, 'r') as f:
            tokens = json.load(f)
    
    # 追加
    tokens[user_email] = {
        'token': token,
        'created_at': datetime.now().isoformat(),
        'active': True
    }
    
    # 保存
    with open(TOKEN_FILE, 'w') as f:
        json.dump(tokens, f, indent=2)
    
    print(f'Token for {user_email}: {token}')
    return token


def revoke_token(user_email: str):
    """Revoke user token."""
    with open(TOKEN_FILE, 'r') as f:
        tokens = json.load(f)
    
    if user_email in tokens:
        tokens[user_email]['active'] = False
        
        with open(TOKEN_FILE, 'w') as f:
            json.dump(tokens, f, indent=2)
        
        print(f'Token revoked for {user_email}')
```

#### 監視

```bash
# ログ監視
journalctl -u mcp-server -f

# 認証なしで拒否されることを確認（401 または 403）
curl -i https://mcp.company.local/mcp
```

#### バックアップ

```bash
# 日次バックアップ
0 2 * * * /usr/local/bin/backup_mcp_docs.sh
```

## セキュリティチェックリスト

- [ ] HTTPS有効化（社内CA証明書）
- [ ] Bearer Token認証実装
- [ ] IP制限設定（社内LANのみ）
- [ ] トークンローテーション計画
- [ ] アクセスログ監視
- [ ] 定期的な脆弱性スキャン
- [ ] バックアップ自動化
- [ ] インシデント対応手順書作成

## トラブルシューティング

### 接続できない

1. ネットワーク確認: `ping mcp.company.local`
2. ポート確認: `telnet mcp.company.local 443`
3. トークン確認: プロキシの認証設定とクライアントのトークンが一致するか
4. ログ確認: `journalctl -u mcp-server`

### ドキュメントが更新されない

1. Git同期確認: `cd /var/mcp/docs && git pull`
2. メタデータ再生成: `python3 /opt/mcp/scripts/generate_metadata.py`
3. サーバー再起動: `systemctl restart mcp-server`

## 参考リンク

- [MCP OAuth認証](https://modelcontextprotocol.io/docs/authentication)
- [FastAPI Security](https://fastapi.tiangolo.com/tutorial/security/)
- [Nginx HTTP Proxy](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
