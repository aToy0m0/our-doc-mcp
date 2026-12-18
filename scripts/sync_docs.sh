#!/bin/bash
# Gitリポジトリから最新ドキュメントを同期

set -e

# 設定
DOCS_REPO="${DOCS_REPO:-git@gitlab.company.com:docs/company-docs.git}"
DOCS_DIR="${DOCS_DIR:-/var/mcp/docs}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "=== Documentation Sync ==="
echo "Repository: $DOCS_REPO"
echo "Directory: $DOCS_DIR"

# ディレクトリが存在しない場合はクローン
if [ ! -d "$DOCS_DIR/.git" ]; then
    echo "Cloning repository..."
    git clone "$DOCS_REPO" "$DOCS_DIR"
else
    echo "Pulling latest changes..."
    cd "$DOCS_DIR"
    git pull origin main
fi

# メタデータ生成
echo "Generating metadata..."
python3 "$SCRIPT_DIR/generate_metadata.py" "$DOCS_DIR"

echo "✓ Sync completed successfully"
