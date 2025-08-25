"""llama.cpp backend implementation."""

import asyncio
import logging
from typing import Any, Dict, List, Optional

try:
    from llama_cpp import Llama
except ImportError:
    Llama = None

from ..core.interfaces import LLMBackend, MessageTemplateInterface
from ..models.schemas import (
    GenerationParameters,
    GenerationResponse,
    AssistantResponse,
    Message,
    InferenceBackend,
)

logger = logging.getLogger(__name__)


class LlamaCppBackend(LLMBackend):
    """llama.cpp backend implementation."""

    def __init__(self, template: Optional[MessageTemplateInterface] = None):
        super().__init__(template)
        self.llama = None

    def get_backend_type(self) -> InferenceBackend:
        """Get the backend type."""
        return InferenceBackend.LLAMA_CPP

    async def load_model(self, model_path: str, **kwargs) -> None:
        """Load a model using llama.cpp."""
        if Llama is None:
            raise RuntimeError("llama-cpp-python not installed. Install with: pip install llama-cpp-python")
        
        logger.info(f"Loading model from {model_path} using llama.cpp backend")
        
        try:
            n_ctx = kwargs.get("n_ctx", 2048)
            n_gpu_layers = kwargs.get("n_gpu_layers", 0)
            n_threads = kwargs.get("n_threads", None)
            use_mmap = kwargs.get("use_mmap", True)
            use_mlock = kwargs.get("use_mlock", False)
            verbose = kwargs.get("verbose", False)
            
            loop = asyncio.get_event_loop()
            self.llama = await loop.run_in_executor(
                None,
                lambda: Llama(
                    model_path=model_path,
                    n_ctx=n_ctx,
                    n_gpu_layers=n_gpu_layers,
                    n_threads=n_threads,
                    use_mmap=use_mmap,
                    use_mlock=use_mlock,
                    verbose=verbose,
                )
            )
            
            self._model_loaded = True
            self._model_info = {
                "model_path": model_path,
                "n_ctx": n_ctx,
                "n_gpu_layers": n_gpu_layers,
                "n_threads": n_threads,
                "use_mmap": use_mmap,
                "use_mlock": use_mlock,
            }
            
            logger.info("Model loaded successfully with llama.cpp")
            
        except Exception as e:
            logger.error(f"Failed to load model: {e}")
            await self.unload_model()
            raise

    async def unload_model(self) -> None:
        """Unload the currently loaded model."""
        logger.info("Unloading llama.cpp model")
        
        if self.llama is not None:
            # llama.cpp doesn't have explicit cleanup, just delete reference
            del self.llama
            self.llama = None
        
        self._model_loaded = False
        self._model_info = {}

    async def generate(
        self,
        prompt: str,
        parameters: GenerationParameters,
    ) -> GenerationResponse:
        """Generate text using the loaded model."""
        if not self._model_loaded or self.llama is None:
            raise RuntimeError("Model not loaded")
        
        logger.debug(f"Generating text for prompt: {prompt[:100]}...")
        
        try:
            # Prepare generation arguments
            generation_kwargs = {
                "max_tokens": parameters.max_tokens,
                "temperature": parameters.temperature,
                "top_p": parameters.top_p,
                "top_k": parameters.top_k,
                "repeat_penalty": parameters.repetition_penalty,
                "echo": False,  # Don't echo the prompt
            }
            
            if parameters.stop_sequences:
                generation_kwargs["stop"] = parameters.stop_sequences
            
            # Run generation in thread pool to avoid blocking
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(
                None,
                lambda: self.llama(prompt, **generation_kwargs)
            )
            
            generated_text = result["choices"][0]["text"]
            
            return GenerationResponse(
                generated_text=generated_text,
                prompt=prompt,
                parameters_used=parameters,
                backend=self.get_backend_type(),
                model_name=self._model_info.get("model_path", "unknown"),
                metadata={
                    "n_ctx": self._model_info.get("n_ctx"),
                    "n_gpu_layers": self._model_info.get("n_gpu_layers"),
                    "finish_reason": result["choices"][0].get("finish_reason"),
                }
            )
            
        except Exception as e:
            logger.error(f"Generation failed: {e}")
            raise

    async def chat(
        self,
        messages: List[Message],
        system_prompt: Optional[str],
        parameters: GenerationParameters,
    ) -> AssistantResponse:
        """Generate a response in assistant mode."""
        if not self.template:
            raise RuntimeError("Message template not configured")
        
        formatted_prompt = self.template.format_messages(messages, system_prompt)
        
        generation_response = await self.generate(formatted_prompt, parameters)
        
        assistant_message = Message(
            role="assistant",
            content=generation_response.generated_text.strip()
        )
        
        conversation = messages.copy()
        conversation.append(assistant_message)
        
        return AssistantResponse(
            message=assistant_message,
            conversation=conversation,
            parameters_used=parameters,
            backend=self.get_backend_type(),
            model_name=self._model_info.get("model_path", "unknown"),
            metadata=generation_response.metadata
        )
