"""Custom documentation MCP server implementation."""

import json
import os
from typing import List, Optional

from loguru import logger
from mcp.server.fastmcp import Context, FastMCP
from pydantic import Field

from our_doc_mcp_server.models import (
    RecommendationResult,
    SearchResponse,
    SearchResult,
)
from our_doc_mcp_server.datasources import get_datasource, list_datasources


# データソース設定を環境変数から読み込み
def load_datasource_config() -> dict:
    """Load data source configuration from environment.
    
    .envファイルがある場合は自動的に読み込む
    """
    # .envファイルの読み込み
    env_file = os.path.join(os.path.dirname(__file__), '..', '.env')
    if os.path.exists(env_file):
        logger.info(f'Loading environment variables from {env_file}')
        with open(env_file, 'r') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#'):
                    if '=' in line:
                        key, value = line.split('=', 1)
                        os.environ[key.strip()] = value.strip()
    
    datasource_type = os.getenv('DATASOURCE_TYPE', 'local')
    
    if datasource_type == 's3':
        return {
            'type': 's3',
            'config': {
                'bucket': os.getenv('S3_BUCKET'),
                'prefix': os.getenv('S3_PREFIX', ''),
                'region': os.getenv('AWS_REGION'),
                'metadata_key': os.getenv('S3_METADATA_KEY', 'metadata.json'),
                'aws_access_key_id': os.getenv('AWS_ACCESS_KEY_ID'),
                'aws_secret_access_key': os.getenv('AWS_SECRET_ACCESS_KEY'),
            }
        }
    elif datasource_type == 'sharepoint':
        return {
            'type': 'sharepoint',
            'config': {
                'site_url': os.getenv('SHAREPOINT_SITE_URL'),
                'client_id': os.getenv('SHAREPOINT_CLIENT_ID'),
                'client_secret': os.getenv('SHAREPOINT_CLIENT_SECRET'),
                'document_library': os.getenv('SHAREPOINT_LIBRARY', 'Shared Documents'),
                'metadata_file': os.getenv('SHAREPOINT_METADATA_FILE', 'metadata.json'),
            }
        }
    else:  # local
        return {
            'type': 'local',
            'config': {
                'path': os.getenv('DOC_STORAGE_PATH', './docs'),
                'metadata_file': os.getenv('METADATA_FILE', 'metadata.json'),
            }
        }


# データソースプラグインを読み込み
from our_doc_mcp_server.datasources import local, s3, sharepoint

# データソース初期化
datasource_config = load_datasource_config()
try:
    datasource = get_datasource(datasource_config['type'], datasource_config['config'])
    logger.info(f"Data source initialized: {datasource_config['type']}")
except Exception as e:
    logger.error(f"Failed to initialize data source: {e}")
    raise


mcp = FastMCP(
    'our-doc-mcp-server',
    instructions="""
    # Custom Documentation MCP Server

    企業向けドキュメント管理MCPサーバー

    ## 機能

    - search_documentation: ドキュメントを検索（メタデータと概要のみ）
    - read_documentation: ドキュメントの詳細を読み込み
    - recommend: 関連ドキュメントを推薦
    - get_available_tags: 利用可能なタグ一覧を取得

    ## データソース

    - S3: AWS S3バケット
    - SharePoint: Microsoft SharePoint
    - Local: ローカルファイルシステム

    ## ベストプラクティス

    - 検索で概要を確認してから詳細を読み込む
    - 長いドキュメントは複数回に分けて読み込む
    - タグを活用してドキュメントを分類
    """,
    host=os.getenv('MCP_HOST', '127.0.0.1'),
    port=int(os.getenv('MCP_PORT', '8000')),
    stateless_http=True,
    json_response=True,
)


@mcp.tool()
async def search_documentation(
    ctx: Context,
    search_phrase: str = Field(description='検索フレーズ'),
    tags: Optional[List[str]] = Field(
        default=None,
        description='タグでフィルタリング',
    ),
    limit: int = Field(
        default=10,
        description='返す最大結果数',
        ge=1,
        le=50,
    ),
) -> SearchResponse:
    """ドキュメントを検索（メタデータと概要のみ）.
    
    このツールは検索結果のメタデータと概要のみを返す。
    詳細な内容を読むには read_documentation を使用する。

    Args:
        ctx: MCPコンテキスト
        search_phrase: 検索フレーズ
        tags: タグフィルタ
        limit: 最大結果数

    Returns:
        検索結果（メタデータと概要）
    """
    logger.debug(f'Searching documentation for: {search_phrase}')
    
    try:
        summaries = await datasource.search(search_phrase, tags, limit)
        
        results = [
            SearchResult(
                rank_order=i + 1,
                url=summary.url,
                title=summary.title,
                context=summary.summary,
                tags=summary.tags,
            )
            for i, summary in enumerate(summaries)
        ]
        
        logger.debug(f'Found {len(results)} results')
        return SearchResponse(search_results=results, total_count=len(results))
    
    except Exception as e:
        logger.error(f'Search failed: {e}')
        await ctx.error(str(e))
        return SearchResponse(search_results=[], total_count=0)


@mcp.tool()
async def read_documentation(
    ctx: Context,
    url: str = Field(description='ドキュメントのURL/パス'),
    max_length: int = Field(
        default=5000,
        description='返す最大文字数',
        gt=0,
        lt=1000000,
    ),
    start_index: int = Field(
        default=0,
        description='開始位置（ページネーション用）',
        ge=0,
    ),
) -> str:
    """ドキュメントの詳細内容を読み込む.
    
    search_documentation で見つけたドキュメントの詳細を読み込む。
    長いドキュメントは start_index を使って複数回に分けて読み込む。

    Args:
        ctx: MCPコンテキスト
        url: ドキュメントのURL/パス
        max_length: 返す最大文字数
        start_index: 開始位置

    Returns:
        ドキュメントの詳細内容
    """
    logger.debug(f'Reading documentation: {url}')
    
    try:
        doc_content = await datasource.read(url, start_index, max_length)
        
        result = f'# {doc_content.title}\n\n'
        
        if doc_content.tags:
            result += f'**Tags**: {", ".join(doc_content.tags)}\n\n'
        
        result += doc_content.content
        
        # メタデータ情報を追加
        if doc_content.metadata:
            meta = doc_content.metadata
            if meta.get('total_length'):
                result += f'\n\n---\n'
                result += f'Document info: {meta.get("returned_length")}/{meta.get("total_length")} characters'
                if meta.get('start_index', 0) > 0:
                    result += f' (starting at {meta.get("start_index")})'
        
        return result
    
    except Exception as e:
        error_msg = f'Error reading document: {str(e)}'
        logger.error(error_msg)
        await ctx.error(error_msg)
        return f'Error: {error_msg}'


@mcp.tool()
async def recommend(
    ctx: Context,
    url: str = Field(description='ドキュメントのURL/パス'),
    limit: int = Field(default=5, description='推薦数', ge=1, le=20),
) -> List[RecommendationResult]:
    """関連ドキュメントを推薦.

    Args:
        ctx: MCPコンテキスト
        url: 基準となるドキュメントのURL/パス
        limit: 推薦数

    Returns:
        推薦結果のリスト
    """
    logger.debug(f'Getting recommendations for: {url}')
    
    try:
        # 現在のドキュメントを読み込んでタグを取得
        doc_content = await datasource.read(url, 0, 100)  # タグ取得のみ
        base_tags = set(doc_content.tags)
        
        if not base_tags:
            logger.warning(f'No tags found for document: {url}')
            return []
        
        # 全ドキュメントを検索して共通タグを持つものを探す
        all_summaries = await datasource.search('', None, 100)  # 全件取得
        
        recommendations = []
        for summary in all_summaries:
            if summary.url == url:
                continue
            
            # 共通タグの数を計算
            common_tags = base_tags & set(summary.tags)
            if common_tags:
                recommendations.append(
                    (
                        len(common_tags),
                        RecommendationResult(
                            url=summary.url,
                            title=summary.title,
                            context=f'Common tags: {", ".join(common_tags)}',
                            tags=summary.tags,
                        ),
                    )
                )
        
        # 共通タグ数でソート
        recommendations.sort(key=lambda x: x[0], reverse=True)
        results = [rec[1] for rec in recommendations[:limit]]
        
        logger.debug(f'Found {len(results)} recommendations')
        return results
    
    except Exception as e:
        logger.error(f'Recommendation failed: {e}')
        await ctx.error(str(e))
        return []


@mcp.tool()
async def get_available_tags(ctx: Context) -> str:
    """利用可能なタグ一覧を取得.

    Args:
        ctx: MCPコンテキスト

    Returns:
        タグ一覧のJSON文字列
    """
    logger.debug('Getting available tags')
    
    try:
        tags = await datasource.list_tags()
        
        result = {
            'datasource': datasource_config['type'],
            'available_tags': tags,
            'total_tags': len(tags),
        }
        
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    except Exception as e:
        logger.error(f'Failed to get tags: {e}')
        await ctx.error(str(e))
        return json.dumps({'error': str(e)}, ensure_ascii=False)


def main():
    """MCPサーバーを起動."""
    import sys
    
    logger.info('Starting Custom Documentation MCP Server')
    logger.info(f'Data source: {datasource_config["type"]}')
    
    # Check for --http flag
    if '--http' in sys.argv:
        logger.info(f'Starting Streamable HTTP server on {mcp.settings.host}:{mcp.settings.port}')
        mcp.run(transport='streamable-http')
    else:
        # Default: stdio transport
        logger.info('Starting stdio transport')
        mcp.run()


if __name__ == '__main__':
    main()
