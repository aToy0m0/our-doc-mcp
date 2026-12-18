# データソースガイド

## 概要

このMCPサーバーはプラグイン式のデータソースアーキテクチャを採用しており、複数のストレージバックエンドに対応している。

## 利用可能なデータソース

### 1. Local (ローカルファイルシステム)

**用途**: 開発・テスト、小規模環境

**インストール**:
```bash
uv sync  # 追加パッケージ不要
```

**環境変数**:
```bash
DATASOURCE_TYPE=local
DOC_STORAGE_PATH=./docs
METADATA_FILE=metadata.json
```

**設定例**:
```json
{
  "env": {
    "DATASOURCE_TYPE": "local",
    "DOC_STORAGE_PATH": "/var/company-docs",
    "METADATA_FILE": "metadata.json"
  }
}
```

### 2. S3 (AWS S3バケット)

**用途**: クラウド環境、大規模展開

**インストール**:
```bash
uv sync --extra s3
```

**環境変数**:
```bash
DATASOURCE_TYPE=s3
S3_BUCKET=company-docs-bucket
S3_PREFIX=documents/  # オプション
S3_METADATA_KEY=metadata.json
AWS_REGION=ap-northeast-1
AWS_ACCESS_KEY_ID=AKIA...  # オプション（IAMロール推奨）
AWS_SECRET_ACCESS_KEY=...  # オプション
```

**設定例**:
```json
{
  "env": {
    "DATASOURCE_TYPE": "s3",
    "S3_BUCKET": "company-docs-bucket",
    "S3_PREFIX": "documents/",
    "AWS_REGION": "ap-northeast-1"
  }
}
```

**S3バケット構造**:
```
company-docs-bucket/
├── documents/
│   ├── metadata.json
│   ├── engineering/
│   │   ├── api-guide.md
│   │   └── architecture.md
│   └── sales/
│       └── product-overview.md
```

**IAMポリシー例**:
```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "s3:GetObject",
        "s3:ListBucket"
      ],
      "Resource": [
        "arn:aws:s3:::company-docs-bucket",
        "arn:aws:s3:::company-docs-bucket/*"
      ]
    }
  ]
}
```

### 3. SharePoint

**用途**: Microsoft 365環境、既存SharePoint活用

**インストール**:
```bash
uv sync --extra sharepoint
```

**環境変数**:
```bash
DATASOURCE_TYPE=sharepoint
SHAREPOINT_SITE_URL=https://company.sharepoint.com/sites/docs
SHAREPOINT_CLIENT_ID=12345678-1234-1234-1234-123456789012
SHAREPOINT_CLIENT_SECRET=...
SHAREPOINT_LIBRARY=Shared Documents  # オプション
SHAREPOINT_METADATA_FILE=metadata.json
```

**設定例**:
```json
{
  "env": {
    "DATASOURCE_TYPE": "sharepoint",
    "SHAREPOINT_SITE_URL": "https://company.sharepoint.com/sites/docs",
    "SHAREPOINT_CLIENT_ID": "12345678-1234-1234-1234-123456789012",
    "SHAREPOINT_CLIENT_SECRET": "your-secret-here"
  }
}
```

**Azure AD アプリ登録**:

1. Azure Portal → Azure Active Directory → App registrations
2. New registration
3. API permissions:
   - SharePoint → Application permissions → Sites.Read.All
4. Certificates & secrets → New client secret
5. client_id と client_secret を取得

## metadata.json フォーマット

すべてのデータソースで共通のメタデータフォーマットを使用:

```json
[
  {
    "url": "engineering/api-guide.md",
    "title": "API Integration Guide",
    "summary": "Complete guide for integrating with our REST API",
    "tags": ["engineering", "api", "integration"],
    "size": 15420,
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-02-15T10:30:00Z"
  },
  {
    "url": "sales/product-overview.md",
    "title": "Product Overview",
    "summary": "Overview of our product features and benefits",
    "tags": ["sales", "product", "overview"],
    "size": 8920,
    "created_at": "2024-01-10T00:00:00Z",
    "updated_at": "2024-02-10T14:20:00Z"
  }
]
```

**フィールド説明**:
- `url`: ドキュメントの相対パス（必須）
- `title`: ドキュメントタイトル（必須）
- `summary`: 検索結果に表示される概要（推奨）
- `tags`: タグリスト（推奨）
- `size`: ファイルサイズ（バイト、オプション）
- `created_at`: 作成日時（ISO 8601、オプション）
- `updated_at`: 更新日時（ISO 8601、オプション）

## カスタムデータソースの追加

### 1. データソースクラスの作成

`our_doc_mcp_server/datasources/custom.py`:

```python
"""Custom data source implementation."""

from typing import List, Optional
from loguru import logger

from our_doc_mcp_server.datasources import (
    DataSource,
    DocumentSummary,
    DocumentContent,
    register_datasource,
)


class CustomDataSource(DataSource):
    """Custom data source implementation."""
    
    def __init__(self, config: dict):
        """Initialize custom data source."""
        super().__init__(config)
        
        # 設定から必要な情報を取得
        self.api_url = config.get('api_url')
        self.api_key = config.get('api_key')
        
        logger.info(f'Custom data source initialized: {self.api_url}')
    
    async def search(
        self,
        query: str,
        tags: Optional[List[str]] = None,
        limit: int = 10
    ) -> List[DocumentSummary]:
        """Search documents."""
        # 検索ロジックを実装
        results = []
        # ... API呼び出しなど
        return results
    
    async def read(
        self,
        url: str,
        start_index: int = 0,
        max_length: int = 5000
    ) -> DocumentContent:
        """Read document content."""
        # ドキュメント取得ロジックを実装
        # ... API呼び出しなど
        return DocumentContent(
            url=url,
            title='Document Title',
            content='Document content...',
            tags=[],
            metadata={}
        )
    
    async def list_tags(self) -> List[str]:
        """List all tags."""
        # タグ一覧取得ロジックを実装
        return []


# データソースを登録
register_datasource('custom', CustomDataSource)
```

### 2. データソースのインポート

`our_doc_mcp_server/server.py`に追加:

```python
# データソースプラグインを読み込み
from our_doc_mcp_server.datasources import local, s3, sharepoint, custom
```

### 3. 環境変数設定

```bash
DATASOURCE_TYPE=custom
CUSTOM_API_URL=https://api.example.com
CUSTOM_API_KEY=your-api-key
```

### 4. 設定読み込みの追加

`server.py`の`load_datasource_config()`に追加:

```python
elif datasource_type == 'custom':
    return {
        'type': 'custom',
        'config': {
            'api_url': os.getenv('CUSTOM_API_URL'),
            'api_key': os.getenv('CUSTOM_API_KEY'),
        }
    }
```

## ベストプラクティス

### セキュリティ

1. **認証情報の管理**:
   - 環境変数で管理
   - AWS Secrets Manager / Azure Key Vault推奨
   - コードに直接書かない

2. **アクセス制限**:
   - 最小権限の原則
   - IAMロール / Azure AD権限を適切に設定

### パフォーマンス

1. **メタデータキャッシュ**:
   - 各データソースでメタデータをキャッシュ
   - 定期的な更新が必要な場合は TTL を実装

2. **ページネーション**:
   - 大きなドキュメントは分割して読み込み
   - `start_index` と `max_length` を活用

### 運用

1. **監視**:
   - データソース接続エラーをログ監視
   - メトリクス収集（検索回数、読み込み回数）

2. **バックアップ**:
   - S3: バージョニング有効化
   - SharePoint: 定期バックアップ
   - Local: Git管理推奨

## トラブルシューティング

### S3接続エラー

```
Failed to load metadata from S3: NoSuchKey
```

**解決策**:
1. バケット名とプレフィックスを確認
2. metadata.jsonが存在するか確認
3. IAM権限を確認

### SharePoint認証エラー

```
Failed to initialize SharePoint: Unauthorized
```

**解決策**:
1. client_id と client_secret を確認
2. Azure AD アプリの権限を確認
3. サイトURLが正しいか確認

### データソースが見つからない

```
Data source not found: s3
```

**解決策**:
1. 必要なパッケージをインストール: `uv sync --extra s3`
2. インポートが正しいか確認
