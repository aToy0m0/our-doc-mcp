"""Local file system data source implementation."""

import json
from pathlib import Path
from typing import List, Optional
from loguru import logger

from our_doc_mcp_server.datasources import (
    DataSource,
    DocumentSummary,
    DocumentContent,
    register_datasource,
)


class LocalDataSource(DataSource):
    """Local file system data source.
    
    Configuration:
        path: Base directory path (required)
        metadata_file: Metadata file name (optional, default: 'metadata.json')
    """
    
    def __init__(self, config: dict):
        """Initialize local data source."""
        super().__init__(config)
        
        path = config.get('path')
        if not path:
            raise ValueError('Local path is required')
        
        self.base_path = Path(path)
        if not self.base_path.exists():
            raise ValueError(f'Path does not exist: {path}')
        
        self.metadata_file = config.get('metadata_file', 'metadata.json')
        self._metadata_cache = None
        
        logger.info(f'Local data source initialized: path={self.base_path}')
    
    async def _load_metadata(self) -> List[dict]:
        """Load metadata from local file."""
        if self._metadata_cache is not None:
            return self._metadata_cache
        
        metadata_path = self.base_path / self.metadata_file
        if not metadata_path.exists():
            logger.warning(f'Metadata file not found: {metadata_path}')
            return []
        
        try:
            with open(metadata_path, 'r', encoding='utf-8') as f:
                self._metadata_cache = json.load(f)
            logger.debug(f'Loaded metadata: {len(self._metadata_cache)} documents')
            return self._metadata_cache
        except Exception as e:
            logger.error(f'Failed to load metadata: {e}')
            return []
    
    async def search(
        self,
        query: str,
        tags: Optional[List[str]] = None,
        limit: int = 10
    ) -> List[DocumentSummary]:
        """Search documents in local file system."""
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
        
        logger.debug(f'Local search: query={query}, results={len(results)}')
        return results
    
    async def read(
        self,
        url: str,
        start_index: int = 0,
        max_length: int = 5000
    ) -> DocumentContent:
        """Read document from local file system."""
        doc_path = self.base_path / url
        
        if not doc_path.exists():
            raise ValueError(f'Document not found: {url}')
        
        try:
            with open(doc_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # メタデータから情報取得
            metadata = await self._load_metadata()
            doc_meta = next((m for m in metadata if m.get('url') == url), {})
            
            # ページネーション
            content_slice = content[start_index:start_index + max_length]
            
            if start_index + max_length < len(content):
                content_slice += f'\n\n[Truncated at {start_index + max_length}/{len(content)} characters]'
            
            return DocumentContent(
                url=url,
                title=doc_meta.get('title', doc_path.name),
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
            logger.error(f'Failed to read document: {e}')
            raise ValueError(f'Error reading document: {url}')
    
    async def list_tags(self) -> List[str]:
        """List all tags from metadata."""
        metadata = await self._load_metadata()
        tags = set()
        
        for item in metadata:
            tags.update(item.get('tags', []))
        
        return sorted(list(tags))


# Register local data source
register_datasource('local', LocalDataSource)
