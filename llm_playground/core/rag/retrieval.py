"""Retrieval service that combines embeddings and vector store for semantic search."""

import logging
import time
from typing import List, Dict, Any, Optional
import asyncio

from .embeddings import EmbeddingService
from .vector_store import VectorStore, SearchResult as VectorSearchResult
from ...models.rag_schemas import (
    SearchRequest, SearchResult, SearchResponse, ChunkType,
    RAGContextRequest, RAGContext, RAGContextResponse
)

logger = logging.getLogger(__name__)


class RetrievalService:
    """Service for semantic retrieval combining embeddings and vector storage."""
    
    def __init__(self, embedding_service: EmbeddingService, vector_store: VectorStore):
        """Initialize the retrieval service.
        
        Args:
            embedding_service: Service for generating embeddings
            vector_store: Vector storage for similarity search
        """
        self.embedding_service = embedding_service
        self.vector_store = vector_store
        logger.info("Initialized RetrievalService")
    
    async def initialize(self) -> None:
        """Initialize the retrieval service components."""
        logger.info("Initializing retrieval service components")
        
        # Initialize both services
        await asyncio.gather(
            self.embedding_service.initialize(),
            self.vector_store.initialize()
        )
        
        logger.info("Retrieval service initialized successfully")
    
    async def search(self, request: SearchRequest) -> SearchResponse:
        """Perform semantic search based on the request.
        
        Args:
            request: Search request parameters
            
        Returns:
            Search response with results and timing information
        """
        logger.info(f"Processing search query: '{request.query[:50]}...'")
        start_time = time.time()
        
        try:
            # Generate embedding for query
            embedding_start = time.time()
            query_embedding = await self.embedding_service.generate_embedding(request.query)
            embedding_time = (time.time() - embedding_start) * 1000  # Convert to ms
            
            # Build metadata filter
            where_filter = self._build_where_filter(request)
            
            # Search vector store
            retrieval_start = time.time()
            vector_results = await self.vector_store.search(
                query_embedding=query_embedding,
                limit=request.limit,
                where=where_filter,
                min_similarity=request.min_similarity
            )
            retrieval_time = (time.time() - retrieval_start) * 1000  # Convert to ms
            
            # Convert to search results with enhanced metadata
            search_results = []
            for vector_result in vector_results:
                search_result = await self._create_search_result(vector_result, request.query)
                search_results.append(search_result)
            
            total_time = (time.time() - start_time) * 1000
            
            response = SearchResponse(
                results=search_results,
                query=request.query,
                total_results=len(search_results),
                search_time_ms=total_time,
                embedding_time_ms=embedding_time,
                retrieval_time_ms=retrieval_time
            )
            
            logger.info(f"Search completed: {len(search_results)} results in {total_time:.1f}ms")
            return response
            
        except Exception as e:
            logger.error(f"Search failed: {e}")
            raise
    
    def _build_where_filter(self, request: SearchRequest) -> Optional[Dict[str, Any]]:
        """Build metadata filter for vector search.
        
        Args:
            request: Search request with filter parameters
            
        Returns:
            ChromaDB where filter or None
        """
        filters = []
        
        # Filter by chunk types
        if request.chunk_types:
            chunk_type_values = [ct.value for ct in request.chunk_types]
            if len(chunk_type_values) == 1:
                filters.append({"chunk_type": {"$eq": chunk_type_values[0]}})
            else:
                filters.append({"chunk_type": {"$in": chunk_type_values}})
        
        # Filter by document IDs
        if request.document_ids:
            if len(request.document_ids) == 1:
                filters.append({"document_id": {"$eq": request.document_ids[0]}})
            else:
                filters.append({"document_id": {"$in": request.document_ids}})
        
        # Filter by session IDs
        if request.session_ids:
            if len(request.session_ids) == 1:
                filters.append({"session_id": {"$eq": request.session_ids[0]}})
            else:
                filters.append({"session_id": {"$in": request.session_ids}})
        
        # Combine filters with AND logic
        if not filters:
            return None
        elif len(filters) == 1:
            return filters[0]
        else:
            return {"$and": filters}
    
    async def _create_search_result(
        self, 
        vector_result: VectorSearchResult, 
        query: str
    ) -> SearchResult:
        """Create a SearchResult from VectorSearchResult with enhanced metadata.
        
        Args:
            vector_result: Result from vector store
            query: Original search query
            
        Returns:
            Enhanced SearchResult
        """
        metadata = vector_result.metadata or {}
        
        # Determine chunk type
        chunk_type_str = metadata.get("chunk_type", "document")
        try:
            chunk_type = ChunkType(chunk_type_str)
        except ValueError:
            chunk_type = ChunkType.DOCUMENT
        
        # Build source information
        source_info = self._build_source_info(metadata, chunk_type)
        
        # Generate highlighted content (simple keyword highlighting)
        highlighted_content = self._highlight_content(vector_result.content, query)
        
        return SearchResult(
            chunk_id=int(vector_result.chunk_id) if vector_result.chunk_id.isdigit() else hash(vector_result.chunk_id),
            chunk_type=chunk_type,
            content=vector_result.content,
            similarity_score=vector_result.similarity_score,
            metadata=metadata,
            source_info=source_info,
            highlighted_content=highlighted_content
        )
    
    def _build_source_info(self, metadata: Dict[str, Any], chunk_type: ChunkType) -> Dict[str, Any]:
        """Build source information for search result.
        
        Args:
            metadata: Chunk metadata
            chunk_type: Type of chunk
            
        Returns:
            Source information dictionary
        """
        source_info = {"type": chunk_type.value}
        
        if chunk_type == ChunkType.DOCUMENT:
            source_info.update({
                "document_id": metadata.get("document_id"),
                "filename": metadata.get("filename", "Unknown Document"),
                "file_type": metadata.get("file_type"),
                "chunk_index": metadata.get("chunk_index"),
                "page": metadata.get("page"),
                "paragraph": metadata.get("paragraph")
            })
        elif chunk_type == ChunkType.CONVERSATION:
            source_info.update({
                "session_id": metadata.get("session_id"),
                "conversation_date": metadata.get("start_timestamp"),
                "message_count": len(metadata.get("message_ids", [])),
                "participants": metadata.get("participants", ["user", "assistant"])
            })
        
        return source_info
    
    def _highlight_content(self, content: str, query: str) -> str:
        """Add simple highlighting to content based on query terms.
        
        Args:
            content: Content to highlight
            query: Search query
            
        Returns:
            Content with highlighted terms
        """
        # Simple keyword highlighting (case-insensitive)
        import re
        
        # Extract meaningful words from query (ignore common words)
        stop_words = {"the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for", "of", "with", "by"}
        query_words = [word.strip().lower() for word in re.split(r'[^\w]+', query) 
                      if len(word.strip()) > 2 and word.strip().lower() not in stop_words]
        
        highlighted = content
        for word in query_words:
            if word:
                # Use case-insensitive replacement with **bold** markers
                pattern = re.compile(re.escape(word), re.IGNORECASE)
                highlighted = pattern.sub(f"**{word}**", highlighted)
        
        return highlighted
    
    async def generate_rag_context(self, request: RAGContextRequest) -> RAGContextResponse:
        """Generate RAG context for a query.
        
        Args:
            request: RAG context request
            
        Returns:
            RAG context response with search results and formatted context
        """
        logger.info(f"Generating RAG context for: '{request.query[:50]}...'")
        
        # Use custom search params or create default ones
        search_request = request.search_params or SearchRequest(
            query=request.query,
            limit=min(20, request.max_context_length // 200),  # Estimate chunks needed
            min_similarity=0.3
        )
        
        # Perform search
        search_response = await self.search(search_request)
        
        # Build context from results
        context_parts = []
        total_tokens = 0
        included_sources = []
        truncated = False
        
        for result in search_response.results:
            # Estimate token count for this chunk
            chunk_tokens = len(result.content) // 4  # Rough approximation
            
            # Check if adding this chunk would exceed limit
            if total_tokens + chunk_tokens > request.max_context_length:
                truncated = True
                break
            
            # Add source citation if requested
            if request.include_sources:
                source_citation = self._create_source_citation(result)
                context_parts.append(f"[Source: {source_citation}]")
                context_parts.append(result.content)
                context_parts.append("")  # Empty line for separation
            else:
                context_parts.append(result.content)
                context_parts.append("")
            
            total_tokens += chunk_tokens
            included_sources.append(result)
        
        # Combine context
        context = "\n".join(context_parts).strip()
        
        rag_context = RAGContext(
            context=context,
            sources=included_sources,
            total_tokens=total_tokens,
            truncated=truncated
        )
        
        response = RAGContextResponse(
            rag_context=rag_context,
            search_response=search_response
        )
        
        logger.info(f"Generated RAG context: {total_tokens} tokens, {len(included_sources)} sources")
        return response
    
    def _create_source_citation(self, result: SearchResult) -> str:
        """Create a source citation string for a search result.
        
        Args:
            result: Search result
            
        Returns:
            Citation string
        """
        if result.chunk_type == ChunkType.DOCUMENT:
            filename = result.source_info.get("filename", "Unknown")
            page = result.source_info.get("page")
            if page:
                return f"{filename}, page {page}"
            else:
                return filename
        elif result.chunk_type == ChunkType.CONVERSATION:
            date = result.source_info.get("conversation_date", "Unknown date")
            if isinstance(date, str):
                # Try to format date nicely
                try:
                    from datetime import datetime
                    dt = datetime.fromisoformat(date.replace('Z', '+00:00'))
                    date_str = dt.strftime("%Y-%m-%d")
                except:
                    date_str = date
            else:
                date_str = str(date)
            return f"Conversation from {date_str}"
        else:
            return "Unknown source"
    
    async def get_retrieval_stats(self) -> Dict[str, Any]:
        """Get statistics about the retrieval system.
        
        Returns:
            Dictionary with retrieval system statistics
        """
        try:
            # Get vector store stats
            vector_count = await self.vector_store.get_count()
            vector_info = self.vector_store.get_store_info()
            
            # Get embedding model stats
            embedding_info = self.embedding_service.get_model_info()
            
            stats = {
                "vector_store": {
                    "total_chunks": vector_count,
                    "collection_name": vector_info.get("collection_name"),
                    "distance_metric": vector_info.get("distance_metric")
                },
                "embedding_service": {
                    "model_name": embedding_info.get("model_name"),
                    "embedding_dimension": embedding_info.get("embedding_dimension"),
                    "is_initialized": embedding_info.get("is_initialized")
                }
            }
            
            return stats
            
        except Exception as e:
            logger.error(f"Failed to get retrieval stats: {e}")
            return {}
    
    async def close(self) -> None:
        """Clean up resources."""
        logger.info("Shutting down retrieval service")
        await asyncio.gather(
            self.embedding_service.close(),
            self.vector_store.close(),
            return_exceptions=True
        )
        logger.info("Retrieval service shut down")

