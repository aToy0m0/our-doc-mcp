"""S3 data source implementation."""

import io
import json
import os
from typing import List, Optional
from loguru import logger

try:
    import boto3
    from botocore.exceptions import ClientError
    BOTO3_AVAILABLE = True
except ImportError:
    BOTO3_AVAILABLE = False

try:
    import docx
    DOCX_AVAILABLE = True
except ImportError:
    DOCX_AVAILABLE = False

from our_doc_mcp_server.datasources import (
    DataSource,
    DocumentSummary,
    DocumentContent,
    register_datasource,
)


class S3DataSource(DataSource):
    """S3 bucket data source.
    
    Configuration:
        bucket: S3 bucket name (required)
        prefix: Key prefix (optional, default: '')
        region: AWS region (optional, uses default)
        metadata_key: Metadata file key (optional, default: 'metadata.json')
        aws_access_key_id: AWS access key (optional, uses default credentials)
        aws_secret_access_key: AWS secret key (optional, uses default credentials)
    """
    
    def __init__(self, config: dict):
        """Initialize S3 data source."""
        super().__init__(config)
        
        if not BOTO3_AVAILABLE:
            raise ImportError('boto3 is required for S3 data source. Install with: pip install boto3')
        
        self.bucket = config.get('bucket')
        if not self.bucket:
            raise ValueError('S3 bucket name is required')
        
        self.prefix = config.get('prefix', '')
        self.metadata_key = config.get('metadata_key', 'metadata.json')
        
        # AWS認証情報（環境変数またはconfig）
        session_kwargs = {}
        if config.get('region'):
            session_kwargs['region_name'] = config['region']
        if config.get('aws_access_key_id'):
            session_kwargs['aws_access_key_id'] = config['aws_access_key_id']
        if config.get('aws_secret_access_key'):
            session_kwargs['aws_secret_access_key'] = config['aws_secret_access_key']
        
        self.s3_client = boto3.client('s3', **session_kwargs)
        self._metadata_cache = None
        
        logger.info(f'S3 data source initialized: bucket={self.bucket}, prefix={self.prefix}')
    
    async def _load_metadata(self) -> List[dict]:
        """Load metadata from S3."""
        if self._metadata_cache is not None:
            return self._metadata_cache
        
        try:
            key = f'{self.prefix}{self.metadata_key}' if self.prefix else self.metadata_key
            response = self.s3_client.get_object(Bucket=self.bucket, Key=key)
            content = response['Body'].read().decode('utf-8')
            self._metadata_cache = json.loads(content)
            logger.debug(f'Loaded metadata: {len(self._metadata_cache)} documents')
            return self._metadata_cache
        except ClientError as e:
            logger.warning(f'Failed to load metadata from S3: {e}')
            return []
    
    async def search(
        self,
        query: str,
        tags: Optional[List[str]] = None,
        limit: int = 10
    ) -> List[DocumentSummary]:
        """Search documents in S3."""
        metadata = await self._load_metadata()
        results = []
        
        # クエリをスペースで分割して各単語で検索
        query_terms = [t.lower() for t in query.split() if t.strip()]
        
        for item in metadata:
            # タグフィルタ
            if tags:
                item_tags = item.get('tags', [])
                if not any(tag in item_tags for tag in tags):
                    continue
            
            title = item.get('title', '')
            url = item.get('url', '')
            summary = item.get('summary', '')
            item_tags = item.get('tags', [])
            searchable = f'{title} {url} {summary} {" ".join(item_tags)}'.lower()
            
            # クエリが空の場合は全件返す、それ以外はいずれかの単語にマッチ
            if not query_terms or any(term in searchable for term in query_terms):
                results.append(DocumentSummary(
                    url=url,
                    title=title,
                    summary=summary,
                    tags=item.get('tags', []),
                    size=item.get('size'),
                    last_modified=item.get('updated_at'),
                ))
            
            if len(results) >= limit:
                break
        
        logger.debug(f'S3 search: query={query}, results={len(results)}')
        return results
    
    async def read(
        self,
        url: str,
        start_index: int = 0,
        max_length: int = 5000
    ) -> DocumentContent:
        """Read document from S3."""
        try:
            # URLからS3キーを構築
            key = f'{self.prefix}{url}' if self.prefix else url
            
            # S3からオブジェクト取得
            response = self.s3_client.get_object(Bucket=self.bucket, Key=key)
            raw_data = response['Body'].read()
            
            # docxファイルの場合はテキスト抽出
            if url.lower().endswith('.docx'):
                content = self._extract_docx_text(raw_data)
            else:
                content = raw_data.decode('utf-8')
            
            # メタデータから情報取得
            metadata = await self._load_metadata()
            doc_meta = next((m for m in metadata if m.get('url') == url), {})
            
            # ページネーション
            content_slice = content[start_index:start_index + max_length]
            
            # 切り詰められた場合の情報追加
            if start_index + max_length < len(content):
                content_slice += f'\n\n[Truncated at {start_index + max_length}/{len(content)} characters]'
            
            return DocumentContent(
                url=url,
                title=doc_meta.get('title', url),
                content=content_slice,
                tags=doc_meta.get('tags', []),
                metadata={
                    'size': len(content),
                    'start_index': start_index,
                    'returned_length': len(content_slice),
                    'total_length': len(content),
                    'last_modified': response.get('LastModified', '').isoformat() if response.get('LastModified') else None,
                }
            )
        
        except ClientError as e:
            logger.error(f'Failed to read document from S3: {e}')
            raise ValueError(f'Document not found: {url}')
    
    def _extract_docx_text(self, raw_data: bytes) -> str:
        """docxファイルからテキストを抽出."""
        if not DOCX_AVAILABLE:
            return '[Error: python-docx is not installed. Install with: uv pip install python-docx]'
        
        try:
            doc = docx.Document(io.BytesIO(raw_data))
            paragraphs = []
            for para in doc.paragraphs:
                text = para.text.strip()
                if text:
                    paragraphs.append(text)
            
            # テーブルからもテキスト抽出
            for table in doc.tables:
                for row in table.rows:
                    cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                    if cells:
                        paragraphs.append(' | '.join(cells))
            
            return '\n\n'.join(paragraphs)
        except Exception as e:
            logger.error(f'Failed to extract text from docx: {e}')
            return f'[Error extracting docx content: {e}]'
    
    async def list_tags(self) -> List[str]:
        """List all tags from metadata."""
        metadata = await self._load_metadata()
        tags = set()
        
        for item in metadata:
            tags.update(item.get('tags', []))
        
        return sorted(list(tags))


# Register S3 data source
if BOTO3_AVAILABLE:
    register_datasource('s3', S3DataSource)
