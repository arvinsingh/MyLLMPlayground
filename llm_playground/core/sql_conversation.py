"""SQL-based conversation storage using SQLAlchemy and PostgreSQL."""

import logging
import uuid
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy import select, func, desc, and_
from sqlalchemy.exc import SQLAlchemyError

from ..models.database import Base, ConversationDB, MessageDB, get_database_url
from ..models.schemas import Message, GenerationParameters, InferenceBackend

logger = logging.getLogger(__name__)


class ConversationMetadata:
    """Metadata for a conversation session."""
    
    def __init__(
        self,
        session_id: str,
        created_at: datetime,
        system_prompt: Optional[str] = None,
        model_name: Optional[str] = None,
        backend: Optional[InferenceBackend] = None,
        last_parameters: Optional[GenerationParameters] = None,
    ):
        self.session_id = session_id
        self.created_at = created_at
        self.last_updated = created_at
        self.system_prompt = system_prompt
        self.model_name = model_name
        self.backend = backend
        self.last_parameters = last_parameters
        self.message_count = 0
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "session_id": self.session_id,
            "created_at": self.created_at.isoformat(),
            "last_updated": self.last_updated.isoformat(),
            "system_prompt": self.system_prompt,
            "model_name": self.model_name,
            "backend": self.backend.value if self.backend else None,
            "last_parameters": self.last_parameters.model_dump() if self.last_parameters else None,
            "message_count": self.message_count,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ConversationMetadata":
        """Create ConversationMetadata from dictionary."""
        created_at = datetime.fromisoformat(data["created_at"])
        last_updated = datetime.fromisoformat(data["last_updated"])
        
        backend = None
        if data.get("backend"):
            try:
                backend = InferenceBackend(data["backend"])
            except ValueError:
                pass
        
        last_parameters = None
        if data.get("last_parameters"):
            try:
                last_parameters = GenerationParameters(**data["last_parameters"])
            except Exception:
                pass
        
        metadata = cls(
            session_id=data["session_id"],
            created_at=created_at,
            system_prompt=data.get("system_prompt"),
            model_name=data.get("model_name"),
            backend=backend,
            last_parameters=last_parameters
        )
        
        metadata.last_updated = last_updated
        metadata.message_count = data.get("message_count", 0)
        
        return metadata


class SQLConversationStorage:
    """SQL-based conversation storage using SQLAlchemy."""
    
    def __init__(
        self, 
        database_url: str,
        echo: bool = False,
        pool_size: int = 5,
        max_overflow: int = 10,
        pool_timeout: int = 30
    ):
        """Initialize SQL conversation storage.
        
        Args:
            database_url: PostgreSQL connection URL
            echo: Whether to echo SQL queries for debugging
            pool_size: Connection pool size
            max_overflow: Maximum pool overflow
            pool_timeout: Pool timeout in seconds
        """
        self.database_url = database_url
        self.engine = create_async_engine(
            database_url,
            echo=echo,
            pool_size=pool_size,
            max_overflow=max_overflow,
            pool_timeout=pool_timeout,
            pool_pre_ping=True  # Validate connections before use
        )
        self.async_session = async_sessionmaker(
            self.engine, 
            expire_on_commit=False,
            class_=AsyncSession
        )
        self._metadata_cache: Dict[str, ConversationMetadata] = {}
        logger.info(f"Initialized SQL conversation storage with URL: {database_url}")
    
    async def create_tables(self) -> None:
        """Create database tables if they don't exist."""
        try:
            async with self.engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
            logger.info("Database tables created successfully")
        except SQLAlchemyError as e:
            logger.error(f"Failed to create database tables: {e}")
            raise
    
    async def close(self) -> None:
        """Close database connections."""
        await self.engine.dispose()
        logger.info("Database connections closed")
    
    async def save_metadata(self, metadata: ConversationMetadata) -> None:
        """Save conversation metadata."""
        try:
            async with self.async_session() as session:
                # Check if conversation exists
                stmt = select(ConversationDB).where(ConversationDB.session_id == metadata.session_id)
                result = await session.execute(stmt)
                existing = result.scalar_one_or_none()
                
                if existing:
                    # Update existing conversation
                    existing.last_updated = metadata.last_updated
                    existing.system_prompt = metadata.system_prompt
                    existing.model_name = metadata.model_name
                    existing.backend = metadata.backend.value if metadata.backend else None
                    existing.last_parameters = metadata.last_parameters.model_dump() if metadata.last_parameters else None
                    existing.message_count = metadata.message_count
                else:
                    # Create new conversation
                    db_conversation = ConversationDB(
                        session_id=metadata.session_id,
                        created_at=metadata.created_at,
                        last_updated=metadata.last_updated,
                        system_prompt=metadata.system_prompt,
                        model_name=metadata.model_name,
                        backend=metadata.backend.value if metadata.backend else None,
                        last_parameters=metadata.last_parameters.model_dump() if metadata.last_parameters else None,
                        message_count=metadata.message_count
                    )
                    session.add(db_conversation)
                
                await session.commit()
                
                # Update cache
                self._metadata_cache[metadata.session_id] = metadata
                logger.debug(f"Saved metadata for session: {metadata.session_id}")
                
        except SQLAlchemyError as e:
            logger.error(f"Failed to save metadata for {metadata.session_id}: {e}")
            raise
    
    async def load_metadata(self, session_id: str) -> Optional[ConversationMetadata]:
        """Load conversation metadata."""
        # Check cache first
        if session_id in self._metadata_cache:
            return self._metadata_cache[session_id]
        
        try:
            async with self.async_session() as session:
                stmt = select(ConversationDB).where(
                    and_(
                        ConversationDB.session_id == session_id,
                        ConversationDB.is_deleted == False
                    )
                )
                result = await session.execute(stmt)
                db_conversation = result.scalar_one_or_none()
                
                if not db_conversation:
                    return None
                
                # Convert to ConversationMetadata
                backend = None
                if db_conversation.backend:
                    try:
                        backend = InferenceBackend(db_conversation.backend)
                    except ValueError:
                        logger.warning(f"Invalid backend value: {db_conversation.backend}")
                
                last_parameters = None
                if db_conversation.last_parameters:
                    try:
                        last_parameters = GenerationParameters(**db_conversation.last_parameters)
                    except Exception as e:
                        logger.warning(f"Failed to parse last_parameters: {e}")
                
                metadata = ConversationMetadata(
                    session_id=db_conversation.session_id,
                    created_at=db_conversation.created_at,
                    system_prompt=db_conversation.system_prompt,
                    model_name=db_conversation.model_name,
                    backend=backend,
                    last_parameters=last_parameters
                )
                metadata.last_updated = db_conversation.last_updated
                metadata.message_count = db_conversation.message_count
                
                self._metadata_cache[session_id] = metadata
                logger.debug(f"Loaded metadata for session: {session_id}")
                
                return metadata
                
        except SQLAlchemyError as e:
            logger.error(f"Failed to load metadata for {session_id}: {e}")
            return None
    
    async def save_message(
        self, 
        session_id: str, 
        message: Message, 
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """Save a message to the conversation."""
        try:
            async with self.async_session() as session:
                # Get next sequence number
                stmt = select(func.coalesce(func.max(MessageDB.sequence_number), 0)).where(
                    MessageDB.session_id == session_id
                )
                result = await session.execute(stmt)
                max_seq = result.scalar() or 0
                
                # Create new message
                db_message = MessageDB(
                    session_id=session_id,
                    role=message.role,
                    content=message.content,
                    timestamp=datetime.utcnow(),
                    message_metadata=metadata,
                    sequence_number=max_seq + 1
                )
                
                session.add(db_message)
                await session.commit()
                
                logger.debug(f"Saved message for session {session_id}: {message.role}")
                
        except SQLAlchemyError as e:
            logger.error(f"Failed to save message for {session_id}: {e}")
            raise
    
    async def load_conversation(self, session_id: str) -> List[Message]:
        """Load all messages from a conversation."""
        try:
            async with self.async_session() as session:
                stmt = select(MessageDB).where(
                    and_(
                        MessageDB.session_id == session_id,
                        MessageDB.is_deleted == False
                    )
                ).order_by(MessageDB.sequence_number)
                
                result = await session.execute(stmt)
                db_messages = result.scalars().all()
                
                messages = [
                    Message(role=msg.role, content=msg.content)
                    for msg in db_messages
                ]
                
                logger.debug(f"Loaded {len(messages)} messages for session: {session_id}")
                return messages
                
        except SQLAlchemyError as e:
            logger.error(f"Failed to load conversation {session_id}: {e}")
            return []
    
    async def conversation_exists(self, session_id: str) -> bool:
        """Check if a conversation exists."""
        try:
            async with self.async_session() as session:
                stmt = select(ConversationDB.session_id).where(
                    and_(
                        ConversationDB.session_id == session_id,
                        ConversationDB.is_deleted == False
                    )
                )
                result = await session.execute(stmt)
                return result.scalar_one_or_none() is not None
                
        except SQLAlchemyError as e:
            logger.error(f"Failed to check if conversation exists {session_id}: {e}")
            return False
    
    async def list_conversations(self) -> List[str]:
        """List all conversation session IDs."""
        try:
            async with self.async_session() as session:
                stmt = select(ConversationDB.session_id).where(
                    ConversationDB.is_deleted == False
                ).order_by(desc(ConversationDB.last_updated))
                
                result = await session.execute(stmt)
                session_ids = [row[0] for row in result.fetchall()]
                
                logger.debug(f"Found {len(session_ids)} conversations")
                return session_ids
                
        except SQLAlchemyError as e:
            logger.error(f"Failed to list conversations: {e}")
            return []
    
    async def delete_conversation(self, session_id: str) -> bool:
        """Soft delete a conversation and its messages."""
        try:
            async with self.async_session() as session:
                # Soft delete conversation
                stmt = select(ConversationDB).where(ConversationDB.session_id == session_id)
                result = await session.execute(stmt)
                conversation = result.scalar_one_or_none()
                
                if not conversation:
                    return False
                
                conversation.is_deleted = True
                conversation.deleted_at = datetime.utcnow()
                
                # Soft delete all messages
                messages_stmt = select(MessageDB).where(MessageDB.session_id == session_id)
                messages_result = await session.execute(messages_stmt)
                for message in messages_result.scalars():
                    message.is_deleted = True
                    message.deleted_at = datetime.utcnow()
                
                await session.commit()
                
                # Remove from cache
                self._metadata_cache.pop(session_id, None)
                
                logger.info(f"Deleted conversation: {session_id}")
                return True
                
        except SQLAlchemyError as e:
            logger.error(f"Failed to delete conversation {session_id}: {e}")
            return False
    
    async def get_conversation_stats(self) -> Dict[str, Any]:
        """Get conversation statistics."""
        try:
            async with self.async_session() as session:
                conversations_stmt = select(func.count(ConversationDB.session_id)).where(
                    ConversationDB.is_deleted == False
                )
                conversations_result = await session.execute(conversations_stmt)
                total_conversations = conversations_result.scalar()
                
                messages_stmt = select(func.count(MessageDB.id)).where(
                    MessageDB.is_deleted == False
                )
                messages_result = await session.execute(messages_stmt)
                total_messages = messages_result.scalar()
                
                avg_messages = total_messages / total_conversations if total_conversations > 0 else 0
                
                recent_stmt = select(ConversationDB.last_updated).where(
                    ConversationDB.is_deleted == False
                ).order_by(desc(ConversationDB.last_updated)).limit(1)
                recent_result = await session.execute(recent_stmt)
                last_activity = recent_result.scalar_one_or_none()
                
                stats = {
                    "total_conversations": total_conversations,
                    "total_messages": total_messages,
                    "average_messages_per_conversation": round(avg_messages, 2),
                    "last_activity": last_activity.isoformat() if last_activity else None,
                    "storage_type": "sql",
                    "database_url": self.database_url.split('@')[-1] if '@' in self.database_url else self.database_url
                }
                
                logger.debug(f"Generated conversation stats: {stats}")
                return stats
                
        except SQLAlchemyError as e:
            logger.error(f"Failed to get conversation stats: {e}")
            return {
                "total_conversations": 0,
                "total_messages": 0,
                "average_messages_per_conversation": 0,
                "last_activity": None,
                "storage_type": "sql",
                "error": str(e)
            }


class SQLConversationManager:
    """Manages conversation sessions with SQL storage and in-memory cache."""
    
    def __init__(self, storage: SQLConversationStorage):
        self.storage = storage
        self._active_sessions: Dict[str, List[Message]] = {}
        self._session_metadata: Dict[str, ConversationMetadata] = {}
    
    async def create_session(
        self,
        system_prompt: Optional[str] = None,
        model_name: Optional[str] = None,
        backend: Optional[InferenceBackend] = None,
    ) -> str:
        """Create a new conversation session."""
        session_id = str(uuid.uuid4())
        
        metadata = ConversationMetadata(
            session_id=session_id,
            created_at=datetime.utcnow(),
            system_prompt=system_prompt,
            model_name=model_name,
            backend=backend,
        )
        
        await self.storage.save_metadata(metadata)
        
        self._active_sessions[session_id] = []
        self._session_metadata[session_id] = metadata
        
        logger.info(f"Created new conversation session: {session_id}")
        return session_id
    
    async def add_message(
        self,
        session_id: str,
        message: Message,
        parameters: Optional[GenerationParameters] = None,
        generation_metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Add a message to a conversation session."""
        if session_id not in self._active_sessions:
            await self._load_session(session_id)
        
        if session_id not in self._active_sessions:
            raise ValueError(f"Session {session_id} not found")
        
        self._active_sessions[session_id].append(message)
        
        if session_id in self._session_metadata:
            metadata = self._session_metadata[session_id]
            metadata.last_updated = datetime.utcnow()
            metadata.message_count += 1
            if parameters:
                metadata.last_parameters = parameters
            
            await self.storage.save_metadata(metadata)
        
        await self.storage.save_message(session_id, message, generation_metadata)
        
        logger.debug(f"Added message to session {session_id}: {message.role}")
    
    async def get_conversation(self, session_id: str) -> List[Message]:
        """Get the full conversation history for a session."""
        if session_id in self._active_sessions:
            return self._active_sessions[session_id].copy()
        
        messages = await self.storage.load_conversation(session_id)
        
        if messages:
            self._active_sessions[session_id] = messages
        
        return messages
    
    async def get_session_metadata(self, session_id: str) -> Optional[ConversationMetadata]:
        """Get metadata for a session."""
        if session_id in self._session_metadata:
            return self._session_metadata[session_id]
        
        metadata = await self.storage.load_metadata(session_id)
        if metadata:
            self._session_metadata[session_id] = metadata
        
        return metadata
    
    async def session_exists(self, session_id: str) -> bool:
        """Check if a session exists."""
        return (session_id in self._active_sessions or 
                await self.storage.conversation_exists(session_id))
    
    async def list_sessions(self) -> List[str]:
        """List all available session IDs."""
        return await self.storage.list_conversations()
    
    async def delete_session(self, session_id: str) -> bool:
        """Delete a conversation session."""
        self._active_sessions.pop(session_id, None)
        self._session_metadata.pop(session_id, None)
        
        return await self.storage.delete_conversation(session_id)
    
    async def _load_session(self, session_id: str) -> None:
        """Load a session from storage into memory."""
        messages = await self.storage.load_conversation(session_id)
        metadata = await self.storage.load_metadata(session_id)
        
        if messages:
            self._active_sessions[session_id] = messages
        if metadata:
            self._session_metadata[session_id] = metadata
    
    async def get_stats(self) -> Dict[str, Any]:
        """Get conversation statistics."""
        storage_stats = await self.storage.get_conversation_stats()
        
        return {
            **storage_stats,
            "active_sessions_in_memory": len(self._active_sessions),
            "cached_metadata": len(self._session_metadata),
        }
    
    async def close(self) -> None:
        """Close database connections."""
        await self.storage.close()
