"""SQLAlchemy database models for conversation storage."""

from sqlalchemy.ext.asyncio import AsyncAttrs
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy import String, Text, DateTime, Integer, Boolean, JSON, ForeignKey, Index, Float, LargeBinary
from datetime import datetime
from typing import List, Optional, Dict, Any


class Base(AsyncAttrs, DeclarativeBase):
    """Base class for all database models."""
    pass


class ConversationDB(Base):
    """Database model for conversations."""
    __tablename__ = "conversations"
    
    session_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    last_updated: Mapped[datetime] = mapped_column(
        DateTime, 
        default=datetime.utcnow, 
        onupdate=datetime.utcnow,
        nullable=False
    )
    system_prompt: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    model_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    backend: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    last_parameters: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    message_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    
    # Relationship to messages
    messages: Mapped[List["MessageDB"]] = relationship(
        "MessageDB", 
        back_populates="conversation",
        cascade="all, delete-orphan"
    )
    
    # Indexes for better performance
    __table_args__ = (
        Index('idx_conversations_created_at', 'created_at'),
        Index('idx_conversations_last_updated', 'last_updated'),
        Index('idx_conversations_backend', 'backend'),
        Index('idx_conversations_model_name', 'model_name'),
        Index('idx_conversations_not_deleted', 'is_deleted'),
    )


class MessageDB(Base):
    """Database model for messages within conversations."""
    __tablename__ = "messages"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(
        String(36), 
        ForeignKey("conversations.session_id", ondelete="CASCADE"),
        nullable=False
    )
    role: Mapped[str] = mapped_column(String(20), nullable=False)  # 'user', 'assistant', 'system'
    content: Mapped[str] = mapped_column(Text, nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    message_metadata: Mapped[Optional[Dict[str, Any]]] = mapped_column("metadata", JSON, nullable=True)
    sequence_number: Mapped[int] = mapped_column(Integer, nullable=False)
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    
    # Relationship to conversation
    conversation: Mapped["ConversationDB"] = relationship(
        "ConversationDB", 
        back_populates="messages"
    )
    
    # Indexes for better performance
    __table_args__ = (
        Index('idx_messages_session_sequence', 'session_id', 'sequence_number'),
        Index('idx_messages_timestamp', 'timestamp'),
        Index('idx_messages_role', 'role'),
        Index('idx_messages_not_deleted', 'is_deleted'),
        Index('idx_messages_session_id', 'session_id'),
    )


class DocumentDB(Base):
    """Database model for uploaded documents."""
    __tablename__ = "documents"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_type: Mapped[str] = mapped_column(String(50), nullable=False)  # 'pdf', 'docx', 'txt'
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)  # Size in bytes
    upload_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)  # SHA-256 hash
    document_metadata: Mapped[Optional[Dict[str, Any]]] = mapped_column("metadata", JSON, nullable=True)
    is_processed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    processing_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    
    # Relationship to chunks
    chunks: Mapped[List["DocumentChunkDB"]] = relationship(
        "DocumentChunkDB", 
        back_populates="document",
        cascade="all, delete-orphan"
    )
    
    # Indexes
    __table_args__ = (
        Index('idx_documents_filename', 'filename'),
        Index('idx_documents_file_type', 'file_type'),
        Index('idx_documents_upload_date', 'upload_date'),
        Index('idx_documents_content_hash', 'content_hash'),
        Index('idx_documents_not_deleted', 'is_deleted'),
        Index('idx_documents_processed', 'is_processed'),
    )


class DocumentChunkDB(Base):
    """Database model for document chunks (for RAG)."""
    __tablename__ = "document_chunks"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    document_id: Mapped[int] = mapped_column(
        Integer, 
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=False
    )
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)  # Order within document
    content: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)  # SHA-256 of content
    token_count: Mapped[int] = mapped_column(Integer, nullable=False)
    start_position: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # Start char position in original
    end_position: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)    # End char position in original
    chunk_metadata: Mapped[Optional[Dict[str, Any]]] = mapped_column("metadata", JSON, nullable=True)  # Page numbers, headers, etc.
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    
    # Relationship to document
    document: Mapped["DocumentDB"] = relationship(
        "DocumentDB", 
        back_populates="chunks"
    )
    
    # Indexes
    __table_args__ = (
        Index('idx_chunks_document_id', 'document_id'),
        Index('idx_chunks_document_index', 'document_id', 'chunk_index'),
        Index('idx_chunks_content_hash', 'content_hash'),
        Index('idx_chunks_created_at', 'created_at'),
    )


class ConversationChunkDB(Base):
    """Database model for conversation chunks (for RAG search over chat history)."""
    __tablename__ = "conversation_chunks"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(
        String(36), 
        ForeignKey("conversations.session_id", ondelete="CASCADE"),
        nullable=False
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)  # Combined messages content
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    message_ids: Mapped[List[int]] = mapped_column(JSON, nullable=False)  # List of message IDs in this chunk
    start_timestamp: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    end_timestamp: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    token_count: Mapped[int] = mapped_column(Integer, nullable=False)
    chunk_metadata: Mapped[Optional[Dict[str, Any]]] = mapped_column("metadata", JSON, nullable=True)  # Topic, participants, etc.
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, 
        default=datetime.utcnow, 
        onupdate=datetime.utcnow,
        nullable=False
    )
    
    # Relationship to conversation
    conversation: Mapped["ConversationDB"] = relationship("ConversationDB")
    
    # Indexes
    __table_args__ = (
        Index('idx_conv_chunks_session_id', 'session_id'),
        Index('idx_conv_chunks_timestamp', 'start_timestamp', 'end_timestamp'),
        Index('idx_conv_chunks_content_hash', 'content_hash'),
        Index('idx_conv_chunks_created_at', 'created_at'),
    )


def get_database_url(
    url: Optional[str] = None,
    host: str = "localhost",
    port: int = 5432,
    database: str = "llm_playground",
    username: str = "postgres",
    password: str = "password"
) -> str:
    """Generate database URL from components or return provided URL."""
    if url:
        return url
    return f"postgresql+asyncpg://{username}:{password}@{host}:{port}/{database}"
