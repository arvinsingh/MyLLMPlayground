"""Embedding generation service for RAG functionality."""

import asyncio
import hashlib
import logging
import time
from typing import List, Optional, Dict, Any
from concurrent.futures import ThreadPoolExecutor
import numpy as np

from sentence_transformers import SentenceTransformer
from ...models.rag_schemas import EmbeddingConfig

logger = logging.getLogger(__name__)


class EmbeddingService:
    """Service for generating embeddings using sentence transformers."""
    
    def __init__(self, config: Optional[EmbeddingConfig] = None):
        """Initialize the embedding service.
        
        Args:
            config: Embedding configuration. Uses defaults if None.
        """
        self.config = config or EmbeddingConfig()
        self.model: Optional[SentenceTransformer] = None
        self.model_name = self.config.model_name
        self.batch_size = self.config.batch_size
        self.max_sequence_length = self.config.max_sequence_length
        self.normalize_embeddings = self.config.normalize_embeddings
        
        # Thread pool for running model inference
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="embedding")
        
        logger.info(f"Initialized EmbeddingService with model: {self.model_name}")
    
    async def initialize(self) -> None:
        """Initialize the embedding model asynchronously."""
        if self.model is not None:
            logger.debug("Embedding model already initialized")
            return
            
        logger.info(f"Loading embedding model: {self.model_name}")
        start_time = time.time()
        
        try:
            # Load model in thread pool to avoid blocking
            loop = asyncio.get_event_loop()
            self.model = await loop.run_in_executor(
                self.executor, 
                self._load_model
            )
            
            load_time = time.time() - start_time
            logger.info(f"Embedding model loaded in {load_time:.2f}s")
            
            # Test the model with a sample text
            test_embedding = await self.generate_embedding("test")
            logger.info(f"Model test successful. Embedding dimension: {len(test_embedding)}")
            
        except Exception as e:
            logger.error(f"Failed to load embedding model: {e}")
            raise
    
    def _load_model(self) -> SentenceTransformer:
        """Load the sentence transformer model (runs in thread pool)."""
        model = SentenceTransformer(self.model_name)
        
        # Configure model settings
        if hasattr(model, 'max_seq_length'):
            model.max_seq_length = self.max_sequence_length
            
        return model
    
    async def generate_embedding(self, text: str) -> List[float]:
        """Generate embedding for a single text.
        
        Args:
            text: Input text to embed
            
        Returns:
            List of floats representing the embedding vector
            
        Raises:
            RuntimeError: If model is not initialized
            ValueError: If text is empty
        """
        if not text.strip():
            raise ValueError("Cannot generate embedding for empty text")
            
        embeddings = await self.generate_embeddings([text])
        return embeddings[0]
    
    async def generate_embeddings(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for multiple texts.
        
        Args:
            texts: List of input texts to embed
            
        Returns:
            List of embedding vectors
            
        Raises:
            RuntimeError: If model is not initialized
            ValueError: If texts list is empty
        """
        if self.model is None:
            raise RuntimeError("Embedding model not initialized. Call initialize() first.")
            
        if not texts:
            raise ValueError("Cannot generate embeddings for empty text list")
        
        # Filter out empty texts and keep track of indices
        non_empty_texts = []
        text_indices = []
        
        for i, text in enumerate(texts):
            if text.strip():
                non_empty_texts.append(text.strip())
                text_indices.append(i)
        
        if not non_empty_texts:
            raise ValueError("All provided texts are empty")
        
        logger.debug(f"Generating embeddings for {len(non_empty_texts)} texts")
        start_time = time.time()
        
        try:
            # Generate embeddings in thread pool
            loop = asyncio.get_event_loop()
            embeddings = await loop.run_in_executor(
                self.executor,
                self._generate_embeddings_sync,
                non_empty_texts
            )
            
            # Create result array with proper indexing
            result = [[0.0] * len(embeddings[0])] * len(texts)
            for i, embedding in enumerate(embeddings):
                original_index = text_indices[i]
                result[original_index] = embedding
            
            generation_time = time.time() - start_time
            logger.debug(f"Generated {len(embeddings)} embeddings in {generation_time:.3f}s")
            
            return result
            
        except Exception as e:
            logger.error(f"Failed to generate embeddings: {e}")
            raise
    
    def _generate_embeddings_sync(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings synchronously (runs in thread pool)."""
        # Process in batches to manage memory
        all_embeddings = []
        
        for i in range(0, len(texts), self.batch_size):
            batch = texts[i:i + self.batch_size]
            
            # Generate embeddings for batch
            batch_embeddings = self.model.encode(
                batch,
                normalize_embeddings=self.normalize_embeddings,
                show_progress_bar=False,
                convert_to_numpy=True
            )
            
            # Convert numpy arrays to lists
            batch_embeddings_list = [
                embedding.tolist() for embedding in batch_embeddings
            ]
            
            all_embeddings.extend(batch_embeddings_list)
        
        return all_embeddings
    
    async def compute_similarity(self, embedding1: List[float], embedding2: List[float]) -> float:
        """Compute cosine similarity between two embeddings.
        
        Args:
            embedding1: First embedding vector
            embedding2: Second embedding vector
            
        Returns:
            Cosine similarity score between 0 and 1
        """
        # Convert to numpy arrays
        vec1 = np.array(embedding1)
        vec2 = np.array(embedding2)
        
        # Compute cosine similarity
        dot_product = np.dot(vec1, vec2)
        norm1 = np.linalg.norm(vec1)
        norm2 = np.linalg.norm(vec2)
        
        if norm1 == 0 or norm2 == 0:
            return 0.0
            
        similarity = dot_product / (norm1 * norm2)
        
        # Ensure result is between 0 and 1
        return max(0.0, min(1.0, float(similarity)))
    
    def get_embedding_dimension(self) -> int:
        """Get the dimension of embeddings produced by the model.
        
        Returns:
            Embedding dimension
            
        Raises:
            RuntimeError: If model is not initialized
        """
        if self.model is None:
            raise RuntimeError("Embedding model not initialized")
            
        return self.model.get_sentence_embedding_dimension()
    
    def get_model_info(self) -> Dict[str, Any]:
        """Get information about the loaded model.
        
        Returns:
            Dictionary containing model information
        """
        info = {
            "model_name": self.model_name,
            "batch_size": self.batch_size,
            "max_sequence_length": self.max_sequence_length,
            "normalize_embeddings": self.normalize_embeddings,
            "is_initialized": self.model is not None
        }
        
        if self.model is not None:
            info.update({
                "embedding_dimension": self.get_embedding_dimension(),
                "device": str(self.model.device) if hasattr(self.model, 'device') else 'unknown'
            })
            
        return info
    
    async def close(self) -> None:
        """Clean up resources."""
        if hasattr(self, 'executor'):
            self.executor.shutdown(wait=True)
            logger.info("Embedding service shut down")
    
    def __del__(self):
        """Cleanup on deletion."""
        if hasattr(self, 'executor'):
            try:
                self.executor.shutdown(wait=False)
            except:
                pass

