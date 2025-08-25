"""Abstract base classes and interfaces following SOLID principles."""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

from ..models.schemas import (
    GenerationParameters,
    GenerationResponse,
    AssistantResponse,
    Message,
    InferenceBackend,
)


class InferenceBackendInterface(ABC):
    """Abstract base class for inference backends following the Interface Segregation Principle."""

    @abstractmethod
    async def load_model(self, model_path: str, **kwargs) -> None:
        """Load a model for inference.
        
        Args:
            model_path: Path to the model
            **kwargs: Backend-specific configuration
        """
        pass

    @abstractmethod
    async def unload_model(self) -> None:
        """Unload the currently loaded model."""
        pass

    @abstractmethod
    async def is_model_loaded(self) -> bool:
        """Check if a model is currently loaded."""
        pass

    @abstractmethod
    async def get_model_info(self) -> Dict[str, Any]:
        """Get information about the currently loaded model."""
        pass

    @abstractmethod
    def get_backend_type(self) -> InferenceBackend:
        """Get the backend type."""
        pass


class GenerationInterface(ABC):
    """Interface for text generation capabilities."""

    @abstractmethod
    async def generate(
        self,
        prompt: str,
        parameters: GenerationParameters,
    ) -> GenerationResponse:
        """Generate text from a prompt.
        
        Args:
            prompt: Input prompt
            parameters: Generation parameters
            
        Returns:
            Generated text response
        """
        pass


class AssistantInterface(ABC):
    """Interface for assistant/chat capabilities."""

    @abstractmethod
    async def chat(
        self,
        messages: List[Message],
        system_prompt: Optional[str],
        parameters: GenerationParameters,
    ) -> AssistantResponse:
        """Generate a response in assistant mode.
        
        Args:
            messages: Conversation history
            system_prompt: Optional system prompt
            parameters: Generation parameters
            
        Returns:
            Assistant response
        """
        pass


class MessageTemplateInterface(ABC):
    """Interface for message template formatting."""

    @abstractmethod
    def format_messages(
        self,
        messages: List[Message],
        system_prompt: Optional[str] = None,
    ) -> str:
        """Format messages into a single prompt string.
        
        Args:
            messages: List of messages to format
            system_prompt: Optional system prompt
            
        Returns:
            Formatted prompt string
        """
        pass

    @abstractmethod
    def supports_system_prompt(self) -> bool:
        """Check if this template supports system prompts."""
        pass


class LLMBackend(InferenceBackendInterface, GenerationInterface, AssistantInterface):
    """Complete LLM backend interface combining all capabilities."""
    
    def __init__(self, template: Optional[MessageTemplateInterface] = None):
        self.template = template
        self._model_loaded = False
        self._model_info: Dict[str, Any] = {}

    async def is_model_loaded(self) -> bool:
        """Check if a model is currently loaded."""
        return self._model_loaded

    async def get_model_info(self) -> Dict[str, Any]:
        """Get information about the currently loaded model."""
        return self._model_info.copy()

    def set_template(self, template: MessageTemplateInterface) -> None:
        """Set the message template for this backend."""
        self.template = template
