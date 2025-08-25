"""FastAPI application for the LLM playground."""

import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Dict

from fastapi import FastAPI, HTTPException, status, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from ..models.schemas import (
    GenerationRequest,
    GenerationResponse,
    AssistantRequest,
    AssistantResponse,
    HealthResponse,
    ErrorResponse,
    StartConversationRequest,
    StartConversationResponse,
    ChatMessageRequest,
    ChatMessageResponse,
    ConversationHistoryResponse,
    ConversationListResponse,
    ConversationStatsResponse,
)
from ..core.services import generation_service, assistant_service, health_service, conversation_service
from ..core.sql_conversation import SQLConversationManager, SQLConversationStorage
from ..models.database import get_database_url
from ..backends.factory import backend_manager
from ..config.settings import AppSettings
from .rag import router as rag_router, init_rag_services, close_rag_services, ingestion_service

logger = logging.getLogger(__name__)

settings: AppSettings = None

async def process_conversation_for_rag(session_id: str):
    """Background task to process conversation for RAG search."""
    try:
        if ingestion_service:
            await ingestion_service.ingest_conversation_history(session_id)
            logger.info(f"RAG: Processed conversation {session_id} for search")
    except Exception as e:
        logger.error(f"RAG: Failed to process conversation {session_id}: {e}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application lifespan events."""
    global settings
    
    logger.info("Starting LLM Playground API")
    
    try:
        # Load model on startup
        if settings:
            model_config = settings.get_active_model_config()
            backend_config = settings.get_backend_config(model_config.backend).model_dump()
            
            logger.info(f"Loading model: {model_config.name}")
            await backend_manager.load_model(model_config, backend_config)
            logger.info("Model loaded successfully")
            
            # Initialize conversation services if enabled
            if settings.conversation.enabled:
                from ..core.services import ConversationService
                
                # Initialize SQL storage
                database_url = get_database_url(
                    url=settings.database.url,
                    host=settings.database.host,
                    port=settings.database.port,
                    database=settings.database.database,
                    username=settings.database.username,
                    password=settings.database.password
                )
                
                sql_storage = SQLConversationStorage(
                    database_url=database_url,
                    echo=settings.database.echo,
                    pool_size=settings.database.pool_size,
                    max_overflow=settings.database.max_overflow,
                    pool_timeout=settings.database.pool_timeout
                )
                
                # Create database tables
                await sql_storage.create_tables()
                
                conversation_manager = SQLConversationManager(sql_storage)
                logger.info(f"Conversation system initialized with SQL storage: {database_url}")
                
                # Set global conversation service
                global conversation_service
                conversation_service = ConversationService(conversation_manager)
                
                # Initialize RAG services
                try:
                    await init_rag_services(sql_storage.async_session, settings)
                    logger.info("RAG services initialized successfully")
                except Exception as e:
                    logger.warning(f"Failed to initialize RAG services: {e}")
        
        yield  # Application is running
        
    except Exception as e:
        logger.error(f"Failed to start application: {e}")
        raise
    
    finally:
        # Cleanup on shutdown
        logger.info("Shutting down LLM Playground API")
        
        # Close RAG services
        try:
            await close_rag_services()
            logger.info("RAG services closed")
        except Exception as e:
            logger.warning(f"Error closing RAG services: {e}")
        
        await backend_manager.unload_model()
        logger.info("Model unloaded")
        
        # Close database connections
        if (settings and settings.conversation.enabled and 
            conversation_service and hasattr(conversation_service, 'conversation_manager') and
            hasattr(conversation_service.conversation_manager, 'close')):
            await conversation_service.conversation_manager.close()
            logger.info("Database connections closed")


def create_app(app_settings: AppSettings) -> FastAPI:
    """Create and configure the FastAPI application.
    
    Args:
        app_settings: Application settings
        
    Returns:
        Configured FastAPI application
    """
    global settings
    settings = app_settings
    
    app = FastAPI(
        title="LLM Playground",
        description="A highly configurable API for multiple LLM inference backends",
        version="0.1.0",
        lifespan=lifespan,
    )
    
    # Add CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # Configure as needed
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    @app.exception_handler(RuntimeError)
    async def runtime_error_handler(request, exc):
        logger.error(f"Runtime error: {exc}")
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=ErrorResponse(error=str(exc)).model_dump()
        )
    
    @app.exception_handler(ValueError)
    async def value_error_handler(request, exc):
        logger.error(f"Value error: {exc}")
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content=ErrorResponse(error=str(exc)).model_dump()
        )
    
    @app.get("/", response_model=Dict[str, Any])
    async def root():
        """Root endpoint with basic information."""
        endpoints = {
            "health": "/health",
            "generate": "/generate",
            "chat": "/chat (legacy stateless)",
            "models": "/models",
            "docs": "/docs",
        }
        
        if settings.conversation.enabled:
            endpoints.update({
                "start_conversation": "/conversations/start",
                "send_message": "/conversations/{session_id}/message",
                "get_conversation": "/conversations/{session_id}",
                "list_conversations": "/conversations",
                "delete_conversation": "/conversations/{session_id}",
                "conversation_stats": "/conversations/stats",
            })
        
        return {
            "name": "LLM Playground",
            "version": "0.1.0",
            "description": "A highly configurable API for multiple LLM inference backends",
            "conversation_enabled": settings.conversation.enabled,
            "endpoints": endpoints,
        }
    
    @app.get("/health", response_model=HealthResponse)
    async def health_check():
        """Health check endpoint."""
        try:
            health_data = await health_service.get_health()
            
            return HealthResponse(
                status=health_data["status"],
                backend=health_data["backend"],
                model_name=health_data["model_name"] or "none",
                model_loaded=health_data["model_loaded"]
            )
        except Exception as e:
            logger.error(f"Health check failed: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Health check failed: {str(e)}"
            )
    
    @app.post("/generate", response_model=GenerationResponse)
    async def generate_text(request: GenerationRequest):
        """Generate text from a prompt."""
        try:
            logger.info("Received generation request")
            response = await generation_service.generate(request)
            return response
        except RuntimeError as e:
            logger.error(f"Generation failed: {e}")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=str(e)
            )
        except Exception as e:
            logger.error(f"Unexpected error during generation: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Generation failed: {str(e)}"
            )
    
    @app.post("/chat", response_model=AssistantResponse)
    async def chat_assistant(request: AssistantRequest):
        """Chat with the assistant."""
        try:
            logger.info("Received chat request")
            response = await assistant_service.chat(request)
            return response
        except RuntimeError as e:
            logger.error(f"Chat failed: {e}")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=str(e)
            )
        except Exception as e:
            logger.error(f"Unexpected error during chat: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Chat failed: {str(e)}"
            )
    
    @app.get("/models", response_model=Dict[str, Any])
    async def list_models():
        """List available models and current configuration."""
        return {
            "active_model": settings.active_model,
            "models": {
                name: {
                    "name": config.name,
                    "backend": config.backend,
                    "template": config.template,
                }
                for name, config in settings.models.items()
            },
            "current_status": await health_service.get_health()
        }
    
    if settings.conversation.enabled:
        
        @app.post("/conversations/start", response_model=StartConversationResponse)
        async def start_conversation(request: StartConversationRequest):
            """Start a new conversation session."""
            try:
                if conversation_service is None:
                    raise HTTPException(
                        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                        detail="Conversation service not available"
                    )
                
                logger.info("Starting new conversation session")
                response = await conversation_service.start_conversation(request)
                return response
            except RuntimeError as e:
                logger.error(f"Failed to start conversation: {e}")
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail=str(e)
                )
            except Exception as e:
                logger.error(f"Unexpected error starting conversation: {e}")
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail=f"Failed to start conversation: {str(e)}"
                )
        
        @app.post("/conversations/{session_id}/message", response_model=ChatMessageResponse)
        async def send_message(session_id: str, request: ChatMessageRequest, background_tasks: BackgroundTasks):
            """Send a message in an existing conversation."""
            try:
                if conversation_service is None:
                    raise HTTPException(
                        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                        detail="Conversation service not available"
                    )
                
                logger.info(f"Sending message to session: {session_id}")
                response = await conversation_service.send_message(session_id, request)
                
                # Process conversation for RAG search after message is sent
                if ingestion_service:
                    background_tasks.add_task(
                        process_conversation_for_rag,
                        session_id
                    )
                
                return response
            except ValueError as e:
                logger.error(f"Session error: {e}")
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=str(e)
                )
            except RuntimeError as e:
                logger.error(f"Runtime error: {e}")
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail=str(e)
                )
            except Exception as e:
                logger.error(f"Unexpected error sending message: {e}")
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail=f"Failed to send message: {str(e)}"
                )
        
        @app.get("/conversations/stats", response_model=ConversationStatsResponse)
        async def get_conversation_stats():
            """Get conversation storage statistics."""
            try:
                if conversation_service is None:
                    raise HTTPException(
                        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                        detail="Conversation service not available"
                    )
                
                response = await conversation_service.get_conversation_stats()
                return response
            except Exception as e:
                logger.error(f"Unexpected error getting stats: {e}")
                logger.error(f"Stats error traceback: ", exc_info=True)
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail=f"Failed to get conversation stats: {str(e)}"
                )
        
        @app.get("/conversations/{session_id}", response_model=ConversationHistoryResponse)
        async def get_conversation_history(session_id: str):
            """Get the full conversation history for a session."""
            try:
                if conversation_service is None:
                    raise HTTPException(
                        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                        detail="Conversation service not available"
                    )
                
                response = await conversation_service.get_conversation_history(session_id)
                return response
            except ValueError as e:
                logger.error(f"Session error: {e}")
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=str(e)
                )
            except Exception as e:
                logger.error(f"Unexpected error getting conversation: {e}")
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail=f"Failed to get conversation: {str(e)}"
                )
        
        @app.get("/conversations", response_model=ConversationListResponse)
        async def list_conversations():
            """List all available conversations."""
            try:
                if conversation_service is None:
                    raise HTTPException(
                        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                        detail="Conversation service not available"
                    )
                
                response = await conversation_service.list_conversations()
                return response
            except Exception as e:
                logger.error(f"Unexpected error listing conversations: {e}")
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail=f"Failed to list conversations: {str(e)}"
                )
        
        @app.delete("/conversations/{session_id}")
        async def delete_conversation(session_id: str):
            """Delete a conversation session."""
            try:
                if conversation_service is None:
                    raise HTTPException(
                        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                        detail="Conversation service not available"
                    )
                
                deleted = await conversation_service.delete_conversation(session_id)
                if deleted:
                    return {"message": f"Conversation {session_id} deleted successfully"}
                else:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail=f"Conversation {session_id} not found"
                    )
            except HTTPException:
                raise
            except Exception as e:
                logger.error(f"Unexpected error deleting conversation: {e}")
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail=f"Failed to delete conversation: {str(e)}"
                )
        
    # Include RAG router
    app.include_router(rag_router)
    
    return app
