"""Pydantic schemas for RAG (Retrieval-Augmented Generation) functionality."""

from datetime import datetime
from typing import List, Optional, Dict, Any, Union
from pydantic import BaseModel, Field, ConfigDict
from enum import Enum


class FileType(str, Enum):
    """Supported file types for document upload."""
    PDF = "pdf"
    DOCX = "docx"
    TXT = "txt"


class DocumentStatus(str, Enum):
    """Document processing status."""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class ChunkType(str, Enum):
    """Type of content chunk."""
    DOCUMENT = "document"
    CONVERSATION = "conversation"


# Request/Response Schemas

class DocumentUploadRequest(BaseModel):
    """Request schema for document upload."""
    model_config = ConfigDict(from_attributes=True)
    
    metadata: Optional[Dict[str, Any]] = Field(default=None, description="Additional metadata for the document")


class DocumentUploadResponse(BaseModel):
    """Response schema for document upload."""
    model_config = ConfigDict(from_attributes=True)
    
    id: int
    filename: str
    original_filename: str
    file_type: FileType
    file_size: int
    upload_date: datetime
    status: DocumentStatus


class DocumentInfo(BaseModel):
    """Schema for document information."""
    model_config = ConfigDict(from_attributes=True)
    
    id: int
    filename: str
    original_filename: str
    file_type: FileType
    file_size: int
    upload_date: datetime
    content_hash: str
    metadata: Optional[Dict[str, Any]] = None
    is_processed: bool
    processing_error: Optional[str] = None
    chunk_count: Optional[int] = None


class DocumentListResponse(BaseModel):
    """Response schema for listing documents."""
    documents: List[DocumentInfo]
    total_count: int
    total_size_bytes: int


class ChunkInfo(BaseModel):
    """Schema for chunk information."""
    model_config = ConfigDict(from_attributes=True)
    
    id: int
    chunk_type: ChunkType
    content: str
    token_count: int
    metadata: Optional[Dict[str, Any]] = None
    created_at: datetime
    
    # Document-specific fields
    document_id: Optional[int] = None
    chunk_index: Optional[int] = None
    start_position: Optional[int] = None
    end_position: Optional[int] = None
    
    # Conversation-specific fields
    session_id: Optional[str] = None
    message_ids: Optional[List[int]] = None
    start_timestamp: Optional[datetime] = None
    end_timestamp: Optional[datetime] = None


class SearchRequest(BaseModel):
    """Request schema for semantic search."""
    query: str = Field(..., min_length=1, max_length=1000, description="Search query")
    limit: int = Field(default=10, ge=1, le=50, description="Maximum number of results")
    chunk_types: Optional[List[ChunkType]] = Field(default=None, description="Types of chunks to search")
    document_ids: Optional[List[int]] = Field(default=None, description="Specific document IDs to search")
    session_ids: Optional[List[str]] = Field(default=None, description="Specific conversation session IDs to search")
    min_similarity: float = Field(default=0.3, ge=0.0, le=1.0, description="Minimum similarity threshold")


class SearchResult(BaseModel):
    """Schema for search result."""
    model_config = ConfigDict(from_attributes=True)
    
    chunk_id: int
    chunk_type: ChunkType
    content: str
    similarity_score: float
    metadata: Optional[Dict[str, Any]] = None
    
    # Source information
    source_info: Dict[str, Any]  # Document name, conversation date, etc.
    
    # Highlighting/context
    highlighted_content: Optional[str] = None
    context_before: Optional[str] = None
    context_after: Optional[str] = None


class SearchResponse(BaseModel):
    """Response schema for semantic search."""
    results: List[SearchResult]
    query: str
    total_results: int
    search_time_ms: float
    embedding_time_ms: Optional[float] = None
    retrieval_time_ms: Optional[float] = None


class RAGContextRequest(BaseModel):
    """Request schema for RAG context generation."""
    query: str = Field(..., min_length=1, max_length=1000)
    max_context_length: int = Field(default=4000, ge=500, le=8000, description="Maximum context length in tokens")
    include_sources: bool = Field(default=True, description="Include source citations in response")
    search_params: Optional[SearchRequest] = Field(default=None, description="Custom search parameters")


class RAGContext(BaseModel):
    """Schema for RAG context."""
    context: str
    sources: List[SearchResult]
    total_tokens: int
    truncated: bool


class RAGContextResponse(BaseModel):
    """Response schema for RAG context generation."""
    rag_context: RAGContext
    search_response: SearchResponse


# Processing Schemas

class DocumentProcessingRequest(BaseModel):
    """Request schema for document processing."""
    document_id: int
    chunk_size: int = Field(default=1000, ge=100, le=4000, description="Target chunk size in tokens")
    chunk_overlap: int = Field(default=200, ge=0, le=1000, description="Overlap between chunks in tokens")
    force_reprocess: bool = Field(default=False, description="Force reprocessing even if already processed")


class ConversationProcessingRequest(BaseModel):
    """Request schema for conversation processing."""
    session_id: str
    chunk_size: int = Field(default=1500, ge=200, le=4000, description="Target chunk size in tokens")
    force_reprocess: bool = Field(default=False, description="Force reprocessing")


class ProcessingStatus(BaseModel):
    """Schema for processing status."""
    status: DocumentStatus
    progress_percent: Optional[float] = None
    chunks_created: Optional[int] = None
    error_message: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


# Statistics Schemas

class RAGStats(BaseModel):
    """Schema for RAG system statistics."""
    total_documents: int
    total_document_chunks: int
    total_conversation_chunks: int
    total_storage_size_bytes: int
    processed_documents: int
    failed_documents: int
    average_chunk_size: float
    most_recent_upload: Optional[datetime] = None
    most_recent_processing: Optional[datetime] = None


# Configuration Schemas

class EmbeddingConfig(BaseModel):
    """Configuration for embedding generation."""
    model_name: str = Field(default="all-MiniLM-L6-v2", description="Sentence transformer model name")
    batch_size: int = Field(default=32, ge=1, le=128, description="Batch size for embedding generation")
    max_sequence_length: int = Field(default=512, ge=128, le=1024, description="Maximum sequence length")
    normalize_embeddings: bool = Field(default=True, description="Normalize embeddings to unit length")


class VectorStoreConfig(BaseModel):
    """Configuration for vector storage."""
    collection_name: str = Field(default="knowledge_base", description="ChromaDB collection name")
    distance_metric: str = Field(default="cosine", description="Distance metric for similarity search")
    persist_directory: str = Field(default="./data/chroma_db", description="Directory for persistent storage")

