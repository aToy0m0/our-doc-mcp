"""Data source plugins for documentation retrieval."""

from abc import ABC, abstractmethod
from typing import List, Optional
from pydantic import BaseModel


class DocumentSummary(BaseModel):
    """Document summary for search results."""
    
    url: str
    title: str
    summary: Optional[str] = None
    tags: List[str] = []
    size: Optional[int] = None
    last_modified: Optional[str] = None


class DocumentContent(BaseModel):
    """Full document content."""
    
    url: str
    title: str
    content: str
    tags: List[str] = []
    metadata: dict = {}


class DataSource(ABC):
    """Abstract base class for data sources."""
    
    def __init__(self, config: dict):
        """Initialize data source with configuration.
        
        Args:
            config: Data source specific configuration
        """
        self.config = config
    
    @abstractmethod
    async def search(
        self,
        query: str,
        tags: Optional[List[str]] = None,
        limit: int = 10
    ) -> List[DocumentSummary]:
        """Search documents and return summaries.
        
        Args:
            query: Search query
            tags: Filter by tags
            limit: Maximum results
        
        Returns:
            List of document summaries
        """
        pass
    
    @abstractmethod
    async def read(
        self,
        url: str,
        start_index: int = 0,
        max_length: int = 5000
    ) -> DocumentContent:
        """Read full document content.
        
        Args:
            url: Document identifier/URL
            start_index: Start position for pagination
            max_length: Maximum content length
        
        Returns:
            Document content
        """
        pass
    
    @abstractmethod
    async def list_tags(self) -> List[str]:
        """List all available tags.
        
        Returns:
            List of tags
        """
        pass


# Data source registry
_datasources = {}


def register_datasource(name: str, datasource_class: type):
    """Register a data source plugin.
    
    Args:
        name: Data source name
        datasource_class: DataSource subclass
    """
    _datasources[name] = datasource_class


def get_datasource(name: str, config: dict) -> DataSource:
    """Get data source instance.
    
    Args:
        name: Data source name
        config: Configuration dict
    
    Returns:
        DataSource instance
    
    Raises:
        ValueError: If data source not found
    """
    if name not in _datasources:
        raise ValueError(f'Data source not found: {name}')
    
    return _datasources[name](config)


def list_datasources() -> List[str]:
    """List available data sources.
    
    Returns:
        List of data source names
    """
    return list(_datasources.keys())
