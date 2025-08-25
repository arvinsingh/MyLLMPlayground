"""RAG (Retrieval-Augmented Generation) API endpoints."""

import logging
import os
import uuid
import hashlib
from pathlib import Path
from typing import List, Optional
from datetime import datetime
import aiofiles

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, BackgroundTasks
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func
from fastapi import Query

from ..models.database import DocumentDB, DocumentChunkDB
from ..models.rag_schemas import (
    DocumentUploadResponse, DocumentInfo, DocumentListResponse,
    SearchRequest, SearchResponse, RAGContextRequest, RAGContextResponse,
    DocumentProcessingRequest, ConversationProcessingRequest, ProcessingStatus,
    RAGStats, FileType, DocumentStatus
)
from ..core.rag import (
    EmbeddingService, DocumentParser, VectorStore, RetrievalService, IngestionService
)

logger = logging.getLogger(__name__)

# Global RAG services (will be initialized in app startup)
embedding_service: Optional[EmbeddingService] = None
document_parser: Optional[DocumentParser] = None
vector_store: Optional[VectorStore] = None
retrieval_service: Optional[RetrievalService] = None
ingestion_service: Optional[IngestionService] = None

router = APIRouter(prefix="/rag", tags=["RAG"])


async def get_db():
    """Dependency to get database session."""
    if not ingestion_service:
        raise HTTPException(status_code=503, detail="Database service not available")
    
    async with ingestion_service.async_session() as session:
        yield session


async def ensure_files_directory():
    """Ensure the files directory exists."""
    files_dir = Path("./data/files")
    files_dir.mkdir(parents=True, exist_ok=True)
    return files_dir


async def get_rag_stats():
    """Get RAG statistics."""
    try:
        if ingestion_service:
            return await ingestion_service.get_ingestion_stats()
        return {}
    except Exception:
        return {}


@router.post("/documents/upload", response_model=DocumentUploadResponse)
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    auto_process: bool = Form(default=True),
    chunk_size: int = Form(default=1000, ge=100, le=4000),
    chunk_overlap: int = Form(default=200, ge=0, le=1000)
):
    """Upload a document for RAG processing.
    
    Args:
        file: Document file to upload
        auto_process: Whether to automatically process the document
        chunk_size: Target chunk size in tokens
        chunk_overlap: Overlap between chunks in tokens
        db: Database session
        
    Returns:
        Document upload response with document info
    """
    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided")
    
    # Detect file type
    file_type = document_parser.detect_file_type(file.filename) if document_parser else None
    if not file_type:
        supported_types = [ft.value for ft in FileType]
        raise HTTPException(
            status_code=400, 
            detail=f"Unsupported file type. Supported types: {supported_types}"
        )
    
    try:
        file_content = await file.read()
        file_size = len(file_content)
        
        # Calculate content hash
        content_hash = hashlib.sha256(file_content).hexdigest()
        
        if not ingestion_service:
            raise HTTPException(status_code=503, detail="Ingestion service not available")
        
        async with ingestion_service.async_session() as session:
            # Check for duplicate
            stmt = select(DocumentDB).where(
                and_(
                    DocumentDB.content_hash == content_hash,
                    DocumentDB.is_deleted == False
                )
            )
            result = await session.execute(stmt)
            existing_doc = result.scalar_one_or_none()
            
            if existing_doc:
                raise HTTPException(
                    status_code=409, 
                    detail=f"Document already exists with ID: {existing_doc.id}"
                )
        
        file_ext = Path(file.filename).suffix
        unique_filename = f"{uuid.uuid4()}{file_ext}"
        
        files_dir = await ensure_files_directory()
        file_path = files_dir / unique_filename
        
        async with aiofiles.open(file_path, 'wb') as f:
            await f.write(file_content)
        
        async with ingestion_service.async_session() as session:
            # Create database record
            document = DocumentDB(
                filename=unique_filename,
                original_filename=file.filename,
                file_type=file_type.value,
                file_size=file_size,
                content_hash=content_hash,
                document_metadata={"upload_params": {"chunk_size": chunk_size, "chunk_overlap": chunk_overlap}},
                is_processed=False
            )
            
            session.add(document)
            await session.commit()
            await session.refresh(document)
        
        # Schedule processing if requested
        if auto_process and ingestion_service:
            background_tasks.add_task(
                process_document_background,
                document.id,
                chunk_size,
                chunk_overlap
            )
        
        logger.info(f"Uploaded document: {file.filename} -> {unique_filename} (ID: {document.id})")
        
        return DocumentUploadResponse(
            id=document.id,
            filename=unique_filename,
            original_filename=file.filename,
            file_type=file_type,
            file_size=file_size,
            upload_date=document.upload_date,
            status=DocumentStatus.PROCESSING if auto_process else DocumentStatus.PENDING
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to upload document {file.filename}: {e}")
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")


async def process_document_background(document_id: int, chunk_size: int, chunk_overlap: int):
    """Background task to process uploaded document."""
    if not ingestion_service:
        logger.error("Ingestion service not available")
        return
    
    try:
        result = await ingestion_service.ingest_document(
            document_id=document_id,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap
        )
        logger.info(f"Background processing completed for document {document_id}: {result}")
    except Exception as e:
        logger.error(f"Background processing failed for document {document_id}: {e}")


@router.get("/documents", response_model=DocumentListResponse)
async def list_documents(
    skip: int = Query(0, description="Number of documents to skip"),
    limit: int = Query(50, description="Maximum number of documents to return"),
    file_type: Optional[str] = Query(None, description="Filter by file type"),
    processed_only: bool = Query(False, description="Only return processed documents"),
    db: AsyncSession = Depends(get_db)
) -> DocumentListResponse:
    """List uploaded documents.
    
    Args:
        skip: Number of documents to skip
        limit: Maximum number of documents to return
        file_type: Filter by file type
        processed_only: Only return processed documents
        
    Returns:
        List of documents with metadata
    """
    try:
        # Build the base query
        query = select(
            DocumentDB.id,
            DocumentDB.filename,
            DocumentDB.original_filename,
            DocumentDB.file_type,
            DocumentDB.file_size,
            DocumentDB.upload_date,
            DocumentDB.is_processed,
            DocumentDB.processing_error,
            DocumentDB.content_hash,
            func.count(DocumentChunkDB.id).label('chunk_count')
        ).select_from(
            DocumentDB.__table__.outerjoin(DocumentChunkDB.__table__)
        ).where(
            DocumentDB.is_deleted == False
        ).group_by(
            DocumentDB.id,
            DocumentDB.filename,
            DocumentDB.original_filename,
            DocumentDB.file_type,
            DocumentDB.file_size,
            DocumentDB.upload_date,
            DocumentDB.is_processed,
            DocumentDB.processing_error,
            DocumentDB.content_hash
        )
        
        # Apply filters
        if processed_only:
            query = query.where(DocumentDB.is_processed == True)
        
        if file_type:
            query = query.where(DocumentDB.file_type == file_type)
        
        # Apply pagination
        query = query.offset(skip).limit(limit)
        
        # Execute the query
        result = await db.execute(query)
        rows = result.fetchall()
        
        # Convert to response format
        documents = []
        total_size = 0
        
        for row in rows:
            doc_dict = {
                "id": row.id,
                "filename": row.filename,
                "original_filename": row.original_filename,
                "file_type": row.file_type,
                "file_size": row.file_size,
                "upload_date": row.upload_date.isoformat() if row.upload_date else None,
                "is_processed": row.is_processed,
                "processing_error": row.processing_error,
                "content_hash": row.content_hash,
                "chunk_count": row.chunk_count or 0
            }
            documents.append(doc_dict)
            total_size += row.file_size
        
        return {
            "documents": documents,
            "total_count": len(documents),
            "total_size_bytes": total_size
        }
        
    except Exception as e:
        logger.error(f"Failed to list documents: {e}")
        import traceback
        logger.error(f"Traceback: {traceback.format_exc()}")
        return {
            "documents": [],
            "total_count": 0,
            "total_size_bytes": 0
        }


@router.delete("/documents/{document_id}")
async def delete_document(
    document_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Delete a document and its associated chunks.
    
    Args:
        document_id: ID of document to delete
        db: Database session
        
    Returns:
        Success message
    """
    try:
        stmt = select(DocumentDB).where(
            and_(
                DocumentDB.id == document_id,
                DocumentDB.is_deleted == False
            )
        )
        result = await db.execute(stmt)
        document = result.scalar_one_or_none()
        
        if not document:
            raise HTTPException(status_code=404, detail="Document not found")
        
        if ingestion_service:
            try:
                async with ingestion_service.async_session() as session:
                    await ingestion_service._delete_document_chunks(session, document_id)
                    await session.commit()
            except Exception as e:
                logger.warning(f"Failed to delete document chunks from vector store: {e}")
        
        # Soft delete document
        document.is_deleted = True
        document.deleted_at = datetime.utcnow()
        await db.commit()
        
        # Delete file from disk
        try:
            files_dir = Path("./data/files")
            file_path = files_dir / document.filename
            if file_path.exists():
                file_path.unlink()
        except Exception as e:
            logger.warning(f"Failed to delete file {document.filename}: {e}")
        
        logger.info(f"Deleted document {document_id}: {document.original_filename}")
        
        return {"message": "Document deleted successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to delete document {document_id}: {e}")
        raise HTTPException(status_code=500, detail="Failed to delete document")


@router.post("/documents/{document_id}/process")
async def process_document(
    document_id: int,
    background_tasks: BackgroundTasks,
    request: Optional[DocumentProcessingRequest] = None,
    db: AsyncSession = Depends(get_db)
):
    """Process a document for RAG search.
    
    Args:
        document_id: ID of document to process
        background_tasks: Background task manager
        request: Processing parameters
        db: Database session
        
    Returns:
        Processing status
    """
    if not ingestion_service:
        raise HTTPException(status_code=503, detail="Ingestion service not available")
    
    try:
        stmt = select(DocumentDB).where(
            and_(
                DocumentDB.id == document_id,
                DocumentDB.is_deleted == False
            )
        )
        result = await db.execute(stmt)
        document = result.scalar_one_or_none()
        
        if not document:
            raise HTTPException(status_code=404, detail="Document not found")
        
        if request:
            chunk_size = request.chunk_size
            chunk_overlap = request.chunk_overlap
            force_reprocess = request.force_reprocess
        else:
            chunk_size = 1000
            chunk_overlap = 200
            force_reprocess = False
        
        background_tasks.add_task(
            process_document_background,
            document_id,
            chunk_size,
            chunk_overlap
        )
        
        return ProcessingStatus(
            status=DocumentStatus.PROCESSING,
            progress_percent=0.0
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to start processing for document {document_id}: {e}")
        raise HTTPException(status_code=500, detail="Failed to start processing")


@router.post("/conversations/{session_id}/process")
async def process_conversation(
    session_id: str,
    background_tasks: BackgroundTasks,
    request: Optional[ConversationProcessingRequest] = None
):
    """Process a conversation for RAG search.
    
    Args:
        session_id: ID of conversation to process
        background_tasks: Background task manager
        request: Processing parameters
        
    Returns:
        Processing status
    """
    if not ingestion_service:
        raise HTTPException(status_code=503, detail="Ingestion service not available")
    
    try:
        if request:
            chunk_size = request.chunk_size
            force_reprocess = request.force_reprocess
        else:
            chunk_size = 1500
            force_reprocess = False
        
        background_tasks.add_task(
            process_conversation_background,
            session_id,
            chunk_size,
            force_reprocess
        )
        
        return ProcessingStatus(
            status=DocumentStatus.PROCESSING,
            progress_percent=0.0
        )
        
    except Exception as e:
        logger.error(f"Failed to start processing for conversation {session_id}: {e}")
        raise HTTPException(status_code=500, detail="Failed to start processing")


async def process_conversation_background(session_id: str, chunk_size: int, force_reprocess: bool):
    """Background task to process conversation."""
    if not ingestion_service:
        logger.error("Ingestion service not available")
        return
    
    try:
        result = await ingestion_service.ingest_conversation(
            session_id=session_id,
            chunk_size=chunk_size,
            force_reprocess=force_reprocess
        )
        logger.info(f"Background processing completed for conversation {session_id}: {result}")
    except Exception as e:
        logger.error(f"Background processing failed for conversation {session_id}: {e}")


@router.post("/search", response_model=SearchResponse)
async def search(request: SearchRequest):
    """Perform semantic search across documents and conversations.
    
    Args:
        request: Search parameters
        
    Returns:
        Search results with similarity scores
    """
    if not retrieval_service:
        raise HTTPException(status_code=503, detail="Retrieval service not available")
    
    try:
        response = await retrieval_service.search(request)
        return response
        
    except Exception as e:
        logger.error(f"Search failed: {e}")
        raise HTTPException(status_code=500, detail=f"Search failed: {str(e)}")


@router.post("/context", response_model=RAGContextResponse)
async def generate_context(request: RAGContextRequest):
    """Generate RAG context for a query.
    
    Args:
        request: Context generation parameters
        
    Returns:
        RAG context with sources and search results
    """
    if not retrieval_service:
        raise HTTPException(status_code=503, detail="Retrieval service not available")
    
    try:
        response = await retrieval_service.generate_rag_context(request)
        return response
        
    except Exception as e:
        logger.error(f"Context generation failed: {e}")
        raise HTTPException(status_code=500, detail=f"Context generation failed: {str(e)}")


@router.get("/stats", response_model=RAGStats)
async def get_rag_stats():
    """Get RAG system statistics.
    
    Returns:
        Statistics about documents, chunks, and processing
    """
    if not ingestion_service:
        raise HTTPException(status_code=503, detail="Ingestion service not available")
    
    try:
        stats = await ingestion_service.get_ingestion_stats()
        
        return RAGStats(
            total_documents=stats.get("documents", {}).get("total", 0),
            total_document_chunks=stats.get("chunks", {}).get("document_chunks", 0),
            total_conversation_chunks=stats.get("chunks", {}).get("conversation_chunks", 0),
            total_storage_size_bytes=0,  # TODO: Calculate actual storage size
            processed_documents=stats.get("documents", {}).get("processed", 0),
            failed_documents=stats.get("documents", {}).get("failed", 0),
            average_chunk_size=stats.get("storage", {}).get("avg_doc_chunk_tokens", 0.0),
            most_recent_upload=None,  # TODO: Get from database
            most_recent_processing=None  # TODO: Get from database
        )
        
    except Exception as e:
        logger.error(f"Failed to get RAG stats: {e}")
        raise HTTPException(status_code=500, detail="Failed to retrieve statistics")


@router.post("/batch/process-conversations")
async def batch_process_conversations(
    background_tasks: BackgroundTasks,
    limit: Optional[int] = None,
    min_messages: int = 2
):
    """Batch process multiple conversations for RAG search.
    
    Args:
        background_tasks: Background task manager
        limit: Maximum number of conversations to process
        min_messages: Minimum number of messages required
        
    Returns:
        Batch processing status
    """
    if not ingestion_service:
        raise HTTPException(status_code=503, detail="Ingestion service not available")
    
    try:
        background_tasks.add_task(
            batch_process_conversations_background,
            limit,
            min_messages
        )
        
        return {"message": "Batch processing started", "limit": limit, "min_messages": min_messages}
        
    except Exception as e:
        logger.error(f"Failed to start batch processing: {e}")
        raise HTTPException(status_code=500, detail="Failed to start batch processing")


async def batch_process_conversations_background(limit: Optional[int], min_messages: int):
    """Background task for batch conversation processing."""
    if not ingestion_service:
        logger.error("Ingestion service not available")
        return
    
    try:
        result = await ingestion_service.batch_ingest_conversations(
            limit=limit,
            min_messages=min_messages
        )
        logger.info(f"Batch processing completed: {result}")
    except Exception as e:
        logger.error(f"Batch processing failed: {e}")


async def init_rag_services(async_session_factory, config):
    """Initialize RAG services."""
    global embedding_service, document_parser, vector_store, retrieval_service, ingestion_service
    
    try:
        # Initialize services
        embedding_service = EmbeddingService()
        document_parser = DocumentParser()
        vector_store = VectorStore()
        retrieval_service = RetrievalService(embedding_service, vector_store)
        ingestion_service = IngestionService(
            embedding_service, vector_store, document_parser, async_session_factory
        )
        
        # Initialize all services
        await ingestion_service.initialize()
        
        logger.info("RAG services initialized successfully")
        
    except Exception as e:
        logger.error(f"Failed to initialize RAG services: {e}")
        raise


async def close_rag_services():
    """Close RAG services."""
    global embedding_service, document_parser, vector_store, retrieval_service, ingestion_service
    
    if ingestion_service:
        await ingestion_service.close()
    if retrieval_service:
        await retrieval_service.close()
    if vector_store:
        await vector_store.close()
    if embedding_service:
        await embedding_service.close()
    if document_parser:
        await document_parser.close()
    
    logger.info("RAG services closed")
