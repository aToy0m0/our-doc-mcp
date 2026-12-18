"""Data models for custom documentation MCP server."""

from pydantic import BaseModel
from typing import List, Optional


class SearchResult(BaseModel):
    """Search result from documentation."""

    rank_order: int
    url: str
    title: str
    context: Optional[str] = None
    tags: Optional[List[str]] = None


class SearchResponse(BaseModel):
    """Complete search response."""

    search_results: List[SearchResult]
    total_count: int


class RecommendationResult(BaseModel):
    """Recommendation result."""

    url: str
    title: str
    context: Optional[str] = None
    tags: Optional[List[str]] = None


class DocumentMetadata(BaseModel):
    """Document metadata."""

    url: str
    title: str
    tags: List[str]
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
