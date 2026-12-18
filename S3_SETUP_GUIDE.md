# S3セットアップガイド

## 1. S3バケット作成

### AWS Console

1. S3コンソールを開く
2. 「バケットを作成」をクリック
3. 設定:
   - バケット名: `company-docs-bucket`（グローバルで一意な名前）
   - リージョン: `ap-northeast-1`（東京）
   - パブリックアクセスをブロック: **すべてブロック**（推奨）
   - バージョニング: 有効化（推奨）
   - 暗号化: SSE-S3（推奨）

### AWS CLI

```bash
aws s3 mb s3://company-docs-bucket --region ap-northeast-1

# バージョニング有効化
aws s3api put-bucket-versioning \
  --bucket company-docs-bucket \
  --versioning-configuration Status=Enabled

# 暗号化有効化
aws s3api put-bucket-encryption \
  --bucket company-docs-bucket \
  --server-side-encryption-configuration '{
    "Rules": [{
      "ApplyServerSideEncryptionByDefault": {
        "SSEAlgorithm": "AES256"
      }
    }]
  }'
```

## 2. バケットポリシー設定

### パターンA: IAMロール使用（推奨）

EC2/ECS/Lambda等でMCPサーバーを実行する場合

**バケットポリシー不要** - IAMロールで制御

#### IAMロールポリシー

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ReadDocuments",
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

**適用方法**:

1. IAMコンソール → ロール → ロールを作成
2. 信頼されたエンティティ: EC2/ECS/Lambda等
3. ポリシーをアタッチ（上記JSON）
4. EC2インスタンスにロールをアタッチ

### パターンB: IAMユーザー使用

オンプレミスサーバーや開発環境の場合

**バケットポリシー**:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "AllowMCPServerRead",
      "Effect": "Allow",
      "Principal": {
        "AWS": "arn:aws:iam::123456789012:user/mcp-server-user"
      },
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

**注意**: `123456789012`をAWSアカウントIDに、`mcp-server-user`をIAMユーザー名に置き換える

#### IAMユーザー作成

```bash
# ユーザー作成
aws iam create-user --user-name mcp-server-user

# ポリシー作成
cat > mcp-s3-policy.json <<EOF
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
EOF

aws iam create-policy \
  --policy-name MCPServerS3ReadPolicy \
  --policy-document file://mcp-s3-policy.json

# ポリシーをユーザーにアタッチ
aws iam attach-user-policy \
  --user-name mcp-server-user \
  --policy-arn arn:aws:iam::123456789012:policy/MCPServerS3ReadPolicy

# アクセスキー作成
aws iam create-access-key --user-name mcp-server-user
```

出力されたアクセスキーを環境変数に設定:

```bash
AWS_ACCESS_KEY_ID=AKIA...
AWS_SECRET_ACCESS_KEY=...
```

### パターンC: 特定IPからのアクセス制限

社内固定IPからのみアクセスを許可する場合

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "AllowFromCompanyIP",
      "Effect": "Allow",
      "Principal": {
        "AWS": "arn:aws:iam::123456789012:user/mcp-server-user"
      },
      "Action": [
        "s3:GetObject",
        "s3:ListBucket"
      ],
      "Resource": [
        "arn:aws:s3:::company-docs-bucket",
        "arn:aws:s3:::company-docs-bucket/*"
      ],
      "Condition": {
        "IpAddress": {
          "aws:SourceIp": [
            "203.0.113.0/24",
            "198.51.100.0/24"
          ]
        }
      }
    }
  ]
}
```

### パターンD: VPCエンドポイント経由のみ許可

VPC内からのみアクセスを許可する場合

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "AllowVPCEndpointOnly",
      "Effect": "Deny",
      "Principal": "*",
      "Action": "s3:*",
      "Resource": [
        "arn:aws:s3:::company-docs-bucket",
        "arn:aws:s3:::company-docs-bucket/*"
      ],
      "Condition": {
        "StringNotEquals": {
          "aws:SourceVpce": "vpce-1234567890abcdef0"
        }
      }
    },
    {
      "Sid": "AllowReadFromVPC",
      "Effect": "Allow",
      "Principal": {
        "AWS": "arn:aws:iam::123456789012:role/mcp-server-role"
      },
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

## 3. ドキュメントアップロード

### ディレクトリ構造

```
company-docs-bucket/
├── metadata.json
├── engineering/
│   ├── api-guide.md
│   ├── architecture.md
│   └── deployment.md
├── sales/
│   ├── product-overview.md
│   └── pricing.md
└── hr/
    ├── onboarding.md
    └── policies.md
```

### metadata.json作成

```json
[
  {
    "url": "engineering/api-guide.md",
    "title": "API Integration Guide",
    "summary": "Complete guide for integrating with our REST API including authentication, endpoints, and examples",
    "tags": ["engineering", "api", "integration", "rest"],
    "size": 15420,
    "created_at": "2024-01-01T00:00:00Z",
    "updated_at": "2024-02-15T10:30:00Z"
  },
  {
    "url": "engineering/architecture.md",
    "title": "System Architecture",
    "summary": "Overview of our system architecture, components, and data flow",
    "tags": ["engineering", "architecture", "system-design"],
    "size": 22100,
    "created_at": "2024-01-05T00:00:00Z",
    "updated_at": "2024-02-20T14:15:00Z"
  },
  {
    "url": "sales/product-overview.md",
    "title": "Product Overview",
    "summary": "Comprehensive overview of our product features, benefits, and use cases",
    "tags": ["sales", "product", "overview"],
    "size": 8920,
    "created_at": "2024-01-10T00:00:00Z",
    "updated_at": "2024-02-10T14:20:00Z"
  }
]
```

### アップロード

#### AWS CLI

```bash
# metadata.jsonアップロード
aws s3 cp metadata.json s3://company-docs-bucket/

# ドキュメントアップロード
aws s3 cp engineering/ s3://company-docs-bucket/engineering/ --recursive
aws s3 cp sales/ s3://company-docs-bucket/sales/ --recursive
aws s3 cp hr/ s3://company-docs-bucket/hr/ --recursive

# 確認
aws s3 ls s3://company-docs-bucket/ --recursive
```

#### AWS Console

1. S3コンソールでバケットを開く
2. 「アップロード」をクリック
3. ファイル/フォルダを選択
4. 「アップロード」をクリック

### 同期スクリプト

ローカルディレクトリとS3を同期:

```bash
#!/bin/bash
# sync-to-s3.sh

BUCKET="company-docs-bucket"
LOCAL_DIR="./docs"

# メタデータ生成
python3 scripts/generate_metadata.py "$LOCAL_DIR"

# S3に同期
aws s3 sync "$LOCAL_DIR" "s3://$BUCKET/" \
  --delete \
  --exclude ".git/*" \
  --exclude ".DS_Store"

echo "✓ Synced to S3: s3://$BUCKET/"
```

## 4. MCPサーバー設定

### 環境変数

#### IAMロール使用（推奨）

```bash
DATASOURCE_TYPE=s3
S3_BUCKET=company-docs-bucket
AWS_REGION=ap-northeast-1
# AWS_ACCESS_KEY_ID不要（IAMロールから自動取得）
# AWS_SECRET_ACCESS_KEY不要
```

注意:
- `start-server.sh` は現在、S3利用時に `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` の存在を必須チェックする
- IAMロールのみで運用する場合は `uv run our-doc-mcp-server --http` で直接起動する
- `.env` は `LF` 改行で保存する（`CRLF` だと `AWS_REGION` が不正になる場合がある）

#### IAMユーザー使用

```bash
DATASOURCE_TYPE=s3
S3_BUCKET=company-docs-bucket
AWS_REGION=ap-northeast-1
AWS_ACCESS_KEY_ID=AKIA...
AWS_SECRET_ACCESS_KEY=...
```

### systemd設定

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

# S3データソース設定
Environment="DATASOURCE_TYPE=s3"
Environment="S3_BUCKET=company-docs-bucket"
Environment="AWS_REGION=ap-northeast-1"

# IAMユーザー使用の場合のみ（IAMロールの場合は不要）
# EnvironmentFile=/etc/mcp/aws-credentials.env

# MCPサーバー設定
Environment="MCP_HOST=127.0.0.1"
Environment="MCP_PORT=8000"

ExecStart=/usr/local/bin/uv run our-doc-mcp-server --http
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

`/etc/mcp/aws-credentials.env`（IAMユーザー使用時のみ）:

```bash
AWS_ACCESS_KEY_ID=AKIA...
AWS_SECRET_ACCESS_KEY=...
```

権限設定:

```bash
sudo chmod 600 /etc/mcp/aws-credentials.env
sudo chown mcp:mcp /etc/mcp/aws-credentials.env
```

## 5. 動作確認

### S3接続テスト

```bash
# バケット疎通テスト
aws s3api list-objects-v2 --bucket company-docs-bucket --max-keys 5

# metadata.json取得テスト
aws s3api get-object --bucket company-docs-bucket --key metadata.json /tmp/metadata.json
```

### MCPサーバーテスト

```bash
# サーバー起動
DATASOURCE_TYPE=s3 \
S3_BUCKET=company-docs-bucket \
AWS_REGION=ap-northeast-1 \
uv run our-doc-mcp-server --http

# 別ターミナルでエンドポイント到達確認（GETは405で正常）
curl -i http://localhost:8000/mcp
```

## 6. セキュリティベストプラクティス

### 1. 最小権限の原則

- 読み取り専用アクセスのみ付与
- 必要なバケットのみアクセス許可

### 2. 認証情報の管理

- IAMロール使用を優先
- アクセスキーは環境変数またはSecrets Manager
- コードに直接書かない

### 3. 暗号化

- S3バケット暗号化を有効化（SSE-S3またはSSE-KMS）
- 転送中の暗号化（HTTPS）

### 4. アクセス制御

- パブリックアクセスをブロック
- VPCエンドポイント経由のアクセス推奨
- IP制限またはVPC制限

### 5. 監査とログ

```bash
# S3アクセスログ有効化
aws s3api put-bucket-logging \
  --bucket company-docs-bucket \
  --bucket-logging-status '{
    "LoggingEnabled": {
      "TargetBucket": "company-logs-bucket",
      "TargetPrefix": "s3-access-logs/"
    }
  }'

# CloudTrail有効化（推奨）
```

## 7. トラブルシューティング

### エラー: NoSuchBucket

```
Failed to load metadata from S3: NoSuchBucket
```

**原因**: バケット名が間違っているか、リージョンが違う

**解決策**:
```bash
# バケット存在確認
aws s3 ls s3://company-docs-bucket/

# リージョン確認
aws s3api get-bucket-location --bucket company-docs-bucket
```

### エラー: AccessDenied

```
Failed to load metadata from S3: AccessDenied
```

**原因**: IAM権限不足

**解決策**:
```bash
# IAMポリシー確認
aws iam list-attached-user-policies --user-name mcp-server-user

# バケットポリシー確認
aws s3api get-bucket-policy --bucket company-docs-bucket
```

### エラー: region_name doesn't match a supported format

```
Provided region_name 'us-east-1\r' doesn't match a supported format.
```

**原因**: `.env` が `CRLF` 改行で保存されている

**解決策**:
```bash
# LFに変換
sed -i 's/\r$//' .env
```

### エラー: Could not connect to the endpoint URL（aws s3）

```
Could not connect to the endpoint URL: "https://<bucket>.s3.<region>.amazonaws.com/..."
```

**原因**: `aws s3` 高水準コマンド固有の接続問題（環境依存）

**解決策**:
```bash
# 低水準APIで確認
aws s3api list-objects-v2 --bucket company-docs-bucket --max-keys 5
aws s3api get-object --bucket company-docs-bucket --key metadata.json /tmp/metadata.json
```

### エラー: NoSuchKey

```
Failed to load metadata from S3: NoSuchKey
```

**原因**: metadata.jsonが存在しない

**解決策**:
```bash
# ファイル存在確認
aws s3 ls s3://company-docs-bucket/metadata.json

# アップロード
aws s3 cp metadata.json s3://company-docs-bucket/
```

### 接続が遅い

**原因**: リージョンが遠い、VPCエンドポイント未使用

**解決策**:
1. 同じリージョンにMCPサーバーをデプロイ
2. VPCエンドポイント作成:

```bash
aws ec2 create-vpc-endpoint \
  --vpc-id vpc-12345678 \
  --service-name com.amazonaws.ap-northeast-1.s3 \
  --route-table-ids rtb-12345678
```

## 8. コスト最適化

### S3料金

- ストレージ: 約$0.025/GB/月（標準）
- リクエスト: GET $0.0004/1000リクエスト
- データ転送: 同一リージョン内は無料

### 推奨設定

```bash
# ライフサイクルポリシー（古いバージョン削除）
aws s3api put-bucket-lifecycle-configuration \
  --bucket company-docs-bucket \
  --lifecycle-configuration '{
    "Rules": [{
      "Id": "DeleteOldVersions",
      "Status": "Enabled",
      "NoncurrentVersionExpiration": {
        "NoncurrentDays": 90
      }
    }]
  }'

# Intelligent-Tiering（アクセス頻度に応じて自動移行）
aws s3api put-bucket-intelligent-tiering-configuration \
  --bucket company-docs-bucket \
  --id default \
  --intelligent-tiering-configuration '{
    "Id": "default",
    "Status": "Enabled",
    "Tierings": [{
      "Days": 90,
      "AccessTier": "ARCHIVE_ACCESS"
    }]
  }'
```
