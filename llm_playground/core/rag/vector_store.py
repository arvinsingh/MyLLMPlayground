"""Vector storage service using ChromaDB for semantic search."""

import logging
import time
import uuid
from typing import List, Dict, Any, Optional, Tuple
import asyncio
from concurrent.futures import ThreadPoolExecutor

import chromadb
from chromadb.config import Settings
from chromadb.utils import embedding_functions

from ...models.rag_schemas import VectorStoreConfig, ChunkType

logger = logging.getLogger(__name__)


class SearchResult:
    """Represents a search result from vector store."""
    
    def __init__(
        self,
        chunk_id: str,
        content: str,
        similarity_score: float,
        metadata: Optional[Dict[str, Any]] = None
    ):
        self.chunk_id = chunk_id
        self.content = content
        self.similarity_score = similarity_score
        self.metadata = metadata or {}


class VectorStore:
    """Vector storage service using ChromaDB for semantic search."""
    
    def __init__(self, config: Optional[VectorStoreConfig] = None):
        """Initialize the vector store.
        
        Args:
            config: Vector store configuration. Uses defaults if None.
        """
        self.config = config or VectorStoreConfig()
        self.client: Optional[chromadb.PersistentClient] = None
        self.collection: Optional[chromadb.Collection] = None
        
        # Thread pool for ChromaDB operations (it's not async-native)
        self.executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="vector_store")
        
        logger.info(f"Initialized VectorStore with collection: {self.config.collection_name}")
    
    async def initialize(self) -> None:
        """Initialize the ChromaDB client and collection."""
        if self.client is not None:
            logger.debug("Vector store already initialized")
            return
        
        logger.info(f"Initializing ChromaDB at: {self.config.persist_directory}")
        
        try:
            loop = asyncio.get_event_loop()
            self.client, self.collection = await loop.run_in_executor(
                self.executor,
                self._initialize_sync
            )
            
            # Get collection info
            count = await self.get_count()
            logger.info(f"Vector store initialized. Collection '{self.config.collection_name}' has {count} vectors")
            
        except Exception as e:
            logger.error(f"Failed to initialize vector store: {e}")
            raise
    
    def _initialize_sync(self) -> Tuple[chromadb.PersistentClient, chromadb.Collection]:
        """Initialize ChromaDB synchronously (runs in thread pool)."""
        # Create persistent client
        client = chromadb.PersistentClient(
            path=self.config.persist_directory,
            settings=Settings(anonymized_telemetry=False)
        )
        
        # Get or create collection
        # Note: We'll use external embeddings, so no embedding function needed
        try:
            collection = client.get_collection(name=self.config.collection_name)
            logger.debug(f"Using existing collection: {self.config.collection_name}")
        except Exception:
            collection = client.create_collection(
                name=self.config.collection_name,
                metadata={"hnsw:space": self.config.distance_metric}
            )
            logger.info(f"Created new collection: {self.config.collection_name}")
        
        return client, collection
    
    async def add_chunks(
        self,
        chunk_ids: List[str],
        contents: List[str],
        embeddings: List[List[float]],
        metadatas: Optional[List[Dict[str, Any]]] = None
    ) -> None:
        """Add text chunks with embeddings to the vector store.
        
        Args:
            chunk_ids: Unique identifiers for chunks
            contents: Text content of chunks
            embeddings: Embedding vectors for chunks
            metadatas: Optional metadata for each chunk
            
        Raises:
            ValueError: If input lists have different lengths
            RuntimeError: If vector store is not initialized
        """
        if self.collection is None:
            raise RuntimeError("Vector store not initialized. Call initialize() first.")
        
        # Validate inputs
        if not (len(chunk_ids) == len(contents) == len(embeddings)):
            raise ValueError("chunk_ids, contents, and embeddings must have the same length")
        
        if metadatas and len(metadatas) != len(chunk_ids):
            raise ValueError("metadatas length must match chunk_ids length")
        
        if not chunk_ids:
            logger.debug("No chunks to add")
            return
        
        logger.info(f"Adding {len(chunk_ids)} chunks to vector store")
        start_time = time.time()
        
        try:
            # Prepare metadatas
            if metadatas is None:
                metadatas = [{}] * len(chunk_ids)
            
            # Flatten metadata and add timestamp
            for i, metadata in enumerate(metadatas):
                metadatas[i] = self._flatten_metadata(metadata)
                metadatas[i]["added_at"] = time.time()
            
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(
                self.executor,
                self._add_chunks_sync,
                chunk_ids,
                contents,
                embeddings,
                metadatas
            )
            
            add_time = time.time() - start_time
            logger.info(f"Added {len(chunk_ids)} chunks in {add_time:.2f}s")
            
        except Exception as e:
            logger.error(f"Failed to add chunks to vector store: {e}")
            raise
    
    def _flatten_metadata(self, metadata: Dict[str, Any]) -> Dict[str, Any]:
        """Flatten complex metadata structures for ChromaDB compatibility.
        
        ChromaDB only accepts str, int, float, bool, or None values in metadata.
        This method converts complex structures to simple key-value pairs.
        
        Args:
            metadata: Original metadata dictionary
            
        Returns:
            Flattened metadata dictionary with simple values only
        """
        flattened = {}
        
        for key, value in metadata.items():
            if value is None or isinstance(value, (str, int, float, bool)):
                # Simple types - keep as is
                flattened[key] = value
            elif isinstance(value, list):
                # Lists - convert to count and summary
                flattened[f"{key}_count"] = len(value)
                if value and isinstance(value[0], dict):
                    # List of dicts - extract some key info
                    if key == "page_info":
                        flattened[f"{key}_pages"] = ",".join(str(item.get("page", "")) for item in value[:5])  # First 5 pages
                    elif key == "paragraph_info": 
                        flattened[f"{key}_paragraphs"] = len(value)
                    else:
                        flattened[f"{key}_summary"] = f"list_of_{len(value)}_items"
                else:
                    # List of simple values - join as string (truncated)
                    str_values = [str(v) for v in value[:10]]  # First 10 items
                    flattened[f"{key}_values"] = ",".join(str_values)
            elif isinstance(value, dict):
                # Nested dict - flatten with prefix
                for sub_key, sub_value in value.items():
                    if sub_value is not None and isinstance(sub_value, (str, int, float, bool)):
                        flattened[f"{key}_{sub_key}"] = sub_value
                    else:
                        flattened[f"{key}_{sub_key}"] = str(sub_value) if sub_value is not None else None
            else:
                # Other types - convert to string
                flattened[key] = str(value)
        
        return flattened
    
    def _add_chunks_sync(
        self,
        chunk_ids: List[str],
        contents: List[str], 
        embeddings: List[List[float]],
        metadatas: List[Dict[str, Any]]
    ) -> None:
        """Add chunks synchronously (runs in thread pool)."""
        self.collection.add(
            ids=chunk_ids,
            documents=contents,
            embeddings=embeddings,
            metadatas=metadatas
        )
    
    async def search(
        self,
        query_embedding: List[float],
        limit: int = 10,
        where: Optional[Dict[str, Any]] = None,
        min_similarity: float = 0.0
    ) -> List[SearchResult]:
        """Search for similar chunks using vector similarity.
        
        Args:
            query_embedding: Query embedding vector
            limit: Maximum number of results to return
            where: Optional metadata filter conditions
            min_similarity: Minimum similarity threshold (0.0 to 1.0)
            
        Returns:
            List of SearchResult objects ordered by similarity
            
        Raises:
            RuntimeError: If vector store is not initialized
        """
        if self.collection is None:
            raise RuntimeError("Vector store not initialized. Call initialize() first.")
        
        logger.debug(f"Searching vector store with limit={limit}, where={where}")
        start_time = time.time()
        
        try:
            loop = asyncio.get_event_loop()
            results = await loop.run_in_executor(
                self.executor,
                self._search_sync,
                query_embedding,
                limit,
                where
            )
            
            # Convert to SearchResult objects and filter by similarity
            search_results = []
            
            if results and 'ids' in results and results['ids']:
                for i, chunk_id in enumerate(results['ids'][0]):
                    # ChromaDB returns distances, convert to similarity scores
                    # For cosine distance: similarity = 1 - distance
                    distance = results['distances'][0][i] if 'distances' in results else 0.0
                    similarity = max(0.0, 1.0 - distance)
                    
                    if similarity >= min_similarity:
                        content = results['documents'][0][i] if 'documents' in results else ""
                        metadata = results['metadatas'][0][i] if 'metadatas' in results else {}
                        
                        search_results.append(SearchResult(
                            chunk_id=chunk_id,
                            content=content,
                            similarity_score=similarity,
                            metadata=metadata
                        ))
            
            search_time = time.time() - start_time
            logger.debug(f"Search completed in {search_time:.3f}s, found {len(search_results)} results")
            
            return search_results
            
        except Exception as e:
            logger.error(f"Search failed: {e}")
            raise
    
    def _search_sync(
        self,
        query_embedding: List[float],
        limit: int,
        where: Optional[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Search synchronously (runs in thread pool)."""
        return self.collection.query(
            query_embeddings=[query_embedding],
            n_results=limit,
            where=where,
            include=["documents", "metadatas", "distances"]
        )
    
    async def delete_chunks(self, chunk_ids: List[str]) -> None:
        """Delete chunks from the vector store.
        
        Args:
            chunk_ids: List of chunk IDs to delete
            
        Raises:
            RuntimeError: If vector store is not initialized
        """
        if self.collection is None:
            raise RuntimeError("Vector store not initialized. Call initialize() first.")
        
        if not chunk_ids:
            logger.debug("No chunks to delete")
            return
        
        logger.info(f"Deleting {len(chunk_ids)} chunks from vector store")
        
        try:
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(
                self.executor,
                self._delete_chunks_sync,
                chunk_ids
            )
            
            logger.info(f"Deleted {len(chunk_ids)} chunks")
            
        except Exception as e:
            logger.error(f"Failed to delete chunks: {e}")
            raise
    
    def _delete_chunks_sync(self, chunk_ids: List[str]) -> None:
        """Delete chunks synchronously (runs in thread pool)."""
        self.collection.delete(ids=chunk_ids)
    
    async def update_chunk(
        self,
        chunk_id: str,
        content: Optional[str] = None,
        embedding: Optional[List[float]] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """Update a chunk in the vector store.
        
        Args:
            chunk_id: ID of chunk to update
            content: New content (optional)
            embedding: New embedding (optional)
            metadata: New metadata (optional)
            
        Raises:
            RuntimeError: If vector store is not initialized
        """
        if self.collection is None:
            raise RuntimeError("Vector store not initialized. Call initialize() first.")
        
        logger.debug(f"Updating chunk: {chunk_id}")
        
        try:
            # Prepare update parameters
            update_params = {"ids": [chunk_id]}
            
            if content is not None:
                update_params["documents"] = [content]
            
            if embedding is not None:
                update_params["embeddings"] = [embedding]
            
            if metadata is not None:
                metadata["updated_at"] = time.time()
                update_params["metadatas"] = [metadata]
            
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(
                self.executor,
                self._update_chunk_sync,
                update_params
            )
            
            logger.debug(f"Updated chunk: {chunk_id}")
            
        except Exception as e:
            logger.error(f"Failed to update chunk {chunk_id}: {e}")
            raise
    
    def _update_chunk_sync(self, update_params: Dict[str, Any]) -> None:
        """Update chunk synchronously (runs in thread pool)."""
        self.collection.update(**update_params)
    
    async def get_chunk(self, chunk_id: str) -> Optional[SearchResult]:
        """Get a specific chunk by ID.
        
        Args:
            chunk_id: ID of chunk to retrieve
            
        Returns:
            SearchResult if found, None otherwise
            
        Raises:
            RuntimeError: If vector store is not initialized
        """
        if self.collection is None:
            raise RuntimeError("Vector store not initialized. Call initialize() first.")
        
        try:
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(
                self.executor,
                self._get_chunk_sync,
                chunk_id
            )
            
            if result and 'ids' in result and result['ids']:
                content = result['documents'][0] if 'documents' in result else ""
                metadata = result['metadatas'][0] if 'metadatas' in result else {}
                
                return SearchResult(
                    chunk_id=chunk_id,
                    content=content,
                    similarity_score=1.0,  # Exact match
                    metadata=metadata
                )
            
            return None
            
        except Exception as e:
            logger.error(f"Failed to get chunk {chunk_id}: {e}")
            return None
    
    def _get_chunk_sync(self, chunk_id: str) -> Dict[str, Any]:
        """Get chunk synchronously (runs in thread pool)."""
        return self.collection.get(
            ids=[chunk_id],
            include=["documents", "metadatas"]
        )
    
    async def get_count(self) -> int:
        """Get the total number of chunks in the vector store.
        
        Returns:
            Number of chunks
            
        Raises:
            RuntimeError: If vector store is not initialized
        """
        if self.collection is None:
            raise RuntimeError("Vector store not initialized. Call initialize() first.")
        
        try:
            loop = asyncio.get_event_loop()
            count = await loop.run_in_executor(
                self.executor,
                lambda: self.collection.count()
            )
            
            return count
            
        except Exception as e:
            logger.error(f"Failed to get count: {e}")
            return 0
    
    async def clear_collection(self) -> None:
        """Clear all chunks from the collection.
        
        Raises:
            RuntimeError: If vector store is not initialized
        """
        if self.collection is None:
            raise RuntimeError("Vector store not initialized. Call initialize() first.")
        
        logger.warning("Clearing all chunks from vector store")
        
        try:
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(
                self.executor,
                lambda: self.client.delete_collection(self.config.collection_name)
            )
            
            # Recreate the collection
            self.collection = await loop.run_in_executor(
                self.executor,
                lambda: self.client.create_collection(
                    name=self.config.collection_name,
                    metadata={"hnsw:space": self.config.distance_metric}
                )
            )
            
            logger.info("Vector store cleared and recreated")
            
        except Exception as e:
            logger.error(f"Failed to clear vector store: {e}")
            raise
    
    def get_store_info(self) -> Dict[str, Any]:
        """Get information about the vector store.
        
        Returns:
            Dictionary containing store information
        """
        info = {
            "collection_name": self.config.collection_name,
            "distance_metric": self.config.distance_metric,
            "persist_directory": self.config.persist_directory,
            "is_initialized": self.collection is not None
        }
        
        return info
    
    async def close(self) -> None:
        """Clean up resources."""
        if hasattr(self, 'executor'):
            self.executor.shutdown(wait=True)
            logger.info("Vector store shut down")
    
    def __del__(self):
        """Cleanup on deletion."""
        if hasattr(self, 'executor'):
            try:
                self.executor.shutdown(wait=False)
            except:
                pass

