"""Core services for generation and assistant functionality."""

import logging
from datetime import datetime
from typing import List, Optional

from ..models.schemas import (
    GenerationRequest,
    GenerationResponse,
    AssistantRequest,
    AssistantResponse,
    GenerationParameters,
    Message,
    ChatMessageRequest,
    ChatMessageResponse,
    StartConversationRequest,
    StartConversationResponse,
    ConversationSummary,
    ConversationHistoryResponse,
    ConversationListResponse,
    ConversationStatsResponse,
)
from ..backends.factory import backend_manager
from .sql_conversation import SQLConversationManager, ConversationMetadata

logger = logging.getLogger(__name__)


class GenerationService:
    """Service for handling text generation requests."""

    async def generate(self, request: GenerationRequest) -> GenerationResponse:
        """Generate text based on the request.
        
        Args:
            request: Generation request
            
        Returns:
            Generation response
            
        Raises:
            RuntimeError: If no model is loaded
        """
        backend = backend_manager.current_backend
        if backend is None:
            raise RuntimeError("No model loaded")
        
        logger.info(f"Generating text with prompt length: {len(request.prompt)}")
        
        parameters = request.parameters or GenerationParameters()
        
        response = await backend.generate(request.prompt, parameters)
        
        logger.info(f"Generated {len(response.generated_text)} characters")
        
        return response


class AssistantService:
    """Service for handling assistant/chat requests."""

    async def chat(self, request: AssistantRequest) -> AssistantResponse:
        """Generate an assistant response based on the request.
        
        Args:
            request: Assistant request
            
        Returns:
            Assistant response
            
        Raises:
            RuntimeError: If no model is loaded
        """
        backend = backend_manager.current_backend
        if backend is None:
            raise RuntimeError("No model loaded")
        
        logger.info(f"Processing chat request with {len(request.messages)} messages")
        
        parameters = request.parameters or GenerationParameters()
        
        response = await backend.chat(
            request.messages,
            request.system_prompt,
            parameters
        )
        
        logger.info(f"Generated assistant response: {len(response.message.content)} characters")
        
        return response


class HealthService:
    """Service for health checks and system status."""

    async def get_health(self) -> dict:
        """Get system health status.
        
        Returns:
            Health status information
        """
        backend = backend_manager.current_backend
        is_loaded = await backend_manager.is_model_loaded()
        
        health_data = {
            "status": "healthy" if is_loaded else "no_model_loaded",
            "model_loaded": is_loaded,
            "backend": backend_manager.get_backend_type(),
            "model_name": backend_manager.get_model_name(),
        }
        
        if is_loaded and backend:
            model_info = await backend_manager.get_model_info()
            health_data["model_info"] = model_info
        
        return health_data


class ConversationService:
    """Service for managing session-based conversations with file persistence."""

    def __init__(self, conversation_manager: SQLConversationManager):
        self.conversation_manager = conversation_manager

    async def start_conversation(self, request: StartConversationRequest) -> StartConversationResponse:
        """Start a new conversation session.
        
        Args:
            request: Start conversation request
            
        Returns:
            Start conversation response with session ID
        """
        backend = backend_manager.current_backend
        if backend is None:
            raise RuntimeError("No model loaded")

        model_info = await backend_manager.get_model_info()
        model_name = backend_manager.get_model_name()
        backend_type = backend_manager.get_backend_type()

        session_id = await self.conversation_manager.create_session(
            system_prompt=request.system_prompt,
            model_name=model_name,
            backend=backend_type,
        )

        logger.info(f"Started new conversation session: {session_id}")

        return StartConversationResponse(
            session_id=session_id,
            system_prompt=request.system_prompt,
            created_at=datetime.utcnow().isoformat(),
        )

    async def send_message(self, session_id: str, request: ChatMessageRequest) -> ChatMessageResponse:
        """Send a message in an existing conversation.
        
        Args:
            session_id: Session identifier
            request: Chat message request
            
        Returns:
            Chat message response
            
        Raises:
            ValueError: If session doesn't exist
            RuntimeError: If no model is loaded
        """
        backend = backend_manager.current_backend
        if backend is None:
            raise RuntimeError("No model loaded")

        if not await self.conversation_manager.session_exists(session_id):
            raise ValueError(f"Session {session_id} not found")

        messages = await self.conversation_manager.get_conversation(session_id)

        user_message = Message(role="user", content=request.message)
        await self.conversation_manager.add_message(session_id, user_message, request.parameters)

        messages.append(user_message)

        metadata = await self.conversation_manager.get_session_metadata(session_id)
        system_prompt = metadata.system_prompt if metadata else None

        assistant_request = AssistantRequest(
            messages=messages,
            system_prompt=system_prompt,
            parameters=request.parameters,
        )

        assistant_response = await assistant_service.chat(assistant_request)

        await self.conversation_manager.add_message(
            session_id, 
            assistant_response.message, 
            request.parameters,
            assistant_response.metadata
        )

        logger.info(f"Processed message in session {session_id}")

        return ChatMessageResponse(
            session_id=session_id,
            assistant_message=assistant_response.message,
            conversation_length=len(messages) + 1,  # +1 for the assistant response
            parameters_used=assistant_response.parameters_used,
            backend=assistant_response.backend,
            model_name=assistant_response.model_name,
            metadata=assistant_response.metadata,
        )

    async def get_conversation_history(self, session_id: str) -> ConversationHistoryResponse:
        """Get the full conversation history for a session.
        
        Args:
            session_id: Session identifier
            
        Returns:
            Conversation history response
            
        Raises:
            ValueError: If session doesn't exist
        """
        if not await self.conversation_manager.session_exists(session_id):
            raise ValueError(f"Session {session_id} not found")

        messages = await self.conversation_manager.get_conversation(session_id)
        metadata = await self.conversation_manager.get_session_metadata(session_id)

        if metadata is None:
            raise ValueError(f"Session metadata not found for {session_id}")

        conversation_summary = ConversationSummary(
            session_id=session_id,
            created_at=metadata.created_at.isoformat(),
            last_updated=metadata.last_updated.isoformat(),
            message_count=metadata.message_count,
            system_prompt=metadata.system_prompt,
            model_name=metadata.model_name,
            backend=metadata.backend,
        )

        return ConversationHistoryResponse(
            session_id=session_id,
            messages=messages,
            metadata=conversation_summary,
        )

    async def list_conversations(self) -> ConversationListResponse:
        """List all available conversations.
        
        Returns:
            List of conversation summaries
        """
        session_ids = await self.conversation_manager.list_sessions()
        conversations = []

        for session_id in session_ids:
            metadata = await self.conversation_manager.get_session_metadata(session_id)
            if metadata:
                summary = ConversationSummary(
                    session_id=session_id,
                    created_at=metadata.created_at.isoformat(),
                    last_updated=metadata.last_updated.isoformat(),
                    message_count=metadata.message_count,
                    system_prompt=metadata.system_prompt,
                    model_name=metadata.model_name,
                    backend=metadata.backend,
                )
                conversations.append(summary)

        logger.info(f"Listed {len(conversations)} conversations")

        return ConversationListResponse(
            conversations=conversations,
            total_count=len(conversations),
        )

    async def delete_conversation(self, session_id: str) -> bool:
        """Delete a conversation session.
        
        Args:
            session_id: Session identifier
            
        Returns:
            True if deleted, False if not found
        """
        deleted = await self.conversation_manager.delete_session(session_id)
        
        if deleted:
            logger.info(f"Deleted conversation session: {session_id}")
        else:
            logger.warning(f"Attempted to delete non-existent session: {session_id}")
        
        return deleted

    async def get_conversation_stats(self) -> ConversationStatsResponse:
        """Get conversation statistics.
        
        Returns:
            Conversation statistics
        """
        try:
            stats = await self.conversation_manager.get_stats()
            
            # Handle different storage types (JSONL vs SQL)
            storage_info = stats.get("storage_directory", stats.get("database_url", "Unknown"))
            
            # For SQL storage, estimate size based on message count
            total_size_bytes = stats.get("total_size_bytes", 0)
            if total_size_bytes == 0 and stats.get("storage_type") == "sql":
                # Rough estimate: average 100 bytes per message
                total_size_bytes = stats.get("total_messages", 0) * 100
            
            return ConversationStatsResponse(
                total_conversations=stats.get("total_conversations", 0),
                total_messages=stats.get("total_messages", 0),
                total_size_bytes=total_size_bytes,
                active_sessions_in_memory=stats.get("active_sessions_in_memory", 0),
                storage_directory=storage_info,
            )
        except Exception as e:
            logger.error(f"Failed to get conversation stats: {e}")
            return ConversationStatsResponse(
                total_conversations=0,
                total_messages=0,
                total_size_bytes=0,
                active_sessions_in_memory=0,
                storage_directory="Error retrieving stats",
            )


generation_service = GenerationService()
assistant_service = AssistantService()
health_service = HealthService()

conversation_service: Optional[ConversationService] = None
