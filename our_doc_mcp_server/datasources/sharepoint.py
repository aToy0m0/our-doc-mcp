"""SharePoint data source implementation."""

import json
from typing import List, Optional
from loguru import logger

try:
    from office365.runtime.auth.client_credential import ClientCredential
    from office365.sharepoint.client_context import ClientContext
    from office365.sharepoint.files.file import File
    OFFICE365_AVAILABLE = True
except ImportError:
    OFFICE365_AVAILABLE = False
    # SharePoint未使用時はログ出力しない

from our_doc_mcp_server.datasources import (
    DataSource,
    DocumentSummary,
    DocumentContent,
    register_datasource,
)


class SharePointDataSource(DataSource):
    """SharePoint data source.
    
    Configuration:
        site_url: SharePoint site URL (required)
        client_id: Azure AD app client ID (required)
        client_secret: Azure AD app client secret (required)
        document_library: Document library name (optional, default: 'Shared Documents')
        metadata_file: Metadata file path in SharePoint (optional, default: 'metadata.json')
    """
    
    def __init__(self, config: dict):
        """Initialize SharePoint data source."""
        super().__init__(config)
        
        if not OFFICE365_AVAILABLE:
            raise ImportError(
                'office365-rest-python-client is required for SharePoint data source. '
                'Install with: pip install Office365-REST-Python-Client'
            )
        
        self.site_url = config.get('site_url')
        if not self.site_url:
            raise ValueError('SharePoint site_url is required')
        
        client_id = config.get('client_id')
        client_secret = config.get('client_secret')
        if not client_id or not client_secret:
            raise ValueError('SharePoint client_id and client_secret are required')
        
        self.document_library = config.get('document_library', 'Shared Documents')
        self.metadata_file = config.get('metadata_file', 'metadata.json')
        
        # SharePoint認証
        credentials = ClientCredential(client_id, client_secret)
        self.ctx = ClientContext(self.site_url).with_credentials(credentials)
        self._metadata_cache = None
        
        logger.info(f'SharePoint data source initialized: site={self.site_url}')
    
    async def _load_metadata(self) -> List[dict]:
        """Load metadata from SharePoint."""
        if self._metadata_cache is not None:
            return self._metadata_cache
        
        try:
            # メタデータファイルを取得
            file_url = f'/sites/{self.document_library}/{self.metadata_file}'
            file = self.ctx.web.get_file_by_server_relative_url(file_url)
            content = file.read()
            self.ctx.execute_query()
            
            self._metadata_cache = json.loads(content.decode('utf-8'))
            logger.debug(f'Loaded metadata: {len(self._metadata_cache)} documents')
            return self._metadata_cache
        except Exception as e:
            logger.warning(f'Failed to load metadata from SharePoint: {e}')
            return []
    
    async def search(
        self,
        query: str,
        tags: Optional[List[str]] = None,
        limit: int = 10
    ) -> List[DocumentSummary]:
        """Search documents in SharePoint."""
        metadata = await self._load_metadata()
        results = []
        
        query_lower = query.lower()
        
        for item in metadata:
            # タグフィルタ
            if tags:
                item_tags = item.get('tags', [])
                if not any(tag in item_tags for tag in tags):
                    continue
            
            # 検索
            title = item.get('title', '')
            url = item.get('url', '')
            summary = item.get('summary', '')
            
            if (query_lower in title.lower() or 
                query_lower in url.lower() or 
                query_lower in summary.lower()):
                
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
        
        logger.debug(f'SharePoint search: query={query}, results={len(results)}')
        return results
    
    async def read(
        self,
        url: str,
        start_index: int = 0,
        max_length: int = 5000
    ) -> DocumentContent:
        """Read document from SharePoint."""
        try:
            # SharePointからファイル取得
            file_url = f'/sites/{self.document_library}/{url}'
            file = self.ctx.web.get_file_by_server_relative_url(file_url)
            content_bytes = file.read()
            self.ctx.execute_query()
            
            content = content_bytes.decode('utf-8')
            
            # メタデータから情報取得
            metadata = await self._load_metadata()
            doc_meta = next((m for m in metadata if m.get('url') == url), {})
            
            # ページネーション
            content_slice = content[start_index:start_index + max_length]
            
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
                }
            )
        
        except Exception as e:
            logger.error(f'Failed to read document from SharePoint: {e}')
            raise ValueError(f'Document not found: {url}')
    
    async def list_tags(self) -> List[str]:
        """List all tags from metadata."""
        metadata = await self._load_metadata()
        tags = set()
        
        for item in metadata:
            tags.update(item.get('tags', []))
        
        return sorted(list(tags))


# Register SharePoint data source
if OFFICE365_AVAILABLE:
    register_datasource('sharepoint', SharePointDataSource)
