"""Backend factory for creating and managing inference backends."""

import logging
from typing import Optional

from ..core.interfaces import LLMBackend, MessageTemplateInterface
from ..core.templates import get_template
from ..models.schemas import InferenceBackend
from ..config.settings import ModelConfig

from .transformers_backend import TransformersBackend
from .llama_cpp_backend import LlamaCppBackend
from .vllm_backend import VLLMBackend
from .ollama_backend import OllamaBackend

logger = logging.getLogger(__name__)


class BackendFactory:
    """Factory for creating inference backends."""

    @staticmethod
    def create_backend(
        backend_type: InferenceBackend,
        template: Optional[MessageTemplateInterface] = None
    ) -> LLMBackend:
        """Create a backend instance.
        
        Args:
            backend_type: Type of backend to create
            template: Optional message template
            
        Returns:
            Backend instance
            
        Raises:
            ValueError: If backend type is not supported
        """
        backend_map = {
            InferenceBackend.TRANSFORMERS: TransformersBackend,
            InferenceBackend.LLAMA_CPP: LlamaCppBackend,
            InferenceBackend.VLLM: VLLMBackend,
            InferenceBackend.OLLAMA: OllamaBackend,
        }
        
        if backend_type not in backend_map:
            raise ValueError(f"Unsupported backend type: {backend_type}")
        
        backend_class = backend_map[backend_type]
        return backend_class(template=template)

    @staticmethod
    def create_backend_from_config(model_config: ModelConfig) -> LLMBackend:
        """Create a backend instance from model configuration.
        
        Args:
            model_config: Model configuration
            
        Returns:
            Configured backend instance
        """
        template = get_template(model_config.template)
        
        backend = BackendFactory.create_backend(model_config.backend, template)
        
        logger.info(f"Created {model_config.backend} backend with {model_config.template} template")
        
        return backend


class BackendManager:
    """Manages the active backend instance."""

    def __init__(self):
        self._current_backend: Optional[LLMBackend] = None
        self._current_config: Optional[ModelConfig] = None

    @property
    def current_backend(self) -> Optional[LLMBackend]:
        """Get the current active backend."""
        return self._current_backend

    @property
    def current_config(self) -> Optional[ModelConfig]:
        """Get the current model configuration."""
        return self._current_config

    async def load_model(self, model_config: ModelConfig, backend_config: dict) -> None:
        """Load a model with the specified configuration.
        
        Args:
            model_config: Model configuration
            backend_config: Backend-specific configuration
        """
        await self.unload_model()
        
        self._current_backend = BackendFactory.create_backend_from_config(model_config)
        self._current_config = model_config
        
        load_kwargs = {**backend_config, **model_config.backend_config}
        
        await self._current_backend.load_model(model_config.path, **load_kwargs)
        
        logger.info(f"Successfully loaded model: {model_config.name}")

    async def unload_model(self) -> None:
        """Unload the current model."""
        if self._current_backend is not None:
            await self._current_backend.unload_model()
            self._current_backend = None
            self._current_config = None
            logger.info("Model unloaded")

    async def is_model_loaded(self) -> bool:
        """Check if a model is currently loaded."""
        if self._current_backend is None:
            return False
        return await self._current_backend.is_model_loaded()

    async def get_model_info(self) -> dict:
        """Get information about the current model."""
        if self._current_backend is None:
            return {}
        return await self._current_backend.get_model_info()

    def get_backend_type(self) -> Optional[InferenceBackend]:
        """Get the type of the current backend."""
        if self._current_backend is None:
            return None
        return self._current_backend.get_backend_type()

    def get_model_name(self) -> Optional[str]:
        """Get the name of the current model."""
        if self._current_config is None:
            return None
        return self._current_config.name


backend_manager = BackendManager()
