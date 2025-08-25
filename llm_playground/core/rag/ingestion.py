"""Ingestion service for processing and indexing documents and conversations."""

import hashlib
import logging
import time
from datetime import datetime
from typing import List, Dict, Any, Optional, Tuple
import asyncio

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_
from sqlalchemy.orm import selectinload

from .embeddings import EmbeddingService
from .vector_store import VectorStore
from .document_parser import DocumentParser, DocumentChunk
from ...models.database import (
    DocumentDB, DocumentChunkDB, ConversationDB, MessageDB, ConversationChunkDB
)
from ...models.rag_schemas import FileType, ChunkType, DocumentStatus

logger = logging.getLogger(__name__)


class IngestionService:
    """Service for processing and indexing documents and conversations for RAG."""
    
    def __init__(
        self,
        embedding_service: EmbeddingService,
        vector_store: VectorStore,
        document_parser: DocumentParser,
        async_session_factory
    ):
        """Initialize the ingestion service.
        
        Args:
            embedding_service: Service for generating embeddings
            vector_store: Vector storage for similarity search
            document_parser: Service for parsing documents
            async_session_factory: Factory for creating database sessions
        """
        self.embedding_service = embedding_service
        self.vector_store = vector_store
        self.document_parser = document_parser
        self.async_session = async_session_factory
        logger.info("Initialized IngestionService")
    
    async def initialize(self) -> None:
        """Initialize the ingestion service components."""
        logger.info("Initializing ingestion service components")
        
        # Initialize all services
        await asyncio.gather(
            self.embedding_service.initialize(),
            self.vector_store.initialize()
        )
        
        logger.info("Ingestion service initialized successfully")
    
    async def ingest_document(
        self,
        document_id: int,
        chunk_size: int = 1000,
        chunk_overlap: int = 200,
        force_reprocess: bool = False
    ) -> Dict[str, Any]:
        """Ingest a document for RAG search.
        
        Args:
            document_id: ID of the document to process
            chunk_size: Target chunk size in tokens
            chunk_overlap: Overlap between chunks in tokens
            force_reprocess: Force reprocessing even if already processed
            
        Returns:
            Dictionary with processing results
        """
        logger.info(f"Ingesting document {document_id}")
        start_time = time.time()
        
        async with self.async_session() as session:
            try:
                # Get document from database
                stmt = select(DocumentDB).where(DocumentDB.id == document_id)
                result = await session.execute(stmt)
                document = result.scalar_one_or_none()
                
                if not document:
                    raise ValueError(f"Document {document_id} not found")
                
                # Check if already processed
                if document.is_processed and not force_reprocess:
                    logger.info(f"Document {document_id} already processed, skipping")
                    return {"status": "already_processed", "chunks_created": len(document.chunks)}
                
                # Mark as processing
                document.is_processed = False
                document.processing_error = None
                await session.commit()
                
                # Read file content (assuming it's stored in a files directory)
                file_path = f"./data/files/{document.filename}"
                try:
                    with open(file_path, 'rb') as f:
                        file_content = f.read()
                except FileNotFoundError:
                    error_msg = f"File not found: {file_path}"
                    document.processing_error = error_msg
                    await session.commit()
                    raise FileNotFoundError(error_msg)
                
                # Parse document
                file_type = FileType(document.file_type)
                full_text, parsed_chunks, metadata = await self.document_parser.parse_file(
                    file_content=file_content,
                    filename=document.original_filename,
                    file_type=file_type,
                    chunk_size=chunk_size,
                    chunk_overlap=chunk_overlap
                )
                
                # Update document metadata
                document.document_metadata = {**(document.document_metadata or {}), **metadata}
                
                # Delete existing chunks if reprocessing
                if force_reprocess:
                    await self._delete_document_chunks(session, document_id)
                
                # Create database chunks and generate embeddings
                chunks_created = await self._process_document_chunks(
                    session, document, parsed_chunks
                )
                
                # Mark as processed
                document.is_processed = True
                await session.commit()
                
                processing_time = time.time() - start_time
                logger.info(f"Document {document_id} ingested: {chunks_created} chunks in {processing_time:.2f}s")
                
                return {
                    "status": "completed",
                    "chunks_created": chunks_created,
                    "processing_time_seconds": processing_time,
                    "total_text_length": len(full_text)
                }
                
            except Exception as e:
                # Mark as failed
                document.processing_error = str(e)
                document.is_processed = False
                await session.commit()
                
                logger.error(f"Failed to ingest document {document_id}: {e}")
                raise
    
    async def ingest_conversation(
        self,
        session_id: str,
        chunk_size: int = 1500,
        force_reprocess: bool = False
    ) -> Dict[str, Any]:
        """Ingest a conversation for RAG search.
        
        Args:
            session_id: ID of the conversation to process
            chunk_size: Target chunk size in tokens
            force_reprocess: Force reprocessing
            
        Returns:
            Dictionary with processing results
        """
        logger.info(f"Ingesting conversation {session_id}")
        start_time = time.time()
        
        async with self.async_session() as session:
            try:
                # Get conversation with messages
                stmt = select(ConversationDB).options(
                    selectinload(ConversationDB.messages)
                ).where(
                    and_(
                        ConversationDB.session_id == session_id,
                        ConversationDB.is_deleted == False
                    )
                )
                result = await session.execute(stmt)
                conversation = result.scalar_one_or_none()
                
                if not conversation:
                    raise ValueError(f"Conversation {session_id} not found")
                
                # Get non-deleted messages ordered by sequence
                messages = [
                    msg for msg in conversation.messages 
                    if not msg.is_deleted
                ]
                messages.sort(key=lambda m: m.sequence_number)
                
                if len(messages) < 2:  # Need at least user + assistant message
                    logger.info(f"Conversation {session_id} has too few messages, skipping")
                    return {"status": "insufficient_messages", "message_count": len(messages)}
                
                # Delete existing conversation chunks if reprocessing
                if force_reprocess:
                    await self._delete_conversation_chunks(session, session_id)
                
                # Create conversation chunks
                chunks_created = await self._process_conversation_chunks(
                    session, conversation, messages, chunk_size
                )
                
                processing_time = time.time() - start_time
                logger.info(f"Conversation {session_id} ingested: {chunks_created} chunks in {processing_time:.2f}s")
                
                return {
                    "status": "completed",
                    "chunks_created": chunks_created,
                    "processing_time_seconds": processing_time,
                    "message_count": len(messages)
                }
                
            except Exception as e:
                logger.error(f"Failed to ingest conversation {session_id}: {e}")
                raise
    
    async def _process_document_chunks(
        self,
        session: AsyncSession,
        document: DocumentDB,
        parsed_chunks: List[DocumentChunk]
    ) -> int:
        """Process parsed document chunks: save to DB and vector store.
        
        Returns:
            Number of chunks created
        """
        if not parsed_chunks:
            return 0
        
        # Generate embeddings for all chunks
        chunk_contents = [chunk.content for chunk in parsed_chunks]
        embeddings = await self.embedding_service.generate_embeddings(chunk_contents)
        
        # Create database records and vector store entries
        vector_ids = []
        vector_contents = []
        vector_embeddings = []
        vector_metadatas = []
        
        for i, (chunk, embedding) in enumerate(zip(parsed_chunks, embeddings)):
            # Create database record
            db_chunk = DocumentChunkDB(
                document_id=document.id,
                chunk_index=chunk.chunk_index,
                content=chunk.content,
                content_hash=chunk.content_hash,
                token_count=chunk.get_token_count(),
                start_position=chunk.start_position,
                end_position=chunk.end_position,
                chunk_metadata=chunk.metadata
            )
            session.add(db_chunk)
            await session.flush()  # Get the ID
            
            # Prepare vector store data
            vector_ids.append(f"doc_{db_chunk.id}")
            vector_contents.append(chunk.content)
            vector_embeddings.append(embedding)
            
            # Metadata for vector store
            vector_metadata = {
                "chunk_type": ChunkType.DOCUMENT.value,
                "document_id": document.id,
                "chunk_id": db_chunk.id,
                "filename": document.original_filename,
                "file_type": document.file_type,
                "chunk_index": chunk.chunk_index,
                "token_count": chunk.get_token_count()
            }
            vector_metadata.update(chunk.metadata)
            vector_metadatas.append(vector_metadata)
        
        # Add to vector store
        await self.vector_store.add_chunks(
            chunk_ids=vector_ids,
            contents=vector_contents,
            embeddings=vector_embeddings,
            metadatas=vector_metadatas
        )
        
        await session.commit()
        return len(parsed_chunks)
    
    async def _process_conversation_chunks(
        self,
        session: AsyncSession,
        conversation: ConversationDB,
        messages: List[MessageDB],
        chunk_size: int
    ) -> int:
        """Process conversation messages into chunks.
        
        Returns:
            Number of chunks created
        """
        # Group messages into chunks
        conversation_chunks = self._create_conversation_chunks(messages, chunk_size)
        
        if not conversation_chunks:
            return 0
        
        # Generate embeddings
        chunk_contents = [chunk["content"] for chunk in conversation_chunks]
        embeddings = await self.embedding_service.generate_embeddings(chunk_contents)
        
        # Create database records and vector store entries
        vector_ids = []
        vector_contents = []
        vector_embeddings = []
        vector_metadatas = []
        
        for i, (chunk_data, embedding) in enumerate(zip(conversation_chunks, embeddings)):
            # Create database record
            content_hash = hashlib.sha256(chunk_data["content"].encode('utf-8')).hexdigest()
            
            db_chunk = ConversationChunkDB(
                session_id=conversation.session_id,
                content=chunk_data["content"],
                content_hash=content_hash,
                message_ids=chunk_data["message_ids"],
                start_timestamp=chunk_data["start_timestamp"],
                end_timestamp=chunk_data["end_timestamp"],
                token_count=chunk_data["token_count"],
                chunk_metadata=chunk_data["metadata"]
            )
            session.add(db_chunk)
            await session.flush()  # Get the ID
            
            # Prepare vector store data
            vector_ids.append(f"conv_{db_chunk.id}")
            vector_contents.append(chunk_data["content"])
            vector_embeddings.append(embedding)
            
            # Metadata for vector store
            vector_metadata = {
                "chunk_type": ChunkType.CONVERSATION.value,
                "session_id": conversation.session_id,
                "chunk_id": db_chunk.id,
                "message_ids": chunk_data["message_ids"],
                "start_timestamp": chunk_data["start_timestamp"].isoformat(),
                "end_timestamp": chunk_data["end_timestamp"].isoformat(),
                "token_count": chunk_data["token_count"],
                "system_prompt": conversation.system_prompt,
                "model_name": conversation.model_name,
                "backend": conversation.backend
            }
            vector_metadata.update(chunk_data["metadata"])
            vector_metadatas.append(vector_metadata)
        
        # Add to vector store
        await self.vector_store.add_chunks(
            chunk_ids=vector_ids,
            contents=vector_contents,
            embeddings=vector_embeddings,
            metadatas=vector_metadatas
        )
        
        await session.commit()
        return len(conversation_chunks)
    
    def _create_conversation_chunks(
        self,
        messages: List[MessageDB],
        chunk_size: int
    ) -> List[Dict[str, Any]]:
        """Create conversation chunks from messages.
        
        Args:
            messages: List of messages sorted by sequence
            chunk_size: Target chunk size in tokens
            
        Returns:
            List of chunk dictionaries
        """
        chunks = []
        current_chunk_messages = []
        current_token_count = 0
        
        for message in messages:
            message_tokens = len(message.content) // 4  # Rough estimate
            
            # If adding this message would exceed chunk size and we have messages, create chunk
            if (current_token_count + message_tokens > chunk_size and 
                current_chunk_messages):
                
                chunk = self._build_conversation_chunk(current_chunk_messages)
                chunks.append(chunk)
                
                # Start new chunk
                current_chunk_messages = [message]
                current_token_count = message_tokens
            else:
                # Add to current chunk
                current_chunk_messages.append(message)
                current_token_count += message_tokens
        
        # Add final chunk if there are remaining messages
        if current_chunk_messages:
            chunk = self._build_conversation_chunk(current_chunk_messages)
            chunks.append(chunk)
        
        return chunks
    
    def _build_conversation_chunk(self, messages: List[MessageDB]) -> Dict[str, Any]:
        """Build a conversation chunk from messages.
        
        Args:
            messages: List of messages for this chunk
            
        Returns:
            Chunk dictionary
        """
        # Combine message contents
        content_parts = []
        for message in messages:
            role_prefix = f"{message.role.title()}: "
            content_parts.append(f"{role_prefix}{message.content}")
        
        content = "\n\n".join(content_parts)
        
        # Calculate metadata
        message_ids = [msg.id for msg in messages]
        start_timestamp = min(msg.timestamp for msg in messages)
        end_timestamp = max(msg.timestamp for msg in messages)
        token_count = len(content) // 4  # Rough estimate
        
        # Extract topics/keywords (simple implementation)
        topics = self._extract_topics(content)
        
        return {
            "content": content,
            "message_ids": message_ids,
            "start_timestamp": start_timestamp,
            "end_timestamp": end_timestamp,
            "token_count": token_count,
            "metadata": {
                "message_count": len(messages),
                "roles": list(set(msg.role for msg in messages)),
                "topics": topics,
                "duration_minutes": (end_timestamp - start_timestamp).total_seconds() / 60
            }
        }
    
    def _extract_topics(self, content: str) -> List[str]:
        """Extract simple topics from conversation content.
        
        Args:
            content: Conversation content
            
        Returns:
            List of topic keywords
        """
        # Simple keyword extraction (could be enhanced with NLP)
        import re
        
        # Common technical terms and patterns
        patterns = [
            r'\b(?:database|sql|postgresql|sqlite)\b',
            r'\b(?:python|javascript|typescript|react)\b',
            r'\b(?:api|endpoint|backend|frontend)\b',
            r'\b(?:error|exception|debug|fix)\b',
            r'\b(?:model|llm|ai|embedding)\b',
            r'\b(?:configuration|config|setting)\b'
        ]
        
        topics = set()
        content_lower = content.lower()
        
        for pattern in patterns:
            matches = re.findall(pattern, content_lower, re.IGNORECASE)
            topics.update(matches)
        
        return list(topics)[:10]  # Limit to 10 topics
    
    async def _delete_document_chunks(self, session: AsyncSession, document_id: int) -> None:
        """Delete existing document chunks from database and vector store."""
        # Get existing chunks
        stmt = select(DocumentChunkDB).where(DocumentChunkDB.document_id == document_id)
        result = await session.execute(stmt)
        existing_chunks = result.scalars().all()
        
        if existing_chunks:
            # Delete from vector store
            vector_ids = [f"doc_{chunk.id}" for chunk in existing_chunks]
            await self.vector_store.delete_chunks(vector_ids)
            
            # Delete from database
            for chunk in existing_chunks:
                await session.delete(chunk)
    
    async def _delete_conversation_chunks(self, session: AsyncSession, session_id: str) -> None:
        """Delete existing conversation chunks from database and vector store."""
        # Get existing chunks
        stmt = select(ConversationChunkDB).where(ConversationChunkDB.session_id == session_id)
        result = await session.execute(stmt)
        existing_chunks = result.scalars().all()
        
        if existing_chunks:
            # Delete from vector store
            vector_ids = [f"conv_{chunk.id}" for chunk in existing_chunks]
            await self.vector_store.delete_chunks(vector_ids)
            
            # Delete from database
            for chunk in existing_chunks:
                await session.delete(chunk)
    
    async def batch_ingest_conversations(
        self,
        limit: Optional[int] = None,
        min_messages: int = 2
    ) -> Dict[str, Any]:
        """Batch ingest multiple conversations.
        
        Args:
            limit: Maximum number of conversations to process
            min_messages: Minimum number of messages required
            
        Returns:
            Processing results summary
        """
        logger.info(f"Starting batch conversation ingestion (limit={limit})")
        start_time = time.time()
        
        async with self.async_session() as session:
            # Find conversations that need processing
            stmt = select(ConversationDB).where(
                and_(
                    ConversationDB.is_deleted == False,
                    ConversationDB.message_count >= min_messages
                )
            )
            
            if limit:
                stmt = stmt.limit(limit)
            
            result = await session.execute(stmt)
            conversations = result.scalars().all()
            
            logger.info(f"Found {len(conversations)} conversations to process")
            
            # Process conversations
            processed = 0
            failed = 0
            total_chunks = 0
            
            for conversation in conversations:
                try:
                    result = await self.ingest_conversation(conversation.session_id)
                    if result["status"] == "completed":
                        processed += 1
                        total_chunks += result["chunks_created"]
                    else:
                        logger.info(f"Skipped conversation {conversation.session_id}: {result['status']}")
                except Exception as e:
                    logger.error(f"Failed to process conversation {conversation.session_id}: {e}")
                    failed += 1
            
            processing_time = time.time() - start_time
            
            summary = {
                "conversations_found": len(conversations),
                "conversations_processed": processed,
                "conversations_failed": failed,
                "total_chunks_created": total_chunks,
                "processing_time_seconds": processing_time
            }
            
            logger.info(f"Batch ingestion completed: {summary}")
            return summary
    
    async def get_ingestion_stats(self) -> Dict[str, Any]:
        """Get statistics about ingested content.
        
        Returns:
            Dictionary with ingestion statistics
        """
        async with self.async_session() as session:
            try:
                # Document stats
                doc_stmt = select(DocumentDB).where(DocumentDB.is_deleted == False)
                doc_result = await session.execute(doc_stmt)
                documents = doc_result.scalars().all()
                
                processed_docs = [d for d in documents if d.is_processed]
                failed_docs = [d for d in documents if d.processing_error]
                
                # Document chunk stats
                doc_chunk_stmt = select(DocumentChunkDB)
                doc_chunk_result = await session.execute(doc_chunk_stmt)
                doc_chunks = doc_chunk_result.scalars().all()
                
                # Conversation chunk stats
                conv_chunk_stmt = select(ConversationChunkDB)
                conv_chunk_result = await session.execute(conv_chunk_stmt)
                conv_chunks = conv_chunk_result.scalars().all()
                
                # Vector store stats
                vector_count = await self.vector_store.get_count()
                
                stats = {
                    "documents": {
                        "total": len(documents),
                        "processed": len(processed_docs),
                        "failed": len(failed_docs),
                        "pending": len(documents) - len(processed_docs) - len(failed_docs)
                    },
                    "chunks": {
                        "document_chunks": len(doc_chunks),
                        "conversation_chunks": len(conv_chunks),
                        "total_chunks": len(doc_chunks) + len(conv_chunks),
                        "vector_store_count": vector_count
                    },
                    "storage": {
                        "avg_doc_chunk_tokens": sum(c.token_count for c in doc_chunks) / len(doc_chunks) if doc_chunks else 0,
                        "avg_conv_chunk_tokens": sum(c.token_count for c in conv_chunks) / len(conv_chunks) if conv_chunks else 0
                    }
                }
                
                return stats
                
            except Exception as e:
                logger.error(f"Failed to get ingestion stats: {e}")
                return {}
    
    async def close(self) -> None:
        """Clean up resources."""
        logger.info("Shutting down ingestion service")
        await asyncio.gather(
            self.embedding_service.close(),
            self.vector_store.close(),
            self.document_parser.close(),
            return_exceptions=True
        )
        logger.info("Ingestion service shut down")
