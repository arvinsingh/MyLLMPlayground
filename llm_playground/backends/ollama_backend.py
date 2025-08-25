"""Ollama backend implementation."""

import asyncio
import logging
from typing import Any, Dict, List, Optional

try:
    import ollama
except ImportError:
    ollama = None

from ..core.interfaces import LLMBackend, MessageTemplateInterface
from ..models.schemas import (
    GenerationParameters,
    GenerationResponse,
    AssistantResponse,
    Message,
    InferenceBackend,
)

logger = logging.getLogger(__name__)


class OllamaBackend(LLMBackend):
    """Ollama backend implementation."""

    def __init__(self, template: Optional[MessageTemplateInterface] = None):
        super().__init__(template)
        self.client = None
        self.model_name = None

    def get_backend_type(self) -> InferenceBackend:
        """Get the backend type."""
        return InferenceBackend.OLLAMA

    async def load_model(self, model_path: str, **kwargs) -> None:
        """Load a model using Ollama."""
        if ollama is None:
            raise RuntimeError("ollama not installed. Install with: pip install ollama")
        
        logger.info(f"Connecting to Ollama and loading model: {model_path}")
        
        try:
            host = kwargs.get("host", "localhost")
            port = kwargs.get("port", 11434)
            timeout = kwargs.get("timeout", 60.0)
            
            # Create Ollama client
            base_url = f"http://{host}:{port}"
            self.client = ollama.Client(host=base_url, timeout=timeout)
            
            self.model_name = model_path
            
            try:
                model_info = await asyncio.get_event_loop().run_in_executor(
                    None,
                    lambda: self.client.show(self.model_name)
                )
                logger.info(f"Model {self.model_name} found on Ollama server")
            except Exception as e:
                logger.warning(f"Model {self.model_name} not found, attempting to pull...")
                # Try to pull the model
                await asyncio.get_event_loop().run_in_executor(
                    None,
                    lambda: self.client.pull(self.model_name)
                )
                logger.info(f"Model {self.model_name} pulled successfully")
                model_info = await asyncio.get_event_loop().run_in_executor(
                    None,
                    lambda: self.client.show(self.model_name)
                )
            
            self._model_loaded = True
            self._model_info = {
                "model_name": self.model_name,
                "host": host,
                "port": port,
                "timeout": timeout,
                "base_url": base_url,
                "model_info": model_info,
            }
            
            logger.info(f"Successfully connected to Ollama model: {self.model_name}")
            
        except Exception as e:
            logger.error(f"Failed to load model: {e}")
            await self.unload_model()
            raise

    async def unload_model(self) -> None:
        """Unload the currently loaded model."""
        logger.info("Disconnecting from Ollama")
        
        # Ollama doesn't need explicit cleanup, just reset references
        self.client = None
        self.model_name = None
        self._model_loaded = False
        self._model_info = {}

    async def generate(
        self,
        prompt: str,
        parameters: GenerationParameters,
    ) -> GenerationResponse:
        """Generate text using the loaded model."""
        if not self._model_loaded or self.client is None:
            raise RuntimeError("Model not loaded")
        
        logger.debug(f"Generating text for prompt: {prompt[:100]}...")
        
        try:
            options = {
                "temperature": parameters.temperature,
                "top_p": parameters.top_p,
                "top_k": parameters.top_k,
                "num_predict": parameters.max_tokens,
                "repeat_penalty": parameters.repetition_penalty,
            }
            
            if parameters.stop_sequences:
                options["stop"] = parameters.stop_sequences
            
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None,
                lambda: self.client.generate(
                    model=self.model_name,
                    prompt=prompt,
                    options=options,
                    stream=False
                )
            )
            
            generated_text = response["response"]
            
            return GenerationResponse(
                generated_text=generated_text,
                prompt=prompt,
                parameters_used=parameters,
                backend=self.get_backend_type(),
                model_name=self.model_name,
                metadata={
                    "host": self._model_info.get("host"),
                    "port": self._model_info.get("port"),
                    "done": response.get("done", False),
                    "total_duration": response.get("total_duration"),
                    "load_duration": response.get("load_duration"),
                    "prompt_eval_count": response.get("prompt_eval_count"),
                    "eval_count": response.get("eval_count"),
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
        """Generate a response in assistant mode using Ollama's chat API."""
        if not self._model_loaded or self.client is None:
            raise RuntimeError("Model not loaded")
        
        logger.debug(f"Starting chat with {len(messages)} messages")
        
        try:
            ollama_messages = []
            
            if system_prompt:
                ollama_messages.append({
                    "role": "system",
                    "content": system_prompt
                })
            
            for message in messages:
                ollama_messages.append({
                    "role": message.role,
                    "content": message.content
                })
            
            options = {
                "temperature": parameters.temperature,
                "top_p": parameters.top_p,
                "top_k": parameters.top_k,
                "num_predict": parameters.max_tokens,
                "repeat_penalty": parameters.repetition_penalty,
            }
            
            if parameters.stop_sequences:
                options["stop"] = parameters.stop_sequences
            
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None,
                lambda: self.client.chat(
                    model=self.model_name,
                    messages=ollama_messages,
                    options=options,
                    stream=False
                )
            )
            
            assistant_content = response["message"]["content"]
            
            assistant_message = Message(
                role="assistant",
                content=assistant_content
            )
            
            conversation = messages.copy()
            conversation.append(assistant_message)
            
            return AssistantResponse(
                message=assistant_message,
                conversation=conversation,
                parameters_used=parameters,
                backend=self.get_backend_type(),
                model_name=self.model_name,
                metadata={
                    "host": self._model_info.get("host"),
                    "port": self._model_info.get("port"),
                    "done": response.get("done", False),
                    "total_duration": response.get("total_duration"),
                    "load_duration": response.get("load_duration"),
                    "prompt_eval_count": response.get("prompt_eval_count"),
                    "eval_count": response.get("eval_count"),
                }
            )
            
        except Exception as e:
            logger.error(f"Chat failed: {e}")
            # Fallback to template-based generation if chat API fails
            if self.template:
                logger.info("Falling back to template-based generation")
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
                    model_name=self.model_name,
                    metadata=generation_response.metadata
                )
            else:
                raise
