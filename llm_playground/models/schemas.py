"""Pydantic models for request/response schemas."""

from enum import Enum
from typing import Any, Dict, List, Optional, Union
from pydantic import BaseModel, Field


class InferenceBackend(str, Enum):
    """Supported inference backends."""
    TRANSFORMERS = "transformers"
    LLAMA_CPP = "llama_cpp"
    VLLM = "vllm"
    OLLAMA = "ollama"


class GenerationMode(str, Enum):
    """Generation modes supported by the API."""
    GENERATION = "generation"
    ASSISTANT = "assistant"


class Message(BaseModel):
    """A single message in a conversation."""
    role: str = Field(..., description="Role of the message sender (system, user, assistant)")
    content: str = Field(..., description="Content of the message")


class GenerationParameters(BaseModel):
    """Configurable generation parameters."""
    temperature: float = Field(default=0.7, ge=0.0, le=2.0, description="Sampling temperature")
    top_p: float = Field(default=0.9, ge=0.0, le=1.0, description="Nucleus sampling parameter")
    top_k: int = Field(default=50, ge=1, description="Top-k sampling parameter")
    max_tokens: int = Field(default=512, ge=1, le=4096, description="Maximum tokens to generate")
    repetition_penalty: float = Field(default=1.1, ge=0.0, le=2.0, description="Repetition penalty")
    stop_sequences: Optional[List[str]] = Field(default=None, description="Stop sequences")


class GenerationRequest(BaseModel):
    """Request for text generation."""
    prompt: str = Field(..., description="Input prompt for generation")
    parameters: Optional[GenerationParameters] = Field(default_factory=GenerationParameters)


class AssistantRequest(BaseModel):
    """Request for assistant mode conversation."""
    messages: List[Message] = Field(..., description="Conversation messages")
    system_prompt: Optional[str] = Field(default=None, description="System prompt")
    parameters: Optional[GenerationParameters] = Field(default_factory=GenerationParameters)


class GenerationResponse(BaseModel):
    """Response from text generation."""
    generated_text: str = Field(..., description="Generated text")
    prompt: str = Field(..., description="Original prompt")
    parameters_used: GenerationParameters = Field(..., description="Parameters used for generation")
    backend: InferenceBackend = Field(..., description="Backend used for generation")
    model_name: str = Field(..., description="Name of the model used")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional metadata")


class AssistantResponse(BaseModel):
    """Response from assistant mode."""
    message: Message = Field(..., description="Assistant's response message")
    conversation: List[Message] = Field(..., description="Full conversation history")
    parameters_used: GenerationParameters = Field(..., description="Parameters used for generation")
    backend: InferenceBackend = Field(..., description="Backend used for generation")
    model_name: str = Field(..., description="Name of the model used")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional metadata")


class HealthResponse(BaseModel):
    """Health check response."""
    status: str = Field(..., description="Service status")
    backend: InferenceBackend = Field(..., description="Active backend")
    model_name: str = Field(..., description="Loaded model name")
    model_loaded: bool = Field(..., description="Whether model is loaded")


class ErrorResponse(BaseModel):
    """Error response."""
    error: str = Field(..., description="Error message")
    details: Optional[str] = Field(default=None, description="Additional error details")


# Session-based conversation schemas
class StartConversationRequest(BaseModel):
    """Request to start a new conversation session."""
    system_prompt: Optional[str] = Field(default=None, description="System prompt for the conversation")
    parameters: Optional[GenerationParameters] = Field(default_factory=GenerationParameters)


class StartConversationResponse(BaseModel):
    """Response when starting a new conversation."""
    session_id: str = Field(..., description="Unique session identifier")
    system_prompt: Optional[str] = Field(default=None, description="System prompt used")
    created_at: str = Field(..., description="Session creation timestamp")


class ChatMessageRequest(BaseModel):
    """Request to send a message in an existing conversation."""
    message: str = Field(..., description="User message content")
    parameters: Optional[GenerationParameters] = Field(default_factory=GenerationParameters)


class ChatMessageResponse(BaseModel):
    """Response from sending a message in conversation."""
    session_id: str = Field(..., description="Session identifier")
    assistant_message: Message = Field(..., description="Assistant's response message")
    conversation_length: int = Field(..., description="Total number of messages in conversation")
    parameters_used: GenerationParameters = Field(..., description="Parameters used for generation")
    backend: InferenceBackend = Field(..., description="Backend used for generation")
    model_name: str = Field(..., description="Name of the model used")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional metadata")


class ConversationSummary(BaseModel):
    """Summary information about a conversation."""
    session_id: str = Field(..., description="Session identifier")
    created_at: str = Field(..., description="Creation timestamp")
    last_updated: str = Field(..., description="Last update timestamp")
    message_count: int = Field(..., description="Number of messages in conversation")
    system_prompt: Optional[str] = Field(default=None, description="System prompt")
    model_name: Optional[str] = Field(default=None, description="Model used")
    backend: Optional[InferenceBackend] = Field(default=None, description="Backend used")


class ConversationHistoryResponse(BaseModel):
    """Response containing full conversation history."""
    session_id: str = Field(..., description="Session identifier")
    messages: List[Message] = Field(..., description="All messages in the conversation")
    metadata: ConversationSummary = Field(..., description="Conversation metadata")


class ConversationListResponse(BaseModel):
    """Response containing list of conversations."""
    conversations: List[ConversationSummary] = Field(..., description="List of conversation summaries")
    total_count: int = Field(..., description="Total number of conversations")


class ConversationStatsResponse(BaseModel):
    """Response containing conversation statistics."""
    total_conversations: int = Field(..., description="Total number of conversations")
    total_messages: int = Field(..., description="Total number of messages across all conversations")
    total_size_bytes: int = Field(..., description="Total storage size in bytes")
    active_sessions_in_memory: int = Field(..., description="Sessions currently cached in memory")
    storage_directory: str = Field(..., description="Storage directory path")
