"""vLLM backend implementation."""

import asyncio
import logging
from typing import Any, Dict, List, Optional

try:
    from vllm import LLM, SamplingParams
except ImportError:
    LLM = None
    SamplingParams = None

from ..core.interfaces import LLMBackend, MessageTemplateInterface
from ..models.schemas import (
    GenerationParameters,
    GenerationResponse,
    AssistantResponse,
    Message,
    InferenceBackend,
)

logger = logging.getLogger(__name__)


class VLLMBackend(LLMBackend):
    """vLLM backend implementation."""

    def __init__(self, template: Optional[MessageTemplateInterface] = None):
        super().__init__(template)
        self.llm = None

    def get_backend_type(self) -> InferenceBackend:
        """Get the backend type."""
        return InferenceBackend.VLLM

    async def load_model(self, model_path: str, **kwargs) -> None:
        """Load a model using vLLM."""
        if LLM is None or SamplingParams is None:
            raise RuntimeError("vLLM not installed. Install with: pip install vllm")
        
        logger.info(f"Loading model from {model_path} using vLLM backend")
        
        try:
            tensor_parallel_size = kwargs.get("tensor_parallel_size", 1)
            dtype = kwargs.get("dtype", "auto")
            gpu_memory_utilization = kwargs.get("gpu_memory_utilization", 0.9)
            max_model_len = kwargs.get("max_model_len", None)
            quantization = kwargs.get("quantization", None)
            
            vllm_kwargs = {
                "model": model_path,
                "tensor_parallel_size": tensor_parallel_size,
                "dtype": dtype,
                "gpu_memory_utilization": gpu_memory_utilization,
            }
            
            if max_model_len is not None:
                vllm_kwargs["max_model_len"] = max_model_len
            
            if quantization is not None:
                vllm_kwargs["quantization"] = quantization
            
            loop = asyncio.get_event_loop()
            self.llm = await loop.run_in_executor(
                None,
                lambda: LLM(**vllm_kwargs)
            )
            
            self._model_loaded = True
            self._model_info = {
                "model_path": model_path,
                "tensor_parallel_size": tensor_parallel_size,
                "dtype": dtype,
                "gpu_memory_utilization": gpu_memory_utilization,
                "max_model_len": max_model_len,
                "quantization": quantization,
            }
            
            logger.info("Model loaded successfully with vLLM")
            
        except Exception as e:
            logger.error(f"Failed to load model: {e}")
            await self.unload_model()
            raise

    async def unload_model(self) -> None:
        """Unload the currently loaded model."""
        logger.info("Unloading vLLM model")
        
        if self.llm is not None:
            del self.llm
            self.llm = None
        
        self._model_loaded = False
        self._model_info = {}

    async def generate(
        self,
        prompt: str,
        parameters: GenerationParameters,
    ) -> GenerationResponse:
        """Generate text using the loaded model."""
        if not self._model_loaded or self.llm is None:
            raise RuntimeError("Model not loaded")
        
        logger.debug(f"Generating text for prompt: {prompt[:100]}...")
        
        try:
            sampling_params = SamplingParams(
                temperature=parameters.temperature,
                top_p=parameters.top_p,
                top_k=parameters.top_k,
                max_tokens=parameters.max_tokens,
                repetition_penalty=parameters.repetition_penalty,
                stop=parameters.stop_sequences,
            )
            
            loop = asyncio.get_event_loop()
            outputs = await loop.run_in_executor(
                None,
                lambda: self.llm.generate([prompt], sampling_params)
            )
            
            output = outputs[0]
            generated_text = output.outputs[0].text
            
            return GenerationResponse(
                generated_text=generated_text,
                prompt=prompt,
                parameters_used=parameters,
                backend=self.get_backend_type(),
                model_name=self._model_info.get("model_path", "unknown"),
                metadata={
                    "tensor_parallel_size": self._model_info.get("tensor_parallel_size"),
                    "dtype": self._model_info.get("dtype"),
                    "finish_reason": output.outputs[0].finish_reason,
                    "tokens_generated": len(output.outputs[0].token_ids) if output.outputs[0].token_ids else 0,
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
