#!/bin/bash
# MCPサーバー起動スクリプト

set -e

cd "$(dirname "$0")"

# .envファイルの存在確認
if [ ! -f .env ]; then
    echo "Error: .env file not found"
    echo "Please create .env file from .env.example:"
    echo "  cp .env.example .env"
    echo "  # Edit .env with your credentials"
    exit 1
fi

# .envファイル読み込み
echo "Loading environment variables from .env..."
export $(cat .env | grep -v '^#' | grep -v '^$' | xargs)

# 必須環境変数チェック
if [ -z "$DATASOURCE_TYPE" ]; then
    echo "Error: DATASOURCE_TYPE is not set in .env"
    exit 1
fi

# データソース別の依存関係チェック
if [ "$DATASOURCE_TYPE" = "s3" ]; then
    if [ -z "$S3_BUCKET" ]; then
        echo "Error: S3_BUCKET is not set in .env"
        exit 1
    fi
    if [ -z "$AWS_ACCESS_KEY_ID" ]; then
        echo "Error: AWS_ACCESS_KEY_ID is not set in .env"
        exit 1
    fi
    if [ -z "$AWS_SECRET_ACCESS_KEY" ]; then
        echo "Error: AWS_SECRET_ACCESS_KEY is not set in .env"
        exit 1
    fi
    
    # boto3インストール確認・自動インストール
    if ! uv run python -c "import boto3" 2>/dev/null; then
        echo "Installing S3 dependencies..."
        uv sync --extra s3
    fi
elif [ "$DATASOURCE_TYPE" = "sharepoint" ]; then
    # office365インストール確認・自動インストール
    if ! uv run python -c "import office365" 2>/dev/null; then
        echo "Installing SharePoint dependencies..."
        uv sync --extra sharepoint
    fi
fi

echo "Starting MCP Server..."
echo "  Data source: $DATASOURCE_TYPE"
if [ "$DATASOURCE_TYPE" = "s3" ]; then
    echo "  S3 Bucket: $S3_BUCKET"
    echo "  AWS Region: ${AWS_REGION:-default}"
fi
echo "  Host: ${MCP_HOST:-127.0.0.1}"
echo "  Port: ${MCP_PORT:-8000}"
echo ""

# サーバー起動
uv run our-doc-mcp-server --http
